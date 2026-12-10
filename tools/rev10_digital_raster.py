"""Functional raster10 in Digital: five counters, actual ROM, registered flags.
Ideal phase events and POR; no analog/skew or VGA fabrication approval.
"""
import argparse
from pathlib import Path
import xml.etree.ElementTree as E

INPUTS='POR_N PH0 PH2 PH4 ZERO ONE'.split()
OUTPUTS='H V LOCAL_POR_N FLAGS VISIBLE_A VISIBLE_B VGA_HSYNC_N VGA_VSYNC_N'.split()
FA=(12,11,10,9,8,7,6,5,27,26,23,25,4,28,29,3,2,30)
FD=(13,14,15,17,18,19,20,21)
RD=(3,4,7,8,13,14,17,18)
RQ=(2,5,6,9,12,15,16,19)
FLAGS=('Q0_LINE','Q1_H_CARRY','V_LOAD_N','Q3_V_CARRY','Q4_V_CARRY','Q5_HSYNC','Q6_VSYNC','VGA_VISIBLE')
ADDRESS=tuple(f'H{i}' for i in range(8))+tuple(f'V{i}' for i in range(10))
PINS={
 'U201':{1:'GND',19:'GND',10:'GND',20:'+5V',2:'PH4',18:'H_CLK',4:'PH4',16:'V_CLK',8:'PH2',12:'SAMPLE_CLK',13:'PH0',7:'RELEASE_CLK',15:'LOCAL_POR_N',5:'RST_A_N',17:'LOCAL_POR_N',3:'RST_B_N'},
 'U202':{1:'POR_N',2:'+5V',3:'RELEASE_CLK',4:'+5V',5:'POR_STAGE1_N',7:'GND',9:'LOCAL_POR_N',10:'+5V',11:'RELEASE_CLK',12:'POR_STAGE1_N',13:'POR_N',14:'+5V'},
 'U212':{**dict(zip(FA,ADDRESS)),**dict(zip(FD,(f'LUT_D{i}' for i in range(8)))),16:'GND',22:'GND',24:'GND',31:'+5V',32:'+5V'},
 'U213':{**dict(zip(RD,(f'LUT_D{i}' for i in range(8)))),**dict(zip(RQ,FLAGS)),1:'RST_B_N',10:'GND',11:'SAMPLE_CLK',20:'+5V'},
 'U221':{1:'Q0_LINE',2:'+5V',3:'H_LOAD_N',4:'Q6_VSYNC',5:'+5V',6:'VGA_VSYNC_N'},
 'U105':{13:'Q5_HSYNC',12:'VGA_HSYNC_N'}, 'U48':{12:'VGA_VISIBLE',13:'+5V',11:'VISIBLE_A'},
 'U49':{11:'VGA_VISIBLE',10:'+5V',9:'+5V',8:'VISIBLE_B'},
}
for j,(clk,rst,ld,enp,ent) in enumerate((('H_CLK','RST_A_N','H_LOAD_N','+5V','+5V'),('H_CLK','RST_B_N','H_LOAD_N','Q1_H_CARRY','+5V'),('V_CLK','RST_A_N','V_LOAD_N','Q0_LINE','+5V'),('V_CLK','RST_A_N','V_LOAD_N','Q0_LINE','Q3_V_CARRY'),('V_CLK','RST_B_N','V_LOAD_N','Q0_LINE','Q4_V_CARRY'))):
    PINS[f'U{203+j}']={1:rst,2:clk,**dict.fromkeys(range(3,7),'GND'),7:enp,8:'GND',9:ld,10:ent,16:'+5V',**dict(zip((14,13,12,11),ADDRESS[j*4:j*4+4]))}


def audit(root):
    comps={c.get('ref'):c.findtext('value') for c in root.findall('./components/comp')}
    if sum(r.startswith('U') for r in comps)!=63: raise ValueError('candidate count')
    models={'U201':'ACT244','U202':'ACT74','U212':'SST39SF020A-55-4I-NHE','U213':'ACT273','U221':'ACT00','U105':'HCT14','U48':'ACT08','U49':'ACT11',**{f'U{i}':'ACT161' for i in range(203,208)}}
    for r,m in models.items():
        if m not in comps.get(r,''): raise ValueError(f'{r} model')
    pins={};names={}
    for net in root.findall('./nets/net'):
        full=net.get('name');n=full.rsplit('/',1)[-1]
        for node in net.findall('node'):
            r,p=node.get('ref'),node.get('pin')
            if r not in PINS or not p.isdigit() or int(p) not in PINS[r]: continue
            p=int(p)
            if (r,p) in pins or names.setdefault(n,full)!=full: raise ValueError('duplicate/ambiguous raster net')
            pins[r,p]=n
    for r,ns in PINS.items():
        for p,n in ns.items():
            if pins.get((r,p))!=n: raise ValueError(f'{r}.{p}: {pins.get((r,p))} != {n}')
    print('PASS raster counter/ROM/register exact pin contract')


