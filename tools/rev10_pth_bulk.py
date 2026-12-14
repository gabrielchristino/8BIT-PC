"""Full HC/HCT + DIP Flash + PTH oscillator experiment, never a signoff.
Microchip DS20005022C figs 2/4 (identical 020A PLCC/PDIP numbering),
TI SN74HCT244 SCLS175I, HIB HO-13C/16C series (14-pin, 5V).
Keep the 3.3V regulator and all protections; no new ICs or ROM content.
"""
import argparse
from collections import Counter
from itertools import product
from pathlib import Path
import re
import shutil
import uuid
from xml.etree import ElementTree as ET

MARKER='PASS full PTH bulk trial zero ACT 63 ICs 61 native DIP; electrical qualification BLOCKED'
FLASH=('U14','U15','U20','U21','U212')
FOLD=('SST39SF020A-55-4I-NHE','Package_LCC:PLCC-32_THT-Socket')
FNEW=('SST39SF020A-70-4C-PHE','Package_DIP:DIP-32_W15.24mm')
BNEW=('SN74HCT244N','Package_DIP:DIP-20_W7.62mm')
XNEW=('HO-13C 20MHz 5V (experimental)','Oscillator:Oscillator_DIP-14')
# Pin tables: (number, name, electrical type, net or None).
# Each output has its own channel; unused inputs grounded, outputs NC.
BUFFER=[(1,'1OE#','input','GND'),(19,'2OE#','input','GND')]
for i,(a,y) in enumerate(((2,18),(4,16),(6,14),(8,12),(11,9),(13,7),(15,5),(17,3))):
    branch=('CLK_31M25','CLK_CAPTURE','CLK_SRAM')[i] if i<3 else None
    bank=i//4+1; channel=i%4+1
    BUFFER.extend(((a,f'{bank}A{channel}','input','CLK_SOURCE' if branch else 'GND'),(y,f'{bank}Y{channel}','tri_state',branch)))
BUFFER.extend(((10,'GND','power_in','GND'),(20,'VCC','power_in','+5V')))
XO=[(1,'OE','input',None),(7,'GND','power_in','GND'),(8,'OUT','output','XO_OUT'),(14,'VDD','power_in','+5V')]


def read(path):
    root=ET.parse(path).getroot()
    p={c.get('ref'):(c.findtext('value'),c.findtext('footprint')) for c in root.findall('./components/comp')}
    n={}
    for net in root.findall('./nets/net'):
        for a in net.findall('node'):
            k=a.get('ref'),a.get('pin');assert k not in n
            n[k]=net.get('name'),a.get('pinfunction'),a.get('pintype')
    return p,n


def expected(base):
    p,n=base
    assert len(p)==212 and len(n)==1432 and sum(r.startswith('U') for r in p)==63
    assert not any('74ACT' in v for r,(v,f) in p.items() if r.startswith('U'))
    assert all(p[r]==FOLD for r in FLASH) and p['U58'][0]=='CDC328AD'
    assert p['X56'][0]=='SG-8101CA 20.000000MHz TCHPB (experimental)'
    assert n['C56','1'][0]=='+3V3' and n['C56','2'][0]=='GND'
    for net,pin,count in (('CLK_31M25','16',6),('CLK_CAPTURE','3',7),('CLK_SRAM','6',6)):
        assert n['U58',pin][0]==net
        sinks=[k for k,v in n.items() if v[0]==net and v[2]=='input']
        assert len(sinks)==count and all('74HCT74' in p[r][0] for r,_ in sinks)
    for r in FLASH:
        assert n[r,'31'][0]=='+5V' and n[r,'22'][0]==n[r,'24'][0]=='GND'
        assert n[r,'1'][2]=='no_connect'
    c=p|{r:FNEW for r in FLASH}|{'U58':BNEW,'X56':XNEW}
    m={k:v for k,v in n.items() if k[0] not in ('U58','X56')}
    m['C56','1']=('+5V',*m['C56','1'][1:])
    for r,table in (('U58',BUFFER),('X56',XO)):
        for pin,name,kind,net in table:
            m[r,str(pin)]=(net or 'NC',name,kind)
    assert sum(r.startswith('U') and f.startswith('Package_DIP:') for r,(v,f) in c.items())==61
    return c,m


