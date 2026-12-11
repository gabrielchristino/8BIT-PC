"""U107/U9B tagged-opcode decode connected to the tested keyboard matrix.
External CPU operands/phase clocks; ideal PH3_AUX=PH3. Functional only.
"""
import argparse
from itertools import product
from pathlib import Path
import xml.etree.ElementTree as E
import rev10_digital_keyboard_matrix as matrix

NEW=['OP6','OP7','REQ_BLOCK','PH3','CLK_CAPTURE']
INPUTS=[n for n in matrix.INPUTS if n not in ('KSEL_CLK','PH3_AUX')]+NEW
OUTPUTS=matrix.OUTPUTS+['KSEL_D_N','KSEL_CLK']
PINS={'U107':{1:'OP6',2:'OP7',3:'GND',4:'REQ_BLOCK',5:'GND',6:'PH3',8:'GND',14:'KSEL_D_N',16:'+5V'},
      'U9':{8:'KSEL_CLK',10:'RUN_N',11:'CLK_CAPTURE',12:'KSEL_D_N',13:'+5V'},
      'U4':{5:'OP6'},'U14':{20:'OP6',21:'OP7'},'U101':{11:'KSEL_CLK'},
      'U201':{6:'PH3',14:'PH3_AUX'},'U7':{11:'PH3_AUX'}}


def audit(root):
    matrix.audit(root)
    comps={c.get('ref'):c.findtext('value') for c in root.findall('./components/comp')}
    for r,m in (('U107','ACT138'),('U9','ACT74'),('U201','ACT244')):
        if m not in comps.get(r,''): raise ValueError(f'{r} model')
    pins={};names={}
    for net in root.findall('./nets/net'):
        full=net.get('name');n=full.rsplit('/',1)[-1]
        for node in net.findall('node'):
            r,p=node.get('ref'),node.get('pin')
            if r not in PINS or not p.isdigit() or int(p) not in PINS[r]: continue
            k=r,int(p)
            if k in pins or names.setdefault(n,full)!=full: raise ValueError('duplicate/ambiguous KSEL net')
            pins[k]=n
    for r,ps in PINS.items():
        for p,n in ps.items():
            if pins.get((r,p))!=n: raise ValueError(f'{r}.{p}: {pins.get((r,p))} != {n}')
    print('PASS KSEL opcode/clock physical pin contract')


def vectors():
    rows=[];release=ksel=stage=inp=clock=0;prev_p3=prev_p1=prev_f=prev_c=0
    def bits(x): return [(x>>i)&1 for i in range(8)]
    def row(imm,panel,mode,vs,tag=1,block=0,run=1,p3=0,p1=0,frame=0,cap=0):
        nonlocal release,ksel,stage,inp,clock,prev_p3,prev_p1,prev_f,prev_c
        dn=int(not(tag==1 and not block and p3))
        oldclock=clock
        if not run: clock=release=ksel=0
        else:
            if p3 and not prev_p3: release=1
            if cap and not prev_c: clock=1-dn
            if clock and not oldclock: ksel=imm
        raw=0
        for i,val in enumerate(panel):
            if ksel&(1<<i): raw|=val
        mux=vs if mode else raw>>7
        if not release: stage=inp=0
        elif p1 and not prev_p1: stage=(raw&127)|(mux<<7)
        elif frame and not prev_f: inp=stage
        prev_p3,prev_p1,prev_f,prev_c=p3,p1,frame,cap
        values=[run,p1,frame,mode,vs,0,1]+bits(imm)+[b for v in panel for b in bits(v)]+[tag&1,tag>>1,block,p3,cap]
        rows.append(values+[release,mux]+bits(ksel)+bits(stage)+bits(inp)+bits(raw)+[dn,clock])
    cases=list(product((0,1,2,3),(0,1),(0,1),(0,1),(0,1,2,4,8,16,32,64,128)))
    cases.extend((1,0,1,1,mask) for mask in range(256))
    for idx,(tag,block,phase,run,mask) in enumerate(cases):
        panel=tuple((1<<i)|((idx*17+i*13)&255) for i in range(8));mode=idx&1;vs=(idx>>1)&1
        seed=1<<((idx+3)%8);a=(seed,panel,mode,vs);b=(mask,panel,mode,vs)
        row(*a,run=0);row(*a);row(*a,p3=1);row(*a,p3=1,cap=1);row(*a);row(*a,cap=1);row(*a)
        assert ksel==seed and clock==0
        kw=dict(tag=tag,block=block,run=run,p3=phase)
        row(*b,**kw);row(*b,cap=1,**kw)
        expected=mask if run and tag==1 and not block and phase else seed if run else 0
        assert ksel==expected
        row(mask^255,panel,mode,vs,cap=1,**kw);assert ksel==expected
        row(*b,run=run);row(*b,run=run,cap=1);row(*b,run=run)
        row(*b,run=run,p1=1);row(*b,run=run)
        row(mask,tuple(v^255 for v in panel),mode,vs,run=run,frame=1)
        row(*b,run=0)
    assert len(cases)==544 and len(rows)==9248
    return rows


