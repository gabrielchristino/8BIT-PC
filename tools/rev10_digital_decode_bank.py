"""U4 destination decoder and U5/U6/U7A registered clocks, normal RUN only."""
import argparse
from pathlib import Path
import xml.etree.ElementTree as ET
import rev10_digital_mux_bank as bank

REGS=bank.REGS
DSTS=[f'DST_{r}_N' for r in REGS]
CLKS=[f'CLK_{r}' for r in REGS]
CONTROL=['OP2','OP3','OP4','OP6','OP7','REQ_BLOCK','PH3','CLK_CAPTURE','ZERO','ONE']
INPUTS=bank.INPUTS[:-5]+CONTROL
OUTPUTS=bank.OUTPUTS+DSTS+CLKS


def expected():
    return {'U4':{1:'OP2',2:'OP3',3:'OP4',4:'REQ_BLOCK',5:'OP6',6:'PH3',8:'GND',16:'+5V',**dict(zip((15,14,13,12,11),DSTS))},
            'U5':{1:'+5V',2:DSTS[0],3:'CLK_CAPTURE',4:'RUN_N',6:CLKS[0],7:'GND',8:CLKS[1],10:'RUN_N',11:'CLK_CAPTURE',12:DSTS[1],13:'+5V',14:'+5V'},
            'U6':{1:'+5V',2:DSTS[2],3:'CLK_CAPTURE',4:'RUN_N',6:CLKS[2],7:'GND',8:CLKS[3],10:'RUN_N',11:'CLK_CAPTURE',12:DSTS[3],13:'+5V',14:'+5V'},
            'U7':{1:'+5V',2:DSTS[4],3:'CLK_CAPTURE',4:'RUN_N',6:CLKS[4],7:'GND',14:'+5V'}}


def extract(root):
    mux=bank.extract(root)
    comps={c.get('ref'):c.findtext('value') for c in root.findall('./components/comp')}
    wanted=expected(); pins={r:{} for r in wanted}; names={}
    for net in root.findall('./nets/net'):
        full=net.get('name'); n=full.rsplit('/',1)[-1]
        for node in net.findall('node'):
            r=node.get('ref'); p=node.get('pin')
            if r in wanted and int(p) in wanted[r]:
                p=int(p)
                if p in pins[r] or names.setdefault(n,full)!=full: raise ValueError('duplicate decoder pin/net')
                pins[r][p]=n
    if pins!=wanted or 'ACT138' not in comps.get('U4','') or any('ACT74' not in comps.get(r,'') for r in ('U5','U6','U7')):
        raise ValueError(f'decoder/capture map: {pins}')
    return mux,pins


def vectors():
    q=[None]*5; clocks=[0]*5
    # Initial decoder disabled; first sampled inactive clocks establish known state.
    for op in range(256):
        select=[(op>>i)&1 for i in (0,1,5)]
        extra=[(op>>i)&1 for i in (2,3,4,6,7)]
        target=(op>>2)&7
        src=(0,2 if op&32 else 1,3,4)[op&3]
        for block in (0,1):
            for phase,(ph,cap) in enumerate(((0,0),(0,1),(0,0),(1,0),(1,1),(1,0),(0,0),(0,1),(0,0))):
                data=[(op*17+block*29+s*41+(93 if phase>=5 else 0))&255 for s in range(5)]
                d=[int(not(ph and not block and not(op&64) and target==j)) for j in range(5)]
                if cap:
                    new=[1-v for v in d]
                    for j in range(5):
                        if new[j] and not clocks[j]: q[j]=data[src]
                    clocks=new
                yield [b for v in data for b in bank.bits(v)]+list(map(str,select+extra+[block,ph,cap,0,1]))+bank.bits(data[src])+[b for v in q for b in bank.bits(v)]+list(map(str,d))+( ['X']*5 if op==0 and block==0 and phase==0 else list(map(str,clocks)) )


