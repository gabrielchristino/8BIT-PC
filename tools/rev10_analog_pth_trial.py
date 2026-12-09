"""Separate analog PTH trial from the cumulative clock244 XML/project.

onsemi LP2950/D Rev35 pp1,4,9: TO92 1 OUT,2 GND,3 IN;
C-grade 3.221..3.379V across stated conditions. Not a release.
https://www.onsemi.com/pdf/datasheet/lp2950-d.pdf
"""
import argparse
from pathlib import Path
from rev10_dip_trial import (read,require,patch,clock244_paths,
                             REG_FP,PTH_NEW,FLASH_SOCKET)

MODEL="LP2950CZ-3.3G"
FP="Package_TO_SOT_THT:TO-92_Inline"
CAP_MODEL="PolarizedCapacitor"
CAP_FP="Capacitor_THT:CP_Radial_D5.0mm_P2.00mm"
VALUES={"R301":"437R","R309":"143R","R310":"143R","R311":"147R"}
OLD={"R301":"442R","R309":"133R","R310":"133R","R311":"143R"}
MARKER="PASS 67 CI analog LP2950CZ TO92 trial, 62 PTH; electrical and fabrication BLOCKED"

def expect(pins,r,p,n):
    k=(r,str(p))
    require(k in pins and pins[k][0].rsplit("/",1)[-1]==n,
            f"analog pin {r}.{p} {n}")

def changes(base):
    require(base["U305"]==("LP5907MFX-3.3/NOPB","Package_TO_SOT_SMD:SOT-23-5"),
            "analog reference LDO")
    require(base["C306"][0]=="2.2uF","analog reference COUT")
    for r,v in OLD.items():
        require(base[r][0]==v,f"analog reference resistor {r}")
    return {"U305":(MODEL,FP),"C306":("22uF",CAP_FP),
            **{r:(v,base[r][1]) for r,v in VALUES.items()}}

def generate(base,dest):
    import build_rev10_video_output as out
    import build_rev10_mainboard as board
    import build_rev9_integrated as cpu
    import rev10_raster10_candidate as raster
    from isa1_kicad_project import write_symbol_library
    b,bp=base
    clock244_paths(b,bp,True)
    changes(b)
    parts,ports,devices=out.OUTPUT_PARTS,out.PORTS,out.output_devices
    seen=[]
    def trial_devices():
        for r,m,n,x,y,v in devices():
            n=raster.updated(r,n)
            if r=="U305":
                m=MODEL
                n={1:"RGB_VREF",2:"GND",3:"+5V"}
                seen.append(r)
            elif r=="C306":
                m=CAP_MODEL
                v="22uF"
                seen.append(r)
            elif r in VALUES:
                v=VALUES[r]
                seen.append(r)
            yield r,m,n,x,y,v
    try:
        out.OUTPUT_PARTS={**parts,
            MODEL:cpu.Part(((1,"OUT","power_out","right",5.08),
                            (2,"GND","power_in","left",0),
                            (3,"IN","power_in","left",5.08)),FP,10.16),
            CAP_MODEL:cpu.Part(((1,"+","passive","left",0),
                                (2,"-","passive","right",0)),CAP_FP,2.54)}
        out.PORTS=ports|{"VISIBLE_A","VISIBLE_B"}
        out.output_devices=trial_devices
        symbols=out.output_symbols()
        content=out.render_output(board.PROJECT,symbols).replace(
            "Apagamento por VGA_VISIBLE.","Apagamento por VISIBLE_A/B.")
        # Cumulative DIP substitutions from the real clock244 variant.
        patched=set()
        content=patch(content,{r:b[r] for r in ("U301","U302")},patched)
        require(patched=={"U301","U302"},"preserve blanking DIP")
        content=content.replace("C305/C306 com ESR em série.",
                                "C306 22uF polarizado: ensaio; ESR a qualificar.")
        (dest/f"{out.SHEET}.kicad_sch").write_text(content,encoding="utf-8",newline="\n")
        write_symbol_library(dest,out.LIBRARY,symbols)
    finally:
        out.OUTPUT_PARTS,out.PORTS,out.output_devices=parts,ports,devices
    require(sorted(seen)==sorted(("U305","C306",*VALUES)),"analog instance delta")
    table=dest/"fp-lib-table"
    txt=table.read_text()
    if '(name "Capacitor_THT")' not in txt:
        end=txt.rfind(")")
        require(end>=0,"footprint table")
        txt=txt[:end]+'  (lib (name "Capacitor_THT")(type "KiCad")(uri "${KICAD9_FOOTPRINT_DIR}/Capacitor_THT.pretty")(options "")(descr ""))\n'+txt[end:]
        table.write_text(txt)
    print("Generated isolated LP2950CZ analog trial; original project preserved")

