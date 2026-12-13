"""Clock PTH trial and conditional VGA protection comparison; no physical signoff."""
import argparse
import math
from pathlib import Path
import re
import shutil
import xml.etree.ElementTree as ET

CAP = 'ISA1_PTH:Murata_RDE_5x2.5_P2.5'
RES = 'Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal'
DELTA = {r: ('100nF','Capacitor_SMD:C_0805_2012Metric',CAP) for r in ('C56','C58','C62')}
DELTA['R3'] = ('22R','Resistor_SMD:R_0805_2012Metric',RES)
MARKER = 'PASS clock PTH four changes six negatives; VGA alternatives not selected; physical qualification BLOCKED'
FOOTPRINT = '''(footprint "Murata_RDE_5x2.5_P2.5" (version 20240108) (generator pcbnew)
  (layer "F.Cu") (attr through_hole)
  (fp_text reference "REF**" (at 1.25 -2.5) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))
  (fp_text value "Murata_RDE_5x2.5_P2.5" (at 1.25 2.5) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))
  (fp_rect (start -1.25 -1.25) (end 3.75 1.25) (stroke (width 0.1) (type default)) (fill none) (layer "F.Fab"))
  (fp_rect (start -1.5 -1.5) (end 4 1.5) (stroke (width 0.05) (type default)) (fill none) (layer "F.CrtYd"))
  (pad "1" thru_hole rect (at 0 0) (size 1.5 1.5) (drill 0.9) (layers "*.Cu" "*.Mask"))
  (pad "2" thru_hole circle (at 2.5 0) (size 1.5 1.5) (drill 0.9) (layers "*.Cu" "*.Mask"))
)
'''


def read(path):
    root = ET.parse(path).getroot()
    parts = {c.get('ref'):(c.findtext('value'),c.findtext('footprint')) for c in root.findall('./components/comp')}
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
    assert {r for r,(v,f) in parts.items() if r.startswith(('C','R')) and '_SMD:' in f}==set(DELTA)
    out = parts.copy()
    for r,(value,old,new) in DELTA.items():
        assert parts[r]==(value,old)
        out[r]=(value,new)
    for r,rail in [('C56','+3V3'),('C58','+5V'),('C62','+5V')]:
        assert pins[r,'1'][0]==rail and pins[r,'2'][0]=='GND'
    assert [pins['R3',str(i)][0] for i in (1,2)]==['XO_OUT','XO_DAMPED']
    assert sum('_SMD:' in f or f.startswith(('Package_SO:','Oscillator:')) for v,f in out.values())==7
    return out,pins.copy()


def audit(base,candidate):
    assert candidate==expected(base),'unexpected component or connectivity delta'


def screen():
    # Existing PDN imposed pulse, 50nF effective, ESR 50mohm; not extracted ESL.
    drops=[25*l/2+25*.05+25*32/50 for l in (2,5,10,20)]
    assert drops==[42.25,79.75,142.25,267.25]
    # Existing 100mV illustrative local allocation; not a rail qualification.
    limit=(100-25*.05-25*32/50)*2/25
    assert 6.6<limit<6.7
    # R3 charge/discharge proxy, not DC contention or pulse rating.
    power=15e-12*3.6**2*31.25e6
    assert power<.25
    # Extra lead inductance reactance at fundamental, not edge/ringing signoff.
    print('PDN drops mV',drops,'loop budget nH',limit,'R3 mW',1000*power)
    for l in (2,5,10,20):
        print('R3 lead proxy nH',l,'reactance ohm at 31.25MHz',2*math.pi*31.25e6*l*1e-9)
    # Lumped RC, ideal driver, 330ohm +/-1%, 100pF receiver/cable proxy.
    # 10-90% rise is NOT the prior threshold-crossing metric.
    for name,c in [('TPD1E05U06 typical',.42),('SP723 typical',5),('LCE6.5A max at zero bias',100)]:
        rise=math.log(9)*333.3*(100+c)/1000
        print(name,'sync 10-90 ns',round(rise,3),'RGB incremental 10-90 ns',round(math.log(9)*37.5*c/1000,3))
    assert math.log(9)*333.3*105/1000<100<math.log(9)*333.3*200/1000
    # SP723 rail-referenced trigger: illustrative Vbe, not actual SCR I-V.
    assert 5>.7 and 5<5+.7
    # LCE inverse blocking is not the existing negative clamp; leakage
    # 1mA max at rated 6.5V is NOT leakage at RGB operating voltage.
    print('SP723: powered-off rail injection path; DIP array would add one IC under current counting.')
    print('LCE6.5A: inverse blocking 75V, not equivalent negative clamp; capacitance/leakage concern.')
    print('OPEN actual lead/loop parasitics, ESD waveform, leakage, clamp and backfeed. Keep original TVS.')


def selftest(base):
    p,n=expected(base)
    audit(base,(p,n))
    for bad in ((p|{'C56':base[0]['C56']},n),(p|{'R3':('33R',RES)},n),
                (p,n|{('C62','1'):('+3V3',*n['C62','1'][1:])}),
                (p,n|{('R3','2'):('GND',*n['R3','2'][1:])}),
                ({r:v for r,v in p.items() if r!='U58'},n),
                (p|{'D301':('LCE6.5A',p['D301'][1])},n)):
        try: audit(base,bad)
        except AssertionError: pass
        else: raise AssertionError('negative accepted')
    screen()


def generate(base,source,dest):
    expected(base)
    assert not dest.exists()
    shutil.copytree(source,dest)
    seen=set()
    for path in dest.glob('*.kicad_sch'):
        lines=path.read_text(encoding='utf-8').splitlines(keepends=True)
        for i,line in enumerate(lines):
            if not line.startswith('(symbol (lib_id '): continue
            m=re.search(r'\(property "Reference" "([RC]\d+)"',line)
            if not m or m[1] not in DELTA: continue
            r=m[1]; value,old,new=DELTA[r]
            assert r not in seen and line.count(f'(property "Footprint" "{old}"')==1
            lines[i]=line.replace(f'(property "Footprint" "{old}"',f'(property "Footprint" "{new}"')
            seen.add(r)
        path.write_text(''.join(lines),encoding='utf-8')
    assert seen==set(DELTA)
    with (dest/'ISA1_PTH.pretty/Murata_RDE_5x2.5_P2.5.kicad_mod').open('x',encoding='utf-8') as f:
        f.write(FOOTPRINT)
    print('Four footprint changes; custom capacitor body envelope, actual fit and DRC open.')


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
