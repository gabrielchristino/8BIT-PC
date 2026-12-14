"""Integrated ideal Digital replay of the 4MHz diagnostic, not electrical signoff.
Reuse the validated RGB222 integrated fixture, its cold-start prefix and
probes. Preserve all gates/wires. The 20MHz clock is stepped logically,
not simulated as physical time. The diagnostic does not scan the keyboard.
"""
import argparse
from hashlib import sha256
from pathlib import Path
import xml.etree.ElementTree as E

H,V,APP=127,525,0x830c
BOOT=2*H*V
HASHES=('c1bea14b6a9bd8256695f9c1b1766ab3a059265d5dc05ce20f248220cfd4ed4f',
        'a02dfdcee5cc56dfc5d2d9b9d182bfd06ad4e2e87ca8d5c443b2d0633e958556',
        '5fa94f334c0c9ffc68d0a979da8efd9ac172b8ae10d794e2384ae8c13a839dde')
INPUTS='CLK_CAPTURE ZERO ONE CLK_SRAM CLK_31M25 POWER_GOOD_N ATX_PG_RAW RESET_REQ_N'.split()
PC=[f'PC{i}' for i in range(16)]
RGB=[f'RGB_BIT{i}' for i in range(6)]
OUT=[f'OUT{i}' for i in range(8)]
KSEL=[f'KSEL_Q{i}' for i in range(8)]
OUTPUTS=['RUN_N','H','V','VGA_HSYNC_N','VGA_VSYNC_N','VISIBLE_A','VISIBLE_B','WRITE_ACTIVE']+PC+RGB+OUT+KSEL+['IN1','ACC1','STORE_Q']
MARKER='PASS 4MHz Digital oracle 66675 positions 64 colors 133350 boot cycles'


def setup(root,images,raster,mutant):
    es=root.find('visualElements')
    tc,=[e for e in es if e.findtext('elementName')=='Testcase']
    data=tc.find('.//dataString')
    head,*old=data.text.strip().splitlines()
    assert head.split()==INPUTS+OUTPUTS
    end=old.index('loop (i,208950)')
    prefix=old[:end]
    assert all(len(row.split())==len(INPUTS+OUTPUTS) for row in prefix)
    d=dict(zip(INPUTS+OUTPUTS,prefix[-1].split(),strict=True))
    assert (d['RUN_N'],d['H'],d['V'])==('1','0','0')
    op,imm=map(bytearray,images);raster=bytearray(raster)
    if mutant=='color':imm[APP+1]^=1
    if mutant=='blank':raster[0]^=128
    for loc,im in zip(((3660,100),(4280,100),(18180,400)),(op,imm,raster)):
        e,=[e for e in es if e.findtext('elementName')=='ROM' and tuple(int(e.find('pos').get(k)) for k in ('x','y'))==loc]
        cell=e.find('./elementAttributes/entry/data')
        assert len(cell.text.split(','))==len(im)
        cell.text=','.join(format(v,'x') for v in im)
        assert bytes(int(v,16) for v in cell.text.split(','))==im
    tc.find('./elementAttributes/entry/string[2]').text='ISA1_SYSTEM_4MHZ_DIAG'
    return data,prefix


def vectors(prefix,lines):
    text=['',' '.join(INPUTS+OUTPUTS),*prefix]
    def row(c,s,m,values):
        return ' '.join(map(str,(c,0,1,s,m,1,1,1)))+' '+' '.join(str(values.get(n,'X')) for n in OUTPUTS)
    def bits(d,keys,v):d.update({k:(v>>i)&1 for i,k in enumerate(keys)})
    def tick(check=None,marker=None):
        for ph in range(5):
            text.append(row(0,1,0,marker if ph==0 and marker else {'RUN_N':1}))
            text.append(row(1,0,0,check if ph==3 and check else {'RUN_N':1}))
            text.append(row(0,0,1,{'RUN_N':1}))
    text.append(f'loop (i,{BOOT})');tick();text.append('end loop')
    colors=set();positions=0
    for y in range(lines):
        # Full first scanline: every color/OUT value. Other lines:
        # verify raster and blanking at every position, plus key color samples.
        edges=list(range(H+1)) if y==0 else sorted({0,1,63,64,65,99,100,103,118,126,H})
        for start,end in zip(edges,edges[1:]):
            n=end-start;vis=int(y<480 and start<100);v=start%64 if start<100 else 0
            check={'RUN_N':1,'H':f'(i+{start})' if n>1 else start,'V':y,
                   'VGA_HSYNC_N':int(not 103<=start<118),'VGA_VSYNC_N':int(not 490<=y<492),
                   'VISIBLE_A':vis,'VISIBLE_B':vis,'WRITE_ACTIVE':0}
            if n==1 or start>=100:bits(check,OUT,v)
            if n==1 or not vis:bits(check,RGB,v if vis else 0)
            if vis and n==1:colors.add(v)
            marker=None
            if start==0:
                marker={'RUN_N':1,'H':0,'V':y,'WRITE_ACTIVE':0};bits(marker,PC,APP)
            if n>1:text.append(f'loop (i,{n})')
            tick(check,marker)
            if n>1:text.append('end loop')
            positions+=n
    end={'RUN_N':1,'H':0,'V':lines%V,'WRITE_ACTIVE':0};bits(end,PC,APP)
    text.append(row(0,1,0,end))
    assert positions==lines*H and colors==set(range(64))
    print(f'PASS 4MHz Digital oracle {positions} positions {len(colors)} colors {BOOT} boot cycles')
    return '\n'.join(text)+'\n'


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--system',type=Path,required=True);p.add_argument('--images',type=Path,required=True);p.add_argument('--raster',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--mutant',choices=('color','blank'));a=p.parse_args()
    full=tuple((a.images/f'4mhz-diag-{n}.bin').read_bytes() for n in ('op','imm'));raster=a.raster.read_bytes()
    assert tuple(sha256(v).hexdigest() for v in (*full,raster))==HASHES
    assert all(len(v)==131072 and v[65536:]==b'\xff'*65536 for v in full) and len(raster)==262144
    root=E.parse(a.system).getroot();data,prefix=setup(root,tuple(v[:65536] for v in full),raster,a.mutant)
    data.text=vectors(prefix,1 if a.mutant else V)
    a.output.parent.mkdir(parents=True,exist_ok=True);E.ElementTree(root).write(a.output,encoding='utf-8',xml_declaration=True)

if __name__=='__main__':main()
