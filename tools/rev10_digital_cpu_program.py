"""Connect tested PC/ROM and ALU/decoder/register circuits; ideal phase inputs."""
import argparse
from pathlib import Path
import xml.etree.ElementTree as ET
import rev10_digital_alu_bank as alu
import rev10_digital_pc_rom as pcrom

REGS=alu.decode.REGS
INPUTS=[n for n in alu.INPUTS if n not in pcrom.OP+pcrom.IMM]+['PC_CLK']
OUTPUTS=alu.OUTPUTS+pcrom.OUTPUTS
PHASES=tuple((ph,cap,0) for ph,cap in alu.PHASES)+((0,0,1),(0,0,0))


def fixture():
    op=bytearray(65536); imm=bytearray(65536)
    program={0:(0,0x17),1:(4,0x70),2:(8,0x55),3:(12,0),4:(16,1),
             5:(5,0),6:(0x1c,0x10),7:(8,0xee),
             0x110:(0x25,0),0x111:(4,3),0x112:(0x1c,0x20),
             0x113:(0x43,0),0x114:(0x87,0),0x115:(9,0),
             0x116:(14,0),0x117:(16,255),0x118:(0x18,254),
             0xfffe:(0x29,0),0xffff:(2,0)}
    for a,(o,v) in program.items(): op[a]=o; imm[a]=v
    return bytes(op),bytes(imm)


def vectors(roms,cycles,diagnostic=False):
    ops,imms=roms; pc=0; q=[None]*5; clocks=[0]*5; visits=set(); branches=set(); sources=set(); writes=set()
    def arithmetic():
        b,a=q[:2]
        return (None,None) if a is None or b is None else ((a+b)&255,~(a&b)&255)
    def bus(op,imm,mem,key):
        add,nand=arithmetic()
        return (imm,nand if op&32 else add,mem,key)[op&3]
    def load(op):
        if (op&0x18)!=0x18: return 1
        if not op&4: return 0
        if q[1] is None: raise ValueError('conditional jump before ACC initialized')
        return int(not(q[1]&128))
    for cycle in range(cycles):
        visits.add(pc); mem=(cycle*29+91)&255; key=(cycle*17+63)&255; block=0
        for phase,(ph,cap,pcclk) in enumerate(PHASES):
            op,imm=ops[pc],imms[pc]
            if cap:
                dst=(op>>2)&7
                new=[int(ph and not block and not(op&64) and dst==j) for j in range(5)]
                for j in range(5):
                    if new[j] and not clocks[j]:
                        value=bus(op,imm,mem,key)
                        if value is None: raise ValueError('capture before operand initialized')
                        q[j]=value; writes.add(j); sources.add(op&3)
                clocks=new
            if pcclk:
                old=pc
                if not load(op):
                    if q[4] is None: raise ValueError('jump before MAR_H initialized')
                    pc=(q[4]<<8)|imm
                    branches.add((old,pc))
                else: pc=(pc+1)&65535
                op,imm=ops[pc],imms[pc]
            d=[int(not(ph and not block and not(op&64) and ((op>>2)&7)==j)) for j in range(5)]
            words=[bus(op,imm,mem,key),*q]; ab=arithmetic()
            inputs=alu.decode.bank.bits(mem)+alu.decode.bank.bits(key)+list(map(str,(block,ph,cap,0,1,pcclk)))
            outputs=[b for v in words for b in alu.decode.bank.bits(v)]+list(map(str,d))+(['X']*5 if cycle==phase==0 else list(map(str,clocks)))+[b for v in ab for b in alu.decode.bank.bits(v)]
            outputs+=pcrom.bits(pc,16)+pcrom.bits(op,8)+pcrom.bits(imm,8)+[str(load(op))]+[str(int(pc&((1<<n)-1)==(1<<n)-1)) for n in (4,8,12)]
            yield inputs+outputs
    if diagnostic:
        if not {0,5,6,0x110,0x112,0x113,0x118,0xfffe,0xffff}<=visits or 7 in visits or 0x120 in visits or not {(6,0x110),(0x118,0xfffe)}<=branches or sources!=set(range(4)) or writes!=set(range(5)):
            raise ValueError(f'diagnostic coverage {visits} {branches} {sources} {writes}')
    print(f'PASS oracle {cycles} instructions, {len(visits)} distinct PC, {len(branches)} distinct taken branches, sources {sorted(sources)}, destinations {sorted(writes)}')


