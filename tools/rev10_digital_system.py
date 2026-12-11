"""Combine the CI-tested CPU/raster and KSEL matrix Digital checkpoints.
Diagnostic ROM only; ideal master/branch clock events, key contacts and rails.
"""
import argparse
from pathlib import Path
import xml.etree.ElementTree as E

IN=[f'IN{i}' for i in range(8)]
KEYS=[f'KEY_{r}_{c}' for r in range(8) for c in range(8)]
REGS=['OPB','ACC','OUT','MAR_L','MAR_H']


def program():
    p=[(0,3),(4,0x20),(8,0),(12,0x34),(16,0x12)]
    for r in range(8):
        p += [(12,0x40+r),(0x60,1<<r),(0,3),(0x0b,0),(0x17,0),(0x0a,0)]
    p += [(16,0x92),(0,3),(0x0b,0),(0x17,0),(0x0a,0),
          (16,0x12),(0x60,0),(0,3),(0x0b,0),(0x17,0),(0x0a,0),(16,0),(0x18,0)]
    return tuple(p)


def label(e): return e.findtext('./elementAttributes/entry/string[2]')
def point(e): return tuple(int(e.get(k)) for k in ('x','y'))
def kind(e): return e.findtext('elementName')
def ports(root,k): return [label(e) for e in root.findall('./visualElements/visualElement') if kind(e)==k]
def tunnels(root): return set(ports(root,'Tunnel'))
def testcase(root):
    e,=[e for e in root.findall('./visualElements/visualElement') if kind(e)=='Testcase'];return e

def remove_input(root,name):
    es=root.find('visualElements');ws=root.find('wires')
    e,=[e for e in es if kind(e)=='In' and label(e)==name]
    x,y=point(e.find('pos')); other=(x+80,y)
    t,=[e for e in es if kind(e)=='Tunnel' and label(e)==name and point(e.find('pos'))==other]
    w,=[w for w in ws if {point(p) for p in w}=={(x,y),other}]
    es.remove(e);es.remove(t);ws.remove(w)


def audit(root):
    nets={}
    for net in root.findall('./nets/net'):
        name=net.get('name').rsplit('/',1)[-1]
        nets.setdefault(name,[]).append({(p.get('ref'),int(p.get('pin'))):p.get('pintype') for p in net.findall('node') if p.get('pin').isdigit()})
    links={f'IN{i}':(('U103',q),[(f'U{24+i//2}',3 if i%2==0 else 13)]) for i,q in enumerate((2,5,6,9,12,15,16,19))}
    for i,(q,d) in enumerate(zip((13,14,15,17,18,19,20,21),(3,4,7,8,13,14,17,18))):
        links[f'IMM{i}']=(('U15',q),[('U101',d)])
    links.update(OP6=(('U14',20),[('U107',1),('U4',5)]),OP7=(('U14',21),[('U107',2)]),
        MAR_H7=(('U34',12),[('U16',12),('U105',5)]),VGA_VSYNC_N=(('U221',6),[('U16',13)]),
        RUN_N=(('U8',9),[('U101',1),('U7',13),('U9',10)]),PH1=(('U1',9),[('U102',11)]),
        PH3=(('U2',9),[('U107',6),('U201',6)]),PH3_AUX=(('U201',14),[('U7',11)]),
        FRAME_CLK=(('U3',9),[('U103',11)]),REQ_BLOCK=(('U8',6),[('U107',4)]),
        CLK_CAPTURE=(('U58',3),[('U9',11)]),KSEL_CLK=(('U9',8),[('U101',11)]))
    for n,(driver,sinks) in links.items():
        if len(nets.get(n,[]))!=1:raise ValueError(f'ambiguous link {n}')
        pins=nets[n][0]
        if pins.get(driver)!=('tri_state' if n=='PH3_AUX' else 'output') or any(pins.get(s)!='input' for s in sinks):raise ValueError(f'link {n}')
        if {p for p,t in pins.items() if t in ('output','tri_state','bidirectional','open_collector','open_emitter','power_out')}!={driver}:raise ValueError(f'driver {n}')
    print(f'PASS {len(links)} physical CPU keyboard/raster shared nets')


