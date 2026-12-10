"""Digital POR/ATX/reset chain with actual phase ring and SRAM authorization.
Ideal supervisor output, Schmitt/receiver logic and ordered clock branches.
"""
import argparse
from pathlib import Path
import xml.etree.ElementTree as ET
import rev10_digital_phase_clock as phase
import rev10_digital_sram_control as ctl
from rev10_digital_clocked_cpu import remove_port, remove_duplicate_exec
from rev10_digital_cpu_sram import append

INPUTS='CLK_31M25 CLK_SRAM CLK_CAPTURE POWER_GOOD_N ATX_PG_RAW RESET_REQ_N ZERO ONE'.split()+[f'OP{i}' for i in range(8)]
EXTRA='POR_STAGE POR_N RAM_CE_N ATX_POR_A_N ATX_POR_B_N ATX_PG_BAD ATX_PG_CLEAN ATX_FAULT_N ATX_PERMIT ATX_QUAL ATX_REQ_N REQ_SAMPLE_N REQ_BLOCK RUN_N U51_OE_N'.split()
OUTPUTS=[n for n in phase.OUTPUTS if n!='EXEC_ALLOW']+ctl.OUTPUTS+EXTRA
PINS={
 'U55':{1:'POWER_GOOD_N',2:'+5V',3:'CLK_SRAM',4:'+5V',5:'POR_STAGE',7:'GND',8:'RAM_CE_N',9:'POR_N',10:'+5V',11:'CLK_CAPTURE',12:'POR_STAGE',13:'POWER_GOOD_N',14:'+5V'},
 # MCP100-475DI/TO D bondout; see rev10_dip_trial.py pth_plan.
 'U59':{1:'POWER_GOOD_N',2:'+5V',3:'GND'},
 'U105':{9:'ATX_PG_RAW',8:'ATX_PG_BAD',11:'ATX_PG_BAD',10:'ATX_PG_CLEAN'},
 'U230':{1:'POR_N',2:'+5V',3:'ATX_PG_BAD',4:'+5V',6:'ATX_FAULT_N',7:'GND',9:'ATX_QUAL',10:'+5V',11:'PH2',12:'ATX_PERMIT',13:'ATX_POR_B_N',14:'+5V'},
 'U231':{1:'RESET_REQ_N',2:'ATX_QUAL',3:'ATX_REQ_N',4:'EXEC_ALLOW',5:'ATX_QUAL',6:'ATX_ADMIT',7:'GND',8:'ATX_POR_A_N',9:'POR_N',10:'+5V',11:'ATX_POR_B_N',12:'POR_N',13:'+5V',14:'+5V'},
 'U54':{12:'ATX_PG_CLEAN',13:'ATX_FAULT_N',11:'ATX_PERMIT'},
 'U8':{1:'ATX_POR_B_N',2:'ATX_REQ_N',3:'FRAME_CLK',4:'+5V',5:'REQ_SAMPLE_N',6:'REQ_BLOCK',7:'GND',9:'RUN_N',10:'+5V',11:'FRAME_CLK',12:'REQ_SAMPLE_N',13:'ATX_POR_B_N',14:'+5V'},
 'U40':{20:'RAM_CE_N'},'U51':{19:'U51_OE_N'},'Q51':{1:'GND',2:'U51_OE_BASE',3:'U51_OE_N'},'R51':{1:'POR_N',2:'U51_OE_BASE'},'R52':{1:'U51_OE_BASE',2:'GND'},'R53':{1:'+5V',2:'U51_OE_N'},'U58':{3:'CLK_CAPTURE'},'R60':{1:'ATX_PG_RAW',2:'GND'}}


def audit(root):
    phase.audit(root); ctl.audit(root)
    comps={c.get('ref'):c.findtext('value') for c in root.findall('./components/comp')}
    if comps.get('U59')!='MCP100-475DI/TO': raise ValueError('U59 PTH supervisor model')
    for r,f in {'U55':'ACT74','U230':'ACT74','U8':'ACT74','U231':'ACT08','U54':'ACT08','U105':'HCT14','U51':'ABTH245','Q51':'2N3904'}.items():
        if f not in comps.get(r,''): raise ValueError(f'{r} model')
    pins={}; names={}
    for net in root.findall('./nets/net'):
        full=net.get('name'); n=full.rsplit('/',1)[-1]
        for node in net.findall('node'):
            r,p=node.get('ref'),node.get('pin')
            if r not in PINS or not p.isdigit() or int(p) not in PINS[r]: continue
            p=int(p)
            if (r,p) in pins or names.setdefault(n,full)!=full: raise ValueError('duplicate/ambiguous reset net')
            pins[r,p]=n
    for r,ns in PINS.items():
        for p,n in ns.items():
            if pins.get((r,p))!=n: raise ValueError(f'{r}.{p}: {pins.get((r,p))} != {n}')
    print('PASS reset/ATX/POR/CE exact pin contract')


