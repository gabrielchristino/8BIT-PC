"""Exercise an entire raster frame with the integrated CPU reading IN7.
Diagnostic program, ideal clocks/contacts; not a production ROM or electrical signoff.
"""
import argparse
from pathlib import Path
import xml.etree.ElementTree as E

INPUTS='CLK_CAPTURE ZERO ONE CLK_SRAM CLK_31M25 POWER_GOOD_N ATX_PG_RAW RESET_REQ_N'.split()
OUTPUTS='RUN_N H V VGA_HSYNC_N VGA_VSYNC_N VISIBLE_A KSEL_Q0 IN0 IN7 OUT0 OUT7 RGB_BIT0 PC0 PC15 WRITE_ACTIVE'.split()
FRAME=199*525


def label(e): return e.findtext('./elementAttributes/entry/string[2]')
def point(e): return tuple(int(e.get(k)) for k in ('x','y'))
def kind(e): return e.findtext('elementName')


def setup(root, mutant=None):
    es=root.find('visualElements');ws=root.find('wires')
    tc,=[e for e in es if kind(e)=='Testcase']
    head,*old=tc.find('.//dataString').text.strip().splitlines();head=head.split()
    prefix=[]
    for line in old:
        d=dict(zip(head,line.split(),strict=True))
        prefix.append(' '.join([d[n] for n in INPUTS]+[d[n] if n in ('RUN_N','H','V','VGA_HSYNC_N','VGA_VSYNC_N','VISIBLE_A','WRITE_ACTIVE') else 'X' for n in OUTPUTS]))
        if d['RUN_N']=='1':
            assert all(d[n]=='1' for n in ('PH0','FRAME_CLK','LOCAL_POR_N')) and (d['H'],d['V'],d['FLAGS'])==('0','0','0')
            break
    else: raise ValueError('missing cold-start prefix')
    # Static ideal contacts: one key in row 0, column 0. Preserve the real matrix.
    for r in range(8):
        for c in range(8):
            n=f'KEY_{r}_{c}';net='KBD_'+n
            e,=[e for e in es if kind(e)=='In' and label(e)==n]
            x,y=point(e.find('pos'));other=(x+80,y)
            t,=[t for t in es if kind(t)=='Tunnel' and label(t)==net and point(t.find('pos'))==other]
            w,=[w for w in ws if {point(p) for p in w}=={(x,y),other}]
            es.remove(e);es.remove(t);ws.remove(w)
            sinks=[t for t in es if kind(t)=='Tunnel' and label(t)==net]
            if not sinks:raise ValueError(f'no contact sinks {n}')
            for t in sinks:t.find('./elementAttributes/entry/string[2]').text='ONE' if (r,c)==(0,0) else 'ZERO'
    # Init MAR_H=0x80, KSEL row 0, clear OUT, jump to 0x8000;
    # poll IN->OUT, then jump back. SRAM write must never be active.
    program={0:(0x10,0x80),1:(0x60,1),2:(8,0),3:(0x18,0),0x8000:(0x0b,0),0x8001:(0x18,0)}
    for i,loc in enumerate(((3660,100),(4280,100))):
        e,=[e for e in es if kind(e)=='ROM' and point(e.find('pos'))==loc]
        data=e.find('./elementAttributes/entry/data')
        if len(data.text.split(','))!=65536:raise ValueError('program ROM length')
        data.text=','.join(format(program.get(j,(0,0))[i],'x') for j in range(65536))
    if mutant:
        targets=[e for e in es if kind(e)=='Tunnel' and label(e)=='VGA_VSYNC_N' and int(e.find('pos').get('x'))>20000]
        if len(targets)!=1:raise ValueError('VSYNC keyboard sink count')
        targets[0].find('./elementAttributes/entry/string[2]').text='ONE' if mutant=='sync-high' else 'ZERO'
    assert set(INPUTS)=={label(e) for e in es if kind(e)=='In'}
    assert set(OUTPUTS)<={label(e) for e in es if kind(e)=='Out'}
    return tc,prefix,program


def vectors(prefix,program,positions):
    rows=list(prefix);x=y=flags=pc=ph=ksel=stage=inp=0
    mode=out=None;release=False;prev_outclk=prev_kclk=0
    advances=reads=0;seen=set();sync_low=0
    def bit(value,n):return 'X' if value is None else (value>>n)&1
    def emit(s=0,c=0,m=0):
        nonlocal x,y,flags,pc,ph,ksel,stage,inp,mode,out,release,prev_outclk,prev_kclk,advances,reads,sync_low
        op,imm=program.get(pc,(0,0))
        if s and ph==4:
            pc=(mode<<8)|imm if op==0x18 else (pc+1)&65535
        if c:
            oc=int(ph==3 and op in (8,0x0b));kc=int(ph==3 and op==0x60)
            if ph==3 and op==0x10:mode=imm
            if kc and not prev_kclk:ksel=imm
            if oc and not prev_outclk:
                out=imm if op==8 else inp
                if op==0x0b and out is not None:
                    reads+=1;seen.add((out>>7)&1)
            prev_outclk,prev_kclk=oc,kc
        if m:
            ph=(ph+1)%5
            if ph==1 and release:
                raw=ksel&1;vs=1-((flags>>6)&1)
                stage=None if mode is None else raw|((vs if mode&128 else 0)<<7)
            elif ph==2:
                flags=(int(163<=x<187)<<5)|(int(490<=y<492)<<6)|(int(x<159 and y<480)<<7)
                sync_low+=int(490<=y<492)
            elif ph==3:release=True
            elif ph==4:
                x+=1
                if x==199:x=0;y=(y+1)%525
                advances+=1
            elif ph==0:inp=stage if release else 0
        vis=(flags>>7)&1
        values=[1,x,y,1-((flags>>5)&1),1-((flags>>6)&1),vis,ksel&1,bit(inp,0),bit(inp,7),bit(out,0),bit(out,7),bit(out,0) if vis else 0,pc&1,(pc>>15)&1,0]
        rows.append(' '.join(map(str,[c,0,1,s,m,1,1,1]+values)))
    # One non-overlapping rising edge per row, other two clocks low.
    for _ in range(positions):
        for _ in range(5):emit(s=1);emit(c=1);emit(m=1)
    assert advances==positions
    if positions==FRAME:
        assert (x,y)==(0,0) and sync_low==398 and seen=={0,1}
    print(f'PASS frame oracle {len(rows)} rows {advances} positions {sync_low} VSYNC-low positions {reads} CPU reads, bits {sorted(seen)}')
    return '\n'.join(rows)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--system',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--positions',type=int,default=FRAME);p.add_argument('--mutant',choices=('sync-high','sync-low'));a=p.parse_args()
    if not 5<=a.positions<=FRAME:raise ValueError('positions')
    root=E.parse(a.system).getroot();tc,prefix,prog=setup(root,a.mutant)
    tc.find('./elementAttributes/entry/string[2]').text='ISA1_SYSTEM_FRAME'
    tc.find('.//dataString').text='\n'+' '.join(INPUTS+OUTPUTS)+'\n'+vectors(prefix,prog,a.positions)+'\n'
    a.output.parent.mkdir(parents=True,exist_ok=True)
    E.ElementTree(root).write(a.output,encoding='utf-8',xml_declaration=True)

if __name__=='__main__':main()