def render(mux_pins,pins,mutant=None):
    root=bank.render(mux_pins); es=root.find('visualElements'); ws=root.find('wires')
    # Remove ideal clock input drivers, preserve all existing mux/bank elements.
    for e in list(es):
        if e.findtext('elementName')=='In' and any(a.text in CLKS for a in e.findall('./elementAttributes/entry/string')):
            pos=e.find('pos'); y=pos.get('y'); es.remove(e)
            for t in list(es):
                p=t.find('pos')
                if t.findtext('elementName')=='Tunnel' and p.get('x')=='180' and p.get('y')==y: es.remove(t)
            for w in list(ws):
                if w.find('p1').get('y')==y and w.find('p1').get('x')=='180' and w.find('p2').get('x')=='100': ws.remove(w)
    def el(kind,x,y,key=None,value=None):
        e=ET.SubElement(es,'visualElement'); ET.SubElement(e,'elementName').text=kind; a=ET.SubElement(e,'elementAttributes')
        if key:
            t=ET.SubElement(a,'entry'); ET.SubElement(t,'string').text=key; ET.SubElement(t,'string').text=value
        ET.SubElement(e,'pos',x=str(x),y=str(y)); return a
    def wire(x,y,xx,yy):
        w=ET.SubElement(ws,'wire'); ET.SubElement(w,'p1',x=str(x),y=str(y)); ET.SubElement(w,'p2',x=str(xx),y=str(yy))
    def tap(n,x,y,xx,yy):
        el('Tunnel',x,y,'NetName',n); wire(x,y,xx,yy)
    def mux(a,b,s,o,x,y):
        el('Multiplexer',x,y); tap(a,x-40,y,x,y); tap(b,x-40,y+40,x,y+40); tap(s,x+20,y+80,x+20,y+40); tap(o,x+80,y+20,x+40,y+20)
    for i,n in enumerate(CONTROL):
        y=2300+i*40; el('In',100,y,'Label',n); tap(n,180,y,100,y)
    p=pins['U4']; mux('ZERO',p[6],p[4],'ENABLE1',360,2300) if mutant=='enable' else mux(p[6],'ZERO',p[4],'ENABLE1',360,2300)
    mux('ENABLE1','ZERO',p[5],'ENABLE',600,2300)
    for j,r in enumerate(REGS):
        y=2500+j*160; prev='ENABLE'
        for k,pin in enumerate((1,2,3)):
            bit=(j>>k)&1; a,b=('ZERO',prev) if bit else (prev,'ZERO'); dest=f'MATCH{j}_{k}'; select=p[pin]
            if mutant=='address' and k==0: select=p[2]
            mux(a,b,select,dest,360+k*240,y); prev=dest
        # Inversion implements physical active-low Y and ACT74 /Q output.
        mux('ONE','ZERO',prev,p[(15,14,13,12,11)[j]],1080,y)
        el('Out',1320,y,'Label',DSTS[j]); tap(DSTS[j],1280,y,1320,y)
        el('D_FF',1480,y); tap(DSTS[j],1440,y,1480,y); tap('CLK_CAPTURE',1440,y+20,1480,y+20)
        # D_FF complement output is Qbar at y+20.
        tap(CLKS[j],1580,y+20,1540,y+20); el('Out',1660,y,'Label',CLKS[j]); tap(CLKS[j],1620,y,1660,y)
    a=next(e for e in es if e.findtext('elementName')=='Testcase'); a.find('./elementAttributes/entry/string[2]').text='ISA1_DECODE_BANK'
    a.find('.//dataString').text='\n'+' '.join(INPUTS+OUTPUTS)+'\n'+'\n'.join(' '.join(r) for r in vectors())+'\n'
    ET.indent(root); return root


def generate(mux,pins,out):
    out.mkdir(parents=True,exist_ok=True)
    for name,mut in [('decode-bank',None),('decode-address','address'),('decode-enable','enable')]:
        ET.ElementTree(render(mux,pins,mut)).write(out/f'{name}.dig',encoding='utf-8',xml_declaration=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--netlist',type=Path); p.add_argument('--output',required=True,type=Path); a=p.parse_args(); generate(*(extract(ET.parse(a.netlist).getroot()) if a.netlist else (bank.expected(),expected())),a.output)
