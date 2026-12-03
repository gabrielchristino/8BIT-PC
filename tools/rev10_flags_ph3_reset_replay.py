"""Independent ideal-event replay of the PH3 reset candidate from XML.

Reuse the previously audited physical-pin interpreter, not a schematic
generator or Verilog model. Extend only its FF set and boot phase ordering.
The event checks do not claim metastability or recovery qualification.
"""
import argparse
from pathlib import Path
import rev10_registered_flags_replay as old
from verify_rev9_integrated import read,require

class Replay(old.Replay):
    def start(self):
        self.por=0
        self.clear_cache()
        self.async_reset()
        require(self.outputs()==(1,1,0),"POR output mismatch")
        require(self.inp("U213",1)==0,"MR not asserted during POR")
        self.por=1
        self.clear_cache()
        for cycle in range(2):
            self.edge("FRAME_CLK")
            self.edge("PH1")
            require(self.inp("U213",1)==0,"MR released before PH3")
            self.edge("PH3")
            require(self.inp("U213",1)==cycle,"MR release phase mismatch")
            self.edge("PH4")
        require(self.inp("U213",1)==1,"MR still asserted after PH3")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("netlist",type=Path)
    p.add_argument("rom",type=Path)
    a=p.parse_args()
    parts,pins,drivers=read(a.netlist)
    rom=a.rom.read_bytes()
    require(sum(r.startswith("U") for r in parts)==70,"wrong stage")
    previous=old.FFS
    old.FFS=previous+(("U47",13,12,11,10,9),)
    try:
        dut=Replay(pins,drivers,rom)
        dut.run(209000)
        dut.run(200)
        print("PASS PH3 reset XML replay: 209000 positions + 200 after POR; MR release at PH3")
        reset_c=pins["U209",13]
        for key,net in ((("U47",11),"PH1"),(("U47",11),"PH4"),
                        (("U47",13),"GND"),(("U47",12),"GND"),
                        (("U213",1),reset_c)):
            try: Replay(pins|{key:net},drivers,rom).run(200)
            except ValueError as exc:
                require("MR" in str(exc),f"wrong negative failure {key}: {exc}")
                print("PASS reset negative",key,str(exc))
            else: raise ValueError(f"missed reset mutation {key}")
        print("PASS five phase-order negative controls; electrical qualification remains open")
    finally: old.FFS=previous
if __name__=="__main__": main()
