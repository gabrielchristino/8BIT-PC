"""Conditional sync series resistance screen; no fault or receiver qualification."""
import argparse
from copy import deepcopy
from itertools import product
from math import log
from pathlib import Path
import xml.etree.ElementTree as E

MARKER = 'PASS 63 IC VGA sync series screen 216 RC corners six controls; physical qualification BLOCKED'
# TI SCAS535E p.5: conservative 3.7V/0.5V endpoints from 24mA tests
# at 4.5V/5.5V. Use as proxy, not a nonlinear or dynamic driver model.
# Receiver thresholds and 100ns crossing allocation are illustrative.
HIGH, LOW, VIH, VIL = 3.7, .5, 2.1, .7


def audit(root):
    parts = {c.get('ref'): c.findtext('value') for c in root.findall('./components/comp')}
    assert sum(r.startswith('U') for r in parts)==63
    assert parts['U302']=='SN74ACT08N'
    nets = {}
    for n in root.findall('./nets/net'):
        ends = {p.get('ref')+'.'+p.get('pin') for p in n.findall('node')}
        for end in ends:
            assert end not in nets
            nets[end] = ends
    for r,p,j in [('R313','U302.8','J301.13'),('R314','U302.11','J301.14')]:
        assert parts[r]=='68R'
        assert nets[r+'.1']=={r+'.1',p} and nets[r+'.2']=={r+'.2',j}
    assert 'J1.1' in nets['U302.14'] and 'J1.2' in nets['U302.7']


def crossing(series, rout, load, cap):
    # Resistive receiver to ground plus lumped capacitance, initially
    # settled. Ignores distributed cable, reflection, skew and actual edges.
    assert min(series,load,cap)>0 and rout>=0
    r=series+rout
    hi=HIGH*load/(r+load); lo=LOW*load/(r+load)
    tau=r*load/(r+load)*cap/1000  # ns (ohm*pF / 1000)
    if not lo<VIL<VIH<hi:
        return hi,lo,float('inf'),float('inf')
    return hi,lo,tau*log((hi-lo)/(hi-VIH)),tau*log((hi-lo)/(VIL-lo))


def fault_proxy(nominal):
    # Ideal stiff 5.25V across minimum resistance, not measured driver
    # current or permission to short a real output. Resistor rating open.
    r=.99*nominal
    return 5.25/r,5.25**2/r


def screen():
    total=0
    for nominal in (68,150,220,240,330,470):
        rows=[crossing(nominal*tol,rout,load,cap) for tol,rout,load,cap in product(
            (.99,1.01),(0,26.7),(1000,2000,10000),(30,100,400))]
        total+=len(rows)
        current,power=fault_proxy(nominal)
        count=sum(max(row[2:])<=100 for row in rows)
        normal=[row for row,cap in zip(rows,[cap for _,_,_,cap in product((.99,1.01),(0,26.7),(1000,2000,10000),(30,100,400))]) if cap<=100]
        print('SYNC series ohm',nominal,'corners',len(rows),'RC <=100ns',count,
              'normal max crossing ns',round(max(max(row[2:]) for row in normal),6),
              'fault proxy mA/mW',round(current*1000,6),round(power*1000,6))
        if nominal==240:
            assert current<.024 and all(max(row[2:])<=100 for row in normal)
    assert total==216
    # Two numerical overload controls; topology mutations below are four.
    assert fault_proxy(68)[0]>.050
    assert fault_proxy(220)[0]>.024
    print('OPEN actual receiver thresholds/impedance, cable propagation, nonlinear I-V, resistor power/temperature, opposite-rail fault, ESD and unpowered backfeed.')
    print('240ohm is a conditional study candidate; no schematic change, no short test or monitor connection approval.')


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('netlist',type=Path)
    root=E.parse(p.parse_args().netlist).getroot(); audit(root)
    for ref,pin in [('R313','1'),('R314','2'),('J301','13'),('U302','14')]:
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
