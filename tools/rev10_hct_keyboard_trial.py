"""Separate HCT keyboard stage trial from the approved 51-DIP XML.

Only U102 changes value; the original symbol/pins remain as in DIP trial.
TI CD74HCT273E, SCHS174D Oct 2025, pp3,5-7:
https://www.ti.com/lit/ds/symlink/cd74hct273.pdf
4.5 V, -40..85 C: CLK->Q max38ns (50pF, input edges6ns);
setup15ns, hold3ns, CLR removal13ns, CLK pulse25ns, CLR pulse15ns.
Conditional screening, not signoff of asynchronous capture/metastability,
input mux setup/hold, actual clock pulse, slew, reset or physical layout.
"""
import argparse
from pathlib import Path
from rev10_dip_trial import read, patch, require

REF="U102"
OLD=("CD74ACT273E","Package_DIP:DIP-20_W7.62mm")
NEW=("CD74HCT273E","Package_DIP:DIP-20_W7.62mm")
D=(3,4,7,8,13,14,17,18)
Q=(2,5,6,9,12,15,16,19)
MARKER="PASS raster67 HCT keyboard stage trial; electrical and fabrication qualification BLOCKED"

def local(n):
    return n.rsplit("/",1)[-1]

def endpoints(pins,net):
    return {k for k,v in pins.items() if v[0]==net}

def check_baseline(base):
    comps,pins=base
    require(sum(r.startswith("U") for r in comps)==67,"CI count")
    require(sum(r.startswith("U") and fp.startswith("Package_DIP:") for r,(v,fp) in comps.items())==51,"DIP count")
    require(comps[REF]==comps["U103"]==OLD,"stage models")
    expected={1:"KBD_INPUT_RUN_N",10:"GND",11:"PH1",20:"+5V"}
    expected.update({p:f"KEY_RAW{i}" if i<7 else "KEY_MUX7" for i,p in enumerate(D)})
    expected.update({p:f"KEY_STAGE1{i}" for i,p in enumerate(Q)})
    for p,n in expected.items():
        require(local(pins[REF,str(p)][0])==n,f"U102 pin {p}: {pins[REF,str(p)]}")
    require(local(pins["U103","11"][0])=="FRAME_CLK","capture clock")
    require(pins[REF,"1"][0]==pins["U103","1"][0],"shared keyboard reset")
    for q,d in zip(Q,D):
        n=pins[REF,str(q)][0]
        require(endpoints(pins,n)=={(REF,str(q)),("U103",str(d))},f"stage fanout {n}")
        require(pins[REF,str(q)][2]=="output" and pins["U103",str(d)][2]=="input","stage pin directions")
    # The input drivers remain original ACT NAND / HCT Schmitt gates.
    for i,p in enumerate(D):
        n=pins[REF,str(p)][0]
        drivers={k for k in endpoints(pins,n) if pins[k][2]=="output"}
        expected_driver=("U104",str(2*(i+1))) if i<3 else None
        # Physical HCT14 pairs: 1->2,3->4,5->6,9->8,11->10,13->12.
        if i<6:
            expected_driver=("U104",str((2,4,6,8,10,12)[i]))
        elif i==6:
            expected_driver=("U105","2")
        else:
            expected_driver=("U221","11")
        require(drivers=={expected_driver},f"input driver {i}: {drivers}")
    # Capacitance is unchanged at the existing 10pF input allowance.
    # Each Q net has one ACT273 sink (10pF) + 10pF trace proxy.
    print("U102 stage Q fanout: eight independent 20pF proxies")
    print("U102 input capacitance: 10pF data-sheet reference per input; physical loading open")
    input_paths(pins)
    launch_paths(pins)
    return {REF:NEW}


