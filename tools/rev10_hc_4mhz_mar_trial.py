"""Isolated U33 low address HC574 trial; no electrical promotion.
SCLS148H pp5-6: HC574 25ns setup, 5ns hold, 45ns max tCQ, 20ns
pulse at 4.5V/50pF. Existing SRAM/ABTH/ACT153 allocations from
rev10_dip_trial and verify_rev9_integrated; ideal clock phase proxies.
"""
import argparse
from pathlib import Path
import shutil
import xml.etree.ElementTree as E
from collections import Counter

OLD='SN74ACT574N'
NEW='SN74HC574N'
MARKER='PASS mixed 4MHz U33 HC trial 15 replacements 63 ICs six negatives; hold qualification BLOCKED'


def read(path):
    root=E.parse(path).getroot()
    p={c.get('ref'):(c.findtext('value'),c.findtext('footprint')) for c in root.findall('./components/comp')}
    n={(a.get('ref'),a.get('pin')):(net.get('name'),a.get('pinfunction'),a.get('pintype')) for net in root.findall('./nets/net') for a in net.findall('node')}
    return p,n


def counts(p):
    return Counter('ACT' if '74ACT' in v else 'HCT' if '74HCT' in v else 'HC' if '74HC' in v else 'other' for r,(v,f) in p.items() if r.startswith('U'))


def expected(base):
    p,n=base
    assert len(p)==212 and len(n)==1432 and counts(p)=={'ACT':36,'HC':10,'HCT':7,'other':10}
    assert p['U33']==(OLD,'Package_DIP:DIP-20_W7.62mm')
    assert p['U34'][0]==p['U42'][0]==OLD
    assert p['U40'][0]=='AS7C256C-15PCN' and p['U51'][0]=='SN74ABTH245N'
    assert p['U16'][0]=='SN74HCT00N' and p['U213'][0]=='CD74HCT273E'
    assert p['X56'][0]=='SG-8101CA 20.000000MHz TCHPB (experimental)'
    def branch(sig,keys):
        actual={k for k,v in n.items() if v[0]==sig}
        assert actual==set(keys),(sig,actual)
    for i,a in enumerate((10,9,8,7,6,5,4,3)):
        branch(f'MAR_L{i}',{('U33',str(19-i)),('U40',str(a))})
        mux=f'U{24+i//2}';assert p[mux][0]=='CD74ACT153E'
        branch(f'BUS{i}',{(mux,str((7,9)[i%2])),*((r,str(2+i)) for r in ('U30','U31','U32','U33','U34','U42'))})
    branch('CLK_MAR_L',{('U6','8'),('U33','11'),('J4','4')})
    branch('RAM_WE_N',{('U47','6'),('U40','27')})
    branch('RAM_OE_N',{('U46','8'),('U40','22')})
    branch('RAM_CE_N',{('U55','8'),('U40','20')})
    assert n['U33','1'][0]==n['U33','10'][0]=='GND' and n['U33','20'][0]=='+5V'
    return p|{'U33':(NEW,p['U33'][1])},n


def budget(t,skew=21,route=5):
    # PH4 previous -> PH2 WE assertion 3T; -> PH3 end 4T.
    # Address-only screen, not complete write-data/enable timing.
    arrival=13+45+skew+route
    return {'address_before_we':3*t-arrival,
            'address_before_we_end':4*t-arrival-12,
            'address_hold_after_we':t-13-skew-route,
            'next_read_address_path_setup':5*t-arrival-15-3.9-16.4-25-route-1,
            'bus_setup_proxy':4*t-13-49-55-21.5-25-skew-route,
            'same_edge_hold_zero_min':-5-1,
            'nominal_pulse':t-20}


def audit(base,candidate):
    assert candidate==expected(base),'unexpected model, footprint or net delta'
    assert counts(candidate[0])=={'ACT':35,'HC':11,'HCT':7,'other':10}


def selftest(base):
    p,n=expected(base);audit(base,(p,n))
    for bad in ((p|{'U33':base[0]['U33']},n),(p|{'U34':(NEW,p['U34'][1])},n),
                (p|{'U42':(NEW,p['U42'][1])},n),
                (p,n|{('U33','19'):n['U33','18']}),
                (p,n|{('U40','27'):('WRONG',*n['U40','27'][1:])})):
        try:audit(base,bad)
        except AssertionError:pass
        else:raise AssertionError('negative accepted')
    b=budget(50)
    assert all(v>0 for k,v in b.items() if k!='same_edge_hold_zero_min')
    assert b['same_edge_hold_zero_min']==-6 and budget(32)['bus_setup_proxy']<0
    assert budget(50,skew=40)['bus_setup_proxy']<0
    print('U33 HC574 conditional 50ns:',b)
    print('U33 HC574 conditional 32ns:',budget(32))
    print('BUS proxy 10+6*8=58pF exceeds 50pF timing fixture; one SRAM address input per U33 output')
    print('OPEN same-edge hold: at least 6ns minimum feedback delay required with 1ns guard and zero relative skew; add actual skew. This is lack of proof, not a measured violation.')
    print('Retain ACT U33 reference until hold, loads, SRAM full timing and mixed DC qualified; U30-32 HC574 hold also open.')


def generate(base,src,dst):
    expected(base);assert not dst.exists();shutil.copytree(src,dst);seen=0
    for path in dst.glob('*.kicad_sch'):
        lines=path.read_text(encoding='utf-8').splitlines(keepends=True)
        for i,line in enumerate(lines):
            if line.startswith('(symbol (lib_id ') and '(property "Reference" "U33"' in line:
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
