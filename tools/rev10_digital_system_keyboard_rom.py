"""Replay the exact retimed event-filter ROM on the integrated Digital system.
Ideal contacts/clocks; legacy software color schedule is NOT raster phase lock.
"""
import argparse
from hashlib import sha256
from pathlib import Path
import xml.etree.ElementTree as E
import rev10_digital_system_rom as base

BOOT=1621
CHUNK=597
HASHES=('ecce139cf932ef1abbf46f7accf86ba210234f56c6a5fff6cfa95e481435f174',
        '9e1e8e937e403d645aaef00f8953911be239ec10a38161aa911deae6c89b8083')
WORDS=[('PC',16),('OP',8),('IMM',8),('BUS',8)]+[(n,8) for n in base.REGS]+[('KSEL_Q',8),('IN',8)]
CONTROL=base.CONTROL
RGB=[f'RGB_BIT{i}' for i in range(6)]
OUTPUTS=['WORD_'+n for n,_ in WORDS]+RGB+CONTROL
INPUTS=base.INPUTS


def setup(root,images,panel,mutant):
    es=root.find('visualElements');ws=root.find('wires')
    tc,=[e for e in es if base.kind(e)=='Testcase']
    head,*old=tc.find('.//dataString').text.strip().splitlines();head=head.split();prefix=[]
    safe={'RUN_N','H','V','VGA_HSYNC_N','VGA_VSYNC_N','VISIBLE_A','WRITE_ACTIVE','READ_ACTIVE'}
    for line in old:
        d=dict(zip(head,line.split(),strict=True))
        prefix.append(' '.join([d[n] for n in INPUTS]+[d[n] if n in safe else 'X' for n in OUTPUTS]))
        if d['RUN_N']=='1':
            assert all(d[n]=='1' for n in ('PH0','FRAME_CLK','LOCAL_POR_N')) and (d['H'],d['V'],d['FLAGS'])==('0','0','0')
            break
    else:raise ValueError('cold start prefix missing')
    for n in base.KEYS:
        r,c=map(int,n.split('_')[1:]);e,=[e for e in es if base.kind(e)=='In' and base.label(e)==n]
        x,y=base.point(e.find('pos'));other=(x+80,y);net='KBD_'+n
        t,=[t for t in es if base.kind(t)=='Tunnel' and base.label(t)==net and base.point(t.find('pos'))==other]
        w,=[w for w in ws if {base.point(p) for p in w}=={(x,y),other}]
        es.remove(e);es.remove(t);ws.remove(w)
        sinks=[t for t in es if base.kind(t)=='Tunnel' and base.label(t)==net]
        assert sinks
        pressed=(panel[r]>>c)&1
        if mutant=='key' and (r,c)==(2,1):pressed=0
        for t in sinks:t.find('./elementAttributes/entry/string[2]').text='ONE' if pressed else 'ZERO'
    actual=[bytearray(a) for a in images]
    if mutant=='mask':
        for i,o in enumerate(actual[0]):
            if o==0x60 and actual[1][i]==4:actual[1][i]=8
    for e,im in zip(base.rom_elements(root),actual):e.find('./elementAttributes/entry/data').text=','.join(format(v,'x') for v in im)
    assert base.read_images(root)==tuple(actual)
    # Add observation-only packed word probes, avoiding enormous bitwise traces.
    def el(kind,x,y,attrs):
        e=E.SubElement(es,'visualElement');E.SubElement(e,'elementName').text=kind;a=E.SubElement(e,'elementAttributes')
        for key,typ,val in attrs:
            t=E.SubElement(a,'entry');E.SubElement(t,'string').text=key;E.SubElement(t,typ).text=str(val)
        E.SubElement(e,'pos',x=str(x),y=str(y));return e
    def wire(x,y,xx,yy):
        w=E.SubElement(ws,'wire');E.SubElement(w,'p1',x=str(x),y=str(y));E.SubElement(w,'p2',x=str(xx),y=str(yy))
    # OUT6/7 are observed on their existing U32 Q wires, not on the DAC.
    for i in (6,7):
        y=100+i*100
        assert sum({base.point(p) for p in w}=={(2020,y),(2060,y)} for w in ws)==1
        el('Tunnel',2020,y-40,[('NetName','string',f'OUT{i}')]);wire(2020,y-40,2020,y)
    nets={base.label(e) for e in es if base.kind(e)=='Tunnel'};x=max(base.point(e.find('pos'))[0] for e in es)+600
    for j,(n,width) in enumerate(WORDS):
        y=100+400*j
        el('Splitter',x,y,[('Input Splitting','string',f'1*{width}'),('Output Splitting','string',str(width))])
        for i in range(width):
            net=('KBD_' if n=='KSEL_Q' else '')+f'{n}{i}';assert net in nets,net
            el('Tunnel',x-40,y+i*20,[('NetName','string',net)]);wire(x-40,y+i*20,x,y+i*20)
        el('Out',x+80,y,[('Label','string','WORD_'+n),('Bits','int',width)]);wire(x+20,y,x+80,y)
    assert set(INPUTS)=={base.label(e) for e in es if base.kind(e)=='In'}
    assert set(OUTPUTS)<={base.label(e) for e in es if base.kind(e)=='Out'}
    return tc,prefix