def rom_word(x,y):
    return sum(int(v)<<i for i,v in enumerate((x>=198,x%16==15,not(x>=198 and y>=524),y%16==15,y%256==255,163<=x<187,490<=y<492,x<159 and y<480)))


def vectors(n):
    x=y=flags=a=b=0; rows=[]
    def row(por,p0=0,p2=0,p4=0):
        nonlocal x,y,flags,a,b
        if not por: a=b=0
        elif p0: a,b=1,a
        if not b: x=y=flags=0
        elif p2: flags=rom_word(x,y)
        elif p4:
            if x==198: x=0;y=(y+1)%525
            else: x+=1
        rows.append([por,p0,p2,p4,0,1,x,y,b,flags,(flags>>7)&1,(flags>>7)&1,1-((flags>>5)&1),1-((flags>>6)&1)])
    row(0);row(1);row(1,1);row(1);row(1,1);row(1)
    visible=hs_low=vs_low=0
    for _ in range(n):
        row(1,p2=1);visible+=(flags>>7)&1;hs_low+=(flags>>5)&1;vs_low+=(flags>>6)&1
        row(1);row(1,p4=1);row(1)
    if n==199*525:
        assert (x,y)==(0,0) and (visible,hs_low,vs_low)==(159*480,24*525,2*199)
        print(f'PASS full frame visible {visible}, HSYNC low {hs_low}, VSYNC low {vs_low}')
    row(0);row(1);row(1,1);row(1);row(1,1);row(1);row(1,p2=1);row(1);row(1,p4=1);row(1)
    print(f'PASS raster oracle {len(rows)} rows, {n} positions plus POR restart')
    return rows


