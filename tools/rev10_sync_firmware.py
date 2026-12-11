"""Add native VSYNC acquisition to the exact retimed event firmware.
Instruction-level candidate, not physical timing or Digital integration signoff.
"""
import argparse
from hashlib import sha256
from pathlib import Path

FRAME=199*525
FALL=490*199
WIDTH=398
BOOT=1621
HASHES=('ecce139cf932ef1abbf46f7accf86ba210234f56c6a5fff6cfa95e481435f174',
        '9e1e8e937e403d645aaef00f8953911be239ec10a38161aa911deae6c89b8083')
ENTRY=0x800c
FRESH=ENTRY+6
HOOK=0x735


def patch(images,mutant=None):
    assert tuple(sha256(v).hexdigest() for v in images)==HASHES
    op,imm=map(bytearray,images)
    p={}
    def put(a,o,v=0):
        assert a not in p and 0<=a<65536
        assert (op[a],imm[a])==(0,255),(hex(a),op[a],imm[a])
        p[a]=(o,v)
    # Same low/high/fresh-low acquisition and 397-cycle parity probe
    # as simulation/video/test_vga_sync_input.py, relocated into free tails.
    for i,(o,v) in enumerate(((7,0),(0x1c,0x0c),(0,255),(7,0),(0x25,0),(0x1c,0x0f),(7,0),(0x1c,0x12))):
        put(ENTRY+i,o,v)
    a=FRESH+2;elapsed=2
    while elapsed<397:
        if a==0x80fe:
            put(a,16,0x81);put(a+1,24,0x0c);a=0x810c;elapsed+=2
        else:
            put(a,0,0);a+=1;elapsed+=1
    assert a==0x81ab
    put(a,7);put(a+1,0x1c,(a+3 if mutant!='parity' else a+2)&255);put(a+2,0)
    put(a+3,16,0x82);put(a+4,24,0x0c)
    # At this point both sample residues reach 0x820c at FALL+404
    # for the selected two-tick receiver latency. Wait 6561 instructions.
    a=0x820c;put(a,0,1);a+=1
    for n in [128]*25+[65]:
        put(a,4,256-n);put(a+1,5);put(a+2,0x1c,(a+1)&255);a+=3
    for o,v in ((4,0),(0,0),(16,1),(24,0)):
        put(a,o,v);a+=1
    assert a<=0x8300
    assert (op[HOOK],imm[HOOK],op[HOOK+1],imm[HOOK+1])==(16,1,24,0)
    imm[HOOK]=ENTRY>>8;imm[HOOK+1]=ENTRY&255
    for a,(o,v) in p.items():op[a]=o;imm[a]=v
    assert sum((a,b)!=(c,d) for a,b,c,d in zip(op,imm,*images))==sum(v!=(images[0][a],images[1][a]) for a,v in p.items())+2
    return bytes(op),bytes(imm)


def next_level(t,stride,level,fall,width):
    phase=(t-fall)%FRAME
    if int(phase>=width)==level:return t
    edge=t+(width-phase if level else FRAME-phase)
    return t+(edge-t+stride-1)//stride*stride


def oracle(initial,fall_latency=2,rise_latency=2):
    fall=(FALL-initial+fall_latency)%FRAME;width=WIDTH+rise_latency-fall_latency
    low=next_level(0,2,0,fall,width)
    high=next_level(low+3,3,1,fall,width)
    fresh=next_level(high+3,2,0,fall,width)
    residue=(fresh-fall)%FRAME
    probe=int((fresh+397-fall)%FRAME>=width)
    # fresh+397: probe; +398: branch; +399 or +400: page load;
    # +401 or +402: delay entry; 6561 delay instructions to marker.
    return (initial+fresh+401+(not probe)+6561)%FRAME,residue


def execute(images,initial,full_boot=True,latency=2,width=WIDTH):
    op,imm=images;pc=0 if full_boot else ENTRY
    regs=[0,0,0,0,0 if full_boot else ENTRY>>8];ram={};writes=0
    t=0;entered=False;seen=[]
    while t<3*FRAME:
        if pc==0x100:
            assert entered and regs[0]==regs[1]==0 and regs[4]==1
            return t,(initial+t)%FRAME,ram,writes,seen
        if pc==ENTRY:entered=True
        o,v=op[pc],imm[pc];src=o&3;dst=(o>>2)&7
        b,a,_,ml,mh=regs;addr=((mh&127)<<8)|ml
        if src==0:data=v
        elif src==1:data=~(a&b)&255 if o&32 else (a+b)&255
        elif src==2:data=ram[addr]
        else:
            assert mh&128 and entered
            data=128*int((initial+t-FALL-latency)%FRAME>=width)
        nxt=(pc+1)&65535
        if o==0x60:raise AssertionError('unexpected KSEL in boot')
        if dst<5:regs[dst]=data
        elif dst==5:
            assert not entered and src!=2
            ram[addr]=data;writes+=1
        elif dst in (6,7):
            if not o&4 or a&128:nxt=(mh<<8)|v
        if pc==FRESH and not data&128:seen.append((initial+t-FALL-latency)%FRAME)
        pc=nxt;t+=1
    raise AssertionError('sync acquisition timeout')


def validate(images):
    patched=patch(images);bad=patch(images,'parity')
    residues=set();maximum=0
    for initial in range(FRAME):
        position,residue=oracle(initial);assert position==0,(initial,position)
        residues.add(residue)
    assert residues=={0,1}
    starts={0,1,FRAME-1,*((FALL+d)%FRAME for d in (-20,-19,-1,0,1,397,398,399))}
    for initial in sorted(starts):
        t,pos,ram,writes,seen=execute(patched,initial)
        assert pos==0 and len(seen)==1 and seen[0] in residues,(initial,pos,seen)
        assert writes==534 and ram[0xc1]==1 and all(ram[a]==0 for a in (*range(0x80,0xb0),0xc6,0xc7,*range(0xd0,0xd8)))
        maximum=max(maximum,t)
    # Unequal edge latency and missing branch equalization must not pass.
    assert any(oracle(i,2,1)[0]!=0 for i in range(FRAME))
    assert any(execute(bad,i)[1]!=0 for i in range(2))
    print(f'PASS sync firmware {FRAME} abstract phases, {len(starts)} actual boot replays, both residues, max {maximum} cycles, two negatives')
    return patched


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--images',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    images=tuple((a.images/f'retimed-{n}.bin').read_bytes() for n in ('op','imm'))
    patched=validate(images);a.output.mkdir(parents=True,exist_ok=True)
    for n,v in zip(('op','imm'),patched):
        (a.output/f'sync-{n}.bin').write_bytes(v);print(n,sha256(v).hexdigest())

if __name__=='__main__':main()