def normalize(candidate):
    p,n=candidate
    n=n.copy()
    for r,table in (('U58',BUFFER),('X56',XO)):
        for pin,name,kind,net in table:
            k=r,str(pin)
            if net is None:
                v=n[k]
                assert v[0].startswith('unconnected-') and v[1]==name and v[2] in (kind,kind+'+no_connect'),(k,v)
                assert sum(x[0]==v[0] for x in n.values())==1
                n[k]=('NC',name,kind)
    return p,n


def audit(base,candidate):
    assert normalize(candidate)==expected(base),'unexpected part, footprint or pin delta'


def uid(tag):return str(uuid.uuid5(uuid.NAMESPACE_URL,'isa1-20261214-pth-bulk/'+tag))

def replace_prop(line,key,old,new):
    a=f'(property "{key}" "{old}"';b=f'(property "{key}" "{new}"'
    assert line.count(a)==1,(key,old)
    return line.replace(a,b)


def symbol(name,ref,table):
    # Draw at existing origin, labels generated from same pin geometry.
    half=12.7 if ref=='X56' else 26.67
    if ref=='X56':
        coords={1:(-12.7,7.62),7:(-12.7,-10.16),8:(12.7,7.62),14:(-12.7,-7.62)}
    else:
        left=[x for x in table if x[2]=='input'];right=[x for x in table if x[2]!='input']
        coords={num:(side*12.7,round(22.86-2.54*i,2)) for side,items in ((-1,left),(1,right)) for i,(num,*_) in enumerate(items)}
    pins=[];locations=[]
    for num,pname,kind,net in table:
        x,y=coords[num]
        locations.append((num,x,y,net))
        pins.append(f'(pin {kind} line (at {x} {y} {0 if x<0 else 180}) (length 2.54) (name "{pname}" (effects (font (size 1.016 1.016)))) (number "{num}" (effects (font (size 1.016 1.016)))))')
    lib=f'(symbol "{name}" (pin_names (offset 1.016)) (in_bom yes) (on_board yes) (property "Reference" "{ref[0]}" (at 0 {round(half+3.81,2)} 0) (effects (font (size 1.27 1.27)))) (property "Value" "{name}" (at 0 {round(half+1.27,2)} 0) (effects (font (size 1.27 1.27)))) (symbol "{name}_0_1" (rectangle (start -10.16 {half}) (end 10.16 {-half}) (stroke (width 0.254) (type default)) (fill (type background)))) (symbol "{name}_1_1" '+ ' '.join(pins)+'))'
    return lib,locations


def patch_clock(path,base):
    p,_=base;lines=path.read_text().splitlines();libs=[]
    for ref,name,new,table in (('U58','ISA1_HCT244_CLOCK',BNEW,BUFFER),('X56','ISA1_HO13C',XNEW,XO)):
        i=next(i for i,l in enumerate(lines) if l.startswith('(symbol (lib_id ') and f'(property "Reference" "{ref}"' in l)
        j=next(j for j in range(i+1,len(lines)) if lines[j].startswith('(symbol (lib_id '))
        line=lines[i];m=re.match(r'\(symbol \(lib_id "([^"]+)"\) \(at ([\d.]+) ([\d.]+) 0\)',line);assert m
        x,y=map(float,m.groups()[1:]);lib,loc=symbol(name,ref,table);libs.append(lib)
        line=line.replace(f'(lib_id "{m[1]}")',f'(lib_id "Divider:{name}")')
        line=replace_prop(replace_prop(line,'Value',p[ref][0],new[0]),'Footprint',p[ref][1],new[1])
        block=[line]
        for num,dx,dy,net in loc:
            px,py=round(x+dx,2),round(y-dy,2);lx=round(px+(-5.08 if dx<0 else 5.08),2)
            if net is None:block.append(f'(no_connect (at {px} {py}) (uuid "{uid(ref+str(num)+"nc")}"))')
            else:
                block.append(f'(wire (pts (xy {px} {py}) (xy {lx} {py})) (stroke (width 0) (type default)) (uuid "{uid(ref+str(num)+"wire")}"))')
                block.append(f'(global_label "{net}" (shape passive) (at {lx} {py} 0) (effects (font (size 1.016 1.016)) (justify {"right" if dx<0 else "left"} bottom)) (uuid "{uid(ref+str(num)+"label")}"))')
        assert all(l.startswith(('(wire ','(global_label ','(no_connect ')) for l in lines[i+1:j])
        lines[i:j]=block
    i=next(i for i,l in enumerate(lines) if l.startswith('(symbol (lib_id ') and '(property "Reference" "C56"' in l)
    j=next(j for j in range(i+1,len(lines)) if lines[j].startswith('(symbol (lib_id '))
    assert sum(l.startswith('(global_label "+3V3"') for l in lines[i:j])==1
    lines[i:j]=[l.replace('(global_label "+3V3"','(global_label "+5V"') for l in lines[i:j]]
    i=lines.index('(lib_symbols')+1
    lines[i:i]=[l.replace('(symbol "','(symbol "Divider:',1) for l in libs]
    path.write_text('\n'.join(lines)+'\n')
    lp=path.parent/'Divider.kicad_sym';s=lp.read_text().rstrip();assert s.endswith(')');lp.write_text(s[:-1]+'\n'+'\n'.join(libs)+'\n)\n')