def compare(base,candidate):
    b,bp=base
    c,cp=candidate
    require(c==b|changes(b),"exact analog component delta")
    require({k:v for k,v in cp.items() if k[0] not in ("U305","C306")}==
            {k:v for k,v in bp.items() if k[0] not in ("U305","C306")},
            "non-analog pin delta")
    require({p for r,p in cp if r=="U305"}=={"1","2","3"},"analog TO92 pin count")
    for p,n,kind in ((1,"RGB_VREF","power_out"),(2,"GND","power_in"),
                     (3,"+5V","power_in")):
        expect(cp,"U305",p,n)
        require(cp["U305",str(p)][2]==kind,"analog pin role")
    expect(cp,"C306",1,"RGB_VREF")
    expect(cp,"C306",2,"VGA_COUT_R")
    require(cp["C306","1"][1]=="+" and cp["C306","2"][1]=="-","polarized COUT")
    expect(cp,"R316",1,"VGA_COUT_R")
    expect(cp,"R316",2,"GND")
    require(c["R316"][0]=="0.10R","retain trial series ESR")
    for r in ("U303","U304"):
        for p in (2,9,12,19,16): expect(cp,r,p,"RGB_VREF")
    expect(cp,"R312",1,"RGB_VREF")
    expect(cp,"R312",2,"GND")
    expect(cp,"TP301",1,"RGB_VREF")
    net=cp["U305","1"][0]
    require({k for k,v in cp.items() if v[0]==net and v[2]=="power_out"}==
            {("U305","1")},"analog rail driver")
    require(cp["U57","3"][0]!=net,"separate digital and analog rail")
    for r,p,n in (("R301",1,"RGB_BIT0"),("R301",2,"VGA_BLUE"),
                  ("R309",1,"VGA_RED"),("R310",1,"VGA_GREEN"),
                  ("R311",1,"VGA_BLUE")):
        expect(cp,r,p,n)
    for r in ("R309","R310","R311"): expect(cp,r,2,"GND")
    require(c["U306"]==b["U306"],"retain VGA protection")
    require(sum(r.startswith("U") for r in c)==67,"67 CI ceiling")
    pth=sum(r.startswith("U") and (fp.startswith("Package_DIP:") or
            fp in (FP,REG_FP,PTH_NEW[1],FLASH_SOCKET)) for r,(_,fp) in c.items())
    require(pth==62,"62 PTH positions")

