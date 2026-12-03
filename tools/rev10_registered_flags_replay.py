"""Independent functional replay from exported flags70 XML and binary ROM.

No import of schematic generator, raster RTL or LUT generator. Interpret the
physical ACT161/ACT00/ACT08/ACT244/ACT74/Flash pins directly. Clock edges are
ideal and simultaneous; this does NOT qualify electrical skew/hold/reset.
"""
import argparse
from functools import lru_cache
from pathlib import Path
from verify_rev9_integrated import read, require

COUNTERS=("U203","U204","U205","U206","U207")
# Physical pin numbers, independent of generator constants.
A=(3,4,5,6)
Q=(14,13,12,11)
FLASH_A=(12,11,10,9,8,7,6,5,27,26,23,25,4,28,29,3,2)
FLASH_D=(13,14,15,17,18,19,20,21)
GATES=((1,2,3),(4,5,6),(9,10,8),(12,13,11))
BUFFER_A=(2,4,6,8,11,13,15,17)
BUFFER_Y=(18,16,14,12,9,7,5,3)
REG_D=(3,4,7,8,13,14,17,18)
REG_Q=(2,5,6,9,12,15,16,19)
FFS=(("U202",1,2,3,4,5),("U202",13,12,11,10,9),
     ("U208",1,2,3,4,5),("U208",13,12,11,10,9),
     ("U209",1,2,3,4,5),("U209",13,12,11,10,9))

