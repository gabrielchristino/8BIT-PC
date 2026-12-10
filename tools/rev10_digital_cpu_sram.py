"""Connect the existing Digital CPU, registered SRAM control and DQ models.
External ideal clock phases, normal execution; no physical timing/reset claim.
"""
import argparse
from pathlib import Path
import xml.etree.ElementTree as ET
import rev10_digital_cpu_program as cpu
import rev10_digital_sram_control as control
import rev10_digital_sram_model as memory

alu=cpu.alu
pcrom=cpu.pcrom
MEM=[f'MEM_DATA{i}' for i in range(8)]
INPUTS=[n for n in cpu.INPUTS if n not in MEM]+[n for n in control.INPUTS if n not in pcrom.OP+['ZERO','ONE']]+['V_CLK','RAM_CE_N','U51_OE_N']
OUTPUTS=cpu.OUTPUTS+control.OUTPUTS+memory.OUTPUTS
PROGRAM=((0,3),(4,0x20),(12,0x34),(16,0x12),(0x14,0xa5),(0x0a,0),(6,0),(0x15,0),(0x0a,0),(0x16,0),(0x0a,0),(0x35,0),(0x0a,0),(0x17,0),(0x0a,0),(12,0x35),(0x14,0x5a),(0x0a,0),(12,0x34),(0x0a,0),(16,0x92),(0x0a,0),(16,0),(0x18,0))
CYCLES=120


def roms():
    op=bytearray(65536); imm=bytearray(65536)
    for i,(o,v) in enumerate(PROGRAM): op[i]=o; imm[i]=v
    return bytes(op),bytes(imm)


def vectors():
    pc=0; q=[None]*5; capq=[0]*5; sq=None; mem={}; pending=sampled=store=read=we=0
    rows=[]; stores=[]; loads=[]; seen=set(); key=0; cap_seen=False
    def arith():
        b,a=q[:2]
        return (None,None) if a is None or b is None else ((a+b)&255,~(a&b)&255)
    def addr(): return None if q[3] is None or q[4] is None else ((q[4]&127)<<8)|q[3]
    def dq(): return sq if store else mem.get(addr()) if read else None
    def bus():
        op,imm=PROGRAM[pc]; add,nand=arith()
        return (imm,nand if op&32 else add,dq(),key)[op&3]
    def bits(w,n=8): return ['X']*n if w is None else [str((w>>i)&1) for i in range(n)]
    def row(ph,cap=0,sc=0,frame=0,vc=0,pcc=0,run=1):
        nonlocal pc,sq,sampled,pending,store,read,we,capq,cap_seen
        op,imm=PROGRAM[pc]
        wr=int((op>>2)&7==5 and op&3!=2)
        if not run: sampled=pending=store=read=we=0
        if cap:
            cap_seen=True
            new=[int(ph==3 and not(op&64) and (op>>2)&7==j) for j in range(5)]
            for j in range(5):
                if new[j] and not capq[j]:
                    value=bus()
                    if value is None: raise ValueError(f'undefined register capture PC {pc}')
                    q[j]=value
                    if op&3==2: loads.append((pc,addr(),value))
            capq=new
        if vc: sq=bus()
        if sc:
            sampled=wr; store=int(ph in (1,2,3) and pending);read=int(ph in (1,2,3) and not pending);we=int(ph==1 and pending)
            if we:
                if addr() is None or sq is None or not store: raise ValueError('invalid write')
                mem[addr()]=sq; stores.append((pc,addr(),sq))
        if frame: pending=sampled
        if pcc: pc=((q[4]<<8)|imm) if (op&0x18)==0x18 else (pc+1)&65535
        op,imm=PROGRAM[pc];wr=int((op>>2)&7==5 and op&3!=2)
        assert not (store and read) and (not we or store)
        env=dict(zip([f'IN{i}' for i in range(8)],bits(key)))
        env.update(REQ_BLOCK=0,PH3=int(ph==3),CLK_CAPTURE=cap,ZERO=0,ONE=1,PC_CLK=pcc,PH0_N=int(ph!=0),PH1=int(ph==1),PH4_N=int(ph!=4),CLK_SRAM=sc,FRAME_CLK=frame,RUN_N=run,REQ_SAMPLE_N=1,ATX_QUAL=1,V_CLK=vc,RAM_CE_N=0,U51_OE_N=0)
        d=[int(not(ph==3 and not(op&64) and (op>>2)&7==j)) for j in range(5)]
        out=[b for v in [bus(),*q] for b in bits(v)]+list(map(str,d))+(['X']*5 if not cap_seen else list(map(str,capq)))+[b for v in arith() for b in bits(v)]
        out+=bits(pc,16)+bits(op)+bits(imm)+[str(int((op&0x18)!=0x18))]+[str(int(pc&((1<<n)-1)==(1<<n)-1)) for n in (4,8,12)]
        out+=list(map(str,(wr,sampled,run,run,sampled&run,pending,1-pending,1-store,1-read,1-we)))
        out+=['X' if dq() is None else str(dq()),'X' if sq is None else str(sq),str(we),str(read),'Z' if not(store or read) else 'X' if dq() is None else str(dq())]
        rows.append([str(env[n]) for n in INPUTS]+out)
    row(0,run=0)
    for cycle in range(CYCLES):
        seen.add(pc); key=(cycle*17+63)&255
        for ph in range(5):
            row(ph)
            if ph==4: row(ph,vc=1);row(ph)
            row(ph,sc=1);row(ph)
            row(ph,cap=1);row(ph)
        row(4,frame=1);row(4);row(4,pcc=1);row(4)
    if seen!=set(range(len(PROGRAM))) or len(stores)!=25 or len(loads)!=45: raise ValueError(f'coverage {seen} {len(stores)} {len(loads)}')
    for loop in range(5):
        expected=[(5,0x1234,0xa5),(8,0x1234,0xa8),(12,0x1234,0xfe),(14,0x1234,((loop*24+13)*17+63)&255),(17,0x1235,0x5a)]
        if stores[loop*5:loop*5+5]!=expected: raise ValueError('write oracle mismatch')
        key_value=((loop*24+13)*17+63)&255
        expected_reads=[(5,0x1234,0xa5),(6,0x1234,0xa5),(8,0x1234,0xa8),(10,0x1234,0xa8),(12,0x1234,0xfe),(14,0x1234,key_value),(17,0x1235,0x5a),(19,0x1234,key_value),(21,0x1234,key_value)]
        if loads[loop*9:loop*9+9]!=expected_reads: raise ValueError('read oracle mismatch')
    print(f'PASS {len(rows)} rows, {CYCLES} instructions, {len(stores)} writes, {len(loads)} read captures')
    return rows


