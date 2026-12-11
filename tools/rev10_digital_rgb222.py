"""Native RGB222 ROM replay in integrated Digital. Ideal logic only."""
import argparse
from hashlib import sha256
from pathlib import Path
import xml.etree.ElementTree as E

FRAME=199*525
BOOT=2*FRAME
SYNC_HASHES=('3c1226a6a79e40cf145c44e766bfa7bb56e1eca246eab35d661245062a086287','f831c1c9e521f71837da8bfff51c8df0f170749e2f5e112db0032275fb33fcd1')
RGB_HASHES=(SYNC_HASHES[0],'af6aac1067f0a680e2f32ae95f7440cc4d756382d24c414b13015f98f6b87ea3')
INPUTS='CLK_CAPTURE ZERO ONE CLK_SRAM CLK_31M25 POWER_GOOD_N ATX_PG_RAW RESET_REQ_N'.split()
PC=[f'PC{i}' for i in range(16)]
RGB=[f'RGB_BIT{i}' for i in range(6)]
OUT=[f'OUT{i}' for i in range(8)]
KSEL=[f'KSEL_Q{i}' for i in range(8)]
OUTPUTS=['RUN_N','H','V','VGA_HSYNC_N','VGA_VSYNC_N','VISIBLE_A','VISIBLE_B','WRITE_ACTIVE']+PC+RGB+OUT+KSEL+['IN1','ACC1','STORE_Q']


def load(directory,prefix,hashes):
    images=tuple((directory/f'{prefix}-{n}.bin').read_bytes() for n in ('op','imm'))
    assert tuple(sha256(v).hexdigest() for v in images)==hashes
    assert all(len(v)==131072 and v[65536:]==b'\xff'*65536 for v in images)
    return tuple(v[:65536] for v in images)