def generate(base,src,dst):
    expected(base);assert not dst.exists();shutil.copytree(src,dst)
    seen=set()
    for path in dst.glob('*.kicad_sch'):
        lines=path.read_text().splitlines()
        for i,line in enumerate(lines):
            if not line.startswith('(symbol (lib_id '):continue
            m=re.search(r'\(property "Reference" "(U\d+)"',line)
            if m and m[1] in FLASH:
                assert m[1] not in seen;seen.add(m[1])
                lines[i]=replace_prop(replace_prop(line,'Value',FOLD[0],FNEW[0]),'Footprint',FOLD[1],FNEW[1])
        path.write_text('\n'.join(lines)+'\n')
    assert seen==set(FLASH)
    patch_clock(dst/'rev10_clock.kicad_sch',base)


def diagnose():
    # Conditional prior 25C budgets; independent stress axes, not STA.
    for skew,access,act,fastmux in product((3,10,21),(55,70),(False,True),(False,True)):
        launch=13 if act else 28;mux=21.5 if fastmux else 63
        op5=200-launch-39-access-mux-20-skew-5
        raster=150-46-access-15-skew-5-1
        print('TIMING',skew,access,act,fastmux,'OP5',op5,'raster',raster)
    full=200-28-39-70-63-20-3-5
    assert full==-28
    assert 200-13-39-55-63-20-3-5==2
    assert 50-28-12-1-3-5==1
    # 40/60 duty and no buffer distortion credit, 18ns HCT74 at 25C.
    assert .4*50-18==2
    assert 0-5-1==-6
    for cin,wire in product((3,5,10),(5,10,20)):
        print('CLOCK load pF',cin,wire,[n*cin+wire for n in (6,7,6)])
    assert 7*10+10==80
    print('OPEN OP5',full,'ns; CLK HCT244 unequal loads/skew/slew; RGB current; SRAM shutdown/hold; keyboard and KSEL drive; oscillator startup; Flash readback and availability. No promotion.')


def selftest(base):
    c,n=expected(base);p,_=base
    # Recreate exporter NC convention for positive and mutation checks.
    candidate=(c,{k:(f'unconnected-({k[0]}-{v[1]}-Pad{k[1]})',v[1],v[2]+'+no_connect') if v[0]=='NC' else v for k,v in n.items()})
    audit(base,candidate);m=candidate[1]
    for bad in ((c|{'U58':p['U58']},m),(c|{'U14':p['U14']},m),(c|{'U1':('SN74ACT74N',c['U1'][1])},m),(c,m|{('X56','14'):('+3V3',*m['X56','14'][1:])}),(c,m|{('U58','16'):('CLK_SRAM',*m['U58','16'][1:])}),(c,m|{('U14','31'):('GND',*m['U14','31'][1:])}),(c,m|{('C56','1'):('+3V3',*m['C56','1'][1:])})):
        try:audit(base,bad)
        except AssertionError:pass
        else:raise AssertionError('negative accepted')
    diagnose();print('Seven negative controls rejected; 24 timing combinations and nine load cases')


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('base',type=Path)
    g=ap.add_mutually_exclusive_group(required=True);g.add_argument('--generate',nargs=2,type=Path);g.add_argument('--compare',type=Path)
    a=ap.parse_args();base=read(a.base);selftest(base)
    if a.generate:generate(base,*a.generate)
    else:audit(base,read(a.compare));print(MARKER)

if __name__=='__main__':main()