def audit_supervisor_negatives(root):
    # Exercise the real netlist audit on copies, never alter the candidate.
    from copy import deepcopy
    swapped=deepcopy(root)
    for node in swapped.findall("./nets/net/node[@ref='U59']"):
        if node.get('pin') in ('2','3'):
            node.set('pin','3' if node.get('pin')=='2' else '2')
    wrong_model=deepcopy(root)
    wrong_model.find("./components/comp[@ref='U59']/value").text='MCP100T-475I/TT'
    for case,expected in ((swapped,'U59.2:'),(wrong_model,'U59 PTH supervisor model')):
        try: audit(case)
        except ValueError as exc:
            if not str(exc).startswith(expected): raise
            print('PASS negative U59 supervisor',str(exc))
        else: raise ValueError('missed U59 supervisor mutation')


def vectors():
    rows=[]; counts={'manual':0,'atx':0,'power':0}; writes=0
    stage=por=fault=qual=req=run=ph=frame=pc=sampled=pending=store=read=we=0
    good=pg=reset=0; op=0x16; prevpg=0
    def row(m=0,s=0,c=0):
        nonlocal stage,por,fault,qual,req,run,ph,frame,pc,sampled,pending,store,read,we,prevpg,writes
        wr=int((op>>2)&7==5 and op&3!=2)
        if not good: stage=por=0
        elif s: stage=1
        elif c: por=stage
        if not por: fault=qual=req=run=ph=frame=0
        elif prevpg and not pg: fault=1
        prevpg=pg
        if s and run:
            sampled=wr;store=int(ph in (1,2,3) and pending);read=int(ph in (1,2,3) and not pending);we=int(ph==1 and pending);pc=int(ph==4 and req)
            writes+=we
        if m and por:
            oldph=ph;oldframe=frame;ph=(ph+1)%5;frame=int(oldph==4)
            if ph==2: qual=pg & (1-fault)
            if frame and not oldframe: pending,run,req=sampled&run&req&qual,req,reset&qual
        if not run: pc=sampled=pending=store=read=we=0
        assert not(store and read) and (not we or store)
        if not por: assert not (run or pending or we or pc)
        flags=[int(i==ph) for i in range(5)];ex=run&req;admit=ex&qual
        rows.append([m,s,c,good,pg,reset,0,1]+[(op>>i)&1 for i in range(8)]+flags+[1-flags[0],1-flags[4],frame,flags[4],flags[4]&ex,pc]+[wr,sampled,ex,admit,sampled&admit,pending,1-pending,1-store,1-read,1-we]+[stage,por,1-por,por,por,1-pg,pg,1-fault,pg&(1-fault),qual,reset&qual,req,1-req,run,1-por])
    def tick():
        row(s=1);row();row(c=1);row();row(m=1);row()
    def until(predicate):
        for _ in range(30):
            if predicate(): return
            tick()
        raise ValueError('state did not converge')
    def cold():
        nonlocal good,pg,reset,op
        good=pg=reset=0;op=0x16;row();pg=reset=1;row();good=1;row()
        assert not por and not run
        row(s=1);row();assert stage and not por
        row(c=1);row();assert por and not run
        until(lambda: run and ph==0); assert qual and req and not pending
    def admit():
        nonlocal op
        op=0x14;row()
        for _ in range(5): tick()
        assert pending and ph==0
        op=0x16;row()
    for mode in ('manual','atx','power'):
        for stop in range(5):
            cold();start=writes;admit()
            for _ in range(stop): tick()
            assert ph==stop and pending
            if mode=='manual': reset=0;row()
            elif mode=='atx': pg=0;row();pg=1;row();assert fault
            else: good=0;row();assert not por and not run and not pending and not we
            if mode=='power':
                for _ in range(10): tick()
                assert not run and not we and writes-start==int(stop>=2)
            else:
                until(lambda:not run);assert not pending and not we and writes-start==1
                reset=1;row()
                for _ in range(15): tick()
                assert writes-start==1
                assert bool(run)==(mode=='manual')
                if mode=='atx': assert fault and not qual
            counts[mode]+=1
    print(f'PASS oracle {len(rows)} rows; {counts}; {writes} write windows; ATX fault retained until POR')
    return rows


