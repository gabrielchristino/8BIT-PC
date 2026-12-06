"""Actual raster67 XML fanout and conditional timing screen, NOT signoff.

Use the repository's existing screening allowances (PCB 10pF, logic 8/10pF).
Flash timing reference 30pF, logic 50pF are test conditions, not load limits.
Timing inputs: test_raster10_timed.py; ACT273 SCHS249C, ACT161 SCHS298B,
ACT244 SCAS517G, ACT00 SCAS523F, Microchip DS20005022C.
No physical capacitance, minimum delays, correlated skew or PVT measured.
"""
import argparse
from pathlib import Path
from verify_rev9_integrated import read,require
from rev10_flags_clock_reset_audit import branch
from rev10_raster10_clock_plan import CHANNELS,SINKS,ROOTS,projected_roots
from rev10_raster10_gate_plan import project

A=(12,11,10,9,8,7,6,5,27,26,23,25,4,28,29,3,2,30)
D=(13,14,15,17,18,19,20,21)
RD=(3,4,7,8,13,14,17,18)
CQ=(14,13,12,11)
OUT={
    "Q0_LINE":(("U213",2),{("U205",7),("U206",7),("U207",7),("U221",1)}),
    "Q1_H_CARRY":(("U213",5),{("U204",7)}),
    "V_LOAD_N":(("U213",6),{("U205",9),("U206",9),("U207",9)}),
    "Q3_V_CARRY":(("U213",9),{("U206",10)}),
    "Q4_V_CARRY":(("U213",12),{("U207",10)}),
    "Q5_HSYNC":(("U213",15),{("U105",13)}),
    "Q6_VSYNC":(("U213",16),{("U221",4)}),
    "VGA_VISIBLE":(("U213",19),{("TP203",1),("U48",12),("U49",11)}),
    "H_LOAD_N":(("U221",3),{("U203",9),("U204",9)}),
    "VGA_HSYNC_N":(("U105",12),{("TP201",1),("U306",15)}),
    "VGA_VSYNC_N":(("U221",6),{("TP202",1),("U306",13),("U16",13)}),
    "VISIBLE_A":(("U48",11),{("U301",p) for p in (2,5,10,13)}),
    "VISIBLE_B":(("U49",8),{("U302",p) for p in (2,5,10,13)}),
}

def audit(base,cand,verbose=True):
    parts,pins,drivers=cand
    require(sum(r.startswith("U") for r in parts)==67,"wrong candidate")
    require(parts["U212"]=="SST39SF020A-55-4I-NHE","Flash grade")
    require(parts["U213"]=="CD74ACT273M96","sample register")
    require(pins["U201",1]==pins["U201",19]=="GND","clock buffer enable")
    roots=projected_roots(base,CHANNELS)
    projected=project(base,True,True,False)
    loads={}
    def check(sig,source,sinks,expect=None,limit=None):
        actual=branch(cand,sig)
        require(actual[:2]==({source},sinks),f"physical endpoints {sig}")
        pf=actual[2]
        if expect is not None: require(pf==expect,f"projected load mismatch {sig}")
        if limit is not None: require(pf<=limit,f"screening load {sig}: {pf} > {limit}")
        loads[sig]=pf
        if verbose: print(sig,source,sorted(sinks),pf,"pF proxy",[(r,p,m,k) for r,p,m,_,k in actual[3]])
    root_nets={}
    for sig,ps in roots.items():
        src=next(iter(branch(base,sig)[0]))
        check(sig,src,ps,limit=50)
        # Unique ownership and exact sinks already established.
        # Resolve the complete XML net name at the physical driver.
        root_nets[sig]=pins[src]
    for p,(q,src,dst) in CHANNELS.items():
        require(pins["U201",p]==root_nets[src],
                f"buffer input {dst}: {pins['U201',p]} != {root_nets[src]}")
        check(dst,("U201",q),SINKS[dst],limit=50)
    for sig,(src,ps) in OUT.items():
        name={"V_LOAD_N":"Q2_V_LOAD_N","VGA_VISIBLE":"Q7_VISIBLE"}.get(sig,sig)
        check(sig,src,ps,expect=projected[name],limit=50)
    # Address outputs may have unrelated existing loads: retain and report
    # them all, compare exact source ownership and mandatory Flash endpoint.
    for i,p in enumerate(A):
        sig=f"H{i}" if i<8 else f"V{i-8}"
        ctr=203+i//4
        source=(f"U{ctr}",CQ[i%4])
        actual=branch(cand,sig)
        require(actual[0]=={source} and ("U212",p) in actual[1],f"Flash address path {sig}")
        check(sig,source,actual[1],limit=50)
    for i,(p,d) in enumerate(zip(D,RD,strict=True)):
        check(f"LUT_D{i}",("U212",p),{("U213",d)},limit=30)
    require(len(loads)==53,"audited network count")
    # Global POR may be above reference; never conceal that separate gate.
    por=branch(cand,"POR_N")
    if verbose:
        print("POR_N",por[2],"pF proxy, separate startup gate OPEN",por[3])
        print("PASS 53 actual raster/clock/Flash nets; capacitances are proxies")
    return loads

def budget(access,skew,route):
    # Same 96/64ns phase spacing and bounds as the existing raster10 screen.
    # Update the NAND feedback max from 9 to 9.5ns (ACT00 SCAS523F).
    return (96-skew-15-access-route-2-1,
            64-skew-12.3-9.5-route-5.3-1,
            64-skew-2-1)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("base",type=Path)
    p.add_argument("candidate",type=Path)
    a=p.parse_args()
    base,cand=map(read,(a.base,a.candidate))
    audit(base,cand)
    parts,pins,drivers=cand
    for key,n in ((("U201",8),"PH3"),(("U213",11),"PH3_AUX"),
                  (("U212",30),"GND"),(("U213",3),"GND"),
                  (("U301",2),"VGA_VISIBLE"),(("U42",11),"PH4"),
                  (("U201",15),"GND"),
                  (("U201",17),"/wrong_scope/LOCAL_POR_N")):
        try: audit(base,(parts,pins|{key:n},drivers),False)
        except ValueError as exc: print("PASS load negative",key,str(exc))
        else: raise ValueError(f"missed load mutation {key}")
    for access in (55,70):
        for route in (2,5,7):
            for skew in (0,10,21):
                print("CONDITIONAL",access,skew,route,
                      tuple(round(x,2) for x in budget(access,skew,route)))
    require(budget(55,10,2)[0]==11,"decode budget")
    require(budget(55,21,2)[0]==0,"zero slack boundary")
    require(budget(70,10,2)[0]<0 and budget(55,21,5)[0]<0,"negative timing screens")
    print("OPEN: actual skew/route, Flash voltage levels, POR, HSYNC/HCT14, U306, OUT alignment and PVT")
    print("PASS raster67 screening only; electrical qualification BLOCKED")

if __name__=="__main__": main()
