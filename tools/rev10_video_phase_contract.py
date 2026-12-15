"""Physical phase mapping and registered SRAM window screen; no hardware promotion."""
from itertools import product
from pathlib import Path
from sys import argv
from xml.etree import ElementTree as ET

MARKER = 'PASS physical raster phase and registered SRAM window contract; electrical qualification BLOCKED'


def read(path):
    root = ET.parse(path).getroot()
    parts = {c.get('ref'): c.findtext('value') for c in root.findall('./components/comp')}
    pins = {(a.get('ref'), int(a.get('pin'))): n.get('name') for n in root.findall('./nets/net') for a in n.findall('node')}
    return parts, pins


def audit(p, n):
    assert sum(r.startswith('U') for r in p) == 60
    assert p['U201'] == 'SN74HC244N' and p['U213'] == 'CD74HCT273E' and p['U221'] == 'SN74HC00N'
    assert all(p[r] == 'CD74HC161E' for r in ('U203','U204','U205','U206','U207'))
    # TI HC244: 2->18, 4->16, 8->12, 11->9. Never infer pairing from adjacent pin numbers.
    pairs = ((2,18,'PH4','H_CLK'),(4,16,'PH4','V_CLK'),(8,12,'PH2','SAMPLE_CLK'),(11,9,'PH1','PH1_PROBE'))
    for a,b,src,dst in pairs:
        assert (n['U201',a],n['U201',b]) == (src,dst)
    assert n['U213',11] == 'SAMPLE_CLK' and n['U42',11] == 'V_CLK'
    assert n['U213',2] == n['U221',1] == '/Raster VGA/Q0_LINE'
    assert n['U221',2] == '+5V' and n['U221',3] == n['U203',9] == n['U204',9] == 'H_LOAD_N'
    assert n['U213',6] == n['U205',9] == n['U206',9] == n['U207',9] == 'V_LOAD_N'
    for r in ('U205','U206','U207'): assert n[r,7] == '/Raster VGA/Q0_LINE'
    for r in ('U46','U47'): assert p[r] == 'SN74HCT74N' and n[r,3] == 'CLK_SRAM'
    assert n['U46',11] == 'CLK_SRAM' and n['U46',12] == 'READ_WINDOW_D' and n['U46',2] == 'WRITE_WINDOW_D'
    assert n['U46',8] == n['U40',22] == 'RAM_OE_N'
    assert n['U46',6] == n['U42',1] == 'STORE_OE_N'
    assert n['U47',6] == n['U40',27] == 'RAM_WE_N'
    assert n['U47',2] == n['U48',6] == 'WE_WINDOW_D' and n['U48',4] == 'PENDING' and n['U48',5] == 'PH1'
    assert n['U49',1] == n['U49',3] == 'PH0_N' and n['U49',2] == n['U49',4] == 'PH4_N'
    assert n['U49',13] == 'PENDING' and n['U49',5] == 'PENDING_N'
    assert n['U49',12] == 'WRITE_WINDOW_D' and n['U49',6] == 'READ_WINDOW_D'
    assert n['U40',20] == n['U55',8] == 'RAM_CE_N'
    assert n['U58',2] == n['U58',6] == 'CLK_SOURCE' and n['U58',18] == 'CLK_31M25' and n['U58',14] == 'CLK_SRAM'
    print('Physical SAMPLE=PH2; PH1_PROBE=PH1. Registered SRAM window endpoints checked.')


def windows():
    # Nominal old-phase sampling at common source edge; assumes old D stable.
    # Not a proof of physical hold/skew or ATX shutdown.
    cases = 0
    for phase, pending, run in product(range(5),range(2),range(2)):
        old = (phase-1)%5
        read = bool(run and not pending and old in (1,2,3))
        store = bool(run and pending and old in (1,2,3))
        we = bool(run and pending and old == 1)
        assert (read,store,we) == (bool(run and not pending and phase in (2,3,4)),bool(run and pending and phase in (2,3,4)),bool(run and pending and phase==2))
        assert not(read and store) and (not we or store)
        assert not(phase in (0,1) and (read or store or we))
        cases += 1
    assert cases == 20
    assert (4-1)%5 in (1,2,3) # previous PH4+0 proposal overlaps CPU
    # New conceptual slot PH0/PH1; access must terminate before PH2.
    print('20 ideal phase/pending/run cases: CPU OE PH2/3/4, WE PH2; candidate video PH0/1 only')


def timing():
    # Datasheet max 4.5V, 50pF, 6ns input edges where specified:
    # HCT273 CQ30/38; HC00 pd18/23; HC161 LOAD setup12/15,
    # HC161 CQ37/46; HCT273 setup12/15 (25C / -40..85C).
    # Hypothetical total differential-clock/route allowance 8ns.
    for label,cq,gate,su,counter,rsu in (('room25',30,18,12,37,12),('wide85',38,23,15,46,15)):
        for lead in (0,50,100):
            feedback=100-lead-cq-gate-su-8
            lut=150+lead-counter-55-rsu-8
            print(label,'lead',lead,'feedback',feedback,'raster LUT',lut)
            assert (feedback>=0)==(lead==0)
    # Same 100ns slot, now PH0/1. Counter launches PH4 (50ns earlier).
    # Conditional budgets: no guard guaranteed, no OE generator or hold proof.
    cases=[]
    for counter,extra,su,g in product((37,46),(0,15,30),(12,15),(10,20)):
        residual=max(0,counter+extra-50)
        pixel=100-residual-5.3-15-su-2*g
        cases.append(pixel)
    assert len(cases)==24
    print('PH0/1 pixel proxy, no retiming:',sum(v>=0 for v in cases),'of 24; min/max',round(min(cases),1),round(max(cases),1))
    print('OPEN physical OE/WE/CE/address ordering, U51, pixel hold, load, firmware alignment; no video ownership circuit')


def main(path):
    p,n=read(path);audit(p,n);windows();timing()
    for key,bad in ((('U201',8),'PH1'),(('U201',12),'PH1_PROBE'),(('U46',12),'PH3'),(('U47',2),'PH0')):
        try:audit(p,n|{key:bad})
        except AssertionError:pass
        else:raise AssertionError(('mutation accepted',key))
    print('four topology negatives rejected');print(MARKER)


if __name__ == '__main__':main(Path(argv[1]))
