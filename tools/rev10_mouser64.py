"""Separate Mouser prototype trial; exact pin delta, not electrical signoff.
ECS-2100X datasheet pp1-2; Amphenol L77HDE15SD1CH4RHNVGA drawing rev1.
"""
import argparse
from pathlib import Path
import re
import shutil
from rev10_discrete_alu import read

XOLD = ('HO-13C 20MHz 5V (experimental)', 'Oscillator:Oscillator_DIP-14')
XNEW = ('ECS-2100AX-200', 'Oscillator:Oscillator_DIP-8')
JOLD = ('A-HDF 15 A-KG/T', 'ISA1_Video:Assmann_A-HDF_15_A-KG_T')
JNEW = ('L77HDE15SD1CH4RHNVGA', 'ISA1_Video:Amphenol_L77HDE15SD1CH4RHNVGA')
XP = {1: 1, 7: 4, 8: 5, 14: 8}
VGA = {1:'VGA_RED',2:'VGA_GREEN',3:'VGA_BLUE',4:None,5:'GND',6:'GND',7:'GND',8:'GND',9:None,10:'GND',11:None,12:None,13:'VGA_HSYNC',14:'VGA_VSYNC',15:None,16:'GND'}
MARKER = 'PASS 64 IC Mouser oscillator VGA exact pin delta seven negatives; electrical and physical qualification BLOCKED'

def expected(base):
    p,n = base
    assert p['X56']==XOLD and p['J301']==JOLD
    assert len(p)==206 and len(n)==1418
    assert sum(r.startswith('U') for r in p)==64
    assert sum(v[0]=='SST39SF020A-55-4I-NHE' for v in p.values())==4
    assert {i:n['X56',i][0] for i in XP}=={1:None,7:'GND',8:'XO_OUT',14:'+5V'}
    assert {i:(n['J301',i][0].split('/')[-1] if n['J301',i][0] else None) for i in VGA}==VGA
    for r,i,net in [('R3',1,'XO_OUT'),('R3',2,'XO_DAMPED'),('J8',1,'XO_DAMPED'),('J8',2,'CLK_SOURCE'),('R5',1,'CLK_SOURCE'),('R5',2,'GND'),('C56',1,'+5V'),('C56',2,'GND')]:
        assert n[r,i][0]==net
    assert {i for (r,i),v in n.items() if r=='X56'}==set(XP)
    m={k:v for k,v in n.items() if k[0]!='X56'}
    for old,new in XP.items():
        net,fn,typ=n['X56',old]
        m['X56',new]=(net,'NC' if old==1 else fn,typ)
    return p|{'X56':XNEW,'J301':JNEW},m

def audit(base,candidate):
    assert candidate==expected(base),'unexpected component or terminal delta'

def screen(base):
    p,n=expected(base)
    for r,i,net in [('X56',4,'+5V'),('X56',5,'CLK_EXT'),('X56',1,'+5V'),('J301',9,'+5V'),('J301',13,n['J301',14][0]),('J301',16,None),('J301',1,n['J301',2][0])]:
        bad=n|{(r,i):(net,*n[r,i][1:])}
        try: audit(base,(p,bad))
        except AssertionError: pass
        else: raise AssertionError('undetected mutant')
    sinks=[sum(v[0]==net and v[2]=='input' for v in n.values()) for net in ('CLK_31M25','CLK_CAPTURE','CLK_SRAM')]
    assert sinks==[6,7,6],sinks
    assert sum(v[0]=='CLK_SOURCE' and v[2]=='input' for v in n.values())==3
    loads=[3*c+w for c in (3,5,10) for w in (2,5,10,20,25)]
    assert sum(c<=50 for c in loads)==14 and max(loads)==55
    pulse=.45*1e9/(20e6*1.0001)
    assert pulse-18>0 and pulse-23<0 and pulse-5-18<0
    print('ECS 15 source load scenarios',loads,'14 within 50pF; worst',max(loads))
    print('Pulse min ns',pulse,'room/wide pre-distortion margins',pulse-18,pulse-23)
    print('No measured slew/skew/hold/POR; no physical release.')