def append(root,other,offset):
    for e in other.findall('./visualElements/visualElement'):
        if e.findtext('elementName')=='Testcase': continue
        p=e.find('pos');p.set('x',str(int(p.get('x'))+offset));root.find('visualElements').append(e)
    for w in other.findall('./wires/wire'):
        for p in w: p.set('x',str(int(p.get('x'))+offset))
        root.find('wires').append(w)


def render(pins,pcpins,images,mutant=None):
    root=cpu.render(pins,pcpins,images,roms(),1)
    cpu.drop_inputs(root,MEM)
    ctl=control.render('source' if mutant=='source' else None)
    cpu.drop_inputs(ctl,pcrom.OP+['ZERO','ONE'])
    ram=memory.render('clock' if mutant=='clock' else None)
    cpu.drop_inputs(ram,['ADDR','BUS','STORE_OE_N','RAM_OE_N','RAM_WE_N','ZERO','ONE'])
    cpu.rename_tunnels(ram,'WE_ACTIVE','PATH_WE_ACTIVE')
    append(root,ctl,6000);append(root,ram,8300)
    es=root.find('visualElements');ws=root.find('wires')
    def el(kind,x,y,attrs=()):
        e=ET.SubElement(es,'visualElement');ET.SubElement(e,'elementName').text=kind;a=ET.SubElement(e,'elementAttributes')
        for key,v in attrs:
            t=ET.SubElement(a,'entry');ET.SubElement(t,'string').text=key;ET.SubElement(t,'string').text=v
        ET.SubElement(e,'pos',x=str(x),y=str(y))
    def wire(x,y,xx,yy):
        w=ET.SubElement(ws,'wire');ET.SubElement(w,'p1',x=str(x),y=str(y));ET.SubElement(w,'p2',x=str(xx),y=str(yy))
    def tap(n,x,y,xx,yy): el('Tunnel',x,y,[('NetName',n)]);wire(x,y,xx,yy)
    for i in range(8):
        x=1540+3*240;y=100+i*100;tap(f'MAR_L{i}',x,y-40,x,y)
    def pack(names,target,x,y):
        el('Splitter',x,y,[('Input Splitting',f'1*{len(names)}'),('Output Splitting',str(len(names)))])
        for i,n in enumerate(names): tap(n,x-40,y+i*20,x,y+i*20)
        tap(target,x+80,y,x+20,y)
    address=[f'MAR_L{i}' for i in range(8)]+pcrom.MAR[:7]
    if mutant=='address': address[0]=address[1]
    pack(address,'ADDR',6500,1300);pack([f'BUS{i}' for i in range(8)],'BUS',6900,1300)
    el('Splitter',7300,1300,[('Input Splitting','8'),('Output Splitting','1*8')]);tap('RECEIVER_Q',7260,1300,7300,1300)
    for i,n in enumerate(MEM): tap(n,7380,1300+i*20,7320,1300+i*20)
    tc=next(e for e in es if e.findtext('elementName')=='Testcase');tc.find('./elementAttributes/entry/string[2]').text='ISA1_CPU_SRAM'
    tc.find('.//dataString').text='\n'+' '.join(INPUTS+OUTPUTS)+'\n'+'\n'.join(' '.join(r) for r in vectors())+'\n'
    ET.indent(root);return root


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--netlist',type=Path);p.add_argument('--images',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if a.netlist:
        from rev10_digital_sram_path import audit
        root=ET.parse(a.netlist).getroot();pins=alu.extract(root);pcpins=pcrom.extract(root);audit(root);control.audit(root)
    else: pins=(alu.decode.bank.expected(),alu.decode.expected(),alu.expected());pcpins=pcrom.expected()
    images=tuple((a.images/f'alu_{n}.bin').read_bytes() for n in ('add','nand'))
    if any(len(v)!=131072 for v in images): raise ValueError('ALU image length')
    a.output.mkdir(parents=True,exist_ok=True)
    for name,data in zip(('op','imm'),roms()):
        (a.output/f'diagnostic_rom_{name}.bin').write_bytes(data+b'\xff'*65536)
    (a.output/'diagnostic_program.txt').write_text('PC   OP IMM\n'+''.join(f'{i:04x} {o:02x} {v:02x}\n' for i,(o,v) in enumerate(PROGRAM)))
    for n,m in [('cpu-sram',None),('cpu-sram-source','source'),('cpu-sram-clock','clock'),('cpu-sram-address','address')]: ET.ElementTree(render(pins,pcpins,images,m)).write(a.output/f'{n}.dig',encoding='utf-8',xml_declaration=True)

if __name__=='__main__': main()
