"""Conditional rail hold-up screen for actual 63-IC candidate; not signoff."""
import argparse
from collections import Counter
from copy import deepcopy
from itertools import product
from pathlib import Path
import xml.etree.ElementTree as E

MARKER = 'PASS 63 IC power hold screen 73 rail capacitors 324 proxy corners five topology negatives; physical qualification BLOCKED'
FLOOR = 4.75  # CDC328AD SCAS327B recommended operating minimum
TRIPS = (4.50, 4.625, 4.75)  # MCP100-475 DS11187F p2 min/typ/max


def audit(root):
    parts = {c.get('ref'): c.findtext('value') for c in root.findall('./components/comp')}
    pins = {}
    for net in root.findall('./nets/net'):
        for p in net.findall('node'):
            k = p.get('ref'), p.get('pin')
            assert k not in pins, k
            pins[k] = net.get('name')
    assert sum(k.startswith('U') for k in parts) == 63
    assert parts['U59'] == 'MCP100-475DI/TO' and parts['U58'] == 'CDC328AD'
    assert parts['U40'] == 'AS7C256C-15PCN'
    assert parts['U57'] == 'MCP1825S-3302E/AB'
    for k, n in {('U59','1'):'POWER_GOOD_N', ('U59','2'):'+5V', ('U59','3'):'GND', ('U58','11'):'+5V', ('U58','14'):'+5V', ('U55','1'):'POWER_GOOD_N', ('U55','13'):'POWER_GOOD_N', ('J60','1'):'ATX_PG_RAW', ('J60','2'):'GND', ('U105','9'):'ATX_PG_RAW', ('R60','1'):'ATX_PG_RAW', ('R60','2'):'GND', ('U57','1'):'+5V', ('U57','3'):'+3V3', ('J1','1'):'+5V'}.items():
        assert pins[k] == n, k
    for n, expected in (('+5V',Counter({'100nF':66,'4.7uF':6,'22uF':1})), ('+3V3',Counter({'100nF':1,'4.7uF':2}))):
        caps = [r for r in parts if r.startswith('C') and pins.get((r,'1')) == n]
        assert all(pins[r,'2'] == 'GND' for r in caps)
        assert Counter(parts[r] for r in caps) == expected
    return 66*.1+6*4.7+22


def negatives(root):
    for ref, pin in (('U59','2'), ('U58','11'), ('C63','1'), ('C60','2'), ('J60','1')):
        m = deepcopy(root)
        for net in m.findall('./nets/net'):
            for p in net.findall('node'):
                if (p.get('ref'),p.get('pin')) == (ref,pin):
                    net.remove(p)
                    break
        try:
            audit(m)
        except (AssertionError, KeyError):
            pass
        else:
            raise AssertionError(f'negative accepted {ref}.{pin}')


def hold_us(v, current, cap_uf, series_r):
    # Isolated equivalent capacitor, constant I, instantaneous I*R step.
    # No source backfeed, ESL, regulator dynamics or distributed PDN modeled.
    return max(0, v-FLOOR-current*series_r)*cap_uf/current


def screen(cap):
    assert abs(cap-56.8)<1e-9
    assert all(v<=FLOOR for v in TRIPS)
    print('MCP100-475 trip min/typ/max V:', TRIPS, 'vs CDC floor', FLOOR)
    print('Warning headroom V:', tuple(v-FLOOR for v in TRIPS))
    print('MCP100 detect-to-reset 10 us typical only; no maximum specified in table; not an early-warning guarantee.')
    print('AS7C256C-15: tWP 10 ns, tCW/tAW 12 ns, tDW 8 ns; CE or WE can end write; full valid data interval still required.')
    # These are hypothetical durations, NOT established drain or supervisor bounds.
    corners=list(product((4.9,5.,5.1),(.25,.5,1.,1.5),(.5,.8,1.),(0,.05,.1),(.32,1.,10.)))
    assert len(corners)==324
    for duration in (.32,1.,10.):
        group=[hold_us(v,i,cap*f,r)-t for v,i,f,r,t in corners if t==duration]
        print(f'Isolated-cap proxy target {duration:g} us: {sum(m>=0 for m in group)}/{len(group)}; min margin {min(group):.3f} us')
    for i in (.25,.5,1.,1.5):
        print(f'4.90V, I={i:g} A, 50% effective capacitance, 50mohm: {hold_us(4.9,i,cap*.5,.05):.3f} us')
    assert abs(hold_us(4.9,1,cap*.5,.05)-2.84)<1e-9
    assert hold_us(4.75,.25,cap,0)==0
    assert hold_us(4.9,1.5,cap,.1)<1e-9
    print('OPEN: actual source impedance/discharge, board currents, warning lead, reset delay bounds, CE/WE/data validity and physical PDN. No capacitor-only fix for late trip.')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('netlist',type=Path)
    a=p.parse_args()
    root=E.parse(a.netlist).getroot()
    screen(audit(root))
    negatives(root)
    print(MARKER)


if __name__=='__main__':
    main()
