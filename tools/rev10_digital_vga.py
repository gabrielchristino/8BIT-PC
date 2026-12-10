"""Export the actual tuned VGA logic cone to Digital v0.31; no analog model."""
import argparse
from itertools import product
from pathlib import Path
import xml.etree.ElementTree as ET

GATES=((1,2,3),(4,5,6),(9,10,8),(12,13,11))
INPUTS=tuple(f'OUT{i}' for i in range(6))+('VISIBLE_A','VISIBLE_B','VGA_HSYNC_N','VGA_VSYNC_N','VCC')
OUTPUTS=tuple(f'RGB_BIT{i}' for i in range(6))+('VGA_HSYNC_DRIVE','VGA_VSYNC_DRIVE')
EXPECTED=tuple((f'OUT{i}','VISIBLE_A' if i<4 else 'VISIBLE_B',f'RGB_BIT{i}') for i in range(6))+(('VGA_HSYNC_N','+5V','VGA_HSYNC_DRIVE'),('VGA_VSYNC_N','+5V','VGA_VSYNC_DRIVE'))

def require(condition,message):
    if not condition: raise ValueError(message)

def extract(root):
    comps={c.get('ref'):c.findtext('value') for c in root.findall('./components/comp')}
    require(sum(r.startswith('U') for r in comps)==63 and 'U306' not in comps,'not tuned passive candidate')
    for i in range(6): require(comps.get(f'R{301+i}')==('1300R' if i%2==0 else '680R'),'tuned resistor values')
    pins={}
    for n in root.findall('./nets/net'):
        for x in n.findall('node'):
            k=(x.get('ref'),int(x.get('pin'))) if x.get('ref') in ('U301','U302') else None
            if k is not None:
                require(k not in pins,'duplicate gate pin')
                pins[k]=n.get('name').rsplit('/',1)[-1]
    rows=[]
    for r in ('U301','U302'):
        require('ACT08' in comps.get(r,''),'gate device')
        require(pins[r,7]=='GND' and pins[r,14]=='+5V','gate power')
        rows.extend(tuple(pins[r,k] for k in g) for g in GATES)
    require(tuple(rows)==EXPECTED,'VGA gate mapping')
    return rows

def truth():
    yield ' '.join(INPUTS+OUTPUTS)
    for bits in product((0,1),repeat=10):
        values=bits+(1,)
        expected=tuple(bits[i]&bits[6 if i<4 else 7] for i in range(6))+bits[8:10]
        yield ' '.join(map(str,values+expected))

def render(rows,mutant=False):
    root=ET.Element('circuit'); ET.SubElement(root,'version').text='1'; ET.SubElement(root,'attributes')
    elements=ET.SubElement(root,'visualElements'); wires=ET.SubElement(root,'wires')
    def el(kind,x,y,label=None):
        e=ET.SubElement(elements,'visualElement'); ET.SubElement(e,'elementName').text=kind
        a=ET.SubElement(e,'elementAttributes')
        if label is not None:
            en=ET.SubElement(a,'entry'); ET.SubElement(en,'string').text='Label'; ET.SubElement(en,'string').text=label
        ET.SubElement(e,'pos',x=str(x),y=str(y)); return a
    def wire(x,y,xx,yy):
        w=ET.SubElement(wires,'wire'); ET.SubElement(w,'p1',x=str(x),y=str(y)); ET.SubElement(w,'p2',x=str(xx),y=str(yy))
    last={}
    for i,(a,b,out) in enumerate(rows):
        y=100+i*100
        if mutant and i<2: a=rows[1-i][0]
        el('In',360,y,a); wire(360,y,400,y)
        if b not in last:
            el('In',160,y+40,'VCC' if b=='+5V' else b); wire(160,y+40,280,y+40)
        else: wire(280,last[b],280,y+40)
        last[b]=y+40; wire(280,y+40,400,y+40)
        el('And',400,y); el('Out',540,y+20,out); wire(460,y+20,540,y+20)
    a=el('Testcase',160,980,'ISA1_RGB_SYNC')
    e=ET.SubElement(a,'entry'); ET.SubElement(e,'string').text='Testdata'; d=ET.SubElement(e,'testData'); ET.SubElement(d,'dataString').text='\n'+'\n'.join(truth())+'\n'
    ET.SubElement(root,'measurementOrdering'); ET.indent(root); return root

def selftest():
    root=ET.Element('export'); c=ET.SubElement(root,'components'); nets=ET.SubElement(root,'nets')
    def comp(ref,val): ET.SubElement(ET.SubElement(c,'comp',ref=ref),'value').text=val
    for i in range(61): comp(f'U{i}','fixture')
    for i in range(6): comp(f'R{301+i}','1300R' if i%2==0 else '680R')
    nd={}
    def pin(ref,k,name):
        if name not in nd: nd[name]=ET.SubElement(nets,'net',name=name)
        return ET.SubElement(nd[name],'node',ref=ref,pin=str(k))
    for j,r in enumerate(('U301','U302')):
        comp(r,'SN74ACT08N'); pin(r,7,'GND'); pin(r,14,'+5V')
        for g,row in zip(GATES,EXPECTED[j*4:j*4+4],strict=True):
            for k,n in zip(g,row,strict=True): pin(r,k,n)
    rows=extract(root); good=render(rows); bad=render(rows,True)
    require(len(list(truth()))==1025,'truth table size')
    require(len(good.findall("./visualElements/visualElement[elementName='And']"))==8,'gate count')
    require(len(good.findall("./visualElements/visualElement[elementName='In']"))==11,'input count')
    require(ET.tostring(good)!=ET.tostring(bad),'mutation unchanged')
    x=nd['OUT0'].find('node'); x.set('pin','2')
    try: extract(root)
    except ValueError: pass
    else: raise ValueError('bad pin accepted')
    print('PASS Digital VGA exporter synthetic fixture, 1024 vectors, pin mutation')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--selftest',action='store_true'); p.add_argument('--netlist',type=Path); p.add_argument('--output',type=Path); a=p.parse_args()
    if a.selftest: selftest()
    else:
        rows=extract(ET.parse(a.netlist).getroot()); a.output.mkdir(parents=True,exist_ok=True)
        for name,mutant in (('isa1-vga.dig',False),('isa1-vga-mutant.dig',True)):
            ET.ElementTree(render(rows,mutant)).write(a.output/name,encoding='utf-8',xml_declaration=True)
        print('Generated eight-gate VGA logic cone from tuned netlist; 1024 vectors; Digital execution pending')
