"""Unify the 100nF footprint for the chosen radial capacitor, no physical signoff."""
import argparse
from pathlib import Path
import re
import shutil
import xml.etree.ElementTree as ET

OLD = 'Capacitor_THT:C_Rect_L4.0mm_W2.5mm_P2.50mm'
NEW = 'ISA1_PTH:Murata_RDE_5x2.5_P2.5'
MARKER = 'PASS radial fit trial 64 footprint changes 67 matching capacitors five negatives; physical qualification BLOCKED'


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


def expected(base):
    parts, pins = base
    assert len(parts) == 212 and sum(r.startswith('U') for r in parts) == 63
    caps = {r for r, (v,f) in parts.items() if r.startswith('C') and v == '100nF'}
    delta = {r for r, (v,f) in parts.items() if f == OLD}
    assert len(caps) == 67 and len(delta) == 64 and caps - delta == {'C56','C58','C62'}
    assert all(parts[r] == ('100nF', OLD if r in delta else NEW) for r in caps)
    assert all(pins[r,'2'][0] == 'GND' and pins[r,'1'][0] == ('+3V3' if r == 'C56' else '+5V') for r in caps)
    out = parts | {r: ('100nF', NEW) for r in delta}
    assert sum('_SMD:' in f or f.startswith(('Package_SO:','Oscillator:')) for v,f in out.values()) == 7
    return out, pins.copy(), delta


def audit(base, candidate):
    p,n,_ = expected(base)
    assert candidate == (p,n), 'unexpected component or connectivity delta'


def selftest(base):
    p,n,delta = expected(base)
    audit(base,(p,n))
    r = sorted(delta)[0]
    for bad in ((p|{r: ('100nF', OLD)},n), (p|{r: ('10nF', NEW)},n),
                (p,n|{(r,'1'): ('+3V3',*n[r,'1'][1:])}),
                ({k:v for k,v in p.items() if k != 'U59'},n),
                (p|{'D301': ('LCE6.5A',p['D301'][1])},n)):
        try: audit(base,bad)
        except AssertionError: pass
        else: raise AssertionError('negative accepted')


def generate(base, source, dest):
    _,_,delta = expected(base)
    assert not dest.exists()
    shutil.copytree(source,dest)
    assert (dest/'ISA1_PTH.pretty/Murata_RDE_5x2.5_P2.5.kicad_mod').is_file()
    assert 'ISA1_PTH' in (dest/'fp-lib-table').read_text(encoding='utf-8')
    seen = set()
    for path in dest.glob('*.kicad_sch'):
        lines = path.read_text(encoding='utf-8').splitlines(keepends=True)
        for i,line in enumerate(lines):
            if not line.startswith('(symbol (lib_id '): continue
            m = re.search(r'\(property "Reference" "(C\d+)"',line)
            if not m or m[1] not in delta: continue
            r = m[1]
            assert r not in seen and line.count(f'(property "Footprint" "{OLD}"') == 1
            lines[i] = line.replace(f'(property "Footprint" "{OLD}"',f'(property "Footprint" "{NEW}"')
            seen.add(r)
        path.write_text(''.join(lines),encoding='utf-8')
    assert seen == delta
    print('64 footprint references updated; body envelope 5x2.5mm, actual lead fit, assembly clearance and PCB DRC open.')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('base',type=Path)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument('--generate',nargs=2,type=Path)
    g.add_argument('--compare',type=Path)
    a = p.parse_args(); base = read(a.base); selftest(base)
    if a.generate: generate(base,*a.generate)
    else:
        audit(base,read(a.compare)); print(MARKER)


if __name__ == '__main__': main()