def rom_word(x,y):
    return sum(int(v)<<i for i,v in enumerate((x>=198,x%16==15,not(x>=198 and y>=524),y%16==15,y%256==255,163<=x<187,490<=y<492,x<159 and y<480)))


def vectors(header):
    prog=program(); rows=[]; writes=[]; reads=[]; visits=[]; q=[None]*5; cq=[0]*5; sq=None; mem={}
    stage=por=fault=qual=req=run=ph=frame=pc=pcc=sampled=pending=store=read=we=0
    good=pg=reset=prevpg=0
    x=y=flags=ra=rb=0;prevph=[0,0,0,0,0]
    release=ksel=kstage=inp=kclock=0
    panel=(0,)*8
    def addr(): return None if q[3] is None or q[4] is None else ((q[4]&127)<<8)|q[3]
    def arith():
        b,a=q[:2];return (None,None) if a is None or b is None else ((a+b)&255,~(a&b)&255)
    def dq(): return sq if store else mem.get(addr()) if read and por else None
    def bus():
        op,imm=prog[pc];add,nand=arith();return (imm,nand if op&32 else add,dq() if por else None,inp)[op&3]
    def raw():
        v=0
        for i,p in enumerate(panel):
            if ksel&(1<<i): v|=p
        return v
    def vsync(): return 1-((flags>>6)&1)
    def mux7():
        if q[4] is None: return vsync() if vsync()==raw()>>7 else None
        return vsync() if q[4]&128 else raw()>>7
    def row(m=0,s=0,c=0):
        nonlocal stage,por,fault,qual,req,run,ph,frame,pc,pcc,sampled,pending,store,read,we,prevpg,sq,cq
        nonlocal x,y,flags,ra,rb,prevph,release,ksel,kstage,inp,kclock
        op,imm=prog[pc];wr=int((op>>2)&7==5 and op&3!=2);oldframe=frame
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
                    if value is None: raise ValueError(f'unknown capture {pc}')
                    q[j]=value
                    if op&3==2: reads.append((pc,addr(),value))
            cq=new
            newk=int(ph==3 and req and (op&0xc0)==0x40)
            if newk and not kclock: ksel=imm
            kclock=newk
        if s and run:
            sampled=wr;store=int(ph in (1,2,3) and pending);read=int(ph in (1,2,3) and not pending);we=int(ph==1 and pending)
            if we and por:
                assert addr() is not None and sq is not None and store
                mem[addr()]=sq;writes.append((addr(),sq))
            newpc=int(ph==4 and req)
            if newpc and not pcc: pc=((q[4]<<8)|imm) if (op&0x18)==0x18 else (pc+1)&65535
            pcc=newpc
        if m and por:
            oldph=ph;ph=(ph+1)%5;frame=int(oldph==4)
            if ph==2: qual=pg&(1-fault)
            if ph==4: sq=bus()
            if frame and not oldframe: pending,run,req=sampled&run&req&qual,req,reset&qual
        if not run: pc=pcc=sampled=pending=store=read=we=0;cq=[0]*5;kclock=release=ksel=kstage=inp=0
        phase=[int(ph==i) for i in range(5)];edge=[v and not old for v,old in zip(phase,prevph)]
        if not por: ra=rb=0
        elif edge[0]: ra,rb=1,ra
        if not rb: x=y=flags=0
        elif edge[2]: flags=rom_word(x,y)
        elif edge[4]:
            if x==198: x=0;y=(y+1)%525
            else: x+=1
        if run:
            if edge[3]: release=1
            if release:
                if edge[1]:
                    bit=mux7();kstage=None if bit is None else (raw()&127)|(bit<<7)
                if frame and not oldframe: inp=kstage
        prevph=phase
        op,imm=prog[pc];wr=int((op>>2)&7==5 and op&3!=2);ex=run&req;admit=ex&qual
        assert not(store and read) and (not we or store)
        d={};
        def bits(prefix,w,n=8): d.update({f'{prefix}{i}':'X' if w is None else (w>>i)&1 for i in range(n)})
        d.update(CLK_CAPTURE=c,CLK_SRAM=s,CLK_31M25=m,ZERO=0,ONE=1,POWER_GOOD_N=good,ATX_PG_RAW=pg,RESET_REQ_N=reset)
        for r,p in enumerate(panel):
            for col in range(8): d[f'KEY_{r}_{col}']=(p>>col)&1
        bits('BUS',bus())
        for i,n in enumerate(REGS):
            bits(n,q[i]);d[f'DST_{n}_N']=int(not(ph==3 and req and not(op&64) and (op>>2)&7==i));d[f'CLK_{n}']=cq[i]
        for n,v in zip(('ADD','NAND'),arith()): bits(n,v)
        bits('PC',pc,16);bits('OP',op);bits('IMM',imm)
        d['PC_LOAD_N']=int((op&0x18)!=0x18)
        for i,n in enumerate((4,8,12)):d[f'RCO{i}']=int(pc&((1<<n)-1)==(1<<n)-1)
        d.update(WRITE_REQ=wr,WRITE_SAMPLED=sampled,EXEC_ALLOW=ex,ATX_ADMIT=admit,TAG_PENDING=sampled&admit,PENDING=pending,PENDING_N=1-pending,STORE_OE_N=1-store,RAM_OE_N=1-read,RAM_WE_N=1-we,
            MEM_DATA='Z' if not por else 'X' if dq() is None else dq(),STORE_Q='X' if sq is None else sq,WRITE_ACTIVE=we&por,READ_ACTIVE=read&por,DQ_PROBE='Z' if not(store or (read and por)) else 'X' if dq() is None else dq())
        d.update({f'PH{i}':v for i,v in enumerate(phase)})
        d.update(PH0_N=int(ph!=0),PH4_N=int(ph!=4),FRAME_CLK=frame,V_CLK=int(ph==4),PC_STEP=int(ph==4 and ex),PC_CLK=pcc,
            POR_STAGE=stage,POR_N=por,RAM_CE_N=1-por,ATX_POR_A_N=por,ATX_POR_B_N=por,ATX_PG_BAD=1-pg,ATX_PG_CLEAN=pg,ATX_FAULT_N=1-fault,ATX_PERMIT=pg&(1-fault),ATX_QUAL=qual,ATX_REQ_N=reset&qual,REQ_SAMPLE_N=req,REQ_BLOCK=1-req,RUN_N=run,U51_OE_N=1-por)
        v=(flags>>7)&1;hs=1-((flags>>5)&1);vs=vsync();bits('RGB_BIT',0 if not v else q[2],6)
        d.update(VGA_HSYNC_DRIVE=hs,VGA_VSYNC_DRIVE=vs,H=x,V=y,LOCAL_POR_N=rb,FLAGS=flags,VISIBLE_A=v,VISIBLE_B=v,VGA_HSYNC_N=hs,VGA_VSYNC_N=vs)
        d.update(KBD_INPUT_RUN_N=release,KEY_MUX7='X' if mux7() is None else mux7(),KSEL_D_N=int(not(ph==3 and req and (op&0xc0)==0x40)),KSEL_CLK=kclock)
        for n,w in [('KSEL_Q',ksel),('KEY_STAGE1',kstage),('IN',inp),('KEY_RAW',raw())]:bits(n,w)
        if set(d)!=set(header):raise ValueError(f'header delta {set(d)-set(header)}, {set(header)-set(d)}')
        rows.append(' '.join(str(d[n]) for n in header))
    def tick(): row(s=1);row();row(c=1);row();row(m=1);row()
    def until(pred):
        for _ in range(40):
            if pred():return
            tick()
        raise ValueError('no convergence')
    def cold():
        nonlocal good,pg,reset
        good=pg=reset=0;row();pg=reset=1;row();good=1;row();row(s=1);row();row(c=1);row();until(lambda:run and ph==0)
    def instruction():
        assert run and req and ph==0
        visits.append(pc);row()
        for _ in range(5):tick()
    def execute():
        w,l,n=len(writes),len(reads),len(visits)
        for _ in prog:instruction()
        assert pc==0 and visits[n:]==list(range(len(prog)))
        expected=[(0x1240+i,v) for i,v in enumerate(panel)]+[(0x1247,panel[-1]|128),(0x1247,0)]
        assert writes[w:]==expected,(writes[w:],expected)
        assert [(a,v) for _,a,v in reads[l:]]==expected,(reads[l:],expected)
    panel=(1,2,4,8,16,32,64,128);cold();execute()
    reset=0;row();until(lambda:not run);assert ksel==0 and inp==0
    panel=(0x81,0x42,0x24,0x18,0,0x7f,0x55,0x23);reset=1;row();until(lambda:run and ph==0);execute()
    pg=0;row();pg=1;row();until(lambda:not run);assert fault and ksel==0 and inp==0
    for _ in range(10):tick()
    assert not run and not we
    panel=(0,0xff,0x12,0x34,0x56,0x78,0x9a,0xbc);cold();execute()
    assert len(writes)==len(reads)==30
    print(f'PASS system oracle {len(rows)} rows {len(visits)} instructions {len(writes)} writes {len(reads)} reads')
    return rows


