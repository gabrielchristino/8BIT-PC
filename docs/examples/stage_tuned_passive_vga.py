"""Stage only the six resistor changes in a copy of the virtual 63-CI project.
Run after #265's audited artifact exists; never modify the baseline in place.
"""
import argparse
from pathlib import Path
import re
import shutil
import xml.etree.ElementTree as ET

CHANGES = {f"R{301+i}": ("1500R", "1300R") if i%2==0 else ("750R", "680R") for i in range(6)}
SHEET = "rev10_video_output.kicad_sch"
MARKER = "PASS 63 CI tuned passive VGA resistor delta; electrical and fabrication BLOCKED"


def patch(text):
    seen = set()
    lines = []
    for line in text.splitlines(keepends=True):
        ref = re.search(r'\(property "Reference" "(R\d+)"', line)
        if '(lib_id ' in line and ref and ref[1] in CHANGES:
            r = ref[1]
            old, new = CHANGES[r]
            if r in seen or line.count(f'(property "Value" "{old}"') != 1:
                raise ValueError(f"unexpected baseline {r}")
            line = line.replace(f'(property "Value" "{old}"', f'(property "Value" "{new}"', 1)
            seen.add(r)
        lines.append(line)
    if seen != set(CHANGES):
        raise ValueError("incomplete resistor set")
    return ''.join(lines)


def read(path):
    root = ET.parse(path).getroot()
    c = {x.get('ref'): (x.findtext('value'), x.findtext('footprint')) for x in root.findall('./components/comp')}
    p = {}
    for n in root.findall('./nets/net'):
        for x in n.findall('node'):
            key = (x.get('ref'), x.get('pin'))
            if key in p:
                raise ValueError('duplicate pin')
            p[key] = (n.get('name'), x.get('pinfunction'), x.get('pintype'))
    return c, p


def audit(base, tuned):
    c, p = base
    d, q = tuned
    if sum(r.startswith('U') for r in c) != 63 or 'U306' in c:
        raise ValueError('not the passive 63-CI baseline')
    expected = c.copy()
    for r, (old, new) in CHANGES.items():
        if c[r][0] != old:
            raise ValueError(f'wrong baseline {r}')
        expected[r] = (new, c[r][1])
    if d != expected or p != q:
        raise ValueError('unintended component or pin delta')


def selftest():
    original = ''.join(f'(symbol (lib_id "Video_Output:Resistor") (property "Reference" "{r}") (property "Value" "{old}"))\n' for r,(old,new) in CHANGES.items())
    result = patch(original)
    assert all(f'(property "Reference" "{r}") (property "Value" "{new}")' in result for r,(old,new) in CHANGES.items())
    c = {f'U{i}': ('fixture','DIP') for i in range(63)} | {r:(old,'R') for r,(old,new) in CHANGES.items()}
    d = c | {r:(new,'R') for r,(old,new) in CHANGES.items()}
    p = {(r,'1'): (r,'1','passive') for r in CHANGES}
    audit((c,p),(d,p))
    negatives = [lambda: patch(original.replace('1500R','999R',1)), lambda: patch(original.splitlines(keepends=True)[0]+original), lambda: patch(''), lambda: audit((c,p),(d|{'U999':('extra','DIP')},p)), lambda: audit((c,p),(d,p|{('R301','1'):('WRONG','1','passive')})), lambda: audit((c,p),(d|{'R301':c['R301']},p))]
    for test in negatives:
        try: test()
        except ValueError: pass
        else: raise AssertionError('negative accepted')
    print('PASS staged resistor patch synthetic positive and 6 negatives')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='cmd', required=True)
    sub.add_parser('selftest')
    gen = sub.add_parser('generate'); gen.add_argument('source',type=Path); gen.add_argument('dest',type=Path)
    check = sub.add_parser('compare'); check.add_argument('base',type=Path); check.add_argument('tuned',type=Path)
    a = parser.parse_args()
    if a.cmd == 'selftest': selftest()
    elif a.cmd == 'generate':
        if a.dest.exists(): raise ValueError('destination must not exist')
        text = patch((a.source/SHEET).read_text(encoding='utf-8'))
        shutil.copytree(a.source,a.dest)
        (a.dest/SHEET).write_text(text,encoding='utf-8')
        print('VIRTUAL ONLY: tuned 63-CI schematic copy; not approved for fabrication')
    else:
        audit(read(a.base),read(a.tuned)); print(MARKER)
