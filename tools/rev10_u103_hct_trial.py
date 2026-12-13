"""Separate raster63 U103 HCT273 trial; conditional timing, not signoff."""
import argparse
from pathlib import Path
import re
import shutil
import xml.etree.ElementTree as ET

OLD='CD74ACT273E'
NEW='CD74HCT273E'
MARKER='PASS U103 HCT273 trial 63 ICs exact pin delta six negatives; physical qualification BLOCKED'


def read(path):
    root=ET.parse(path).getroot()
    parts={c.get('ref'):(c.findtext('value'),c.findtext('footprint')) for c in root.findall('./components/comp')}
    pins={}
    for net in root.findall('./nets/net'):
        for n in net.findall('node'):
            key=n.get('ref'),n.get('pin')
            assert key not in pins
            pins[key]=net.get('name'),n.get('pinfunction'),n.get('pintype')
    return parts,pins


def expected(base):
    p,n=base
    assert len(p)==212 and len(n)==1432 and sum(r.startswith('U') for r in p)==63
    assert sum(r.startswith('U') and '74ACT' in v for r,(v,f) in p.items())==51
    assert p['U103']==p['U102']==(OLD,'Package_DIP:DIP-20_W7.62mm')
    def local(k): return n[k][0].rsplit('/',1)[-1]
    def branch(a,sinks,name):
        assert local(a)==name and n[a][2]=='output'
        assert {k for k,v in n.items() if v[0]==n[a][0]}=={a,*sinks}
        assert all(n[k][2]=='input' for k in sinks)
    for bit,(d,q) in enumerate(zip((3,4,7,8,13,14,17,18),(2,5,6,9,12,15,16,19))):
        branch(('U102',str(q)),{('U103',str(d))},f'KEY_STAGE1{bit}')
        mux=f'U{24+bit//2}'
        assert p[mux][0]=='CD74ACT153E'
        branch(('U103',str(q)),{(mux,str((3,13)[bit%2]))},f'IN{bit}')
        branch((mux,str((7,9)[bit%2])),{(r,str(2+bit)) for r in ('U30','U31','U32','U33','U34','U42')},f'BUS{bit}')
    assert local(('U102','11'))=='PH1' and local(('U103','11'))=='FRAME_CLK'
    branch(('U7','9'),{('U102','1'),('U103','1')},'KBD_INPUT_RUN_N')
    assert local(('U7','11'))=='PH3_AUX' and local(('U3','9'))=='FRAME_CLK'
    assert local(('U103','10'))=='GND' and local(('U103','20'))=='+5V'
    for r,clock in zip(('U30','U31','U32','U33','U34','U42'),('CLK_OPB','CLK_ACC','CLK_OUT','CLK_MAR_L','CLK_MAR_H','V_CLK')):
        assert p[r][0]=='SN74ACT574N' and local((r,'11'))==clock
    return p|{'U103':(NEW,p['U103'][1])},n.copy()


def timing(skew=21,route=5,window=128):
    # HCT273 38/15/3/13/25 ns from SCHS174D; ACT153 data 16.4ns
    # from rev10_dip_trial.py. Nominal PH1->FRAME and FRAME->PH4 128ns.
    # BUS has six sinks, 58pF proxy exceeds 50pF fixture; no signoff.
    return (128-12.3-15-skew-route-1,32-skew-3-1,
            window-38-16.4-2.5-skew-2*route-1,
            32-skew-2.5-1,64-13-13-skew-route-1,32-25)


def audit(base,cand):
    assert cand==expected(base),'unexpected component or connectivity delta'


def selftest(base):
    p,n=expected(base)
    audit(base,(p,n))
    for bad in ((p|{'U103':base[0]['U103']},n),(p|{'U102':p['U103']},n),
                (p,n|{('U103','11'):('WRONG_CLK',*n['U103','11'][1:])}),
                (p,n|{('U103','2'):n['U103','5']}),
                ({r:v for r,v in p.items() if r!='U59'},n)):
        try: audit(base,bad)
        except AssertionError: pass
        else: raise AssertionError('negative accepted')
    assert min(timing())>0
    assert timing(window=32)[2]<0
    print('Conditional setup/hold, output setup/hold, reset removal, nominal pulse margins ns:',tuple(round(v,1) for v in timing()))
    print('OPEN actual capture timing, 58pF BUS stress, slew, PVT, reset assertion and metastability; no promotion')


def generate(base,source,dest):
    expected(base)
    assert not dest.exists()
    shutil.copytree(source,dest)
    seen=0
    for path in dest.glob('*.kicad_sch'):
        lines=path.read_text(encoding='utf-8').splitlines(keepends=True)
        for i,line in enumerate(lines):
            if line.startswith('(symbol (lib_id ') and '(property "Reference" "U103"' in line:
                assert line.count(f'(property "Value" "{OLD}"')==1
                lines[i]=line.replace(f'(property "Value" "{OLD}"',f'(property "Value" "{NEW}"')
                seen+=1
        path.write_text(''.join(lines),encoding='utf-8')
    assert seen==1


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('base',type=Path)
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument('--generate',nargs=2,type=Path)
    g.add_argument('--compare',type=Path)
    a=p.parse_args(); base=read(a.base); selftest(base)
    if a.generate: generate(base,*a.generate)
    else: audit(base,read(a.compare)); print(MARKER)


if __name__=='__main__': main()