def render(mut=None):
    r=phase.render(); c=ctl.render()
    for n in ('ATX_POR_A_N','ATX_POR_B_N','RUN_N','REQ_SAMPLE_N'): remove_port(r,'In',n)
    remove_duplicate_exec(r)
    for n in ('PH0_N','PH1','PH4_N','CLK_SRAM','FRAME_CLK','RUN_N','REQ_SAMPLE_N','ATX_QUAL','ZERO','ONE'): remove_port(c,'In',n)
    append(r,c,2200)
    es=r.find('visualElements');ws=r.find('wires')
    def el(k,x,y,attrs=()):
        e=ET.SubElement(es,'visualElement');ET.SubElement(e,'elementName').text=k;a=ET.SubElement(e,'elementAttributes')
        for key,v in attrs:
            t=ET.SubElement(a,'entry');ET.SubElement(t,'string').text=key;ET.SubElement(t,'string').text=v
        ET.SubElement(e,'pos',x=str(x),y=str(y))
    def wire(x,y,xx,yy):
        w=ET.SubElement(ws,'wire');ET.SubElement(w,'p1',x=str(x),y=str(y));ET.SubElement(w,'p2',x=str(xx),y=str(yy))
    def tap(n,x,y,xx,yy): el('Tunnel',x,y,[('NetName',n)]);wire(x,y,xx,yy)
    def mux(a,b,s,o,x,y):
        el('Multiplexer',x,y);tap(a,x-40,y,x,y);tap(b,x-40,y+40,x,y+40);tap(s,x+20,y+80,x+20,y+40);tap(o,x+80,y+20,x+40,y+20)
    def inv(a,o,x,y): mux('ONE','ZERO',a,o,x,y)
    def both(a,b,o,x,y): mux('ZERO',a,b,o,x,y)
    def ff(d,clk,reset,q,nq,x,y):
        el('D_FF_AS',x,y);tap('ZERO',x-40,y,x,y);tap(d,x-40,y+20,x,y+20);tap(clk,x-40,y+40,x,y+40);tap(reset,x-40,y+60,x,y+60);tap(q,x+100,y,x+60,y);tap(nq,x+100,y+20,x+60,y+20)
    for i,n in enumerate(('CLK_CAPTURE','POWER_GOOD_N','ATX_PG_RAW','RESET_REQ_N')):
        y=100+i*40;el('In',4400,y,[('Label',n)]);tap(n,4480,y,4400,y)
    inv('POWER_GOOD_N','PG_RESET',4700,100)
    ff('ONE','CLK_SRAM','PG_RESET','POR_STAGE','POR_STAGE_N',4940,100)
    ff('POR_STAGE','CLK_CAPTURE','PG_RESET','POR_N','POR_N_BAR',5180,100)
    mux('POR_N_BAR','ZERO','ONE' if mut=='ce' else 'ZERO','RAM_CE_N',5420,100)
    mux('POR_N','ZERO','ZERO','ATX_POR_A_N',5660,100)
    mux('POR_N','ZERO','ZERO','ATX_POR_B_N',5900,100)
    inv('ATX_PG_RAW','ATX_PG_BAD',4700,300)
    inv('ATX_PG_BAD','ATX_PG_CLEAN',4940,300)
    ff('ZERO' if mut=='fault' else 'ONE','ATX_PG_BAD','POR_N_BAR','FAULT_Q','ATX_FAULT_N',5180,300)
    both('ATX_PG_CLEAN','ATX_FAULT_N','ATX_PERMIT',5420,300)
    ff('ATX_PERMIT','PH2','POR_N_BAR','ATX_QUAL','QUAL_N',5660,300)
    both('ONE' if mut=='manual' else 'RESET_REQ_N','ATX_QUAL','ATX_REQ_N',5900,300)
    ff('ATX_REQ_N','FRAME_CLK','POR_N_BAR','REQ_SAMPLE_N','REQ_BLOCK',4700,500)
    ff('REQ_SAMPLE_N','FRAME_CLK','POR_N_BAR','RUN_N','RUN_BAR',4940,500)
    # Ideal transistor inversion only, not an analog or startup timing model.
    mux('POR_N_BAR','ZERO','ZERO','U51_OE_N',5180,500)
    for i,n in enumerate(EXTRA):
        y=100+i*40;el('Out',6400,y,[('Label',n)]);tap(n,6360,y,6400,y)
    tc,=[e for e in es if e.findtext('elementName')=='Testcase'];tc.find('./elementAttributes/entry/string[2]').text='ISA1_RESET_CHAIN'
    tc.find('.//dataString').text='\n'+' '.join(INPUTS+OUTPUTS)+'\n'+'\n'.join(' '.join(map(str,row)) for row in vectors())+'\n'
    ET.indent(r);return r


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--netlist',type=Path);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if a.netlist:
        root=ET.parse(a.netlist).getroot(); audit(root); audit_supervisor_negatives(root)
    a.output.mkdir(parents=True,exist_ok=True)
    for n,m in [('reset-chain',None),('reset-fault','fault'),('reset-manual','manual'),('reset-ce','ce')]: ET.ElementTree(render(m)).write(a.output/f'{n}.dig',encoding='utf-8',xml_declaration=True)

if __name__=='__main__': main()