def vectors(images,prefix,panel,chunks):
    ops,imms=images;rows=list(prefix);regs=[None]*5;mem={};writes=[];reads=[];selections=[]
    pc=ph=sampled=pending=store=read=we=0;sq=None
    x=y=flags=ksel=stage=inp=0;release=False;cycle=0;events=0
    history=[[0]*4 for _ in range(8)];stable=[0]*8;changes=[0]*8;blocked=False
    def addr():return None if regs[3] is None or regs[4] is None else (regs[4]&127)*256+regs[3]
    def raw():
        v=0
        for r,p in enumerate(panel):
            if ksel&(1<<r):v|=p
        return v
    def word():
        op,imm=ops[pc],imms[pc];src=op&3
        if src==0:return imm
        if src==1:
            b,a=regs[:2]
            return None if a is None or b is None else (~(a&b)&255 if op&32 else (a+b)&255)
        if src==2:return sq if store else mem.get(addr()) if read else None
        return inp
    def wr_req():return int((ops[pc]>>2)&7==5 and ops[pc]&3!=2)
    def load_n():
        op=ops[pc]
        if (op&0x18)!=0x18:return 1
        if not op&4:return 0
        return None if regs[1] is None else int(not(regs[1]&128))
    def val(v):return 'X' if v is None else v
    def emit(s=0,c=0,m=0):
        nonlocal pc,ph,sampled,pending,store,read,we,sq,x,y,flags,release,stage,inp,ksel
        op,imm=ops[pc],imms[pc]
        if op>=64 and op!=0x60:raise ValueError(f'invalid tag {op:02x}')
        if s:
            sampled=wr_req();store=int(ph in (1,2,3) and pending);read=int(ph in (1,2,3) and not pending);we=int(ph==1 and pending)
            if we:
                a=addr();assert a is not None and sq is not None
                # Independent allowed-address contract from the RTL testbench.
                if cycle<BOOT:
                    allowed=1<=a<=72 or 0x80<=a<=0xaf or a in (0xc1,0xc6,0xc7) or 0xd0<=a<=0xd7 or 0x100<=a<=0x1ff or 0x200<=a<=0x210 or 0x220<=a<=0x230 or 0x240<=a<=0x290 or 0x2a0<=a<=0x2bf
                else:
                    r=((cycle-BOOT)//CHUNK)%18
                    allowed=a in (0,0xc0,0xc1) or (r<8 and (0x80+4*r<=a<=0x83+4*r or a in (0xa0+r,0xa8+r,0xd0+r) or 0xb8<=a<=0xbe or 0xc2<=a<=0xc8))
                assert allowed,(cycle,pc,a)
                mem[a]=sq;writes.append((a,sq))
            if ph==4:
                ln=load_n();assert ln is not None
                if not ln:assert regs[4] is not None;pc=regs[4]*256+imm
                else:pc=(pc+1)&65535
        if c and ph==3:
            if op==0x60:
                assert imm in (0,1,2,4,8,16,32,64,128)
                if imm:
                    assert ksel==0;selections.append((cycle,imm))
                ksel=imm
            else:
                dst=(op>>2)&7
                if dst<5:
                    v=word();assert v is not None,(cycle,pc,op,addr())
                    if op&3==2:reads.append((addr(),v))
                    regs[dst]=v
        if m:
            ph=(ph+1)%5
            if ph==4:
                sq=word();x+=1
                if x==199:x=0;y=(y+1)%525
            elif ph==0:pending=sampled;inp=stage if release else 0
            elif ph==1 and release:
                vs=1-((flags>>6)&1);v=raw()
                stage=None if regs[4] is None else (v&127)|((vs if regs[4]&128 else v>>7)<<7)
            elif ph==2:flags=(int(163<=x<187)<<5)|(int(490<=y<492)<<6)|(int(x<159 and y<480)<<7)
            elif ph==3:release=True
        vis=(flags>>7)&1
        out=[val(v) for v in (pc,ops[pc],imms[pc],word(),*regs,ksel,inp)]
        rgb=regs[2] if vis else 0
        out += ['X' if rgb is None else (rgb>>i)&1 for i in range(6)]
        dq=sq if store else mem.get(addr()) if read else None
        out += [1,x,y,1-((flags>>5)&1),1-((flags>>6)&1),vis,wr_req(),sampled,pending,1-store,1-read,1-we,we,read,val(load_n()),val(sq),'Z' if not(store or read) else val(dq)]
        rows.append(' '.join(map(str,[c,0,1,s,m,1,1,1]+out)))
    for cycle in range(BOOT+chunks*CHUNK):
        for _ in range(5):emit(s=1);emit(c=1);emit(m=1)
        end=cycle+1
        if end==BOOT:
            assert pc==0x100 and ksel==0 and mem[0xc1]==1
            assert all(mem[a]==0 for a in [*range(0x80,0xb0),0xc6,0xc7,*range(0xd0,0xd8)])
            assert regs[2]==0xc0
        if end<=BOOT:continue
        chunk,slot=divmod(end-BOOT-1,CHUNK)
        # Independent legacy software OUT schedule, all selected chunks visible.
        px=slot%199
        expected=0xc0|(3,12,48,15,51,60,63,21)[px//20] if px<159 else (0x80 if 163<=px<187 else 0xc0)
        assert regs[2]==expected,(chunk,slot,regs[2],expected)
        if slot!=CHUNK-1:continue
        r=chunk%18
        if r<8:
            h=history[r];history[r]=[panel[r],*h[:3]];old=stable[r];a,b,c,d=history[r]
            stable[r]=(old&(a|b|c|d))|(a&b&c&d);changes[r]=old^stable[r]
        assert pc==((chunk+1)%175+1)*256 and ksel==0 and mem[0]==(chunk+1)%175+1 and mem[0xc1]==(chunk+1)%18+1
        assert all(mem[0x80+4*r+i]==v for r,h in enumerate(history) for i,v in enumerate(h))
        assert all(mem[0xa0+r]==stable[r] and mem[0xa8+r]==changes[r] for r in range(8))
        if r==0:assert mem[0xc6]==0
        if r==7:
            raw_count=sum(h[0].bit_count() for h in history);stable_count=sum(v.bit_count() for v in stable)
            overlap=raw_count>1 or stable_count>1;permit=not overlap and not blocked
            expected_mail=[history[r][0]&stable[r]&changes[r] for r in range(8)]
            blocked=overlap or (blocked and (any(v for h in history for v in h) or any(stable)))
            assert mem[0xc7]==(8 if blocked else 0) and mem[0xc6]==(255 if permit else 0)
            assert all(mem[0xd0+r]==v for r,v in enumerate(expected_mail))
            events+=int(permit and any(expected_mail))
    expected_sel=[(BOOT+k*CHUNK+15,1<<(k%18)) for k in range(chunks) if k%18<8]
    assert selections==expected_sel,(selections[:8],expected_sel[:8])
    assert events==(1 if chunks==62 and sum(v.bit_count() for v in panel)==1 else 0)
    print(f'PASS tagged ROM oracle {len(rows)} rows {BOOT+chunks*CHUNK} instructions {len(writes)} writes {len(reads)} reads {len(selections)} selections {events} accepted presses; raster {x},{y}')
    return '\n'.join(rows)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--system',type=Path,required=True);p.add_argument('--images',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--chunks',type=int,choices=(8,62),default=62);p.add_argument('--overlap',action='store_true');p.add_argument('--mutant',choices=('key','mask'));a=p.parse_args()
    full=tuple((a.images/f'retimed-{n}.bin').read_bytes() for n in ('op','imm'))
    assert tuple(sha256(v).hexdigest() for v in full)==HASHES
    assert all(len(v)==131072 and v[65536:]==b'\xff'*65536 for v in full)
    assert int((a.images/'timed_boot_cycles.hex').read_text(),16)==BOOT
    images=tuple(v[:65536] for v in full)
    panel=(0,0,2,0,0,0,0,0x10 if a.overlap else 0)
    root=E.parse(a.system).getroot();tc,prefix=setup(root,images,panel,a.mutant)
    tc.find('./elementAttributes/entry/string[2]').text='ISA1_SYSTEM_KEYBOARD_ROM'
    tc.find('.//dataString').text='\n'+' '.join(INPUTS+OUTPUTS)+'\n'+vectors(images,prefix,panel,a.chunks)+'\n'
    a.output.parent.mkdir(parents=True,exist_ok=True);E.ElementTree(root).write(a.output,encoding='utf-8',xml_declaration=True)

if __name__=='__main__':main()
