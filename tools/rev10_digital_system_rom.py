"""Replay the repository's original boot/demo ROM on the integrated 63-IC model.
No production firmware qualification: this is the legacy ROM, not the tagged
keyboard application. Keep all prior diagnostic and full-frame regressions.
"""
import argparse
from hashlib import sha256
from pathlib import Path
import xml.etree.ElementTree as E

CYCLES=2048
REGS=('OPB','ACC','OUT','MAR_L','MAR_H')
INPUTS='CLK_CAPTURE ZERO ONE CLK_SRAM CLK_31M25 POWER_GOOD_N ATX_PG_RAW RESET_REQ_N'.split()
KEYS=[f'KEY_{r}_{c}' for r in range(8) for c in range(8)]
WORDS=[('PC',16),('OP',8),('IMM',8),('BUS',8)]+[(n,8) for n in REGS]+[('RGB_BIT',6),('KSEL_Q',8),('IN',8)]
CONTROL='RUN_N H V VGA_HSYNC_N VGA_VSYNC_N VISIBLE_A WRITE_REQ WRITE_SAMPLED PENDING STORE_OE_N RAM_OE_N RAM_WE_N WRITE_ACTIVE READ_ACTIVE PC_LOAD_N STORE_Q DQ_PROBE'.split()
OUTPUTS=[f'{n}{i}' for n,w in WORDS for i in range(w)]+CONTROL
LOCATIONS=((3660,100),(4280,100))


def kind(e):return e.findtext('elementName')
def label(e):return e.findtext('./elementAttributes/entry/string[2]')
def point(e):return tuple(int(e.get(k)) for k in ('x','y'))
def rom_elements(root):
    return [next(e for e in root.findall('./visualElements/visualElement') if kind(e)=='ROM' and point(e.find('pos'))==loc) for loc in LOCATIONS]
def read_images(root):
    images=tuple(bytes(int(v,16) for v in e.find('./elementAttributes/entry/data').text.split(',')) for e in rom_elements(root))
    if any(len(a)!=65536 for a in images):raise ValueError('ROM size')
    return images


def setup(root,images,mutant):
    es=root.find('visualElements');ws=root.find('wires')
    tc,=[e for e in es if kind(e)=='Testcase']
    head,*old=tc.find('.//dataString').text.strip().splitlines();head=head.split();prefix=[]
    safe={'RUN_N','H','V','VGA_HSYNC_N','VGA_VSYNC_N','VISIBLE_A','WRITE_ACTIVE','READ_ACTIVE'}
    for line in old:
        d=dict(zip(head,line.split(),strict=True))
        prefix.append(' '.join([d[n] for n in INPUTS]+[d[n] if n in safe else 'X' for n in OUTPUTS]))
        if d['RUN_N']=='1':
            assert all(d[n]=='1' for n in ('PH0','FRAME_CLK','LOCAL_POR_N')) and (d['H'],d['V'],d['FLAGS'])==('0','0','0')
            break
    else:raise ValueError('cold start prefix missing')
    # Retain matrix cone, with ideal contacts open during this legacy demo.
    for n in KEYS:
        e,=[e for e in es if kind(e)=='In' and label(e)==n];x,y=point(e.find('pos'));other=(x+80,y);net='KBD_'+n
        t,=[t for t in es if kind(t)=='Tunnel' and label(t)==net and point(t.find('pos'))==other]
        w,=[w for w in ws if {point(p) for p in w}=={(x,y),other}]
        es.remove(e);es.remove(t);ws.remove(w)
        sinks=[t for t in es if kind(t)=='Tunnel' and label(t)==net]
        if not sinks:raise ValueError(f'missing key {n}')
        for t in sinks:t.find('./elementAttributes/entry/string[2]').text='ZERO'
    actual=[bytearray(a) for a in images]
    if mutant=='color':actual[1][0]^=1
    if mutant=='store':actual[1][3]^=1
    for e,im in zip(rom_elements(root),actual):e.find('./elementAttributes/entry/data').text=','.join(format(v,'x') for v in im)
    assert read_images(root)==tuple(actual)
    assert set(INPUTS)=={label(e) for e in es if kind(e)=='In'}
    assert set(OUTPUTS)<={label(e) for e in es if kind(e)=='Out'}
    return tc,prefix


