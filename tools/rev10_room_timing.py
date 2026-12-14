"""Room-temperature sensitivity screen, not a qualified hardware design.
Gigatron operating envelope: https://gigatronttl.eu/posts/482.html
Clock phase example: https://gigatronttl.eu/posts/160.html
TI limits at 4.5 V, 50 pF (where specified), 25 C vs -40..85 C:
SN74HCT74 SCLS169G pp5-6, CD74HCT161 SCHS154D p8,
CD74HCT157 SCHS153C p5, CD74HCT153 SCHS151C p5,
SN74HC574 SCLS148H p5. 25 C is a single characterization point,
not a guarantee across 18..27 C. Route/skew remain hypotheses.
"""
from itertools import product
from pathlib import Path
from sys import argv
from xml.etree import ElementTree as ET

# HCT74 CQ/setup/pulse/fmax, HCT161 CQ, HCT157 select,
# worst HCT153 data arc, HC574 setup. HC574 hold stays 5 ns.
PROFILES={'wide':(35,15,23,22,49,36,43,25),
          'room25':(28,12,18,27,39,29,34,20)}

def inspect(path):
    root=ET.parse(path).getroot()
    parts={c.get('ref'):c.findtext('value') for c in root.findall('./components/comp')}
    assert sum(r.startswith('U') for r in parts)==63
    assert all(parts[r]=='CD74HCT157E' for r in ('U22','U23'))
    assert all(parts[r]=='CD74HCT153E' for r in ('U24','U25','U26','U27'))
    assert all(parts[r]=='SN74HCT74N' for r in ('U1','U2','U3','U9'))
    assert parts['U14']=='SST39SF020A-55-4I-NHE'
    nets={net.get('name'):{(n.get('ref'),n.get('pin'),n.get('pintype')) for n in net.findall('node')} for net in root.findall('./nets/net')}
    assert nets['OP5']=={('U14','19','output'),('U22','1','input'),('U23','1','input')}
    for i in range(8):
        alu=nets[f'ALU_SEL{i}']; bus=nets[f'BUS{i}']
        assert {r for r,p,k in alu if k=='output'}=={f'U{22+i//4}'}
        assert {r for r,p,k in alu if k=='input'}=={f'U{24+i//2}'}
        assert {r for r,p,k in bus if k=='output'}=={f'U{24+i//2}'}
        sinks={r for r,p,k in bus if k=='input'}
        assert sinks=={'U30','U31','U32','U33','U34','U42'}
        assert all(parts[r]=='SN74HC574N' for r in sinks)
    # 6 x 10 pF maximum input capacitance alone exceeds the 50 pF fixture.
    # Actual capacitance and slew have to be measured, not extrapolated.
    print('BUS: six HC574 inputs per bit, 60 pF sum of input maxima plus wiring; 50 pF conditional only')

def screen(profile,t,skew,route,access,act_launch):
    cq,su,pulse,fmax,counter,m157,m153,setup=PROFILES[profile]
    launch=13 if act_launch else cq
    return {'op5':4*t-launch-counter-access-m157-m153-setup-skew-route,
            'ring':t-cq-su-1-skew-route,
            'raw_pulse':.45*t-pulse,
            'fmax_margin_mhz':fmax-1000/t,
            'hc574_hold_zero_min':-5-1}

def main(path):
    inspect(path)
    for profile,t,skew,access,act in product(PROFILES,(32,50),(3,10,21),(55,70),(False,True)):
        print(profile,t,skew,access,'ACT launch' if act else 'HCT launch',screen(profile,t,skew,5,access,act))
    assert screen('wide',50,21,5,55,True)['op5']==-47
    assert screen('room25',50,3,5,55,True)['op5']==2
    assert screen('room25',50,3,5,55,False)['op5']==-13
    assert screen('room25',50,21,5,55,True)['op5']==-16
    assert screen('room25',50,3,5,70,True)['op5']==-13
    assert screen('room25',32,3,5,55,True)['op5']==-70
    assert screen('room25',50,3,5,55,False)['ring']==1
    assert screen('room25',32,3,5,55,False)['ring']==-17
    assert screen('room25',32,3,5,55,False)['raw_pulse']<0
    assert screen('room25',32,3,5,55,False)['fmax_margin_mhz']<0
    assert screen('room25',50,3,5,55,True)['hc574_hold_zero_min']==-6
    print('PASS room timing sensitivity 48 scenarios; electrical qualification BLOCKED')

if __name__=='__main__': main(Path(argv[1]))