def master_clock_screen(comps,pins):
    # CDC328A SCAS327B pp1,3-5: three of six non-inverting
    # outputs used; same-phase skew <=0.5ns, pulse skew <=1ns,
    # tPLH 1.7..5ns / tPHL 1.5..5ns at 50pF+500ohm.
    # CD74ACT244E SCHS339 / CDx4ACT24x rev C p8: 2.5..8.7ns
    # at 5V and 50pF (-40..85C). Independent extrema are a
    # screening envelope, NOT a guaranteed same-chip skew spec.
    require(comps["U58"][0]=="CDC328AD","master clock reference model")
    for p in (1,4,7,9,10,13,15):
        expect(pins,"U58",p,"GND")
    for p in (11,14): expect(pins,"U58",p,"+5V")
    expect(pins,"U58",12,"CLK_SOURCE")
    expect(pins,"J8",2,"CLK_SOURCE")
    expect(pins,"R5",1,"CLK_SOURCE")
    require(pins["U58","12"][0]==pins["J8","2"][0]==pins["R5","1"][0],
            "master source selector/pulldown")
    require(comps["R5"][0]=="47k","clock source pulldown")
    branches=((16,"CLK_31M25",(("U1","3"),("U2","3"),("U3","3"))),
              (3,"CLK_CAPTURE",(("U9","11"),("U55","11"))),
              (6,"CLK_SRAM",(("U9","3"),("U45","3"),("U46","3"),
                             ("U46","11"),("U47","3"),("U55","3"))))
    drivers={"output","tri_state","bidirectional","open_collector",
             "open_emitter","power_out"}
    sizes=[]
    for p,n,essential in branches:
        expect(pins,"U58",p,n)
        k=("U58",str(p))
        net=pins[k][0]
        endpoints={a for a,v in pins.items() if v[0]==net}
        require({a for a in endpoints if pins[a][2] in drivers}=={k},
                "master clock sole driver "+n)
        require(set(essential)<=endpoints,"master clock essential sinks "+n)
        sinks=endpoints-{k}
        sizes.append(len(sinks))
        print("MASTER CLOCK ROOT",n,"sinks",sorted(sinks))
    from itertools import product
    # No physical capacitance measurement: 3/5/8/10pF per sink and
    # 2/5/10/20pF shared wiring/probe allowance. Separate three
    # outputs vs one shared output; fixture ceiling, not absolute max.
    for name,ns in (("separate",sizes),("merged",[sum(sizes)])):
        rows=[]
        for ci,wire in product((3,5,8,10),(2,5,10,20)):
            load=max(n*ci+wire for n in ns)
            rows.append(load<=50)
        print("MASTER CLOCK LOAD CONDITIONAL",name,sum(rows),"/16",
              "at 8pF + 10pF",max(n*8+10 for n in ns))
        if name=="merged": require(max(ns)*8+10>50,"merged clock stress")
    require(8.7-2.5>.5,"independent ACT delay envelope exceeds CDC skew")
    # Each output's absolute delay cancels only on its own branch.
    # Opposite-edge independent extrema reduce an ideal 16ns pulse.
    # Same-device correlation unknown; do not substitute 6.2ns as
    # measured skew or claim a full PVT bound for the ACT at 5V.
    require(16-(8.7-2.5)<16-1,"ACT pulse width sensitivity")
    print("MASTER CLOCK CONDITIONAL CDC same-phase skew .5ns; "
          "ACT independent spread 6.2ns, pulse minimum proxy 9.8ns")
    print("OPEN CDC replacement: input load 3pF typical vs 3x10pF ACT "
          "maximum, oscillator drive/edge, external selector, SSO, "
          "unequal loads, skew and full timing replay. No promotion.")

def master_clock_group_screen(comps,pins):
    # Exact endpoint sets from #228 cumulative XML. Do not confuse
    # this U58 replacement study with the already qualified netlist
    # change to U201; the physical clock network is unchanged.
    roots=((16,"CLK_31M25",tuple((f"U{i}",p) for i in (1,2,3)
                               for p in ("3","11"))),
           (3,"CLK_CAPTURE",(("U5","3"),("U5","11"),("U6","3"),
                            ("U6","11"),("U7","3"),("U9","11"),("U55","11"))),
           (6,"CLK_SRAM",(("U45","3"),("U46","3"),("U46","11"),
                         ("U47","3"),("U9","3"),("U55","3"))))
    original=[]
    for pin,name,sinks in roots:
        expect(pins,"U58",pin,name)
        k=("U58",str(pin))
        require({a for a,v in pins.items() if v[0]==pins[k][0]}==
                set(sinks)|{k},"master clock exact endpoints "+name)
        original.append(set(sinks))
    ring,capture,memory=original
    por={("U55","3"),("U55","11")}
    capture_pair={("U7","3"),("U9","11")}
    # New hypothetical five-channel ACT244/AHCT244 arrangement:
    # keep entire phase/FRAME group together, put both POR stages
    # on a shared branch, retain all SRAM control on one branch.
    # The additional capture split is NOT timing-qualified.
    groups=(ring,capture-por-capture_pair,capture_pair,memory-por,por)
    def check_groups(candidate):
        require(len(candidate)==5,"five clock channels")
        flat=[k for group in candidate for k in group]
        require(len(flat)==len(set(flat))==19 and set(flat)==ring|capture|memory,
                "clock sink conservation")
        require(any(ring<=group for group in candidate),"keep phase ring and FRAME together")
        require(any(por<=group for group in candidate),"keep POR pair together")
        require(any(memory-por<=group for group in candidate),"keep SRAM control together")
    check_groups(groups)
    for bad in ((ring-{("U3","11")},groups[1]|{("U3","11")},*groups[2:]),
                (ring,groups[1]|{("U55","11")},groups[2],groups[3],{("U55","3")}),
                (ring,groups[1],groups[2],groups[3],por-{("U55","3")}),
                (ring,groups[1],groups[2]|{("U46","11")},groups[3]-{("U46","11")},por)):
        try: check_groups(bad)
        except ValueError as e: print("PASS negative clock grouping",str(e))
        else: raise ValueError("missed clock grouping mutation")
    from itertools import product
    for name,layout,expected in (("three",original,7),("five",groups,9)):
        counts=[len(g) for g in layout]
        ok=sum(max(counts)*ci+wire<=50 for ci,wire in
               product((3,5,8,10),(2,5,10,20)))
        require(ok==expected,"master group load sweep")
        print("MASTER CLOCK GROUPS",name,counts,"pass",ok,"/16",
              "8pF+10pF",[n*8+10 for n in counts],
              "ACT/AHCT input worst pF",10*len(layout))
    # U55A Q -> U55B D at the same clock edge. ACT74 Qmin falling
    # 3ns is a fixture-specific proxy, not a guaranteed lower bound
    # for the rising POR stage. Include zero minimum as stress.
    # Setup 3.5ns; hold guard 1ns and reserve 1ns per earlier audit.
    # Route range deliberately includes zero for minimum-delay path.
    for name,spread in (("CDC fixture",.5),("ACT independent",6.2),
                        ("AHCT independent",8.5)):
        # SCLS228O p5: AHCT244 1..9.5ns at 50pF, 4.5..5.5V,
        # IOH/IOL 8mA, Ci max10pF. Independent extremes not skew.
        for shared in (False,True):
            sk=.5+(0 if shared else spread)
            hold=3-sk-1-1
            setup=32-13-5-sk-3.5-1
            print("MASTER POR CONDITIONAL",name,"shared",shared,
                  "setup/hold guard ns",setup,hold)
            require((hold>=0)==(shared or name=="CDC fixture"),"POR hold guard screen")
            require(0-sk-1-1<0,"zero min delay stress remains open")
    print("OPEN five-channel master clock: worst branch 58pF proxy, "
          "five inputs up to50pF vs three up to30pF, inter-branch "
          "reset recovery/capture/SRAM skew and actual minimum Q open. "
          "Do not promote or parallel outputs.")

