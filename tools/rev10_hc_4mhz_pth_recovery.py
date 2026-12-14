"""Conditional 9-ACT recovery of the #352 all-PTH experiment, not signoff."""
import argparse
from collections import Counter
from itertools import product
from pathlib import Path
import re
import shutil
from xml.etree import ElementTree as ET

MARKER = 'PASS PTH recovery trial nine ACT 63 ICs 61 native DIP eight negatives; electrical qualification BLOCKED'
GROUPS = {'pc_launch': ('U9',), 'mux157': ('U22','U23'),
          'mux153': ('U24','U25','U26','U27'), 'rgb': ('U301','U302')}
REFS = {r for group in GROUPS.values() for r in group}
FLASH = ('U14','U15','U20','U21','U212')


def read(path):
    root = ET.parse(path).getroot()
    p = {c.get('ref'):(c.findtext('value'),c.findtext('footprint')) for c in root.findall('./components/comp')}
    n = {(a.get('ref'),a.get('pin')):(net.get('name'),a.get('pinfunction'),a.get('pintype')) for net in root.findall('./nets/net') for a in net.findall('node')}
    return p,n


def counts(p):
    return Counter('ACT' if '74ACT' in v else 'HCT' if '74HCT' in v else 'HC' if '74HC' in v else 'other' for r,(v,f) in p.items() if r.startswith('U'))


def expected(base,ref):
    p,n=base; q,m=ref
    assert len(p)==212 and len(n)==1436 and counts(p)=={'HCT':35,'HC':19,'other':9}
    assert p.keys()==q.keys() and len(REFS)==9
    assert all(p[r][0]=='SST39SF020A-70-4C-PHE' and p[r][1].startswith('Package_DIP:') for r in FLASH)
    assert p['U58'][0]=='SN74HCT244N' and p['X56'][0]=='HO-13C 20MHz 5V (experimental)'
    assert n['X56','14'][0]==n['C56','1'][0]=='+5V'
    for r in REFS:
        assert '74ACT' in q[r][0] and '74HC' in p[r][0] and p[r][1]==q[r][1]
        assert {k:v for k,v in n.items() if k[0]==r}=={k:v for k,v in m.items() if k[0]==r}
    def ends(net):return {k for k,v in n.items() if v[0]==net}
    assert ends('PC_CLK')=={('U9','5'),('J2','6')}|{(f'U{i}','2') for i in range(10,14)}
    assert ends('OP5')=={('U14','19'),('U22','1'),('U23','1')}
    for i in range(8):
        a=ends(f'ALU_SEL{i}'); b=ends(f'BUS{i}')
        assert {r for r,pin in a}=={f'U{22+i//4}',f'U{24+i//2}'}
        assert {r for r,pin in b}=={f'U{24+i//2}','U30','U31','U32','U33','U34','U42'}
    for i,pin in enumerate(('3','6','8','11','3','6')):
        r='U301' if i<4 else 'U302'; k=(r,pin); net=n[k][0]
        assert n[k][2]=='output' and ends(net)=={k,(f'R{301+i}','1')}
        assert p[f'R{301+i}'][0]==('768R' if i%2==0 else '392R')
    for i in range(309,312):assert p[f'R{i}'][0]=='110R' and n[f'R{i}','2'][0]=='GND'
    c=p|{r:q[r] for r in REFS}
    assert counts(c)=={'ACT':9,'HCT':28,'HC':17,'other':9}
    assert sum(r.startswith('U') and f.startswith('Package_DIP:') for r,(v,f) in c.items())==61
    return c,n


def audit(base,ref,candidate):
    assert candidate==expected(base,ref),'unexpected component or pin delta'


def screen(t,access,skew,launch,m157,m153):
    # Same conditional 25C inputs as #350/#352. Loads/skew are not measured.
    return 4*t-(13 if launch else 28)-39-access-(10.5 if m157 else 29)-(11 if m153 else 34)-20-skew-5


def selftest(base,ref):
    c,n=expected(base,ref); p,_=base; audit(base,ref,(c,n))
    bads=[(c|{r:p[r]},n) for r in ('U9','U22','U24','U301')]
    bads.extend(((c|{'U58':('WRONG',c['U58'][1])},n),(c|{'U14':('WRONG',c['U14'][1])},n),(c,n|{('C56','1'):('+3V3',*n['C56','1'][1:])}),(c,n|{('U9','5'):('WRONG',*n['U9','5'][1:])})))
    for bad in bads:
        try:audit(base,ref,bad)
        except AssertionError:pass
        else:raise AssertionError('negative accepted')
    for t,access,skew,launch,m157,m153 in product((32,50),(55,70),(3,10,21),(False,True),(False,True),(False,True)):
        print('OP5',t,access,skew,launch,m157,m153,screen(t,access,skew,launch,m157,m153))
    assert [screen(50,70,s,False,False,False) for s in (3,10,21)]==[-28,-35,-46]
    assert [screen(50,70,s,True,True,True) for s in (3,10,21)]==[28.5,21.5,10.5]
    assert screen(50,70,21,False,True,True)==-4.5
    assert screen(32,70,3,True,True,True)==-43.5
    # Required white aggregate at lower target, existing 75R receiver and 110R shunt.
    required=1000*.665*(1/75+1/(110*1.01))
    assert required>2*5.2
    print('RGB white aggregate required mA',round(required,3),'HC08 two-output characterization',10.4)
    print('OPEN U9 other KSEL output; HC574 hold; U58 unequal clock loads and duty; raster70; SRAM shutdown; KSEL; reset; PVT; actual RGB and Flash availability. No promotion.')
    print('96 conditional OP5 combinations; eight negative controls rejected')


def generate(base,ref,src,dst):
    c,_=expected(base,ref);p,_=base;assert not dst.exists();shutil.copytree(src,dst);seen=set()
    for path in dst.glob('*.kicad_sch'):
        lines=path.read_text(encoding='utf-8').splitlines(keepends=True)
        for i,line in enumerate(lines):
            if not line.startswith('(symbol (lib_id '):continue
            m=re.search(r'\(property "Reference" "(U\d+)"',line)
            if not m or m[1] not in REFS:continue
            r=m[1];old=f'(property "Value" "{p[r][0]}"';new=f'(property "Value" "{c[r][0]}"'
            assert r not in seen and line.count(old)==1
            lines[i]=line.replace(old,new);seen.add(r)
        path.write_text(''.join(lines),encoding='utf-8')
    assert seen==REFS


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('base',type=Path);ap.add_argument('ref',type=Path)
    g=ap.add_mutually_exclusive_group(required=True);g.add_argument('--generate',nargs=2,type=Path);g.add_argument('--compare',type=Path)
    a=ap.parse_args();b,r=read(a.base),read(a.ref);selftest(b,r)
    if a.generate:generate(b,r,*a.generate)
    else:audit(b,r,read(a.compare));print(MARKER)

if __name__=='__main__':main()
