"""Separate 60-IC four-operation banked ALU trial. No electrical promotion.
OP7 is an experimental extension only; previous high-bit ALU aliases change.
The U4/U107/STORE/jump/protection topology is unchanged.
"""
import argparse
from hashlib import sha256
from itertools import product
from pathlib import Path
import re
import shutil
from xml.etree import ElementTree as ET

MARKER = 'PASS 60 IC four bank ALU exact pin delta legacy ROM audit four negatives; electrical qualification BLOCKED'
REMOVE = {'U21','U22','U23','C21','C22','C23'}
DATA = (13,14,15,17,18,19,20,21)
ADDR = (12,11,10,9,8,7,6,5,27,26,23,25,4,28,29,3)
LEGACY = ('retimed-op.bin','sync-firmware/sync-op.bin','rgb222-firmware/rgb222-op.bin','hc-4mhz-firmware/4mhz-diag-op.bin','digital-cpu-sram/diagnostic_rom_op.bin')


def read(path):
    root=ET.parse(path).getroot()
    p={c.get('ref'):(c.findtext('value'),c.findtext('footprint')) for c in root.findall('./components/comp')}
    n={}
    for net in root.findall('./nets/net'):
        for a in net.findall('node'):
            k=a.get('ref'),a.get('pin'); assert k not in n
            n[k]=net.get('name'),a.get('pinfunction'),a.get('pintype')
    return p,n


def expected(base):
    p,n=base
    assert len(p)==204 and len(n)==1420 and sum(r.startswith('U') for r in p)==63
    assert all(p[r][0]=='SST39SF020A-55-4I-NHE' for r in ('U20','U21'))
    assert all(p[r][0]=='CD74HCT157E' for r in ('U22','U23'))
    assert n['U14','19'][0]=='OP5' and n['U14','21'][0]=='OP7'
    assert n['U4','5'][0]=='OP6' and n['U107','1'][0]=='OP6' and n['U107','2'][0]=='OP7'
    for r in ('U20','U21'):
        for i,pin in enumerate(ADDR):
            assert n[r,str(pin)][0]==(f'ACC{i}' if i<8 else f'OPB{i-8}')
        assert n[r,'2'][0]==n[r,'30'][0]=='GND'
    q={r:v for r,v in p.items() if r not in REMOVE}
    m={k:v for k,v in n.items() if k[0] not in REMOVE}
    for pin,name in (('2','OP5'),('30','OP7')):
        m['U20',pin]=(name,*n['U20',pin][1:])
    for i,pin in enumerate(DATA):
        k='U20',str(pin); assert n[k][0]==f'ADD{i}'
        m[k]=(f'ALU_SEL{i}',*n[k][1:])
        assert {k[0] for k,v in m.items() if v[0]==f'ALU_SEL{i}'}=={'U20',f'U{24+i//2}'}
    assert len(q)==198 and len(m)==1350 and sum(r.startswith('U') for r in q)==60
    return q,m


def audit(base,candidate):
    assert candidate==expected(base),'unexpected component/pin delta'


def value(bank,a,b):
    return ((a+b)&255,~(a&b)&255,(a-b)&255,a^b)[bank]


def image():
    return bytes(value(k,a,b) for k,b,a in product(range(4),range(256),range(256)))


def verify_rom(data):
    assert len(data)==262144
    for address,got in enumerate(data):
        a,b,k=address&255,(address>>8)&255,address>>16
        want=((a+b)&255,255-(a&b),(a+256-b)%256,(a|b)&~(a&b))[k]
        assert got==want,(address,got,want)


def bank_for(op):
    return ((op>>5)&1)|((op>>6)&2)


def compatible(op):
    # OP7 formerly ignored for ALU result. OP6/KSEL and other decode
    # stay physically identical; reject all high-bit ALU-source aliases.
    return op&3!=1 or not op&128


def audit_firmware(directory):
    count=0
    for name in LEGACY:
        data=(directory/name).read_bytes()
        assert len(data)==131072 and data[65536:]==b'\xff'*65536
        assert all(compatible(op) for op in data[:65536]),name
        count+=65536
        print('legacy opcode image',name,sha256(data).hexdigest())
    assert count==327680
    print(count,'active opcode bytes compatible with proposed bank selection; not full binary compatibility')
    changed=[op for op in range(256) if not compatible(op)]
    assert len(changed)==32 and 0x85 in changed and 0xa5 in changed and compatible(0x60) and compatible(0xff)
    print('32 high-bit ALU-source aliases change BUS result; candidate ISA extension only')