def input_paths(pins):
    # Shared keyboard/VSYNC mux in rev10_sync_mux_allocation.py and
    # rev10_raster10_candidate.py. Inspect real XML, not just final D driver.
    paths = {
        "MAR_H7": (("U34","12"), (("U13","6"),("U16","12"),("U105","5"))),
        "SYNC_MODE_N": (("U105","6"), (("U221","10"),)),
        "KEY_RAW7": (("U105","4"), (("U221","9"),)),
        "KEY_TERM_N": (("U221","8"), (("U221","12"),)),
        "SYNC_TERM_N": (("U16","11"), (("U221","13"),)),
        "KEY_MUX7": (("U221","11"), ((REF,"18"),)),
        "KBD_INPUT_RUN_N": (("U7","9"), ((REF,"1"),("U103","1"))),
    }
    for name,(driver,sinks) in paths.items():
        n=pins[driver][0]
        require(local(n)==name,f"input path name {name}")
        require(endpoints(pins,n)=={driver,*sinks},f"input path endpoints {name}")
        require(pins[driver][2]=="output",f"input path driver {name}")
        require(all(pins[s][2]=="input" for s in sinks),f"input path sinks {name}")
    n=pins["U16","13"][0]
    require(local(n)=="VGA_VSYNC_N" and
            ("U221","6") in endpoints(pins,n) and
            pins["U221","6"][2]=="output","VSYNC input source")
    print("U102 MAR_H7 source clock",local(pins["U34","11"][0]))
    print("U102 reset source clock",local(pins["U7","11"][0]))
    print("PASS U102 input mux and reset path topology")

def input_budget():
    # TI SN74HCT14 SCLS225G p6: 40ns propagation / 19ns transition
    # at 4.5V, -40..85C, 50pF. SN74ACT00 SCAS523F p6: 9.5ns
    # max. HCT273 SCHS174D: setup 15ns, hold 3ns, removal 13ns.
    # Fixture/slew differ: do NOT call these physical path guarantees.
    # Interval is from stable source pin, NOT from source clock.
    # 5ns total route and 3ns relative uncertainty are proxies only.
    arcs={"COL0..6":40, "COL7":40+2*9.5,
          "MAR_H7":max(40+2*9.5,2*9.5), "VGA_VSYNC_N":2*9.5}
    required={n:d+15+5+3 for n,d in arcs.items()}
    require(required=={"COL0..6":63,"COL7":82,"MAR_H7":82,
                       "VGA_VSYNC_N":42},"input budget regression")
    for n,d in required.items():
        print("CONDITIONAL source-pin stable before PH1",n,d,"ns",
              "phase window margins",[(p,p*32-d) for p in (1,2,3,4,5)])
    require(64-required["MAR_H7"]==-18 and 96-required["MAR_H7"]==14,
            "MAR phase sensitivity")
    require(32-required["VGA_VSYNC_N"]==-10,"VSYNC short aperture")
    # Reset-pin release must precede PH1 by removal time; include
    # ACT74 source max13ns only if actual source clock/conditions match.
    require(13+13+5+3==34,"reset interval screen")
    print("OPEN actual MAR launch phase/clock-to-Q, asynchronous COL aperture,"
          " minimum delays/hold, reset release, physical slew/PVT;"
          " HCT14 19ns transition bound is not the HCT273 6ns fixture")


def launch_driver(pins,a,z):
    # build_rev9_integrated.py explicitly defines ACT244 outputs
    # as tri_state. Accept these only with both active-low OEs grounded.
    kind="tri_state" if a[0]=="U201" else "output"
    require(pins[a][0]==pins[z][0] and pins[a][2]==kind
            and pins[z][2]=="input",f"launch connectivity {a} {z}")
    if kind=="tri_state":
        for p in ("1","19"):
            require(local(pins["U201",p][0])=="GND"
                    and pins["U201",p][2]=="input",f"clock buffer enable {p}")
    drivers={k for k in endpoints(pins,pins[a][0])
             if pins[k][2] in ("output","tri_state","bidirectional",
                               "open_collector","open_emitter","power_out")}
    require(drivers=={a},f"launch driver ownership {a}: {drivers}")

def launch_paths(pins):
    # build_rev9_divider.capture_components: decoder samples PH3,
    # registered /Q clocks destination on PH4. U7B is separately
    # clocked by the redistributed PH3_AUX (not direct PH3).
    expected={
        ("U34","11"):"CLK_MAR_H", ("U7","6"):"CLK_MAR_H",
        ("U7","3"):"CLK_CAPTURE", ("U7","2"):"DST_MAR_H_N",
        ("U4","11"):"DST_MAR_H_N", ("U4","6"):"PH3",
        ("U7","11"):"PH3_AUX", ("U201","14"):"PH3_AUX",
        ("U201","6"):"PH3", ("U7","13"):"RUN_N",
        ("U7","12"):"+5V", ("U7","10"):"+5V",
        ("U201","8"):"PH2", ("U201","12"):"SAMPLE_CLK",
        ("U213","11"):"SAMPLE_CLK", ("U213","16"):"Q6_VSYNC",
        ("U221","4"):"Q6_VSYNC", ("U221","6"):"VGA_VSYNC_N",
        (REF,"11"):"PH1",
    }
    for k,n in expected.items():
        require(local(pins[k][0])==n,f"launch topology {k} != {n}")
    for a,z in ((("U7","6"),("U34","11")),
                (("U4","11"),("U7","2")),
                (("U201","14"),("U7","11")),
                (("U201","12"),("U213","11")),
                (("U213","16"),("U221","4"))):
        launch_driver(pins,a,z)
    print("PASS U102 registered MAR and buffered reset launch topology")

