"""Conditional SRAM shutdown event screen; no electrical signoff."""
import argparse
from itertools import product
from pathlib import Path
import xml.etree.ElementTree as E

# Current 63-IC implementation: distinguish orderly FRAME stop from async POR.
PINS = {
    'U55': {1:'POWER_GOOD_N',8:'RAM_CE_N',9:'POR_N',13:'POWER_GOOD_N'},
    'U231': {12:'POR_N',13:'+5V',11:'ATX_POR_B_N'},
    'U8': {3:'FRAME_CLK',5:'REQ_SAMPLE_N',11:'FRAME_CLK',12:'REQ_SAMPLE_N',13:'ATX_POR_B_N',9:'RUN_N'},
    'U46': {1:'RUN_N',2:'WRITE_WINDOW_D',3:'CLK_SRAM',6:'STORE_OE_N',8:'RAM_OE_N',11:'CLK_SRAM',12:'READ_WINDOW_D',13:'RUN_N'},
    'U47': {1:'RUN_N',2:'WE_WINDOW_D',3:'CLK_SRAM',6:'RAM_WE_N'},
    'U48': {4:'PENDING',5:'PH1',6:'WE_WINDOW_D'},
    'U49': {1:'PH0_N',2:'PH4_N',13:'PENDING',12:'WRITE_WINDOW_D'},
    'U40': {20:'RAM_CE_N',22:'RAM_OE_N',27:'RAM_WE_N'},
    'U42': {1:'STORE_OE_N'},
}


def read(path):
    root=E.parse(path).getroot()
    parts={c.get('ref'):c.findtext('value') for c in root.findall('./components/comp')}
    pins={(p.get('ref'),int(p.get('pin'))):n.get('name') for n in root.findall('./nets/net') for p in n.findall('node') if p.get('pin').isdigit()}
    return parts,pins


def audit(parts,pins):
    assert sum(r.startswith('U') for r in parts)==63
    assert parts['U40']=='AS7C256C-15PCN' and parts['U42']=='SN74ACT574N'
    assert all(parts[r]=='SN74ACT74N' for r in ('U55','U8','U46','U47'))
    assert parts['U231']==parts['U48']=='SN74ACT08N' and parts['U49']=='SN74ACT11N'
    for ref, mapping in PINS.items():
        for p,n in mapping.items():
            assert pins.get((ref,p))==n, (ref,p,n)


def screen():
    # Illustrative independent output-event envelope 3..13 ns, route 0..1 ns.
    # Existing phase schedule: PH1 sample = 0, PH2 = 32, PH4 = 96 ns.
    # AS7C256C-15 tWP=10 ns, tDW=8 ns (rev10_dip_trial.py); 1 ns reserve.
    delays=(3,14)
    normal=[]
    for start,end,store_off in product(delays,repeat=3):
        we_start=start
        we_end=32+end
        off=96+store_off
        normal.append((we_end-we_start-11,off-we_end-1))
    assert min(x[0] for x in normal)==10 and min(x[1] for x in normal)==52
    print('Normal registered shutdown: 8 corners; min WE pulse margin 10 ns; STORE disable ordering margin 52 ns')
    # A falling POWER_GOOD_N clears U55 asynchronously. Its complementary
    # outputs need not cross receiver thresholds simultaneously. CE path is
    # direct; other path passes POR_N, AND U231, U8 clear, U46/U47 clear.
    # Use deliberately independent hypothetical events, not vendor async bounds.
    counts={'ce_first':0,'we_first':0,'tie':0,'store_before_end':0}
    for ce,por,gate,run,we,store in product(delays,repeat=6):
        w=por+gate+run+we
        s=por+gate+run+store
        finish=min(ce,w)
        counts['ce_first' if ce<w else 'we_first' if w<ce else 'tie']+=1
        counts['store_before_end']+=s<finish
    assert counts=={'ce_first':62,'we_first':2,'tie':0,'store_before_end':1},counts
    print('Async POR independent reference proxies:',counts,'of 64 corners')
    # An asynchronous fault may occur at any time during a write. Even if
    # CE wins and data remains driven, a full valid write is not guaranteed.
    # A separate skew stress illustrates that routing/overload can reverse order.
    assert min(14,3+3+3+3)==12
    pulse= min(3,32)  # fault at WE assertion; direct CE event after 3 ns
    assert pulse<10
    print('Counterexample: fault at WE assertion, CE rises 3 ns later; WE-controlled 10 ns reference cannot certify this interrupted write')
    assert min(14+30,3+3+3+14)>3+3+3+3
    print('Counterexample: +30 ns CE path, late WE and early STORE release command precedes both write-control disable events; actual DQ release depends on output-disable delay')
    print('OPEN CE-controlled timing, actual async CLR/Q delays, recovery/removal, supply hold-up, thresholds and RUN_N load. No schematic change.')


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('netlist',type=Path);a=p.parse_args()
    parts,pins=read(a.netlist);audit(parts,pins)
    for k in [('U55',8),('U231',12),('U8',13),('U46',1),('U47',1),('U40',27)]:
        try: audit(parts,pins|{k:'GND'})
        except AssertionError: pass
        else: raise AssertionError('mutation accepted '+str(k))
    screen()
    print('PASS 63 IC SRAM shutdown screen 6 topology negatives 8 normal 64 async proxy corners; physical qualification BLOCKED')

if __name__=='__main__':main()
