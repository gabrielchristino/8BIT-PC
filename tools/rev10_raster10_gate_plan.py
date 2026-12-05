"""Audit existing gates and projected raster10 output loading on sixmux XML.

No generated 67-IC schematic or physical timing signoff. Compare tied-input
NAND vs NAND with one input at VCC, and direct blanking vs two existing
gates released by removing old raster equations. Keep all VGA/keyboard sinks.
"""
import argparse
from itertools import product
from pathlib import Path
from rev10_flags_clock_reset_audit import branch,input_allowance,PCB_PF
from rev10_spare_inventory import nc,audit
from rev10_sync_mux_allocation import PLAN
from verify_rev9_integrated import read,require

G,V="GND","+5V"
REMOVE={"U208","U209","U222"}
# Existing sections released by moving flags to LUT.
PARK={
    ("U47",13):G,("U47",12):G,("U47",11):G,("U47",10):V,
    ("U47",9):None,("U47",8):None,
    ("U48",12):G,("U48",13):G,("U48",11):None,
    ("U49",11):G,("U49",10):G,("U49",9):G,("U49",8):None,
}
OLD={
    ("U47",13):"RST_B_N",("U47",12):V,("U47",11):"SCAN_CLK_B",
    ("U47",10):V,("U47",9):"FLAGS_MR_N",("U47",8):None,
    ("U48",12):"INIT",("U48",13):"LINE_N",("U48",11):"H_LOAD_N",
    ("U49",11):"V0_FLAG",("U49",10):"V1_FLAG",("U49",9):"V2_FLAG",("U49",8):"V_FULL",
    ("U221",1):"H0_FLAG",("U221",2):"H1_FLAG",("U221",3):"LINE_N",
    ("U221",4):"LINE_EN",("U221",5):"V_FULL",("U221",6):"V_NOT_LAST",
}
OUTPUTS={
    "VGA_HSYNC_N":(("U208",9),{("TP201",1),("U306",15)}),
    "VGA_VSYNC_N":(("U209",5),{("TP202",1),("U306",13),("U16",13)}),
    "VGA_VISIBLE":(("U209",9),{("TP203",1)}|{(r,p) for r in ("U301","U302") for p in (2,5,10,13)}),
}
def local(n):
    return n.split("/")[-1] if n else n

def matches(got,want):
    return nc(got) if want is None else local(got)==want

def baseline(data):
    parts,pins,drivers=data
    require(sum(r.startswith("U") for r in parts)==70 and len(parts)==224,"sixmux count")
    require(parts["U221"]=="SN74ACT00DR" and parts["U105"]=="SN74HCT14DR","gate models")
    require(parts["U213"]=="CD74ACT273M96","register model")
    require(parts["U48"]=="SN74ACT08D" and parts["U49"]=="SN74ACT11D","released gate models")
    require(pins["U105",13]==G and nc(pins.get(("U105",12))),"U105F not free")
    require(pins["U213",1]=="FLAGS_MR_N","register reset baseline")
    for k,v in (OLD|PLAN).items():
        require(matches(pins.get(k),v),f"baseline pin {k}: {pins.get(k)} != {v}")
    for sig,(driver,sinks) in OUTPUTS.items():
        require(branch(data,sig)[:2]==({driver},sinks),f"external output topology {sig}")
    for sig,src,sinks in (
        ("FLAGS_MR_N",("U47",9),{("U213",1)}),
        ("H_LOAD_N",("U48",11),{("U203",9),("U204",9)}),
        ("V_LOAD_N",("U222",11),{("U205",9),("U206",9),("U207",9)}),
        ("V_FULL",("U49",8),{("U221",5)}),
        ("INIT",("U208",5),{("U48",12),("U222",12)}),
    ):
        require(branch(data,sig)[:2]==({src},sinks),f"old raster net {sig}")
    # Do not silently remove any pin on an unrelated IC connected to
    # an obsolete raster output. All freed sections have explicit scope.
    for sig in ("LINE_N","V_NOT_LAST","H0_FLAG","H1_FLAG","V0_FLAG","V1_FLAG","V2_FLAG"):
        source,sinks,_,_=branch(data,sig)
        require(all(r in {"U203","U204","U205","U206","U207","U213","U221","U222"} or (r,p) in PARK
                    for r,p in source|sinks),f"unexpected surviving sink {sig}")
    parked=pins|PARK
    rows={(r[0],r[3]):r[4] for r in audit(parts,parked)}
    require(all(rows[k]=="free" for k in (("U47",2),("U48",4),("U49",3))),"reclaimed gate not parked")
    return parts

