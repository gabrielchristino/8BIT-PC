"""Connect the validated keyboard latches to an ideal diode-isolated 8x8 panel.
KSEL/phase clocks and conditioned VSYNC remain external; no analog claim.
"""
import argparse
from pathlib import Path
import xml.etree.ElementTree as E
import rev10_digital_keyboard as kb

RAW=[f'KEY_RAW{i}' for i in range(8)]
KEYS=[f'KEY_{r}_{c}' for r in range(8) for c in range(8)]
INPUTS=[n for n in kb.INPUTS if n not in RAW]+KEYS
OUTPUTS=kb.OUTPUTS+RAW


def audit(root):
    kb.audit(root)
    expected={}
    for i in range(8):
        expected.update({('J101',i+1):f'ROW{i}',('J101',i+11):f'COL{i}',
                         (f'R{101+i}',1):f'KSEL_Q{i}',(f'R{101+i}',2):f'ROW_GATE{i}',
                         (f'R{111+i}',1):f'ROW_GATE{i}',(f'R{111+i}',2):'GND',
                         (f'Q{101+i}',1):f'ROW_GATE{i}',(f'Q{101+i}',2):'GND',
                         (f'Q{101+i}',3):f'ROW{i}',(f'R{121+i}',1):'+5V',
                         (f'R{121+i}',2):f'COL{i}'})
        r='U104' if i<6 else 'U105';j=i%6
        expected[r,(1,3,5,9,11,13)[j]]=f'COL{i}'
        expected[r,(2,4,6,8,10,12)[j]]=RAW[i]
    pins={}
    for net in root.findall('./nets/net'):
        for node in net.findall('node'):
            p=node.get('pin');k=node.get('ref'),int(p) if p.isdigit() else p
            if k in expected:
                if k in pins: raise ValueError('duplicate matrix pin')
                pins[k]=net.get('name').rsplit('/',1)[-1]
    for k,v in expected.items():
        if pins.get(k)!=v: raise ValueError(f'matrix {k}: {pins.get(k)} != {v}')
    print('PASS keyboard matrix selected pin contract')


def cases():
    for r in range(8):
        for c in range(8):
            panel=tuple((1<<c) if i==r else 0 for i in range(8))
            yield 1<<r,panel,0,0
            yield 1<<((r+1)%8),panel,0,0
    for mask in range(256):
        for pattern in range(4):
            panel=tuple(((mask*73+i*29+pattern*61)&255) if pattern else 0 for i in range(8))
            yield mask,panel,pattern>>1,pattern&1


def vectors():
    rows=[];release=ksel=stage=inp=0
    def bits(x): return [(x>>i)&1 for i in range(8)]
    def row(mask,panel,mode,vs,run=1,p3=0,p1=0,frame=0,kclk=0):
        nonlocal release,ksel,stage,inp
        if not run: release=ksel=0
        elif p3: release=1
        if run and kclk: ksel=mask
        raw=0
        for i,val in enumerate(panel):
            if ksel&(1<<i): raw|=val
        mux=vs if mode else raw>>7
        if not release: stage=inp=0
        elif p1: stage=(raw&127)|(mux<<7)
        elif frame: inp=stage
        rows.append([run,p3,p1,frame,kclk,mode,vs,0,1]+bits(mask)+[b for val in panel for b in bits(val)]+[release,mux]+bits(ksel)+bits(stage)+bits(inp)+bits(raw))
    for mask,panel,mode,vs in cases():
        args=(mask,panel,mode,vs)
        row(*args,run=0);row(*args);row(*args,p3=1);row(*args)
        row(*args,kclk=1);row(*args);row(*args,p1=1);row(*args)
        changed=(mask,tuple(v^255 for v in panel),mode,vs)
        row(*changed,frame=1);row(*changed);row(*args,run=0)
    assert len(rows)==12672
    return rows


def render(mutant=None):
    root=kb.render();es=root.find('visualElements');ws=root.find('wires')
    def label(e): return e.findtext('./elementAttributes/entry/string[2]')
    def point(e): return tuple(int(e.get(k)) for k in ('x','y'))
    for name in RAW:
        e,=[e for e in es if e.findtext('elementName')=='In' and label(e)==name]
        x,y=point(e.find('pos'));t,=[t for t in es if t.findtext('elementName')=='Tunnel' and label(t)==name and point(t.find('pos'))==(x+80,y)]
        w,=[w for w in ws if {point(p) for p in w}=={(x,y),(x+80,y)}]
        es.remove(e);es.remove(t);ws.remove(w)
    def el(kind,x,y,attrs=()):
        e=E.SubElement(es,'visualElement');E.SubElement(e,'elementName').text=kind;a=E.SubElement(e,'elementAttributes')
        for key,typ,v in attrs:
            t=E.SubElement(a,'entry');E.SubElement(t,'string').text=key;E.SubElement(t,typ).text=str(v)
        E.SubElement(e,'pos',x=str(x),y=str(y));return e
    def tap(n,x,y,xx,yy):
        el('Tunnel',x,y,[('NetName','string',n)]);w=E.SubElement(ws,'wire');E.SubElement(w,'p1',x=str(x),y=str(y));E.SubElement(w,'p2',x=str(xx),y=str(yy))
    def mux(a,b,s,o,x,y):
        el('Multiplexer',x,y);tap(a,x-40,y,x,y);tap(b,x-40,y+40,x,y+40);tap(s,x+20,y+80,x+20,y+40);tap(o,x+80,y+20,x+40,y+20)
    for i,n in enumerate(KEYS):
        y=100+i*40;el('In',2200,y,[('Label','string',n)]);tap(n,2280,y,2200,y)
    for c in range(8):
        acc='ZERO'
        for r in range(8):
            y=100+(c*8+r)*120
            select='ONE' if mutant=='unselected' else f'KSEL_Q{(r+1)%8 if mutant=="row" else r}'
            key=f'KEY_{r}_{(c+1)%8 if mutant=="column" else c}'
            target=RAW[c] if r==7 else f'MATRIX_{r}_{c}'
            mux(acc,'ONE',key,f'CONTACT_{r}_{c}',2600,y)
            mux(acc,f'CONTACT_{r}_{c}',select,target,2900,y)
            acc=target
        y=100+c*40;el('Out',3300,y,[('Label','string',RAW[c])]);tap(RAW[c],3260,y,3300,y)
    tc,=[e for e in es if e.findtext('elementName')=='Testcase']
    tc.find('./elementAttributes/entry/string[2]').text='ISA1_KEYBOARD_MATRIX'
    tc.find('.//dataString').text='\n'+' '.join(INPUTS+OUTPUTS)+'\n'+'\n'.join(' '.join(map(str,row)) for row in vectors())+'\n'
    E.indent(root);return root


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--netlist',type=Path);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if a.netlist: audit(E.parse(a.netlist).getroot())
    a.output.mkdir(parents=True,exist_ok=True)
    for n,m in [('matrix',None),('matrix-row','row'),('matrix-column','column'),('matrix-unselected','unselected')]:
        E.ElementTree(render(m)).write(a.output/f'{n}.dig',encoding='utf-8',xml_declaration=True)
    print('Generated 12672 rows per circuit, 1152 matrix cases')

if __name__=='__main__': main()
