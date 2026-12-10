"""Real ADD/NAND ROM images feeding the registered CPU bank; ideal phases."""
import argparse
from pathlib import Path
import xml.etree.ElementTree as ET
import rev10_digital_decode_bank as decode

ADDR=(12,11,10,9,8,7,6,5,27,26,23,25,4,28,29,3,2,30)
DATA=(13,14,15,17,18,19,20,21)
OPERANDS=[f'{r}{i}' for r in ('ACC','OPB') for i in range(8)]
ALU=[f'{r}{i}' for r in ('ADD','NAND') for i in range(8)]
INPUTS=[n for n in decode.INPUTS if n not in ALU]
OUTPUTS=decode.OUTPUTS+ALU
PHASES=((0,0),(0,1),(0,0),(1,0),(1,1),(1,0),(0,0),(0,1),(0,0))


def expected():
    return {ref:{**dict(zip(ADDR,OPERANDS+['GND','GND'])),**dict(zip(DATA,[f'{name}{i}' for i in range(8)])),16:'GND',22:'GND',24:'GND',31:'+5V',32:'+5V'} for ref,name in (('U20','ADD'),('U21','NAND'))}


def extract(root):
    mux,ctrl=decode.extract(root)
    comps={c.get('ref'):c.findtext('value') for c in root.findall('./components/comp')}
    want=expected(); pins={r:{} for r in want}; names={}
    for net in root.findall('./nets/net'):
        full=net.get('name'); n=full.rsplit('/',1)[-1]
        for node in net.findall('node'):
            r=node.get('ref')
            if r in want:
                p=int(node.get('pin'))
                if p==1 and n.startswith('unconnected-'): continue
                if p in pins[r] or names.setdefault(n,full)!=full: raise ValueError('duplicate ALU pin/net')
                pins[r][p]=n
    if pins!=want or any(comps.get(r)!='SST39SF020A-55-4I-NHE' for r in want):
        raise ValueError(f'ALU Flash pin/model map: {pins}')
    return mux,ctrl,pins


def read_images(directory):
    images=tuple((directory/f'alu_{n}.bin').read_bytes() for n in ('add','nand'))
    for j,img in enumerate(images):
        if len(img)!=131072 or img[65536:]!=b'\xff'*65536: raise ValueError('ALU image size/padding')
        for i,value in enumerate(img[:65536]):
            a,b=i&255,i>>8
            want=((a+b)&255) if j==0 else (~(a&b)&255)
            if value!=want: raise ValueError(f'ALU image {j} address {i:04x}')
    return images


def vectors():
    q=[None]*5; clocks=[0]*5; count=0
    def alu():
        b,a=q[:2]
        return [None,None] if a is None or b is None else [(a+b)&255,~(a&b)&255]
    for i in range(256):
        instructions=((0,i,0),(4,(i*73+19)&255,0),(5,0,0),(0x21,0,0),(9,0,0),(0x2d,0,0),(17,0,0),(0x25 if i%2 else 0x65,0,i%2))
        for op,imm,block in instructions:
            sel=[(op>>b)&1 for b in (0,1,5,2,3,4,6,7)]
            for ph,cap in PHASES:
                external=[imm,(i+113)&255,(i^170)]
                def bus():
                    add,nand=alu()
                    return (imm,nand if op&32 else add,external[1],external[2])[op&3]
                d=[int(not(ph and not block and not(op&64) and ((op>>2)&7)==j)) for j in range(5)]
                if cap:
                    new=[1-v for v in d]; value=bus()
                    for j in range(5):
                        if new[j] and not clocks[j]: q[j]=value
                    clocks=new
                words=external; outs=[bus()]+q
                yield [b for v in words for b in decode.bank.bits(v)]+list(map(str,sel+[block,ph,cap,0,1]))+[b for v in outs for b in decode.bank.bits(v)]+list(map(str,d))+(['X']*5 if count==0 else list(map(str,clocks)))+[b for v in alu() for b in decode.bank.bits(v)]
                count+=1


