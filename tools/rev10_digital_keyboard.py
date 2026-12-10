"""Digital keyboard latch path (U101/U102/U103, U7B, native IN7 mux).
Ideal logic: conditioned KEY_RAW inputs, KSEL_CLK and phase clocks external.
Not a matrix electrical model or full CPU integration.
"""
import argparse
from pathlib import Path
import xml.etree.ElementTree as E

INPUTS = ['RUN_N','PH3_AUX','PH1','FRAME_CLK','KSEL_CLK','MAR_H7','VGA_VSYNC_N','ZERO','ONE'] + [f'{p}{i}' for p in ('IMM','KEY_RAW') for i in range(8)]
OUTPUTS = ['KBD_INPUT_RUN_N','KEY_MUX7'] + [f'{p}{i}' for p in ('KSEL_Q','KEY_STAGE1','IN') for i in range(8)]
D=(3,4,7,8,13,14,17,18); Q=(2,5,6,9,12,15,16,19)
PINS={r:{1:rst,10:'GND',11:clk,20:'+5V',**dict(zip(D,src)),**dict(zip(Q,(f'{dst}{i}' for i in range(8))))} for r,rst,clk,src,dst in (
 ('U101','RUN_N','KSEL_CLK',[f'IMM{i}' for i in range(8)],'KSEL_Q'),
 ('U102','KBD_INPUT_RUN_N','PH1',[f'KEY_RAW{i}' for i in range(7)]+['KEY_MUX7'],'KEY_STAGE1'),
 ('U103','KBD_INPUT_RUN_N','FRAME_CLK',[f'KEY_STAGE1{i}' for i in range(8)],'IN'))}
PINS.update(U7={9:'KBD_INPUT_RUN_N',10:'+5V',11:'PH3_AUX',12:'+5V',13:'RUN_N'},U34={12:'MAR_H7'},U221={9:'KEY_RAW7',8:'KEY_TERM_N',12:'KEY_TERM_N',13:'SYNC_TERM_N',11:'KEY_MUX7'})


def audit(root):
    comps={c.get('ref'):c.findtext('value') for c in root.findall('./components/comp')}
    if sum(r.startswith('U') for r in comps)!=63: raise ValueError('candidate count')
    pins={}
    for n in root.findall('./nets/net'):
        for p in n.findall('node'):
            r,k=p.get('ref'),p.get('pin')
            if r in PINS and k.isdigit() and int(k) in PINS[r]:
                key=r,int(k)
                if key in pins: raise ValueError('duplicate pin')
                pins[key]=n.get('name').rsplit('/',1)[-1]
    for r,ps in PINS.items():
        for p,n in ps.items():
            if pins.get((r,p))!=n: raise ValueError(f'{r}.{p}: {pins.get((r,p))} != {n}')
    print('PASS keyboard selected pin contract')


def vectors():
    rows=[]; released=ksel=stage=inp=0
    def bits(x): return [(x>>i)&1 for i in range(8)]
    def row(run=1,p3=0,p1=0,frame=0,kclk=0,mode=0,vs=0,imm=0,key=0):
        nonlocal released,ksel,stage,inp
        mux=(vs if mode else key>>7)&1
        if not run: released=ksel=0
        elif p3: released=1
        if run and kclk: ksel=imm
        if not released: stage=inp=0
        elif p1: stage=(key&127)|(mux<<7)
        elif frame: inp=stage
        rows.append([run,p3,p1,frame,kclk,mode,vs,0,1]+bits(imm)+bits(key)+[released,mux]+bits(ksel)+bits(stage)+bits(inp))
    for value in range(256):
        for mode in (0,1):
            for vs in (0,1):
                key=(value*73+19)&255
                kw=dict(mode=mode,vs=vs,imm=value,key=key)
                row(run=0,**kw); row(**kw); row(p1=1,**kw);row(**kw);row(frame=1,**kw);row(**kw)
                row(p3=1,**kw);row(**kw);row(kclk=1,**kw);row(**kw)
                row(p1=1,**kw);row(**kw);row(frame=1,**{**kw,'key':key^255});row(**kw)
                row(run=0,**kw)
    assert len(rows)==15360
    return rows


