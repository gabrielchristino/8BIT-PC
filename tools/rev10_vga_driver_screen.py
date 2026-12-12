"""RGB222 driver DC load screen; not nonlinear I-V or fault qualification."""
import argparse
from copy import deepcopy
from itertools import product
from math import inf
from pathlib import Path
import xml.etree.ElementTree as E

# TI SCAS535E (Feb 2025), pp. 4-5, SN74ACT08N:
# 24 mA recommended per output, 50 mA output and 200 mA VCC/GND
# absolute maxima. Absolute maxima are stress limits, never design targets.
MARKER = 'PASS 63 IC VGA driver DC screen 6144 palette cases six controls; physical qualification BLOCKED'
RECOMMENDED = .024
ABS_OUTPUT = .050
ABS_RAIL = .200


def audit(root):
    parts = {c.get('ref'): c.findtext('value') for c in root.findall('./components/comp')}
    assert sum(r.startswith('U') for r in parts) == 63
    assert parts['U301'] == parts['U302'] == 'SN74ACT08N'
    nets = {}
    for n in root.findall('./nets/net'):
        ends = {p.get('ref')+'.'+p.get('pin') for p in n.findall('node')}
        for end in ends:
            assert end not in nets
            nets[end] = ends
    for i,p in enumerate(('U301.3','U301.6','U301.8','U301.11','U302.3','U302.6')):
        r = 'R'+str(301+i)
        assert parts[r] == ('680R' if i%2 else '1300R')
        assert nets[r+'.1'] == {r+'.1',p}
        k = i//2
        a,b = 'R'+str(301+2*k),'R'+str(302+2*k)
        assert nets[r+'.2'] == {a+'.2',b+'.2','J301.'+str(3-k),'TP'+str(304-k)+'.1'}
    for r,p,j in [('R313','U302.8','J301.13'),('R314','U302.11','J301.14')]:
        assert parts[r]=='68R' and nets[r+'.1']=={r+'.1',p} and nets[r+'.2']=={r+'.2',j}
    for r in ('U301','U302'):
        assert 'J1.1' in nets[r+'.14'] and 'J1.2' in nets[r+'.7']


def rgb(code, w, shunt, load, rail):
    # Ideal rail/zero-VOL sources, no series output resistance: resistor
    # load sensitivity, not a prediction or guaranteed bound on device I-V.
    g = [1/x for x in w]
    bits = [(code>>k)&1 for k in range(2)]
    v = rail*sum(g[k]*bits[k] for k in range(2))/(sum(g)+1/shunt+1/load)
    return tuple((rail*bits[k]-v)*g[k] for k in range(2))


def screen():
    total=0
    for name,weights,shunt in [('actual',(1300,680),inf),('hypothetical',(768,392),110)]:
        pin_max=0.; package_source=[0.,0.]; package_sink=[0.,0.]; cases=0
        for rail,a,b,s,load in product((4.75,5.25),(.99,1.01),(.99,1.01),(.99,1.01),(73.5,76.5,inf)):
            currents=[rgb(code,(weights[0]*a,weights[1]*b),shunt*s,load,rail) for code in range(4)]
            for colors in product(range(4),repeat=3):
                c=[i for code in colors for i in currents[code]]
                pin_max=max(pin_max,max(abs(i) for i in c))
                for k,group in enumerate((c[:4],c[4:])):
                    package_source[k]=max(package_source[k],sum(max(0.,i) for i in group))
                    package_sink[k]=max(package_sink[k],sum(max(0.,-i) for i in group))
                cases+=1
        assert cases==3072
        total+=cases
        # Illustrative resistive sync receiver >=1k; not a measured load.
        sync=5.25/(68*.99+1000)
        combined=package_source[1]+2*sync
        print(name,'cases',cases,'RGB pin mA',round(1000*pin_max,6),
              'RGB source U301/U302 mA',[round(i*1000,6) for i in package_source],
              'RGB sink U301/U302 mA',[round(i*1000,6) for i in package_sink],
              'U302 RGB plus two sync high into 1k mA',round(combined*1000,6))
        assert pin_max<RECOMMENDED and sync<RECOMMENDED
        assert max(package_source[0],combined,*package_sink)<ABS_RAIL
    assert total==6144
    # Short is a mathematical stiff-source stress proxy, not a test on hardware.
    for load in (1000,75,0):
        i=5.25/(68*.99+load)
        print('sync load ohm',load,'stiff-source mA',round(i*1000,6),
              'recommended current screen',i<=RECOMMENDED,'absolute output screen',i<=ABS_OUTPUT)
    assert 5.25/(68*.99+75)>RECOMMENDED
    assert 5.25/(68*.99)>ABS_OUTPUT
    print('OPEN actual driver VOH/VOL, independent channel tolerances, dynamic/package total current, sync receiver/load, fault protection, ESD and backfeed.')
    print('No hardware change; no approval of monitor connection or fabrication.')


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('netlist',type=Path)
    root=E.parse(p.parse_args().netlist).getroot(); audit(root)
    for ref,pin in [('U301','3'),('R304','2'),('U302','14'),('J301','13')]:
        m=deepcopy(root)
        for net in m.findall('./nets/net'):
            for node in net.findall('node'):
                if (node.get('ref'),node.get('pin'))==(ref,pin): net.remove(node)
        try: audit(m)
        except (AssertionError,KeyError): pass
        else: raise AssertionError('undetected mutation '+ref+'.'+pin)
    screen(); print(MARKER)


if __name__=='__main__':
    main()
