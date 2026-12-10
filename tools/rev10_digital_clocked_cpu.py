"""CPU/SRAM diagnostic with generated phase ring, FRAME, V_CLK and PC_CLK.
Independent ideal clock branches, external reset/permission, no electrical signoff.
"""
import argparse
from pathlib import Path
import xml.etree.ElementTree as ET
import rev10_digital_cpu_sram as core
import rev10_digital_phase_clock as phase

GENERATED={'PH3','PC_CLK','PH0_N','PH1','PH4_N','FRAME_CLK','V_CLK'}
INPUTS=[n for n in core.INPUTS if n not in GENERATED]+['CLK_31M25','ATX_POR_A_N','ATX_POR_B_N']
EXTRA=[n for n in phase.OUTPUTS if n not in core.OUTPUTS]
OUTPUTS=core.OUTPUTS+EXTRA


def vectors():
    pc=ph=frame=pcc=0; q=[None]*5; capq=[0]*5; sq=None; mem={}
    pending=sampled=store=read=we=0; cap_seen=False
    rows=[]; stores=[]; loads=[]; visits=[]; key=0
    def addr(): return None if q[3] is None or q[4] is None else ((q[4]&127)<<8)|q[3]
    def arith():
        b,a=q[:2]
        return (None,None) if a is None or b is None else ((a+b)&255,~(a&b)&255)
    def dq(): return sq if store else mem.get(addr()) if read else None
    def bus():
        op,imm=core.PROGRAM[pc]; add,nand=arith()
        return (imm,nand if op&32 else add,dq(),key)[op&3]
    def bits(w,n=8): return ['X']*n if w is None else [str((w>>i)&1) for i in range(n)]
    def row(m=0,sc=0,cap=0,run=1,por=1):
        nonlocal pc,ph,frame,pcc,sq,pending,sampled,store,read,we,cap_seen,capq
        op,imm=core.PROGRAM[pc]; wr=int((op>>2)&7==5 and op&3!=2)
        if not run: pending=sampled=store=read=we=pcc=0
        if not por: ph=frame=0
        if cap:
            cap_seen=True
            new=[int(ph==3 and not(op&64) and (op>>2)&7==j) for j in range(5)]
            for j in range(5):
                if new[j] and not capq[j]:
                    value=bus()
                    if value is None: raise ValueError(f'undefined register capture at PC {pc}')
                    q[j]=value
                    if op&3==2: loads.append((pc,addr(),value))
            capq=new
        if sc and run:
            # All SRAM and U9 registers sample the pre-edge opcode/phase.
            sampled=wr; store=int(ph in (1,2,3) and pending); read=int(ph in (1,2,3) and not pending); we=int(ph==1 and pending)
            if we:
                if addr() is None or sq is None or not store: raise ValueError('invalid write')
                mem[addr()]=sq; stores.append((addr(),sq))
            newpc=int(ph==4)
            if newpc and not pcc: pc=((q[4]<<8)|imm) if (op&0x18)==0x18 else (pc+1)&65535
            pcc=newpc
        if m and por:
            oldph=ph; oldframe=frame; ph=(ph+1)%5; frame=int(oldph==4)
            if ph==4: sq=bus()
            if frame and not oldframe: pending=sampled if run else 0
        op,imm=core.PROGRAM[pc]; wr=int((op>>2)&7==5 and op&3!=2)
        assert not (store and read) and (not we or store)
        env=dict(zip([f'IN{i}' for i in range(8)],bits(key)))
        env.update(REQ_BLOCK=0,CLK_CAPTURE=cap,ZERO=0,ONE=1,CLK_SRAM=sc,RUN_N=run,REQ_SAMPLE_N=1,ATX_QUAL=1,RAM_CE_N=0,U51_OE_N=0,CLK_31M25=m,ATX_POR_A_N=por,ATX_POR_B_N=por)
        d=[int(not(ph==3 and not(op&64) and (op>>2)&7==j)) for j in range(5)]
        out=[b for v in [bus(),*q] for b in bits(v)]+list(map(str,d))+(['X']*5 if not cap_seen else list(map(str,capq)))+[b for v in arith() for b in bits(v)]
        out+=bits(pc,16)+bits(op)+bits(imm)+[str(int((op&0x18)!=0x18))]+[str(int(pc&((1<<n)-1)==(1<<n)-1)) for n in (4,8,12)]
        out+=list(map(str,(wr,sampled,run,run,sampled&run,pending,1-pending,1-store,1-read,1-we)))
        out+=['X' if dq() is None else str(dq()),'X' if sq is None else str(sq),str(we),str(read),'Z' if not(store or read) else 'X' if dq() is None else str(dq())]
        flags={f'PH{i}':int(ph==i) for i in range(5)}
        flags.update(PH0_N=int(ph!=0),PH4_N=int(ph!=4),FRAME_CLK=frame,V_CLK=int(ph==4),PC_STEP=int(ph==4 and run),PC_CLK=pcc)
        rows.append([str(env[n]) for n in INPUTS]+out+[str(flags[n]) for n in EXTRA])
    row(run=0,por=0); row()
    for cycle in range(core.CYCLES):
        visits.append(pc); key=(cycle*17+63)&255
        for expected in range(5):
            assert ph==expected
            row();row(sc=1);row();row(cap=1);row();row(m=1);row()
    assert visits==list(range(24))*5 and pc==0 and ph==0
    assert len(stores)==25 and len(loads)==45
    for loop in range(5):
        k=((loop*24+13)*17+63)&255
        assert stores[loop*5:loop*5+5]==[(0x1234,0xa5),(0x1234,0xa8),(0x1234,0xfe),(0x1234,k),(0x1235,0x5a)]
        assert loads[loop*9:loop*9+9]==[(5,0x1234,0xa5),(6,0x1234,0xa5),(8,0x1234,0xa8),(10,0x1234,0xa8),(12,0x1234,0xfe),(14,0x1234,k),(17,0x1235,0x5a),(19,0x1234,k),(21,0x1234,k)]
    print(f'PASS clocked oracle {len(rows)} rows, {core.CYCLES} instructions, {len(stores)} writes, {len(loads)} read captures')
    return rows