def project(data,constant_input,split_visible,verbose=True):
    parts=baseline(data)
    q0={("U205",7),("U206",7),("U207",7),("U221",1)}
    q6={("U221",4)}
    if not constant_input:
        q0.add(("U221",2))
        q6.add(("U221",5))
    visible=OUTPUTS["VGA_VISIBLE"][1]
    groups={
        "Q0_LINE":q0,"Q1_H_CARRY":{("U204",7)},
        "Q2_V_LOAD_N":{("U205",9),("U206",9),("U207",9)},
        "Q3_V_CARRY":{("U206",10)},"Q4_V_CARRY":{("U207",10)},
        "Q5_HSYNC":{("U105",13)},"Q6_VSYNC":q6,
        "H_LOAD_N":{("U203",9),("U204",9)},
        "VGA_HSYNC_N":OUTPUTS["VGA_HSYNC_N"][1],
        "VGA_VSYNC_N":OUTPUTS["VGA_VSYNC_N"][1],
        "Q7_VISIBLE":visible,
    }
    if split_visible:
        groups["Q7_VISIBLE"]={("TP203",1),("U48",12),("U49",11)}
        groups["VISIBLE_A"]={k for k in visible if k[0]=="U301"}
        groups["VISIBLE_B"]={k for k in visible if k[0]=="U302"}
        require((groups["Q7_VISIBLE"]&visible)|groups["VISIBLE_A"]|groups["VISIBLE_B"]==visible,
                "blanking sink coverage")
    flat=[k for ps in groups.values() for k in ps]
    require(len(flat)==len(set(flat)),"duplicate projected sink")
    loads={s:PCB_PF+sum(input_allowance(parts[r])[0] for r,p in ps) for s,ps in groups.items()}
    require(loads["Q0_LINE"]==(48 if constant_input else 56),"line proxy regression")
    require(loads["Q7_VISIBLE"]==(36 if split_visible else 84),"visible proxy regression")
    if split_visible:
        require(loads["VISIBLE_A"]==loads["VISIBLE_B"]==42,"blanking branch proxy")
    if verbose:
        print("PLAN",constant_input,split_visible)
        for net,pf in loads.items():
            print(net,pf,"pF proxy",sorted(groups[net]))
        print("ABOVE50",sorted(n for n,pf in loads.items() if pf>50))
    return loads

def truth():
    # NAND(a,VCC) is the same Boolean inverse as NAND(a,a).
    # Two new visible buffers are AND(q7,1) and AND(q7,1,1).
    for q in (0,1):
        require(1-(q&1)==1-(q&q),"inverter equivalence")
        require(q&1==q and q&1&1==q,"blanking equivalence")
    for mode,key,vs in product((0,1),repeat=3):
        term_k=1-(key&(1-mode))
        term_s=1-(mode&vs)
        require(1-(term_k&term_s)==(vs if mode else key),"mux equivalence")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("netlist",type=Path)
    a=p.parse_args()
    data=read(a.netlist)
    truth()
    for constant,split in product((False,True),repeat=2):
        loads=project(data,constant,split)
        require((max(loads.values())<=50)==(constant and split),"load screening outcome")
    parts,pins,drivers=data
    for key,value in (
        (("U105",13),"LIVE"),(("U105",12),"LIVE"),
        (("U221",13),"KEY_TERM_N"),(("U48",12),"LIVE"),
        (("U49",11),"LIVE"),(("U47",9),"LIVE"),
        (("U302",13),"GND"),(("U306",13),"GND"),
    ):
        try: baseline((parts,pins|{key:value},drivers))
        except ValueError as exc: print("PASS negative",key,str(exc))
        else: raise ValueError(f"missed baseline mutation {key}")
    print("PASS gate ownership, projected loads, 8 mux combinations, eight negatives")
    print("OPEN HCT14 and U306 electrical limits, buffer timing/OUT alignment, actual PCB loading, netlist67")
if __name__=="__main__": main()
