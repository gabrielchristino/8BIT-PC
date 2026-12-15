"""60-IC ALU + three-package prefetch proposal, NOT an exported schematic.
Retirement model: instruction boundaries only; no electrical or raster claim.
"""
from itertools import product
from pathlib import Path
from random import Random
from sys import argv
from xml.etree import ElementTree as ET

MARKER = 'PASS 63 IC pipeline pin plan retirement and branch bubbles four negatives; electrical qualification BLOCKED'
DATA = (13,14,15,17,18,19,20,21)
D = (2,3,4,5,6,7,8,9)
Q = (19,18,17,16,15,14,13,12)


def plan(path):
    root=ET.parse(path).getroot()
    parts={c.get('ref'):c.findtext('value') for c in root.findall('./components/comp')}
    pins={(a.get('ref'),int(a.get('pin'))):n.get('name') for n in root.findall('./nets/net') for a in n.findall('node')}
    assert sum(r.startswith('U') for r in parts)==60
    assert all(r not in parts for r in ('U21','U22','U23'))
    assert parts['U47']=='SN74HCT74N'
    assert pins['U47',11]==pins['U47',12]==pins['U47',13]=='GND'
    assert pins['U47',10]=='+5V' and pins['U47',8].startswith('unconnected-')
    assert pins['U9',5]=='PC_CLK' and pins['U16',8]=='PC_LOAD_N'
    assert pins['U20',2]=='OP5' and pins['U20',30]=='OP7'
    assert pins['U4',5]=='OP6' and pins['U107',1]=='OP6' and pins['U107',2]=='OP7'
    new=pins.copy()
    for ref,rom,prefix in (('U21','U14','OP'),('U22','U15','IMM')):
        parts[ref]='SN74HC574N'
        new.update({(ref,1):'GND',(ref,10):'GND',(ref,11):'PC_CLK',(ref,20):'+5V'})
        for i,(p,d,q) in enumerate(zip(DATA,D,Q)):
            net=f'{prefix}{i}'; raw='FETCH_'+net
            assert pins[rom,p]==net
            new[rom,p]=new[ref,d]=raw
            new[ref,q]='IR_'+net if prefix=='OP' and i in (3,4,6,7) else net
    parts['U23']='CD74HCT157E'
    new.update({('U23',1):'IR_INVALID',('U23',15):'GND',('U23',8):'GND',('U23',16):'+5V'})
    for i,a,b,y in ((3,2,3,4),(4,5,6,7),(6,14,13,12),(7,11,10,9)):
        new['U23',a]=f'IR_OP{i}';new['U23',b]='GND' if i<5 else '+5V';new['U23',y]=f'OP{i}'
    new.update({('U47',11):'PC_CLK',('U47',12):'PC_LOAD_N',('U47',13):'RUN_N',('U47',8):'IR_INVALID'})
    assert sum(r.startswith('U') for r in parts)==63
    assert len(new)-len(pins)==56
    assert len([k for k in pins if new[k]!=pins[k]])==20
    assert len([k for k,v in new.items() if v=='PC_CLK'])==len([k for k,v in pins.items() if v=='PC_CLK'])+3
    print('63 package pin plan, 20 existing pin edits, 56 new pins; three decouplers required')
    return new


def effective(op,valid,mutant=None):
    if valid:return op
    if mutant=='zero':return 0
    if mutant=='group':return op|0xc0
    return (op&0x27)|0xc0


def effects(op,acc):
    dst=(op>>2)&7
    return (dst if not op&64 and dst<5 else -1,
            (op>>6)==1,
            dst==5 and op&3!=2,
            dst>=6 and (not op&4 or bool(acc&128)))


def bubble_test():
    for op,acc in product(range(256),(0,128)):
        assert effects(effective(op,False),acc)==(-1,False,False,False)
    assert effects(effective(0,False,'zero'),0)[0]==0
    assert effects(effective(0x14,False,'group'),0)[2]
    print('512 invalid opcode/ACC7 combinations: no capture, KSEL, store or branch')


class CPU:
    def __init__(self,ops,imms,alu):
        self.ops,self.imms,self.alu=ops,imms,alu
        self.r=[0]*5;self.mem={};self.pending=None;self.writes=[];self.keys=[]
        self.pc=0;self.ir=None;self.retired=0
    def fetch(self):return self.pc,self.ops[self.pc],self.imms[self.pc]
    def drain(self):
        if self.pending is not None:
            addr,value=self.pending;self.mem[addr]=value;self.writes.append(self.pending);self.pending=None
    def execute(self,word):
        pc,op,imm=word; b,a,_,ml,mh=self.r;addr=((mh&127)<<8)|ml
        src=op&3;dst,key,write,jump=effects(op,a)
        bank=((op>>5)&1)|((op>>6)&2)
        value=(imm,self.alu[(bank<<16)|(b<<8)|a],self.mem.get(addr,0),(self.retired*17+63)&255)[src]
        if dst>=0:self.r[dst]=value
        if key:self.keys.append(imm)
        if write:self.pending=addr,value
        target=(mh<<8)|imm if jump else None
        self.retired+=1
        return (pc,op,imm,tuple(self.r),self.pending,target,tuple(self.keys[-1:]))


