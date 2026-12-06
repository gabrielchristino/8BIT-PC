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

def reset_path(cand,verbose=True):
    """Check the real two-stage POR release path independently of replay."""
    parts,pins,drivers=cand
    require("ACT74" in parts["U202"],"reset FF model")
    # Use exact full XML net names, not guessed sheet-local labels.
    def net(sig,source=None,sinks=None):
        d,ps,pf,_=branch(cand,sig)
        if source is not None: require(d=={source},f"reset driver {sig}")
        if sinks is not None: require(ps==sinks,f"reset sinks {sig}")
        return pins[next(iter(d))]
    stage=net("POR_STAGE1_N",("U202",5),{("U202",12)})
    local=net("LOCAL_POR_N",("U202",9),{("U201",15),("U201",17)})
    por=net("POR_N")
    rel=net("RELEASE_CLK",("U201",7),{("U202",3),("U202",11)})
    a=net("RST_A_N",("U201",5),SINKS["RST_A_N"])
    b=net("RST_B_N",("U201",3),SINKS["RST_B_N"])
    expected={
        ("U202",1):por,("U202",13):por,("U202",2):"+5V",
        ("U202",4):"+5V",("U202",10):"+5V",
        ("U202",3):rel,("U202",11):rel,("U202",12):stage,
        ("U201",13):net("PH0"),("U201",15):local,("U201",17):local,
        **{k:a for k in SINKS["RST_A_N"]},
        **{k:b for k in SINKS["RST_B_N"]},
        ("U213",11):net("SAMPLE_CLK",("U201",12),SINKS["SAMPLE_CLK"]),
    }
    for k,v in expected.items():
        require(pins[k]==v,f"reset endpoint {k}: {pins[k]} != {v}")
    if verbose: print("PASS actual two-stage PH0 release, both reset groups and PH2 sampling")
    
def release_budget(phase,skew,route,local_skew):
    # PH0 -> PH2/PH4 nominal 64/128 ns; PH1 alternative 32/96.
    # Existing repository limits/proxies: ACT74 Q max13/min3 at
    # reference CL, ACT244 max10, ACT273 MR->CP 2ns, ACT161 CLR
    # recovery 5.3ns. 1ns reserve, 3.5ns FF D setup. The 1ns
    # same-edge data guard is engineering allowance, not vendor hold.
    path=13+10+route
    sample=(2-phase)*32-skew-path-2-1
    count=(4-phase)*32-skew-path-5.3-1
    stage_setup=160-13-route-local_skew-3.5-1
    stage_guard_ref=3-local_skew-1
    stage_guard_zero=0-local_skew-1
    return sample,count,stage_setup,stage_guard_ref,stage_guard_zero

