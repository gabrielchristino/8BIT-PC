"""Schematic decoupling allocation and conditional local transient budget."""
import argparse
from collections import Counter
from copy import deepcopy
from itertools import product
from pathlib import Path
import xml.etree.ElementTree as E

MARKER = 'PASS 63 IC PDN screen 64 supply pin allocations 216 transient proxies six negatives; physical qualification BLOCKED'


def audit(root):
    parts = {c.get('ref'): c for c in root.findall('./components/comp')}
    pins = {}
    supply = set()
    for n in root.findall('./nets/net'):
        for p in n.findall('node'):
            k = p.get('ref'), p.get('pin')
            assert k not in pins, k
            pins[k] = n.get('name')
            if k[0].startswith('U') and p.get('pintype') == 'power_in' and n.get('name') == '+5V':
                supply.add(k)
    chips = {r for r in parts if r.startswith('U')}
    assert len(chips) == 63 and len(supply) == 64
    assert {r for r,p in supply} == chips
    assert {p for r,p in supply if r == 'U58'} == {'11','14'}
    def sheet(r):
        return parts[r].find('sheetpath').get('names')
    def cap(r, rail):
        assert parts[r].findtext('value') == '100nF', r
        assert pins[r,'1'] == rail and pins[r,'2'] == 'GND', r
    # Reference-based proposed placement assignment, not extracted geometry.
    allocated = set()
    for r in chips:
        cs = ['C58','C62'] if r == 'U58' else ['C108' if r == 'U107' else 'C'+r[1:]]
        for c in cs:
            cap(c, '+5V')
            assert sheet(r) == sheet(c) and c not in allocated, (r,c)
            allocated.add(c)
        assert len(cs) == sum(a == r for a,b in supply)
    assert len(allocated) == 64
    all_caps = {r for r in parts if r.startswith('C') and parts[r].findtext('value') == '100nF' and pins.get((r,'1')) == '+5V'}
    assert all_caps - allocated == {'C307','C308'}
    for c in all_caps: cap(c, '+5V')
    cap('C56', '+3V3')
    assert pins['X56','4'] == '+3V3' and pins['X56','2'] == 'GND'
    assert sheet('X56') == sheet('C56')
    return Counter(sheet(r) for r in chips)


def droop_mv(i_ma, rise_ns, duration_ns, cap_nf, l_nh, esr=.05):
    # Sum of L*di/dt, I*ESR and I*t/C sensitivities for an imposed
    # current edge and pulse. Not a transient solver or guaranteed bound.
    assert min(i_ma,rise_ns,duration_ns,cap_nf,l_nh) > 0
    return i_ma*l_nh/rise_ns + i_ma*esr + i_ma*duration_ns/cap_nf


def screen():
    # 100mV illustrative local allocation, not an established rail limit.
    for l in (2,5,10,20):
        values = [droop_mv(i,r,t,c,l) for i,r,t,c in product((10,25,50),(1,2,5),(8,32),(30,50,100))]
        assert len(values) == 54
        print('Local loop nH', l, 'proxy <=100mV', sum(v<=100 for v in values), '/54; range mV', min(values), max(values))
    assert abs(droop_mv(25,2,32,50,5)-79.75)<1e-9
    assert droop_mv(25,2,32,50,20)>100
    print('OPEN actual current edge, bias-dependent C, ESR/ESL, placement, ground bounce and distributed PDN. No hardware change.')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('netlist',type=Path)
    a=p.parse_args()
    root=E.parse(a.netlist).getroot()
    print('ICs by schematic sheet:', sorted(audit(root).items()))
    for ref,pin in (('C58','1'),('C62','2'),('C108','1'),('C56','2'),('U58','14'),('C307','2')):
        m=deepcopy(root)
        for n in m.findall('./nets/net'):
            for node in n.findall('node'):
                if (node.get('ref'),node.get('pin')) == (ref,pin):
                    n.remove(node)
        try: audit(m)
        except (AssertionError,KeyError): pass
        else: raise AssertionError('negative accepted '+ref+'.'+pin)
    screen()
    print(MARKER)


if __name__=='__main__':
    main()
