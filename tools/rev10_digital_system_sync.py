"""Cold boot the exact synchronized firmware in the integrated Digital model.
Compact probes; ideal clocks/contacts, not physical timing qualification.
"""
import argparse
from hashlib import sha256
from io import StringIO
from pathlib import Path
import xml.etree.ElementTree as E

FRAME=199*525
BOOT=2*FRAME
HASHES=('3c1226a6a79e40cf145c44e766bfa7bb56e1eca246eab35d661245062a086287',
        'f831c1c9e521f71837da8bfff51c8df0f170749e2f5e112db0032275fb33fcd1')
INPUTS='CLK_CAPTURE ZERO ONE CLK_SRAM CLK_31M25 POWER_GOOD_N ATX_PG_RAW RESET_REQ_N'.split()
OUTPUTS='RUN_N H V VGA_VSYNC_N VISIBLE_A IN7 WRITE_ACTIVE SYNC_PC SYNC_OUT'.split()+[f'RGB_BIT{i}' for i in range(6)]


def kind(e):return e.findtext('elementName')
def label(e):return e.findtext('./elementAttributes/entry/string[2]')
def point(e):return tuple(int(e.get(k)) for k in ('x','y'))


def setup(root,images,mutant):
    es=root.find('visualElements');ws=root.find('wires')
    tc,=[e for e in es if kind(e)=='Testcase']
    head,*old=tc.find('.//dataString').text.strip().splitlines();head=head.split();prefix=[]
    safe={'RUN_N','H','V','VGA_VSYNC_N','VISIBLE_A','WRITE_ACTIVE'}
    for line in old:
        d=dict(zip(head,line.split(),strict=True))
        prefix.append(' '.join([d[n] for n in INPUTS]+[d[n] if n in safe else 'X' for n in OUTPUTS]))
        if d['RUN_N']=='1':
            assert all(d[n]=='1' for n in ('PH0','FRAME_CLK','LOCAL_POR_N')) and (d['H'],d['V'],d['FLAGS'])==('0','0','0')
            break
    else:raise ValueError('cold start prefix missing')
    # Keep the physical matrix with every ideal contact open.
    for r in range(8):
        for c in range(8):
            n=f'KEY_{r}_{c}';net='KBD_'+n
            e,=[e for e in es if kind(e)=='In' and label(e)==n]
            x,y=point(e.find('pos'));other=(x+80,y)
            t,=[t for t in es if kind(t)=='Tunnel' and label(t)==net and point(t.find('pos'))==other]
            w,=[w for w in ws if {point(p) for p in w}=={(x,y),other}]
            es.remove(e);es.remove(t);ws.remove(w)
            sinks=[t for t in es if kind(t)=='Tunnel' and label(t)==net];assert sinks
            for t in sinks:t.find('./elementAttributes/entry/string[2]').text='ZERO'
    actual=list(map(bytearray,images))
    if mutant=='bypass':actual[1][0x735:0x737]=bytes((1,0))
    if mutant=='sync-low':
        t,=[e for e in es if kind(e)=='Tunnel' and label(e)=='VGA_VSYNC_N' and point(e.find('pos'))[0]>20000]
        t.find('./elementAttributes/entry/string[2]').text='ZERO'
    for im,loc in zip(actual,((3660,100),(4280,100))):
        e,=[e for e in es if kind(e)=='ROM' and point(e.find('pos'))==loc]
        data=e.find('./elementAttributes/entry/data');assert len(data.text.split(','))==65536
        data.text=','.join(format(v,'x') for v in im)
        assert bytes(int(v,16) for v in data.text.split(','))==im
    def el(k,x,y,attrs):
        e=E.SubElement(es,'visualElement');E.SubElement(e,'elementName').text=k;a=E.SubElement(e,'elementAttributes')
        for key,typ,val in attrs:
            t=E.SubElement(a,'entry');E.SubElement(t,'string').text=key;E.SubElement(t,typ).text=str(val)
        E.SubElement(e,'pos',x=str(x),y=str(y))
    def wire(x,y,xx,yy):
        w=E.SubElement(ws,'wire');E.SubElement(w,'p1',x=str(x),y=str(y));E.SubElement(w,'p2',x=str(xx),y=str(yy))
    for i in (6,7):
        y=100+i*100
        assert sum({point(p) for p in w}=={(2020,y),(2060,y)} for w in ws)==1
        el('Tunnel',2020,y-40,[('NetName','string',f'OUT{i}')]);wire(2020,y-40,2020,y)
    nets={label(e) for e in es if kind(e)=='Tunnel'};x=max(point(e.find('pos'))[0] for e in es)+600
    for j,(name,net,width) in enumerate((('PC','PC',16),('OUT','OUT',8))):
        y=100+400*j
        el('Splitter',x,y,[('Input Splitting','string',f'1*{width}'),('Output Splitting','string',str(width))])
        for i in range(width):
            n=f'{net}{i}';assert n in nets,n
            el('Tunnel',x-40,y+i*20,[('NetName','string',n)]);wire(x-40,y+i*20,x,y+i*20)
        el('Out',x+80,y,[('Label','string','SYNC_'+name),('Bits','int',width)]);wire(x+20,y,x+80,y)
    assert set(INPUTS)=={label(e) for e in es if kind(e)=='In'}
    assert set(OUTPUTS)<={label(e) for e in es if kind(e)=='Out'}
    return tc,prefix