def render(rom,positions,mutant=None):
    r=E.Element('circuit');E.SubElement(r,'version').text='1';E.SubElement(r,'attributes');es=E.SubElement(r,'visualElements');ws=E.SubElement(r,'wires')
    def el(k,x,y,attrs=()):
        e=E.SubElement(es,'visualElement');E.SubElement(e,'elementName').text=k;a=E.SubElement(e,'elementAttributes')
        for key,typ,v in attrs:
            t=E.SubElement(a,'entry');E.SubElement(t,'string').text=key;E.SubElement(t,typ).text=str(v)
        E.SubElement(e,'pos',x=str(x),y=str(y));return e
    def wire(x,y,xx,yy):
        w=E.SubElement(ws,'wire');E.SubElement(w,'p1',x=str(x),y=str(y));E.SubElement(w,'p2',x=str(xx),y=str(yy))
    def tap(n,x,y,xx,yy): el('Tunnel',x,y,[('NetName','string',n)]);wire(x,y,xx,yy)
    def mux(a,b,s,o,x,y):
        el('Multiplexer',x,y);tap(a,x-40,y,x,y);tap(b,x-40,y+40,x,y+40);tap(s,x+20,y+80,x+20,y+40);tap(o,x+80,y+20,x+40,y+20)
    def ff(d,clk,rst,q,nq,x,y):
        el('D_FF_AS',x,y);tap('ZERO',x-40,y,x,y);tap(d,x-40,y+20,x,y+20);tap(clk,x-40,y+40,x,y+40);tap(rst,x-40,y+60,x,y+60);tap(q,x+100,y,x+60,y);tap(nq,x+100,y+20,x+60,y+20)
    def pack(names,target,x,y):
        el('Splitter',x,y,[('Input Splitting','string',f'1*{len(names)}'),('Output Splitting','string',len(names))]);
        for i,n in enumerate(names): tap(n,x-40,y+i*20,x,y+i*20)
        tap(target,x+80,y,x+20,y)
    def out(n,b,x,y):
        el('Out',x,y,[('Label','string',n),('Bits','int',b)]);tap(n,x-40,y,x,y)
    for i,n in enumerate(INPUTS):
        y=100+i*40;el('In',100,y,[('Label','string',n)]);tap(n,180,y,100,y)
    mux('ONE','ZERO','POR_N','RST',360,100)
    ff('ONE','PH0','RST','POR_STAGE1_N','STAGE_BAR',600,100)
    ff('POR_STAGE1_N','PH0','RST','LOCAL_POR_N','LOCAL_RESET',840,100)
    mux('ONE','ZERO','Q0_LINE','H_LOAD_N',1080,100)
    mux('ONE','ZERO','Q5_HSYNC','VGA_HSYNC_N',1320,100)
    mux('ONE','ZERO','Q6_VSYNC','VGA_VSYNC_N',1560,100)
    mux('VGA_VISIBLE','ZERO','ZERO','VISIBLE_A',1800,100)
    mux('VGA_VISIBLE','ZERO','ZERO','VISIBLE_B',2040,100)
    for j,enable in enumerate(('ONE','Q1_H_CARRY','Q0_LINE','Q0_LINE','Q0_LINE')):
        y=350+j*640;ld='H_LOAD_N' if j<2 else 'V_LOAD_N';carry=enable
        if j>=3:
            carry=f'EN{j}';mux('ZERO',enable,('Q3_V_CARRY','Q4_V_CARRY')[j-3],carry,360,y)
        if mutant=='carry' and j==1: carry='ZERO'
        for k in range(4):
            yy=y+120+k*120;idx=j*4+k;q=ADDRESS[idx] if idx<len(ADDRESS) else f'UNUSED{idx}';nq=f'NOT_{q}';t=f'TOGGLE{idx}';d=f'D{idx}'
            mux(q,nq,carry,t,600,yy);mux('ZERO',t,ld,d,840,yy)
            ff(d,'PH4','LOCAL_RESET',q,nq,1080,yy)
            if k<3:
                nxt=f'CARRY{idx}';mux('ZERO',q,carry,nxt,1320,yy);carry=nxt
    pack(ADDRESS,'ROM_ADDR',1800,400);pack(ADDRESS[:8],'H',1800,900);pack(ADDRESS[8:],'V',1800,1200)
    el('ROM',2040,400,[('AddrBits','int',18),('Bits','int',8),('Data','data',','.join(format(v,'x') for v in rom))]);tap('ROM_ADDR',2000,400,2040,400);tap('ONE',2000,440,2040,440)
    tap('ROM_WORD',2140,420,2100,420)
    el('Splitter',2280,420,[('Input Splitting','string','8'),('Output Splitting','string','1*8')]);tap('ROM_WORD',2240,420,2280,420)
    for i,n in enumerate(FLAGS):
        tap(f'LUT_D{i}',2340,420+i*20,2300,420+i*20)
        ff(f'LUT_D{i}','PH4' if mutant=='sample' else 'PH2','LOCAL_RESET',n,f'NOT_FLAG{i}',2520,400+i*120)
    pack(FLAGS,'FLAGS',2880,400)
    for i,(n,b) in enumerate(zip(OUTPUTS,(8,10,1,8,1,1,1,1))): out(n,b,3200,100+i*60)
    e=el('Testcase',1800,1800,[('Label','string','ISA1_RASTER')]);a=e.find('elementAttributes');t=E.SubElement(a,'entry');E.SubElement(t,'string').text='Testdata';td=E.SubElement(t,'testData');E.SubElement(td,'dataString').text='\n'+' '.join(INPUTS+OUTPUTS)+'\n'+'\n'.join(' '.join(map(str,row)) for row in vectors(positions))+'\n'
    E.SubElement(r,'measurementOrdering');E.indent(r);return r



def label(e): return e.findtext('./elementAttributes/entry/string[2]')
def point(e): return tuple(int(e.get(k)) for k in ('x','y'))


def remove_input(root,name):
    es=root.find('visualElements');ws=root.find('wires')
    e,=[e for e in es if e.findtext('elementName')=='In' and label(e)==name]
    x,y=point(e.find('pos'));other=(x+80,y)
    t,=[t for t in es if t.findtext('elementName')=='Tunnel' and point(t.find('pos'))==other and label(t)==name]
    w,=[w for w in ws if {point(p) for p in w}=={(x,y),other}]
    es.remove(e);es.remove(t);ws.remove(w)