def replace_prop(line,key,old,new):
    a=f'(property "{key}" "{old}"'
    assert line.count(a)==1,(key,old)
    return line.replace(a,f'(property "{key}" "{new}"')

def instance(path,ref,old,new,lib=None):
    lines=path.read_text().splitlines()
    ids=[i for i,l in enumerate(lines) if l.startswith('(symbol (lib_id ') and f'(property "Reference" "{ref}"' in l]
    assert len(ids)==1,(path,ref,ids)
    i=ids[0]
    lines[i]=replace_prop(replace_prop(lines[i],'Value',old[0],new[0]),'Footprint',old[1],new[1])
    if lib:
        a,b=lib
        assert lines[i].count(f'(lib_id "Divider:{a}")')==1
        lines[i]=lines[i].replace(f'(lib_id "Divider:{a}")',f'(lib_id "Divider:{b}")')
        libs=[j for j,l in enumerate(lines) if l.startswith(f'(symbol "Divider:{a}"')]
        assert len(libs)==1,libs
        lines[libs[0]]=clock_symbol(lines[libs[0]])
    path.write_text('\n'.join(lines)+'\n')

def clock_symbol(s):
    assert s.count('(name "OE"')==1
    s=s.replace('ISA1_HO13C','ISA1_ECS2100AX').replace('(name "OE"','(name "NC"')
    for old,new in XP.items():
        assert s.count(f'(number "{old}"')==1
    return re.sub(r'\(number "(1|7|8|14)"',lambda m:f'(number "{XP[int(m[1])]}"',s)

def generate(base,src,dst):
    expected(base)
    assert not dst.exists()
    shutil.copytree(src,dst)
    instance(dst/'rev10_clock.kicad_sch','X56',XOLD,XNEW,('ISA1_HO13C','ISA1_ECS2100AX'))
    lib=dst/'Divider.kicad_sym'; s=lib.read_text()
    lines=s.splitlines()
    ids=[i for i,l in enumerate(lines) if l.startswith('(symbol "ISA1_HO13C"')]
    assert len(ids)==1,ids
    # Preserve old library entry, add new symbol without editing other sheets.
    assert s.rstrip().endswith(')')
    lib.write_text(s.rstrip()[:-1]+'\n'+clock_symbol(lines[ids[0]])+'\n)\n')
    instance(dst/'rev10_video_output.kicad_sch','J301',JOLD,JNEW)
    old=list(dst.rglob('Assmann_A-HDF_15_A-KG_T.kicad_mod'))
    assert len(old)==1,old
    # Same 2.29/2.54 stagger and 24.99 shell pitch; adjust drills per rev1.
    # Reference geometry only: connector fit/board edge and shell continuity require bench verification.
    t=old[0].read_text().replace('Assmann_A-HDF_15_A-KG_T','Amphenol_L77HDE15SD1CH4RHNVGA')
    t=re.sub(r'\(descr "[^"]*"\)', '(descr "Amphenol L77HDE15SD1CH4RHNVGA trial drawing rev1; physical fit BLOCKED")',t)
    t=t.replace('A-HDF 15 A-KG/T','L77HDE15SD1CH4RHNVGA')
    assert t.count('(drill 1)')==15 and t.count('(drill 3.4)')==2
    t=t.replace('(drill 1)','(drill 1.1)').replace('(drill 3.4)','(drill 3.2)')
    old[0].with_name('Amphenol_L77HDE15SD1CH4RHNVGA.kicad_mod').write_text(t)

def main():
    a=argparse.ArgumentParser()
    a.add_argument('base',type=Path)
    a.add_argument('--generate',nargs=2,type=Path)
    a.add_argument('--compare',type=Path)
    args=a.parse_args()
    base=read(args.base)
    screen(base)
    if args.generate: generate(base,*args.generate)
    if args.compare:
        audit(base,read(args.compare))
        print(MARKER)
if __name__=='__main__': main()