def drop_inputs(root,names):
    es=root.find('visualElements'); ws=root.find('wires'); removed=set()
    for e in list(es):
        if e.findtext('elementName')=='In' and e.find('./elementAttributes/entry/string[2]').text in names:
            label=e.find('./elementAttributes/entry/string[2]').text; y=e.find('pos').get('y'); removed.add(label); es.remove(e)
            for t in list(es):
                p=t.find('pos')
                if t.findtext('elementName')=='Tunnel' and p.get('x')=='180' and p.get('y')==y: es.remove(t)
            for w in list(ws):
                points={(p.get('x'),p.get('y')) for p in w}
                if points=={('100',y),('180',y)}: ws.remove(w)
    if removed!=set(names): raise ValueError(f'missing driver {set(names)-removed}')


def rename_tunnels(root,old,new):
    count=0
    for e in root.findall('./visualElements/visualElement'):
        if e.findtext('elementName')=='Tunnel':
            n=e.find('./elementAttributes/entry/string[2]')
            if n.text==old: n.text=new; count+=1
    if not count: raise ValueError(f'missing mutation {old}')


def render(pins,pcpins,images,roms,cycles,diagnostic=False,mutant=None):
    root=alu.render(*pins,images); pr=pcrom.render(pcpins,roms,real=True)
    drop_inputs(root,pcrom.OP+pcrom.IMM)
    drop_inputs(pr,pcrom.MAR+['ACC7','ZERO','ONE'])
    if mutant=='imm': rename_tunnels(root,'IMM0','IMM1')
    if mutant=='mar': rename_tunnels(pr,'MAR_H0','MAR_H1')
    es=root.find('visualElements'); ws=root.find('wires')
    # ACC is already tapped by ALU. Tap the real MAR_H outputs too.
    for i,n in enumerate(pcrom.MAR):
        x=1540+4*240; y=100+i*100
        e=ET.SubElement(es,'visualElement'); ET.SubElement(e,'elementName').text='Tunnel'; a=ET.SubElement(e,'elementAttributes'); t=ET.SubElement(a,'entry'); ET.SubElement(t,'string').text='NetName'; ET.SubElement(t,'string').text=n; ET.SubElement(e,'pos',x=str(x),y=str(y-40))
        w=ET.SubElement(ws,'wire'); ET.SubElement(w,'p1',x=str(x),y=str(y-40)); ET.SubElement(w,'p2',x=str(x),y=str(y))
    # Preserve each tested circuit's geometry; place PC block to the right.
    for e in pr.findall('./visualElements/visualElement'):
        if e.findtext('elementName')=='Testcase': continue
        p=e.find('pos'); p.set('x',str(int(p.get('x'))+3200)); es.append(e)
    for w in pr.findall('./wires/wire'):
        for p in w: p.set('x',str(int(p.get('x'))+3200))
        ws.append(w)
    tc=next(e for e in es if e.findtext('elementName')=='Testcase'); tc.find('./elementAttributes/entry/string[2]').text='ISA1_CPU_PROGRAM'
    tc.find('.//dataString').text='\n'+' '.join(INPUTS+OUTPUTS)+'\n'+'\n'.join(' '.join(r) for r in vectors(roms,cycles,diagnostic))+'\n'
    ET.indent(root); return root


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--netlist',type=Path); p.add_argument('--images',type=Path,required=True); p.add_argument('--output',type=Path,required=True); a=p.parse_args()
    if a.netlist:
        root=ET.parse(a.netlist).getroot(); pins=alu.extract(root); pcpins=pcrom.extract(root)
    else: pins=(alu.decode.bank.expected(),alu.decode.expected(),alu.expected()); pcpins=pcrom.expected()
    images=alu.read_images(a.images); real=pcrom.images(a.images); a.output.mkdir(parents=True,exist_ok=True)
    for name,roms,cycles,diag,mut in (('cpu-fixture',fixture(),256,True,None),('cpu-real',real,2048,False,None),('cpu-imm',fixture(),256,True,'imm'),('cpu-mar',fixture(),256,True,'mar')):
        ET.ElementTree(render(pins,pcpins,images,roms,cycles,diag,mut)).write(a.output/f'{name}.dig',encoding='utf-8',xml_declaration=True)

if __name__=='__main__': main()
