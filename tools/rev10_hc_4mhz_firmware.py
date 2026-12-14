"""Isolated 4 MHz boot/raster diagnostic, not production keyboard firmware.
Reuse the exact retimed boot and native VSYNC acquisition algorithm from
rev10_sync_firmware.py, with the #342 127x525 raster and two-tick IN7 proxy.
The test program replaces the application, not the reference ROMs.
"""
import argparse
from hashlib import sha256
from pathlib import Path

H, V, WIDTH = 127, 525, 254
FRAME, FALL = H*V, H*490
ENTRY, FRESH, HOOK, APP = 0x800c, 0x8012, 0x735, 0x830c
HASHES = ('ecce139cf932ef1abbf46f7accf86ba210234f56c6a5fff6cfa95e481435f174',
          '9e1e8e937e403d645aaef00f8953911be239ec10a38161aa911deae6c89b8083')
RASTER = '5fa94f334c0c9ffc68d0a979da8efd9ac172b8ae10d794e2384ae8c13a839dde'
MARKER = 'PASS 4MHz sync diagnostic 66675 phases 11 boots two frames 64 colors four negatives; production firmware BLOCKED'


def patch(images, mutant=None):
    assert tuple(sha256(v).hexdigest() for v in images)==HASHES
    op,imm=map(bytearray,images)
    assert all(len(v)==131072 and v[65536:]==b'\xff'*65536 for v in images)
    def put(a,o,v=0):
        assert 0<=a<65536 and (op[a],imm[a])==(0,255),(hex(a),op[a],imm[a])
        op[a],imm[a]=o,v
    for i,(o,v) in enumerate(((7,0),(0x1c,0x0c),(0,255),(7,0),(0x25,0),(0x1c,0x0f),(7,0),(0x1c,0x12))):
        put(ENTRY+i,o,v)
    a=FRESH+2; elapsed=2
    while elapsed<WIDTH-1:
        if a==0x80fe:
            put(a,16,0x81);put(a+1,24,0x0c);a=0x810c;elapsed+=2
        else:
            put(a,0,0);a+=1;elapsed+=1
    assert a>>8==0x81 and (a&255)<=250
    put(a,7);put(a+1,0x1c,(a+2 if mutant=='parity' else a+3)&255);put(a+2,0)
    put(a+3,16,0x82);put(a+4,24,0x0c)
    # Both sampling residues reach delay entry at physical FALL+260.
    a=0x820c;put(a,0,1);a+=1
    loops=[128]*16+[32,1]
    assert 1+sum(1+2*n for n in loops)+4==FRAME-FALL-260
    for n in loops:
        put(a,4,256-n);put(a+1,5);put(a+2,0x1c,(a+1)&255);a+=3
    for o,v in ((4,0),(0,0),(16,APP>>8),(24,APP&255)):
        put(a,o,v);a+=1
    assert a<=0x8300
    assert (op[HOOK],imm[HOOK],op[HOOK+1],imm[HOOK+1])==(16,1,24,0)
    imm[HOOK]=ENTRY>>8;imm[HOOK+1]=ENTRY&255
    # Dedicated diagnostic application. The boot before entry is unchanged.
    # Exactly H instructions per scanline, output 64 values, hardware blanking.
    for x in range(H):
        o,v=(8,x%64 if x<100 else 0) if x<=100 else (0,0)
        put(APP+x,o,v)
    last=H-2 if mutant=='line' else H-1
    op[APP+last],imm[APP+last]=24,APP&255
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
    probe=int((fresh+WIDTH-1-fall)%FRAME>=width)
    return (initial+fresh+WIDTH+3+(not probe)+4185)%FRAME,(fresh-fall)%FRAME


def execute(images,initial,raster,frames=0):
    op,imm=images;pc=0;regs=[0]*5;ram={};writes=0;entered=False;entry=None;colors=set();seen=set()
    for t in range((3+frames)*FRAME):
        phase=(initial+t)%FRAME;y,x=divmod(phase,H)
        if pc==ENTRY:entered=True
        if pc==APP and entry is None:
            assert entered and phase==0 and regs[:2]==[0,0] and regs[4]==APP>>8,(initial,t,phase)
            assert writes==534 and ram[0xc1]==1 and all(ram[a]==0 for a in (*range(0x80,0xb0),0xc6,0xc7,*range(0xd0,0xd8)))
            entry=t
            if not frames:return t
        if entry is not None and t-entry==frames*FRAME:
            assert phase==0 and pc==APP and colors==set(range(64)) and writes==534 and seen=={0,1}
            return t
        o,v=op[pc],imm[pc];src=o&3;dst=(o>>2)&7;b,a,_,ml,mh=regs;addr=((mh&127)<<8)|ml
        if src==0:data=v
        elif src==1:data=~(a&b)&255 if o&32 else (a+b)&255
        elif src==2:data=ram[addr]
        else:
            assert entered and mh&128
            data=128*int((phase-FALL-2)%FRAME>=WIDTH);seen.add(data>>7)
        assert o!=0x60
        nxt=(pc+1)&65535
        if dst<5:regs[dst]=data
        elif dst==5:
            assert not entered and src!=2;ram[addr]=data;writes+=1
        elif not o&4 or a&128:nxt=mh*256+v
        if entry is not None:
            assert pc==APP+x and regs[2]==(x%64 if x<100 else 0),(t,x,pc,regs[2])
            q=raster[x|(y<<8)];visible=x<100 and y<480
            assert bool(q&128)==visible and bool(q&32)==(103<=x<118) and bool(q&64)==(490<=y<492)
            rgb=regs[2]&63 if q&128 else 0
            assert rgb==(x%64 if visible else 0)
            if visible:colors.add(rgb)
        pc=nxt
    raise AssertionError('diagnostic timeout')


def validate(images,raster):
    assert len(raster)==262144 and sha256(raster).hexdigest()==RASTER
    candidate=patch(images);residues=set()
    for initial in range(FRAME):
        pos,res=oracle(initial);assert pos==0,(initial,pos);residues.add(res)
    assert residues=={0,1}
    starts={0,1,FRAME-1,*((FALL+d)%FRAME for d in (-20,-19,-1,0,1,253,254,255))}
    assert len(starts)==11
    boots=[execute(candidate,i,raster) for i in sorted(starts)]
    execute(candidate,0,raster,2)
    def rejected(call):
        try:call()
        except AssertionError:return
        raise AssertionError('negative accepted')
    # Parity mutant may happen to align for one start; require detection.
    bad=patch(images,'parity')
    def parity():
        for i in (0,1):execute(bad,i,raster)
    rejected(parity)
    rejected(lambda:execute(patch(images,'line'),0,raster,1))
    altered=bytearray(raster);altered[0]^=128
    rejected(lambda:execute(candidate,0,altered,1))
    assert any(oracle(i,2,1)[0]!=0 for i in range(FRAME))
    print('Boot cycles range',min(boots),max(boots),'diagnostic ticks',2*FRAME)
    return candidate


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--images',type=Path,required=True);p.add_argument('--raster',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    images=tuple((a.images/f'retimed-{n}.bin').read_bytes() for n in ('op','imm'))
    candidate=validate(images,a.raster.read_bytes());a.output.mkdir(parents=True,exist_ok=True)
    for n,v in zip(('op','imm'),candidate):
        (a.output/f'4mhz-diag-{n}.bin').write_bytes(v);print(n,sha256(v).hexdigest())
    print(MARKER)

if __name__=='__main__':main()