def launch_budget():
    # Reference allocations, not new datasheet qualifications:
    # verify_rev9_integrated.py: ACT574 tCQ 12ns; ACT74 13ns
    # rev10_flags_ph3_distribution_candidate.py: 21ns relative skew
    # proxy; routes 5ns, reserve 1ns in reset path.
    # PH4 -> next PH1 = 64ns; PH3 -> next PH1 = 96ns.
    # Raster67 SAMPLE_CLK is buffered PH2 -> next PH1 = 128ns.
    # Relative skew is a proxy including the buffer, not a physical bound.
    # Include the destination clock FF and MAR register; avoid
    # counting buffer delay again in the 21ns reset skew allocation.
    for skew in (3,21):
        mar=64-13-12-59-15-5-skew
        vsync=128-12.3-9.5-19-15-5-skew
        reset=96-13-13-5-skew-1
        print("CONDITIONAL launch skew",skew,"MAR setup",mar,
              "VSYNC setup",round(vsync,1),"reset removal",reset)
        require(mar<0 and vsync>0 and reset>0,"launch screen regression")
    require(64-13-12-59-15-5-3==-43,"MAR worst arc reference")
    require(96-13-13-5-21-1==43,"buffered reset reference")
    require(round(128-12.3-9.5-19-15-5-21,1)==46.2,"buffered VSYNC reference")
    capture_phase_screen()
    # No minimum propagation time credit: next registered MAR launch
    # is nominally PH4 after PH1; this does NOT cover asynchronous key,
    # mux hazards, VSYNC changes or physical clock/slew.
    require(96-21-3==72,"MAR next-launch hold-only proxy")
    print("OPEN MAR setup negative in reference screen; do not promote HCT;"
          " asynchronous capture, minimum delays, launch/route/skew and slew open")


def capture_phase_screen():
    # Hypothetical U102 capture phases, without rewiring. Use latest
    # periodic source launch, treating coincidence as zero setup window.
    # A coincident capture of OLD data would need a separate minimum
    # delay/hold and functional proof. PH3/PH2 cannot simply be promoted.
    def aperture(source,capture):
        return ((capture-source)%5)*32
    def margins(capture,skew):
        mar=aperture(4,capture)-13-12-59-15-5-skew
        sync=aperture(2,capture)-12.3-9.5-19-15-5-skew
        reset=aperture(3,capture)-13-13-5-1-skew
        frame,hold=margin(capture,skew,5,38)
        return tuple(round(x,1) for x in (mar,sync,reset,frame,hold))
    for skew in (3,21):
        rows=[margins(p,skew) for p in range(5)]
        for p,row in enumerate(rows):
            print("CONDITIONAL capture PH",p,"skew",skew,
                  "MAR/VSYNC/reset/FRAME setup/FRAME hold",row)
        require(not any(min(row)>=0 for row in rows),
                "phase-only screen changed; review qualification")
    require(margins(1,21)==(-61,46.2,43,62,9),
            "current PH1 launch/output regression")
    require(margins(3,21)[:2]==(3,-49.8),
            "PH3 tradeoff regression")
    require(aperture(2,2)==0 and aperture(4,4)==0,
            "coincident launch negative")
    print("OPEN phase-only migration does not close all conditional budgets;"
          " investigate mux arc or sequential semantics before rewiring")

