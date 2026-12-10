"""Netlist-backed functional model of U32 (74ACT574, OE grounded)."""
import argparse
from pathlib import Path
import xml.etree.ElementTree as ET

PINS = {1:'GND',10:'GND',11:'CLK_OUT',20:'+5V'} | {i+2:f'BUS{i}' for i in range(8)} | {19-i:f'OUT{i}' for i in range(8)}

def require(ok, msg):
    if not ok: raise ValueError(msg)

def extract(root):
    comps={c.get('ref'):c.findtext('value') for c in root.findall('./components/comp')}
    require(sum(r.startswith('U') for r in comps)==63 and 'U306' not in comps,'tuned passive candidate')
    require('ACT574' in comps.get('U32',''),'U32 device')
    pins={}
    for n in root.findall('./nets/net'):
        for x in n.findall('node'):
            if x.get('ref')=='U32':
                p=int(x.get('pin')); require(p not in pins,'duplicate U32 pin')
                pins[p]=n.get('name').rsplit('/',1)[-1]
    require(pins==PINS,'U32 pin mapping/OE/power')
    return pins

def vectors():
    old=None
    for word in range(256):
        yield word,0,old
        yield word,1,word
        yield word^255,1,word
        yield word^255,0,word
        old=word

def bits(word):
    return ['X']*8 if word is None else [str((word>>i)&1) for i in range(8)]

def render(pins, mutant=False):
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
    for i in range(8):
        y=100+i*100
        inp=1-i if mutant and i<2 else i
        el('In',360,y,pins[inp+2]); wire(360,y,400,y)
        el('D_FF',400,y); el('Out',540,y,pins[19-i]); wire(460,y,540,y)
        if i==0:
            el('In',160,y+20,pins[11]); wire(160,y+20,280,y+20)
        else: wire(280,y-80,280,y+20)
        wire(280,y+20,400,y+20)
    a=el('Testcase',160,980,'ISA1_OUT_REGISTER')
    e=ET.SubElement(a,'entry'); ET.SubElement(e,'string').text='Testdata'; d=ET.SubElement(e,'testData')
    header=' '.join([f'BUS{i}' for i in range(8)]+['CLK_OUT']+[f'OUT{i}' for i in range(8)])
    ET.SubElement(d,'dataString').text='\n'+header+'\n'+'\n'.join(' '.join(bits(w)+[str(c)]+bits(q)) for w,c,q in vectors())+'\n'
    ET.SubElement(root,'measurementOrdering'); ET.indent(root); return root

def selftest():
    root=ET.Element('export'); c=ET.SubElement(root,'components'); nets=ET.SubElement(root,'nets')
    for i in range(62): ET.SubElement(ET.SubElement(c,'comp',ref=f'U{i+100}'),'value').text='fixture'
    ET.SubElement(ET.SubElement(c,'comp',ref='U32'),'value').text='SN74ACT574N'
    for p,n in PINS.items(): ET.SubElement(ET.SubElement(nets,'net',name=n),'node',ref='U32',pin=str(p))
    pins=extract(root); good=render(pins); bad=render(pins,True)
    require(len(good.findall("./visualElements/visualElement[elementName='D_FF']"))==8,'FF count')
    require(len(list(vectors()))==1024,'vector count')
    q=None; clock=0; errors=0
    for w,c,expected in vectors():
        if not clock and c: q=w
        require(q==expected,'edge reference')
        if q is not None: errors+=((q&1)!=((q>>1)&1))
        clock=c
    require(errors==512,'mutation coverage')
    require(ET.tostring(good)!=ET.tostring(bad),'mutation unchanged')
    for p in (1,2,11,19,20):
        n=next(n for n in nets if n.find('node').get('pin')==str(p)); old=n.get('name'); n.set('name','WRONG')
        try: extract(root)
        except ValueError: pass
        else: raise ValueError('pin mutation accepted')
        n.set('name',old)
    print('PASS U32 exporter synthetic fixture: 1024 rows, 5 pin negatives, 512 predicted swapped-bit mismatches')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--selftest',action='store_true'); p.add_argument('--netlist',type=Path); p.add_argument('--output',type=Path); a=p.parse_args()
    if a.selftest: selftest()
    else:
        pins=extract(ET.parse(a.netlist).getroot()); a.output.mkdir(parents=True,exist_ok=True)
        for name,mutant in (('isa1-out.dig',False),('isa1-out-mutant.dig',True)):
            ET.ElementTree(render(pins,mutant)).write(a.output/name,encoding='utf-8',xml_declaration=True)
        print('Generated U32 eight-bit register from tuned netlist; Digital execution pending')