def dc_interfaces(cand,verbose=True):
    """Static interface screen at documented datasheet test conditions.

    Not a proof of rail tracking, current at every input voltage, switching,
    ringing, simultaneous switching, or PVT on a populated board.
    Microchip DS20005022C p4/12; TI SCHS298B p7, SCHS249C p5,
    SCLS225G pp5-6, SCAS523F p6, SLLSE33E p5.
    """
    parts,pins,drivers=cand
    expected={"U212":"SST39SF020A-55-4I-NHE","U213":"CD74ACT273M96",
              "U105":"SN74HCT14DR","U221":"SN74ACT00DR",
              "U306":"TPD7S019-15DBQR"}
    expected.update({f"U{i}":"CD74ACT161M96" for i in range(203,208)})
    for r,m in expected.items(): require(parts[r]==m,f"DC model {r}")
    # All interfaces use the same nominal 5V rail; verify actual supply
    # and enable pins rather than assume logic-family compatibility.
    supplies={("U212",32):"+5V",("U212",16):"GND",
              ("U212",22):"GND",("U212",24):"GND",("U212",31):"+5V",
              ("U213",20):"+5V",("U213",10):"GND",
              ("U105",14):"+5V",("U105",7):"GND",
              ("U221",14):"+5V",("U221",7):"GND",
              ("U306",1):"+5V",("U306",6):"GND"}
    for i in range(203,208):
        supplies[f"U{i}",16]="+5V"
        supplies[f"U{i}",8]="GND"
    for key,n in supplies.items():
        require(pins[key]==n,f"DC supply/enable {key}")
    # Exact endpoint checks are independently performed by audit().
    for sig,src,sink in (
        ("Q5_HSYNC",("U213",15),("U105",13)),
        ("Q6_VSYNC",("U213",16),("U221",4)),
        ("VGA_HSYNC_N",("U105",12),("U306",15)),
        ("VGA_VSYNC_N",("U221",6),("U306",13)),
    ):
        d,ps,_,_=branch(cand,sig)
        require(d=={src} and sink in ps,f"DC path {sig}")
    # mV integers: use 4.5V output test conditions and the receiving
    # thresholds, not typical values. HCT Schmitt Vt+ max/Vt- min
    # across 4.5/5.5V. U306 thresholds specified at VCC_SYNC=5V.
    # Drive-current rows: Flash -0.4/+2.1mA; ACT -24/+24mA;
    # HCT -4/+4mA. Current/load and rail conditions remain explicit.
    rows=(
        ("ACT161 -> Flash A",3800,440,2000,800),
        ("Flash D -> ACT273",2400,400,2000,800),
        ("ACT273 -> HCT14",3800,440,2100,500),
        ("ACT273 -> ACT00",3800,440,2000,800),
        ("HCT14 -> U306 at 5V",3840,330,2000,600),
        ("ACT00 -> U306 at 5V",3760,440,2000,600),
    )
    margins=[(voh-vih,vil-vol) for _,voh,vol,vih,vil in rows]
    require(margins==[(1800,360),(400,400),(1700,60),(1800,360),
                      (1840,270),(1760,160)],"DC reference arithmetic")
    require(all(min(m)>0 for m in margins),"negative static voltage margin")
    # 200mV engineering noise reserve is intentionally not a datasheet
    # requirement. Two paths cannot claim this reserve under heavy-load
    # output rows; lighter-load bounds need justified current conditions.
    weak=[name for (name,*_),m in zip(rows,margins,strict=True) if min(m)<200]
    require(weak==["ACT273 -> HCT14","ACT00 -> U306 at 5V"],"DC reserve sensitivity")
    if verbose:
        for (name,*_),m in zip(rows,margins,strict=True):
            print("DC CONDITIONAL",name,"high/low mV",m)
        print("OPEN 200mV reserve",weak)
        print("OPEN HCT14 40ns propagation, 19ns transition at 50pF; U306 12ns propagation assumes input rise/fall <=5ns at 5V, 50pF. Cannot simply add guaranteed delays.")
        print("OPEN Flash recommended power-up-to-read 100us (DS20005022C table 8); verify actual supervisor/rail startup.")
        print("PASS six static level screens at stated conditions, no electrical signoff")

