"""Conditional screen on #352 full PTH netlist; no hardware signoff.
Usage: python local_zero_act_screen.py <netlist.xml>
TI SN74HC08 at 4.5 V/25 C: VOH min 3.98 V at -4 mA, VOL max .26 V at 4 mA.
Gigatron manual: 750/1500 ohms HC/HCT DAC. Model is ideal sources or
explicit output-resistance hypotheses, not a bounded nonlinear I-V model.
"""
from itertools import product
from math import inf, log
from pathlib import Path
import sys
from xml.etree import ElementTree as ET


def read(path):
    root=ET.parse(path).getroot()
    parts={c.get('ref'):(c.findtext('value'),c.findtext('footprint')) for c in root.findall('./components/comp')}
    pins={}
    for net in root.findall('./nets/net'):
        for node in net.findall('node'):
            k=(node.get('ref'),node.get('pin')); assert k not in pins
            pins[k]=(net.get('name'),node.get('pinfunction'),node.get('pintype'))
    return parts,pins


def audit(parts,pins):
    assert len(parts)==212 and len(pins)==1436
    assert sum(r.startswith('U') for r in parts)==63
    assert not any('74ACT' in v for r,(v,_) in parts.items() if r.startswith('U'))
    def ends(net):return {k for k,v in pins.items() if v[0]==net}
    assert ends('PC_STEP')=={('U54','6'),('U9','2')}
    assert ends('PC_CLK')=={('U9','5'),('J2','6')}|{(f'U{i}','2') for i in range(10,14)}
    assert pins['U54','4'][0]=='PH4' and pins['U4','6'][0]=='PH3'
    assert pins['U9','3'][0]=='CLK_SRAM'
    assert pins['U42','11'][0]=='V_CLK' and pins['U201','4'][0]=='PH4'
    for r in ('U5','U6','U7'):
        assert pins[r,'3'][0]=='CLK_CAPTURE'
    for i,pin in enumerate(('3','6','8','11','3','6')):
        r='U301' if i<4 else 'U302'; k=(r,pin)
        assert parts[r][0]=='SN74HC08N'
        assert ends(pins[k][0])=={k,(f'R{301+i}','1')}
        assert parts[f'R{301+i}'][0]==('768R' if i%2==0 else '392R')
    for i in range(3):
        s=f'R{309+i}';d=f'D{301+i}'
        assert parts[s][0]=='110R' and pins[s,'2'][0]=='GND'
        assert pins[s,'1'][0]==pins[d,'1'][0]==pins['J301',str(i+1)][0]
    for i,p in enumerate(('1','2','3','13','14')):
        r=f'D{301+i}'
        assert parts[r][0]=='TPD1E05U06DYAR' and pins[r,'1'][0]==pins['J301',p][0] and pins[r,'2'][0]=='GND'


def timing(gain,skew,access=70):
    # Prior OP5 budget 200 ns, room25 all HC/HCT. Hypothetical capture delay.
    # Next PC update at 250 ns nominal; no credit for min clk->Q or ROM.
    # This is ONLY the PC-origin hold guard; ALU feedback and control remain open.
    setup=200+gain-28-39-access-29-34-20-skew-5
    hold=50-gain-5-1-skew-5
    return setup,hold


def dac(code,rail,rl,rm,shunt,load,ro):
    # Two ideal voltage sources with explicit equal series resistance.
    r=(rl+ro,rm+ro); b=(code&1,(code>>1)&1)
    g=[1/x for x in r]
    v=rail*sum(x*y for x,y in zip(b,g))/(sum(g)+1/shunt+1/load)
    i=tuple((rail*x-v)/z*1000 for x,z in zip(b,r))
    return v,i


def run(path):
    p,n=read(path);audit(p,n)
    for pp,nn in ((p|{'U9':('SN74ACT74N',p['U9'][1])},n),(p,n|{('U54','4'):('PH3',*n['U54','4'][1:])}),(p,n|{('U42','11'):('PH0',*n['U42','11'][1:])}),(p,n|{('D305','2'):('+5V',*n['D305','2'][1:])})):
        try:audit(pp,nn)
        except AssertionError:pass
        else:raise AssertionError('bad topology accepted')
    for s in (3,10,21):
        feasible=[]
        for gain in range(51):
            a,b=timing(gain,s)
            if a>=0 and b>=0:feasible.append(gain)
        print('skew',s,'ns; conditional integer gain feasible',feasible,'at 0/25/35/50',[(x,timing(x,s)) for x in (0,25,35,50)])
    assert timing(0,3)==(-28,36)
    assert timing(35,3)==(7,1)
    assert timing(50,3)==(22,-14)
    assert not any(min(timing(x,10))>=0 for x in range(51))
    print('153 timing combinations, no implemented retiming or proven hold')
    for label,rl,rm,shunt in [('current',768,392,110),('Gigatron',1500,750,inf),('original',1300,680,inf)]:
        results=[]
        for rail,load,ro,a,b,code in product((4.75,5,5.25),(73.5,75,76.5),(0,50,130),(.99,1.01),(.99,1.01),range(4)):
            v,i=dac(code,rail,rl*a,rm*b,shunt,load,ro);results.append((code,v,i))
        white=[v for c,v,i in results if c==3]
        peak=max(abs(x) for c,v,i in results for x in i)
        print(label,len(results),'white mV min/max',round(1000*min(white),2),round(1000*max(white),2),'peak pin mA',round(peak,3),'ideal 5V white',dac(3,5,rl,rm,shunt,75,0))
    assert .65<dac(3,5,1500,750,inf,75,0)[0]<.66
    # Even perfect balance at existing 0.665V lower goal needs >8mA at 75 ohm.
    assert 1000*.665/75>2*4
    print('white minimum aggregate into 75R mA',1000*.665/75)
    # First-order lumped RC screen (not ESD or cable transmission-line simulation).
    for c in (.5,50,100,500,1000):
        print('TVS pF',c,'RGB t90 ns',round(log(10)*(1/(1/75+1/500))*c/1000,3),'sync t90 ns',round(log(10)*330*c/1000,3))
    print('PASS local topology and arithmetic, four negative controls; electrical qualification BLOCKED')

if __name__=='__main__':run(Path(sys.argv[1]))
