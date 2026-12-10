"""Local functional U40/U42/U51 path, external qualified control signals."""
import xml.etree.ElementTree as E
from pathlib import Path
from itertools import chain

INPUTS='ADDR BUS V_CLK STORE_OE_N RAM_CE_N RAM_OE_N RAM_WE_N U51_OE_N ZERO ONE'.split()
OUTPUTS='MEM_DATA STORE_Q WRITE_ACTIVE READ_ACTIVE DQ_PROBE'.split()

def addresses():
    return sorted(set(chain((0,1,0xff,0x100,0x7ffe,0x7fff), (1<<i for i in range(15)), ((i*73+17)&0x7fff for i in range(512)))))

def vectors(full=False):
    # No assertions about power-up contents, floating DQ, electrical settling.
    mem={}; q=0; rows=[]
    def step(addr,bus,clk,store,ce,oe,we,rx=0):
        nonlocal q
        if clk: q=bus
        wa=not ce and not we; ra=not ce and not oe and we
        assert not (ra and not store)
        if wa:
            assert not store
            mem[addr]=q
        data=q if not store else mem.get(addr) if ra else None
        rows.append([addr,bus,clk,store,ce,oe,we,rx,0,1,'Z' if rx else data,q,int(wa),int(ra),'Z' if store and not ra else data])
    tested=range(32768) if full else addresses()
    for i,a in enumerate(tested):
        v=(a^(a>>8)^0xa5)&255 if full else (i*37+13)&255
        step(a,v,0,1,0,1,1);step(a,v,1,1,0,1,1);step(a,v^255,0,0,0,1,1)
        step(a,v^255,0,0,0,1,0);step(a,v^255,0,0,0,1,1);step(a,v^255,0,1,0,1,1)
    for i,a in enumerate(reversed(tested)):
        step(a,i&255,0,1,0,0,1);step(a,i&255,0,1,0,1,1)
    # CE high must block write even when WE low. Test each selected cell.
    for a in addresses():
        old=mem[a];v=old^255
        step(a,v,0,1,1,1,1);step(a,v,1,1,1,1,1);step(a,v,0,0,1,1,1)
        step(a,v,0,0,1,1,0);step(a,v,0,0,1,1,1);step(a,v,0,1,1,1,1);step(a,v,0,1,0,0,1);step(a,v,0,1,0,1,1)
        assert mem[a]==old
    for a in (0,0x7fff):
        step(a,0x5a,0,1,0,1,1,1);step(a,0x5a,1,1,0,1,1,1)
        step(a,0xa5,0,0,0,1,1,1);step(a,0xa5,0,0,0,1,1,0)
        step(a,0xa5,0,1,0,1,1,0);step(a,0xa5,0,1,0,0,1,1)
        step(a,0xa5,0,1,0,0,1,0);step(a,0xa5,0,1,0,1,1,0)
    return rows

def render(mut=None,full=False):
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
    def out(n,x,y,b=1):
        el('Out',x,y,[('Label','string',n),('Bits','int',b)]);tap(n,x-40,y,x,y)
    def mux(a,b,s,o,x,y):
        el('Multiplexer',x,y);tap(a,x-40,y,x,y);tap(b,x-40,y+40,x,y+40);tap(s,x+20,y+80,x+20,y+40);tap(o,x+80,y+20,x+40,y+20)
    for i,n in enumerate(INPUTS):
        y=100+i*60;el('In',100,y,[('Label','string',n),('Bits','int',15 if n=='ADDR' else 8 if n=='BUS' else 1)]);tap(n,180,y,100,y)
    # Control gate equivalent to asynchronous SRAM CE/OE/WE truth table.
    mux('ONE','ZERO','RAM_WE_N','WE_ACTIVE',360,100)
    mux('WE_ACTIVE','ZERO','ZERO' if mut=='ce' else 'RAM_CE_N','WRITE_ACTIVE',600,100)
    mux('ONE','ZERO','RAM_OE_N','OE_ACTIVE',360,240)
    mux('ZERO','OE_ACTIVE','RAM_WE_N','READ_WE',600,240)
    mux('READ_WE','ZERO','RAM_CE_N','READ_ACTIVE',840,240)
    out('WRITE_ACTIVE',820,120);out('READ_ACTIVE',1080,260)
    el('D_FF',360,460,[('Bits','int',8)]);tap('BUS',320,460,360,460);tap('ZERO' if mut=='clock' else 'V_CLK',320,480,360,480);tap('STORE_Q',460,460,420,460);out('STORE_Q',580,420,8)
    el('DriverInvSel',600,460,[('Bits','int',8)]);tap('STORE_Q',540,460,580,460);tap('STORE_OE_N',600,400,600,440);tap('DQ',680,460,620,460)
    el('RAMAsync',360,700,[('AddrBits','int',15),('Bits','int',8)]);tap('ADDR',320,700,360,700);tap('DQ',320,720,360,720);tap('WRITE_ACTIVE',320,740,360,740);tap('RAM_Q',460,720,420,720)
    el('Driver',600,720,[('Bits','int',8),('flipSelPos','boolean','true')]);tap('RAM_Q',540,720,580,720);tap('ONE' if mut=='overlap' else 'READ_ACTIVE',600,780,600,740);tap('DQ',680,720,620,720)
    el('DriverInvSel',1040,600,[('Bits','int',8)]);tap('DQ',980,600,1020,600);tap('ZERO' if mut=='rx' else 'U51_OE_N',1040,540,1040,580);tap('RECEIVER_Q',1120,600,1060,600);out('RECEIVER_Q',1220,600,8)
    # Name the actual external output MEM_DATA, preserving the separate DQ probe.
    es[-2].find('./elementAttributes/entry/string[2]').text='MEM_DATA'
    el('Out',860,660,[('Label','string','DQ_PROBE'),('Bits','int',8)]);tap('DQ',820,660,860,660)
    e=el('Testcase',360,900,[('Label','string','ISA1_SRAM_PATH')]);a=e.find('elementAttributes');t=E.SubElement(a,'entry');E.SubElement(t,'string').text='Testdata';td=E.SubElement(t,'testData');E.SubElement(td,'dataString').text='\n'+' '.join(INPUTS+OUTPUTS)+'\n'+'\n'.join(' '.join('X' if v is None else str(v) for v in row) for row in vectors(full))+'\n'
    E.SubElement(r,'measurementOrdering');E.indent(r);return r
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--full',action='store_true');a=p.parse_args()
    out=Path('sram-local');out.mkdir(exist_ok=True)
    if a.full:
        E.ElementTree(render(full=True)).write(out/'sram-full.dig',encoding='utf-8',xml_declaration=True)
        print(32768,'addresses',len(vectors(True)),'rows')
        raise SystemExit(0)
    for n,m in [('sram',None),('sram-ce','ce'),('sram-clock','clock'),('sram-overlap','overlap'),('sram-rx','rx')]:E.ElementTree(render(m)).write(out/f'{n}.dig',encoding='utf-8',xml_declaration=True)
    print(len(addresses()),'addresses',len(vectors()),'rows')