def render(mutant=None):
    r=E.Element('circuit');E.SubElement(r,'version').text='1';E.SubElement(r,'attributes');es=E.SubElement(r,'visualElements');ws=E.SubElement(r,'wires')
    def el(kind,x,y,attrs=()):
        e=E.SubElement(es,'visualElement');E.SubElement(e,'elementName').text=kind;a=E.SubElement(e,'elementAttributes')
        for key,typ,v in attrs:
            t=E.SubElement(a,'entry');E.SubElement(t,'string').text=key;E.SubElement(t,typ).text=str(v)
        E.SubElement(e,'pos',x=str(x),y=str(y));return e
    def tap(n,x,y,xx,yy):
        el('Tunnel',x,y,[('NetName','string',n)]);w=E.SubElement(ws,'wire');E.SubElement(w,'p1',x=str(x),y=str(y));E.SubElement(w,'p2',x=str(xx),y=str(yy))
    def mux(a,b,s,o,x,y):
        el('Multiplexer',x,y);tap(a,x-40,y,x,y);tap(b,x-40,y+40,x,y+40);tap(s,x+20,y+80,x+20,y+40);tap(o,x+80,y+20,x+40,y+20)
    def ff(d,clk,rst,q,nq,x,y):
        el('D_FF_AS',x,y);tap('ZERO',x-40,y,x,y);tap(d,x-40,y+20,x,y+20);tap(clk,x-40,y+40,x,y+40);tap(rst,x-40,y+60,x,y+60);tap(q,x+100,y,x+60,y);tap(nq,x+100,y+20,x+60,y+20)
    for i,n in enumerate(INPUTS):
        y=100+i*40;el('In',100,y,[('Label','string',n)]);tap(n,180,y,100,y)
    mux('ONE','ZERO','RUN_N','RUN_RESET',360,100)
    ff('ONE','PH1' if mutant=='release' else 'PH3_AUX','RUN_RESET','KBD_INPUT_RUN_N','KBD_RESET',600,100)
    mux('KEY_RAW7','KEY_RAW7' if mutant=='mux' else 'VGA_VSYNC_N','MAR_H7','KEY_MUX7',360,250)
    for i in range(8):
        y=400+i*120
        ff(f'IMM{i}','KSEL_CLK','RUN_RESET',f'KSEL_Q{i}',f'NK{i}',600,y)
        ff(f'KEY_RAW{i}' if i<7 else 'KEY_MUX7','PH1','KBD_RESET',f'KEY_STAGE1{i}',f'NS{i}',900,y)
        ff(f'KEY_STAGE1{i}','PH1' if mutant=='capture' else 'FRAME_CLK','KBD_RESET',f'IN{i}',f'NI{i}',1200,y)
    for i,n in enumerate(OUTPUTS):
        y=100+i*40;el('Out',1540,y,[('Label','string',n)]);tap(n,1500,y,1540,y)
    e=el('Testcase',1800,1800,[('Label','string','ISA1_KEYBOARD')]);a=e.find('elementAttributes');t=E.SubElement(a,'entry');E.SubElement(t,'string').text='Testdata';td=E.SubElement(t,'testData');E.SubElement(td,'dataString').text='\n'+' '.join(INPUTS+OUTPUTS)+'\n'+'\n'.join(' '.join(map(str,row)) for row in vectors())+'\n'
    E.SubElement(r,'measurementOrdering');E.indent(r);return r


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--netlist',type=Path);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if a.netlist: audit(E.parse(a.netlist).getroot())
    a.output.mkdir(parents=True,exist_ok=True)
    for name,m in [('keyboard',None),('keyboard-mux','mux'),('keyboard-release','release'),('keyboard-capture','capture')]:
        E.ElementTree(render(m)).write(a.output/f'{name}.dig',encoding='utf-8',xml_declaration=True)
    print('Generated 15360 rows per circuit, 1024 selection/mode/sync cases')

if __name__=='__main__': main()