def label(e): return e.findtext('./elementAttributes/entry/string[2]')


def point(e): return tuple(int(e.get(k)) for k in ('x','y'))


def remove_port(root,kind,name):
    es=root.find('visualElements');ws=root.find('wires')
    e,=[e for e in es if e.findtext('elementName')==kind and label(e)==name]
    x,y=point(e.find('pos')); other=(x+80,y) if kind=='In' else (x-40,y)
    t,=[t for t in es if t.findtext('elementName')=='Tunnel' and point(t.find('pos'))==other and label(t)==name]
    w,=[w for w in ws if {point(p) for p in w}=={(x,y),other}]
    es.remove(e);es.remove(t);ws.remove(w)


def remove_duplicate_exec(root):
    # U54 EXEC_ALLOW is already generated by the integrated SRAM control.
    # Remove the duplicate mux and its four tunnel/wire stubs, not the PC_STEP input.
    remove_port(root,'Out','EXEC_ALLOW')
    es=root.find('visualElements');ws=root.find('wires')
    e,=[e for e in es if e.findtext('elementName')=='Multiplexer' and point(e.find('pos'))==(600,500)]
    es.remove(e)
    for at,terminal,name in (((560,500),(600,500),'ZERO'),((560,540),(600,540),'REQ_SAMPLE_N'),((620,580),(620,540),'RUN_N'),((680,520),(640,520),'EXEC_ALLOW')):
        t,=[t for t in es if t.findtext('elementName')=='Tunnel' and point(t.find('pos'))==at and label(t)==name]
        w,=[w for w in ws if {point(p) for p in w}=={at,terminal}]
        es.remove(t);ws.remove(w)


def render(pins,pcpins,images,mutant=None):
    root=core.render(pins,pcpins,images)
    clock=phase.render('ring' if mutant=='ring' else None)
    for n in GENERATED: remove_port(root,'In',n)
    for n in ('CLK_SRAM','RUN_N','REQ_SAMPLE_N','ZERO','ONE'): remove_port(clock,'In',n)
    remove_duplicate_exec(clock)
    if mutant=='store-clock':
        # Model miswire U42 clock to PH3 instead of buffered PH4.
        es=root.find('visualElements');t,=[t for t in es if t.findtext('elementName')=='Tunnel' and label(t)=='V_CLK' and point(t.find('pos'))==(8620,480)]
        t.find('./elementAttributes/entry/string[2]').text='PH3'
    core.append(root,clock,10000)
    tc,=[e for e in root.find('visualElements') if e.findtext('elementName')=='Testcase']
    tc.find('./elementAttributes/entry/string[2]').text='ISA1_CLOCKED_CPU'
    tc.find('.//dataString').text='\n'+' '.join(INPUTS+OUTPUTS)+'\n'+'\n'.join(' '.join(r) for r in vectors())+'\n'
    ET.indent(root);return root


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--netlist',type=Path);p.add_argument('--images',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if a.netlist:
        from rev10_digital_sram_path import audit
        root=ET.parse(a.netlist).getroot();pins=core.alu.extract(root);pcpins=core.pcrom.extract(root);audit(root);core.control.audit(root);phase.audit(root)
    else: pins=(core.alu.decode.bank.expected(),core.alu.decode.expected(),core.alu.expected());pcpins=core.pcrom.expected()
    images=tuple((a.images/f'alu_{n}.bin').read_bytes() for n in ('add','nand'))
    if any(len(v)!=131072 for v in images): raise ValueError('ALU image length')
    a.output.mkdir(parents=True,exist_ok=True)
    for n,m in [('clocked-cpu',None),('clocked-ring','ring'),('clocked-store','store-clock')]: ET.ElementTree(render(pins,pcpins,images,m)).write(a.output/f'{n}.dig',encoding='utf-8',xml_declaration=True)

if __name__=='__main__': main()