def schedule(images):
    # Independent reference: legacy sync ROM, one instruction per raster tick.
    op,imm=images;pc=ksel=old_mode=old_ksel=0;regs=[0]*5;mem={};sites=[]
    for t in range(BOOT+2*FRAME):
        if t==BOOT:assert pc==0x100 and regs[:2]==[0,0] and regs[4]==1
        o,v=op[pc],imm[pc];b,a,_,ml,mh=regs;address=(mh&127)*256+ml
        src=o&3;dst=(o>>2)&7
        raw=2 if old_ksel&4 else 0
        inp=raw|(128*int((t-490*199-2)%FRAME>=398) if old_mode&128 else 0)
        data=v if src==0 else (~(a&b)&255 if o&32 else (a+b)&255) if src==1 else mem[address] if src==2 else inp
        nxt=(pc+1)&65535;old_mode,old_ksel=mh,ksel
        if o==0x60:ksel=v
        elif dst<5:regs[dst]=data
        elif dst==5:mem[address]=data
        elif not o&4 or a&128:nxt=(mh<<8)|v
        if t>=BOOT and dst==2 and o!=0x60:
            assert o==8;sites.append((t-BOOT,pc))
        pc=nxt
    assert pc==0x100 and len(sites)==10920
    groups={p:i for i,p in enumerate(sorted({p for t,p in sites if t%FRAME//199<480 and t%199==20}))}
    rows={t//199:groups[p] for t,p in sites if t%FRAME//199<480 and t%199==20}
    assert len(groups)==27 and len(rows)==960 and [rows[i] for i in range(8)]==list(range(8))
    edits={}
    for t,p in sites:
        y,x=divmod(t,199);v=(rows[y]*7+x//20-1)%64 if y%525<480 and 20<=x<159 else 0
        assert p not in edits or edits[p]==v;edits[p]=v
    assert len(edits)==584
    return rows,edits,dict(sites)


def kind(e):return e.findtext('elementName')
def label(e):return e.findtext('./elementAttributes/entry/string[2]')
def point(e):return tuple(int(e.get(k)) for k in ('x','y'))


def setup(root,images,mutant,sites):
    es=root.find('visualElements');ws=root.find('wires')
    tc,=[e for e in es if kind(e)=='Testcase']
    head,*old=tc.find('.//dataString').text.strip().splitlines();head=head.split();prefix=[]
    safe={'RUN_N','H','V','VGA_HSYNC_N','VGA_VSYNC_N','VISIBLE_A','VISIBLE_B','WRITE_ACTIVE'}
    for line in old:
        d=dict(zip(head,line.split(),strict=True))
        prefix.append(' '.join([d[n] for n in INPUTS]+[d[n] if n in safe else 'X' for n in OUTPUTS]))
        if d['RUN_N']=='1':
            assert all(d[n]=='1' for n in ('PH0','FRAME_CLK','LOCAL_POR_N')) and (d['H'],d['V'],d['FLAGS'])==('0','0','0')
            break
    else:raise ValueError('cold start prefix missing')
    for r in range(8):
        for c in range(8):
            n=f'KEY_{r}_{c}';net='KBD_'+n
            e,=[e for e in es if kind(e)=='In' and label(e)==n]
            x,y=point(e.find('pos'));other=(x+80,y)
            t,=[t for t in es if kind(t)=='Tunnel' and label(t)==net and point(t.find('pos'))==other]
            w,=[w for w in ws if {point(p) for p in w}=={(x,y),other}]
            es.remove(e);es.remove(t);ws.remove(w)
            sinks=[t for t in es if kind(t)=='Tunnel' and label(t)==net];assert sinks
            for t in sinks:t.find('./elementAttributes/entry/string[2]').text='ONE' if (r,c)==(2,1) else 'ZERO'
    actual=list(map(bytearray,images))
    if mutant=='color':actual[1][sites[20]]^=1
    if mutant=='porch':actual[1][sites[159]]=1
    for im,loc in zip(actual,((3660,100),(4280,100))):
        e,=[e for e in es if kind(e)=='ROM' and point(e.find('pos'))==loc]
        data=e.find('./elementAttributes/entry/data');assert len(data.text.split(','))==65536
        data.text=','.join(format(v,'x') for v in im)
        assert bytes(int(v,16) for v in data.text.split(','))==im
    assert set(INPUTS)=={label(e) for e in es if kind(e)=='In'}
    assert set(OUTPUTS)<={label(e) for e in es if kind(e)=='Out'}
    return tc,prefix


def vectors(prefix,groups,lines):
    text=['',' '.join(INPUTS+OUTPUTS),*prefix]
    def line(c,s,m,values):
        return ' '.join(map(str,(c,0,1,s,m,1,1,1)))+' '+' '.join(str(values.get(n,'X')) for n in OUTPUTS)
    def bits(d,n,v):d.update({k:(v>>i)&1 for i,k in enumerate(n)})
    def tick(check=None,marker=None,write=None):
        for ph in range(5):
            text.append(line(0,1,0,(marker if ph==0 and marker else write if ph==1 and write else {'RUN_N':1})))
            text.append(line(1,0,0,check if ph==3 and check else {'RUN_N':1}))
            text.append(line(0,0,1,{'RUN_N':1}))
    # Exact unchanged boot was verified by the prior gate. Execute it all.
    text.append(f'loop (i,{BOOT})');tick();text.append('end loop')
    colors=set();samples=0;writes=0
    for y in range(lines):
        chunk=y//3;row=chunk%18;edges={0,20,40,60,80,100,120,140,159,163,187,199}
        scan=y%3==0 and row<8
        if scan:edges.update((70,71,72,73))
        if y==0:edges.add(1)
        edges=sorted(edges)
        for start,end in zip(edges,edges[1:]):
            v=(groups[y]*7+start//20-1)%64 if y<480 and 20<=start<159 else 0
            visible=int(y<480 and start<159)
            check={'RUN_N':1,'H':f'(i+{start})' if end-start>1 else start,'V':y,'VGA_HSYNC_N':int(not 163<=start<187),'VGA_VSYNC_N':int(not 490<=y<492),'VISIBLE_A':visible,'VISIBLE_B':visible}
            bits(check,RGB,v if visible else 0);bits(check,OUT,v)
            marker=None;write=None
            if y==start==0:
                marker={'RUN_N':1,'H':0,'V':0,'WRITE_ACTIVE':0};bits(marker,PC,0x100)
            if scan and start==70:
                bits(check,KSEL,1<<row);check.update(IN1=int(row==2),ACC1=int(row==2));samples+=1
            if scan and start==72:
                write={'RUN_N':1,'WRITE_ACTIVE':1,'STORE_Q':2 if row==2 else 0};writes+=1
            if end-start>1:text.append(f'loop (i,{end-start})')
            tick(check,marker,write)
            if end-start>1:text.append('end loop')
            if visible:colors.add(v)
    if lines==525:assert colors==set(range(64)) and samples==writes==80
    end={'RUN_N':1,'H':0,'V':lines%525}
    if lines==525:bits(end,PC,0x100)
    text.append(line(0,1,0,end))
    print(f'PASS RGB222 Digital oracle {lines*199} positions {len(colors)} colors {samples} keyboard samples {writes} sample writes; boot {BOOT} cycles')
    return '\n'.join(text)+'\n'


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--system',type=Path,required=True);p.add_argument('--sync',type=Path,required=True);p.add_argument('--images',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--mutant',choices=('color','porch'));a=p.parse_args()
    reference=load(a.sync,'sync',SYNC_HASHES);candidate=load(a.images,'rgb222',RGB_HASHES)
    groups,edits,sites=schedule(reference)
    assert candidate[0]==reference[0] and all(candidate[1][i]==edits.get(i,v) for i,v in enumerate(reference[1]))
    root=E.parse(a.system).getroot();tc,prefix=setup(root,candidate,a.mutant,sites)
    tc.find('./elementAttributes/entry/string[2]').text='ISA1_SYSTEM_RGB222'
    tc.find('.//dataString').text=vectors(prefix,groups,1 if a.mutant else 525)
    a.output.parent.mkdir(parents=True,exist_ok=True);E.ElementTree(root).write(a.output,encoding='utf-8',xml_declaration=True)

if __name__=='__main__':main()
