"""Digital SRAM authorization: ideal settled phase/clock/reset inputs, no analog timing."""
import argparse
from pathlib import Path
import xml.etree.ElementTree as E

INPUTS='OP0 OP1 OP2 OP3 OP4 OP5 OP6 OP7 PH0_N PH1 PH4_N CLK_SRAM FRAME_CLK RUN_N REQ_SAMPLE_N ATX_QUAL ZERO ONE'.split()
OUTPUTS='WRITE_REQ WRITE_SAMPLED EXEC_ALLOW ATX_ADMIT TAG_PENDING PENDING PENDING_N STORE_OE_N RAM_OE_N RAM_WE_N'.split()
PINS={
 'U44':{1:'OP3',2:'OP1',3:'DST5_PRE',4:'GND',5:'DST5_PRE',6:'DST5_PRE',7:'WRITE_REQ',8:'GND',10:'GND',11:'GND',12:'GND',13:'GND',14:'OP0',15:'+5V',16:'+5V'},
 'U45':{1:'RUN_N',2:'WRITE_REQ',3:'CLK_SRAM',4:'+5V',5:'WRITE_SAMPLED',7:'GND',8:'PENDING_N',9:'PENDING',10:'+5V',11:'FRAME_CLK',12:'TAG_PENDING',13:'RUN_N',14:'+5V'},
 'U46':{1:'RUN_N',2:'WRITE_WINDOW_D',3:'CLK_SRAM',4:'+5V',6:'STORE_OE_N',7:'GND',8:'RAM_OE_N',10:'+5V',11:'CLK_SRAM',12:'READ_WINDOW_D',13:'RUN_N',14:'+5V'},
 'U47':{1:'RUN_N',2:'WE_WINDOW_D',3:'CLK_SRAM',4:'+5V',6:'RAM_WE_N',7:'GND',14:'+5V'},
 'U48':{1:'OP4',2:'OP2',3:'DST5_PRE',4:'PENDING',5:'PH1',6:'WE_WINDOW_D',7:'GND',14:'+5V'},
 'U49':{1:'PH0_N',2:'PH4_N',13:'PENDING',12:'WRITE_WINDOW_D',3:'PH0_N',4:'PH4_N',5:'PENDING_N',6:'READ_WINDOW_D',7:'GND',14:'+5V'},
 'U54':{1:'REQ_SAMPLE_N',2:'RUN_N',3:'EXEC_ALLOW',9:'WRITE_SAMPLED',10:'ATX_ADMIT',8:'TAG_PENDING',7:'GND',14:'+5V'},
 'U231':{4:'EXEC_ALLOW',5:'ATX_QUAL',6:'ATX_ADMIT',7:'GND',14:'+5V'},
 'U230':{9:'ATX_QUAL'}, 'U8':{5:'REQ_SAMPLE_N',9:'RUN_N'},
 'U40':{22:'RAM_OE_N',27:'RAM_WE_N'}, 'U42':{1:'STORE_OE_N'}}


def audit(root):
    comps={c.get('ref'):c.findtext('value') for c in root.findall('./components/comp')}
    if sum(r.startswith('U') for r in comps)!=63: raise ValueError('not 63 IC candidate')
    families={'U44':'ACT153','U45':'ACT74','U46':'ACT74','U47':'ACT74','U48':'ACT08','U49':'ACT11','U54':'ACT08','U231':'ACT08','U230':'ACT74','U8':'ACT74'}
    for r,f in families.items():
        if f not in comps.get(r,''): raise ValueError(f'model {r}')
    pins={}; names={}
    for net in root.findall('./nets/net'):
        full=net.get('name'); name=full.rsplit('/',1)[-1]
        for node in net.findall('node'):
            r,p=node.get('ref'),node.get('pin')
            if r not in PINS or not p.isdigit() or int(p) not in PINS[r]: continue
            p=int(p)
            if (r,p) in pins or names.setdefault(name,full)!=full: raise ValueError('duplicate/ambiguous net')
            pins[r,p]=name
    for r,ns in PINS.items():
        for p,n in ns.items():
            if pins.get((r,p))!=n: raise ValueError(f'{r}.{p}: {pins.get((r,p))} != {n}')
    print('PASS SRAM authorization pin contract')


def vectors():
    sampled=pending=store=read=we=0
    rows=[]; writes=0; admissions=0
    def row(op,ph,clk,frame,run,req,qual):
        nonlocal sampled,pending,store,read,we,writes,admissions
        wr=int((op>>2)&7==5 and op&3!=2)
        # Pre-edge values; clocks are never raised simultaneously.
        if not run: sampled=pending=store=read=we=0
        elif clk:
            sampled=wr
            store=int(ph in (1,2,3) and pending)
            read=int(ph in (1,2,3) and not pending)
            we=int(ph==1 and pending)
            writes+=we
        elif frame:
            pending=sampled & req & qual
            admissions+=pending
        assert not (store and read) and (not we or store)
        ex=run&req; admit=ex&qual; tag=sampled&admit
        inp=[(op>>i)&1 for i in range(8)]+[int(ph!=0),int(ph==1),int(ph!=4),clk,frame,run,req,qual,0,1]
        rows.append(inp+[wr,sampled,ex,admit,tag,pending,1-pending,1-store,1-read,1-we])
    def phase(op,ph,run,req,qual):
        for clk in (0,1,0): row(op,ph,clk,0,run,req,qual)
    def frame(op,run,req,qual):
        for f in (0,1,0): row(op,4,0,f,run,req,qual)
    for op in range(256):
        for req in (0,1):
            for qual in (0,1):
                row(op,0,0,0,0,req,qual)
                phase(op,4,1,req,qual); frame(op,1,req,qual)
                # Drop qualification/request after the tag: pending transaction must drain.
                for ph in (0,1,2,3,4): phase(0x16,ph,1,0,0)
                frame(0x16,1,0,0)
                # Subsequent forbidden STORE cannot be admitted even with permits restored.
                phase(0x16,1,1,1,1)
                row(op,0,0,0,0,0,0)
    assert admissions==writes==24,(admissions,writes)
    print(f'PASS oracle {len(rows)} rows, 1024 opcode/permit cases, {writes} admitted write windows')
    return rows