def family_inventory(comps,pins):
    # Enumerate all physical packages, including both halves of each FF.
    # No automatic family substitution; clock/driver inventory is an
    # input to independent DC/PVT/timing qualification.
    ff={r for r,(v,_) in comps.items() if v=="SN74ACT74N"}
    counters={r for r,(v,_) in comps.items() if v=="CD74ACT161E"}
    require(ff=={"U1","U2","U3","U5","U6","U7","U8","U9","U45","U46",
                 "U47","U55","U202","U230"},"FF inventory drift")
    require(counters=={"U10","U11","U12","U13","U203","U204","U205",
                       "U206","U207"},"counter inventory drift")
    def net(r,p):
        return local(pins[r,str(p)][0]) if (r,str(p)) in pins else "NC"
    for r in sorted(ff):
        for side,ps in (("A",(3,2,5,6,1,4)),("B",(11,12,9,8,13,10))):
            print("HC_SCREEN FF",r,side,"CLK/D/Q/QN/CLR/PRE",
                  *(net(r,p) for p in ps))
    for r in sorted(counters):
        print("HC_SCREEN COUNTER",r,"CLK/CLR/LOAD/ENP/ENT/RCO/Q",
              *(net(r,p) for p in (2,1,9,7,10,15,14,13,12,11)))
    print("PASS HC/HCT inventory: 14 dual FF packages, 9 counters; no promotion")


def reset_ff_paths(comps,pins):
    """Audit U202 separately; do not stack an unqualified U102 change."""
    require(comps["U202"]==("SN74ACT74N","Package_DIP:DIP-14_W7.62mm"),
            "U202 baseline model")
    expected={1:"POR_N",2:"+5V",3:"RELEASE_CLK",4:"+5V",
              5:"POR_STAGE1_N",7:"GND",9:"LOCAL_POR_N",10:"+5V",
              11:"RELEASE_CLK",12:"POR_STAGE1_N",13:"POR_N",14:"+5V"}
    for p,n in expected.items():
        require(local(pins["U202",str(p)][0])==n,f"U202 pin {p} {n}")
    for p in ("6","8"):
        require(("U202",p) not in pins or
                local(pins["U202",p][0]).startswith("unconnected-"),
                f"U202 unused complementary output {p}")
    for a,sinks in ((("U202","5"),{("U202","12")}),
                    (("U202","9"),{("U201","15"),("U201","17")}),
                    (("U201","7"),{("U202","3"),("U202","11")})):
        require(endpoints(pins,pins[a][0])=={a,*sinks},f"U202 branch {a}")
        for z in sinks:
            launch_driver(pins,a,z)
    require(local(pins["U201","13"][0])=="PH0","U202 release root")
    require(pins["U202","1"][0]==pins["U202","13"][0]==pins["U55","9"][0],
            "U202 shared POR driver")
    print("PASS U202 two-stage reset topology; 20/26pF reference Q loads")

def reset_ff_budget():
    # TI SN74HC74N SCLS094F pp3,6,7; SN74HCT74N SCLS169G pp3,5,6.
    # 4.5V, -40..85C, CL50pF. fmax MHz, clock pulse ns, D setup ns,
    # max CLK->Q ns, max CLR->Q ns; both specify D hold 0ns.
    options={"ACT reference":(None,None,3.5,13,None),
             "SN74HC74N":(25,20,25,44,58),
             "SN74HCT74N":(22,23,15,35,44)}
    def release(tcq,setup,skew,phase=0):
        # Same allocations as rev10_raster67_electrical_screen.release_budget.
        # For alternative phases use next strict future PH2/PH4.
        # Coincident release/count/sample needs separate removal/hold proof.
        interval=lambda target: ((target-phase-1)%5+1)*32
        return (round(interval(2)-skew-tcq-10-5-2-1,1),
                round(interval(4)-skew-tcq-10-5-5.3-1,1),
                round(160-tcq-5-2.5-setup-1,1))
    for name,(freq,pulse,setup,tcq,tclr) in options.items():
        for skew in (3,21):
            print("U202 CONDITIONAL",name,"PH0 skew",skew,
                  "sample/count/stage setup",release(tcq,setup,skew))
        if freq is not None:
            require(freq>6.25 and freq<31.25,"frequency discrimination")
            print("U202 clock pulse proxy",name,32-pulse,
                  "reset assertion tCLR max",tclr)
            for phase in range(5):
                print("U202 exploratory release phase",name,phase,
                      release(tcq,setup,21,phase),
                      "coincident" if phase in (2,4) else "noncoincident")
    require(release(13,3.5,21)==(12,72.7,135),"ACT reference reset")
    require(release(35,15,21)==(-10,50.7,101.5),"HCT release budget")
    require(release(44,25,21)==(-19,41.7,82.5),"HC release budget")
    require(release(35,15,21,4)==(22,82.7,101.5),"PH4 alternative")
    require(release(35,15,3)[0]>0,"reference sensitivity")
    # No guaranteed minimum tCQ used. Same-edge hold cannot be proven
    # with 2.5ns local skew and 1ns engineering guard: 0-2.5-1=-3.5ns.
    require(0-2.5-1==-3.5,"same-edge hold guard")
    print("OPEN U202 HC/HCT PH0 release negative at skew21;"
          " PH4 release coincides with counter edge, needs min delay,"
          " startup replay and load/skew proof; assertion latency/slew/PVT open")