def master_clock_act541_termination_screen(comps,pins):
    """Conditional ACT541 load/termination comparison, not a layout model.

    TI CDx4ACT54x Rev B: CI max 10pF, 50pF timing fixture.
    https://www.ti.com/lit/ds/symlink/cd74act541.pdf
    No same-package skew guarantee or measured line impedance assumed.
    """
    from itertools import product
    from math import log
    roots=((16,"CLK_31M25"),(3,"CLK_CAPTURE"),(6,"CLK_SRAM"))
    groups=[]
    for pin,name in roots:
        expect(pins,"U58",pin,name)
        k=("U58",str(pin))
        groups.append({a for a,v in pins.items() if v[0]==pins[k][0]}-{k})
    ring,capture,memory=groups
    por={("U55","3"),("U55","11")}
    pair={("U7","3"),("U9","11")}
    five=(ring,capture-por-pair,pair,memory-por,por)
    # Eight branches are possible only by separating the four
    # remaining capture inputs; these crossings need timing review.
    # Derive maximum from actual endpoints, not a desired fanout.
    protected=(ring,memory-por,por,pair)
    rest=set.union(*groups)-set.union(*protected)
    require(len(rest)==4,"ACT541 remaining capture inputs")
    maximum=len(protected)+len(rest)
    require(maximum==8,"ACT541 branch combinatorial ceiling")
    eight=(*protected,*(set((k,)) for k in sorted(rest)))
    def audit(layout):
        flat=[k for g in layout for k in g]
        require(len(flat)==len(set(flat))==19 and set(flat)==set.union(*groups),
                "ACT541 endpoint conservation")
        require(all(any(g<=branch for branch in layout) for g in protected),
                "ACT541 protected shared branches")
    for name,layout in (("five",five),("eight",eight)):
        audit(layout)
        sizes=sorted(map(len,layout),reverse=True)
        loads=[n*8+10 for n in sizes]
        # Eight input channels at max CI vs five; does not include
        # selector, cable, or wiring, which increase source loading.
        print("ACT541 CONDITIONAL",name,"sinks",sizes,"loads pF",loads,
              "source CI max pF",10*len(layout))
        require(max(loads)==58,"ring branch remains limiting")
    try: audit((ring-{("U3","11")},*five[1:],{("U3","11")}))
    except ValueError: print("PASS ACT541 negative split ring")
    else: raise ValueError("ACT541 split ring missed")
    # First-reflection proxy for a lossless point-to-point line with
    # open end. Actual branches have capacitive loads and stubs.
    # Gamma_S is not a guarantee of overshoot at any real pin.
    results={}
    for series in (0,22,33,39,47):
        vals=[]
        for rout,z0 in product((5,10,20,30),(40,50,60,75)):
            gamma=(rout+series-z0)/(rout+series+z0)
            vals.append(abs(gamma))
        results[series]=max(vals)
        # Lumped RC threshold proxy at worst 58pF, no line flight time.
        # The 0.8..2V uncertain region and falling/rising delays are
        # reported independently, not added to datasheet tpd (double count).
        tau=(30+series)*58*.001
        print("ACT541 TERMINATION CONDITIONAL",series,"worst |GammaS|",max(vals),
              "RC rise 0.8..2V ns",tau*log((4.5-.8)/(4.5-2)),
              "RC fall 2..0.8V ns",tau*log(2/.8))
    require(results[39]<results[0] and results[33]<results[0],
            "termination reduces reflection proxy")
    require((10+39-50)/(10+39+50)<0,"reflection sign control")
    require(abs((10+40-50)/(10+40+50))<1e-12,"ideal match control")
    print("OPEN ACT541: input drive up to 80pF before wiring, shared ring "
          "58pF proxy exceeds 50pF fixture, actual skew/hold, stubs, "
          "SSO and termination waveform. No schematic promotion.")


