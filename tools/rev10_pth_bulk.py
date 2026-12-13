"""Stage radial ceramic bulk capacitors on the 91-change PTH trial."""
import argparse
from pathlib import Path
import re
import shutil
import xml.etree.ElementTree as ET

OLD = 'Capacitor_SMD:C_1206_3216Metric'
NEW = 'Capacitor_THT:C_Rect_L7.5mm_W6.5mm_P5.00mm'
RAILS = {'C107':'+5V','C224':'+5V','C60':'+5V','C61':'+3V3',
         'C64':'+5V','C65':'+5V','C66':'+5V','C67':'+3V3','C63':'+5V'}
MARKER = 'PASS radial bulk trial nine footprint changes exact connectivity six negatives; physical qualification BLOCKED'


def read(path):
    root = ET.parse(path).getroot()
    parts = {x.get('ref'):(x.findtext('value'),x.findtext('footprint')) for x in root.findall('./components/comp')}
    pins = {}
    for net in root.findall('./nets/net'):
        for n in net.findall('node'):
            key = n.get('ref'),n.get('pin')
            assert key not in pins
            pins[key] = net.get('name'),n.get('pinfunction'),n.get('pintype')
    return parts,pins


def expected(base):
    parts,pins = base
    assert len(parts)==212 and sum(r.startswith('U') for r in parts)==63
    assert {r for r,(v,f) in parts.items() if f==OLD}==RAILS.keys()
    assert sum(r.startswith(('C','R')) and '_SMD:' in f for r,(v,f) in parts.items())==13
    out = parts.copy()
    for r,rail in RAILS.items():
        value = '22uF' if r=='C63' else '4.7uF'
        assert parts[r]==(value,OLD) and pins[r,'1'][0]==rail and pins[r,'2'][0]=='GND',r
        out[r]=(value,NEW)
    assert {r for r,(v,f) in out.items() if r.startswith(('C','R')) and '_SMD:' in f}=={'C56','C58','C62','R3'}
    return out,pins.copy()


def audit(base,variant):
    assert variant==expected(base),'unexpected value, footprint or connectivity delta'


def selftest(base):
    p,n=expected(base)
    audit(base,(p,n))
    for bad in ((p|{'C61':('4.7uF',OLD)},n),
                (p|{'C63':('47uF',NEW)},n),
                (p|{'C56':('100nF',NEW)},n),
                (p,n|{('C61','1'):('+5V',*n['C61','1'][1:])}),
                (p,n|{('C63','2'):('+5V',*n['C63','2'][1:])}),
                ({r:v for r,v in p.items() if r!='U59'},n)):
        try: audit(base,bad)
        except AssertionError: pass
        else: raise AssertionError('negative accepted')
    # Datasheet minimum output capacitance 1uF. After nominal tolerance
    # and X7R temperature allowance, require this remaining bias/age fraction.
    required=1/(4.7*.90*.85)
    assert .27<required<.29
    assert 4.7*.90*.85*.5>1>4.7*.90*.85*.2
    print('C61 minimum remaining bias/age fraction',round(required,6),'not a measured part bound')
    print('OPEN actual DC bias, ESR/ESL, regulator response, rail and physical mounting')


def generate(base,source,dest):
    expected(base)
    assert not dest.exists()
    shutil.copytree(source,dest)
    seen=set()
    for path in sorted(dest.glob('*.kicad_sch')):
        lines=path.read_text(encoding='utf-8').splitlines(keepends=True)
        for i,line in enumerate(lines):
            if not line.startswith('(symbol (lib_id '): continue
            m=re.search(r'\(property "Reference" "(C\d+)"',line)
            if not m or m[1] not in RAILS: continue
            assert m[1] not in seen and line.count(f'(property "Footprint" "{OLD}"')==1,m[1]
            lines[i]=line.replace(f'(property "Footprint" "{OLD}"',f'(property "Footprint" "{NEW}"')
            seen.add(m[1])
        path.write_text(''.join(lines),encoding='utf-8')
    assert seen==RAILS.keys(),seen
    print('Generated nine radial bulk footprint changes')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('base',type=Path)
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument('--generate',nargs=2,type=Path)
    g.add_argument('--compare',type=Path)
    a=p.parse_args(); base=read(a.base); selftest(base)
    if a.generate: generate(base,*a.generate)
    else:
        audit(base,read(a.compare)); print(MARKER)


if __name__=='__main__': main()
