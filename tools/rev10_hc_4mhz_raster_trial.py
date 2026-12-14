"""Separate U213 HCT273 experiment on the 4 MHz mixed-family candidate.
Limits/proxies reused from rev10_hc_4mhz_trial, rev10_u103_hct_trial
(SCHS174D) and rev10_raster67_electrical_screen. No physical signoff.
"""
import argparse
from pathlib import Path
import shutil
from collections import Counter
from xml.etree import ElementTree as ET

OLD='CD74ACT273E'
NEW='CD74HCT273E'
MARKER='PASS mixed 4MHz U213 HCT trial 13 replacements 63 ICs six negatives; electrical qualification BLOCKED'
OUT={2:('Q0_LINE',('U205',7),('U206',7),('U207',7),('U221',1)),
     5:('Q1_H_CARRY',('U204',7)),6:('V_LOAD_N',('U205',9),('U206',9),('U207',9)),
     9:('Q3_V_CARRY',('U206',10)),12:('Q4_V_CARRY',('U207',10)),
     15:('Q5_HSYNC',('U105',13)),16:('Q6_VSYNC',('U221',4)),
     19:('VGA_VISIBLE',('TP203',1),('U48',12),('U49',11))}


def read(path):
    root=ET.parse(path).getroot()
    p={c.get('ref'):(c.findtext('value'),c.findtext('footprint')) for c in root.findall('./components/comp')}
    n={}
    for net in root.findall('./nets/net'):
        for a in net.findall('node'):
            k=a.get('ref'),int(a.get('pin')) if a.get('pin').isdigit() else a.get('pin')
            assert k not in n
            n[k]=(net.get('name'),a.get('pinfunction'),a.get('pintype'))
    return p,n


def counts(p):
    return Counter('ACT' if '74ACT' in v else 'HCT' if '74HCT' in v else 'HC' if '74HC' in v else 'other' for r,(v,f) in p.items() if r.startswith('U'))


def expected(base):
    p,n=base
    assert len(p)==212 and len(n)==1432 and counts(p)=={'ACT':38,'HC':10,'HCT':5,'other':10}
    assert p['U213']==(OLD,'Package_DIP:DIP-20_W7.62mm')
    assert p['U212'][0]=='SST39SF020A-55-4I-NHE'
    assert p['X56'][0]=='SG-8101CA 20.000000MHz TCHPB (experimental)'
    assert all(p[f'U{i}'][0]=='CD74HC161E' for i in range(203,208))
    assert p['U201'][0]=='CD74ACT244E' and p['U202'][0]=='SN74ACT74N' and p['U221'][0]=='SN74ACT00N'
    def branch(src,sig,sinks):
        net=n[src][0]
        assert net.rsplit('/',1)[-1]==sig
        assert {k for k,v in n.items() if v[0]==net}=={src,*sinks},sig
    for i,(a,b) in enumerate(zip((13,14,15,17,18,19,20,21),(3,4,7,8,13,14,17,18))):
        branch(('U212',a),f'LUT_D{i}',{('U213',b)})
    for q,(sig,*sinks) in OUT.items():
        branch(('U213',q),sig,sinks)
        # Conservative sensitivity: 10pF route + 10pF per endpoint,
        # including the probe pad. Reference 50pF is not a measured load.
        assert 10+10*len(sinks)<=50
    branch(('U201',12),'SAMPLE_CLK',{('U213',11)})
    branch(('U201',3),'RST_B_N',{('U204',1),('U207',1),('U213',1)})
    return p|{'U213':(NEW,p['U213'][1])},n


def budget(t,skew=21,route=5):
    # PH4->PH2: 3 phases; PH2->PH4: 2 phases.
    # HCT273 max tCQ38/setup15/hold3/recovery13/pulse25 ns,
    # HC161 max tCQ46, feedback setup allocation15 ns.
    return {'decode_setup':3*t-46-55-15-skew-route-1,
            'feedback_setup':2*t-38-9.5-15-skew-route-1,
            'decode_hold_zero_min':2*t-skew-3-1,
            'reset_recovery':2*t-13-10-route-skew-13-1,
            'nominal_clock_pulse':t-25}


def audit(base,candidate):
    assert candidate==expected(base),'unexpected model, footprint or pin delta'
    assert counts(candidate[0])=={'ACT':37,'HC':10,'HCT':6,'other':10}


def selftest(base):
    p,n=expected(base);audit(base,(p,n))
    for bad in ((p|{'U213':base[0]['U213']},n),
                (p|{'U213':('CD74HC273E',p['U213'][1])},n),
                (p|{'U202':('SN74HCT74N',p['U202'][1])},n),
                (p,n|{('U213',11):('WRONG',*n['U213',11][1:])}),
                (p,n|{('U213',2):n['U213',5]})):
        try:audit(base,bad)
        except AssertionError:pass
        else:raise AssertionError('negative accepted')
    assert min(budget(50).values())>0 and budget(50)['decode_setup']==7
    assert budget(50)['feedback_setup']==10.5 and budget(32)['decode_setup']<0
    assert budget(50,skew=30)['decode_setup']<0 # sixth negative condition
    print('U213 HCT273 conditional 50ns:',budget(50))
    print('U213 HCT273 conditional 32ns:',budget(32))
    print('Output load proxy max',max(10+10*(len(v)-1) for v in OUT.values()),'pF; no extra load reserve on Q0_LINE')
    print('OPEN actual PVT, mixed-family levels, clock pulse, probe, reset, receiver and analog DAC settling. No promotion.')


def generate(base,src,dst):
    expected(base);assert not dst.exists();shutil.copytree(src,dst);seen=0
    for path in dst.glob('*.kicad_sch'):
        lines=path.read_text(encoding='utf-8').splitlines(keepends=True)
        for i,line in enumerate(lines):
            if line.startswith('(symbol (lib_id ') and '(property "Reference" "U213"' in line:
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