def vectors(images,prefix,short):
    ops,imms=images;regs=[None]*5;mem={};pc=ph=sampled=pending=store=read=we=0;sq=None
    x=y=flags=stage=inp=0;release=False;writes=0;first=False;seen=set();entry=None
    buf=StringIO();buf.write('\n'+' '.join(INPUTS+OUTPUTS)+'\n'+'\n'.join(prefix)+'\n')
    def addr():return None if regs[3] is None or regs[4] is None else (regs[4]&127)*256+regs[3]
    def word():
        o,v=ops[pc],imms[pc];src=o&3
        if src==0:return v
        if src==1:
            b,a=regs[:2]
            return None if a is None or b is None else (~(a&b)&255 if o&32 else (a+b)&255)
        if src==2:return sq if store else mem.get(addr()) if read else None
        return inp
    def emit(s=0,c=0,m=0):
        nonlocal pc,ph,sampled,pending,store,read,we,sq,x,y,flags,release,stage,inp,writes,first
        op,imm=ops[pc],imms[pc];assert op<64 or op==0x60
        if s:
            sampled=int((op>>2)&7==5 and op&3!=2)
            store=int(ph in (1,2,3) and pending);read=int(ph in (1,2,3) and not pending);we=int(ph==1 and pending)
            if we:
                a=addr();assert a is not None and sq is not None
                assert cycle<1621 or cycle>=BOOT,(cycle,pc)
                mem[a]=sq;writes+=1
            if ph==4:
                jump=(op&0x18)==0x18 and (not op&4 or regs[1]&128)
                pc=(regs[4]*256+imm) if jump else (pc+1)&65535
        if c and ph==3 and op!=0x60:
            dst=(op>>2)&7
            if dst<5:
                v=word();assert v is not None,(cycle,pc,op,addr());regs[dst]=v
            if cycle>=1621 and cycle<BOOT and op&3==3:
                seen.add(inp>>7)
            if cycle==BOOT:
                assert pc==0x100 and dst==2 and regs[2]==0xc3 and (x,y)==(0,0) and flags&128
                first=True
        if m:
            ph=(ph+1)%5
            if ph==4:
                sq=word();x+=1
                if x==199:x=0;y=(y+1)%525
            elif ph==0:pending=sampled;inp=stage if release else 0
            elif ph==1 and release:stage=None if regs[4] is None else ((1-((flags>>6)&1))<<7 if regs[4]&128 else 0)
            elif ph==2:flags=(int(163<=x<187)<<5)|(int(490<=y<492)<<6)|(int(x<159 and y<480)<<7)
            elif ph==3:release=True
        vis=(flags>>7)&1;out=regs[2];rgb=(out&63 if out is not None else None) if vis else 0
        vals=(c,0,1,s,m,1,1,1,1,x,y,1-((flags>>6)&1),vis,None if inp is None else inp>>7,we,pc,out,*[None if rgb is None else (rgb>>i)&1 for i in range(6)])
        buf.write(' '.join('X' if v is None else str(v) for v in vals)+'\n')
    count=1635 if short else BOOT+199
    for cycle in range(count):
        if pc==0x100 and entry is None:
            entry=cycle
            assert cycle==BOOT and (x,y)==(0,0) and writes==534 and regs[:2]==[0,0] and regs[4]==1
            assert mem[0xc1]==1 and all(mem[a]==0 for a in (*range(0x80,0xb0),0xc6,0xc7,*range(0xd0,0xd8)))
        for _ in range(5):emit(s=1);emit(c=1);emit(m=1)
    if not short:assert entry==BOOT and first and seen=={0,1} and (x,y)==(0,1)
    else:assert entry is None and writes==534
    print(f'PASS sync Digital oracle {len(prefix)+15*count} rows {count} instructions; entry {entry}; first OUT {first}; sync levels {sorted(seen)}')
    return buf.getvalue()


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--system',type=Path,required=True);p.add_argument('--images',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--mutant',choices=('bypass','sync-low'));a=p.parse_args()
    full=tuple((a.images/f'sync-{n}.bin').read_bytes() for n in ('op','imm'))
    assert tuple(sha256(v).hexdigest() for v in full)==HASHES
    assert all(len(v)==131072 and v[65536:]==b'\xff'*65536 for v in full)
    images=tuple(v[:65536] for v in full)
    root=E.parse(a.system).getroot();tc,prefix=setup(root,images,a.mutant)
    tc.find('./elementAttributes/entry/string[2]').text='ISA1_SYSTEM_SYNC_ROM'
    tc.find('.//dataString').text=vectors(images,prefix,a.mutant is not None)
    a.output.parent.mkdir(parents=True,exist_ok=True);E.ElementTree(root).write(a.output,encoding='utf-8',xml_declaration=True)

if __name__=='__main__':main()
