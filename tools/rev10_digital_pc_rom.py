"""Program Flash U14/U15, four ACT161 counters and jump gates: ideal PC_CLK."""
import argparse
from pathlib import Path
import xml.etree.ElementTree as ET

ADDR=(12,11,10,9,8,7,6,5,27,26,23,25,4,28,29,3,2,30)
DATA=(13,14,15,17,18,19,20,21)
PC=[f'PC{i}' for i in range(16)]
OP=[f'OP{i}' for i in range(8)]
IMM=[f'IMM{i}' for i in range(8)]
MAR=[f'MAR_H{i}' for i in range(8)]
INPUTS=MAR+['ACC7','PC_CLK','ZERO','ONE']
OUTPUTS=PC+OP+IMM+['PC_LOAD_N','RCO0','RCO1','RCO2']


def expected():
    pins={}
    for i in range(4):
        target=(IMM+MAR)[4*i:4*i+4]
        pins[f'U{10+i}']={1:'RUN_N',2:'PC_CLK',7:'+5V',8:'GND',9:'PC_LOAD_N',10:'+5V' if not i else f'RCO{i-1}',16:'+5V',**dict(zip((3,4,5,6),target)),**dict(zip((14,13,12,11),PC[4*i:4*i+4]))}
        if i<3: pins[f'U{10+i}'][15]=f'RCO{i}'
    for r,outputs in (('U14',OP),('U15',IMM)):
        pins[r]={**dict(zip(ADDR,PC+['GND','GND'])),**dict(zip(DATA,outputs)),16:'GND',22:'GND',24:'GND',31:'+5V',32:'+5V'}
    pins['U16']={1:'ACC7',2:'ACC7',3:'NEG_N',4:'OP2',5:'NEG_N',6:'JUMP_OK',9:'JUMP_OK',10:'JUMP_GROUP',8:'PC_LOAD_N',7:'GND',14:'+5V'}
    pins['U48']={9:'OP3',10:'OP4',8:'JUMP_GROUP',7:'GND',14:'+5V'}
    return pins


def extract(root):
    from rev10_digital_alu_bank import extract as alu_extract
    alu_extract(root)
    comps={c.get('ref'):c.findtext('value') for c in root.findall('./components/comp')}
    want=expected(); pins={r:{} for r in want}; names={}
    for net in root.findall('./nets/net'):
        full=net.get('name'); n=full.rsplit('/',1)[-1]
        for node in net.findall('node'):
            r=node.get('ref')
            if r not in want: continue
            p=int(node.get('pin'))
            if p not in want[r]:
                # Other gates in U16/U48 are outside this model; only NC on counters/Flash.
                if r in ('U16','U48') or n.startswith('unconnected-'): continue
                raise ValueError(f'unexpected PC pin {r}.{p}: {n}')
            if p in pins[r] or names.setdefault(n,full)!=full: raise ValueError('duplicate PC pin/net')
            pins[r][p]=n
    if pins!=want: raise ValueError(f'PC/ROM/jump pin map: {pins}')
    for i in range(4):
        if 'ACT161' not in comps.get(f'U{10+i}',''): raise ValueError('PC counter model')
    if any(comps.get(r)!='SST39SF020A-55-4I-NHE' for r in ('U14','U15')): raise ValueError('program Flash model')
    if 'ACT00' not in comps.get('U16','') or 'ACT08' not in comps.get('U48','') or 'U17' in comps: raise ValueError('jump gate model')
    return pins


def fixture():
    op=bytearray(65536); imm=bytearray((i^(i>>8))&255 for i in range(65536))
    for a,code,value in ((0,0x18,0xfe),(0x0101,0x1c,0x34),(0x0102,0x18,0x34),(0x1234,0x1c,0xfe),(0xabfe,0x18,0xff),(0x0fff,0,0),(0x1000,0x18,0xff)):
        op[a]=code; imm[a]=value
    return bytes(op),bytes(imm)


def images(directory):
    values=tuple((directory/f'rom_{n}.bin').read_bytes() for n in ('op','imm'))
    if any(len(v)!=131072 or v[65536:]!=b'\xff'*65536 for v in values): raise ValueError('program ROM size/padding')
    return tuple(v[:65536] for v in values)


def bits(w,n): return [str((w>>i)&1) for i in range(n)]


def load_n(op,acc): return int(not((op&0x18)==0x18 and (not op&4 or acc)))


def vectors(roms,real=False):
    op,imm=roms; pc=0; seen=set(); edges=0
    # Fixture deliberately drives external MAR_H and ACC7 to cover the jump contract.
    schedule=((255,0),(0,0),(0,0),(0,0),(0,0),(0,0),(0,0),(0,0),(18,0),(171,1),(15,0),(0,0),(255,0))
    cycles=1024 if real else 32
    for i in range(cycles):
        mar,acc=((i>>4)&255,(i>>3)&1) if real else schedule[min(i,len(schedule)-1)]
        for clk in (0,1,0):
            if clk:
                old=pc; take=not load_n(op[pc],acc)
                pc=(mar<<8)|imm[pc] if take else (pc+1)&65535
                seen.add((old,pc)); edges+=1
            yield bits(mar,8)+[str(acc),str(clk),'0','1']+bits(pc,16)+bits(op[pc],8)+bits(imm[pc],8)+[str(load_n(op[pc],acc))]+[str(int(pc&((1<<n)-1)==(1<<n)-1)) for n in (4,8,12)]
    if not real:
        required={(0,65534),(65534,65535),(65535,0),(255,256),(257,258),(258,0x1234),(0x1234,0xabfe),(0xabfe,0x0fff),(0x0fff,0x1000)}
        if not required<=seen: raise ValueError(f'fixture missed {required-seen}')
    if edges!=cycles: raise ValueError('edge coverage')


