"""Stage a separate 63-IC VGA termination variant; protection still open."""
import argparse
from decimal import Decimal
from pathlib import Path
import re
import shutil
import uuid
import xml.etree.ElementTree as E

SHEET = 'rev10_video_output.kicad_sch'
OLD_FP = 'Resistor_SMD:R_0805_2012Metric'
FP = 'Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal'
CHANGES = {f'R{301+i}': ('680R','392R') if i%2 else ('1300R','768R') for i in range(6)}
CHANGES.update({'R313':('68R','240R'),'R314':('68R','240R')})
SHUNTS = {'R309':('RED','1'), 'R310':('GREEN','2'), 'R311':('BLUE','3')}
MARKER = 'PASS 63 IC terminated VGA variant exact eight resistor changes three shunts; physical qualification BLOCKED'


def patch(text):
    lines=text.splitlines(keepends=True)
    seen=set(); template=None
    for i,line in enumerate(lines):
        if not line.startswith('(symbol (lib_id "Video_Output:Resistor")'): continue
        ref=re.search(r'\(property "Reference" "(R\d+)"',line)[1]
        assert ref not in SHUNTS
        if ref not in CHANGES: continue
        old,new=CHANGES[ref]
        assert ref not in seen and line.count(f'(property "Value" "{old}"')==1
        assert line.count(OLD_FP)==1
        if ref=='R301':
            template=''.join(lines[i:i+5])
            assert '(label "RGB_BIT0"' in template and '(label "VGA_BLUE"' in template
            assert template.count('(wire ')==2 and template.count('(label ')==2
        lines[i]=line.replace(f'(property "Value" "{old}"',f'(property "Value" "{new}"').replace(OLD_FP,FP)
        seen.add(ref)
    assert seen==set(CHANGES) and template is not None
    extra=[]
    for i,(ref,(color,_)) in enumerate(SHUNTS.items()):
        sh=template.replace('"R301"',f'"{ref}"').replace('"1300R"','"110R"').replace(OLD_FP,FP)
        sh=sh.replace('(label "RGB_BIT0"',f'(label "VGA_{color}"').replace('(label "VGA_BLUE" (at 246.38','(global_label "GND" (shape passive) (at 246.38')
        dx=Decimal('172.72'); dy=Decimal('31.75')*i
        def move(m):
            return f'({m[1]} {Decimal(m[2])+dx:g} {Decimal(m[3])+dy:g}'
        sh=re.sub(r'\((at|xy) (-?[0-9.]+) (-?[0-9.]+)',move,sh)
        sh=re.sub(r'\(uuid "([a-f0-9-]+)"\)',lambda m:f'(uuid "{uuid.uuid5(uuid.NAMESPACE_URL,"isa1-terminated-"+ref+m[1])}")',sh)
        extra.append(sh)
    result=''.join(lines).rstrip()
    assert result.endswith(')')
    result=result[:-1]+''.join(extra)+')\n'
    ids=re.findall(r'\(uuid "([a-f0-9-]+)"\)',result)
    assert len(ids)==len(set(ids))
    return result


def read(path):
    root=E.parse(path).getroot()
    c={x.get('ref'):(x.findtext('value'),x.findtext('footprint')) for x in root.findall('./components/comp')}
    p={}
    for n in root.findall('./nets/net'):
        for x in n.findall('node'):
            k=x.get('ref'),x.get('pin'); assert k not in p
            p[k]=(n.get('name'),x.get('pinfunction'),x.get('pintype'))
    return c,p


def expected(base):
    c,p=base
    assert sum(r.startswith('U') for r in c)==63 and 'U306' not in c
    d=c.copy(); q=p.copy()
    for ref,(old,new) in CHANGES.items():
        assert c[ref]==(old,OLD_FP)
        d[ref]=(new,FP)
    for ref,(_,pin) in SHUNTS.items():
        assert ref not in d
        d[ref]=('110R',FP)
        q[ref,'1']=(p['J301',pin][0],'1','passive')
        q[ref,'2']=('GND','2','passive')
    return d,q


def audit(base,variant):
    assert variant==expected(base), 'unintended component or pin delta'


def selftest(base):
    d,q=expected(base); audit(base,(d,q))
    negatives=[(d|{'U999':('extra','DIP')},q),(d|{'R313':base[0]['R313']},q),
               (d,q|{('R309','1'):q['R310','1']}),(d,q|{('R311','2'):('BAD','2','passive')})]
    for candidate in negatives:
        try: audit(base,candidate)
        except AssertionError: pass
        else: raise AssertionError('negative accepted')
    print('PASS synthetic expected delta and four negatives')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='cmd',required=True)
    gen=sub.add_parser('generate'); gen.add_argument('source',type=Path); gen.add_argument('dest',type=Path)
    test=sub.add_parser('selftest'); test.add_argument('base',type=Path)
    check=sub.add_parser('compare'); check.add_argument('base',type=Path); check.add_argument('variant',type=Path)
    a=p.parse_args()
    if a.cmd=='generate':
        assert not a.dest.exists()
        content=patch((a.source/SHEET).read_text(encoding='utf-8'))
        shutil.copytree(a.source,a.dest)
        (a.dest/SHEET).write_text(content,encoding='utf-8')
        print('VIRTUAL ONLY: terminated RGB222, ESD and power-off protection remain open')
    elif a.cmd=='selftest': selftest(read(a.base))
    else:
        audit(read(a.base),read(a.variant)); print(MARKER)


if __name__=='__main__': main()
