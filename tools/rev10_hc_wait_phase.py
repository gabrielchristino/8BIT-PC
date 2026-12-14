"""Separate six-phase wait-state experiment on five-Flash55 reference.
No production firmware, STA, electrical signoff or change to baseline.
"""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import product
from pathlib import Path
import shutil
import uuid
from xml.etree import ElementTree as ET

MARKER = 'PASS six phase wait trial exact pin delta ideal control and raster eight negatives; electrical qualification BLOCKED'
CHANGES = {('U2','12'):('PH2','PH2_WAIT'), ('U47','11'):('GND','CLK_31M25'),
           ('U47','12'):('GND','PH2'), ('U47','13'):('GND','ATX_POR_A_N'),
           ('U47','9'):('unconnected-(U47-Q2-Pad9)','PH2_WAIT')}


def read(path):
    root = ET.parse(path).getroot()
    parts = {c.get('ref'):(c.findtext('value'),c.findtext('footprint')) for c in root.findall('./components/comp')}
    pins = {}
    for net in root.findall('./nets/net'):
        for node in net.findall('node'):
            k = node.get('ref'),node.get('pin'); assert k not in pins
            pins[k] = net.get('name'),node.get('pinfunction'),node.get('pintype')
    return parts,pins


def expected(base):
    p,n = base
    assert len(p)==204 and len(n)==1420 and sum(r.startswith('U') for r in p)==63
    assert not any('74ACT' in v or '_SMD:' in f for v,f in p.values())
    assert all(p[r][0]=='SN74HCT74N' for r in ('U1','U2','U3','U47'))
    assert sum(v=='SST39SF020A-55-4I-NHE' for v,f in p.values())==5
    def ends(net): return {k for k,v in n.items() if v[0]==net}
    assert ends('PH2')=={('U2','5'),('U2','12'),('U201','8'),('U230','11'),('J2','3')}
    assert n['U3','12'][0]=='PH4' and n['U3','9'][0]=='FRAME_CLK'
    assert n['U54','4'][0]=='PH4' and n['U9','2'][0]=='PC_STEP'
    assert n['U47','2'][0]=='WE_WINDOW_D' and n['U47','6'][0]=='RAM_WE_N'
    assert n['U47','3'][0]=='CLK_SRAM' and n['U47','1'][0]=='RUN_N'
    assert n['U47','10'][0]=='+5V' and n['U47','9'][2]=='output+no_connect'
    assert n['U49','1'][0]==n['U49','3'][0]=='PH0_N'
    assert n['U49','2'][0]==n['U49','4'][0]=='PH4_N'
    assert n['U48','5'][0]=='PH1' and n['U42','11'][0]=='V_CLK'
    assert n['U4','6'][0]==n['U107','6'][0]=='PH3'
    assert len([k for k in ends('CLK_31M25') if n[k][2]=='input'])==6
    m=n.copy()
    for k,(old,new) in CHANGES.items():
        assert n[k][0]==old
        m[k]=(new,n[k][1],n[k][2].replace('+no_connect',''))
    assert len([k for k,v in m.items() if v[0]=='CLK_31M25' and v[2]=='input'])==7
    return p,m


def audit(base,candidate):
    assert candidate==expected(base),'unexpected component or pin delta'


def control(old,op,pending,run,allow):
    # FF samples previous phase. Match the netlist's U4/U107, U49,
    # U47 and U54 equations; ideal phase events, not a CPU simulation.
    dst=(op>>2)&7; group=(op>>6)&3
    enabled=old=='3' and run and allow
    window=old not in ('0','4') and run
    return (dst if enabled and group in (0,2) and dst<5 else -1,
            bool(enabled and group==1), bool(window and pending),
            bool(window and not pending), bool(run and pending and old=='1'),
            bool(run and allow and old=='4'),old=='4')


def phases(order):
    # One-hot reset PH0, synchronous ring, frame remains D=PH4.
    q=[1]+[0]*(len(order)-1)
    for i in range(12*len(order)):
        assert sum(q)==1 and order[q.index(1)]==order[i%len(order)]
        q=[q[-1]]+q[:-1]
    assert q==[1]+[0]*(len(order)-1)


def control_test():
    old='01234'; new='012W34'; phases(old); phases(new)
    for op,pending,run,allow in product(range(256),range(2),range(2),range(2)):
        a={ph:control(old[i-1],op,pending,run,allow) for i,ph in enumerate(old)}
        b={ph:control(new[i-1],op,pending,run,allow) for i,ph in enumerate(new)}
        assert all(a[k]==b[k] for k in old)
        # In the added interval no PC, frame, destination, KSEL or WE
        # assertion; read/store remains mutually exclusive and contiguous.
        d,k,store,read,we,pc,frame=b['W']
        assert d==-1 and not any((k,we,pc,frame)) and not(store and read)
        assert b['W']==a['3']
    print('2048 ideal opcode/pending/run/allow control comparisons; no extra capture, PC, frame or WE event')


