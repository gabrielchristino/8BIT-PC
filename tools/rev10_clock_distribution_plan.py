"""Compare clock distribution plans using the real flags70 KiCad XML.

Screen only: no schematic modification, timing qualification, or inferred
guarantee at the reference 50pF. Explicitly retain reset and phase-ring risks.
"""
import argparse
from pathlib import Path
from rev10_flags_clock_reset_audit import branch,input_allowance,NETS,PCB_PF
from verify_rev9_integrated import read,require

# Existing ACT244 inputs, sinks and phase-ring feedback must be retained.
# Model the approved PH3 MR alternative first (U47B, no new package).
def original(data):
    parts,pins,drivers=data
    return {s:set(branch(data,s)[1]) for s in NETS}

def load(parts,sinks):
    return PCB_PF+sum(input_allowance(parts[r])[0] for r,p in sinks)

def reset_overlay(data):
    parts,pins,drivers=data
    require(all(pins.get(("U47",p))==v for p,v in ((13,"GND"),(12,"GND"),(11,"GND"),(10,"+5V"))),
            "U47B not parked")
    nets=original(data)
    nets["RST_C_N"].remove(("U213",1))
    nets["RST_B_N"].add(("U47",13))
    nets["SCAN_CLK_B"].add(("U47",11))
    nets["FLAGS_MR_N"]={("U213",1)}
    return nets

def moved(nets,source,target,sinks,new_input=None):
    require(target not in nets,f"duplicate branch {target}")
    require(sinks<=nets[source],f"missing source endpoint {source}: {sinks-nets[source]}")
    nets[source]-=sinks
    if new_input:
        require(new_input not in nets[source],"duplicate buffer input")
        nets[source].add(new_input)
    nets[target]=set(sinks)

def reuse70(data):
    # Consolidate scan clocks, four ACT74 inputs (including U47B).
    # Free U201 input 6/output14 for a probe + keyboard-reset branch.
    # Keep two PH3 input pins, move J2.4 and U7.11 off phase-ring output.
    nets=reset_overlay(data)
    require(nets["SCAN_CLK_A"]=={("U208",11)},"SCAN A endpoints")
    nets["SCAN_CLK_B"]|=nets.pop("SCAN_CLK_A")
    moved(nets,"PH3","PH3_AUX",{("J2",4),("U7",11)})
    return nets

def split71(data):
    # Keep ring D feedback, both phase-inverter/decoder paths not moved
    # unless listed, and all U201 input sources (no extra VGA buffer level).
    nets=reset_overlay(data)
    # One ACT244, 7 independently driven channels, eighth parked.
    # Do NOT short outputs. New reference hypothetical, no schematic.
    plans=(
      ("PH1","PH1_AUX",{("J2",2),("U102",11)},2),
      ("PH3","PH3_AUX",{("J2",4),("U4",6),("U107",6)},4),
      ("PH4","PH4_AUX",{("J2",5),("U42",11),("U54",4)},6),
      ("FRAME_CLK","FRAME_AUX",{("U103",11),("U208",3)},8),
      ("POR_N","POR_RING_A",{("U1",4),("U1",13),("U2",1),("U2",13)},11),
      ("POR_N","POR_RING_B",{("U3",1),("U3",13),("U8",1),("U8",13)},13),
      ("POR_N","POR_VIDEO",{("U202",1),("U202",13)},15),
    )
    for source,target,sinks,pin in plans: moved(nets,source,target,sinks,("U214",pin))
    return nets

def audit(data):
    parts=dict(data[0])
    require(sum(r.startswith("U") for r in parts)==70,"wrong candidate")
    require("U214" not in parts,"hypothetical ref occupied")
    old=reset_overlay(data)
    a=reuse70(data)
    b=split71(data)
    parts["U214"]="SN74ACT244DWR"
    def loads(n): return {k:load(parts,v) for k,v in n.items()}
    before,one,two=map(loads,(old,a,b))
    for label,values in (("70 reset overlay",before),("70 reuse",one),("71 buffer",two)):
        print(label,values)
    require({k:before[k] for k in ("PH1","PH3","PH4","FRAME_CLK","POR_N")}==
            {"PH1":54,"PH3":68,"PH4":68,"FRAME_CLK":52,"POR_N":90},"global reference changed")
    require(one["PH3"]==50 and one["SCAN_CLK_B"]==42 and one["PH3_AUX"]==28,"reuse load")
    require({k:two[k] for k in ("PH1","PH3","PH4","FRAME_CLK","POR_N")}==
            {"PH1":42,"PH3":50,"PH4":50,"FRAME_CLK":42,"POR_N":34},"split load")
    require(max(two.values())<=50,"split plan exceeds reference")
    require(max(one.values())>50,"reuse must not claim all roots solved")
    # All sinks (including debug headers) conserved, excluding new input pins.
    for n in (a,b):
        flat=[k for sinks in n.values() for k in sinks if k[0]!="U214"]
        original_flat=[k for sinks in old.values() for k in sinks]
        require(len(flat)==len(set(flat)) and set(flat)==set(original_flat),"endpoint lost/duplicated")
    require(all(k in b[s] for s,k in (("PH1",("U2",2)),("PH3",("U3",2)),("PH4",("U1",2)),("PH4",("U3",12)))),"phase ring D feedback altered")
    print("PASS endpoint conservation and all seven hypothetical buffer branches")
    # An extra ACT244 delay consumes timing, even if capacitance improves.
    # No previous path slack is assumed. Root max/min buffer envelope is
    # 1.5..10ns at reference load, plus 5ns path allowance, 1ns reserve.
    extra=10+5+1
    require(extra==16,"buffer budget")
    print("Additional conditional path allowance per newly buffered consumer:",extra,"ns")
    print("BLOCKER 70: PH1/PH4/FRAME/POR remain above reference; U7 reset latency changed")
    print("BLOCKER 71: PH1 keyboard sampling, PH3 decode, PH4 STORE/PC, FRAME keyboard/INIT, POR release skew across ring; no signoff")
    print("OPEN: both plans have assumed input/PCB pF, simultaneous switching, reset aperture and layout constraints")
    return before,one,two

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("netlist",type=Path)
    a=p.parse_args()
    data=read(a.netlist)
    audit(data)
    # Mutations must fail for explicit endpoint reasons.
    parts,pins,drivers=data
    for key,net in ((("J2",4),"PH4"),(("U42",11),"PH3"),(("U47",11),"PH3"),(("U202",13),"RUN_N")):
        try: audit((parts,pins|{key:net},drivers))
        except (ValueError,KeyError) as exc: print("PASS negative",key,str(exc))
        else: raise ValueError(f"missed distribution mutation {key}")
    print("PASS four endpoint negative controls")
if __name__=="__main__": main()
