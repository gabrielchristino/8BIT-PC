"""Compare PH4 fanout on the actual flags70-ph3dist XML.

No schematic or clock changes. Consider reusing the existing H/V ACT244
outputs for STORE and the diagnostic header. Compare a spare AND buffer
and a probe-only move. Keep PC_STEP and ring feedback on direct PH4.

TI SN74ACT574 SCAS537F p5: setup 2.5ns, hold 1ns, CLK pulse 4ns,
Q max12ns, CI typical4.5pF. Reference conditions, not measured PCB.
"""
import argparse
from itertools import product
from pathlib import Path
from rev10_flags_clock_reset_audit import branch,input_allowance,PCB_PF
from rev10_spare_inventory import nc
from verify_rev9_integrated import read,require

PH4_SINKS={("J2",5),("U1",2),("U201",2),("U201",4),
           ("U3",12),("U42",11),("U54",4)}
ROOTS=("PH4","H_CLK","V_CLK")
STORE=("U42",11)
PROBE=("J2",5)

def loads(parts,groups):
    return {s:PCB_PF+sum(input_allowance(parts[r])[0] for r,p in v)
            for s,v in groups.items()}

def screen(data,verbose=True):
    parts,pins,drivers=data
    require(sum(r.startswith("U") for r in parts)==70 and len(parts)==222,"wrong reference")
    require(pins.get(("U7",11))=="PH3_AUX" and pins.get(("U208",3))=="PH0","latest candidate required")
    require(parts["U42"]=="SN74ACT574DWR" and pins["U42",1]=="STORE_OE_N","direct STORE required")
    require(pins["U54",4]=="PH4" and pins["U54",6]=="PC_STEP","direct PC_STEP required")
    require(pins["U201",2]==pins["U201",4]=="PH4","raster source")
    require(pins["U54",12]==pins["U54",13]=="GND" and nc(pins.get(("U54",11))),"spare U54D not parked")
    roots={s:branch(data,s) for s in ROOTS}
    require(roots["PH4"][:2]==({("U3",5)},PH4_SINKS),"PH4 topology")
    require(roots["H_CLK"][:2]==({("U201",18)},{("U203",2),("U204",2)}),"H clock topology")
    require(roots["V_CLK"][:2]==({("U201",16)},{("U205",2),("U206",2),("U207",2)}),"V clock topology")
    initial={s:set(roots[s][1]) for s in ROOTS}
    plans={"original":initial}
    for label,h,v in (("probe_only",{PROBE},set()),
                      ("store_H_probe_V",{STORE},{PROBE}),
                      ("store_V_probe_H",{PROBE},{STORE})):
        plans[label]={"PH4":initial["PH4"]-h-v,"H_CLK":initial["H_CLK"]|h,"V_CLK":initial["V_CLK"]|v}
    # Alternative spare U54D = AND(PH4,1), feeding both existing raster
    # buffer inputs and the diagnostic pin. This adds a cascaded stage.
    moved={("U201",2),("U201",4),PROBE}
    plans["cascaded_AND"]={"PH4":initial["PH4"]-moved|{("U54",12)},
                          "H_CLK":initial["H_CLK"],"V_CLK":initial["V_CLK"],"PH4_RASTER_AUX":moved}
    expected={"original":(68,30,40),"probe_only":(58,40,40),
              "store_H_probe_V":(50,38,50),"store_V_probe_H":(50,40,48),
              "cascaded_AND":(50,30,40,36)}
    for label,groups in plans.items():
        result=loads(parts,groups)
        require(tuple(result.values())==expected[label],f"{label} load {result}")
        flat=[k for sinks in groups.values() for k in sinks]
        want=set().union(*initial.values())
        if label=="cascaded_AND": want.add(("U54",12))
        require(len(flat)==len(set(flat)) and set(flat)==want,"consumer conservation")
        require({("U1",2),("U3",12),("U54",4)}<=groups["PH4"],"ring or PC changed")
        if verbose: print(label,result)
    if verbose: print("PASS four PH4 alternatives and unchanged ring/PC endpoints; balanced candidate STORE on V_CLK, diagnostic on H_CLK")
    return plans

