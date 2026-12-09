"""Separate cumulative U51 native-DIP candidate; not electrical signoff.

TI SCBS663D pp1-5, onsemi 2N3904/D rev3 pp1-2. Replace only U51,
move C51 supply, add discrete POR-qualified OE request. Preserve all
other nets and original project; validate generated XML independently.
"""
import argparse
import re
from pathlib import Path
from rev10_dip_trial import read, require, receiver_dip_screen
from rev10_analog_pth_trial import FP as ANALOG_FP, REG_FP, PTH_NEW, FLASH_SOCKET

MODEL="SN74ABTH245N"
DIP="Package_DIP:DIP-20_W7.62mm"
QMODEL="2N3904"
QFP="Package_TO_SOT_THT:TO-92_Inline"
RFP="Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal"
MARKER="PASS 67 CI ABTH245 DIP trial, 63 PTH positions; electrical and fabrication BLOCKED"
NEW={"Q51":(QMODEL,QFP),"R51":("1k",RFP),
     "R52":("2.2k",RFP),"R53":("680R",RFP)}
# Explicit symbol roles; A/B are physically bidirectional.
UPINS=tuple((2+i,f"A{i+1}","bidirectional","left",22.86-2.54*i)
            for i in range(8))+tuple(
            (18-i,f"B{i+1}","bidirectional","right",22.86-2.54*i)
            for i in range(8))+((1,"DIR","input","left",-2.54),
            (19,"OE#","input","left",-5.08),
            (10,"GND","power_in","right",-17.78),
            (20,"VCC","power_in","right",-20.32))
QPINS=((1,"E","passive","right",-5.08),
       (2,"B","passive","left",0),
       (3,"C","open_collector","right",5.08))
RPINS=((1,"1","passive","left",0),(2,"2","passive","right",0))
# 1 E, 2 B, 3 C per onsemi datasheet, not generic TO92 bondout.
NETS={"U51":{1:"+5V",10:"GND",19:"U51_OE_N",20:"+5V",
              **{2+i:f"DQ{i}" for i in range(8)},
              **{18-i:f"MEM_DATA{i}" for i in range(8)}},
      "Q51":{1:"GND",2:"U51_OE_BASE",3:"U51_OE_N"},
      "R51":{1:"POR_N",2:"U51_OE_BASE"},
      "R52":{1:"U51_OE_BASE",2:"GND"},
      "R53":{1:"+5V",2:"U51_OE_N"}}

def base_check(base):
    comps,pins=base
    receiver_dip_screen(comps,pins)
    require(not set(NEW)&set(comps),"new reference collision")
    require(pins["C51","1"][0]==pins["U51","20"][0],"C51 old rail")
    require(pins["U55","9"][0].rsplit("/",1)[-1]=="POR_N","POR driver")
    require(comps["U305"][1]==ANALOG_FP,"cumulative analog reference")

