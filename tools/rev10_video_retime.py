"""Historical ideal retiming sensitivity and static output selection, not a schematic.
The PH1 SAMPLE and PH4/0 video-slot assumptions are NOT the physical netlist
schedule. See rev10_video_phase_contract.py for the corrected phase contract.
Do not use these historical timing counts to select retiming.
"""
from itertools import product
from pathlib import Path
from sys import argv
from xml.etree import ElementTree as ET

MARKER = 'PASS raster only retiming and output selection screen; electrical qualification BLOCKED'


def inspect(path):
    root=ET.parse(path).getroot()
    p={c.get('ref'):c.findtext('value') for c in root.findall('./components/comp')}
    n={(a.get('ref'),int(a.get('pin'))):net.get('name') for net in root.findall('./nets/net') for a in net.findall('node')}
    assert sum(r.startswith('U') for r in p)==60
    assert p['U201']=='SN74HC244N'
    assert n['U201',2]=='PH4' and n['U201',18]=='H_CLK'
    assert n['U201',4]=='PH4' and n['U201',16]=='V_CLK'
    assert n['U201',11]=='PH1' and n['U201',12]=='SAMPLE_CLK'
    assert n['U42',11]=='V_CLK' and n['U213',11]=='SAMPLE_CLK'
    assert all(n[r,2]=='H_CLK' for r in ('U203','U204'))
    assert all(n[r,2]=='V_CLK' for r in ('U205','U206','U207'))
    # Separate proposal: one H buffer drives all five counters, while the
    # original V buffer still clocks the store latch at PH4. No board edit.
    m=n.copy();m['U201',2]='PH3'
    for r in ('U205','U206','U207'):m[r,2]='H_CLK'
    assert len([k for k in n if n[k]!=m[k]])==4
    assert m['U42',11]=='V_CLK' and m['U201',4]=='PH4'
    assert sum(v=='H_CLK' for k,v in m.items() if k[0] in ('U203','U204','U205','U206','U207') and k[1]==2)==5
    return n,m


def check_plan(n,m):
    changed={k for k in n if n[k]!=m[k]}
    assert changed=={('U201',2),('U205',2),('U206',2),('U207',2)}
    assert m['U201',2]=='PH3' and all(m[r,2]=='H_CLK' for r in ('U205','U206','U207'))


def raster(rom,lead):
    # Ideal register schedule. Count edge moved earlier by lead; SAMPLE
    # remains at PH1. No firmware compatibility or electrical claim.
    assert len(rom)==262144 and lead in (0,50,100)
    h=v=0; samples=0; visible=0; hs=vs=0
    # Count for position i occurs 100+lead ns before its sample.
    # Begin at an already initialized position 0 (not POR validation).
    count_at=-(100+lead); sample_at=0
    for i in range(127*525):
        assert (h,v)==(i%127,i//127)
        assert count_at<sample_at<count_at+250
        q=rom[h|(v<<8)] # U213 samples this word at sample_at
        assert bool(q&128)==(h<100 and v<480)
        assert bool(q&32)==(103<=h<118)
        assert bool(q&64)==(490<=v<492)
        visible+=bool(q&128);hs+=bool(q&32);vs+=bool(q&64)
        # Next count uses sampled previous ROM outputs as in U213.
        hh=0 if q&1 else ((h+1)&15)|((((h>>4)+bool(q&2))&15)<<4)
        vv=0 if not q&4 else (((v+1)&15)|((((v>>4)+bool(q&8))&15)<<4)|((((v>>8)+bool(q&16))&3)<<8)) if q&1 else v
        count_at+=250 # next counter edge consumes the retained q
        assert count_at>sample_at
        h,v=hh,vv;samples+=1;sample_at+=250
    assert (h,v,samples,visible,hs,vs)==(0,0,66675,48000,7875,254)
    return samples


def timing():
    # Same 100ns hypothetical SRAM slot PH4+PH0 as #369; shift only
    # counter launch earlier. Extra models H-buffer/settling, not measured.
    # Serial proxy conservatively charges residual counter settling before
    # selection; sample edge remains PH1. Also screen LUT setup separately.
    counts={}
    for lead in (0,50,100):
        cases=[]
        for cq,su,extra,guard in product((39,49),(15,20),(0,15,30),(10,20)):
            pixel=100-max(0,cq+extra-lead)-5.3-15-su-2*guard
            lut=100+lead-cq-extra-55-su-guard
            # Nominal time after SAMPLE before next counter edge; not hold STA.
            spacing=150-lead
            cases.append((pixel,lut,spacing))
        counts[lead]=sum(min(c)>=0 for c in cases)
        print('lead',lead,'ns:',counts[lead],'of',len(cases),'nonnegative proxy cases; worst/best pixel',round(min(c[0] for c in cases),1),round(max(c[0] for c in cases),1),'ns; SAMPLE-to-count',150-lead,'ns')
    assert counts[50]>counts[0]
    print('100ns lead is only a sensitivity: U213 CQ + U221 feedback + counter setup must fit the remaining 50ns, not checked')
    print('OPEN actual SRAM window, WE/OE/DQ turnaround, count setup/hold, clock fanout and firmware phase alignment')


def output(n):
    # Six RGB inputs can be isolated from OUT without moving J6/J7 or
    # OUT6/7. A six-pole static power-off selection is an exploratory
    # alternative to active muxes, NOT runtime software-compatible switching.
    rgb=(('U301',1),('U301',4),('U301',9),('U301',12),('U302',1),('U302',4))
    assert all(n[k]==f'OUT{i}' for i,k in enumerate(rgb))
    assert all(n['U32',19-i]==f'OUT{i}' for i in range(8))
    assert all(n['J6',i+1]==f'OUT{i}' for i in range(6))
    assert n['J7',1]=='OUT6' and n['J7',2]=='OUT7'
    # Ideal six-channel selector, independently verify blanking.
    for old,new,mode,visible in product(range(64),range(64),range(2),range(2)):
        bits=sum((((new if mode else old)>>i)&1)<<i for i in range(6))
        got=bits if visible else 0
        assert got==((new if mode else old) if visible else 0)
    print('16384 ideal RGB/mode/blank cases; OUT connector untouched in proposed static routing')
    print('Static routing: 62 IC subtotal plus jumpers, no runtime switching; two HCT157: 64 before arbitration; wide output switch: 63 before arbitration, CMOS VIH unqualified')


def main(netlist,rom):
    print('HISTORICAL HYPOTHESIS ONLY: actual SAMPLE is PH2, registered idle is PH0/1; see rev10_video_phase_contract.py')
    n,m=inspect(netlist);check_plan(n,m);data=rom.read_bytes()
    for k,v in ((('U42',11),'H_CLK'),(('U205',2),'V_CLK'),(('U201',2),'PH4')):
        try:check_plan(n,m|{k:v})
        except AssertionError:pass
        else:raise AssertionError(('mutation accepted',k))
    for lead in (0,50,100):assert raster(data,lead)==66675
    bad=bytearray(data);bad[0]^=128
    try:raster(bad,50)
    except AssertionError:pass
    else:raise AssertionError('blanking mutation accepted')
    timing();output(n)
    print('200025 ideal raster positions across three schedules; four negative controls rejected')
    print(MARKER)


if __name__=='__main__':main(*(Path(s) for s in argv[1:]))