def render(mut=None):
    r=E.Element('circuit');E.SubElement(r,'version').text='1';E.SubElement(r,'attributes');es=E.SubElement(r,'visualElements');ws=E.SubElement(r,'wires')
    def el(k,x,y,attrs=()):
        e=E.SubElement(es,'visualElement');E.SubElement(e,'elementName').text=k;a=E.SubElement(e,'elementAttributes')
        for key,typ,v in attrs:
            t=E.SubElement(a,'entry');E.SubElement(t,'string').text=key;E.SubElement(t,typ).text=str(v)
        E.SubElement(e,'pos',x=str(x),y=str(y));return e
    def wire(x,y,xx,yy):
        w=E.SubElement(ws,'wire');E.SubElement(w,'p1',x=str(x),y=str(y));E.SubElement(w,'p2',x=str(xx),y=str(yy))
    def tap(n,x,y,xx,yy):
        el('Tunnel',x,y,[('NetName','string',n)]);wire(x,y,xx,yy)
    def mux(a,b,s,o,x,y):
        el('Multiplexer',x,y);tap(a,x-40,y,x,y);tap(b,x-40,y+40,x,y+40);tap(s,x+20,y+80,x+20,y+40);tap(o,x+80,y+20,x+40,y+20)
    def both(a,b,o,x,y): mux('ZERO',a,b,o,x,y)
    def ff(d,clk,q,nq,x,y):
        el('D_FF_AS',x,y);tap('ZERO',x-40,y,x,y);tap(d,x-40,y+20,x,y+20);tap(clk,x-40,y+40,x,y+40);tap('RESET',x-40,y+60,x,y+60)
        tap(q,x+100,y,x+60,y);tap(nq,x+100,y+20,x+60,y+20)
    for i,n in enumerate(INPUTS):
        y=100+i*40;el('In',100,y,[('Label','string',n)]);tap(n,180,y,100,y)
    mux('ONE','ZERO','RUN_N','RESET',360,100)
    both('OP4','OP2','DST5_PRE',600,100)
    mux('ONE','OP0','OP1','SOURCE_OK',840,100)
    both('SOURCE_OK' if mut!='source' else 'ONE','DST5_PRE','DST_OK',1080,100)
    mux('DST_OK','ZERO','OP3','WRITE_REQ',1320,100)
    ff('WRITE_REQ','CLK_SRAM','WRITE_SAMPLED','SAMPLED_N',360,300)
    both('REQ_SAMPLE_N','RUN_N','EXEC_ALLOW',600,300)
    both('EXEC_ALLOW','ATX_QUAL' if mut!='qual' else 'ONE','ATX_ADMIT',840,300)
    both('WRITE_SAMPLED','ATX_ADMIT','TAG_PENDING',1080,300)
    ff('TAG_PENDING','FRAME_CLK','PENDING','PENDING_N',1320,300)
    both('PH0_N','PH4_N','WINDOW',360,500)
    both('WINDOW','PENDING','WRITE_WINDOW_D',600,500)
    both('WINDOW','PENDING_N','READ_WINDOW_D',840,500)
    both('PENDING','PH1' if mut!='phase' else 'ONE','WE_WINDOW_D',1080,500)
    for i,(d,q,nq) in enumerate((('WRITE_WINDOW_D','STORE_ACTIVE','STORE_OE_N'),('READ_WINDOW_D','RAM_ACTIVE','RAM_OE_N'),('WE_WINDOW_D','WE_ACTIVE','RAM_WE_N'))): ff(d,'CLK_SRAM',q,nq,360+i*320,700)
    for i,n in enumerate(OUTPUTS):
        y=100+i*40;el('Out',1800,y,[('Label','string',n)]);tap(n,1760,y,1800,y)
    e=el('Testcase',360,900,[('Label','string','ISA1_SRAM_CONTROL')]);a=e.find('elementAttributes');t=E.SubElement(a,'entry');E.SubElement(t,'string').text='Testdata';td=E.SubElement(t,'testData');E.SubElement(td,'dataString').text='\n'+' '.join(INPUTS+OUTPUTS)+'\n'+'\n'.join(' '.join(map(str,row)) for row in vectors())+'\n'
    E.SubElement(r,'measurementOrdering');E.indent(r);return r


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--netlist',type=Path);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if a.netlist: audit(E.parse(a.netlist).getroot())
    a.output.mkdir(parents=True,exist_ok=True)
    for n,m in [('control',None),('control-source','source'),('control-qual','qual'),('control-phase','phase')]: E.ElementTree(render(m)).write(a.output/f'{n}.dig',encoding='utf-8',xml_declaration=True)

if __name__=='__main__': main()