def render(pins,roms,real=False,mutant=None):
    root=ET.Element('circuit'); ET.SubElement(root,'version').text='1'; ET.SubElement(root,'attributes')
    es=ET.SubElement(root,'visualElements'); ws=ET.SubElement(root,'wires')
    def el(kind,x,y,attrs=()):
        e=ET.SubElement(es,'visualElement'); ET.SubElement(e,'elementName').text=kind; a=ET.SubElement(e,'elementAttributes')
        for key,tag,value in attrs:
            t=ET.SubElement(a,'entry'); ET.SubElement(t,'string').text=key; ET.SubElement(t,tag).text=str(value)
        ET.SubElement(e,'pos',x=str(x),y=str(y)); return e
    def wire(x,y,xx,yy):
        w=ET.SubElement(ws,'wire'); ET.SubElement(w,'p1',x=str(x),y=str(y)); ET.SubElement(w,'p2',x=str(xx),y=str(yy))
    def tap(n,x,y,xx,yy):
        el('Tunnel',x,y,[('NetName','string',n)]); wire(x,y,xx,yy)
    def out(n,x,y):
        el('Out',x,y,[('Label','string',n)]); tap(n,x-40,y,x,y)
    def mux(a,b,s,o,x,y):
        el('Multiplexer',x,y); tap(a,x-40,y,x,y); tap(b,x-40,y+40,x,y+40); tap(s,x+20,y+80,x+20,y+40); tap(o,x+80,y+20,x+40,y+20)
    for i,n in enumerate(INPUTS):
        y=100+i*40; el('In',100,y,[('Label','string',n)]); tap(n,180,y,100,y)
    for j,r in enumerate(('U14','U15')):
        x=360+j*620; y=100; p=pins[r]
        el('Splitter',x,y,[('Input Splitting','string','1*16'),('Output Splitting','string','16')])
        for i,pin in enumerate(ADDR[:16]):
            if mutant=='address' and j==0 and i<2: pin=ADDR[1-i]
            tap(p[pin],x-40,y+i*20,x,y+i*20)
        wire(x+20,y,x+100,y)
        el('ROM',x+100,y,[('AddrBits','int',16),('Bits','int',8),('Data','data',','.join(f'{v:x}' for v in roms[j]))])
        tap('ONE',x+60,y+40,x+100,y+40); wire(x+160,y+20,x+220,y+20)
        el('Splitter',x+220,y+20,[('Input Splitting','string','8'),('Output Splitting','string','1*8')])
        for i,pin in enumerate(DATA):
            h=y+20+i*20; name=p[pin]; tap(name,x+280,h,x+240,h); out(name,x+360,h)
    p=pins['U16']; g=pins['U48']
    mux('ONE','ZERO',p[1],p[3],360,500)
    mux('ONE','ZERO',p[5],'NOT_NEG',600,500)
    mux('ONE','NOT_NEG',p[4],p[6],840,500)
    mux('ZERO',g[10],g[9],g[8],1080,500)
    mux('ONE','ZERO',p[10],'NOT_GROUP',1320,500)
    mux('ONE','NOT_GROUP',p[9],p[8],1560,500); out(p[8],1720,500)
    for i in range(16):
        p=pins[f'U{10+i//4}']; j=i%4; y=700+i*160
        q=p[(14,13,12,11)[j]]; target=p[(3,4,5,6)[j]]
        carry=('ONE' if i==0 else p[10] if j==0 else f'CARRY{i}')
        if mutant=='carry' and i==8: carry='ZERO'
        next_carry=(p[15] if j==3 and i<15 else f'CARRY{i+1}')
        mux('ZERO',q,carry,next_carry,360,y)
        if j==3 and i<15: out(next_carry,520,y)
        mux('ONE','ZERO',q,f'NOT_PC{i}',600,y)
        mux(q,f'NOT_PC{i}',carry,f'INC{i}',840,y)
        mux(target,f'INC{i}',p[9],f'NEXT{i}',1080,y)
        el('D_FF',1320,y); tap(f'NEXT{i}',1280,y,1320,y); tap(p[2],1280,y+20,1320,y+20)
        tap(q,1420,y,1380,y); out(q,1520,y)
    e=el('Testcase',360,3400,[('Label','string','ISA1_PC_ROM')]); a=e.find('elementAttributes'); entry=ET.SubElement(a,'entry'); ET.SubElement(entry,'string').text='Testdata'; td=ET.SubElement(entry,'testData'); ET.SubElement(td,'dataString').text='\n'+' '.join(INPUTS+OUTPUTS)+'\n'+'\n'.join(' '.join(row) for row in vectors(roms,real))+'\n'
    ET.SubElement(root,'measurementOrdering'); ET.indent(root); return root


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--netlist',type=Path); p.add_argument('--images',type=Path); p.add_argument('--output',required=True,type=Path); a=p.parse_args()
    pins=extract(ET.parse(a.netlist).getroot()) if a.netlist else expected(); a.output.mkdir(parents=True,exist_ok=True)
    for name,mutant in (('pc-fixture',None),('pc-carry','carry'),('pc-address','address')):
        ET.ElementTree(render(pins,fixture(),mutant=mutant)).write(a.output/f'{name}.dig',encoding='utf-8',xml_declaration=True)
    if a.images: ET.ElementTree(render(pins,images(a.images),real=True)).write(a.output/'pc-real.dig',encoding='utf-8',xml_declaration=True)
    print('PASS PC fixture coverage: 32 clock edges, 96 rows, carry and wrap, taken/not-taken jumps; real ROM replay 1024 edges when requested')

if __name__=='__main__': main()