def vectors(images,prefix):
    ops,imms=images;rows=list(prefix);regs=[None]*5;mem={};writes=[];reads=[];colors=set();jumps=0
    pc=ph=sampled=pending=store=read=we=0;frame=1;sq=None
    x=y=flags=0;release=False;stage=inp=0
    def addr():return None if regs[3] is None or regs[4] is None else (regs[4]&127)*256+regs[3]
    def word():
        op,imm=ops[pc],imms[pc]
        if op&3==0:return imm
        if op&3==2:return sq if store else mem.get(addr()) if read else None
        raise ValueError(f'unsupported source in legacy replay {pc:04x}: {op:02x}')
    def wr_req():return int((ops[pc]>>2)&7==5 and ops[pc]&3!=2)
    def load_n():return int((ops[pc]&0x18)!=0x18)
    def bits(v,n):return ['X']*n if v is None else [(v>>i)&1 for i in range(n)]
    def emit(s=0,c=0,m=0):
        nonlocal pc,ph,sampled,pending,store,read,we,frame,sq,x,y,flags,release,stage,inp,jumps
        op,imm=ops[pc],imms[pc]
        # Real ROM subset audited, not silently treated as a different ISA.
        if op not in (0,8,12,16,18,20,24):raise ValueError(f'unsupported opcode {op:02x}')
        if s:
            sampled=wr_req();store=int(ph in (1,2,3) and pending);read=int(ph in (1,2,3) and not pending);we=int(ph==1 and pending)
            if we:
                a=addr();assert a is not None and sq is not None
                mem[a]=sq;writes.append((a,sq))
            if ph==4:
                if not load_n():
                    assert regs[4] is not None;pc=regs[4]*256+imm;jumps+=1
                else:pc=(pc+1)&65535
        if c and ph==3:
            dst=(op>>2)&7
            if dst<5:
                value=word();assert value is not None,(pc,op,addr())
                if op&3==2:reads.append((addr(),value))
                regs[dst]=value
                if dst==2:colors.add(value)
        if m:
            ph=(ph+1)%5;frame=int(ph==0)
            if ph==4:
                sq=word();x+=1
                if x==199:x=0;y=(y+1)%525
            elif ph==0:
                pending=sampled;inp=stage if release else 0
            elif ph==1 and release:
                vs=1-((flags>>6)&1)
                stage=None if regs[4] is None else (vs<<7 if regs[4]&128 else 0)
            elif ph==2:
                flags=(int(163<=x<187)<<5)|(int(490<=y<492)<<6)|(int(x<159 and y<480)<<7)
            elif ph==3:release=True
        vis=(flags>>7)&1
        values=[pc,ops[pc],imms[pc],word(),*regs,regs[2] if vis else 0,0,inp]
        out=[b for v,(_,n) in zip(values,WORDS,strict=True) for b in bits(v,n)]
        dq=sq if store else mem.get(addr()) if read else None
        out += [1,x,y,1-((flags>>5)&1),1-((flags>>6)&1),vis,wr_req(),sampled,pending,1-store,1-read,1-we,we,read,load_n(),'X' if sq is None else sq,'Z' if not(store or read) else 'X' if dq is None else dq]
        rows.append(' '.join(map(str,[c,0,1,s,m,1,1,1]+out)))
    for _ in range(CYCLES):
        for _ in range(5):emit(s=1);emit(c=1);emit(m=1)
    assert writes==[(0,1),(0,2),(0,3),(0,4)],writes
    assert reads==[(0,1),(0,2),(0,3)],reads
    assert len(colors)==10 and jumps==7 and pc==0xe0f2
    print(f'PASS legacy ROM oracle {len(rows)} rows {CYCLES} instructions {len(writes)} writes {len(reads)} reads {len(colors)} OUT values {jumps} jumps PC={pc:04x}')
    return '\n'.join(rows)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--system',type=Path,required=True);p.add_argument('--real',type=Path,required=True);p.add_argument('--images',type=Path);p.add_argument('--output',type=Path,required=True);p.add_argument('--mutant',choices=('color','store'));a=p.parse_args()
    images=read_images(E.parse(a.real).getroot())
    if a.images:
        for n,im in zip(('op','imm'),images):
            raw=(a.images/f'rom_{n}.bin').read_bytes()
            assert len(raw)==131072 and raw[:65536]==im and raw[65536:]==b'\xff'*65536
    for n,im in zip(('op','imm'),images):print(n,'SHA256',sha256(im).hexdigest())
    root=E.parse(a.system).getroot();tc,prefix=setup(root,images,a.mutant)
    tc.find('./elementAttributes/entry/string[2]').text='ISA1_SYSTEM_ROM'
    tc.find('.//dataString').text='\n'+' '.join(INPUTS+OUTPUTS)+'\n'+vectors(images,prefix)+'\n'
    a.output.parent.mkdir(parents=True,exist_ok=True);E.ElementTree(root).write(a.output,encoding='utf-8',xml_declaration=True)

if __name__=='__main__':main()
