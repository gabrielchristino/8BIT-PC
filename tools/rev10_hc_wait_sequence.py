"""Netlist-derived ideal control sequence comparison; not full CPU or STA."""
from pathlib import Path
from random import Random
from sys import argv
from xml.etree import ElementTree as ET

MARKER = 'PASS five six phase sequential control trace 4096 cycles four negatives; electrical qualification BLOCKED'
FF = ('U1','U2','U3','U5','U6','U7','U8','U9','U45','U46','U47')
WATCH = ('CLK_OPB','CLK_ACC','CLK_OUT','CLK_MAR_L','CLK_MAR_H','KSEL_CLK',
         'PC_CLK','FRAME_CLK','V_CLK','H_CLK','RAM_WE_N','STORE_OE_N','RAM_OE_N','PENDING','RUN_N','KBD_INPUT_RUN_N')
CLOCKS = ('CLK_SRAM','CLK_CAPTURE','CLK_31M25')

def read(path):
    root = ET.parse(path).getroot()
    return {(a.get('ref'),int(a.get('pin'))):n.get('name') for n in root.findall('./nets/net') for a in n.findall('node') if a.get('pin').isdigit()}

class Model:
    def __init__(self,n):
        self.n=n; self.ext={'GND':0,'+5V':1,'ATX_POR_A_N':0,'ATX_POR_B_N':0,'ATX_REQ_N':0,'ATX_QUAL':0,'ATX_PG_CLEAN':0,'ATX_FAULT_N':1,'/Raster VGA/LOCAL_POR_N':0,'VISIBLE_A':0,'VISIBLE_B':0}
        self.ext.update({k:0 for k in CLOCKS});self.ext.update({f'OP{i}':0 for i in range(8)})
        self.q={(r,k):0 for r in FF for k in (0,1)};self.last={};self.trace=[];self.values={};self.settle()
    def settle(self):
        n=self.n
        def val(r,p):return v.get(n[r,p],0)
        def out(r,p,x):v[n[r,p]]=int(bool(x))
        for _ in range(24):
            v=self.ext.copy()
            for (r,k),q in self.q.items():
                a,b=(5,6) if k==0 else (9,8);out(r,a,q);out(r,b,not q)
            # HC244 passes four phase signals and reset signals.
            for a,b in ((2,18),(4,16),(6,14),(8,12),(11,9),(13,7),(15,5),(17,3)):
                out('U201',b,val('U201',a))
            for r in ('U4','U107'):
                select=sum(val(r,p)<<i for i,p in enumerate((1,2,3)))
                enable=val(r,6) and not(val(r,4) or val(r,5))
                for i,p in enumerate((15,14,13,12,11,10,9,7)):out(r,p,not(enable and select==i))
            for a,b,c in ((1,2,3),(4,5,6)):
                # DST5_PRE and WE_WINDOW_D are the only used U48 outputs here.
                out('U48',c,val('U48',a) and val('U48',b))
            out('U44',7,not val('U44',1) and val('U44',(6,5,4,3)[val('U44',14)+2*val('U44',2)]))
            for a,b,c,d in ((1,2,13,12),(3,4,5,6)):
                out('U49',d,val('U49',a) and val('U49',b) and val('U49',c))
            # U231 ATX_ADMIT = EXEC_ALLOW & external ATX_QUAL.
            out('U54',3,val('U54',1) and val('U54',2))
            v['ATX_ADMIT']=v['EXEC_ALLOW'] and v['ATX_QUAL']
            for a,b,c in ((4,5,6),(9,10,8)):
                out('U54',c,val('U54',a) and val('U54',b))
            new=self.q.copy();clocks={}
            for (r,k),q in self.q.items():
                clr,d,clk,pre=(1,2,3,4) if k==0 else (13,12,11,10)
                cl,pr=val(r,clr),val(r,pre);c=val(r,clk);clocks[r,k]=c
                assert cl or pr,(r,k,'both asynchronous inputs asserted')
                if not cl:new[r,k]=0
                elif not pr:new[r,k]=1
                elif c and not self.last.get((r,k),0):new[r,k]=val(r,d)
            for name in WATCH:
                if name in self.values and v.get(name,0)!=self.values[name]:self.trace.append((name,v.get(name,0)))
            self.values=v;self.last=clocks
            if new==self.q:return
            self.q=new
        raise AssertionError('delta-cycle did not settle')
    def set(self,**values):self.ext.update(values);self.settle()
    def pulse(self,c):self.set(**{c:1});self.set(**{c:0})
    def snapshot(self):return tuple(self.values.get(k,0) for k in WATCH)
    def phase(self,order):
        bits=[p for p in order if self.values.get(p,0)]
        assert len(bits)==1,bits
        return bits[0]

def compare(base,trial,count=4096):
    a,b=Model(base),Model(trial);order=('PH0','PH1','PH2','PH3','PH4');new=order[:3]+('PH2_WAIT',)+order[3:]
    for m in (a,b):m.set(ATX_POR_A_N=1,ATX_POR_B_N=1,ATX_REQ_N=1,ATX_QUAL=1,ATX_PG_CLEAN=1)
    rng=Random(357);events=0; writes=0
    for i in range(count):
        op=i%256 if i<256 else rng.randrange(256)
        req=int(i%97 not in (0,1,2));qual=int(i%131 not in (0,1,2))
        ext={f'OP{k}':(op>>k)&1 for k in range(8)};ext.update(ATX_REQ_N=req and qual,ATX_QUAL=qual)
        for m in (a,b):m.set(**ext);m.trace.clear()
        for phase in order:
            assert a.phase(order)==phase
            assert b.phase(new)==phase
            for c in CLOCKS:
                a.pulse(c);b.pulse(c)
                if phase=='PH2' and c=='CLK_31M25':
                    assert b.phase(new)=='PH2_WAIT'
                    before=b.snapshot()
                    b.pulse('CLK_SRAM');b.pulse('CLK_CAPTURE')
                    assert b.snapshot()==before,(i,phase,'wait observable change')
                    b.pulse('CLK_31M25')
                assert a.snapshot()==b.snapshot(),(i,phase,c,a.snapshot(),b.snapshot())
            assert not (not a.values['STORE_OE_N'] and not a.values['RAM_OE_N']),('bus contention',i,phase)
        assert a.trace==b.trace,(i,op,a.trace,b.trace)
        events+=len(a.trace);writes+=a.trace.count(('RAM_WE_N',0))
    assert events>count and writes>0
    print(count,'cycles',events,'matched output transitions',writes,'write pulses; all 256 opcodes, request/qualification interruptions')

def main(base,trial):
    compare(base,trial)
    for key,net in ((('U2',12),'PH2'),(('U47',12),'PH1'),(('U47',13),'GND'),(('U47',2),'PH2')):
        try:compare(base,trial|{key:net},64)
        except AssertionError:pass
        else:raise AssertionError(('negative accepted',key))
    print(MARKER)

if __name__=='__main__':main(read(Path(argv[1])),read(Path(argv[2])))
