"""Digital U1-U3 phase ring, U54 PC permission, U9A PC clock and U201 V_CLK.
Ideal independent clock branches and external POR/RUN permissions; no skew signoff.
"""
import argparse
from pathlib import Path
import xml.etree.ElementTree as ET

INPUTS='CLK_31M25 CLK_SRAM ATX_POR_A_N ATX_POR_B_N RUN_N REQ_SAMPLE_N ZERO ONE'.split()
OUTPUTS='PH0 PH1 PH2 PH3 PH4 PH0_N PH4_N FRAME_CLK V_CLK EXEC_ALLOW PC_STEP PC_CLK'.split()
PINS={
    'U1':{1:'+5V',2:'PH4',3:'CLK_31M25',4:'ATX_POR_A_N',5:'PH0',6:'PH0_N',7:'GND',9:'PH1',10:'+5V',11:'CLK_31M25',12:'PH0',13:'ATX_POR_A_N',14:'+5V'},
    'U2':{1:'ATX_POR_A_N',2:'PH1',3:'CLK_31M25',4:'+5V',5:'PH2',7:'GND',9:'PH3',10:'+5V',11:'CLK_31M25',12:'PH2',13:'ATX_POR_A_N',14:'+5V'},
    'U3':{1:'ATX_POR_B_N',2:'PH3',3:'CLK_31M25',4:'+5V',5:'PH4',6:'PH4_N',7:'GND',9:'FRAME_CLK',10:'+5V',11:'CLK_31M25',12:'PH4',13:'ATX_POR_B_N',14:'+5V'},
    'U9':{1:'RUN_N',2:'PC_STEP',3:'CLK_SRAM',4:'+5V',5:'PC_CLK',7:'GND',14:'+5V'},
    'U54':{1:'REQ_SAMPLE_N',2:'RUN_N',3:'EXEC_ALLOW',4:'PH4',5:'EXEC_ALLOW',6:'PC_STEP',7:'GND',14:'+5V'},
    'U231':{9:'POR_N',10:'+5V',8:'ATX_POR_A_N',12:'POR_N',13:'+5V',11:'ATX_POR_B_N'},
    'U58':{16:'CLK_31M25',6:'CLK_SRAM'},
    'U201':{4:'PH4',16:'V_CLK',1:'GND',19:'GND',10:'GND',20:'+5V'},
    'U42':{11:'V_CLK'}, 'U45':{11:'FRAME_CLK'}, 'U8':{3:'FRAME_CLK',11:'FRAME_CLK',5:'REQ_SAMPLE_N',9:'RUN_N'},
    'U10':{2:'PC_CLK'}, 'U11':{2:'PC_CLK'}, 'U12':{2:'PC_CLK'}, 'U13':{2:'PC_CLK'},
}


def audit(root):
    comps={c.get('ref'):c.findtext('value') for c in root.findall('./components/comp')}
    if sum(r.startswith('U') for r in comps)!=63: raise ValueError('candidate count')
    for r,f in {'U1':'ACT74','U2':'ACT74','U3':'ACT74','U9':'ACT74','U54':'ACT08','U231':'ACT08','U58':'CDC328','U201':'ACT244','U42':'ACT574','U45':'ACT74','U8':'ACT74',**{f'U{i}':'ACT161' for i in range(10,14)}}.items():
        if f not in comps.get(r,''): raise ValueError(f'{r} model')
    pins={}; names={}
    for net in root.findall('./nets/net'):
        full=net.get('name'); n=full.rsplit('/',1)[-1]
        for node in net.findall('node'):
            r,p=node.get('ref'),node.get('pin')
            if r not in PINS or not p.isdigit() or int(p) not in PINS[r]: continue
            p=int(p)
            if (r,p) in pins or names.setdefault(n,full)!=full: raise ValueError('duplicate/ambiguous clock net')
            pins[r,p]=n
    for r,ns in PINS.items():
        for p,n in ns.items():
            if pins.get((r,p))!=n: raise ValueError(f'{r}.{p}: {pins.get((r,p))} != {n}')
    print('PASS phase ring/PC clock exact pin contract')


def vectors():
    state=0; frame=pc=0; master=sr=0; rows=[]; pc_edges=frame_edges=0; allowed=0
    def row(m,s,a,b,run,req):
        nonlocal state,frame,pc,master,sr,pc_edges,frame_edges
        # POR branches are asserted/released together; split transient not modeled.
        assert a==b
        oldframe,oldpc=frame,pc
        if not run: pc=0
        elif s and not sr: pc=int(state==4 and req)
        if not a: state=0; frame=0
        elif m and not master: frame=int(state==4); state=(state+1)%5
        master,sr=m,s
        pc_edges+=int(pc and not oldpc); frame_edges+=int(frame and not oldframe)
        ph=[int(i==state) for i in range(5)]; ex=run&req
        rows.append([m,s,a,b,run,req,0,1]+ph+[1-ph[0],1-ph[4],frame,ph[4],ex,ph[4]&ex,pc])
    for req in (0,1):
        for run in (0,1):
            row(0,0,0,0,0,0); row(0,0,1,1,run,req)
            start_pc,start_frame=pc_edges,frame_edges
            for _ in range(64):
                for phase in range(5):
                    assert state==phase
                    # A settled CLK_SRAM edge sees the old phase before the ring moves.
                    row(0,1,1,1,run,req);row(0,0,1,1,run,req)
                    row(1,0,1,1,run,req);row(0,0,1,1,run,req)
            assert frame_edges-start_frame==64
            assert pc_edges-start_pc==64*run*req
            allowed+=64*run*req
    # Stop both clock branches in every phase; reset the ring and PC while stopped.
    for stop in range(5):
        row(0,0,0,0,0,0);row(0,0,1,1,1,1)
        for _ in range(stop): row(1,0,1,1,1,1);row(0,0,1,1,1,1)
        assert state==stop
        row(0,1,1,1,1,1);row(0,0,1,1,1,1)
        for req in (0,1,0,1): row(0,0,1,1,1,req)
        assert state==stop
        row(0,0,0,0,0,0); assert state==frame==pc==0
        row(0,0,1,1,1,1)
        row(1,0,1,1,1,1);row(0,0,1,1,1,1)
        assert state==1
    print(f'PASS oracle {len(rows)} rows, 256 full frames, {allowed} permitted PC pulses, five stopped-phase resets')
    return rows


