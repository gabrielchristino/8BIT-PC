"""Native RGB222 palette candidate, instruction model and exact DAC pin audit."""
import argparse
from hashlib import sha256
from pathlib import Path
import xml.etree.ElementTree as E

FRAME=199*525
BOOT=2*FRAME
HASHES=('3c1226a6a79e40cf145c44e766bfa7bb56e1eca246eab35d661245062a086287','f831c1c9e521f71837da8bfff51c8df0f170749e2f5e112db0032275fb33fcd1')


def audit(path):
    root=E.parse(path).getroot()
    comps={c.get('ref'):c.findtext('value') for c in root.findall('./components/comp')}
    assert sum(r.startswith('U') for r in comps)==63
    pins={(n.get('ref'),n.get('pin')):net.get('name') for net in root.findall('./nets/net') for n in net.findall('node')}
    for i in range(6):
        r=f'R{301+i}';g=f'U{301+i//4}'
        assert comps[r]==('1300R' if i%2==0 else '680R')
        assert pins[r,'1'].endswith(f'/RGB_BIT{i}')
        assert pins[r,'2']==pins['J301',str(3-i//2)] and pins[r,'2'].endswith('/VGA_'+('BLUE','GREEN','RED')[i//2])
        assert pins[g,str((1,4,9,12)[i%4])]==pins['U32',str(19-i)]
        assert pins[g,str((3,6,8,11)[i%4])]==pins[r,'1']


def replay(images,panel,frames):
    op,imm=images;regs=[0]*5;ram={};pc=ksel=old_mode=old_ksel=0
    events=[];boot=set();pixels=bytearray();entry=None;digest=sha256()
    for t in range(BOOT+frames*FRAME):
        if pc==0x100 and entry is None:
            entry=t;assert t==BOOT and regs[:2]==[0,0] and regs[4]==1
        o,v=op[pc],imm[pc];b,a,out,ml,mh=regs;addr=(mh&127)*256+ml
        src=o&3;dst=o>>2&7
        raw=0
        for r in range(8):
            if old_ksel&(1<<r):raw|=panel[r]
        inp=(raw&127)|(128*int((t-490*199-2)%FRAME>=398) if old_mode&128 else raw&128)
        data=v if src==0 else (~(a&b)&255 if o&32 else (a+b)&255) if src==1 else ram[addr] if src==2 else inp
        nxt=(pc+1)&65535;old_mode,old_ksel=mh,ksel
        if o==0x60:
            assert v in (0,1,2,4,8,16,32,64,128);ksel=v
        elif dst<5:regs[dst]=data
        elif dst==5:ram[addr]=data
        elif dst>=6 and (not o&4 or a&128):nxt=mh*256+v
        if dst==2 and o!=0x60:
            assert o==8
            if t<BOOT:boot.add(pc)
            else:events.append((t-BOOT,pc,data))
        digest.update(bytes((pc>>8,pc&255,nxt>>8,nxt&255,o,0 if dst==2 and o!=0x60 else v,regs[0],regs[1],regs[3],regs[4],ksel,data if dst==5 else 0)))
        if t>=BOOT:pixels.append(regs[2])
        pc=nxt
    assert entry==BOOT and pc==0x100 and ksel==0
    return events,digest.hexdigest(),boot,pixels,ram


def palette(events):
    groups={p:i for i,p in enumerate(sorted({p for t,p,v in events if (t%FRAME)//199<480 and t%199==20}))}
    assert len(groups)==27
    rows={t//199:groups[p] for t,p,v in events if (t%FRAME)//199<480 and t%199==20}
    assert len(rows)==480*2 and [rows[i] for i in range(8)]==list(range(8))
    edits={}
    for t,p,v in events:
        y,x=divmod(t,199);n=(rows[y]*7+x//20-1)%64 if y%525<480 and 20<=x<159 else 0
        assert p not in edits or edits[p]==n
        edits[p]=n
    return rows,edits


def check(rows,pixels):
    assert len(pixels)%FRAME==0
    colors=set()
    for t,v in enumerate(pixels):
        y,x=divmod(t,199);visible=y%525<480 and x<159
        assert v==((rows[y]*7+x//20-1)%64 if visible and x>=20 else 0),(t,v)
        if visible:colors.add(v)
        if (t+1)%FRAME==0:
            assert colors==set(range(64))
            colors.clear()


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--images',type=Path,required=True);p.add_argument('--netlist',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    images=tuple((a.images/f'sync-{n}.bin').read_bytes() for n in ('op','imm'))
    assert tuple(sha256(v).hexdigest() for v in images)==HASHES
    assert all(len(v)==131072 and v[65536:]==b'\xff'*65536 for v in images)
    audit(a.netlist)
    empty=(0,)*8
    events,_,boot,_,_=replay(images,empty,2)
    assert len(events)==10920
    rows,edits=palette(events);assert not boot&edits.keys()
    op,imm=images;patched=bytearray(imm)
    for i,v in edits.items():assert op[i]==8;patched[i]=v
    candidate=op,bytes(patched)
    assert all(a==b or i in edits for i,(a,b) in enumerate(zip(imm,patched)))
    for panel in (empty,(0,0,2,0,0,0,0,0),(0,0,2,0,0,0,0,16)):
        e,c,b,pixels,ram=replay(candidate,panel,2)
        old,ref,_,_,old_ram=replay(images,panel,2)
        assert c==ref and ram==old_ram and [(t,p) for t,p,_ in e]==[(t,p) for t,p,_ in old]
        check(rows,pixels)
    for index,value in ((0,0xc0),(20,16),(159,1)):
        bad=bytearray(pixels);bad[index]=value
        try:check(rows,bad)
        except AssertionError:pass
        else:raise AssertionError('negative accepted')
    a.output.mkdir(parents=True,exist_ok=True)
    for n,v in zip(('op','imm'),candidate):
        (a.output/f'rgb222-{n}.bin').write_bytes(v);print(n,sha256(v).hexdigest())
    print(f'PASS RGB222 native firmware 64 colors 6 frames 3 panels {len(edits)} OUT sites 3 negatives exact DAC mapping')

if __name__=='__main__':main()
