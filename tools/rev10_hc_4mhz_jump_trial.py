"""Isolated U16 HCT00 trial on #345 mixed 4MHz U213 candidate.
TI SN74HCT00 Rev F sec 5.5: 25ns max at 4.5V, 50pF, -40..85C.
Repository launch allocations are conditional; no physical qualification.
"""
import argparse
from pathlib import Path
from collections import Counter
import shutil
from rev10_hc_4mhz_raster_trial import read, counts

OLD='SN74ACT00N'
NEW='SN74HCT00N'
MARKER='PASS mixed 4MHz U16 HCT trial 14 replacements 63 ICs six negatives; electrical qualification BLOCKED'


def expected(base):
    p,n=base
    assert len(p)==212 and len(n)==1432 and counts(p)=={'ACT':37,'HC':10,'HCT':6,'other':10}
    assert p['U16']==(OLD,'Package_DIP:DIP-14_W7.62mm')
    assert p['U221'][0]==OLD and p['U213'][0]=='CD74HCT273E'
    assert p['U14'][0]=='SST39SF020A-55-4I-NHE'
    assert p['U31'][0]=='SN74HC574N' and p['U34'][0]=='SN74ACT574N'
    assert p['U102'][0]=='CD74ACT273E' and p['U105'][0]=='SN74HCT14N'
    assert p['U10'][0]==p['U11'][0]=='CD74HCT161E' and p['U12'][0]==p['U13'][0]=='CD74HC161E'
    def branch(sig,keys):
        actual={k for k,v in n.items() if v[0].rsplit('/',1)[-1]==sig}
        assert actual==set(keys),(sig,actual)
    branch('ACC7',[('U16',1),('U16',2),('U20',5),('U21',5),('U31',12)])
    branch('OP2',[('J3',1),('U14',15),('U16',4),('U4',1),('U48',2)])
    branch('NEG_N',[('U16',3),('U16',5)])
    branch('JUMP_OK',[('U16',6),('U16',9)])
    branch('JUMP_GROUP',[('U16',10),('U48',8)])
    branch('PC_LOAD_N',[('U16',8),*((f'U{i}',9) for i in range(10,14))])
    branch('MAR_H7',[('U105',5),('U13',6),('U16',12),('U34',12)])
    branch('VGA_VSYNC_N',[('TP202',1),('U16',13),('U221',6),('U302',12)])
    branch('SYNC_TERM_N',[('U16',11),('U221',13)])
    # Four PC load inputs: 10pF route + 4*10pF = 50pF proxy.
    assert n['U16',7][0]=='GND' and n['U16',14][0]=='+5V'
    return p|{'U16':(NEW,p['U16'][1])},n


def budget(t,skew=21,route=5):
    # PC LOAD at next frame, with conservative 70ns opcode allocation.
    # ACC feedback gets only four phases. Keep existing ACT08 10.5ns proxy.
    # MAR->keyboard capture: two phases; VSYNC->capture: four phases.
    return {'opcode_load':5*t-13-49-70-2*25-16-skew-route-1,
            'jump_group_load':5*t-13-49-70-10.5-25-16-skew-route-1,
            'acc_load':4*t-13-45-3*25-16-skew-route-1,
            'mar_direct_sync':2*t-13-12-25-9.5-2-skew-route-1,
            'vsync_capture':4*t-38-9.5-25-9.5-2-skew-route-1,
            # Unchanged MAR branch through U105 HCT14 and two U221 NANDs.
            'mar_mode_existing':2*t-13-12-59-2-skew-route-1,
            # Do not change U221: cumulative HCT273+25ns NAND feedback.
            'hypothetical_u221_feedback':2*t-38-25-15-skew-route-1}


def audit(base,candidate):
    assert candidate==expected(base),'unexpected component/footprint/net delta'
    assert counts(candidate[0])=={'ACT':36,'HC':10,'HCT':7,'other':10}


def selftest(base):
    p,n=expected(base);audit(base,(p,n))
    for bad in ((p|{'U16':base[0]['U16']},n),
                (p|{'U16':('SN74HC00N',p['U16'][1])},n),
                (p|{'U221':(NEW,p['U221'][1])},n),
                (p,n|{('U16',4):('WRONG',*n['U16',4][1:])}),
                (p,n|{('U10',9):('WRONG',*n['U10',9][1:])})):
        try:audit(base,bad)
        except AssertionError:pass
        else:raise AssertionError('negative accepted')
    b=budget(50)
    assert all(b[k]>0 for k in ('opcode_load','jump_group_load','acc_load','mar_direct_sync','vsync_capture'))
    assert b['mar_mode_existing']<0 and b['hypothetical_u221_feedback']<0
    assert budget(32)['opcode_load']<0 and budget(50,skew=50)['opcode_load']<0
    print('Conditional U16 HCT00 50ns:',b)
    print('Conditional U16 HCT00 32ns:',budget(32))
    print('OPEN unchanged MAR mode path negative, PC LOAD hold, 50pF PC LOAD proxy, mixed DC, SRAM and physical PVT. No promotion.')


def generate(base,src,dst):
    expected(base);assert not dst.exists();shutil.copytree(src,dst);seen=0
    for path in dst.glob('*.kicad_sch'):
        lines=path.read_text(encoding='utf-8').splitlines(keepends=True)
        for i,line in enumerate(lines):
            if line.startswith('(symbol (lib_id ') and '(property "Reference" "U16"' in line:
                assert line.count(f'(property "Value" "{OLD}"')==1
                lines[i]=line.replace(f'(property "Value" "{OLD}"',f'(property "Value" "{NEW}"');seen+=1
        path.write_text(''.join(lines),encoding='utf-8')
    assert seen==1


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('base',type=Path)
    g=ap.add_mutually_exclusive_group(required=True);g.add_argument('--generate',nargs=2,type=Path);g.add_argument('--compare',type=Path)
    a=ap.parse_args();base=read(a.base);selftest(base)
    if a.generate:generate(base,*a.generate)
    else:audit(base,read(a.compare));print(MARKER)

if __name__=='__main__':main()