def compare(ops,imms,alu,count,mutant=None,pauses=False):
    a,b=CPU(ops,imms,alu),CPU(ops,imms,alu);cycles=bubbles=stalls=branches=0
    while a.retired<count:
        cycles+=1;assert cycles<3*count+20
        b.drain()
        if pauses and cycles%17==0:
            stalls+=1;continue # instruction-boundary hold; not ATX/POR simulation
        fetched=b.fetch();old=b.ir
        if old is None:
            bubbles+=1
            # Arbitrary invalid raw word is masked; explicit negatives above.
            b.ir=fetched;b.pc=(b.pc+1)&65535;continue
        a.drain(); ref=a.fetch(); want=a.execute(ref); a.pc=want[-2] if want[-2] is not None else (a.pc+1)&65535
        got=b.execute(old); assert got==want,(cycles,want,got)
        assert a.mem==b.mem and a.writes==b.writes and a.keys==b.keys
        target=got[-2]
        if target is not None:
            branches+=1;b.pc=target;b.ir=fetched if mutant=='flush' else None
        else:b.pc=(b.pc+1)&65535;b.ir=fetched
    a.drain();b.drain();assert a.mem==b.mem and a.writes==b.writes
    return cycles,bubbles,stalls,branches,len(a.writes)


def synthetic():
    # Taken and untaken JCC, wrong-path STORE/KSEL, four ALU banks,
    # forwarded read, address change, input, and loop.
    words=[(4,5),(0,3),(5,0),(0x85,0),(0xa5,0),(0x25,0),(12,0x34),(16,0),(0x14,0xa5),(6,0),
           (4,0x80),(0x1c,14),(0x14,0xee),(0x60,0xff),(4,0),(0x1c,18),(0x60,1),(0x17,0),(6,0),(0x18,0)]
    op=bytearray(65536);im=bytearray(65536)
    for i,(o,v) in enumerate(words):op[i]=o;im[i]=v
    return op,im


def timing():
    # TI SCLS148H pp5-6, SCHS153C p5, SCHS151C p5. Fetch and
    # execute budgets are separate, using PC_CLK as launch/capture.
    # Typical mix: HC574 28ns at 4.5V/50pF; HCT157/153 15/14ns
    # at 5V/15pF. Flash stays 55ns max, setup 20ns. Not same test load.
    profiles={'typical-mixed':(28,15,14,20,39),'room25':(36,29,34,20,39),'wide':(45,36,43,25,49)}
    for name,(cq,m157,m153,su,pcq) in profiles.items():
        for freq,skew in product((4,5,6.25),(3,10,21)):
            t=1000/freq;guard=skew+5
            fetch=t-pcq-55-su-guard
            # OP7 through invalid mux; conservative use select arc as bound;
            # actual mux data arc and valid FF path must be verified separately.
            execute=.8*t-cq-m157-55-m153-su-guard
            print(name,freq,skew,'fetch',round(fetch,2),'OP7 execute proxy',round(execute,2))
    assert 200-36-29-55-34-20-8==18
    assert 200-45-36-55-43-25-8==-12
    print('OPEN same-edge fetch hold, PC_CLK fanout, valid/branch setup, data feedback, store/reset, load and raster')


def main(path,report):
    plan(path);bubble_test();alu=(report/'raster60-alu4-bank.bin').read_bytes();assert len(alu)==262144
    names=('digital-cpu-sram/diagnostic_rom_',)
    for prefix in names:
        op,im=((report/(prefix+s+'.bin')).read_bytes()[:65536] for s in ('op','imm'))
        result=compare(op,im,alu,120,pauses=True);assert result[-1]==25
        print('actual CPU SRAM diagnostic 120 retirements',result)
    op,im=synthetic();result=compare(op,im,alu,4096,pauses=True);print('extended synthetic 4096 retirements',result)
    try:compare(op,im,alu,120,mutant='flush')
    except AssertionError:pass
    else:raise AssertionError('flush negative accepted')
    # ROM bank swap: compare four independently calculated values.
    def lut_ok(data):return [data[(k<<16)|(3<<8)|5] for k in range(4)]==[8,254,2,6]
    assert lut_ok(alu) and not lut_ok(alu[65536:131072]+alu[:65536]+alu[131072:])
    print('four negatives rejected (zero bubble, group-only bubble, missing flush, swapped ALU bank)')
    timing();print(MARKER)


if __name__=='__main__':main(*(Path(s) for s in argv[1:]))
