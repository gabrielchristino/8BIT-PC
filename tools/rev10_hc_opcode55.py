"""Separate U14 Flash55 socket trial and actual phase-topology screen.
Use prior room25 bounds; no min-delay credit, no complete STA or signoff.
"""
import argparse
from pathlib import Path
import shutil
from xml.etree import ElementTree as ET

MARKER = 'PASS opcode Flash55 socket trial exact delta phase screen six negatives; electrical qualification BLOCKED'
OLD = ('SST39SF020A-70-4C-PHE', 'Package_DIP:DIP-32_W15.24mm')
NEW = ('SST39SF020A-55-4I-NHE', 'Package_LCC:PLCC-32_THT-Socket')


def read(path):
    root = ET.parse(path).getroot()
    parts = {c.get('ref'): (c.findtext('value'), c.findtext('footprint')) for c in root.findall('./components/comp')}
    pins = {}
    for net in root.findall('./nets/net'):
        for node in net.findall('node'):
            k = node.get('ref'), node.get('pin')
            assert k not in pins
            pins[k] = net.get('name'), node.get('pinfunction'), node.get('pintype')
    return parts, pins


def expected(base, reference):
    p, n = base
    q, m = reference
    assert len(p) == 204 and len(n) == 1420
    assert sum(r.startswith('U') for r in p) == 63
    assert not any('74ACT' in v or '_SMD:' in f for v, f in p.values())
    assert p['U14'] == OLD and q['U14'] == NEW
    assert {k: v for k, v in n.items() if k[0] == 'U14'} == {k: v for k, v in m.items() if k[0] == 'U14'}
    assert sum(k[0] == 'U14' for k in n) == 32
    for r in ('U15', 'U20', 'U21', 'U212'):
        assert p[r] == OLD
    def ends(net):
        return {k for k, v in n.items() if v[0] == net}
    assert ends('OP5') == {('U14','19'), ('U22','1'), ('U23','1')}
    assert n['U4','6'][0] == n['U107','6'][0] == 'PH3'
    assert n['U54','4'][0] == n['U201','4'][0] == 'PH4'
    assert n['U54','6'][0] == n['U9','2'][0] == 'PC_STEP'
    assert n['U9','3'][0] == 'CLK_SRAM' and n['U9','5'][0] == 'PC_CLK'
    assert ends('PC_CLK') == {('U9','5'), ('J2','6')} | {(f'U{i}','2') for i in range(10,14)}
    for r, pin in (('U5','3'), ('U5','11'), ('U6','3'), ('U6','11'), ('U7','3'), ('U9','11'), ('U55','11')):
        assert n[r,pin][0] == 'CLK_CAPTURE'
    assert n['U42','11'][0] == n['U201','16'][0] == 'V_CLK'
    for i in range(8):
        assert {r for r, pin in ends(f'BUS{i}') if n[r,pin][2] == 'input'} == {'U30','U31','U32','U33','U34','U42'}
    assert all(n['U58',str(pin)][0] == 'GND' for pin in (8,11,13,15,17))
    assert all(n['U58',str(pin)][2] == 'tri_state+no_connect' for pin in (12,9,7,5,3))
    result = p | {'U14': NEW}
    assert sum(r.startswith('U') and f.startswith('Package_DIP:') for r,(v,f) in result.items()) == 60
    return result, n


def audit(base, reference, candidate):
    assert candidate == expected(base, reference), 'unexpected netlist delta'


def phase_screen():
    # Nominal raw rising edges: PH3 enters at 150, PH4 at 200,
    # next PH0 at 250. PH3 decoder is sampled at 200; PC_STEP at 250.
    # Moving either sample to mid-phase after changing decode to PH4
    # needs ring CQ + FF setup even before the decoder/AND delay.
    # Delay-only buffers have no guaranteed minimum in prior source.
    for access in (70,55):
        for skew in (3,10,21):
            deficit = 28 + 39 + access + 29 + 34 + 20 + skew + 5 - 200
            guard = 50 - 5 - 1 - skew - 5
            assert deficit > 0
            # Late capture: gain >= ring CQ + setup (40 ns), even if decoder instant.
            late = [g for g in range(51) if deficit <= g <= guard and g >= 28+12]
            # Early PC: gain reduces available PH4 -> U9 setup from 50 ns.
            early = [g for g in range(51) if deficit <= g <= guard and 50-g >= 28+12]
            assert not late and not early
            print('access',access,'skew',skew,'setup at unchanged edge',-deficit,'PC guard',guard,'simple late/early windows',late,early)
    print('OPEN: actual gate delays, decoder deassertion, jump, SRAM, feedback hold, load, slew; no retiming implemented.')


def selftest(base, reference):
    p,n = expected(base, reference)
    audit(base, reference, (p,n))
    for bad in ((p|{'U14':OLD},n), (p|{'U15':NEW},n), (p|{'U14':(NEW[0],'Package_LCC:PLCC-32')},n),
                (p,n|{('U14','31'):('GND',*n['U14','31'][1:])}),
                (p,n|{('U4','6'):('PH4',*n['U4','6'][1:])}),
                (p,n|{('U42','11'):('PH0',*n['U42','11'][1:])})):
        try:
            audit(base, reference, bad)
        except AssertionError:
            pass
        else:
            raise AssertionError('negative accepted')
    phase_screen()


def generate(base, reference, source, dest):
    expected(base, reference)
    assert not dest.exists()
    shutil.copytree(source, dest)
    path = dest/'rev10_program.kicad_sch'
    lines = path.read_text(encoding='utf-8').splitlines(keepends=True)
    i, = [i for i,l in enumerate(lines) if l.startswith('(symbol (lib_id ') and '(property "Reference" "U14"' in l]
    for key, old, new in zip(('Value','Footprint'), OLD, NEW):
        a,b = f'(property "{key}" "{old}"', f'(property "{key}" "{new}"'
        assert lines[i].count(a) == 1
        lines[i] = lines[i].replace(a,b)
    path.write_text(''.join(lines), encoding='utf-8')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('base',type=Path); ap.add_argument('reference',type=Path)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument('--generate',nargs=2,type=Path); g.add_argument('--compare',type=Path)
    a = ap.parse_args(); base, reference = read(a.base), read(a.reference)
    selftest(base, reference)
    if a.generate:
        generate(base, reference, *a.generate)
    else:
        audit(base, reference, read(a.compare)); print(MARKER)