def master_clock_xo_contract(comps,pins):
    """Audit source loading before replacing U58; no schematic promotion."""
    from itertools import product
    # Epson SG-8101series_E_Ver2.0 p2: L_CMOS <=15pF.
    # https://download.epsondevice.com/td/pdf/app/SG-8101CA_en.pdf
    # TI SCHS285B p8: ACT541 CI <=10pF, tPLH/tPHL 2.1..7.5ns
    # at 50pF fixture, -40..85C, min at 5.5V. These independent
    # limits do not specify skew or guarantee a cascaded pulse.
    def source_audit(p):
        for r,k,n in (("X56",1,"+3V3"),("X56",2,"GND"),
                      ("X56",3,"XO_OUT"),("X56",4,"+3V3"),
                      ("R3",1,"XO_OUT"),("R3",2,"XO_DAMPED"),
                      ("J8",1,"XO_DAMPED"),("J8",2,"CLK_SOURCE"),
                      ("J8",3,"CLK_EXT"),("R5",1,"CLK_SOURCE"),
                      ("U58",12,"CLK_SOURCE")):
            expect(p,r,k,n)
        for key,ends in ((("X56","3"),{("X56","3"),("R3","1")}),
                         (("R3","2"),{("R3","2"),("J8","1")}),
                         (("U58","12"),{("U58","12"),("J8","2"),("R5","1")})):
            require({k for k,v in p.items() if v[0]==p[key][0]}==ends,
                    "XO source endpoints "+str(key))
    require(comps["X56"][0]=="SG-8101CA 31.250000MHz TCHPB","XO exact MPN")
    require(comps["R3"][0]=="22R","XO damping value")
    source_audit(pins)
    for k in (("X56","3"),("R3","2"),("J8","1"),("U58","12")):
        try: source_audit(pins|{k:("BAD_XO",*pins[k][1:])})
        except ValueError: print("PASS XO negative",k)
        else: raise ValueError("XO mutation missed "+str(k))
    # Series resistor does not remove the downstream capacitive
    # load. Treat source wiring/selector/probe capacitance as a
    # separate assumed budget, not an extracted value.
    for n,w in product((1,3,5,8),(0,2,5,10)):
        load=n*10+w
        require((load<=15)==(n==1 and w<=5),"XO maximum-C screen")
        print("ACT541 XO CONDITIONAL",n,"inputs",w,"extra pF",load,load<=15)
    # Alternative: one common channel drives FOUR second-stage
    # channels inside the same DIP. ALL loads use the second
    # stage, so no intentional one-stage/two-stage clock crossing.
    # Keep ring+FRAME, SRAM and POR pairs together; merge the
    # two capture-pair sinks with POR. Timing still not closed.
    def sinks(pin):
        k=("U58",str(pin))
        return {a for a,v in pins.items() if v[0]==pins[k][0]}-{k}
    ring,capture,memory=(sinks(p) for p in (16,3,6))
    por={("U55","3"),("U55","11")}
    pair={("U7","3"),("U9","11")}
    groups=(ring,memory-por,capture-por-pair,por|pair)
    flat=[k for group in groups for k in group]
    require(len(flat)==len(set(flat))==19 and set(flat)==ring|capture|memory,
            "common stage endpoint conservation")
    require([len(g) for g in groups]==[6,5,4,4],"common stage groups")
    for n,w in product((3,4,5),(2,5,10)):
        load=n*10+w
        print("ACT541 COMMON STAGE CONDITIONAL",n,w,load,load<=50)
        require((load<=50)==(n<=4),"common stage load fixture")
    for ci,wire in product((3,5,8,10),(2,5,10)):
        branch=max(len(g)*ci+wire for g in groups)
        print("ACT541 FINAL STAGE CONDITIONAL",ci,wire,branch,branch<=50)
    require(max(len(g)*8+10 for g in groups)==58,"ring still over fixture")
    # Independent delay extrema at the specified test fixture:
    # a two-stage common path can narrow pulses in each stage.
    # Nominal 16ns input; actual oscillator duty and correlated
    # delays must be established. No claim of actual minimum.
    spread=7.5-2.1
    require(abs(16-2*spread-5.2)<1e-9,"two-stage pulse sensitivity")
    print("ACT541 COMMON STAGE CONDITIONAL nominal pulse proxy ns",16-2*spread)
    print("OPEN common stage: actual input edge, 15pF XO load, 58pF "
          "ring branch, stage pulse narrowing, PVT/SSO and interbranch "
          "timing. Retain CDC328. X56 is itself SMD, counted as X not U.")


