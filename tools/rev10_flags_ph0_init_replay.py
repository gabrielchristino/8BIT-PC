"""Replay the PH0 INIT XML with explicit reset seed and phase order.

Use the existing physical-pin evaluator (no generator or HDL imports).
PH0 and FRAME coincide in steady state but PH0 is high in POR. Model
the POR rising PH0 edge with reset asserted; the HDL regression separately
tests the actual phase-ring waveforms and reset offsets.
"""
import argparse
from pathlib import Path
import rev10_registered_flags_replay as old
import rev10_flags_ph3_reset_replay as ph3
from verify_rev9_integrated import read,require

class Replay(ph3.Replay):
    def __init__(self,*args):
        super().__init__(*args)
        self.phase["PH0"]=0

    def edge(self,phase):
        if phase=="FRAME_CLK":
            # Steady-state event: both outputs rise, not a substituted
            # connection. No raster consumer remains on FRAME_CLK.
            self.phase["FRAME_CLK"]=1
            super().edge("PH0")
            self.phase["FRAME_CLK"]=0
            self.clear_cache()
        else:
            super().edge(phase)

    def start(self):
        self.por=0
        self.clear_cache()
        self.async_reset()
        self.edge("PH0")
        require(self.ff["U208",5]==0,"INIT high during POR")
        require(self.outputs()==(1,1,0),"POR output mismatch")
        require(self.inp("U213",1)==0,"MR not asserted during POR")
        self.por=1
        self.clear_cache()
        for cycle in range(2):
            # No PH0 rising edge at release: the ring starts in PH0.
            # On the second cycle PH0 and FRAME rise together.
            if cycle: self.edge("FRAME_CLK")
            self.edge("PH1")
            require(self.inp("U213",1)==0,"MR released before PH3")
            self.edge("PH3")
            require(self.inp("U213",1)==cycle,"MR release phase mismatch")
            require(self.ff["U208",5]==0,"INIT before first preload")
            self.edge("PH4")
        require(self.inp("U213",1)==1,"MR still asserted after PH3")
        require(tuple(self.q[r] for r in old.COUNTERS)==(9,3,3,15,13),"first preload mismatch")

    def check(self,t):
        super().check(t)
        require(self.ff["U208",5]==1,"INIT not released at PH0")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("netlist",type=Path)
    p.add_argument("rom",type=Path)
    a=p.parse_args()
    parts,pins,drivers=read(a.netlist)
    require(sum(r.startswith("U") for r in parts)==70,"wrong stage")
    rom=a.rom.read_bytes()
    previous=old.FFS
    old.FFS=previous+(("U47",13,12,11,10,9),)
    try:
        dut=Replay(pins,drivers,rom)
        dut.run(209000)
        dut.run(200)
        print("PASS PH0 INIT XML replay: 209000 positions + 200 after POR; first preload and phase order")
        for key,net,reason in (
            (("U208",3),"PH3","INIT before first preload"),
            (("U208",3),"GND","INIT not released at PH0"),
            (("U208",2),"GND","INIT not released at PH0")):
            try: Replay(pins|{key:net},drivers,rom).run(1)
            except ValueError as exc:
                require(reason in str(exc),f"wrong negative failure {key}: {exc}")
                print("PASS PH0 replay negative",key,str(exc))
            else: raise ValueError(f"missed INIT mutation {key}")
        print("PASS three INIT phase/data negative controls; ideal events only")
    finally: old.FFS=previous
if __name__=="__main__": main()