def ksel_paths(comps,pins):
    # Separate U101 screening: actual ROM, registered clock, gate networks.
    require(comps["U101"]==OLD,"U101 baseline model")
    require(comps["U15"][0]=="SST39SF010A-70-4C-PHE","IMM ROM model")
    expected={1:"RUN_N",10:"GND",11:"KSEL_CLK",20:"+5V"}
    expected.update({p:f"IMM{i}" for i,p in enumerate(D)})
    expected.update({p:f"KSEL_Q{i}" for i,p in enumerate(Q)})
    for p,n in expected.items():
        require(local(pins["U101",str(p)][0])==n,f"U101 pin {p} {n}")
    launch_driver(pins,("U9","8"),("U101","11"))
    require(local(pins["U9","11"][0])=="CLK_CAPTURE" and
            local(pins["U9","12"][0])=="KSEL_D_N","KSEL clock source")
    for p,n in ((22,"GND"),(24,"GND"),(31,"+5V")):
        require(local(pins["U15",str(p)][0])==n,f"IMM ROM control {p}")
    for i,(q,d,rom) in enumerate(zip(Q,D,(13,14,15,17,18,19,20,21))):
        launch_driver(pins,("U15",str(rom)),("U101",str(d)))
        rg=f"R{101+i}"
        rd=f"R{111+i}"
        fet=f"Q{101+i}"
        require(comps[rg][0]=="330R" and comps[rd][0]=="100k"
                and comps[fet][0]=="AO3400A",f"gate components {i}")
        src=("U101",str(q))
        net=pins[src][0]
        require(endpoints(pins,net)=={src,(rg,"1")},f"gate resistor source {i}")
        gate=pins[rg,"2"][0]
        require(local(gate)==f"ROW_GATE{i}" and
                endpoints(pins,gate)=={(rg,"2"),(rd,"1"),(fet,"1")},
                f"gate endpoints {i}")
        require(local(pins[rd,"2"][0])==local(pins[fet,"2"][0])=="GND"
                and local(pins[fet,"3"][0])==f"ROW{i}",f"gate ground/row {i}")
    print("PASS U101 KSEL actual ROM, clock and eight gate networks")

def ksel_budget():
    # Reference allocations from verify_rev9_integrated.py:
    # PC_CLK tCQ 13ns, PC counter tCQ 15ns, ROM access 70ns.
    # Do not credit positive capture clock delay. Relative skew/route
    # proxies as before; separate latest/earliest clocks still open.
    for skew in (3,21):
        act=128-13-15-70-5-skew-2
        hct=128-13-15-70-5-skew-15
        hold=32-skew-5-3
        print("U101 CONDITIONAL skew",skew,"ACT/HCT setup/HCT hold",
              act,hct,hold)
    require((128-13-15-70-5-21-2,128-13-15-70-5-21-15)==(2,-11),
            "U101 setup regression")
    # Existing gate model in simulation/keyboard/test_frontend_timing.py.
    # HCT273 VOH/VOL 3.84/0.33V at 4.5V, +/-4mA. Compare
    # conservative instantaneous 5.5V/R to the DC test point; not an
    # absolute current rating nor a transient characterization.
    from math import log
    def gate(r,c):
        rmax=r*1.01
        div=100000/(100000+rmax)
        high=3.84*div
        off_hi,off_lo=5.5*div,.33*div
        on=-rmax*div*c*log((high-2.5)/high)/1000
        off=-rmax*div*c*log((.65-off_lo)/(off_hi-off_lo))/1000
        peak=5.5/(r*.99)*1000
        return peak,on,off
    for r in (330,680,1000,1500,2200):
        for c in (.63,1.5,3):
            peak,on,off=gate(r,c)
            ok=peak<=4 and on<1.2 and off<4
            print("U101 CONDITIONAL HCT gate",r,c,
                  "mA/on_us/off_us",*(round(x,3) for x in (peak,on,off)),
                  "within existing proxy",ok)
    require(gate(330,.63)[0]>4,"existing 330R current negative")
    peak,on,off=gate(1500,.63)
    require(peak<=4 and on<1.2 and off<4,"1500R low-C proxy")
    require(gate(1500,3)[2]>4 and gate(1500,3)[1]>1.2,
            "1500R high-C negative")
    print("OPEN U101 HCT: ROM setup negative at skew21; 330R outside"
          " +/-4mA DC characterization; resistor change alone does not"
          " cover 3nF gate stress. No component or firmware change.")


