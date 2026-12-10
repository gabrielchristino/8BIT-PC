"""Attach the tuned RGB222 logic cone to the reset/ATX CPU diagnostic.
External visibility and sync inputs: not a raster or analog VGA model.
"""
import argparse
from itertools import product
from pathlib import Path
import xml.etree.ElementTree as ET

VIDEO_IN=('VISIBLE_A','VISIBLE_B','VGA_HSYNC_N','VGA_VSYNC_N')
VIDEO_OUT=tuple(f'RGB_BIT{i}' for i in range(6))+('VGA_HSYNC_DRIVE','VGA_VSYNC_DRIVE')
EXPECTED=tuple((f'OUT{i}','VISIBLE_A' if i<4 else 'VISIBLE_B',f'RGB_BIT{i}') for i in range(6))+(('VGA_HSYNC_N','+5V','VGA_HSYNC_DRIVE'),('VGA_VSYNC_N','+5V','VGA_VSYNC_DRIVE'))


def require(ok,msg):
    if not ok: raise ValueError(msg)


def label(e): return e.findtext('./elementAttributes/entry/string[2]')
def point(e): return tuple(int(e.get(k)) for k in ('x','y'))


def audit(root):
    from rev10_digital_vga import extract, GATES
    from rev10_digital_out import extract as out_extract
    out_extract(root); rows=tuple(extract(root))
    require(rows==EXPECTED,'video gate contract')
    # Check shared full net names, not merely matching local label suffixes.
    pins={}
    for net in root.findall('./nets/net'):
        for node in net.findall('node'):
            if node.get('ref') in ('U32','U301','U302'):
                key=node.get('ref'),int(node.get('pin'))
                require(key not in pins,'duplicate video pin'); pins[key]=net.get('name')
    for i in range(6):
        require(pins['U32',19-i]==pins[f'U{301+i//4}',GATES[i%4][0]],f'OUT{i} physical interconnect')
    print('PASS CPU U32 to U301/U302 exact OUT interconnect')
    return rows


def extend(root,rows=EXPECTED,mutant=None):
    es=root.find('visualElements');ws=root.find('wires')
    tc,=[e for e in es if e.findtext('elementName')=='Testcase']
    data=tc.find('.//dataString');header,*old=data.text.strip().splitlines();header=header.split()
    ni=sum(e.findtext('elementName')=='In' for e in es)
    require(set(header[:ni])=={label(e) for e in es if e.findtext('elementName')=='In'},'CPU input contract')
    require(not set(VIDEO_IN+VIDEO_OUT)&set(header),'duplicate video ports')
    idx=[header.index(f'OUT{i}') for i in range(6)]
    vectors=[];coverage={};blank=0
    for j,line in enumerate(old):
        row=line.split();require(len(row)==len(header),'CPU vector width')
        va,vb,hs,vs=tuple(product((0,1),repeat=4))[j%16]
        q=tuple(row[i] for i in idx)
        rgb=[v if (va if i<4 else vb) else '0' for i,v in enumerate(q)]
        if all(v in ('0','1') for v in q):
            color=sum(int(v)<<i for i,v in enumerate(q));coverage.setdefault(color,set()).add((va,vb,hs,vs))
            if not va and not vb: blank+=1
        vectors.append(' '.join(row[:ni]+list(map(str,(va,vb,hs,vs)))+row[ni:]+rgb+[str(hs),str(vs)]))
    require(len(vectors)==2950 and len(coverage)==7 and all(len(c)==16 for c in coverage.values()),'program video coverage')
    require(blank>0,'no blank samples')
    print(f'PASS video oracle {len(vectors)} rows, {len(coverage)} program colors, all 16 blank/sync combinations per color, {blank} known-color fully blank rows')
    def el(kind,x,y,key=None,val=None):
        e=ET.SubElement(es,'visualElement');ET.SubElement(e,'elementName').text=kind;a=ET.SubElement(e,'elementAttributes')
        if key:
            t=ET.SubElement(a,'entry');ET.SubElement(t,'string').text=key;ET.SubElement(t,'string').text=val
        ET.SubElement(e,'pos',x=str(x),y=str(y));return e
    def wire(x,y,xx,yy):
        w=ET.SubElement(ws,'wire');ET.SubElement(w,'p1',x=str(x),y=str(y));ET.SubElement(w,'p2',x=str(xx),y=str(yy))
    def tap(n,x,y,xx,yy):
        el('Tunnel',x,y,'NetName',n);wire(x,y,xx,yy)
    for i in range(6):
        name=f'OUT{i}';y=100+i*100
        # Reuse U32 D_FF Q at the existing physical output wire, never another register.
        require(len([e for e in es if e.findtext('elementName')=='Out' and label(e)==name and point(e.find('pos'))==(2060,y)])==1,f'{name} port')
        require(len([w for w in ws if {point(p) for p in w}=={(2020,y),(2060,y)}])==1,f'{name} Q wire')
        tap(name,2020,y-40,2020,y)
    x0=max(int(e.find('pos').get('x')) for e in es)+600
    for i,n in enumerate(VIDEO_IN):
        y=100+i*80;el('In',x0,y,'Label',n);tap(n,x0+80,y,x0,y)
    for i,(a,b,o) in enumerate(rows):
        if mutant=='color' and i<2: a=rows[1-i][0]
        if mutant=='blank' and i<4: b='VISIBLE_B'
        if mutant=='sync' and i>=6: a=rows[13-i][0]
        x=x0+400;y=100+i*120
        el('And',x,y);tap(a,x-40,y,x,y);tap('ONE' if b=='+5V' else b,x-40,y+40,x,y+40)
        el('Out',x+140,y+20,'Label',o);wire(x+60,y+20,x+140,y+20)
    tc.find('./elementAttributes/entry/string[2]').text='ISA1_CPU_VGA'
    data.text='\n'+' '.join(header[:ni]+list(VIDEO_IN)+header[ni:]+list(VIDEO_OUT))+'\n'+'\n'.join(vectors)+'\n'
    ET.indent(root);return root


def main():
    p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group(required=True);g.add_argument('--netlist',type=Path);g.add_argument('--checkpoint',type=Path);p.add_argument('--images',type=Path);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if a.netlist:
        import rev10_digital_reset_cpu as cpu
        from rev10_digital_sram_path import audit as sram_audit
        net=ET.parse(a.netlist).getroot();rows=audit(net);sram_audit(net);cpu.reset_chain.audit(net)
        pins=cpu.core.alu.extract(net);pcpins=cpu.core.pcrom.extract(net)
        require(a.images is not None,'ALU images required');images=tuple((a.images/f'alu_{n}.bin').read_bytes() for n in ('add','nand'));require(all(len(v)==131072 for v in images),'ALU image length')
        base=cpu.render(pins,pcpins,images)
    else: base=ET.parse(a.checkpoint).getroot();rows=EXPECTED
    from copy import deepcopy
    a.output.mkdir(parents=True,exist_ok=True)
    for n,m in [('cpu-vga',None),('cpu-vga-color','color'),('cpu-vga-blank','blank'),('cpu-vga-sync','sync')]:
        ET.ElementTree(extend(deepcopy(base),rows,m)).write(a.output/f'{n}.dig',encoding='utf-8',xml_declaration=True)

if __name__=='__main__': main()
