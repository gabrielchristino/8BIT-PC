"""Six physical source muxes + five register bank; ideal input clocks."""
import xml.etree.ElementTree as ET
from pathlib import Path
import argparse
SOURCES=('IMM','ADD','NAND','MEM_DATA','IN')
SELECT=('OP0','OP1','OP5')
REGS=('OPB','ACC','OUT','MAR_L','MAR_H')
INPUTS=[f'{s}{i}' for s in SOURCES for i in range(8)]+list(SELECT)+[f'CLK_{r}' for r in REGS]
OUTPUTS=[f'BUS{i}' for i in range(8)]+[f'{r}{i}' for r in REGS for i in range(8)]

def expected():
    m={}
    for k in range(2):
        p={1:'OP5',15:'GND',8:'GND',16:'+5V'}
        for j,(a,b,y) in enumerate(zip((2,5,14,11),(3,6,13,10),(4,7,12,9))):
            i=4*k+j; p.update({a:f'ADD{i}',b:f'NAND{i}',y:f'ALU_SEL{i}'})
        m[f'U{22+k}']=p
    for k in range(4):
        p={14:'OP0',2:'OP1',1:'GND',15:'GND',8:'GND',16:'+5V'}
        for j,(ds,y) in enumerate((((6,5,4,3),7),((10,11,12,13),9))):
            i=2*k+j; p.update(zip(ds,(f'IMM{i}',f'ALU_SEL{i}',f'MEM_DATA{i}',f'IN{i}'))); p[y]=f'BUS{i}'
        m[f'U{24+k}']=p
    return m

def extract(root):
    from rev10_digital_register_bank import extract as bank_extract
    bank_extract(root)
    comps={c.get('ref'):c.findtext('value') for c in root.findall('./components/comp')}
    pins={r:{} for r in expected()}; names={}
    for net in root.findall('./nets/net'):
        full=net.get('name'); n=full.rsplit('/',1)[-1]
        for node in net.findall('node'):
            r=node.get('ref')
            if r in pins:
                p=int(node.get('pin'))
                if p in pins[r] or names.setdefault(n,full)!=full: raise ValueError('duplicate pin/net')
                pins[r][p]=n
    if pins!=expected() or any(('ACT157' if r in ('U22','U23') else 'ACT153') not in comps.get(r,'') for r in pins) or 'U28' in comps or 'U29' in comps:
        raise ValueError('six-mux pin/device map')
    return pins

def bits(w): return ['X']*8 if w is None else [str((w>>i)&1) for i in range(8)]

def vectors():
    q=[None]*5
    for op in range(256):
        sel=[(op>>i)&1 for i in (0,1,5)]
        src=(0,2 if sel[2] else 1,3,4)[op&3]
        for reg in range(5):
            data=[(op*17+reg*53+s*41)&255 for s in range(5)]
            for phase in range(4):
                d=[v^(255 if phase>=2 else 0) for v in data]; bus=d[src]
                clk=[int(j==reg and phase in (1,2)) for j in range(5)]
                if phase==1: q[reg]=bus
                yield [b for v in d for b in bits(v)]+list(map(str,sel+clk))+bits(bus)+[b for v in q for b in bits(v)]

def render(pins,mutant=None):
    root=ET.Element('circuit'); ET.SubElement(root,'version').text='1'; ET.SubElement(root,'attributes')
    es=ET.SubElement(root,'visualElements'); ws=ET.SubElement(root,'wires')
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
    for i,n in enumerate(INPUTS):
        y=100+i*40; el('In',100,y,'Label',n); tap(n,180,y,100,y)
    for k in range(2):
        p=pins[f'U{22+k}']
        for j,(a,b,y) in enumerate(zip((2,5,14,11),(3,6,13,10),(4,7,12,9))):
            i=4*k+j; mux(p[a],p[b], 'OP0' if mutant=='select' else p[1],p[y],360,100+i*160)
    for k in range(4):
        p=pins[f'U{24+k}']
        for j,(ds,y) in enumerate((((6,5,4,3),7),((10,11,12,13),9))):
            i=2*k+j; a,b,c,d=[p[n] for n in ds]
            if mutant=='source' and i==0: a,b=b,a
            h=100+i*160; mux(a,b,p[14],f'LOW{i}',600,h); mux(c,d,p[14],f'HIGH{i}',840,h); mux(f'LOW{i}',f'HIGH{i}',p[2],p[y],1080,h)
            el('Out',1320,h,'Label',p[y]); tap(p[y],1280,h,1320,h)
    for j,r in enumerate(REGS):
        x=1440+j*240
        for i in range(8):
            y=100+i*100; tap(f'BUS{i}',x,y,x+40,y); tap(f'CLK_{r}',x,y+20,x+40,y+20); el('D_FF',x+40,y); el('Out',x+140,y,'Label',f'{r}{i}'); wire(x+100,y,x+140,y)
    a=el('Testcase',360,1500,'Label','ISA1_MUX_BANK'); e=ET.SubElement(a,'entry'); ET.SubElement(e,'string').text='Testdata'; d=ET.SubElement(e,'testData'); ET.SubElement(d,'dataString').text='\n'+' '.join(INPUTS+OUTPUTS)+'\n'+'\n'.join(' '.join(r) for r in vectors())+'\n'
    ET.SubElement(root,'measurementOrdering'); ET.indent(root); return root

def generate(pins,output):
    output.mkdir(parents=True,exist_ok=True)
    for name,mut in [('mux-bank',None),('mux-select','select'),('mux-source','source')]:
        ET.ElementTree(render(pins,mut)).write(output/f'{name}.dig',encoding='utf-8',xml_declaration=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--netlist',type=Path); p.add_argument('--output',required=True,type=Path); a=p.parse_args(); generate(extract(ET.parse(a.netlist).getroot()) if a.netlist else expected(),a.output)
