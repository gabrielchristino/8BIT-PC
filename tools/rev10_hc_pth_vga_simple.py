"""Separate domestic VGA trial: Gigatron-style DAC, no external TVS.
Not electrically equivalent to protected reference; no physical approval.
"""
import argparse
from itertools import product
from math import inf
from pathlib import Path
import re
import shutil
from xml.etree import ElementTree as ET

MARKER = 'PASS zero ACT zero SMD domestic VGA trial exact delta eight negatives; electrical qualification BLOCKED'
SHEET = 'rev10_video_output.kicad_sch'
LIB = 'Video_Output.kicad_sym'
CHANGE = {f'R{301+i}': ('768R', '1500R') if i%2==0 else ('392R', '750R') for i in range(6)}
REMOVE = {**{f'R{309+i}': ('110R', str(i+1)) for i in range(3)},
          **{f'D{301+i}': ('TPD1E05U06DYAR', pin) for i,pin in enumerate(('1','2','3','13','14'))}}


def read(path):
    root=ET.parse(path).getroot()
    parts={c.get('ref'):(c.findtext('value'),c.findtext('footprint')) for c in root.findall('./components/comp')}
    pins={}
    for net in root.findall('./nets/net'):
        for node in net.findall('node'):
            k=node.get('ref'),node.get('pin');assert k not in pins
            pins[k]=net.get('name'),node.get('pinfunction'),node.get('pintype')
    return parts,pins


def expected(base):
    p,n=base
    assert len(p)==212 and len(n)==1436
    assert sum(r.startswith('U') for r in p)==63
    assert not any('74ACT' in v for r,(v,f) in p.items() if r.startswith('U'))
    assert {r for r,(v,f) in p.items() if '_SMD:' in f}=={r for r in REMOVE if r.startswith('D')}
    for r in ('U301','U302'):assert p[r][0]=='SN74HC08N'
    for r,(value,pin) in REMOVE.items():
        assert p[r][0]==value and n[r,'1'][0]==n['J301',pin][0] and n[r,'2'][0]=='GND'
        assert {k for k in n if k[0]==r}=={(r,'1'),(r,'2')}
    for r in ('R313','R314'):assert p[r][0]=='330R'
    q={r:v for r,v in p.items() if r not in REMOVE}
    m={k:v for k,v in n.items() if k[0] not in REMOVE}
    for r,(old,new) in CHANGE.items():
        assert p[r][0]==old and p[r][1].startswith('Resistor_THT:')
        q[r]=(new,p[r][1])
    assert len(q)==204 and len(m)==1420
    assert sum(r.startswith('U') and f.startswith('Package_DIP:') for r,(v,f) in q.items())==61
    return q,m


def audit(base,variant):
    assert variant==expected(base),'unexpected component or pin delta'


def patch(text):
    lines=text.splitlines(keepends=True);out=[];removed=set();changed=set();i=0
    while i<len(lines):
        line=lines[i];m=re.search(r'\(property "Reference" "([RD]\d+)"',line) if line.startswith('(symbol (lib_id ') else None
        r=m[1] if m else None
        if r in REMOVE:
            value,pin=REMOVE[r];block=lines[i:i+5]
            assert r not in removed and f'(property "Value" "{value}"' in line
            assert [x.split(' ',1)[0] for x in block[1:]]==['(wire','(label','(wire','(global_label']
            assert f'(label "VGA_{dict(zip(("1","2","3","13","14"),("RED","GREEN","BLUE","HSYNC","VSYNC")))[pin]}"' in block[2]
            assert '(global_label "GND"' in block[4]
            removed.add(r);i+=5;continue
        if r in CHANGE:
            old,new=CHANGE[r];a=f'(property "Value" "{old}"';b=f'(property "Value" "{new}"'
            assert r not in changed and line.count(a)==1
            line=line.replace(a,b);changed.add(r)
        if line.startswith('(symbol "Video_Output:TPD1E05U06DYAR"'):
            i+=1;continue
        out.append(line);i+=1
    assert removed==set(REMOVE) and changed==set(CHANGE)
    return ''.join(out)


def generate(base,source,dest):
    expected(base);assert not dest.exists();shutil.copytree(source,dest)
    p=dest/SHEET;p.write_text(patch(p.read_text(encoding='utf-8')),encoding='utf-8')
    p=dest/LIB;lines=p.read_text(encoding='utf-8').splitlines(keepends=True)
    keep=[l for l in lines if not l.startswith('(symbol "TPD1E05U06DYAR"')]
    assert len(lines)-len(keep)==1
    p.write_text(''.join(keep),encoding='utf-8')


def dac(code,rail,rl,rm,shunt,load,ro):
    r=(rl+ro,rm+ro);bits=(code&1,(code>>1)&1);g=[1/x for x in r]
    v=rail*sum(b*y for b,y in zip(bits,g))/(sum(g)+1/shunt+1/load)
    return v,tuple(1000*(rail*b-v)/x for b,x in zip(bits,r))


def selftest(base):
    p,n=expected(base);q,m=base;audit(base,(p,n))
    bads=[(p|{'D301':q['D301']},n),(p|{'R309':q['R309']},n),
          (p|{'R301':q['R301']},n),(p|{'R313':('68R',p['R313'][1])},n),
          (p|{'U301':('SN74ACT08N',p['U301'][1])},n),
          (p,n|{('J301','13'):n['J301','14']}),
          (p,n|{('R302','2'):n['R304','2']}),
          ({r:v for r,v in p.items() if r!='U59'},n)]
    for bad in bads:
        try:audit(base,bad)
        except AssertionError:pass
        else:raise AssertionError('negative accepted')
    for label,rl,rm,shunt in [('protected',768,392,110),('simple',1500,750,inf)]:
        cases=[];peaks=[0.,0.];package=[0.,0.]
        for rail,load,ro,a,b in product((4.75,5,5.25),(73.5,75,76.5),(0,50,130),(.99,1.01),(.99,1.01)):
            levels=[dac(c,rail,rl*a,rm*b,shunt,load,ro) for c in range(4)]
            assert all(levels[i][0]<levels[i+1][0] for i in range(3))
            for colors in product(range(4),repeat=3):
                currents=[i for c in colors for i in levels[c][1]]
                for k,group in enumerate((currents[:4],currents[4:])):
                    peaks[k]=max(peaks[k],max(abs(i) for i in group))
                    package[k]=max(package[k],sum(max(i,0) for i in group))
                cases.append(levels[3][0])
        assert len(cases)==6912
        print(label,'palette cases',len(cases),'white range mV',round(min(cases)*1000,3),round(max(cases)*1000,3),'pin peaks mA',peaks,'RGB package source mA',package)
    assert .65<dac(3,5,1500,750,inf,75,0)[0]<.66
    # 4 mA characterization at 4.5 V, not an absolute current maximum.
    assert .665/75*1000>8
    print('OPEN RGB output I-V, amplitude, blanking and reflections; retain 330R sync. External ESD protection deliberately absent; internal clamps not connector immunity. No powered-off isolation or fabrication approval.')
    print('13824 conditional palette cases; eight negative controls rejected')


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('base',type=Path)
    g=ap.add_mutually_exclusive_group(required=True);g.add_argument('--generate',nargs=2,type=Path);g.add_argument('--compare',type=Path)
    a=ap.parse_args();base=read(a.base);selftest(base)
    if a.generate:generate(base,*a.generate)
    else:audit(base,read(a.compare));print(MARKER)

if __name__=='__main__':main()