def generate(base,dest):
    from build_rev9_divider import block, component, uid
    base_check(base)
    p=dest/"rev10_sram.kicad_sch"
    lines=p.read_text().splitlines()
    old=[s for s in lines if '(lib_id ' in s and '(property "Reference" "U51"' in s]
    require(len(old)==1,"unique U51 instance")
    m=re.search(r'\(at ([0-9.]+) ([0-9.]+) 0\)',old[0])
    child=re.search(r'\(path "([^"]+)" \(reference "U51"\)',old[0])
    require(m and child,"U51 position/instance path")
    x,y=map(float,m.groups())
    project="rev10_mainboard"
    path=child[1]
    require(path.startswith("/"+str(uid(project))+"/"),"SRAM sheet path")
    remove={str(uid(f"U51:{pin}:{kind}")) for pin in range(1,21)
            for kind in ("net","wire","nc")}
    out=[s for s in lines if s!=old[0] and not any(
         f'(uuid "{u}")' in s for u in remove)]
    require(len(lines)-len(out)==41,"old U51 pin labels/wires")
    c51=str(uid("C51:1:net"))
    matches=[i for i,s in enumerate(out) if f'(uuid "{c51}")' in s]
    require(len(matches)==1 and '" +3V3"' not in out[matches[0]]
            and '"+3V3"' in out[matches[0]],"C51 label")
    out[matches[0]]=out[matches[0]].replace('"+3V3"','"+5V"',1)
    syms=[block(MODEL,"U",UPINS,26.67),block(QMODEL,"Q",QPINS,10.16),
          block("ISA1_R_Axial","R",RPINS,2.54)]
    require(out.count("(lib_symbols")==1,"embedded symbol section")
    i=out.index("(lib_symbols")+1
    out[i:i]=syms
    def instance(ref,symbol,value,fp,xx,yy,pins,height):
        rows=component(ref,symbol,value,fp,xx,yy,pins,NETS[ref],height,project)
        return [s.replace(f'(path "/{uid(project)}"',f'(path "{path}"')
                 .replace('(label ','(global_label ',1)
                 .replace('" (at ','" (shape passive) (at ',1)
                if s.startswith('(label ') else
                s.replace(f'(path "/{uid(project)}"',f'(path "{path}"')
                for s in rows]
    added=instance("U51",MODEL,MODEL,DIP,x,y,UPINS,26.67)
    added+=instance("Q51",QMODEL,QMODEL,QFP,53.34,309.88,QPINS,10.16)
    for i,r in enumerate(("R51","R52","R53")):
        added+=instance(r,"ISA1_R_Axial",NEW[r][0],RFP,
                        139.7+86.36*i,309.88,RPINS,2.54)
    require(out[-1]==")","sheet end")
    out[-1:-1]=added
    p.write_text("\n".join(out)+"\n",encoding="utf-8")
    lib=dest/"Divider.kicad_sym"
    s=lib.read_text().rstrip()
    require(s.endswith(")"),"symbol library end")
    lib.write_text(s[:-1]+"\n"+"\n".join(
        v.replace('"Divider:','"',1) for v in syms)+"\n)\n")
    tab=dest/"fp-lib-table"
    s=tab.read_text().rstrip()
    if '(name "Resistor_THT")' not in s:
        s=s[:-1]+'  (lib (name "Resistor_THT")(type "KiCad")(uri "${KICAD9_FOOTPRINT_DIR}/Resistor_THT.pretty")(options "")(descr ""))\n)'
        tab.write_text(s+"\n")
    print("Generated separate ABTH245 native DIP candidate; NOT FOR FABRICATION")