def store_margins(bus_valid=116.4,first_change=161,clock_route=5):
    # Rev9 conditional data-valid time, NOT a fresh Rev10 signoff.
    # PH4 rises at t=128 + ACT74 rising Q 4..13ns. Existing ACT244
    # 1.5..10ns, route 0..5ns. Minimum downstream bus delay = zero.
    earliest=128+4+1.5
    latest=128+13+10+clock_route
    setup=earliest-bus_valid-2.5-1
    hold=first_change-latest-1-1
    # Old direct STORE earliest write-driver enable next cycle t=160+67.
    ready=227-latest-12-1
    # Independent rise/fall ranges, 2.5ns edge-route allowance, 1ns reserve.
    pulse=32-(13-3)-(10-1.5)-2.5-4-1
    return setup,hold,ready,pulse

def timing():
    # PC_CLK min rising Q4ns at reference load, master branch skew 3ns,
    # use zero delay downstream: t=160+4-3=161. IN changes after FRAME
    # with Q74 min3ns, Q273 min3.5ns, skew3ns =>163.5ns.
    # Only a legal STORE source (IMM/ALU/IN) considered; RAM-source STORE
    # forbidden. No destination register writes during legal STORE.
    a=store_margins()
    require(all(abs(x-y)<1e-7 for x,y in zip(a,(13.6,3,58,6))),"STORE budget")
    require(store_margins(first_change=157)[1]==-1,"zero-minimum negative")
    require(store_margins(clock_route=9)[1]==-1,"late route negative")
    require(store_margins(bus_valid=132)[0]<0,"late data negative")
    # Additional AND stage before raster buffers: 10ns max+5ns route.
    # Registered flag capture and ROM path budgets, previous skew21.
    flag_before=64-21-15.2-5-2-1
    rom_before=128-21-15-70-5-3.5-1
    require(abs(flag_before-19.8)<1e-7 and rom_before==12.5,"raster budget")
    require(rom_before-15<0,"cascaded gate ROM negative")
    # Delaying PC_STEP by another buffer consumes Rev9's 4.5ns allowance.
    require(4.5-15<0,"PC buffer negative")
    n=0
    for cq,buf,route,bus_valid,bus_change,store_q in product(
          (4,13),(1.5,10),(0,5),(100,116.4),(161,163.5,173.4),(1.5,12)):
        capture=128+cq+buf+route
        require(capture-bus_valid>=3.5,"setup aperture")
        require(bus_change-capture>=2,"hold aperture")
        require(227-capture-store_q>=1,"STORE before OE")
        n+=1
    require(n==96,"event coverage")
    print("PASS",n,"bounded legal STORE capture event combinations")
    print("Conditional STORE setup/hold/ready-before-OE/pulse margins:",a)
    print("Negative controls: zero minimum path, late route, late data, cascaded raster LUT, buffered PC_STEP")
    print("BLOCKER: source-valid interval inherited from Rev9; actual Rev10 CPU timing and DQ/OE must be simulated; hold goes negative with zero-minimum PC propagation assumption")
    print("OPEN: probe loading, simultaneous switching, V clock branch 48pF proxy, actual route/skew. No change selected.")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("netlist",type=Path)
    a=p.parse_args()
    data=read(a.netlist)
    screen(data)
    timing()
    parts,pins,drivers=data
    for key,net in ((("U42",11),"FRAME_CLK"),(("U54",4),"PH3"),
                    (("J2",5),"PH3"),(("U201",4),"PH3"),(("U54",12),"PH1")):
        try: screen((parts,pins|{key:net},drivers),False)
        except ValueError as exc: print("PASS PH4 endpoint negative",key,str(exc))
        else: raise ValueError(f"missed PH4 mutation {key}")
if __name__=="__main__": main()
