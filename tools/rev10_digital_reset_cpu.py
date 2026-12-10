"""Full CPU/SRAM diagnostic with generated phases and reset/ATX permission.
Ideal logic only; does not qualify the supervisor, supply or clock skew.
"""
import argparse
from pathlib import Path
import xml.etree.ElementTree as ET
import rev10_digital_clocked_cpu as clocked
import rev10_digital_reset_chain as reset_chain

core=clocked.core
REMOVED={'RUN_N','REQ_SAMPLE_N','ATX_QUAL','ATX_POR_A_N','ATX_POR_B_N','RAM_CE_N','U51_OE_N','REQ_BLOCK'}
INPUTS=[n for n in clocked.INPUTS if n not in REMOVED]+['POWER_GOOD_N','ATX_PG_RAW','RESET_REQ_N']
OUTPUTS=clocked.OUTPUTS+reset_chain.EXTRA


def vectors():
    rows=[]; writes=[]; loads=[]; visits=[]; q=[None]*5; cq=[0]*5; sq=None; mem={}
    stage=por=fault=qual=req=run=ph=frame=pc=pcc=sampled=pending=store=read=we=0
    good=pg=reset=prevpg=key=0
    def addr(): return None if q[3] is None or q[4] is None else ((q[4]&127)<<8)|q[3]
    def arith():
        b,a=q[:2]
        return (None,None) if a is None or b is None else ((a+b)&255,~(a&b)&255)
    def dq(): return sq if store else mem.get(addr()) if read and por else None
    def bus():
        op,imm=core.PROGRAM[pc];add,nand=arith()
        return (imm,nand if op&32 else add,dq() if por else None,key)[op&3]
    def bits(w,n=8): return ['X']*n if w is None else [str((w>>i)&1) for i in range(n)]
    def row(m=0,s=0,c=0):
        nonlocal stage,por,fault,qual,req,run,ph,frame,pc,pcc,sampled,pending,store,read,we,prevpg,sq,cq
        op,imm=core.PROGRAM[pc];wr=int((op>>2)&7==5 and op&3!=2)
        if not good: stage=por=0
        elif s: stage=1
        elif c: por=stage
        if not por: fault=qual=req=run=ph=frame=0
        elif prevpg and not pg: fault=1
        prevpg=pg
        if c and run:
            new=[int(ph==3 and req and not(op&64) and (op>>2)&7==j) for j in range(5)]
            for j in range(5):
                if new[j] and not cq[j]:
                    value=bus()
                    if value is None: raise ValueError(f'unknown capture at {pc}')
                    q[j]=value
                    if op&3==2: loads.append((pc,addr(),value))
            cq=new
        if s and run:
            sampled=wr;store=int(ph in (1,2,3) and pending);read=int(ph in (1,2,3) and not pending);we=int(ph==1 and pending)
            if we and por:
                assert addr() is not None and sq is not None and store
                mem[addr()]=sq;writes.append((addr(),sq))
            newpc=int(ph==4 and req)
            if newpc and not pcc: pc=((q[4]<<8)|imm) if (op&0x18)==0x18 else (pc+1)&65535
            pcc=newpc
        if m and por:
            oldph=ph;oldframe=frame;ph=(ph+1)%5;frame=int(oldph==4)
            if ph==2: qual=pg&(1-fault)
            if ph==4: sq=bus()
            if frame and not oldframe: pending,run,req=sampled&run&req&qual,req,reset&qual
        if not run: pc=pcc=sampled=pending=store=read=we=0;cq=[0]*5
        op,imm=core.PROGRAM[pc];wr=int((op>>2)&7==5 and op&3!=2)
        assert not(store and read) and (not we or store)
        ex=run&req;admit=ex&qual
        env=dict(zip([f'IN{i}' for i in range(8)],bits(key)))
        env.update(CLK_CAPTURE=c,CLK_SRAM=s,CLK_31M25=m,ZERO=0,ONE=1,POWER_GOOD_N=good,ATX_PG_RAW=pg,RESET_REQ_N=reset)
        d=[int(not(ph==3 and req and not(op&64) and (op>>2)&7==j)) for j in range(5)]
        out=[b for v in [bus(),*q] for b in bits(v)]+list(map(str,d))+list(map(str,cq))+[b for v in arith() for b in bits(v)]
        out+=bits(pc,16)+bits(op)+bits(imm)+[str(int((op&0x18)!=0x18))]+[str(int(pc&((1<<n)-1)==(1<<n)-1)) for n in (4,8,12)]
        out+=list(map(str,(wr,sampled,ex,admit,sampled&admit,pending,1-pending,1-store,1-read,1-we)))
        out+=['Z' if not por else 'X' if dq() is None else str(dq()),'X' if sq is None else str(sq),str(we&por),str(read&por),'Z' if not(store or (read and por)) else 'X' if dq() is None else str(dq())]
        flags={f'PH{i}':int(ph==i) for i in range(5)}
        flags.update(PH0_N=int(ph!=0),PH4_N=int(ph!=4),FRAME_CLK=frame,V_CLK=int(ph==4),PC_STEP=int(ph==4 and ex),PC_CLK=pcc)
        out+=[str(flags[n]) for n in clocked.EXTRA]
        out+=list(map(str,(stage,por,1-por,por,por,1-pg,pg,1-fault,pg&(1-fault),qual,reset&qual,req,1-req,run,1-por)))
        rows.append([str(env[n]) for n in INPUTS]+out)
    def tick(): row(s=1);row();row(c=1);row();row(m=1);row()
    def until(predicate):
        for _ in range(40):
            if predicate(): return
            tick()
        raise ValueError('state did not converge')
    def cold():
        nonlocal good,pg,reset
        good=pg=reset=0;row();pg=reset=1;row();good=1;row()
        assert not por and pc==0
        row(s=1);row();assert stage and not por
        row(c=1);row();assert por and not run
        until(lambda:run and ph==0)
        assert pc==0 and req and qual
    def instruction():
        nonlocal key
        assert run and req and ph==0
        key=(len(visits)*17+63)&255;visits.append(pc);row()
        for _ in range(5): tick()
    def program():
        start_w,start_l,start_v=len(writes),len(loads),len(visits)
        for _ in range(24): instruction()
        k=((start_v+13)*17+63)&255
        assert pc==0 and visits[start_v:]==list(range(24))
        assert writes[start_w:]==[(0x1234,0xa5),(0x1234,0xa8),(0x1234,0xfe),(0x1234,k),(0x1235,0x5a)]
        assert loads[start_l:]==[(5,0x1234,0xa5),(6,0x1234,0xa5),(8,0x1234,0xa8),(10,0x1234,0xa8),(12,0x1234,0xfe),(14,0x1234,k),(17,0x1235,0x5a),(19,0x1234,k),(21,0x1234,k)]
    cold();program()
    for _ in range(5): instruction()
    assert pc==5 and pending
    before=len(writes);reset=0;row();until(lambda:not run)
    assert pc==0 and not pending and not we and writes[before:]==[(0x1234,0xa5)]
    reset=1;row();until(lambda:run and ph==0);assert pc==0
    program()
    for _ in range(5): instruction()
    assert pc==5 and pending
    before=len(writes);pg=0;row();pg=1;row();until(lambda:not run)
    assert pc==0 and fault and writes[before:]==[(0x1234,0xa5)]
    for _ in range(15): tick()
    assert not run and not qual and pc==0 and len(writes)==before+1
    cold();program()
    assert len(visits)==82 and len(writes)==17
    print(f'PASS reset CPU oracle {len(rows)} rows; {len(visits)} scheduled instructions, {len(writes)} writes, {len(loads)} reads; cold/manual/ATX restart')
    return rows