def startup_contract(comps,pins):
    """Audit the real POR -> two-stage RUN chain and U51 OE request.
    This is an ordering contract, NOT a transistor or brownout model.
    """
    from itertools import product
    def audit(p):
        def net(r,pin): return p[r,str(pin)][0].rsplit("/",1)[-1]
        expected={
            ("U55",9):"POR_N",
            ("U231",12):"POR_N",("U231",13):"+5V",
            ("U231",11):"ATX_POR_B_N",
            ("U8",1):"ATX_POR_B_N",("U8",13):"ATX_POR_B_N",
            ("U8",2):"ATX_REQ_N",("U8",3):"FRAME_CLK",
            ("U8",5):"REQ_SAMPLE_N",("U8",12):"REQ_SAMPLE_N",
            ("U8",11):"FRAME_CLK",("U8",9):"RUN_N",
            ("R51",1):"POR_N",("R51",2):"U51_OE_BASE",
            ("Q51",2):"U51_OE_BASE",("Q51",3):"U51_OE_N",
            ("U51",19):"U51_OE_N",
        }
        for (r,pin),n in expected.items():
            require(net(r,pin)==n,f"ABTH startup {r}.{pin} {n}")
        por=p["U55","9"][0]
        ends={k for k,v in p.items() if v[0]==por}
        require({("U55","9"),("R51","1"),("U231","12")}<=ends,
                "ABTH POR endpoints")
        require({k for k in ends if p[k][2] in
                 ("output","tri_state","bidirectional","open_collector",
                  "open_emitter","power_out")}=={("U55","9")},
                "ABTH POR driver ownership")
        return ends
    require("ACT74" in comps["U8"][0] and "ACT74" in comps["U55"][0],
            "ABTH startup FF models")
    ends=audit(pins)
    for k in (("U8","12"),("U8","13"),("U8","11"),("U231","12"),
              ("R51","1"),("U51","19")):
        try: audit(pins|{k:("BAD_STARTUP",*pins[k][1:])})
        except ValueError as exc: print("PASS ABTH startup negative",k,str(exc))
        else: raise ValueError("missed ABTH startup mutation "+str(k))
    print("ABTH POR actual endpoints",sorted(ends))
    # R51 base current is extra DC load, not a new CMOS input.
    # Conservative upper bound uses VBE=0 and 5.5V at POR;
    # no credit from the base divider. ACT74 output VOH fixture
    # uses 24mA, not a transient/current-budget guarantee.
    extra=5.5/(1000*.99)
    require(extra<.024,"POR DC load comparison only")
    print("ABTH POR additional conditional DC mA",extra*1000)
    # Ideal two successive FRAME edges: earliest RUN on the second.
    # ATX_QUAL may postpone release, not bring it forward, provided
    # both asynchronous resets actually clear and setup/hold holds.
    # Test first edge coincidence as a worst-case arithmetic model.
    for first in range(160):
        sample=run=0
        for edge in (first,first+160,first+320):
            run,sample=sample,1
            if run: break
        require(edge==first+160,"two-stage startup ordering")
    # Historical independent 21ns skew/5ns routing screen, 2ns
    # engineering guard. OE falling is a discrete turn-on delay
    # (including POR-to-base delay and threshold crossing); the
    # 6.2ns ABTH enable reference follows a valid OE transition.
    # Require receiver enabled BEFORE RUN, no first-opcode credit.
    # Not a measured lower bound on the physical interval.
    rows=[]
    for skew,route,turn_on in product((0,10,21),(0,2,5),(0,25,50,100,150,200)):
        margin=160-skew-route-2-6.2-turn_on
        rows.append((skew,route,turn_on,margin))
    require(len(rows)==54,"ABTH startup delay grid")
    require(all(m>=0 for s,r,t,m in rows if t<=100),"conditional early OE")
    require(all(m<0 for s,r,t,m in rows if t>=200),"late OE negative")
    # A broken one-stage release cannot be given the 160ns credit.
    require(0-21-5-2-6.2<0,"one-stage startup negative")
    allowance=160-21-5-2-6.2
    print("ABTH STARTUP CONDITIONAL",len(rows),"corners",
          sum(m>=0 for s,r,t,m in rows),"pass",
          "worst allocation for POR-to-OE-low ns",allowance)
    print("ABTH BENCH REQUIRED: capture local VCC, POR_N, ATX_POR_B_N, "
          "FRAME_CLK, RUN_N, OE_N and DQ/MEM_DATA with actual probe loads; "
          "first read after cold start and reset, held clock, brownout, "
          "supply rise >=200us/V and partial-power Ioff at specified voltages. "
          "Require OE enabled before RUN on startup; verify real setup/hold, "
          "5ns/V input slew, turn-off/CE/WE sequencing, no backfeed. "
          "Do not infer power-down from startup calculation.")