def light_load_screen(cand,verbose=True):
    """Screen DC load-row applicability; no invented U306 input current.

    TI SCHS249C p5, SCLS225G p5, SCAS523F p6, SLLSE33E p5.
    Input leakage rows apply at rails, not every intermediate voltage.
    Probe and board leakage values below are engineering hypotheses.
    """
    parts,pins,drivers=cand
    expected={
        "Q5_HSYNC":(("U213",15),{("U105",13)}),
        "VGA_HSYNC_N":(("U105",12),{("TP201",1),("U306",15)}),
        "VGA_VSYNC_N":(("U221",6),{("TP202",1),("U306",13),("U16",13)}),
    }
    for sig,(src,sinks) in expected.items():
        d,ps,_,_=branch(cand,sig)
        require(d=={src} and ps==sinks,f"light-load endpoints {sig}")
    # Max 1uA at rails for each HCT14 or ACT00 input. U306 SYNC
    # input current is NOT specified in the cited DC table: neither
    # ICC_SYNC nor VIDEO leakage may substitute for it.
    # Use worst rail 5.5V for a grounded probe, and 5uA allocated
    # board leakage (not a measured PCB property).
    # For outputs with a probe, compute remaining current allowance
    # for the unknown SYNC input, rather than assuming its leakage.
    for mohm in (10,1,0.00005):  # 50 ohm is deliberately unsuitable
        probe_ua=5.5/mohm
        hs_left=20-5-probe_ua
        vs_left=50-1-5-probe_ua
        if verbose: print("PROBE",mohm,"Mohm",probe_ua,"uA; U306 current budgets HS/VS",hs_left,vs_left)
        if mohm==0.00005:
            require(hs_left<0 and vs_left<0,"50 ohm probe must fail")
        else:
            require(hs_left>0 and vs_left>0,"high-impedance probe budget")
    # Conditional output levels at VCC=4.5V and light-load table
    # currents. No claim for intermediate input levels or actual loads.
    rows=(("ACT273 -> HCT14",50,2100,500),
          ("HCT14 -> U306 at 5V",20,2000,600),
          ("ACT00 -> U306 at 5V",50,2000,600))
    margins=[(4400-vih,vil-100) for _,_,vih,vil in rows]
    require(margins==[(2300,400),(2400,500),(2400,500)],"light-load margin arithmetic")
    require(1+5<=50,"HCT14 rail leakage budget")
    for _,limit,_,_ in rows:
        require(limit in (20,50),"light-load row current")
    if verbose:
        for (name,limit,*_),m in zip(rows,margins,strict=True):
            print("LIGHT LOAD CONDITIONAL",name,limit,"uA",m,"mV")
        print("OPEN U306 SYNC input current and actual probe/board leakage; do not promote light-load margins to guaranteed")
        print("PASS conditional current-row screen; 50 ohm probe rejected")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("base",type=Path)
    p.add_argument("candidate",type=Path)
    a=p.parse_args()
    base,cand=map(read,(a.base,a.candidate))
    audit(base,cand)
    reset_path(cand)
    dc_interfaces(cand)
    light_load_screen(cand)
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
    for key,n in ((("U202",12),"+5V"),(("U202",13),"+5V"),
                  (("U202",10),"GND"),(("U201",13),"PH1"),
                  (("U213",1),"POR_N")):
        try: reset_path((parts,pins|{key:n},drivers),False)
        except ValueError as exc: print("PASS reset negative",key,str(exc))
        else: raise ValueError(f"missed reset mutation {key}")
    for phase in (0,1):
        for skew in (0,10,21):
            for route in (2,5,7):
                for local_skew in (0,1,2.5):
                    margins=release_budget(phase,skew,route,local_skew)
                    print("RESET CONDITIONAL",phase,skew,route,local_skew,
                          tuple(round(x,2) for x in margins))
    ph0=release_budget(0,21,5,2.5)
    ph1=release_budget(1,21,5,2.5)
    require(tuple(round(x,2) for x in ph0)==(12,72.7,135,-0.5,-3.5),"PH0 reference budget")
    require(ph1[0]==-20,"PH1 negative budget")
    require(release_budget(0,40,7,2.5)[0]<0,"late release negative")
    print("PASS reset path, 54 conditional corners and 5 reset mutations")
    print("OPEN: U202 stage-to-stage min-delay/hold and asynchronous POR release; reference guard not a guaranteed violation")
    for key,n in ((("U212",31),"GND"),(("U213",20),"GND"),
                  (("U306",1),"GND"),(("U105",13),"GND"),
                  (("U306",15),"VGA_VSYNC_N")):
        try: dc_interfaces((parts,pins|{key:n},drivers),False)
        except ValueError as exc: print("PASS DC negative",key,str(exc))
        else: raise ValueError(f"missed DC mutation {key}")
    print("PASS 5 DC interface mutations")
    for key,n in ((("U105",13),"GND"),(("U306",15),"VGA_VSYNC_N"),
                  (("TP201",1),"GND"),(("U16",13),"GND")):
        try: light_load_screen((parts,pins|{key:n},drivers),False)
        except ValueError as exc: print("PASS light-load negative",key,str(exc))
        else: raise ValueError(f"missed light-load mutation {key}")
    print("PASS 4 light-load topology mutations")
    print("OPEN: actual skew/route, current/rail conditions, POR, HSYNC edge rates, U306, OUT alignment and PVT")
    print("PASS raster67 screening only; electrical qualification BLOCKED")

if __name__=="__main__": main()