def ksel_flash55_budget():
    # Independent cross-candidate screen: the five-Flash trial (#213)
    # is not the XML used by ksel_paths above. No HCT overlay promotion.
    from itertools import product
    rows={}
    for access in (70,55):
        cases=[]
        for skew,route in product((3,10,21),(2,5,7)):
            setup=128-13-15-access-route-skew-15
            hold=32-skew-route-3
            cases.append((setup,hold))
            print("U101 FLASH CONDITIONAL access/skew/route/setup/hold",
                  access,skew,route,setup,hold)
        rows[access]=cases
    require(sum(min(row)>=0 for row in rows[70])==5,"old flash HCT screen")
    require(sum(min(row)>=0 for row in rows[55])==9,"55ns flash HCT screen")
    require(min(x[0] for x in rows[55])==2,"55ns worst conditional setup")
    require(min(x[1] for x in rows[55])==1,"55ns worst conditional hold")
    require(128-13-15-55-5-21-15==4,"55ns reference setup")
    require(128-13-15-70-5-21-15==-11,"70ns reference setup")
    require(128-13-15-55-5-21-15-5<0,"socket extra-delay stress")
    require(32-21-7-3-2<0,"hold extra-delay stress")
    print("PASS U101 FLASH55 conditional screen: 9/9 vs 5/9 timing corners")
    print("OPEN U101 HCT273: cumulative flash5 XML and real ROM timing,"
          " socket/route/hold, MOSFET gate current and settling,"
          " reset and PVT remain unqualified; no promotion")


def counter_paths(comps,pins):
    """Independently verify actual nine-counter clock, carry and ROM paths."""
    pc=("U10","U11","U12","U13")
    video=("U203","U204","U205","U206","U207")
    def expect(r,p,n):
        require(local(pins[r,str(p)][0])==n,f"counter pin {r}.{p}: {n}")
    def unused(r,p):
        require((r,str(p)) not in pins or
                local(pins[r,str(p)][0]).startswith("unconnected-"),
                f"counter unused {r}.{p}")
    for r in (*pc,*video):
        require(comps[r]==("CD74ACT161E","Package_DIP:DIP-16_W7.62mm"),
                f"counter model {r}")
        expect(r,8,"GND")
        expect(r,16,"+5V")
    for i,r in enumerate(pc):
        for p,n in ((1,"RUN_N"),(2,"PC_CLK"),(7,"+5V"),(9,"PC_LOAD_N"),
                    (10,"+5V" if i==0 else f"RCO{i-1}")):
            expect(r,p,n)
        for j,p in enumerate((3,4,5,6)):
            expect(r,p,("IMM" if i<2 else "MAR_H")+str((i%2)*4+j))
        for j,p in enumerate((14,13,12,11)):
            expect(r,p,f"PC{4*i+j}")
            net=pins[r,str(p)][0]
            sinks=endpoints(pins,net)-{(r,str(p))}
            require({x[0] for x in sinks}>={"U14","U15"},
                    f"PC ROM fanout {r}.{p}")
            print("HC161 PC address",local(net),sorted(sinks))
        if i<3:
            expect(r,15,f"RCO{i}")
            launch_driver(pins,(r,"15"),(pc[i+1],"10"))
        else: unused(r,15)
    controls=(
        ("H_CLK","RST_A_N","H_LOAD_N","+5V","+5V"),
        ("H_CLK","RST_B_N","H_LOAD_N","Q1_H_CARRY","+5V"),
        ("V_CLK","RST_A_N","V_LOAD_N","Q0_LINE","+5V"),
        ("V_CLK","RST_A_N","V_LOAD_N","Q0_LINE","Q3_V_CARRY"),
        ("V_CLK","RST_B_N","V_LOAD_N","Q0_LINE","Q4_V_CARRY"))
    flash=(12,11,10,9,8,7,6,5,27,26,23,25,4,28,29,3,2,30)
    for i,(r,ns) in enumerate(zip(video,controls)):
        for p,n in zip((2,1,9,7,10),ns): expect(r,p,n)
        for p in (3,4,5,6): expect(r,p,"GND")
        unused(r,15)
        for j,p in enumerate((14,13,12,11)):
            bit=i*4+j
            if bit>=18:
                unused(r,p)
                continue
            n=f"H{bit}" if bit<8 else f"V{bit-8}"
            expect(r,p,n)
            src=(r,str(p))
            dst=("U212",str(flash[bit]))
            launch_driver(pins,src,dst)
            require(endpoints(pins,pins[src][0])=={src,dst},
                    f"VGA address load {n}")
    require(comps["U212"][0]=="SST39SF020A-55-4I-NHE","VGA Flash grade")
    require(comps["U14"][0]==comps["U15"][0]=="SST39SF010A-70-4C-PHE",
            "PC Flash grade")
    expect("U201",2,"PH4")
    expect("U201",4,"PH4")
    expect("U201",18,"H_CLK")
    expect("U201",16,"V_CLK")
    expect("U201",8,"PH2")
    expect("U213",11,"SAMPLE_CLK")
    print("PASS HC161 topology: 16 PC bits, 18 VGA address bits, three PC carry links; VGA carry registered")