def render(mutant=None):
    root=matrix.render();es=root.find('visualElements');ws=root.find('wires')
    def label(e): return e.findtext('./elementAttributes/entry/string[2]')
    def point(e): return tuple(int(e.get(k)) for k in ('x','y'))
    for name in ('KSEL_CLK','PH3_AUX'):
        e,=[e for e in es if e.findtext('elementName')=='In' and label(e)==name]
        x,y=point(e.find('pos'));t,=[t for t in es if t.findtext('elementName')=='Tunnel' and label(t)==name and point(t.find('pos'))==(x+80,y)]
        w,=[w for w in ws if {point(p) for p in w}=={(x,y),(x+80,y)}]
        es.remove(e);es.remove(t);ws.remove(w)
    for e in es:
        if e.findtext('elementName')=='Tunnel' and label(e)=='PH3_AUX': e.find('./elementAttributes/entry/string[2]').text='PH3'
    def el(kind,x,y,attrs=()):
        e=E.SubElement(es,'visualElement');E.SubElement(e,'elementName').text=kind;a=E.SubElement(e,'elementAttributes')
        for key,typ,v in attrs:
            t=E.SubElement(a,'entry');E.SubElement(t,'string').text=key;E.SubElement(t,typ).text=str(v)
        E.SubElement(e,'pos',x=str(x),y=str(y));return e
    def tap(n,x,y,xx,yy):
        el('Tunnel',x,y,[('NetName','string',n)]);w=E.SubElement(ws,'wire');E.SubElement(w,'p1',x=str(x),y=str(y));E.SubElement(w,'p2',x=str(xx),y=str(yy))
    def mux(a,b,s,o,x,y):
        el('Multiplexer',x,y);tap(a,x-40,y,x,y);tap(b,x-40,y+40,x,y+40);tap(s,x+20,y+80,x+20,y+40);tap(o,x+80,y+20,x+40,y+20)
    for i,n in enumerate(NEW):
        y=100+i*40;el('In',3600,y,[('Label','string',n)]);tap(n,3680,y,3600,y)
    mux('OP6','ZERO','OP7','TAG',4000,100) if mutant!='tag' else mux('OP7','ZERO','OP6','TAG',4000,100)
    mux('ZERO','TAG','PH3','PHASE_TAG',4240,100)
    mux('PHASE_TAG','ZERO','ZERO' if mutant=='block' else 'REQ_BLOCK','KSEL_REQ',4480,100)
    mux('ONE','ZERO','KSEL_REQ','KSEL_D_N',4720,100)
    el('D_FF_AS',5000,100);tap('RUN_RESET',4960,100,5000,100);tap('KSEL_D_N',4960,120,5000,120)
    tap('PH3' if mutant=='clock' else 'CLK_CAPTURE',4960,140,5000,140);tap('ZERO',4960,160,5000,160);tap('KSEL_Q_N_UNUSED',5100,100,5060,100);tap('KSEL_CLK',5100,120,5060,120)
    for i,n in enumerate(OUTPUTS[-2:]):
        y=300+i*40;el('Out',5300,y,[('Label','string',n)]);tap(n,5260,y,5300,y)
    tc,=[e for e in es if e.findtext('elementName')=='Testcase'];tc.find('./elementAttributes/entry/string[2]').text='ISA1_KSEL'
    tc.find('.//dataString').text='\n'+' '.join(INPUTS+OUTPUTS)+'\n'+'\n'.join(' '.join(map(str,row)) for row in vectors())+'\n'
    E.indent(root);return root


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--netlist',type=Path);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if a.netlist: audit(E.parse(a.netlist).getroot())
    a.output.mkdir(parents=True,exist_ok=True)
    for n,m in [('ksel',None),('ksel-tag','tag'),('ksel-block','block'),('ksel-clock','clock')]:
        E.ElementTree(render(m)).write(a.output/f'{n}.dig',encoding='utf-8',xml_declaration=True)
    print('Generated 9248 rows per circuit, 544 KSEL cases')

if __name__=='__main__': main()