def render(pins,pcpins,images,mutant=None):
    root=clocked.render(pins,pcpins,images)
    for n in REMOVED: clocked.remove_port(root,'In',n)
    reset=reset_chain.render('fault' if mutant=='fault' else None)
    clocked.remove_port(reset,'In','CLK_CAPTURE')
    for e in list(reset.find('visualElements')):
        if clocked.point(e.find('pos'))[0]<4400: reset.find('visualElements').remove(e)
    for w in list(reset.find('wires')):
        if any(clocked.point(p)[0]<4400 for p in w): reset.find('wires').remove(w)
    core.append(root,reset,8000)
    es=root.find('visualElements');ws=root.find('wires')
    def tap(n,x,y,xx,yy):
        e=ET.SubElement(es,'visualElement');ET.SubElement(e,'elementName').text='Tunnel';a=ET.SubElement(e,'elementAttributes');t=ET.SubElement(a,'entry');ET.SubElement(t,'string').text='NetName';ET.SubElement(t,'string').text=n;ET.SubElement(e,'pos',x=str(x),y=str(y))
        w=ET.SubElement(ws,'wire');ET.SubElement(w,'p1',x=str(x),y=str(y));ET.SubElement(w,'p2',x=str(xx),y=str(yy))
    def async_ff(x,y,preset,clear):
        e,=[e for e in es if e.findtext('elementName')=='D_FF' and clocked.point(e.find('pos'))==(x,y)]
        if mutant=='pc-reset' and x==4520: return
        e.find('elementName').text='D_FF_AS'
        for h in (y+20,y):
            t,=[t for t in es if t.findtext('elementName')=='Tunnel' and clocked.point(t.find('pos'))==(x-40,h)]
            w,=[w for w in ws if {clocked.point(p) for p in w}=={(x-40,h),(x,h)}]
            t.find('pos').set('y',str(h+20))
            for p in w:p.set('y',str(h+20))
        tap(preset,x-40,y,x,y);tap(clear,x-40,y+60,x,y+60)
    for i in range(16): async_ff(4520,700+i*160,'ZERO','RESET_PC')
    for i in range(5): async_ff(1480,2500+i*160,'RESET_PC','ZERO')
    tc,=[e for e in es if e.findtext('elementName')=='Testcase'];tc.find('./elementAttributes/entry/string[2]').text='ISA1_RESET_CPU'
    tc.find('.//dataString').text='\n'+' '.join(INPUTS+OUTPUTS)+'\n'+'\n'.join(' '.join(r) for r in vectors())+'\n'
    ET.indent(root);return root


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--netlist',type=Path);p.add_argument('--images',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if a.netlist:
        from rev10_digital_sram_path import audit
        root=ET.parse(a.netlist).getroot();pins=core.alu.extract(root);pcpins=core.pcrom.extract(root);audit(root);reset_chain.audit(root)
    else: pins=(core.alu.decode.bank.expected(),core.alu.decode.expected(),core.alu.expected());pcpins=core.pcrom.expected()
    images=tuple((a.images/f'alu_{n}.bin').read_bytes() for n in ('add','nand'))
    if any(len(v)!=131072 for v in images): raise ValueError('ALU image length')
    a.output.mkdir(parents=True,exist_ok=True)
    for n,m in [('reset-cpu',None),('reset-cpu-fault','fault'),('reset-cpu-pc','pc-reset')]: ET.ElementTree(render(pins,pcpins,images,m)).write(a.output/f'{n}.dig',encoding='utf-8',xml_declaration=True)

if __name__=='__main__': main()