def image(ht,visible,start,end):
    return bytes(sum(int(b)<<i for i,b in enumerate((x>=ht-1,x%16==15,not(x>=ht-1 and y>=524),y%16==15,y%256==255,start<=x<end,490<=y<492,x<visible and y<480))) for y in range(1024) for x in range(256))


def raster_audit(rom):
    assert len(rom)==262144
    for y in range(1024):
        for x in range(256):
            q=rom[x|(y<<8)]; line=bool(q&1)
            xx=0 if line else ((x+1)&15)|((((x>>4)+bool(q&2))&15)<<4)
            yy=0 if not q&4 else (((y+1)&15)|((((y>>4)+bool(q&8))&15)<<4)|((((y>>8)+bool(q&16))&3)<<8)) if line else y
            assert (xx,yy)==((0,0 if y>=524 else y+1) if x>=105 else (x+1,y))
            assert bool(q&32)==(87<=x<100) and bool(q&64)==(490<=y<492) and bool(q&128)==(x<85 and y<480)
    print('262144 raster transitions; 106 x 525, visible 85 x 480 scan positions')


def selftest(base,oldrom):
    p,n=expected(base);audit(base,(p,n));assert oldrom==image(127,100,103,118)
    for k in CHANGES:
        bad=n|{k:base[1][k]}
        try: audit(base,(p,bad))
        except AssertionError: pass
        else: raise AssertionError('pin mutation accepted')
    control_test();rom=image(106,85,87,100);raster_audit(rom)
    for addr,bit in ((105,1),(87,32),(0,128)):
        bad=bytearray(rom);bad[addr]^=bit
        try: raster_audit(bad)
        except AssertionError: pass
        else: raise AssertionError('raster mutation accepted')
    for skew in (3,10,21):
        room=250-28-39-55-29-34-20-skew-5
        wide=250-35-49-55-36-43-25-skew-5
        print('skew',skew,'OP5 room25',room,'wide',wide,'hold zero-min',-6)
    assert 250-28-39-55-29-34-20-3-5==37
    print('CPU 20MHz/6',20e6/6,'Hz; line',20e6/6/106,'Hz; frame',20e6/6/106/525,'Hz')
    print('OPEN 7 ring loads, PVT, hold, clock skew, physical SRAM/reset, keyboard and regenerated firmware; no promotion')
    return rom


def patch(path,ref,edits,connect=None):
    lines=path.read_text(encoding='utf-8').splitlines(keepends=True)
    i,=[i for i,l in enumerate(lines) if l.startswith('(symbol (lib_id ') and f'(property "Reference" "{ref}"' in l]
    j=next((j for j in range(i+1,len(lines)) if lines[j].startswith('(symbol (lib_id ')),len(lines))
    block=lines[i:j]
    for old,new,loc in edits:
        a=f'(global_label "{old}" (shape passive) (at {loc} 0)'
        k,=[k for k,l in enumerate(block) if l.startswith(a)]
        block[k]=block[k].replace(f'global_label "{old}"',f'global_label "{new}"',1)
    if connect:
        x,y,lx=connect
        k,=[k for k,l in enumerate(block) if l.startswith(f'(no_connect (at {x} {y})')]
        def uid(tag):return uuid.uuid5(uuid.NAMESPACE_URL,'isa1-wait-phase/'+tag)
        block[k:k+1]=[f'(wire (pts (xy {x} {y}) (xy {lx} {y})) (stroke (width 0) (type default)) (uuid "{uid("wire")}"))\n',
                      f'(global_label "PH2_WAIT" (shape passive) (at {lx} {y} 0) (effects (font (size 1.016 1.016)) (justify left bottom)) (uuid "{uid("label")}"))\n']
    lines[i:j]=block;path.write_text(''.join(lines),encoding='utf-8')


def generate(base,src,dest):
    expected(base);assert not dest.exists();shutil.copytree(src,dest)
    patch(dest/'rev10_mainboard.kicad_sch','U2',[('PH2','PH2_WAIT','116.84 68.58')])
    patch(dest/'rev10_sram.kicad_sch','U47',[('GND','ATX_POR_A_N','35.56 144.78'),('GND','PH2','35.56 147.32'),('GND','CLK_31M25','35.56 149.86')],('66.04','147.32','71.12'))


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('base',type=Path);ap.add_argument('--base-rom',type=Path,required=True);ap.add_argument('--rom',type=Path,required=True)
    g=ap.add_mutually_exclusive_group(required=True);g.add_argument('--generate',nargs=2,type=Path);g.add_argument('--compare',type=Path)
    a=ap.parse_args();base=read(a.base);rom=selftest(base,a.base_rom.read_bytes())
    if a.generate:generate(base,*a.generate);a.rom.write_bytes(rom)
    else:audit(base,read(a.compare));assert a.rom.read_bytes()==rom;print('raster SHA256',sha256(rom).hexdigest());print(MARKER)