def compare(base,candidate):
    b,bp=base
    c,cp=candidate
    base_check(base)
    require(c==b|NEW|{"U51":(MODEL,DIP)},"exact component delta")
    changed={"U51","C51",*NEW}
    require({k:v for k,v in cp.items() if k[0] not in changed}==
            {k:v for k,v in bp.items() if k[0] not in changed},
            "unrelated pin delta")
    require(cp["C51","1"]==("+5V",*bp["C51","1"][1:]) and
            cp["C51","2"]==bp["C51","2"],"C51 power/ground")
    def audit(pins):
        for r,nets in NETS.items():
            require({int(p) for rr,p in pins if rr==r}==set(nets),
                    f"ABTH {r} pin set")
            for p,n in nets.items():
                require(pins[r,str(p)][0].rsplit("/",1)[-1]==n,
                        f"ABTH {r}.{p} net")
        for p,name,kind,_,_ in UPINS:
            require(pins["U51",str(p)][1:]==(name,kind),"ABTH symbol role")
        for n,ends in (("U51_OE_N",{("U51","19"),("Q51","3"),("R53","2")}),
                       ("U51_OE_BASE",{("Q51","2"),("R51","2"),("R52","1")})):
            require({k for k,v in pins.items() if v[0].rsplit("/",1)[-1]==n}
                    ==ends,f"ABTH {n} ownership")
        for i in range(8):
            for p,old in ((2+i,(2,4,6,8,11,13,15,17)[i]),
                          (18-i,(18,16,14,12,9,7,5,3)[i])):
                net=pins["U51",str(p)][0]
                require({k for k,v in pins.items() if v[0]==net}==
                        ({k for k,v in bp.items() if v[0]==bp["U51",str(old)][0]}
                         -{("U51",str(old))})|{("U51",str(p))},
                        "ABTH data endpoint delta")
    audit(cp)
    startup_contract(c,cp)
    for k in (("U51","1"),("U51","19"),("U51","20"),("U51","3"),
              ("Q51","1"),("Q51","2"),("R53","1"),("R51","1")):
        try: audit(cp|{k:("BAD_ABTH",*cp[k][1:])})
        except ValueError as exc: print("PASS ABTH schematic negative",k,str(exc))
        else: raise ValueError("missed ABTH schematic mutation "+str(k))
    require(sum(r.startswith("U") for r in c)==67,"CI count")
    pth=sum(r.startswith("U") and (fp.startswith("Package_DIP:") or
            fp in (ANALOG_FP,REG_FP,PTH_NEW[1],FLASH_SOCKET))
            for r,(_,fp) in c.items())
    require(pth==63,"PTH position count")
    # Static, conditional only: 25C 2N3904 VCEsat <=.2 at
    # IC10mA/IB1mA. Do not extend that guarantee to other corners.
    # Pullup plus 1uA control-input leakage, R +/-1%; assumed
    # VBE<=.95V and POR VOH>=3.76V when powered.
    ic=5.5/(680*.99)+1e-6
    ib=(3.76-.95)/(1000*1.01)-.95/(2200*.99)
    require(ic<.010 and ib>.001,"conditional transistor drive")
    # RC local slope at 2V, NOT a measured full-edge slew.
    # 4pF typical OE + 4pF Cobo reference + wiring is uncertain.
    from math import log
    for cap in (8,12,18,20,30):
        tau=680*1.01*cap*.001
        print("ABTH OE CONDITIONAL cap pF",cap,
              "ns/V at2V",tau/(4.5-2),
              "RC ns to2V",tau*log((4.5-.2)/(4.5-2)))
    require(680*1.01*18*.001/(4.5-2)<5,"low-C proxy")
    require(680*1.01*20*.001/(4.5-2)>5,"high-C negative")
    print("OPEN ABTH: POR_N extra load, OE storage/rise/fall, "
          "power-up 200us/V minimum, reset/brownout, keeper override, "
          "data slew, actual current and national availability. "
          "No electrical qualification.")
    print(MARKER)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("base",type=Path)
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--generate",type=Path)
    g.add_argument("--compare",type=Path)
    a=p.parse_args()
    b=read(a.base)
    if a.generate: generate(b,a.generate)
    else: compare(b,read(a.compare))
if __name__=="__main__": main()
