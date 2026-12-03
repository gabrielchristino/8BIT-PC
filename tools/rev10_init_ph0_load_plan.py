"""Screen moving the raster INIT clock from FRAME to PH0 on real XML.

No schematic changes, no new components; compare load and conditional
timing only. Functional startup equivalence is tested separately in RTL.
"""
import argparse
from pathlib import Path
from verify_rev9_integrated import read,require
from rev10_flags_clock_reset_audit import branch,input_allowance,PCB_PF

def check(data,verbose=True):
    parts,pins,drivers=data
    require(sum(r.startswith("U") for r in parts)==70,"wrong stage")
    require(pins.get(("U213",1))=="FLAGS_MR_N","PH3 reset candidate required")
    p0,fr=branch(data,"PH0"),branch(data,"FRAME_CLK")
    require(p0[0]=={("U1",5)} and fr[0]=={("U3",9)},"phase driver")
    require(("U1",12) in p0[1] and ("J2",1) in p0[1],"PH0 feedback/diagnostic")
    require(("U208",3) in fr[1] and ("U208",3) not in p0[1],"INIT clock")
    require(pins.get(("U208",2))=="+5V" and pins.get(("U208",1))=="RST_B_N","INIT reset/data")
    delta=input_allowance(parts["U208"])[0]
    new0,newfr=p0[2]+delta,fr[2]-delta
    require(fr[2]==52 and newfr==44,"FRAME load")
    require(new0<=50,"PH0 screening load exceeds reference")
    # PH0 -> next PH4, at nominal 128ns; INIT changes only at boot.
    # One FF, one AND, two 5ns data segments, 21ns relative skew.
    setup=128-21-13-10-2*5-5.3-1
    # First PH4 preload before PH0 changes INIT; no positive min Q assumed.
    hold_window=32-21-1
    require(abs(setup-67.7)<1e-8 and hold_window==10,"timing arithmetic")
    if verbose:
        print("PH0 endpoints",p0[3],"proxy pF",p0[2],"->",new0)
        print("FRAME endpoints",fr[3],"proxy pF",fr[2],"->",newfr)
        print("Conditional INIT-to-LOAD setup",setup,"ns; first-count hold window",hold_window,"ns (not a vendor LOAD hold margin)")
        print("PASS unchanged BOM, PH0/FRAME load comparison; remaining PH1/PH3/PH4/POR and actual routing unqualified")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("netlist",type=Path)
    a=p.parse_args()
    data=read(a.netlist)
    check(data)
    parts,pins,drivers=data
    for key,net in ((("U208",3),"PH3"),(("U208",1),"RUN_N"),(("U213",1),"POR_N")):
        try: check((parts,pins|{key:net},drivers),False)
        except ValueError as exc: print("PASS INIT clock negative",key,str(exc))
        else: raise ValueError(f"missed INIT mutation {key}")
if __name__=="__main__": main()