class Replay:
    def __init__(self,pins,drivers,rom):
        self.p=pins
        self.rom=rom
        require(len(rom)==131072,"Flash size")
        # Exact live driver endpoints on the actual XML. Unconnected Qs
        # can be absent; the state still retains every physical counter bit.
        self.drivers={n:next(iter(d)) for n,d in drivers.items() if len(d)==1}
        self.q={r:0 for r in COUNTERS}
        self.ff={(r,out):0 for r,clr,d,clk,pre,out in FFS}
        self.reg=0
        self.por=0
        for r,clr,d,clk,pre,out in FFS:
            self.ff[r,out]=int(out in (9,5) and ((r,out)==("U208",9) or (r,out)==("U209",5)))
        self.mode=self.key=0
        self.phase={"PH1":0,"PH3":0,"PH4":0,"FRAME_CLK":0}
        self.evaluate=self.make_evaluator()
    def net(self,r,pin):
        return self.p[r,pin]
    def make_evaluator(self):
        @lru_cache(None)
        def get(net):
            if net in ("+5V","GND"): return int(net=="+5V")
            if net=="POR_N": return self.por
            if net=="MAR_H7": return self.mode
            if net=="KEY_RAW7": return self.key
            if net in self.phase: return self.phase[net]
            require(net in self.drivers,f"missing single driver {net}")
            r,pin=self.drivers[net]
            def inp(i): return get(self.net(r,i))
            if (r,pin) in self.ff: return self.ff[r,pin]
            if r in COUNTERS:
                if pin in Q: return self.q[r]>>Q.index(pin)&1
                if pin==15: return int(self.q[r]==15) & inp(10)
            if r=="U201" and pin in BUFFER_Y:
                require(inp(1)==inp(19)==0,"buffer disabled")
                return inp(BUFFER_A[BUFFER_Y.index(pin)])
            if r=="U213" and pin in REG_Q: return self.reg>>REG_Q.index(pin)&1
            if r=="U49" and pin==8: return inp(11)&inp(10)&inp(9)
            if r in ("U221","U222","U16","U48"):
                for a,b,y in GATES:
                    if pin==y:
                        return (inp(a)&inp(b)) ^ int(r in ("U221","U16"))
            if (r,pin)==("U105",6): return 1-inp(5)
            if r=="U212" and pin in FLASH_D:
                require(inp(22)==inp(24)==0 and inp(31)==1,"Flash not read-only enabled")
                addr=sum(inp(p)<<i for i,p in enumerate(FLASH_A))
                return self.rom[addr]>>FLASH_D.index(pin)&1
            raise ValueError(f"unsupported driver {net}: {r}.{pin}")
        return get
    def clear_cache(self): self.evaluate.cache_clear()
    def inp(self,r,pin): return self.evaluate(self.net(r,pin))
    def async_reset(self):
        # Iterate because local POR is driven by the release FF.
        for _ in range(3):
            for r,clr,d,clk,pre,out in FFS:
                c,p=self.inp(r,clr),self.inp(r,pre)
                require(c or p,"illegal simultaneous preset and clear")
                if not c or not p: self.ff[r,out]=int(not p)
            self.clear_cache()
            for r in COUNTERS:
                if not self.inp(r,1): self.q[r]=0
            if not self.inp("U213",1): self.reg=0
            self.clear_cache()
    def edge(self,phase):
        # Derive actual local clocks from buffer pin connections. All
        # devices on the edge use the old state, then commit together.
        self.phase[phase]=1
        self.clear_cache()
        self.async_reset()
        newq={}
        for r in COUNTERS:
            if self.inp(r,2):
                if not self.inp(r,1): val=0
                elif not self.inp(r,9): val=sum(self.inp(r,p)<<i for i,p in enumerate(A))
                else: val=(self.q[r]+(self.inp(r,7)&self.inp(r,10)))&15
                newq[r]=val
        newff={}
        for r,clr,d,clk,pre,out in FFS:
            if self.inp(r,clk):
                c,p=self.inp(r,clr),self.inp(r,pre)
                newff[r,out]=int(not p) if not c or not p else self.inp(r,d)
        if self.inp("U213",11):
            self.reg=sum(self.inp("U213",p)<<i for i,p in enumerate(REG_D)) if self.inp("U213",1) else 0
        self.q.update(newq)
        self.ff.update(newff)
        self.phase[phase]=0
        self.clear_cache()
        self.async_reset()
    def start(self):
        self.por=0
        self.clear_cache()
        self.async_reset()
        require(self.outputs()==(1,1,0),"POR output mismatch")
        self.por=1
        self.clear_cache()
        self.edge("PH1")
        self.edge("PH1")
        self.edge("PH4")
    def outputs(self):
        return tuple(self.evaluate(n) for n in ("VGA_HSYNC_N","VGA_VSYNC_N","VGA_VISIBLE"))
    def check(self,t):
        x=t%199
        y=t//199%525
        h=self.q["U203"]+16*self.q["U204"]
        v=self.q["U205"]+16*self.q["U206"]+256*self.q["U207"]
        require((h,v)==(57+x,3571+y),f"counter mismatch at {t}: {h},{v}")
        self.edge("FRAME_CLK")
        self.edge("PH1")
        self.edge("PH3")
        oracle=(int(not 163<=x<187),int(not 490<=y<492),int(x<159 and y<480))
        require(self.outputs()==oracle,f"output mismatch at {t}: {self.outputs()} != {oracle}")
        # Check actual allocated mux gates using the sampled VSYNC driver.
        self.mode=t&1
        self.key=(t>>1)&1
        self.clear_cache()
        require(self.inp("U102",18)==(oracle[1] if self.mode else self.key),f"IN7 mux mismatch at {t}")
        self.edge("PH4")
    def run(self,count):
        self.start()
        for t in range(count): self.check(t)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("netlist",type=Path)
    p.add_argument("rom",type=Path)
    a=p.parse_args()
    parts,pins,drivers=read(a.netlist)
    rom=a.rom.read_bytes()
    require(sum(r.startswith("U") for r in parts)==70,"wrong schematic stage")
    dut=Replay(pins,drivers,rom)
    dut.run(209000)
    dut.run(200)
    print("PASS flags70 physical-pin logical replay: 209000 positions plus POR restart 200, actual XML and binary Flash")
    # Short focused mutants; each fails at a concrete observable mismatch.
    badrom=bytearray(rom)
    badrom[57>>1|((3571&1023)<<7)]^=1
    mutants=((pins|{("U203",3):"GND"},rom,2),
             (pins|{("U205",7):"+5V"},rom,3),
             (pins|{("U203",2):"PH3"},rom,3),
             (pins,bytes(badrom),1),
             (pins|{("U221",13):pins["U221",9]},rom,8),
             (pins|{("U213",3):"GND"},rom,20),
             (pins|{("U213",4):"GND"},rom,200),
             (pins|{("U213",7):"GND"},rom,2600),
             (pins|{("U49",9):"GND"},rom,104476))
    for i,(mp,mr,n) in enumerate(mutants):
        try: Replay(mp,drivers,mr).run(n)
        except ValueError as exc: print(f"PASS negative {i}: {exc}")
        else: raise ValueError(f"missed replay mutation {i}")
    print("OPEN: ideal clocks only; ACT273 setup/hold, reset recovery, FRAME fanout and physical routes remain unqualified")
if __name__=="__main__":
    main()