def integrate(cpu,kbd,mutant=None):
    es=cpu.find('visualElements');ws=cpu.find('wires');tc=testcase(cpu)
    old=tc.find('.//dataString').text.strip().splitlines()[0].split()
    khead=testcase(kbd).find('.//dataString').text.strip().splitlines()[0].split()
    shared=set(ports(kbd,'In'))-set(KEYS)|set(IN)
    if tunnels(cpu)&tunnels(kbd)!=shared:raise ValueError('unexpected shared tunnel set')
    if not set(IN)<=set(ports(cpu,'In')):raise ValueError('CPU IN ports missing')
    for n in IN:remove_input(cpu,n)
    for n in set(ports(kbd,'In'))-set(KEYS):remove_input(kbd,n)
    offset=max(point(e.find('pos'))[0] for e in es)+600
    for e in kbd.find('visualElements'):
        if kind(e)=='Testcase':continue
        if kind(e)=='Tunnel':
            n=label(e)
            if n not in shared:e.find('./elementAttributes/entry/string[2]').text='KBD_'+n
            if mutant=='vsync' and n=='VGA_VSYNC_N':e.find('./elementAttributes/entry/string[2]').text='ZERO'
            if mutant=='in7' and n in ('IN0','IN7'):e.find('./elementAttributes/entry/string[2]').text='IN0' if n=='IN7' else 'IN7'
            if mutant=='ksel' and n=='OP6':e.find('./elementAttributes/entry/string[2]').text='ZERO'
        p=e.find('pos');p.set('x',str(int(p.get('x'))+offset));es.append(e)
    for w in kbd.find('wires'):
        for p in w:p.set('x',str(int(p.get('x'))+offset))
        ws.append(w)
    prog=program()
    for i,loc in enumerate(((3660,100),(4280,100))):
        e,=[e for e in es if kind(e)=='ROM' and point(e.find('pos'))==loc]
        data=e.find('./elementAttributes/entry/data');assert len(data.text.split(','))==65536
        data.text=','.join(format(prog[j][i] if j<len(prog) else 0,'x') for j in range(65536))
    ni=len(ports(cpu,'In'))-len(KEYS);head=[n for n in old[:ni+len(IN)] if n not in IN]+KEYS+old[ni+len(IN):]+[n for n in khead if n in ports(kbd,'Out')]
    assert len(head)==len(set(head)) and set(head)==set(ports(cpu,'In')+ports(cpu,'Out'))
    assert set(head[:ni+len(KEYS)])==set(ports(cpu,'In'))
    tc.find('./elementAttributes/entry/string[2]').text='ISA1_SYSTEM'
    tc.find('.//dataString').text='\n'+' '.join(head)+'\n'+'\n'.join(vectors(head))+'\n'
    E.indent(cpu);return cpu


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--netlist',type=Path,required=True);p.add_argument('--cpu',type=Path,required=True);p.add_argument('--keyboard',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    audit(E.parse(a.netlist).getroot())
    a.output.mkdir(parents=True,exist_ok=True)
    for n,m in [('system',None),('system-vsync','vsync'),('system-in7','in7'),('system-ksel','ksel')]:
        E.ElementTree(integrate(E.parse(a.cpu).getroot(),E.parse(a.keyboard).getroot(),m)).write(a.output/f'{n}.dig',encoding='utf-8',xml_declaration=True)

if __name__=='__main__':main()