def program(data):
    # Ideal native sequence with real low-bit destination encoding.
    # 0x04 loads ACC, 0x00 loads OPB; 0x05/25/85/a5 update ACC.
    n=0
    for a,b,k in product(range(256),range(256),range(4)):
        acc=opb=0
        for op,imm in ((4,a),(0,b),(5|((k&1)<<5)|((k&2)<<6),0)):
            src=op&3; dst=(op>>2)&7
            result=imm if src==0 else data[(bank_for(op)<<16)|(opb<<8)|acc]
            if dst==0:opb=result
            elif dst==1:acc=result
            else:raise AssertionError(dst)
        assert (acc,opb)==(value(k,a,b),b)
        n+=1
    assert n==262144
    print(n,'three-instruction accumulator programs; ideal register effects only')


def timing():
    # Same room25 path as rev10_hc_flash55; operation selector now traverses
    # second Flash instead of 157, after opcode Flash. Other paths not STA.
    for skew in (3,10,21):
        for phase in (50,):
            old=4*phase-28-39-55-29-34-20-skew-5
            new=4*phase-28-39-55-55-34-20-skew-5
            print('skew',skew,'old OP5',old,'banked OP5/7',new)
    assert 200-28-39-55-55-34-20-3-5==-39
    print('BLOCKED timing, hold, load, branch/pipeline, SRAM and physical qualification')


def generate(base,src,dest):
    expected(base); assert not dest.exists(); shutil.copytree(src,dest)
    path=dest/'rev10_bus.kicad_sch'
    lines=path.read_text(encoding='utf-8').splitlines(keepends=True)
    starts=[i for i,l in enumerate(lines) if l.startswith('(symbol (lib_id ')]
    assert starts and lines[-1].strip()==')'
    out=lines[:starts[0]]; seen=set(); edited=0
    for i,j in zip(starts,starts[1:]+[len(lines)-1]):
        block=lines[i:j]; ref=re.search(r'\(property "Reference" "([^" ]+)"',block[0])[1]
        if ref in REMOVE:
            assert ref not in seen; seen.add(ref); continue
        if ref=='U20':
            edits=[('GND','OP5','35.56 81.28'),('GND','OP7','35.56 83.82')]
            edits += [(f'ADD{k}',f'ALU_SEL{k}',f'71.12 {40.64+2.54*k:.2f}'.rstrip('0').rstrip('.')) for k in range(8)]
            for old,new,loc in edits:
                key=f'(global_label "{old}" (shape passive) (at {loc} 0)'
                pos,=[i for i,l in enumerate(block) if l.startswith(key)]
                block[pos]=block[pos].replace(f'global_label "{old}"',f'global_label "{new}"',1);edited+=1
        out+=block
    assert seen==REMOVE and edited==10
    path.write_text(''.join(out+lines[-1:]),encoding='utf-8')


def selftest(base,data):
    p,n=expected(base); audit(base,(p,n)); verify_rom(data); program(data)
    for k in (('U20','2'),('U20','30')):
        try:audit(base,(p,n|{k:base[1][k]}))
        except AssertionError:pass
        else:raise AssertionError('pin mutation accepted')
    bad=bytearray(data);bad[65536]^=1
    try:verify_rom(bad)
    except AssertionError:pass
    else:raise AssertionError('ROM corruption accepted')
    assert not compatible(0x85) # legacy compatibility negative
    print('four negative controls detected')
    timing()


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('base',type=Path); ap.add_argument('--reports',type=Path,required=True); ap.add_argument('--rom',type=Path,required=True)
    g=ap.add_mutually_exclusive_group(required=True); g.add_argument('--generate',nargs=2,type=Path);g.add_argument('--compare',type=Path)
    a=ap.parse_args(); base=read(a.base); data=image();selftest(base,data);audit_firmware(a.reports)
    if a.generate:generate(base,*a.generate);a.rom.write_bytes(data)
    else:audit(base,read(a.compare));assert a.rom.read_bytes()==data;print('ALU image SHA256',sha256(data).hexdigest());print(MARKER)
