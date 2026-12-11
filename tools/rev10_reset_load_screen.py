"""Audit reset/SRAM control connectivity and conditional capacitive loads."""
import argparse
from copy import deepcopy
from pathlib import Path
import xml.etree.ElementTree as E

# Exact current 63-IC pin contracts; do not silently accept a changed topology.
CONTRACT = {
    'RUN_N': ('U8.9', 'U10.1 U11.1 U12.1 U13.1 U101.1 U45.1 U45.13 U46.1 U46.13 U47.1 U5.10 U5.4 U54.2 U6.10 U6.4 U7.13 U7.4 U9.1 U9.10'),
    'POR_N': ('U55.9', 'U202.1 U202.13 U230.1 U231.12 U231.9 R51.1'),
    'ATX_POR_A_N': ('U231.8', 'U1.13 U1.4 U2.1 U2.13'),
    'ATX_POR_B_N': ('U231.11', 'U230.13 U3.1 U3.13 U8.1 U8.13'),
    'POWER_GOOD_N': ('U59.1', 'U55.1 U55.13'),
    'FRAME_CLK': ('U3.9', 'U103.11 U45.11 U8.11 U8.3'),
    'POR_STAGE': ('U55.5', 'U55.12'),
    'RAM_CE_N': ('U55.8', 'U40.20'),
    'RAM_WE_N': ('U47.6', 'U40.27'),
    'RAM_OE_N': ('U46.8', 'U40.22'),
    'STORE_OE_N': ('U46.6', 'U42.1'),
    'WRITE_WINDOW_D': ('U49.12', 'U46.2'),
    'READ_WINDOW_D': ('U49.6', 'U46.12'),
    'WE_WINDOW_D': ('U48.6', 'U47.2'),
}


def audit(root):
    nets = {}
    for net in root.findall('./nets/net'):
        name = net.get('name').rsplit('/', 1)[-1]
        nets.setdefault(name, []).append({p.get('ref')+'.'+p.get('pin'): p.get('pintype') for p in net.findall('node')})
    for name, (driver, sinks) in CONTRACT.items():
        expected = {p: 'passive' if p == 'R51.1' else 'input' for p in sinks.split()}
        expected[driver] = 'output'
        if nets.get(name) != [expected]:
            raise ValueError(f'pin contract {name}')
    parts = {c.get('ref'): c.findtext('value') for c in root.findall('./components/comp')}
    for ref in ('U8', 'U55', 'U45', 'U46', 'U47'):
        if parts.get(ref) != 'SN74ACT74N':
            raise ValueError(f'part {ref}')
    if parts.get('R51') != '1k' or parts.get('U40') != 'AS7C256C-15PCN':
        raise ValueError('POR load or SRAM part')
    if set(nets.get('U51_OE_BASE', [{}])[0]) != {'R51.2', 'R52.1', 'Q51.2'}:
        raise ValueError('POR resistor load path')
    return nets


def negatives(root):
    for name, pin in [('RUN_N', 'U47.1'), ('RAM_WE_N', 'U40.27'), ('RAM_CE_N', 'U40.20'), ('POR_N', 'R51.1'), ('FRAME_CLK', 'U8.11')]:
        mutant = deepcopy(root)
        net, = [n for n in mutant.findall('./nets/net') if n.get('name').rsplit('/', 1)[-1] == name]
        node, = [p for p in net.findall('node') if p.get('ref')+'.'+p.get('pin') == pin]
        net.remove(node)
        try:
            audit(mutant)
        except ValueError as exc:
            assert str(exc) == f'pin contract {name}'
        else:
            raise AssertionError(f'undetected mutation {name}')


def screen(nets):
    # Sensitivity only: uniform input capacitance and lumped routing/adapter overhead.
    # 50 pF is an ACT reference timing fixture, not a maximum allowable load.
    for name in ('RUN_N', 'POR_N', 'ATX_POR_A_N', 'ATX_POR_B_N', 'FRAME_CLK'):
        count = list(nets[name][0].values()).count('input')
        values = [count*c+extra for c in (3, 5, 8, 10) for extra in (5, 10, 15, 25)]
        print(f'{name}: {count} inputs; {min(values)}..{max(values)} pF; {sum(v<=50 for v in values)}/16 within 50 pF reference')
        if name == 'RUN_N':
            assert count == 19 and min(values) == 62 and max(values) == 215
            assert not any(v <= 50 for v in values)
            print('RUN_N: maximum uniform input proxy at 5/10/15/25 pF overhead:', ', '.join(f'{(50-x)/count:.2f}' for x in (5, 10, 15, 25)), 'pF')
    print('POR_N additionally drives R51=1k transistor base path; stiff-source upper proxy 5.25/1000=5.25 mA (not actual current).')
    print('SRAM async clear endpoints: U45.1/U45.13/U46.1/U46.13/U47.1; CE separate on U55.8.')
    print('No reset slew, recovery/removal, WE pulse or hardware qualification inferred from capacitance alone.')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('netlist', type=Path)
    a = p.parse_args()
    root = E.parse(a.netlist).getroot()
    screen(audit(root))
    negatives(root)
    print('PASS 63 IC reset load screen 14 pin contracts 19 RUN_N inputs five negatives; physical qualification BLOCKED')


if __name__ == '__main__':
    main()