def receiver_feedback_screen(comps,pins):
    # TI SCLA015 (2001) p9 fig8: positive feedback from a
    # noninverting buffer through Rf can retain an undriven bus.
    # Reuse the already required eight-channel receiver, NOT an
    # additional keeper IC. This changes U51 supply to +5V in a
    # hypothetical variant; never join its existing +3V3 to +5V.
    from rev10_dip_trial import receiver_dip_screen
    from itertools import product
    receiver_dip_screen(comps,pins)
    for r,p in (("U40",28),("U42",20),("U24",16),("U25",16),
                ("U26",16),("U27",16)):
        expect(pins,r,p,"+5V")
    expect(pins,"U51",20,"+3V3")
    # ACT244 SCHS287C pp7-8: TTL VIH>=2, VIL<=.8;
    # VOH>=3.8/VOL<=.44 at 4.5V, +/-24mA, -40..85C;
    # II max1uA at rail endpoints. AS7C256C rev1 p4:
    # VOH>=2.4 at -4mA, VOL<=.4 at 8mA, IOZ max1uA.
    # Sweep aggregate leakage rather than assuming data-sheet
    # endpoint leakage applies at intermediate voltages.
    # Use same worst loaded output endpoints conservatively even
    # with weak feedback. Real transfer curves, rail sequencing,
    # loop stability and power-off isolation not modeled.
    resistors=(1000,2200,4700,10000,22000,47000,100000)
    results={}
    for r,leak in product(resistors,(5,12,25,50)):
        peak=5.5/(r*.99)
        low=.44+leak*1e-6*r*1.01
        high=3.8-leak*1e-6*r*1.01
        # Reserve .1V on each TTL threshold; .004A is SRAM
        # characterized high source current, not abs max.
        ok=peak+leak*1e-6<=.004 and low<=.7 and high>=2.1
        results[r,leak]=ok
        print("U51 FEEDBACK CONDITIONAL",r,leak,
              "override mA",round(peak*1000,4),
              "idle low/high V",round(low,5),round(high,5),ok)
    require(results[4700,25] and results[10000,25],"keeper DC candidate")
    require(not results[1000,5] and not results[47000,25],
            "keeper strong/weak resistor negatives")
    # Ideal settled logic only: old value, read/STORE drive, then
    # undriven idle. No contention admitted; startup before first
    # valid drive is deliberately unknown. Feedback cannot replace
    # break-before-make controls or guarantee short input pulses.
    count=0
    for old,data in product(range(256),repeat=2):
        held=old
        for bit in range(8):
            driven=(data>>bit)&1
            held=(held&~(1<<bit))|(driven<<bit)
        require(held==data,"keeper settled handover")
        count+=1
    require(count==65536,"all byte handovers")
    # Historical Rev9 setup allocation; extra delay explicitly
    # accounts for uncertainty in feedback load and slew, not
    # an empirical RC model. HCT SCLS175I p7 max42ns at4.5V,
    # 50pF; ACT244 max8.7ns at5V/50pF; AHCT244 earlier screen9.5ns.
    for model,delay in (("ACT244",8.7),("AHCT244",9.5),("HCT244",42)):
        passes=0
        for extra in (0,2,5,10,20):
            read_margin=129.5-82.5-delay-14.1-1-extra
            store_margin=129.5-86-delay-14.1-1-extra
            passes+=min(read_margin,store_margin)>0
            print("U51 FEEDBACK TIMING CONDITIONAL",model,extra,
                  round(read_margin,2),round(store_margin,2))
        require(passes=={"ACT244":4,"AHCT244":4,"HCT244":0}[model],
                "historical timing screen")
    print("PASS U51 feedback DC sensitivity",sum(results.values()),"/28;",
          count,"ideal settled byte handovers")
    print("OPEN U51 feedback: LVTH Ioff/power-up behavior not reproduced; "
          "initial state, slow transitions, parasitic/SSO, read/write "
          "turnaround, real driver I-V and minimum valid duration, "
          "thermal and actual stock remain open; no promotion")

