"""Generate reversible NAND-only (64) and ADD+NAND (65) HC ALU trials.

No OP decoding, firmware, timing, VGA, SRAM, reset or other sheet is changed.
Pin maps: TI SN74HC00 SCLS181H, CD74HC283 SCHS176E, pin configuration.
The HC283 cascade is modulo 256; COUT of the high nibble is unused.
"""
import argparse
from itertools import product
from pathlib import Path
import re
import shutil
from uuid import uuid5, NAMESPACE_URL
from xml.etree import ElementTree as ET

MARKER = "PASS {mode} discrete HC ALU exact connectivity and exhaustive arithmetic; electrical qualification BLOCKED"
HC00 = "SN74HC00N"
HC283 = "CD74HC283E"
FP14 = "Package_DIP:DIP-14_W7.62mm"
FP16 = "Package_DIP:DIP-16_W7.62mm"
CAPFP = "ISA1_PTH:Murata_RDE_5x2.5_P2.5"
NAND_PINS = ((1,2,3),(4,5,6),(9,10,8),(12,13,11))
# TI CD74HC283E: A0..3, B0..3, S0..3, CIN, COUT, GND, VCC.
A, B, S = (5,3,14,12),(6,2,15,11),(4,1,13,10)
CIN, COUT = 7,9
FLASH_ADDR = (12,11,10,9,8,7,6,5,27,26,23,25,4,28,29,3)
FLASH_DATA = (13,14,15,17,18,19,20,21)
F = '(effects (font (size 1.016 1.016)))'
F_BIG = '(effects (font (size 1.27 1.27)))'

def uid(tag):
    return str(uuid5(NAMESPACE_URL, 'isa1-discrete-alu-v1/' + tag))

def fmt(n):
    return f'{n:.2f}'.rstrip('0').rstrip('.') or '0'

def labels(name, pins):
    # Pin definition uses a single functional package (not four KiCad units).
    inputs=[p for p in pins if p[2]=='input']
    right=[p for p in pins if p[2]!='input']
    def group(items,x,ang):
        return [(p,num,typ,x,12.7-2.54*i,ang) for i,(p,num,typ) in enumerate(items)]
    return group(inputs,-12.7,0)+group(right,12.7,180)

def definitions():
    nand=[]
    for i,(a,b,y) in enumerate(NAND_PINS,1):
        nand += [(f'{i}A',a,'input'),(f'{i}B',b,'input'),(f'{i}Y',y,'output')]
    nand += [('GND',7,'power_in'),('VCC',14,'power_in')]
    add=[(f'A{i}',p,'input') for i,p in enumerate(A)]
    add += [(f'B{i}',p,'input') for i,p in enumerate(B)]+[('CIN',CIN,'input')]
    add += [(f'S{i}',p,'output') for i,p in enumerate(S)]+[('COUT',COUT,'output'),('GND',8,'power_in'),('VCC',16,'power_in')]
    return {HC00:labels(HC00,nand),HC283:labels(HC283,add)}

def symbol(name,qualified=False):
    d=definitions()[name]
    pins=' '.join(f'(pin {typ} line (at {fmt(x)} {fmt(y)} {ang}) (length 2.54) (name "{p}" {F}) (number "{n}" {F}))' for p,n,typ,x,y,ang in d)
    symname='Divider:'+name if qualified else name
    return (f'(symbol "{symname}" (pin_names (offset 1.016)) (in_bom yes) (on_board yes) '
            f'(property "Reference" "U" (at 0 20.32 0) {F_BIG})'
            f'(property "Value" "{name}" (at 0 17.78 0) {F_BIG})'
            f'(symbol "{name}_0_1" (rectangle (start -10.16 16.51) (end 10.16 -16.51) (stroke (width 0.254) (type default)) (fill (type background)))) '
            f'(symbol "{name}_1_1" {pins}))\n')

def instance(ref,name,value,fp,x,y,path,ref_dy=20.32,val_dy=17.78):
    return (f'(symbol (lib_id "Divider:{name}") (at {fmt(x)} {fmt(y)} 0) (unit 1) (in_bom yes) (on_board yes) (uuid "{uid(ref)}") '
        f'(property "Reference" "{ref}" (at {fmt(x)} {fmt(y-ref_dy)} 0) {F_BIG})'
        f'(property "Value" "{value}" (at {fmt(x)} {fmt(y-val_dy)} 0) {F_BIG})'
        f'(property "Footprint" "{fp}" (at {fmt(x)} {fmt(y)} 0) (effects (font (size 1.27 1.27)) hide))'
        f'(property "Datasheet" "" (at {fmt(x)} {fmt(y)} 0) (effects (font (size 1.27 1.27)) hide))'
        f'(instances (project "rev10_mainboard" (path "{path}" (reference "{ref}") (unit 1)))))\n')

