"""Separate PTH footprint trial, without electrical or fabrication approval."""
import argparse
from pathlib import Path
import re
import shutil
import xml.etree.ElementTree as ET

R_OLD = 'Resistor_SMD:R_0805_2012Metric'
R_NEW = 'Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal'
C_OLD = 'Capacitor_SMD:C_0805_2012Metric'
C_NEW = 'Capacitor_THT:C_Rect_L4.0mm_W2.5mm_P2.50mm'
KEEP = {'R3', 'C56', 'C58', 'C62'}
MARKER = 'PASS PTH trial 91 footprint changes exact connectivity five negatives; physical qualification BLOCKED'


def read(path):
    root = ET.parse(path).getroot()
    parts = {c.get('ref'): (c.findtext('value'), c.findtext('footprint')) for c in root.findall('./components/comp')}
    pins = {}
    for net in root.findall('./nets/net'):
        for n in net.findall('node'):
            key = n.get('ref'), n.get('pin')
            assert key not in pins
            pins[key] = net.get('name'), n.get('pinfunction'), n.get('pintype')
    return parts, pins


def changes(parts):
    assert len(parts) == 212 and sum(r.startswith('U') for r in parts) == 63
    assert parts['R3'] == ('22R', R_OLD)
    assert all(parts[r] == ('100nF', C_OLD) for r in KEEP - {'R3'})
    rs = {r: (R_OLD, R_NEW) for r, (v, f) in parts.items() if r.startswith('R') and f == R_OLD and r not in KEEP}
    cs = {r: (C_OLD, C_NEW) for r, (v, f) in parts.items() if r.startswith('C') and (v, f) == ('100nF', C_OLD) and r not in KEEP}
    assert len(rs) == 27 and len(cs) == 64
    return rs | cs


def expected(base):
    parts, pins = base
    out = parts.copy()
    for r, (old, new) in changes(parts).items():
        assert parts[r][1] == old
        out[r] = parts[r][0], new
    return out, pins.copy()


def audit(base, variant):
    assert variant == expected(base), 'unexpected value, footprint or connectivity delta'


def selftest(base):
    p, n = expected(base)
    audit(base, (p, n))
    for bad in ((p | {'R3': ('22R', R_NEW)}, n),
                (p | {'C1': ('100nF', C_OLD)}, n),
                (p | {'R101': ('100R', R_NEW)}, n),
                (p, n | {('C1','2'): ('+5V', *n['C1','2'][1:])}),
                ({r:v for r,v in p.items() if r != 'U59'}, n)):
        try:
            audit(base, bad)
        except AssertionError:
            pass
        else:
            raise AssertionError('negative accepted')


def generate(base, source, dest):
    assert not dest.exists()
    delta = changes(base[0])
    shutil.copytree(source, dest)
    seen = set()
    for path in sorted(dest.glob('*.kicad_sch')):
        lines = path.read_text(encoding='utf-8').splitlines(keepends=True)
        for i, line in enumerate(lines):
            if not line.startswith('(symbol (lib_id '):
                continue
            match = re.search(r'\(property "Reference" "([RC]\d+)"', line)
            if not match or match[1] not in delta:
                continue
            r = match[1]
            old, new = delta[r]
            assert r not in seen and line.count(f'(property "Footprint" "{old}"') == 1, r
            lines[i] = line.replace(f'(property "Footprint" "{old}"', f'(property "Footprint" "{new}"')
            seen.add(r)
        path.write_text(''.join(lines), encoding='utf-8')
    assert seen == delta.keys(), (seen, delta.keys())
    print('Generated separate PTH trial:', len(seen), 'footprint changes')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('base', type=Path)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--generate', nargs=2, type=Path)
    group.add_argument('--compare', type=Path)
    args = parser.parse_args()
    base = read(args.base)
    selftest(base)
    if args.generate:
        generate(base, *args.generate)
    else:
        audit(base, read(args.compare))
        print(MARKER)


if __name__ == '__main__':
    main()