def receiver_feedback_dynamic_screen():
    # TI SCHS287C p5: ACT recommended input dt/dV <=10ns/V.
    # Alliance AS7C256C Rev1 pp4-5: VOH>=2.4V at 4mA,
    # VOL<=.4V at 8mA; C_IO<=8pF at 25C, AC fixture 30pF+1TTL.
    # These endpoints do NOT determine source impedance. Use
    # deliberately independent Thevenin sensitivity assumptions.
    from itertools import product
    from math import log
    def transition(r,rd,cap,up):
        # Keep old feedback opposing throughout the crossing:
        # no favorable credit for positive feedback or switching.
        # 25uA worst-direction aggregate leakage is an assumption.
        rf=r*.99
        driver=2.4 if up else .4
        keeper=0 if up else 5.5
        start=0 if up else 5.5
        leak=-25e-6 if up else 25e-6
        g=1/rd+1/rf
        end=(driver/rd+keeper/rf+leak)/g
        tau=cap*.001/g  # pF*ohm -> ns
        target=2.1 if up else .7
        boundary=2.0 if up else .8
        if not (end>target if up else end<target):
            return float("inf"),float("inf")
        crossing=tau*log(abs((start-end)/(target-end)))
        slope=tau/abs(end-boundary) # local ns/V at limiting TTL threshold
        return crossing,slope
    counts={}
    for r,rd,c in product((2200,4700,10000),(25,50,100,200),(20,30,50)):
        edges=[transition(r,rd,c,up) for up in (False,True)]
        crossing=max(t for t,_ in edges)
        slew=max(s for _,s in edges)
        # Full crossing time charged against the old residual
        # STORE setup budget 19.7ns, deliberately pessimistic:
        # existing AC access timing already includes a crossing.
        # Do not claim that this models actual additional delay.
        ok=crossing<19.7 and slew<=10
        counts[r,rd,c]=ok
        print("U51 RC CONDITIONAL",r,rd,c,
              "cross ns",round(crossing,3),"ns/V",round(slew,3),ok)
    require(len(counts)==36 and sum(counts.values())==21,"receiver transition grid")
    require(counts[4700,25,20],"receiver fast-driver positive")
    require(not counts[4700,200,50],"receiver slow-edge negative")
    require(not counts[2200,200,50],"receiver stronger-feedback negative")
    # With no active driver after power-on, resistive feedback
    # cannot guarantee selection of a valid rail. No assertion of
    # deterministic startup until a valid driver has overwritten it.
    # ACT recommended VI range 0..VCC; the previous LVTH Ioff feature
    # is absent. A current-limiting resistor in the feedback branch
    # does not protect direct DQ input from unpowered ACT clamps.
    print("PASS U51 transition sensitivity",sum(counts.values()),"/36")
    print("OPEN U51: characterize actual SRAM/ACT574 driver I-V, DQ "
          "edge and capacitance, simultaneous switching, reset startup "
          "and rail sequencing; no keeper equivalence or promotion.")