def counter_budget():
    # TI SCHS154D pp6-8, 4.5V, -40..85C, CL50pF, input edges 6ns.
    # fmax noncascaded 24MHz both; CP->Q, CP->TC, TE->TC,
    # enable setup, enable hold, LOAD setup, reset recovery.
    families={"HC161":(46,46,30,13,0,15,19),
              "HCT161":(49,53,40,16,3,15,19)}
    def vga(q,load,skew,route,access=55,window=96):
        return (window-q-access-2-1-skew-route,
                160-window-12.3-9.5-load-1-skew-route)
    for name,(q,tc,te,su,hold,load,rec) in families.items():
        for skew in (0,3,21):
            for route in (2,5):
                now=vga(q,load,skew,route)
                later=vga(q,load,skew,route,window=128)
                # Three PC carry links: first CP->TC plus two TE->TC.
                # One lumped route budget; additional real interconnect
                # on three links must be independently qualified.
                cascade=160-tc-2*te-su-hold-skew-route
                pcrom=128-13-q-70-11-2.5-1-skew-route
                print("HC161 CONDITIONAL",name,skew,route,
                      "VGA PH2 addr/load",tuple(round(x,1) for x in now),
                      "PH3 addr/load",tuple(round(x,1) for x in later),
                      "PC cascade/ROM direct",round(cascade,1),round(pcrom,1))
        require(24>6.25 and vga(q,load,0,2)[0]<0,
                "frequency alone insufficient")
        require(vga(q,load,3,5,window=128)[1]<0,
                "later sample feedback negative")
        print("HC161 maximum permitted VGA clock-to-Q at skew3 route5",
              96-55-2-1-3-5,"ns; actual specified",q)
    require(vga(46,15,3,5)==(-16,18.2) or
            tuple(round(x,1) for x in vga(46,15,3,5))==(-16,18.2),
            "HC VGA budget")
    require(tuple(round(x,1) for x in vga(49,15,3,5))==(-19,18.2),
            "HCT VGA budget")
    require(160-53-2*40-16-3-3-5==0,"HCT cascade boundary")
    require(160-46-2*30-13-0-3-5==33,"HC cascade reference")
    # Mixed-family HC inputs cannot be assumed to accept TTL levels.
    print("OPEN HC/HCT161 direct replacement: VGA Flash aperture and PC ROM deadline;"
          " PC cascade, mixed DC levels, enable/load transition restriction"
          " SCHS154D p3 notes 2/3, reset, min delays and slew require qualification")


def generate(base,dest):
    changes=check_baseline(base)
    seen=set()
    for p in dest.rglob("*.kicad_sch"):
        p.write_text(patch(p.read_text(encoding="utf-8"),changes,seen),encoding="utf-8")
    require(seen=={REF},"unpatched U102")

def compare(base,cand):
    b,bp=base
    c,cp=cand
    changes=check_baseline(base)
    require(c==b|changes,"unexpected component delta")
    require(cp==bp,"net/pinfunction/pintype delta")

def margin(phase,skew,route,tcq):
    return round((5-phase)*32-skew-route-tcq-2,3),phase*32-skew-2