def integrate(base,rom,mutant=False):
    """Keep all CPU checks; replace externally driven blank/sync with raster outputs."""
    from copy import deepcopy
    root=deepcopy(base);es=root.find('visualElements');ws=root.find('wires')
    tc,=[e for e in es if e.findtext('elementName')=='Testcase']
    data=tc.find('.//dataString');header,*lines=data.text.strip().splitlines();header=header.split()
    video=OUTPUTS[4:]; new_header=[n for n in header if n not in video]+OUTPUTS
    for n in video: remove_input(root,n)
    raster=render(rom,1)
    for n in INPUTS: remove_input(raster,n)
    shared=set(INPUTS+video);names={label(e) for e in es if e.findtext('elementName')=='Tunnel'}
    re=raster.find('visualElements');rw=raster.find('wires')
    offset=max(int(e.find('pos').get('x')) for e in es)+600
    for e in re:
        kind=e.findtext('elementName');n=label(e)
        if kind=='Testcase': continue
        if kind=='Tunnel':
            # Do not share generic counter carry/internal names with the PC.
            if n not in shared: e.find('./elementAttributes/entry/string[2]').text='RASTER_'+n
            elif mutant and n=='POR_N': e.find('./elementAttributes/entry/string[2]').text='RUN_N'
        p=e.find('pos');p.set('x',str(int(p.get('x'))+offset));es.append(e)
    for w in rw:
        for p in w: p.set('x',str(int(p.get('x'))+offset))
        ws.append(w)
    x=y=flags=a=b=0;prev=[0,0,0];table=[];stopped=0;advance=0;colors=set();known_blank=0
    for line in lines:
        values=line.split();d=dict(zip(header,values,strict=True))
        por,p0,p2,p4=(int(d[n]) for n in ('POR_N','PH0','PH2','PH4'))
        if not por: a=b=0
        elif p0 and not prev[0]: a,b=1,a
        if not b: x=y=flags=0
        elif p2 and not prev[1]: flags=rom_word(x,y)
        elif p4 and not prev[2]:
            if x==198: x=0;y=(y+1)%525
            else: x+=1
            advance+=1
            stopped+=int(d['RUN_N']=='0')
        prev=[p0,p2,p4]
        v=(flags>>7)&1;hs=1-((flags>>5)&1);vs=1-((flags>>6)&1)
        q=[d[f'OUT{i}'] for i in range(6)]
        for i,val in enumerate(q): d[f'RGB_BIT{i}']=val if v else '0'
        if all(val in ('0','1') for val in q):
            if v: colors.add(tuple(q))
            else: known_blank+=1
        d['VGA_HSYNC_DRIVE']=str(hs);d['VGA_VSYNC_DRIVE']=str(vs)
        table.append(' '.join(d[n] for n in header if n not in video)+' '+' '.join(map(str,(x,y,b,flags,v,v,hs,vs))))
    assert len(table)==2950 and stopped>0 and advance>0 and colors and known_blank>0
    print(f'PASS CPU raster oracle {len(table)} rows, {advance} advances, {stopped} while CPU stopped, {len(colors)} visible program colors, {known_blank} blank known-color rows')
    tc.find('./elementAttributes/entry/string[2]').text='ISA1_CPU_RASTER'
    data.text='\n'+' '.join(new_header)+'\n'+'\n'.join(table)+'\n'
    E.indent(root);return root

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--netlist',type=Path);p.add_argument('--rom',type=Path);p.add_argument('--images',type=Path);p.add_argument('--checkpoint',type=Path);p.add_argument('--positions',type=int,default=199*525);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if a.netlist: audit(E.parse(a.netlist).getroot())
    expected=bytes(rom_word(x,y) for y in range(1024) for x in range(256));rom=a.rom.read_bytes() if a.rom else expected
    if rom!=expected: raise ValueError('raster ROM contents')
    a.output.mkdir(parents=True,exist_ok=True)
    for name,m,n in [('raster',None,a.positions),('raster-carry','carry',400),('raster-sample','sample',400),('raster-rom','rom',400)]:
        image=bytearray(rom)
        if m=='rom': image[163]^=32
        E.ElementTree(render(image,n,m)).write(a.output/f'{name}.dig',encoding='utf-8',xml_declaration=True)

    if a.netlist and a.images:
        import rev10_digital_cpu_vga as video
        import rev10_digital_reset_cpu as cpu
        from rev10_digital_sram_path import audit as sram_audit
        net=E.parse(a.netlist).getroot();gate_rows=video.audit(net);sram_audit(net);cpu.reset_chain.audit(net)
        pins=cpu.core.alu.extract(net);pcpins=cpu.core.pcrom.extract(net)
        images=tuple((a.images/f'alu_{n}.bin').read_bytes() for n in ('add','nand'))
        if any(len(v)!=131072 for v in images): raise ValueError('ALU image length')
        base=video.extend(cpu.render(pins,pcpins,images),gate_rows)
    elif a.checkpoint: base=E.parse(a.checkpoint).getroot()
    else: return
    for name,mutant in [('cpu-raster',False),('cpu-raster-run',True)]:
        E.ElementTree(integrate(base,rom,mutant)).write(a.output/f'{name}.dig',encoding='utf-8',xml_declaration=True)

if __name__=='__main__': main()