def receiver_fixed_bias_screen():
    """Compare fixed idle polarity after U51 logical no-retention replay."""
    from itertools import product
    from math import log
    # TI SCBA004E p6: passive bus RC; SCHS287C p5: ACT
    # dt/dV <=10ns/V. Alliance AS7C256C rev1 p4: 4mA source,
    # 8mA sink characterized levels. These are not total-chip limits.
    # 1% R, 20/30/50pF and 5/25uA aggregate leakage are assumptions.
    # Test only release to idle, not active driver slew or power-off.
    results={}
    for up,r,c,leak in product((False,True),
            (470,680,820,1000,1200,1500,2200,4700,10000),
            (20,30,50),(5,25)):
        rmax=r*1.01
        current=5.5/(r*.99)+leak*1e-6
        final=4.5-leak*1e-6*rmax if up else leak*1e-6*rmax
        target=2.1 if up else .7
        boundary=2.0 if up else .8
        valid=final>target if up else final<target
        tau=rmax*c*.001
        if valid:
            slope=tau/abs(final-boundary)
            settle=tau*log(abs(((.4 if up else 5.5)-final)/(target-final)))
        else:
            slope=settle=float("inf")
        # Full-rail opposing current is deliberately conservative.
        # Local slope across TTL uncertainty band is a screen, not
        # proof of the full input transition spec.
        ok=valid and current<=(.008 if up else .004) and slope<=10
        results[up,r,c,leak]=ok
        print("U51 FIXED BIAS CONDITIONAL", "up" if up else "down",
              r,c,leak,"mA",round(current*1000,3),
              "eight-bit mA",round(current*8000,3),
              "idle V",round(final,4),"ns/V",round(slope,3),
              "settle ns",round(settle,3),ok)
    require(len(results)==108,"fixed bias grid")
    require(sum(v for k,v in results.items() if not k[0])==0,
            "fixed bias pulldown screen")
    require(sum(v for k,v in results.items() if k[0])==7,
            "fixed bias pullup screen")
    require(results[True,820,20,25],"fixed bias fast low-C positive")
    require(not results[True,470,20,5],"fixed bias excessive current negative")
    require(not results[True,10000,30,25],"fixed bias slow release negative")
    require(not any(v for k,v in results.items() if k[2]==50),
            "fixed bias high-C rejection")
    print("PASS U51 fixed bias sensitivity 7/108; pullup 7/54, pulldown 0/54")
    print("OPEN U51 fixed bias: no candidate selected; verify aggregate SRAM "
          "sink and ACT574 loading, driver I-V, rise/fall, 5V rail sequencing, "
          "Ioff, actual capacitance, thermal, simultaneous switching and sourcing")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("reference",type=Path)
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--generate",type=Path)
    g.add_argument("--compare",type=Path)
    a=p.parse_args()
    base=read(a.reference)
    if a.generate:
        generate(base,a.generate)
        return
    cand=read(a.compare)
    compare(base,cand)
    c,cp=cand
    for k in (("U305","1"),("U305","3"),("C306","1"),("C306","2"),
              ("U303","2"),("U304","16"),("R301","2"),("R316","2")):
        try: compare(base,(c,cp|{k:("BAD_ANALOG",*cp[k][1:])}))
        except ValueError as e: print("PASS negative analog",str(e))
        else: raise ValueError(f"missed analog mutation {k}")
    for r in ("R301","R309","R311","C306","U305"):
        try: compare(base,(c|{r:("BAD_VALUE",c[r][1])},cp))
        except ValueError as e: print("PASS negative analog value",str(e))
        else: raise ValueError(f"missed analog value {r}")
    master_clock_screen(c,cp)
    for k in (("U58","12"),("U58","16"),("U58","3"),("U58","6"),
              ("U9","11"),("U46","11"),("U1","3"),("J8","2")):
        try: master_clock_screen(c,cp|{k:("BAD_MASTER_CLOCK",*cp[k][1:])})
        except ValueError as e: print("PASS negative master clock",str(e))
        else: raise ValueError(f"missed master clock mutation {k}")
    master_clock_group_screen(c,cp)
    master_clock_act541_termination_screen(c,cp)
    master_clock_xo_contract(c,cp)
    receiver_feedback_screen(c,cp)
    receiver_feedback_dynamic_screen()
    receiver_fixed_bias_screen()
    print(MARKER)

if __name__=="__main__":
    main()
