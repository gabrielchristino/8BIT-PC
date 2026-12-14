"""Frequency sensitivity of the existing five/six-phase HC/HCT designs.
25 C values from rev10_room_timing.PROFILES; 4.5 V, 50 pF conditional.
Discount only logic propagation for sensitivity, not datasheet limits,
probability, or electrical signoff. Flash, setup, hold, and reserves fixed.
"""
from itertools import product
from pathlib import Path
from sys import argv
from xml.etree import ElementTree as ET

MARKER = 'PASS HC speed screen 192 cases exact phase and load audit four negatives; electrical qualification BLOCKED'


def read(path):
    root = ET.parse(path).getroot()
    parts = {c.get('ref'): c.findtext('value') for c in root.findall('./components/comp')}
    pins = {(a.get('ref'), a.get('pin')): (n.get('name'), a.get('pintype'))
            for n in root.findall('./nets/net') for a in n.findall('node')}
    return parts, pins


def inspect(base, wait):
    p,n = base; q,m = wait
    assert p == q and len(p) == 204 and len(n) == len(m) == 1420
    assert sum(r.startswith('U') for r in p) == 63
    assert all(p[r] == 'SN74HCT74N' for r in ('U1','U2','U3','U9','U47'))
    assert all(p[r] == 'CD74HCT161E' for r in ('U10','U11'))
    assert all(p[r] == 'CD74HCT157E' for r in ('U22','U23'))
    assert all(p[r] == 'CD74HCT153E' for r in ('U24','U25','U26','U27'))
    assert sum(v == 'SST39SF020A-55-4I-NHE' for v in p.values()) == 5
    assert not any('74ACT' in v for v in p.values())
    assert {k for k in n if n[k] != m[k]} == {('U2','12'),('U47','9'),('U47','11'),('U47','12'),('U47','13')}
    for pins, order in ((n, ('PH0','PH1','PH2','PH3','PH4')),
                        (m, ('PH0','PH1','PH2','PH2_WAIT','PH3','PH4'))):
        ring = [('U1','5','2'),('U1','9','12'),('U2','5','2'),('U2','9','12'),('U3','5','2')]
        if len(order) == 6: ring.insert(3, ('U47','9','12'))
        for i,(r,o,d) in enumerate(ring):
            assert pins[r,o][0] == order[i] and pins[r,d][0] == order[i-1]
            assert pins[r,'3' if o=='5' else '11'][0] == 'CLK_31M25'
        assert pins['U9','3'][0] == 'CLK_SRAM' and pins['U54','4'][0] == 'PH4'
        assert pins['U4','6'][0] == 'PH3' and pins['U42','11'][0] == 'V_CLK'
        assert pins['U201','4'][0] == 'PH4'
        assert {k for k,v in pins.items() if v == ('OP5','input')} == {('U22','1'),('U23','1')}
        for bit in range(8):
            sinks = {r for (r,k),v in pins.items() if v == (f'BUS{bit}','input')}
            assert sinks == {'U30','U31','U32','U33','U34','U42'}
            assert all(p[r] == 'SN74HC574N' for r in sinks)
    print('six BUS loads per bit; 60 pF sum of input maxima before wiring, 50 pF model conditional')


def screen(phases, cpu, discount, branch_skew, ring_skew):
    t = 1000/(phases*cpu)
    # Separate branch skew from arrival spread within the common ring net.
    # Both are hypothetical; retain 5 ns routing and 1 ns ring reserve.
    op5 = (phases-1)*t - 130*(1-discount) - 55 - 20 - branch_skew - 5
    ring = t - 28*(1-discount) - 12 - ring_skew - 5 - 1
    pulse = .45*t - 18
    fmax = 27 - phases*cpu
    return op5,ring,pulse,fmax


def main(base, wait):
    inspect(base,wait)
    for k in (('U2','12'),('U47','11'),('U42','11'),('U22','1')):
        p,n = wait
        try: inspect(base,(p,n|{k:('GND',n[k][1])}))
        except AssertionError: pass
        else: raise AssertionError(('negative accepted',k))
    count=0
    for phases,cpu,d,branch,ring in product((5,6),(4,5,6.25,8.25),(0,.1,.15,.2),(3,10,21),(1,3)):
        a,b,c,f=screen(phases,cpu,d,branch,ring);count+=1
        assert all(x==x for x in (a,b,c,f))
        if d in (0,.15) and branch==3 and ring==3:
            print(f'{phases} phases CPU {cpu:g} MHz, logic discount {d:.0%}: OP5 {a:+.2f} ns ring {b:+.2f} ns pulse {c:+.2f} ns fmax {f:+.2f} MHz')
    assert count==192
    assert screen(5,4,0,3,3)==(-13,1,4.5,7)
    assert abs(screen(5,4,.1,3,3)[0])<1e-9
    assert abs(screen(5,4,.15,3,3)[0]-6.5)<1e-9
    assert screen(5,6.25,.2,3,3)[2]<0 and screen(5,6.25,.2,3,3)[3]<0
    for cpu in (4,5,6.25,8.25):
        t=1000/(5*cpu)
        need=max(0,(213-4*t)/130)
        print(f'5 phases CPU {cpu:g}: required propagation reduction {need:.1%}; master {5*cpu:g} MHz')
    print('HC574 zero-min hold guard -6 ns unchanged; no approval from discounted numbers.')
    print(MARKER)

if __name__ == '__main__': main(read(Path(argv[1])),read(Path(argv[2])))