def render(mux,ctrl,pins,images,mutant=None):
    root=decode.render(mux,ctrl); es=root.find('visualElements'); ws=root.find('wires')
    def el(kind,x,y,attrs=()):
        e=ET.SubElement(es,'visualElement'); ET.SubElement(e,'elementName').text=kind; a=ET.SubElement(e,'elementAttributes')
        for key,tag,value in attrs:
            t=ET.SubElement(a,'entry'); ET.SubElement(t,'string').text=key; ET.SubElement(t,tag).text=str(value)
        ET.SubElement(e,'pos',x=str(x),y=str(y)); return e
    def wire(x,y,xx,yy):
        w=ET.SubElement(ws,'wire'); ET.SubElement(w,'p1',x=str(x),y=str(y)); ET.SubElement(w,'p2',x=str(xx),y=str(yy))
    def tap(n,x,y,xx,yy):
        el('Tunnel',x,y,[('NetName','string',n)]); wire(x,y,xx,yy)
    for e in list(es):
        if e.findtext('elementName')=='In' and any(a.text in ALU for a in e.findall('./elementAttributes/entry/string')):
            y=e.find('pos').get('y'); es.remove(e)
            for t in list(es):
                p=t.find('pos')
                if t.findtext('elementName')=='Tunnel' and p.get('x')=='180' and p.get('y')==y: es.remove(t)
            for w in list(ws):
                if w.find('p1').get('y')==y and w.find('p1').get('x')=='180' and w.find('p2').get('x')=='100': ws.remove(w)
    for j,r in enumerate(decode.REGS[:2]):
        for i in range(8):
            x=1540+j*240; y=100+i*100
            tap(f'{r}{i}',x,y-40,x,y)
    for j,ref in enumerate(('U20','U21')):
        x=360+j*620; y=3600; p=pins[ref]
        el('Splitter',x,y,[('Input Splitting','string','1*16'),('Output Splitting','string','16')])
        for i,pin in enumerate(ADDR[:16]):
            if mutant=='address' and j==0 and i<2: pin=ADDR[1-i]
            tap(p[pin],x-40,y+i*20,x,y+i*20)
        wire(x+20,y,x+100,y)
        values=images[j][:65536]
        if mutant=='data' and j==1: values=bytes(v^1 for v in values)
        el('ROM',x+100,y,[('AddrBits','int',16),('Bits','int',8),('Data','data',','.join(f'{v:x}' for v in values))])
        tap('ONE',x+60,y+40,x+100,y+40)
        wire(x+160,y+20,x+220,y+20)
        el('Splitter',x+220,y+20,[('Input Splitting','string','8'),('Output Splitting','string','1*8')])
        for i,pin in enumerate(DATA):
            h=y+20+i*20; name=p[pin]
            tap(name,x+280,h,x+240,h)
            el('Out',x+360,h,[('Label','string',name)]); tap(name,x+320,h,x+360,h)
    a=next(e for e in es if e.findtext('elementName')=='Testcase'); a.find('./elementAttributes/entry/string[2]').text='ISA1_ALU_BANK'
    a.find('.//dataString').text='\n'+' '.join(INPUTS+OUTPUTS)+'\n'+'\n'.join(' '.join(r) for r in vectors())+'\n'
    ET.indent(root); return root


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--netlist',type=Path); p.add_argument('--images',type=Path,default=Path('.')); p.add_argument('--output',type=Path,required=True); a=p.parse_args()
    pins=extract(ET.parse(a.netlist).getroot()) if a.netlist else (decode.bank.expected(),decode.expected(),expected())
    images=read_images(a.images); a.output.mkdir(parents=True,exist_ok=True)
    for name,mut in [('alu-bank',None),('alu-address','address'),('alu-data','data')]:
        ET.ElementTree(render(*pins,images,mut)).write(a.output/f'{name}.dig',encoding='utf-8',xml_declaration=True)
    print('PASS 131072 active LUT entries; 18432 sequence rows; 1792 intended captures')

if __name__=='__main__': main()