def connection(ref,num,x,y,dx,net):
    a,b=fmt(x),fmt(y)
    if net is None:
        return f'(no_connect (at {a} {b}) (uuid "{uid(ref+str(num)+"nc")}"))\n'
    c=fmt(x+dx); ang=0 if dx<0 else 180
    justify='right bottom' if dx<0 else 'left bottom'
    return (f'(wire (pts (xy {a} {b}) (xy {c} {b})) (stroke (width 0) (type default)) (uuid "{uid(ref+str(num)+"wire")}"))\n'
        f'(global_label "{net}" (shape passive) (at {c} {b} {ang}) (effects (font (size 1.016 1.016)) (justify {justify})) (uuid "{uid(ref+str(num)+"net")}"))\n')

def package_maps(mode):
    p={}
    for ref,offset in [('U21',0),('U29',4)]:
        m={7:'GND',14:'+5V'}
        for i,(a,b,y) in enumerate(NAND_PINS,offset):
            m.update({a:f'ACC{i}',b:f'OPB{i}',y:f'NAND{i}'})
        p[ref]=(HC00,m)
    if mode=='both':
        for ref,offset in [('U20',0),('U28',4)]:
            m={8:'GND',16:'+5V',CIN:'GND' if offset==0 else 'ALU_CARRY4',COUT:'ALU_CARRY4' if offset==0 else None}
            for i in range(4):
                m.update({A[i]:f'ACC{offset+i}',B[i]:f'OPB{offset+i}',S[i]:f'ADD{offset+i}'})
            p[ref]=(HC283,m)
    return p

def generate(src,dst,mode):
    assert not dst.exists()
    shutil.copytree(src,dst)
    f=dst/'rev10_bus.kicad_sch'
    ls=f.read_text().splitlines(keepends=True)
    starts=[i for i,l in enumerate(ls) if l.startswith('(symbol (lib_id ')]
    assert starts and ls[-1].strip()==')'
    maps=package_maps(mode)
    old=set(maps)&{'U20','U21'}
    seen=set(); out=ls[:starts[0]]
    path=re.search(r'\(path "([^"]+)"',ls[starts[0]])[1]
    used={n for n,m in maps.values()}
    libs=[i for i,l in enumerate(out) if l.strip()=='(lib_symbols']
    assert len(libs)==1
    for n in sorted(used):
        assert f'(symbol "Divider:{n}"' not in ''.join(out)
        out.insert(libs[0]+1,symbol(n,True))
    for i,j in zip(starts,starts[1:]+[len(ls)-1]):
        block=ls[i:j]
        ref=re.search(r'\(property "Reference" "([^"]+)"',block[0])[1]
        if ref in old:seen.add(ref)
        else:out+=block
    assert seen==old
    pos={'U20':(53.34,63.5),'U21':(139.7,63.5),'U28':(312.42,220.98),'U29':(398.78,220.98)}
    for ref,(name,m) in sorted(maps.items()):
        x,y=pos[ref]
        fp=FP14 if name==HC00 else FP16
        out.append(instance(ref,name,name,fp,x,y,path))
        for _,num,_,px,py,ang in definitions()[name]:
            out.append(connection(ref,num,x+px,y-py,-5.08 if ang==0 else 5.08,m[num]))
        if ref in {'U28','U29'}:
            cap='C'+ref[1:];cy=y+33.02
            out.append(instance(cap,'Capacitor','100nF',CAPFP,x,cy,path,6.35,3.81))
            out.append(connection(cap,1,x-12.7,cy,-5.08,'+5V'))
            out.append(connection(cap,2,x+12.7,cy,5.08,'GND'))
    f.write_text(''.join(out+ls[-1:]))
    lib=dst/'Divider.kicad_sym';s=lib.read_text()
    assert s.rstrip().endswith(')')
    lib.write_text(s.rstrip()[:-1]+''.join(symbol(n) for n in sorted(used))+')\n')

def read(path):
    root=ET.parse(path).getroot()
    kicad10=(root.findtext('./design/tool') or '').startswith('Eeschema 10.')
    p={c.get('ref'):(c.findtext('value'),c.findtext('footprint')) for c in root.findall('./components/comp')}
    n={}
    for net in root.findall('./nets/net'):
        name=net.get('name')
        for a in net.findall('node'):
            k=a.get('ref'),int(a.get('pin')) if a.get('pin').isdigit() else a.get('pin')
            assert k not in n
            function=a.get('pinfunction')
            if kicad10 and function is not None:
                # KiCad 10 appends _<pin number> to exported pin functions.
                function=function.removesuffix('_'+str(k[1]))
            n[k]=(None if name.startswith('unconnected-') else name,function,a.get('pintype'))
    return p,n

