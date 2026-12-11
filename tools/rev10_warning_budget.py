"""External warning lead screen for 63-IC candidate; not source qualification."""
import argparse
from copy import deepcopy
from itertools import product
from pathlib import Path
import xml.etree.ElementTree as E

# Historical engineering allocations, not measured drain bounds:
# simulation/video/test_atx_capture_contract.py: 1320 ns drain, 3320 ns
# warning window to an emergency threshold. Here use only the weaker
# necessary window to the CDC floor plus 10 mV reserve.
FLOOR = 4.76
TARGETS = (1.32, 3.32)
LEADS = (0, 1, 2, 5, 10)
CONTRACT = {
    'ATX_PG_RAW': 'J60.1 R60.1 U105.9',
    'ATX_PG_BAD': 'U105.11 U105.8 U230.3',
    'ATX_PG_CLEAN': 'U105.10 U54.12',
    'ATX_FAULT_N': 'U230.6 U54.13',
    'ATX_PERMIT': 'U230.12 U54.11',
    'ATX_QUAL': 'U230.9 U231.2 U231.5',
    'ATX_REQ_N': 'U231.3 U8.2',
    'ATX_ADMIT': 'U231.6 U54.10',
    'POWER_GOOD_N': 'U59.1 U55.1 U55.13',
    'RAM_CE_N': 'U55.8 U40.20',
}


def audit(root):
    parts = {c.get('ref'): c.findtext('value') for c in root.findall('./components/comp')}
    assert sum(k.startswith('U') for k in parts) == 63
    assert parts['U58'] == 'CDC328AD' and parts['U59'] == 'MCP100-475DI/TO'
    assert parts['U105'] == 'SN74HCT14N' and parts['U230'] == 'SN74ACT74N'
    assert parts['R60'] == '47k'
    nets = {n.get('name'): {p.get('ref')+'.'+p.get('pin') for p in n.findall('node')} for n in root.findall('./nets/net')}
    for n, endpoints in CONTRACT.items():
        assert nets[n] == set(endpoints.split()), n
    assert {'U230.11'} <= nets['PH2'] and {'U8.3', 'U8.11'} <= nets['FRAME_CLK']
    assert {'R60.2', 'J60.2'} <= nets['GND']
    caps = [parts[k[:-2]] for k in nets['+5V'] if k.startswith('C') and k.endswith('.1')]
    assert sorted(caps) == sorted(['100nF']*66+['4.7uF']*6+['22uF'])
    return 56.8


def hold(v, current, cap, resistance):
    return max(0, v-FLOOR-current*resistance)*cap/current


def screen(cap):
    corners = list(product((4.9,5.,5.1),(.25,.5,1.,1.5),(.5,.8,1.),(0,.05,.1)))
    holds = [hold(v,i,cap*f,r) for v,i,f,r in corners]
    assert len(holds) == 108 and min(holds) == 0
    for target in TARGETS:
        counts = [sum(h+lead >= target for h in holds) for lead in LEADS]
        print(f'Necessary {target:g} us window: lead {LEADS} us -> {counts}/108')
        print(f'Worst required advance before source loss: {max(max(0,target-h) for h in holds):g} us')
        assert counts == sorted(counts) and counts[-2:] == [108,108]
        assert counts[0] < 108
    assert hold(4.9,1.5,cap*.5,.1) == 0
    assert hold(4.9,1,cap*.5,.05) < 3.32
    assert hold(4.9,1,cap*.5,.05)+1 >= 3.32
    print('Lead means an already valid, retained low warning while the source remains regulated; not a USB or ATX guarantee.')
    print('Missing warning, stopped clock, local short, actual emergency threshold and data validity are not qualified by this window.')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('netlist', type=Path)
    a = p.parse_args()
    root = E.parse(a.netlist).getroot()
    screen(audit(root))
    for name, endpoint in [('ATX_PG_RAW','J60.1'),('ATX_FAULT_N','U230.6'),('ATX_QUAL','U230.9'),('ATX_ADMIT','U54.10'),('RAM_CE_N','U40.20')]:
        mutant = deepcopy(root)
        net, = [n for n in mutant.findall('./nets/net') if n.get('name') == name]
        pin, = [p for p in net.findall('node') if p.get('ref')+'.'+p.get('pin') == endpoint]
        net.remove(pin)
        try:
            audit(mutant)
        except AssertionError as exc:
            assert str(exc) == name
        else:
            raise AssertionError('undetected topology mutation '+name)
    print('PASS 63 IC external warning screen 10 net contracts 108 rail corners five leads two targets five negatives; physical qualification BLOCKED')


if __name__ == '__main__':
    main()
