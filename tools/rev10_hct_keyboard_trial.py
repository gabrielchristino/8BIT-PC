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
        print(MARKER)

if __name__=="__main__": main()
