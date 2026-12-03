"""Screen reuse of unused CDC328A master clock outputs on flags70 XML.

No actual schematic modification. Preserve all consumers, including the
five ring feedback FFs on one physical output. Other PH/POR nets unchanged.
TI SCAS327B pp1,4,5; SCAS520J pp5,6. Reference test conditions only.
"""
import argparse
from pathlib import Path
from verify_rev9_integrated import read,require
from rev10_flags_clock_reset_audit import branch,input_allowance
from rev10_spare_inventory import nc

ROOTS={"CLK_31M25":16,"CLK_CAPTURE":3,"CLK_SRAM":6}
RING={("U1",3),("U1",11),("U2",3),("U2",11),("U3",3)}
FRAME=("U3",11)
EXTRA={
    "CLK_FRAME_POR":(2,{"CLK_31M25":{FRAME},"CLK_CAPTURE":{("U55",11)}}),
    "CLK_KSEL_CAPTURE":(5,{"CLK_CAPTURE":{("U9",11)}}),
    "CLK_POR_STAGE":(8,{"CLK_SRAM":{("U55",3)}}),
}

def plan(data,verbose=True):
    parts,pins,drivers=data
    require(sum(r.startswith("U") for r in parts)==70,"wrong reference")
    require(parts.get("U58")=="CDC328AD","clock driver model")
    for pin in (9,10,13,15): require(pins.get(("U58",pin))=="GND",f"polarity U58.{pin}")
    for pin in (2,5,8): require(nc(pins.get(("U58",pin))),f"spare U58.{pin} occupied")
    before={}
    for sig,p in ROOTS.items():
        source,sinks,_,details=branch(data,sig)
        require(source=={("U58",p)},f"master driver {sig}")
        before[sig]=sinks
        if verbose:
            for row in details: print(sig,*row)
    require(before["CLK_31M25"]==RING|{FRAME},"ring master consumers")
    require(before["CLK_CAPTURE"]=={("U5",3),("U5",11),("U6",3),("U6",11),("U7",3),("U9",11),("U55",11)},"capture master consumers")
    require(before["CLK_SRAM"]=={("U45",3),("U46",3),("U46",11),("U47",3),("U9",3),("U55",3)},"SRAM master consumers")
    after={s:set(v) for s,v in before.items()}
    for target,(pin,moves) in EXTRA.items():
        after[target]=set()
        for source,sinks in moves.items():
            require(sinks<=after[source],"missing moved consumers")
            after[source]-=sinks
            after[target]|=sinks
    require(after["CLK_31M25"]==RING,"ring split across outputs")
    flat=[p for group in after.values() for p in group]
    require(len(flat)==len(set(flat)) and set(flat)==set().union(*before.values()),"consumer loss or duplication")
    def loads(groups,cap=8,pcb=10):
        # All master sinks here are ACT74; 8pF proxy, not vendor max.
        require(all("ACT74" in parts[r] for v in groups.values() for r,p in v),"unexpected clock input model")
        return {s:pcb+len(v)*cap for s,v in groups.items()}
    old,new=loads(before),loads(after)
    require(old=={"CLK_31M25":58,"CLK_CAPTURE":66,"CLK_SRAM":58},"old master budget")
    require(new=={"CLK_31M25":50,"CLK_CAPTURE":50,"CLK_SRAM":50,"CLK_FRAME_POR":26,"CLK_KSEL_CAPTURE":18,"CLK_POR_STAGE":18},"new master budget")
    require(max(loads(after,cap=10).values())==60,"cap sensitivity")
    if verbose:
        print("Actual master endpoints; original load proxies:",old)
        print("Proposed six independent U58 outputs:",new)
        print("Sensitivity at 10pF per ACT74 input:",loads(after,cap=10))
        print("PASS all master-clock consumers conserved; five ring FFs remain on U58.16")
    return old,new

def timing(local_skew=.5,inter_output=.5,data_route=5,q_min=3):
    # D hold is a deliberately allocated 1ns guard, not a quoted
    # ACT74 D-hold specification. Also reserve 1ns independently.
    # Zero min data trace delay; setup uses max 5ns allowance.
    guard=1
    reserve=1
    same_hold=q_min-local_skew-guard-reserve
    cross_hold=q_min-local_skew-inter_output-guard-reserve
    same_setup=32-local_skew-13-data_route-3.5-reserve
    cross_setup=same_setup-inter_output
    return same_hold,cross_hold,same_setup,cross_setup

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("netlist",type=Path)
    a=p.parse_args()
    data=read(a.netlist)
    plan(data)
    parts,pins,drivers=data
    for key,net in ((("U58",15),"+5V"),(("U58",2),"PH0"),(("U1",3),"CLK_CAPTURE"),(("U9",11),"CLK_SRAM")):
        try: plan((parts,pins|{key:net},drivers),False)
        except ValueError as exc: print("PASS negative",key,str(exc))
        else: raise ValueError(f"missed master clock mutation {key}")
    require(timing()==(.5,0,9,8.5),"conditional setup/hold arithmetic")
    require(timing(local_skew=2.5)[0]<0,"late ring branch")
    require(timing(q_min=0)[0]<0,"unknown minimum delay")
    print("Conditional local ring hold / FRAME cross hold / ring setup / FRAME setup:",timing())
    print("BLOCKER: FRAME cross hold has zero residual margin; min Q at reference load is not guaranteed on PCB")
    print("OPEN: U55 stage crossing, KSEL vs capture, PC/SRAM skew and POR/phase output loading; six-output use is not signoff")
if __name__=="__main__": main()