def render(mut=None):
    r=ET.Element('circuit');ET.SubElement(r,'version').text='1';ET.SubElement(r,'attributes');es=ET.SubElement(r,'visualElements');ws=ET.SubElement(r,'wires')
    def el(k,x,y,attrs=()):
        e=ET.SubElement(es,'visualElement');ET.SubElement(e,'elementName').text=k;a=ET.SubElement(e,'elementAttributes')
        for key,typ,v in attrs:
            t=ET.SubElement(a,'entry');ET.SubElement(t,'string').text=key;ET.SubElement(t,typ).text=str(v)
        ET.SubElement(e,'pos',x=str(x),y=str(y));return e
    def wire(x,y,xx,yy):
        w=ET.SubElement(ws,'wire');ET.SubElement(w,'p1',x=str(x),y=str(y));ET.SubElement(w,'p2',x=str(xx),y=str(yy))
    def tap(n,x,y,xx,yy):
        el('Tunnel',x,y,[('NetName','string',n)]);wire(x,y,xx,yy)
    def mux(a,b,s,o,x,y):
        el('Multiplexer',x,y);tap(a,x-40,y,x,y);tap(b,x-40,y+40,x,y+40);tap(s,x+20,y+80,x+20,y+40);tap(o,x+80,y+20,x+40,y+20)
    def ff(d,clk,set_,reset,q,nq,x,y):
        el('D_FF_AS',x,y);tap(set_,x-40,y,x,y);tap(d,x-40,y+20,x,y+20);tap(clk,x-40,y+40,x,y+40);tap(reset,x-40,y+60,x,y+60)
        tap(q,x+100,y,x+60,y);tap(nq,x+100,y+20,x+60,y+20)
    for i,n in enumerate(INPUTS):
        y=100+i*40;el('In',100,y,[('Label','string',n)]);tap(n,180,y,100,y)
    for i,n in enumerate(('ATX_POR_A_N','ATX_POR_B_N','RUN_N')):
        mux('ONE','ZERO',n,('RESET_A','RESET_B','RESET_PC')[i],360+i*240,100)
    for i in range(5):
        d=f'PH{(i-1)%5}';d='PH3' if mut=='ring' and i==0 else d
        reset='RESET_A' if i<4 else 'RESET_B'
        ff(d,'CLK_31M25','ZERO' if mut=='preset' or i else reset,reset if i else 'ZERO',f'PH{i}',f'PH{i}_N',360+i*240,300)
    ff('PH4','CLK_31M25','ZERO','RESET_B','FRAME_CLK','FRAME_N',360,500)
    mux('ZERO','REQ_SAMPLE_N','RUN_N','EXEC_ALLOW',600,500)
    mux('ZERO','PH4','ONE' if mut=='permit' else 'EXEC_ALLOW','PC_STEP',840,500)
    ff('PC_STEP','CLK_SRAM','ZERO','RESET_PC','PC_CLK','PC_CLK_N',1080,500)
    # U201 channel is a noninverting buffer with OE permanently asserted.
    mux('PH4','ZERO','ZERO','V_CLK',360,700)
    for i,n in enumerate(OUTPUTS):
        y=100+i*40;el('Out',1800,y,[('Label','string',n)]);tap(n,1760,y,1800,y)
    e=el('Testcase',360,900,[('Label','string','ISA1_PHASE_CLOCK')]);a=e.find('elementAttributes');t=ET.SubElement(a,'entry');ET.SubElement(t,'string').text='Testdata';td=ET.SubElement(t,'testData');ET.SubElement(td,'dataString').text='\n'+' '.join(INPUTS+OUTPUTS)+'\n'+'\n'.join(' '.join(map(str,row)) for row in vectors())+'\n'
    ET.SubElement(r,'measurementOrdering');ET.indent(r);return r


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--netlist',type=Path);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if a.netlist: audit(ET.parse(a.netlist).getroot())
    a.output.mkdir(parents=True,exist_ok=True)
    for n,m in [('phase-clock',None),('phase-ring','ring'),('phase-preset','preset'),('phase-permit','permit')]: ET.ElementTree(render(m)).write(a.output/f'{n}.dig',encoding='utf-8',xml_declaration=True)

if __name__=='__main__': main()
