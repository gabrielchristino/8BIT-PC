"""Independent functional replay of the exported 67-IC XML and binary ROM.

Interpret real pin connections, not generator equations or RTL. PH0/PH2/PH4
events are ideal; no physical aperture, analog DAC or electrical approval.
"""
import argparse
from functools import lru_cache
from itertools import product
from pathlib import Path
from verify_rev9_integrated import read, require

COUNTERS=tuple(f"U{i}" for i in range(203,208))
CQ=(14,13,12,11)
FA=(12,11,10,9,8,7,6,5,27,26,23,25,4,28,29,3,2,30)
FD=(13,14,15,17,18,19,20,21)
RD=(3,4,7,8,13,14,17,18)
RQ=(2,5,6,9,12,15,16,19)
GATES=((1,2,3),(4,5,6),(9,10,8),(12,13,11))
BA=(2,4,6,8,11,13,15,17)
BY=(18,16,14,12,9,7,5,3)
FF=((1,2,3,4,5),(13,12,11,10,9))
FRAME=199*525

class Replay:
    def __init__(self,pins,drivers,rom):
        require(len(rom)==262144,"Flash length")
        self.p=pins
        self.drivers={n:next(iter(ds)) for n,ds in drivers.items() if len(ds)==1}
        self.rom=rom
        self.q=dict.fromkeys(COUNTERS,0)
        self.ff={5:0,9:0}
        self.reg=0
        self.ext={"GND":0,"+5V":1,"POR_N":0,"MAR_H7":0,"KEY_RAW7":0,
                  **dict.fromkeys(("PH0","PH1","PH2","PH3","PH4","FRAME_CLK"),0),
                  **dict.fromkeys((f"OUT{i}" for i in range(8)),0)}
        self.get=lru_cache(None)(self.evaluate)
    def clear(self):
        self.get.cache_clear()
    def inp(self,r,p):
        return self.get(self.p[r,p])
    def evaluate(self,n):
        if n in self.ext: return self.ext[n]
        require(n in self.drivers,f"missing unique driver {n}")
        r,p=self.drivers[n]
        def inp(i): return self.inp(r,i)
        if r in COUNTERS and p in CQ: return self.q[r]>>CQ.index(p)&1
        if r=="U202" and p in self.ff: return self.ff[p]
        if r=="U201" and p in BY:
            require(inp(1)==inp(19)==0,"buffer disabled")
            return inp(BA[BY.index(p)])
        if r=="U212" and p in FD:
            require(inp(22)==inp(24)==0 and inp(31)==1,"Flash read enable")
            a=sum(inp(k)<<i for i,k in enumerate(FA))
            return self.rom[a]>>FD.index(p)&1
        if r=="U213" and p in RQ: return self.reg>>RQ.index(p)&1
        if r=="U105" and p in (6,12): return 1-inp({6:5,12:13}[p])
        if r=="U49" and p==8: return inp(11)&inp(10)&inp(9)
        if r in ("U16","U221","U48","U301","U302"):
            for a,b,y in GATES:
                if p==y: return (inp(a)&inp(b))^int(r in ("U16","U221"))
        raise ValueError(f"unsupported driver {r}.{p}: {n}")
    def reset(self):
        for _ in range(2):
            for clr,d,clk,pre,out in FF:
                c,p=self.inp("U202",clr),self.inp("U202",pre)
                require(c or p,"invalid FF reset")
                if not c or not p: self.ff[out]=int(not p)
            self.clear()
        for r in COUNTERS:
            if not self.inp(r,1): self.q[r]=0
        if not self.inp("U213",1): self.reg=0
        self.clear()
    def edge(self,phase):
        self.ext[phase]=1
        self.clear()
        # Simultaneous sampling: evaluate all inputs from old state.
        next_q={}
        next_ff={}
        next_reg=self.reg
        for r in COUNTERS:
            if self.inp(r,2):
                if not self.inp(r,1): v=0
                elif not self.inp(r,9):
                    v=sum(self.inp(r,p)<<i for i,p in enumerate((3,4,5,6)))
                else: v=(self.q[r]+(self.inp(r,7)&self.inp(r,10)))&15
                next_q[r]=v
        for clr,d,clk,pre,out in FF:
            if self.inp("U202",clk):
                c,p=self.inp("U202",clr),self.inp("U202",pre)
                require(c or p,"invalid FF reset")
                next_ff[out]=int(not p) if not c or not p else self.inp("U202",d)
        if self.inp("U213",11):
            next_reg=sum(self.inp("U213",p)<<i for i,p in enumerate(RD)) if self.inp("U213",1) else 0
        self.q.update(next_q)
        self.ff.update(next_ff)
        self.reg=next_reg
        self.ext[phase]=0
        self.clear()
        self.reset()
    def xy(self):
        return (self.q["U203"]+16*self.q["U204"],
                (self.q["U205"]+16*self.q["U206"]+256*self.q["U207"])&1023)
    def rgb(self,c):
        self.ext.update({f"OUT{i}":c>>i&1 for i in range(8)})
        self.clear()
        # RGB_SEL is sheet-local in the exported XML. Resolve the exact
        # net at the TMUX1134 physical select pin, not a bare label.
        result=0
        for i in range(8):
            group,channel=divmod(i,4)
            ref=f"U{303+group}"
            pin=(1,10,11,20)[channel]
            net=self.p[ref,pin]
            require(net.split("/")[-1]==f"RGB_SEL{i}",f"RGB select endpoint {ref}.{pin}: {net}")
            require(self.drivers.get(net)==(f"U{301+group}",GATES[channel][2]),
                    f"RGB select driver {ref}.{pin}: {net}")
            result|=self.get(net)<<i
        return result
    def sync(self):
        return self.inp("U306",15),self.inp("U306",13)
    def start(self):
        self.ext["POR_N"]=0
        self.clear()
        self.reset()
        require(self.xy()==(0,0),"POR counters")
        require(self.sync()==(1,1),"POR sync")
        require(self.rgb(255)==0,"POR RGB blanking")
        self.ext["POR_N"]=1
        self.clear()
        # PH0 already high at POR exit; first active edge is next cycle.
        for i in range(2):
            self.edge("PH2")
            self.edge("PH4")
            self.edge("PH0")
            require(self.inp("U213",1)==i,"PH0 reset release")
        require(self.xy()==(0,0),"first count before sample")
    def check_outputs(self,x,y,color,mode,key):
        hs,vs=int(not 163<=x<187),int(not 490<=y<492)
        visible=x<159 and y<480
        require(self.sync()==(hs,vs),f"sync mismatch {x},{y}")
        require(self.rgb(color)==(color if visible else 0),f"RGB mismatch {x},{y}")
        self.ext.update(MAR_H7=mode,KEY_RAW7=key)
        self.clear()
        require(self.inp("U102",18)==(vs if mode else key),f"IN7 mux mismatch {x},{y}")
    def trace(self,n):
        self.start()
        for i in range(n):
            x,y=i%199,(i//199)%525
            require(self.xy()==(x,y),f"count mismatch at {i}: {self.xy()}")
            self.edge("PH2")
            self.check_outputs(x,y,i&255,i&1,(i>>1)&1)
            self.edge("PH4")
            self.edge("PH0")
    def state(self,x,y):
        self.q.update(zip(COUNTERS,(x&15,x>>4,y&15,(y>>4)&15,y>>8),strict=True))
        self.clear()
    def exhaustive(self):
        self.start()
        for y in range(1024):
            for x in range(256):
                self.state(x,y)
                self.edge("PH2")
                self.check_outputs(x,y,(x^y)&255,x&1,y&1)
                self.edge("PH4")
                want=(0,0 if y>=524 else y+1) if x>=198 else (x+1,y)
                require(self.xy()==want,f"state transition {x},{y}: {self.xy()} != {want}")
        for x,y in ((0,0),(159,0),(0,490)):
            self.state(x,y)
            self.edge("PH2")
            for c in range(256):
                for mode,key in product((0,1),repeat=2):
                    self.check_outputs(x,y,c,mode,key)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("netlist",type=Path)
    ap.add_argument("rom",type=Path)
    a=ap.parse_args()
    parts,pins,drivers=read(a.netlist)
    require(sum(r.startswith("U") for r in parts)==67,"wrong candidate")
    rom=a.rom.read_bytes()
    dut=Replay(pins,drivers,rom)
    dut.trace(2*FRAME)
    dut.trace(400)
    print("PASS raster67 XML two frames and POR restart: 209350 positions")
    dut.exhaustive()
    print("PASS 262144 address transitions plus 3072 RGB/mux combinations")
    bad=bytearray(rom)
    bad[163]^=32
    for key,net,blob,n,reason in (
        (("U203",2),"PH2",rom,200,"count mismatch"),
        (("U213",11),"PH3",rom,2,"RGB mismatch"),
        (("U202",3),"PH1",rom,2,"PH0 reset release"),
        (("U204",7),"GND",rom,20,"count mismatch"),
        (("U221",13),pins["U221",9],rom,8,"IN7 mux mismatch"),
        (("U301",2),"+5V",rom,160,"POR RGB blanking"),
        (("U212",30),"GND",rom,199*512+2,"RGB mismatch"),
        (None,None,bytes(bad),164,"sync mismatch"),
    ):
        mp=pins if key is None else pins|{key:net}
        try: Replay(mp,drivers,blob).trace(n)
        except ValueError as exc:
            require(reason in str(exc),f"unexpected negative {key}: {exc}")
            print("PASS negative",key,str(exc))
        else: raise ValueError(f"missed negative {key}")
    # Inject after successful POR to test operational blanking independently
    # of the earlier reset check; do not suppress either assertion.
    for key in (("U301",2),("U302",2)):
        live=Replay(pins,drivers,rom)
        live.start()
        live.state(159,0)
        live.edge("PH2")
        live.check_outputs(159,0,255,0,0)
        live.p=pins|{key:"+5V"}
        live.clear()
        try:
            live.check_outputs(159,0,255,0,0)
        except ValueError as exc:
            require(str(exc)=="RGB mismatch 159,0",f"unexpected active blanking failure {key}: {exc}")
            print("PASS negative active blanking",key,str(exc))
        else:
            raise ValueError(f"missed active blanking mutation {key}")
    print("PASS raster67 independent XML replay; electrical qualification BLOCKED")
if __name__=="__main__": main()
