"""Five ACT574 registers on the real shared BUS; ideal clock boundaries."""
import argparse
from pathlib import Path
import xml.etree.ElementTree as ET

REGS = dict(zip(('U30','U31','U32','U33','U34'),('OPB','ACC','OUT','MAR_L','MAR_H')))
BUS = [f'BUS{i}' for i in range(8)]
CLOCKS = [f'CLK_{r}' for r in REGS.values()]
OUTPUTS = [f'{r}{i}' for r in REGS.values() for i in range(8)]


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def expected():
    return {ref: {1:'GND',10:'GND',11:f'CLK_{r}',20:'+5V'} | {2+i:BUS[i] for i in range(8)} | {19-i:f'{r}{i}' for i in range(8)} for ref,r in REGS.items()}


def extract(root):
    comps = {c.get('ref'):c.findtext('value') for c in root.findall('./components/comp')}
    require(sum(r.startswith('U') for r in comps)==63 and 'U306' not in comps,'candidate count')
    for i in range(6):
        require(comps.get(f'R{301+i}')==('1300R' if i%2==0 else '680R'),'tuned DAC')
    actual = {ref:{} for ref in REGS}
    names = {}
    for net in root.findall('./nets/net'):
        full = net.get('name'); name = full.rsplit('/',1)[-1]
        for node in net.findall('node'):
            ref = node.get('ref')
            if ref in actual:
                pin = int(node.get('pin'))
                require(pin not in actual[ref],'duplicate pin')
                require(names.setdefault(name,full)==full,'ambiguous net name')
                actual[ref][pin] = name
    for ref in REGS:
        require('ACT574' in comps.get(ref,''),f'{ref} device')
    require(actual==expected(),'register pin map/OE/clock/power')
    return actual


def bits(word):
    return ['X']*8 if word is None else [str((word>>i)&1) for i in range(8)]


def vectors():
    state = [None]*5
    for word in range(256):
        for reg in range(5):
            value = (word+reg*53)&255
            clock = [0]*5
            for phase in range(4):
                clock[reg] = int(phase in (1,2))
                bus = value if phase<2 else value^255
                if phase==1:
                    state[reg] = value
                yield bits(bus)+list(map(str,clock))+[b for q in state for b in bits(q)]


def render(pins, mutant=None):
    root = ET.Element('circuit'); ET.SubElement(root,'version').text='1'; ET.SubElement(root,'attributes')
    elements = ET.SubElement(root,'visualElements'); wires = ET.SubElement(root,'wires')
    def el(kind,x,y,key=None,label=None):
        e=ET.SubElement(elements,'visualElement'); ET.SubElement(e,'elementName').text=kind
        a=ET.SubElement(e,'elementAttributes')
        if key:
            en=ET.SubElement(a,'entry'); ET.SubElement(en,'string').text=key; ET.SubElement(en,'string').text=label
        ET.SubElement(e,'pos',x=str(x),y=str(y)); return a
    def wire(x,y,xx,yy):
        w=ET.SubElement(wires,'wire'); ET.SubElement(w,'p1',x=str(x),y=str(y)); ET.SubElement(w,'p2',x=str(xx),y=str(yy))
    for i,name in enumerate(BUS+CLOCKS):
        y=100+i*40
        el('In',100,y,'Label',name); el('Tunnel',180,y,'NetName',name); wire(100,y,180,y)
    for j,ref in enumerate(REGS):
        x=360+j*240
        for i in range(8):
            y=100+i*100
            bit=1-i if mutant=='data' and ref=='U31' and i<2 else i
            clock=pins['U30'][11] if mutant=='clock' and ref=='U31' else pins[ref][11]
            el('Tunnel',x,y,'NetName',pins[ref][bit+2]); wire(x,y,x+40,y)
            el('Tunnel',x,y+20,'NetName',clock); wire(x,y+20,x+40,y+20)
            el('D_FF',x+40,y); el('Out',x+140,y,'Label',pins[ref][19-i]); wire(x+100,y,x+140,y)
    a=el('Testcase',100,980,'Label','ISA1_REGISTER_BANK')
    e=ET.SubElement(a,'entry'); ET.SubElement(e,'string').text='Testdata'
    d=ET.SubElement(e,'testData'); ET.SubElement(d,'dataString').text='\n'+' '.join(BUS+CLOCKS+OUTPUTS)+'\n'+'\n'.join(' '.join(row) for row in vectors())+'\n'
    ET.SubElement(root,'measurementOrdering'); ET.indent(root); return root


def selftest():
    root=ET.Element('export'); c=ET.SubElement(root,'components'); nets=ET.SubElement(root,'nets')
    for i in range(58):
        ET.SubElement(ET.SubElement(c,'comp',ref=f'U{i+100}'),'value').text='fixture'
    for i in range(6):
        ET.SubElement(ET.SubElement(c,'comp',ref=f'R{301+i}'),'value').text='1300R' if i%2==0 else '680R'
    ns={}
    for ref,pins in expected().items():
        ET.SubElement(ET.SubElement(c,'comp',ref=ref),'value').text='SN74ACT574N'
        for pin,name in pins.items():
            if name not in ns: ns[name]=ET.SubElement(nets,'net',name=name)
            ET.SubElement(ns[name],'node',ref=ref,pin=str(pin))
    pins=extract(root)
    for name in ('BUS0','CLK_ACC','ACC0','GND','+5V'):
        ns[name].set('name','WRONG')
        try: extract(root)
        except ValueError: pass
        else: raise ValueError('mutation accepted')
        ns[name].set('name',name)
    rows=list(vectors()); q=[None]*5; old=[0]*5; seen=[set() for _ in REGS]
    for row in rows:
        w=sum(int(b)<<i for i,b in enumerate(row[:8])); clk=list(map(int,row[8:13]))
        require(sum(clk)<=1,'multiple clocks')
        for j in range(5):
            if clk[j] and not old[j]: q[j]=w; seen[j].add(w)
        require(row[13:]==[b for value in q for b in bits(value)],'independent state oracle')
        old=clk
    require(len(rows)==5120 and all(len(s)==256 for s in seen),'coverage')
    require(len(render(pins).findall("./visualElements/visualElement[elementName='D_FF']"))==40,'FF count')
    print('PASS register bank oracle: 5120 rows, 1280 captures, 40 FF, 5 pin negatives')


def generate(pins,output):
    output.mkdir(parents=True,exist_ok=True)
    for name,mutant in (('bank',None),('bank-data','data'),('bank-clock','clock')):
        ET.ElementTree(render(pins,mutant)).write(output/f'{name}.dig',encoding='utf-8',xml_declaration=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--selftest',action='store_true'); p.add_argument('--netlist',type=Path); p.add_argument('--output',type=Path); a=p.parse_args()
    if a.selftest: selftest()
    else: generate(extract(ET.parse(a.netlist).getroot()),a.output)