def screen():
    require(margin(1,3,5,12.3)==(105.7,27),"old margin")
    require(margin(1,3,5,38)==(80,27),"HCT stage margin")
    require(margin(0,3,5,38)[1]<0,"same-clock hold negative")
    require(margin(1,31,5,38)[1]<0,"late-clock hold negative")
    require(margin(4,20,5,38)[0]<0,"short setup negative")
    # HCT output at 4.5 V, +/-4mA (3.84/0.33V) to ACT input
    # (2/0.8V); actual receiver capacitance/slew still must be verified.
    require(round(3.84-2,2)==1.84 and round(.8-.33,2)==.47,"DC margins")
    require(32-25==7 and 20-25<0,"pulse-width negative")
    # PH3 reset release to following PH1 = 96ns logical; prior ACT74
    # max13ns + 5ns route + 3ns skew, HCT CLR removal13ns.
    require(96-13-5-3-13==62,"reset reference")
    for phase in (0,1,4):
        for skew in (3,10,31):
            for route in (2,5,7):
                print("CONDITIONAL",phase,skew,route,margin(phase,skew,route,38))
    print("DC HCT to ACT at specified current: +1.84V high, +0.47V low")
    print("OPEN U102 input setup/hold (including MAR_H7 mux), metastability, real pulse width, slew, reset and PVT")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("reference",type=Path)
    p.add_argument("--generate",type=Path)
    p.add_argument("--compare",type=Path)
    a=p.parse_args()
    base=read(a.reference)
    require(a.generate or a.compare,"select action")
    if a.generate: generate(base,a.generate)
    if a.compare:
        cand=read(a.compare)
        compare(base,cand)
        b,bp=base
        c,cp=cand
        for wrong in ((c|{REF:OLD},cp),(c|{"U103":NEW},cp),
                      (c,cp|{(REF,"11"):("PH2",*cp[REF,"11"][1:])})):
            try: compare(base,wrong)
            except ValueError as e: print("PASS negative",str(e))
            else: raise ValueError("missed HCT mutation")
        for key in (("U105","5"),("U221","13"),("U16","13"),("U7","9")):
            bad=bp|{key:("BAD_PATH",*bp[key][1:])}
            try: input_paths(bad)
            except ValueError as e: print("PASS negative input/reset path",str(e))
            else: raise ValueError(f"missed input/reset mutation {key}")
        screen()
        input_budget()
        launch_budget()
        family_inventory(b,bp)
        counter_paths(b,bp)
        counter_budget()
        for key in (("U11","10"),("U207","10"),("U212","30"),("U204","9"),("U201","8")):
            bad=bp|{key:("BAD_COUNTER",*bp[key][1:])}
            try: counter_paths(b,bad)
            except ValueError as e: print("PASS negative HC161",str(e))
            else: raise ValueError(f"missed HC161 mutation {key}")
        reset_ff_paths(b,bp)
        reset_ff_budget()
        ksel_paths(b,bp)
        ksel_budget()
        ksel_flash55_budget()
        for key in (("U15","13"),("U9","8"),("R101","2"),("Q108","2")):
            bad=bp|{key:("BAD_KSEL",*bp[key][1:])}
            try: ksel_paths(b,bad)
            except ValueError as e: print("PASS negative U101 KSEL",str(e))
            else: raise ValueError(f"missed KSEL mutation {key}")
        for key in (("U202","12"),("U201","13"),("U202","13"),("U201","17")):
            bad=bp|{key:("BAD_RESET_FF",*bp[key][1:])}
            try: reset_ff_paths(b,bad)
            except ValueError as e: print("PASS negative U202 reset FF",str(e))
            else: raise ValueError(f"missed U202 mutation {key}")
        for key in (("U7","3"),("U4","6"),("U201","6"),("U213","11"),("U201","8"),("U201","12")):
            bad=bp|{key:("BAD_LAUNCH",*bp[key][1:])}
            try: launch_paths(bad)
            except ValueError as e: print("PASS negative launch path",str(e))
            else: raise ValueError(f"missed launch mutation {key}")
        for key,value in ((("U201","1"),("+5V",*bp["U201","1"][1:])),
                          (("U201","19"),("+5V",*bp["U201","19"][1:])),
                          (("U201","14"),(*bp["U201","14"][:2],"output")),
                          (("U201","12"),(*bp["U201","12"][:2],"input")),
                          (("U999","1"),(bp["U201","14"][0],"Y","tri_state"))):
            try: launch_paths(bp|{key:value})
            except ValueError as e: print("PASS negative buffer ownership",str(e))
            else: raise ValueError(f"missed buffer mutation {key}")
        print(MARKER)

if __name__=="__main__": main()