def audit(base,cand,mode):
    p,n=base;q,m=cand; maps=package_maps(mode)
    assert sum(r.startswith('U') for r in p)==63
    assert all(p[r][0]=='SST39SF020A-55-4I-NHE' for r in ('U20','U21'))
    for r,op in [('U20','ADD'),('U21','NAND')]:
        for i,pin in enumerate(FLASH_ADDR):
            assert n[r,pin][0]==(f'ACC{i}' if i<8 else f'OPB{i-8}')
        for i,pin in enumerate(FLASH_DATA):
            assert n[r,pin][0]==f'{op}{i}'
    for r in ('U22','U23'):
        assert p[r][0]=='CD74HCT157E' and n[r,1][0]=='OP5'
    caps={'C'+r[1:] for r in maps if r in {'U28','U29'}}
    changed=set(maps)|caps
    assert {r:v for r,v in p.items() if r not in changed}=={r:v for r,v in q.items() if r not in changed}
    assert {k:v for k,v in n.items() if k[0] not in changed}=={k:v for k,v in m.items() if k[0] not in changed}
    for ref,(name,pinmap) in maps.items():
        assert q[ref]==(name,FP14 if name==HC00 else FP16)
        actual={pin:v for (r,pin),v in m.items() if r==ref}
        assert set(actual)==set(pinmap)
        for pn,num,typ,*_ in definitions()[name]:
            want=pinmap[num]
            assert actual[num]==(want,pn,typ if want is not None else typ+'+no_connect'),(ref,num,actual[num],want)
    for cap in caps:
        assert q[cap]==('100nF',CAPFP)
        assert {pin:v[0] for (r,pin),v in m.items() if r==cap}=={1:'+5V',2:'GND'}
    count=64 if mode=='nand' else 65
    assert sum(r.startswith('U') for r in q)==count
    assert sum(v[0]=='SST39SF020A-55-4I-NHE' for v in q.values())==5-len(caps)
    print(mode,'actual',count,'ICs;',5-len(caps),'Flash;',len(q),'refs;',len(m),'pins; unchanged non-ALU topology')

def simulation(cand,mode):
    _,n=cand
    # Read every mapped net by physical package pin and calculate gate / adder values.
    vectors=0
    for a,b in product(range(256),repeat=2):
        v={'GND':0,'+5V':1}
        for i in range(8):
            v[f'ACC{i}']=(a>>i)&1;v[f'OPB{i}']=(b>>i)&1
        for ref in ('U21','U29'):
            for pa,pb,py in NAND_PINS:
                v[n[ref,py][0]]=1-(v[n[ref,pa][0]] & v[n[ref,pb][0]])
        if mode=='both':
            for ref in ('U20','U28'):
                x=sum(v[n[ref,pin][0]]<<i for i,pin in enumerate(A))
                y=sum(v[n[ref,pin][0]]<<i for i,pin in enumerate(B))
                z=x+y+v[n[ref,CIN][0]]
                for i,pin in enumerate(S):v[n[ref,pin][0]]=(z>>i)&1
                if n[ref,COUT][0] is not None:v[n[ref,COUT][0]]=z>>4
            add=sum(v[f'ADD{i}']<<i for i in range(8))
            assert add==(a+b)%256;vectors+=1
        nand=sum(v[f'NAND{i}']<<i for i in range(8))
        assert nand==255-(a&b);vectors+=1
    print(mode,vectors,'exhaustive actual-net arithmetic cases; stable combinational values only')

def negatives(base,cand,mode):
    p,n=cand
    for ref,pin,wrong in [('U21',1,'ACC1'),('U29',3,'NAND0'),('U22',1,'GND')]+([('U28',7,'GND')] if mode=='both' else []):
        bad=dict(n)
        bad[ref,pin]=(wrong,*bad[ref,pin][1:])
        try:audit(base,(p,bad),mode)
        except AssertionError:pass
        else:raise AssertionError('bad pin accepted')
    print(mode,'four negatives' if mode=='both' else 'three negatives','rejected')

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('base',type=Path);ap.add_argument('--mode',choices=('nand','both'),required=True)
    g=ap.add_mutually_exclusive_group(required=True)
    g.add_argument('--generate',nargs=2,type=Path);g.add_argument('--compare',type=Path)
    args=ap.parse_args()
    if args.generate:generate(*args.generate,args.mode)
    else:
        base=read(args.base);cand=read(args.compare)
        audit(base,cand,args.mode);simulation(cand,args.mode);negatives(base,cand,args.mode)
        print(MARKER.format(mode=args.mode))
