"""Netlist-derived PC advance and capture-aperture screen, not STA.
Use room25 maxima from rev10_room_timing, no propagation discount.
Zero-min hold credit is deliberate; no claim of measured delays.
"""
from itertools import product
from pathlib import Path
from sys import argv
from xml.etree import ElementTree as ET

MARKER = 'PASS PC advance tag and six sink aperture screen four negatives; hardware unchanged'
SINKS = {'U30': ('CLK_OPB','U5','6'), 'U31': ('CLK_ACC','U5','8'),
         'U32': ('CLK_OUT','U6','6'), 'U33': ('CLK_MAR_L','U6','8'),
         'U34': ('CLK_MAR_H','U7','6'), 'U42': ('V_CLK','U201','16')}


def read(path):
    root = ET.parse(path).getroot()
    parts = {c.get('ref'): c.findtext('value') for c in root.findall('./components/comp')}
    pins = {(a.get('ref'),a.get('pin')): n.get('name') for n in root.findall('./nets/net') for a in n.findall('node')}
    return parts,pins


def inspect(base):
    p,n = base
    assert sum(r.startswith('U') for r in p)==63
    assert not any('74ACT' in v for v in p.values())
    assert p['U14']=='SST39SF020A-55-4I-NHE'
    assert p['U45']==p['U47']==p['U9']=='SN74HCT74N'
    expect = {('U54','4'):'PH4',('U54','5'):'EXEC_ALLOW',('U54','6'):'PC_STEP',
              ('U9','2'):'PC_STEP',('U9','3'):'CLK_SRAM',('U9','5'):'PC_CLK',
              ('U44','1'):'OP3',('U44','2'):'OP1',('U44','14'):'OP0',
              ('U44','3'):'DST5_PRE',('U44','4'):'GND',('U44','5'):'DST5_PRE',
              ('U44','6'):'DST5_PRE',('U44','7'):'WRITE_REQ',
              ('U48','1'):'OP4',('U48','2'):'OP2',('U48','3'):'DST5_PRE',
              ('U45','1'):'RUN_N',('U45','2'):'WRITE_REQ',('U45','3'):'CLK_SRAM',
              ('U45','5'):'WRITE_SAMPLED',('U45','11'):'FRAME_CLK',('U45','12'):'TAG_PENDING',
              ('U45','13'):'RUN_N',('U54','8'):'TAG_PENDING',('U54','9'):'WRITE_SAMPLED',
              ('U54','10'):'ATX_ADMIT',('U47','11'):'GND',('U47','12'):'GND',('U47','13'):'GND',
              ('U47','10'):'+5V',('U201','4'):'PH4',('U3','12'):'PH4',('U3','9'):'FRAME_CLK'}
    assert all(n[k]==v for k,v in expect.items())
    for r,(clk,driver,pin) in SINKS.items():
        assert p[r]=='SN74HC574N' and n[r,'11']==n[driver,pin]==clk
        assert all(n[r,str(i+2)]==f'BUS{i}' for i in range(8))
        if r!='U42':
            assert p[driver]=='SN74HCT74N'
            assert n[driver,'3' if pin=='6' else '11']=='CLK_CAPTURE'
    assert p['U201']=='SN74HC244N'
    print('Five registered destination clocks and one raster-buffered store clock audited')


def write_req(op):
    # U44 Y_A: enable !OP3, selected I0..3 = DST5_PRE,DST5_PRE,0,DST5_PRE.
    return bool(op&16 and op&4 and not op&8 and (op&3)!=2)


def tag_screen():
    # Old instruction must be tagged at FRAME, after CLK_SRAM samples.
    # Advance PC by 50 ns. Effective opcode-to-WRITE_REQ transition time
    # measured from early launch, including PC/ROM/decode, is hypothetical.
    # At exact sample coincidence the result is indeterminate, not a pass.
    counts=[]
    for delay in (0,25,49,50,51,75):
        mismatch=uncertain=0
        for old,new in product(range(256),repeat=2):
            a,b=write_req(old),write_req(new)
            if a==b: continue
            if delay<50: mismatch+=1
            elif delay==50: uncertain+=1
        counts.append((delay,mismatch,uncertain))
    assert sum(write_req(x) for x in range(256))==24
    assert counts==[(0,11136,0),(25,11136,0),(49,11136,0),(50,0,11136),(51,0,0),(75,0,0)]
    print('PC advance tag sensitivity (delay ns, wrong tag, indeterminate tag) across 65536 opcode pairs each:',counts)
    # Proposed spare U47B: delay WRITE_REQ by one SRAM edge, before U45A.
    # At the earlier edge require old WRITE_REQ stable (zero-delay case
    # deliberately excluded); at FRAME edge U45A samples previous U47 Q,
    # even if the current U47 D changes. Ideal same-clock ordering only.
    comparisons=0
    for delay,old,new,admit in product((25,49,50,51,75),range(256),range(256),range(2)):
        old_req,new_req=write_req(old),write_req(new)
        q47=write_req(old if delay>0 else new)
        for input_at_frame in ((old_req,new_req) if delay==50 else (new_req if delay<50 else old_req,)):
            q45,q47_next=q47,input_at_frame
            pending=bool(q45 and admit)
            assert pending==bool(old_req and admit)
            comparisons+=1
    assert comparisons==786432
    print(comparisons,'ideal tag comparisons with proposed one-edge storage; zero-delay first edge and physical hold unresolved')


def aperture(period,advance,skew,launch_min,launch_max,data_min=0):
    # Relative to common master: old PC launch nominally four phases before
    # capture; next PC launch one phase after capture. Advancing PC increases
    # setup window and decreases hold window by exactly the same amount.
    # setup path after U9: 39+55+29+34+20 ns. Hold 5 ns plus 1 ns reserve.
    setup_min=launch_max+39+55+29+34+20+skew+5-(4*period+advance)
    hold_max=period-advance+launch_min+data_min-5-1-skew-5
    return setup_min,hold_max


def timing():
    for advance,skew,launch in product((0,25,50),(3,10,21),((0,28),(10,28))):
        lo,hi=aperture(50,advance,skew,*launch)
        print(f'advance={advance} skew={skew} launch={launch}: capture min >= {lo:+g} ns, capture max <= {hi:+g} ns (PC-origin only)')
    assert aperture(50,0,3,0,28)==(13,36)
    assert aperture(50,25,3,0,28)==(-12,11)
    assert aperture(50,50,3,0,28)==(-37,-14)
    assert aperture(50,50,3,10,28)==(-37,-4)
    print('Baseline capture lower bound 13 ns at skew3: must verify separately for U5-U7 and U42; no min CQ credit.')
    print('Full phase advance at zero-min hold: no nonnegative capture delay can satisfy hold. Feedback hold remains separate.')


def main(base):
    inspect(base)
    for k,net in ((('U54','4'),'PH3'),(('U45','2'),'OP5'),(('U42','11'),'CLK_CAPTURE'),(('U47','11'),'CLK_SRAM')):
        p,n=base
        try: inspect((p,n|{k:net}))
        except AssertionError: pass
        else: raise AssertionError(('mutation accepted',k))
    tag_screen();timing();print(MARKER)


if __name__=='__main__': main(read(Path(argv[1])))
