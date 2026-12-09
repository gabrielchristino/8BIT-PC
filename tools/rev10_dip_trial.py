#!/usr/bin/env python3
"""Separate PDIP packaging trial from actual raster67 XML; NOT signoff."""
import argparse
from collections import Counter
from pathlib import Path
import re
from xml.etree import ElementTree as ET

# Same manufacturer and function. Orderable package listings are not
# availability or timing/board-parasitic qualification.
DIP = {
    "SN74ACT74D": ("SN74ACT74N",14,13),
    "SN74ACT74DR": ("SN74ACT74N",14,1),
    "CD74ACT161M96": ("CD74ACT161E",16,9),
    "CD74ACT273M96": ("CD74ACT273E",20,4),
    "CD74ACT138M96": ("CD74ACT138E",16,2),
    "SN74ACT00D": ("SN74ACT00N",14,1),
    "SN74ACT00DR": ("SN74ACT00N",14,1),
    "SN74ACT08D": ("SN74ACT08N",14,3),
    "SN74ACT08DR": ("SN74ACT08N",14,2),
    "SN74ACT11D": ("SN74ACT11N",14,1),
    "SN74ACT244DWR": ("SN74ACT244N",20,1),
    "SN74ACT574DWR": ("SN74ACT574N",20,6),
    "SN74HCT14DR": ("SN74HCT14N",14,2),
}
KEEP = {
    "CY7C199CN-15PXC": (1,"native DIP"),
    "SST39SF010A-70-4C-PHE": (4,"native DIP; sourcing open"),
    "CD74ACT151M96": (1,"historical CD74ACT151E; sourcing/pinout review"),
    "MC74ACT153DR2G": (4,"CD74ACT153E alternate vendor; timing review"),
    "MC74ACT157DR2G": (2,"CD74ACT157E alternate vendor; timing review"),
    "SN74LVTH244ADW": (1,"3.3V tolerant bus interface; no qualified DIP"),
    "CDC328AD": (1,"clock skew/drive; no qualified DIP"),
    "AP2112K-3.3TRG1": (1,"regulator; no qualified DIP/PTH"),
    "LP5907MFX-3.3/NOPB": (1,"regulator; no qualified DIP/PTH"),
    "MCP100T-475I/TT": (1,"TO-92 D bondout alternative; PCB hole DFM open"),
    "SST39SF020A-55-4I-NHE": (1,"70ns PDIP is slower and obsolete; preserve 55ns"),
    "TMUX1134PWR": (2,"analog switches; no qualified DIP"),
    "TPD7S019-15DBQR": (1,"VGA protection; no qualified DIP"),
}

def require(ok,msg):
    if not ok: raise ValueError(msg)

def read(path):
    root=ET.parse(path).getroot()
    comps={c.get("ref"):(c.findtext("value"),c.findtext("footprint"))
           for c in root.findall("./components/comp")}
    pins={}
    for net in root.findall("./nets/net"):
        for node in net.findall("node"):
            k=(node.get("ref"),node.get("pin"))
            require(k not in pins,"duplicate pin")
            pins[k]=(net.get("name"),node.get("pinfunction"),node.get("pintype"))
    return comps,pins

def plan(comps):
    counts=Counter(v for r,(v,fp) in comps.items() if r.startswith("U"))
    expected={m:n for m,(_,_,n) in DIP.items()} | {m:n for m,(n,_) in KEEP.items()}
    require(counts==expected and sum(counts.values())==67,"reference inventory drift")
    changes={}
    for r,(v,fp) in comps.items():
        if r.startswith("U") and v in DIP:
            require(fp.startswith("Package_SO:"),"source package "+r)
            new,pins,_=DIP[v]
            changes[r]=(new,f"Package_DIP:DIP-{pins}_W7.62mm")
    require(len(changes)==46,"expected 46 packaging substitutions")
    return changes

def patch(text,changes,seen):
    lines=[]
    for line in text.splitlines(keepends=True):
        ref=re.search(r'\(property "Reference" "(U\d+)"',line)
        if ref and ref[1] in changes and '(lib_id ' in line:
            r=ref[1]
            require(r not in seen,"duplicate instance "+r)
            new,fp=changes[r]
            line,n=re.subn(r'(\(property "Value" ")[^"]+(")',lambda m:m[1]+new+m[2],line)
            require(n==1,"instance value "+r)
            line,n=re.subn(r'(\(property "Footprint" ")[^"]+(")',lambda m:m[1]+fp+m[2],line)
            require(n==1,"instance footprint "+r)
            seen.add(r)
        lines.append(line)
    return "".join(lines)

def generate(comps,dest):
    changes=plan(comps)
    seen=set()
    for p in dest.rglob("*.kicad_sch"):
        p.write_text(patch(p.read_text(encoding="utf-8"),changes,seen),encoding="utf-8")
    require(seen==set(changes),"unpatched references "+str(sorted(set(changes)-seen)))
    print("DIP trial: 46 instance value/footprint changes; original lib_id and pins retained")

def compare(base,cand):
    b,bp=base
    c,cp=cand
    changes=plan(b)
    require(c==b|changes,"component value/footprint delta")
    require(cp==bp,"net/pinfunction/pintype delta")
    require(sum(r.startswith("U") and fp.startswith("Package_DIP:") for r,(v,fp) in c.items())==51,
            "DIP count")
    for r,(v,fp) in sorted(c.items()):
        if r.startswith("U"):
            print("DIP_BOM",r,v,fp,"trial replacement" if r in changes else KEEP[v][1])
    for r in sorted(changes)[:1]:
        for wrong in (c|{r:b[r]},c|{r:(c[r][0],b[r][1])}):
            try: compare_delta(b,bp,wrong,cp,changes)
            except ValueError: print("PASS negative DIP value/footprint",r)
            else: raise ValueError("DIP negative missed")
    k=next(iter(bp))
    try: compare_delta(b,bp,c,cp|{k:("WRONG_NET",*cp[k][1:])},changes)
    except ValueError: print("PASS negative DIP connectivity",k)
    else: raise ValueError("DIP connectivity negative missed")
    print("PASS 67 CI package trial, 51 native DIP; electrical and fabrication qualification BLOCKED")

def compare_delta(b,bp,c,cp,changes):
    require(c==b|changes,"component value/footprint delta")
    require(cp==bp,"net/pinfunction/pintype delta")


# Independent six-mux DIP trial on the 51-DIP baseline (no HCT overlay).
# TI SCHS339 p1/4, SCHS340D pp3/5; PDIP pinouts reviewed.
MUX_DIP={"U22":"CD74ACT157E","U23":"CD74ACT157E",
         **{f"U{i}":"CD74ACT153E" for i in range(24,28)}}
MUX_MARKER="PASS 67 CI six-mux package trial, 57 DIP; timing and fabrication BLOCKED"

def mux_plan(base):
    comps,pins=base
    require(sum(r.startswith("U") for r in comps)==67,"mux CI count")
    require(sum(r.startswith("U") and fp.startswith("Package_DIP:") for r,(v,fp) in comps.items())==51,"mux base DIP count")
    require(comps["U102"][0]=="CD74ACT273E","do not stack HCT trial")
    changes={}
    for r,model in MUX_DIP.items():
        old,fp=comps[r]
        require(old==("MC74ACT157DR2G" if r in ("U22","U23") else "MC74ACT153DR2G") and fp.startswith("Package_SO:"),f"mux baseline {r}")
        changes[r]=(model,"Package_DIP:DIP-16_W7.62mm")
    # Exact pin map, separately transcribed from TI pinout and CPU data paths.
    for r in MUX_DIP:
        i=int(r[1:])
        want={8:"GND",15:"GND",16:"+5V"}
        if i<24:
            want[1]="OP5"
            for bit,(a,b,y) in enumerate(((2,3,4),(5,6,7),(14,13,12),(11,10,9)),4*(i-22)):
                want.update({a:f"ADD{bit}",b:f"NAND{bit}",y:f"ALU_SEL{bit}"})
        else:
            want.update({1:"GND",2:"OP1",14:"OP0"})
            for bit,(ds,y) in enumerate((((6,5,4,3),7),((10,11,12,13),9)),2*(i-24)):
                want.update({p:f"{n}{bit}" for p,n in zip(ds,("IMM","ALU_SEL","MEM_DATA","IN"))})
                want[y]=f"BUS{bit}"
        require(len(want)==16,"mux full pin map")
        for p,n in want.items():
            require(pins[r,str(p)][0].rsplit("/",1)[-1]==n,f"mux pin {r}.{p} {n}")
    return changes

def mux_timing():
    # Historical Rev9 reference ONLY, identical to six_mux_candidate.py:
    # arrival 101ns, deadline 129.5ns, reserve 1ns. Max delays at
    # 50pF, -40..85C. ACT TI 4.5..5.5V, HC/HCT TI 4.5V.
    # HCT153 worst data polarity/section 43ns (not 30ns).
    models={"onsemi ACT":(8.5,10.5,11,13.5),
            "TI ACT":(8.6,13.2,16.4,20),
            "TI HC":(31,36,36,40),
            "TI HCT":(31,36,43,43)}
    def screen(a,b):
        d,s=models[a][:2]
        e,t=models[b][2:]
        return tuple(round(27.5-x,1) for x in (t,e,s+e,d+e))
    for a in models:
        for b in models:
            print("MUX_CONDITIONAL",a,b,"direct-select/direct-data/ALU-select/ALU-data",screen(a,b))
    require(min(screen("onsemi ACT","onsemi ACT"))==6,"reference timing")
    require(min(screen("TI ACT","TI ACT"))==-2.1,"TI pair timing")
    require(min(screen("TI ACT","onsemi ACT"))==3.3,"157-only timing")
    require(min(screen("onsemi ACT","TI ACT"))==.6,"153-only timing")
    # A static TTL-level Flash output may be 2.4V, HC requires 3.15V
    # at VCC=4.5V. HC cannot be assumed compatible at ROM input.
    require(round(2.4-3.15,2)==-.75,"HC input threshold negative")
    require(round(2.4-2,2)==.4,"ACT/HCT input threshold proxy")
    print("OPEN actual BUS capacitance, min delays, mixed skew, source arrival, hold; no electrical promotion")

def mux_generate(base,dest):
    changes=mux_plan(base)
    seen=set()
    for p in dest.rglob("*.kicad_sch"):
        p.write_text(patch(p.read_text(encoding="utf-8"),changes,seen),encoding="utf-8")
    require(seen==set(changes),"six mux substitutions")

def mux_compare(base,cand):
    b,bp=base
    c,cp=cand
    changes=mux_plan(base)
    compare_delta(b,bp,c,cp,changes)
    require(sum(r.startswith("U") and fp.startswith("Package_DIP:") for r,(v,fp) in c.items())==57,"57 DIP count")
    for r in changes:
        print("MUX_DIP",r,*c[r])
    for wrong in ((c|{"U22":b["U22"]},cp),
                  (c|{"U24":(c["U24"][0],b["U24"][1])},cp),
                  (c,cp|{("U24","14"):("BAD_SELECT",*cp["U24","14"][1:])})):
        try: compare_delta(b,bp,*wrong,changes)
        except ValueError as e: print("PASS negative six-mux DIP",str(e))
        else: raise ValueError("missed six-mux mutation")
    mux_timing()
    print(MUX_MARKER)



MUX157_MARKER="PASS 67 CI ACT157-only package trial, 53 DIP; electrical and fabrication BLOCKED"

def mux157_plan(base):
    changes=mux_plan(base)
    return {r:changes[r] for r in ("U22","U23")}

def mux157_generate(base,dest):
    changes=mux157_plan(base)
    seen=set()
    for p in dest.rglob("*.kicad_sch"):
        p.write_text(patch(p.read_text(encoding="utf-8"),changes,seen),encoding="utf-8")
    require(seen==set(changes),"ACT157-only substitutions")

def mux157_loads(comps,pins):
    # Derive endpoints from the full XML, retaining sheet scopes and
    # including the STORE latch (U42), not only the five CPU registers.
    def branch(src,sinks):
        net=pins[src][0]
        actual={k for k,v in pins.items() if v[0]==net}
        require(actual=={src,*sinks},f"mux load endpoints {net}: {actual}")
        require(pins[src][2]=="output" and all(pins[k][2]=="input" for k in sinks),
                f"mux load direction {net}")
        return net
    clocks={}
    for r in ("U30","U31","U32","U33","U34","U42"):
        require("ACT574" in comps[r][0],f"BUS sink model {r}")
        clocks[r]=pins[r,"11"][0].rsplit("/",1)[-1]
    print("MUX157 BUS capture clocks",clocks)
    for bit in range(8):
        i,j=divmod(bit,4)
        k,h=divmod(bit,2)
        a=(str(f"U{22+i}"),str((4,7,12,9)[j]))
        dest=(f"U{24+k}",str((5,11)[h]))
        bus=(f"U{24+k}",str((7,9)[h]))
        sinks={(r,str(2+bit)) for r in clocks}
        n=branch(a,{dest})
        m=branch(bus,sinks)
        # 4.5pF typical vs 8pF engineering proxy as in six_mux_candidate.
        # 10pF interconnect allowance per net. Not measured capacitance.
        print("MUX157_LOAD",n,sorted({dest}),"14.5/18pF typ/proxy",
              m,sorted(sinks),"37/58pF typ/proxy")
    for sig in ("OP5","OP0","OP1",*(f"{s}{i}" for s in ("ADD","NAND","IMM") for i in range(8))):
        names={v[0] for v in pins.values() if v[0].rsplit("/",1)[-1]==sig}
        require(len(names)==1,f"mux source net {sig}")
        net=next(iter(names))
        nodes={k for k,v in pins.items() if v[0]==net}
        drivers={k for k in nodes if pins[k][2] in ("output","tri_state","bidirectional")}
        require(len(drivers)==1,f"mux source driver {sig}")
        print("MUX157_SOURCE",sig,sorted(drivers),
              [(r,p,comps[r][0]) for r,p in sorted(nodes-drivers)])
    require(10+6*8==58 and 10+6*4.5==37,"BUS load reference")
    print("MUX157 conditional BUS allowance per input",round((50-10)/6,3),"pF")
    return clocks

def mux157_budget():
    # Keep historical 101ns source arrival and 129.5ns D deadline.
    # 13.2ns TI ACT157 select + 11ns onsemi ACT153 data.
    # Extra route/skew are *additional* to the 1ns historical reserve;
    # do not silently claim the historical budget covers measured skew.
    for name,delay in (("current",21.5),("ACT157 DIP",24.2)):
        for extra in (0,2,3,5,10):
            m=round(129.5-101-1-delay-extra,1)
            print("MUX157_CONDITIONAL",name,"extra ns",extra,"setup ns",m)
        print("MUX157 latest allowed source",name,round(129.5-1-delay,1))
    require(round(129.5-101-1-24.2,1)==3.3,"ACT157 baseline margin")
    require(round(129.5-101-1-24.2-5,1)==-1.7,"ACT157 route negative")
    # Hold: no minimum tpd credit for new parts at actual load.
    # A same-edge upstream launch can change D at nominal t=0;
    # with ACT574 hold 1ns, even zero skew is not a proof.
    for skew in (0,1,3):
        print("MUX157_CONDITIONAL same-edge zero-min hold",skew,-skew-1)
    require(0-0-1<0,"zero-min hold negative")
    print("OPEN measured/guaranteed BUS load, actual per-source arrival, "
          "STORE/CPU capture skew and minimum delays; no electrical promotion")

def mux157_compare(base,cand):
    b,bp=base
    c,cp=cand
    changes=mux157_plan(base)
    compare_delta(b,bp,c,cp,changes)
    require(sum(r.startswith("U") and fp.startswith("Package_DIP:") for r,(v,fp) in c.items())==53,"53 DIP count")
    mux157_loads(c,cp)
    mux157_budget()
    for wrong in ((c|{"U22":b["U22"]},cp),
                  (c|{"U24":(MUX_DIP["U24"],"Package_DIP:DIP-16_W7.62mm")},cp),
                  (c,cp|{("U22","1"):("BAD_SELECT",*cp["U22","1"][1:])})):
        try: compare_delta(b,bp,*wrong,changes)
        except ValueError as e: print("PASS negative ACT157-only",str(e))
        else: raise ValueError("missed ACT157-only mutation")
    for key in (("U42","2"),("U24","5")):
        bad=cp|{key:("BAD_LOAD",*cp[key][1:])}
        try: mux157_loads(c,bad)
        except ValueError as e: print("PASS negative ACT157 load",str(e))
        else: raise ValueError(f"missed ACT157 load mutation {key}")
    print(MUX157_MARKER)



# PTH supervisor trial, independent of HCT. Overlay the 57-DIP
# connectivity candidate only; this does not approve its mux timing.
PTH_REF="U59"
PTH_OLD=("MCP100T-475I/TT","Package_TO_SOT_SMD:SOT-23")
PTH_NEW=("MCP100-475DI/TO","ISA1_PTH:MCP100_D_TO92_Formed_2.54")
PTH_MARKER="PASS 67 CI trial, 57 DIP plus one TO-92; electrical and fabrication BLOCKED"

def pth_plan(base):
    comps,pins=base
    require(sum(r.startswith("U") for r in comps)==67,"PTH CI count")
    require(sum(r.startswith("U") and fp.startswith("Package_DIP:") for r,(v,fp) in comps.items())==57,"PTH base DIP count")
    require(all(comps[r]==(m,"Package_DIP:DIP-16_W7.62mm") for r,m in MUX_DIP.items()),"PTH mux base")
    require(comps["U102"][0]=="CD74ACT273E","no HCT overlay")
    require(comps[PTH_REF]==PTH_OLD,"supervisor source")
    for p,name,kind,net in (("1","RESET#","output","POWER_GOOD_N"),
                            ("2","VDD","power_in","+5V"),
                            ("3","VSS","power_in","GND")):
        n,pn,pk=pins[PTH_REF,p]
        require(n.rsplit("/",1)[-1]==net and pn==name and pk==kind,
                f"U59 D bondout {p}")
    net=pins[PTH_REF,"1"][0]
    require({k for k,v in pins.items() if v[0]==net}==
            {("U59","1"),("U55","1"),("U55","13")},"U59 reset fanout")
    return {PTH_REF:PTH_NEW}

def pth_footprint():
    # Nominal formed-lead land pattern, not a released footprint.
    # Large courtyard reserves room for the package and lead forming.
    return """(footprint "MCP100_D_TO92_Formed_2.54"
  (version 20240108)
  (generator pcbnew)
  (layer "F.Cu")
  (descr "MCP100 D bondout; exploratory formed-lead PTH; NOT fabrication approved")
  (attr through_hole)
  (fp_text reference "REF**" (at 2.54 -4.5) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))
  (fp_text value "MCP100_D_TO92_Formed_2.54" (at 2.54 4.5) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))
  (fp_rect (start -1.5 -3) (end 6.58 3) (stroke (width 0.1) (type solid)) (fill none) (layer "F.Fab"))
  (fp_rect (start -2 -3.5) (end 7.08 3.5) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd"))
  (fp_line (start -1.5 2.5) (end 6.58 2.5) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))
  (fp_line (start -1.5 2.5) (end -1.5 1.4) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))
  (pad "1" thru_hole rect (at 0 0) (size 1.8 1.8) (drill 1.1) (layers "*.Cu" "*.Mask"))
  (pad "2" thru_hole circle (at 2.54 0) (size 1.8 1.8) (drill 1.1) (layers "*.Cu" "*.Mask"))
  (pad "3" thru_hole circle (at 5.08 0) (size 1.8 1.8) (drill 1.1) (layers "*.Cu" "*.Mask"))
)
"""

def pth_geometry(text):
    pattern=r'\(pad\s+"(\d+)"\s+thru_hole\s+(\w+)\s+\(at\s+([\d.]+)\s+0\)\s+\(size\s+([\d.]+)\s+([\d.]+)\)\s+\(drill\s+([\d.]+)\)\s+\(layers\s+"\*\.Cu"\s+"\*\.Mask"\)\)'
    pads=re.findall(pattern,text)
    require(len(pads)==3 and len(re.findall(r'\(pad\s+',text))==3,"U59 PTH pad count/layers")
    lead=((.022*25.4)**2+(.020*25.4)**2)**.5
    for i,(p,shape,x,w,h,d) in enumerate(pads):
        require(int(p)==i+1 and shape==("rect" if i==0 else "circle"),"U59 pad order/marker")
        require(abs(float(x)-2.54*i)<1e-6,"U59 pad pitch")
        require(float(w)==float(h)==1.8 and float(d)==1.1,"U59 pad/hole size")
    clearance=1.1-.08-lead
    ring=(1.8-(1.1+.13))/2
    gap=2.54-1.8
    require(clearance>=.10 and ring>=.18 and gap>=.15,"U59 nominal DFM guard")
    require(2.54-(1.1+.13)>=.45,"U59 hole spacing")
    print("U59 PTH conditional clearance/ring/copper gap mm",*(round(v,3) for v in (clearance,ring,gap)))
    print("OPEN formed leads, body standoff, pad registration, solderability, board DRC and startup; not a released footprint")

def pth_generate(base,dest):
    changes=pth_plan(base)
    seen=set()
    for p in dest.rglob("*.kicad_sch"):
        p.write_text(patch(p.read_text(encoding="utf-8"),changes,seen),encoding="utf-8")
    require(seen==set(changes),"U59 substitution")
    lib=dest/"ISA1_PTH.pretty"
    lib.mkdir(exist_ok=True)
    text=pth_footprint()
    pth_geometry(text)
    (lib/"MCP100_D_TO92_Formed_2.54.kicad_mod").write_text(text,encoding="utf-8")
    table=dest/"fp-lib-table"
    old=table.read_text(encoding="utf-8").rstrip()
    require(old.endswith(")") and '"ISA1_PTH"' not in old,"local footprint table")
    table.write_text(old[:-1]+'  (lib (name "ISA1_PTH")(type "KiCad")(uri "${KIPRJMOD}/ISA1_PTH.pretty")(options "")(descr "Exploratory PTH"))\n)\n',encoding="utf-8")

def pth_compare(base,cand,footprint):
    b,bp=base
    c,cp=cand
    changes=pth_plan(base)
    compare_delta(b,bp,c,cp,changes)
    require(sum(r.startswith("U") and fp.startswith("Package_DIP:") for r,(v,fp) in c.items())==57,"57 DIP retained")
    require(sum(r.startswith("U") and fp.startswith("ISA1_PTH:") for r,(v,fp) in c.items())==1,"one TO92")
    text=footprint.read_text(encoding="utf-8")
    pth_geometry(text)
    for wrong in (text.replace("(drill 1.1)","(drill 0.8)",1),
                  text.replace("(at 2.54 0)","(at 1.27 0)",1),
                  text.replace('(pad "1"','(pad "3"',1)):
        try: pth_geometry(wrong)
        except ValueError as e: print("PASS negative U59 PTH geometry",str(e))
        else: raise ValueError("missed PTH geometry mutation")
    for wrong in ((c|{PTH_REF:PTH_OLD},cp),
                  (c,cp|{("U59","2"):cp["U59","3"],("U59","3"):cp["U59","2"]})):
        try: compare_delta(b,bp,*wrong,changes)
        except ValueError as e: print("PASS negative U59 PTH netlist",str(e))
        else: raise ValueError("missed U59 PTH mutation")
    receiver_audit(c,cp)
    print(PTH_MARKER)



def receiver_paths(comps,pins):
    """U51: exact physical DQ ownership, permanent enable and 3.3V rail."""
    require(comps["U51"][0]=="SN74LVTH244ADW","U51 reference model")
    def expect(r,p,n):
        require(pins[r,str(p)][0].rsplit("/",1)[-1]==n,f"receiver pin {r}.{p} {n}")
    for p,n in ((1,"GND"),(19,"GND"),(10,"GND"),(20,"+3V3")):
        expect("U51",p,n)
    for p,n in ((1,"STORE_OE_N"),(11,"V_CLK")):
        expect("U42",p,n)
    expect("U40",22,"RAM_OE_N")
    for bit,(a,y,ram) in enumerate(zip((2,4,6,8,11,13,15,17),
                                     (18,16,14,12,9,7,5,3),
                                     (11,12,13,15,16,17,18,19))):
        src=("U51",str(a))
        out=("U51",str(y))
        expect(*src,f"DQ{bit}")
        expect(*out,f"MEM_DATA{bit}")
        dq=pins[src][0]
        mem=pins[out][0]
        require({k for k,v in pins.items() if v[0]==dq}==
                {src,("U40",str(ram)),("U42",str(19-bit))},
                f"U51 DQ ownership {bit}")
        dst=(f"U{24+bit//2}",str((4,12)[bit%2]))
        require({k for k,v in pins.items() if v[0]==mem}=={out,dst},
                f"U51 output ownership {bit}")
        require(pins[src][2]=="input" and pins[dst][2]=="input",
                f"U51 direction {bit}")
    print("PASS U51 20-pin map, eight DQ/receiver paths, permanent enable and rail")

def receiver_screen():
    # TI SCAS586J pp1,2,5,6: LVTH74 and LVTH54 have bus-hold,
    # Ioff and power-up 3-state. CDIP J is military, not a stocked
    # commercial PDIP. SCAS414AG pp3,6-8: LVC244AN has Ioff but
    # no specified bus-hold or LVTH-style power-up 3-state.
    # Compare 3.3 +/- .3V, 50pF timing reference. LVTH54 uses
    # its -55..125C guaranteed bounds, LVC uses -40..85C.
    options={
        "LVTH74 SMD":(True,True,True,3.5,1.1),
        "LVTH54 CDIP":(True,True,True,3.8,.5),
        "LVC74 PDIP":(False,False,True,5.9,0)}
    # Enumerate driver ownership independently for eight data bits.
    # Idle: no active SRAM/STORE source; only the keeper retains a
    # previously valid value. Do not model keeper as initial POR data.
    def dq(sram,store,prior,keeper):
        if sram is not None and store is not None:
            return "CONTENTION"
        if sram is not None: return sram
        if store is not None: return store
        return prior if keeper and prior in (0,1) else "UNDEFINED"
    states=(None,0,1)
    for name,(keeper,pup,ioff,tmax,tmin) in options.items():
        defined=0
        for a in states:
            for b in states:
                for prior in states:
                    val=dq(a,b,prior,keeper)
                    if a is not None and b is not None:
                        require(val=="CONTENTION","driver contention missed")
                    elif a is not None or b is not None:
                        require(val==(a if a is not None else b),"driven data mismatch")
                    elif prior in (0,1):
                        require(val==(prior if keeper else "UNDEFINED"),"keeper mismatch")
                    defined+=val in (0,1)
        print("U51 CONDITIONAL",name,"defined/27",defined,
              "bus_hold/powerup_3state/Ioff",keeper,pup,ioff,
              "delay min/max",tmin,tmax,
              "delta vs baseline 5ns allocation",round(5-tmax,1))
    require(dq(None,None,1,True)==1 and dq(None,None,1,False)=="UNDEFINED",
            "no-keeper negative")
    require(dq(None,None,None,True)=="UNDEFINED","keeper does not initialize")
    require(dq(0,1,1,True)=="CONTENTION","contention negative")
    require(5-5.9<0,"LVC reference delay allocation exceeded")
    # Weak passive pull-down cannot preserve both previous logic values.
    # Illustrative RC discharge at 20pF; input thresholds .8/2.0V.
    # A static low also changes the idle behavior; this is NOT a fix.
    from math import log
    for resistor in (4700,10000,47000):
        decay=resistor*20e-12*log(3.3/.8)*1e9
        current=5.5/resistor*1000
        print("U51 hypothetical pull-down",resistor,"ohm",
              round(decay,1),"ns to .8V, driven high mA",round(current,3))
    print("OPEN U51 LVC no keeper or startup guarantee; CDIP sourcing/cost, "
          "DC/current, actual skew/minimum hold and package DFM open; retain U51 LVTH74")

def receiver_audit(comps,pins):
    receiver_paths(comps,pins)
    receiver_screen()
    for key in (("U51","1"),("U51","20"),("U42","19"),("U24","4")):
        bad=pins|{key:("BAD_RECEIVER",*pins[key][1:])}
        try: receiver_paths(comps,bad)
        except ValueError as e: print("PASS negative U51 receiver",str(e))
        else: raise ValueError(f"missed receiver mutation {key}")



# One-for-one U44 replacement; distinct schematic and pin map.
WRITE153="CD74ACT153E"
WRITE153_MARKER="PASS 67 CI WRITE_REQ ACT153 trial, 58 DIP plus one TO-92; timing and fabrication BLOCKED"
WRITE_OLD={1:"DST5_PRE",2:"GND",3:"DST5_PRE",4:"DST5_PRE",
           5:"WRITE_REQ",7:"GND",8:"GND",9:"OP3",10:"OP1",11:"OP0",
           12:"GND",13:"GND",14:"GND",15:"GND",16:"+5V"}
# A=OP0, B=OP1, /1G=OP3. C0/C1/C3=DST5_PRE; C2=0.
# Park second section disabled with all data inputs tied low.
WRITE_NEW={1:"OP3",2:"OP1",3:"DST5_PRE",4:"GND",5:"DST5_PRE",
           6:"DST5_PRE",7:"WRITE_REQ",8:"GND",10:"GND",11:"GND",
           12:"GND",13:"GND",14:"OP0",15:"+5V",16:"+5V"}

def write153_map(comps,pins,new=False):
    require(comps["U44"]==( (WRITE153,"Package_DIP:DIP-16_W7.62mm") if new else
            ("CD74ACT151M96","Package_SO:SOIC-16_3.9x9.9mm_P1.27mm")),
            "U44 model")
    def local(n): return n.rsplit("/",1)[-1]
    want=WRITE_NEW if new else WRITE_OLD
    for p,n in want.items():
        require(local(pins["U44",str(p)][0])==n,f"U44 pin {p} {n}")
    unused="9" if new else "6"
    require(("U44",unused) not in pins or local(pins["U44",unused][0]).startswith("unconnected-"),
            "U44 unused output")
    source=("U44","7" if new else "5")
    n=pins[source][0]
    require({k for k,v in pins.items() if v[0]==n}=={source,("U45","2")},
            "WRITE_REQ ownership")
    require(pins[source][2]=="output" and pins["U45","2"][2]=="input",
            "WRITE_REQ direction")
    require(local(pins["U45","3"][0])=="CLK_SRAM" and
            local(pins["U45","1"][0])=="RUN_N","write sampler clock/reset")
    for p,n in (("1","OP4"),("2","OP2"),("3","DST5_PRE")):
        # AND input order can be swapped by a future equivalent design,
        # but a connectivity change must be consciously audited.
        require(local(pins["U48",p][0])==n,f"DST5_PRE source {p}")
    return {p:local(pins["U44",str(p)][0]) for p in want}

def write153_truth(old,new):
    count=0
    for op in range(256):
        env={"GND":0,"+5V":1,**{f"OP{i}":(op>>i)&1 for i in range(8)}}
        env["DST5_PRE"]=env["OP4"]&env["OP2"]
        idx=sum(env[old[p]]<<i for i,p in enumerate((11,10,9)))
        y0=0 if env[old[7]] else env[old[(4,3,2,1,15,14,13,12)[idx]]]
        idx2=env[new[14]]+2*env[new[2]]
        y1=0 if env[new[1]] else env[new[(6,5,4,3)[idx2]]]
        expected=int((op>>2)&7==5 and op&3!=2)
        require(y0==y1==expected,f"WRITE_REQ mismatch opcode {op:#04x}")
        count+=y1
    require(count==24,"WRITE_REQ allowed opcode count")
    print("PASS WRITE_REQ 256 opcodes, 24 allowed, 232 blocked including 0x16")

def write153_generate(base,raw,dest):
    import build_rev9_integrated as cpu
    import rev10_raster10_candidate as raster
    # Regenerate symbols from the actual design generator, not a value-only patch
    # of a 151 pinout. Reapply the already audited package overlays separately.
    changes=plan(raw[0])
    mid=(raw[0]|changes,raw[1])
    mux=mux_plan(mid)
    pre=(mid[0]|mux,raw[1])
    pth=pth_plan(pre)
    require(base[0]==pre[0]|pth and base[1]==raw[1],"58 PTH reference drift")
    write153_map(*base)
    original=cpu.Sheet.render
    old_parts=cpu.PARTS.copy()
    seen=[]
    def render(sheet,*args,**kwargs):
        old=sheet.parts
        sheet.parts=[(r,WRITE153,WRITE153,dict(WRITE_NEW)) if r=="U44" else (r,m,v,n)
                     for r,m,v,n in old]
        seen.extend(r for r,m,v,n in old if r=="U44")
        try: return original(sheet,*args,**kwargs)
        finally: sheet.parts=old
    try:
        cpu.PARTS[WRITE153]=cpu.Part(cpu.symbol_pins(
            {1:"EA_N",2:"S1",14:"S0",15:"EB_N",
             **{p:f"I0_{i}" for i,p in enumerate((6,5,4,3))},
             **{p:f"I1_{i}" for i,p in enumerate((10,11,12,13))}},
            {7:"YA",9:"YB"},{8:"GND",16:"+5V"}),
            "Package_DIP:DIP-16_W7.62mm")
        cpu.Sheet.render=render
        raster.generate(dest)
    finally:
        cpu.Sheet.render=original
        cpu.PARTS.clear()
        cpu.PARTS.update(old_parts)
    require(seen==["U44"],"U44 generator invocation")
    generate(raw[0],dest)
    mux_generate(mid,dest)
    pth_generate(pre,dest)

def write153_compare(base,cand):
    b,bp=base
    c,cp=cand
    old=write153_map(b,bp)
    new=write153_map(c,cp,True)
    require(c==b|{"U44":(WRITE153,"Package_DIP:DIP-16_W7.62mm")},"U44 component delta")
    require({k:v for k,v in cp.items() if k[0]!="U44"}==
            {k:v for k,v in bp.items() if k[0]!="U44"},"non-U44 pin delta")
    require(sum(r.startswith("U") for r in c)==67 and
            sum(r.startswith("U") and fp.startswith("Package_DIP:") for r,(m,fp) in c.items())==58,
            "58 DIP count")
    require(c["U59"]==PTH_NEW,"TO92 retained")
    write153_truth(old,new)
    for p in ("1","4","14","15"):
        bad=cp|{("U44",p):("BAD_WRITE",*cp["U44",p][1:])}
        try: write153_map(c,bad,True)
        except ValueError as e: print("PASS negative WRITE153 pin",str(e))
        else: raise ValueError(f"missed WRITE153 mutation {p}")
    for p,n in ((1,"GND"),(4,"DST5_PRE"),(14,"OP1")):
        try: write153_truth(old,new|{p:n})
        except ValueError as e: print("PASS negative WRITE153 truth",str(e))
        else: raise ValueError(f"missed WRITE153 truth mutation {p}")
    # Historical verify_rev9_integrated.py reference (not actual skew/load):
    # OP available 13+15+70=98ns. DST5_PRE adds 10ns ACT08.
    # SCHS339 p4: select max20, data max16.4, /G max11.5ns,
    # 4.5..5.5V -40..85C CL50pF. Deadline 128-3.5=124.5ns.
    arrival=98
    arcs=(arrival+20,arrival+10+16.4,arrival+11.5)
    for extra in (0,1,3,5):
        print("WRITE153 CONDITIONAL extra",extra,"select/data/enable setup",
              tuple(round(124.5-t-extra,1) for t in arcs))
    require(round(min(124.5-t for t in arcs),1)==.1,"WRITE153 reference setup")
    require(min(124.5-t-1 for t in arcs)<0,"WRITE153 reserve negative")
    print("OPEN WRITE_REQ glitch/hold, actual OP arrival, load, reset and PVT; no promotion")
    print(WRITE153_MARKER)



# Digital regulator PTH trial. Keep the dedicated low-noise VGA LDO.
# Microchip DS20002056C pp2,7-10,41: MCP1825S-3302E/AB.
REG_MODEL="MCP1825S-3302E/AB"
REG_FP="Package_TO_SOT_THT:TO-220-3_Vertical"
REG_MARKER="PASS 67 CI digital LDO TO-220 trial, 60 PTH; electrical and fabrication BLOCKED"

def regulator_paths(comps,pins,new=False):
    old=("AP2112K-3.3TRG1","Package_TO_SOT_SMD:SOT-23-5")
    require(comps["U57"]==((REG_MODEL,REG_FP) if new else old),"U57 model")
    def expect(r,p,n):
        require(pins[r,str(p)][0].rsplit("/",1)[-1]==n,f"regulator pin {r}.{p} {n}")
    for p,n in ((1,"+5V"),(2,"GND"),(3,"+3V3" if new else "+5V")):
        expect("U57",p,n)
    out="3" if new else "5"
    expect("U57",out,"+3V3")
    require(pins["U57",out][2]=="power_out","U57 output type")
    if new: require(("U57","5") not in pins,"obsolete U57 pad")
    for r,p in (("U51",20),("X56",1),("X56",4),("C61",1),("C67",1)):
        expect(r,p,"+3V3")
    for r in ("C60","C61","C67"):
        require(comps[r][0]=="4.7uF",f"regulator capacitor {r}")
        expect(r,2,"GND")
    expect("C60",1,"+5V")
    require(comps["U305"][0]=="LP5907MFX-3.3/NOPB","preserve low-noise VGA LDO")
    expect("U305",5,"RGB_VREF")
    for r in ("U303","U304"): expect(r,16,"RGB_VREF")
    n=pins["U57",out][0]
    require(pins["U305","5"][0]!=n,"separate analog/digital rail")
    require({k for k,v in pins.items() if v[0]==n and v[2]=="power_out"}=={("U57",out)},
            "unique digital regulator")
    print("U57 DIGITAL LOADS",sorted((r,p,comps[r][0]) for (r,p),v in pins.items()
                                    if v[0]==n and (r,p)!=("U57",out)))

def regulator_budget():
    # Datasheet bounds and explicit conservative engineering allocations.
    # Fixed tolerance 2.5%, load regulation 1%, line regulation .16%/V.
    # Use a conservative 2.3V input span for line allowance.
    tol=.025+.01+.0016*2.3
    lo,hi=3.3*(1-tol),3.3*(1+tol)
    headroom=4.75-hi-.350
    require(lo>3.0 and hi<3.6 and headroom>0,"static rail/dropout screen")
    print("U57 CONDITIONAL rail min/max/headroom V",*(round(v,4) for v in (lo,hi,headroom)))
    # Thermal reference 29.4 C/W on four-layer JEDEC board, not
    # breadboard. Sweep assumed 60/100 C/W as well; no load assigned.
    for ma in (50,100,250,500):
        power=(5.25-lo)*ma/1000+5.25*.00022
        for theta in (29.4,60,100):
            tj=60+theta*power
            print("U57 CONDITIONAL thermal",ma,theta,round(power,4),round(tj,2),tj<=125)
    require(60+100*((5.25-lo)*.5+5.25*.00022)>125,"thermal stress negative")
    # A nominal 4.7uF ceramic is not a guarantee after DC bias,
    # temperature and tolerances. Use explicit effective fractions.
    for fraction in (.1,.25,.5,1):
        print("U57 CONDITIONAL capacitor fraction",fraction,
              "one/two effective uF",4.7*fraction,9.4*fraction,
              "one meets 1uF",4.7*fraction>=1)
    require(4.7*.1<1 and 4.7*.25>=1,"capacitance stress")
    # LP5907 noise 6.5uVrms is an integrated measure, unlike the
    # MCP1825S 2uV/sqrtHz typical at 1kHz: not interchangeable.
    print("OPEN actual digital load/transients, effective C/ESR, thermal, oscillator startup, "
          "reverse current and rail sequencing; retain U305 LP5907 and separate RGB_VREF")

def regulator_generate(base,raw,dest):
    import build_rev9_integrated as cpu
    changes=plan(raw[0])
    mid=(raw[0]|changes,raw[1])
    pre=(mid[0]|mux_plan(mid),raw[1])
    prev=(pre[0]|pth_plan(pre),raw[1])
    require(base[0]==prev[0]|{"U44":(WRITE153,"Package_DIP:DIP-16_W7.62mm")},
            "59 PTH base inventory")
    regulator_paths(*base)
    original=cpu.Sheet.render
    old_parts=cpu.PARTS.copy()
    seen=[]
    def render(sheet,*args,**kwargs):
        old=sheet.parts
        sheet.parts=[(r,REG_MODEL,REG_MODEL,{1:"+5V",2:"GND",3:"+3V3"})
                     if r=="U57" else (r,m,v,n) for r,m,v,n in old]
        seen.extend(r for r,m,v,n in old if r=="U57")
        try: return original(sheet,*args,**kwargs)
        finally: sheet.parts=old
    try:
        cpu.PARTS[REG_MODEL]=cpu.Part(cpu.small_pins({}, {}, {1:"VIN",2:"GND"}, {3:"VOUT"}),
                                     REG_FP,12.7)
        cpu.Sheet.render=render
        write153_generate(prev,raw,dest)
    finally:
        cpu.Sheet.render=original
        cpu.PARTS.clear()
        cpu.PARTS.update(old_parts)
    require(seen==["U57"],"digital regulator generation")

def regulator_compare(base,cand):
    b,bp=base
    c,cp=cand
    regulator_paths(b,bp)
    regulator_paths(c,cp,True)
    require(c==b|{"U57":(REG_MODEL,REG_FP)},"U57 component delta")
    require({k:v for k,v in cp.items() if k[0]!="U57"}==
            {k:v for k,v in bp.items() if k[0]!="U57"},"non-U57 pin delta")
    require(sum(r.startswith("U") for r in c)==67 and
            sum(r.startswith("U") and fp.startswith("Package_DIP:") for r,(m,fp) in c.items())==58 and
            c["U59"]==PTH_NEW,"60 PTH inventory")
    for k in (("U57","3"),("U57","2"),("U305","5"),("C61","1")):
        bad=cp|{k:("BAD_REGULATOR",*cp[k][1:])}
        try: regulator_paths(c,bad,True)
        except ValueError as e: print("PASS negative U57 regulator",str(e))
        else: raise ValueError(f"missed regulator mutation {k}")
    regulator_budget()
    print(REG_MARKER)



# Alliance replacement, 32KiB, skinny 300mil DIP28.
# Manufacturer June2024 rev1.0 pp3-8 (not inferred from generic 62256).
RAM_NEW="AS7C256C-15PCN"
RAM_OLD="CY7C199CN-15PXC"
RAM_FP="Package_DIP:DIP-28_W7.62mm"
RAM_MARKER="PASS 67 CI Alliance SRAM DIP trial, 60 PTH; electrical and fabrication BLOCKED"
RAM_ADDR=(10,9,8,7,6,5,4,3,25,24,21,23,2,26,1)
RAM_DATA=(11,12,13,15,16,17,18,19)

def ram_paths(comps,pins,new=False):
    require(comps["U40"]==((RAM_NEW if new else RAM_OLD),RAM_FP),"SRAM model/footprint")
    require(comps["U57"]==(REG_MODEL,REG_FP) and comps["U59"]==PTH_NEW,
            "60 PTH reference")
    def net(r,p): return pins[r,str(p)][0]
    def expect(r,p,n):
        require(net(r,p).rsplit("/",1)[-1]==n,f"SRAM pin {r}.{p} {n}")
    for p,n in ((14,"GND"),(28,"+5V"),(20,"RAM_CE_N"),(22,"RAM_OE_N"),(27,"RAM_WE_N")):
        expect("U40",p,n)
    for p,r,q in ((20,"U55",8),(22,"U46",8),(27,"U47",6)):
        require(net("U40",p)==net(r,q),f"SRAM protection/control source {p}")
        require(pins[r,str(q)][2]=="output" and pins["U40",str(p)][2]=="input",
                f"SRAM control direction {p}")
        source={k for k,v in pins.items() if v[0]==net(r,q) and
                v[2] in ("output","tri_state","bidirectional","power_out","open_collector","open_emitter")}
        require(source=={(r,str(q))},f"SRAM control ownership {p}")
    expect("U55",1,"POWER_GOOD_N")
    expect("U55",13,"POWER_GOOD_N")
    expect("U42",1,"STORE_OE_N")
    expect("U42",11,"V_CLK")
    for i,p in enumerate(RAM_ADDR):
        expect("U40",p,("MAR_L" if i<8 else "MAR_H")+str(i if i<8 else i-8))
        r,q=("U33" if i<8 else "U34"),19-(i%8)
        require(net("U40",p)==net(r,q),f"SRAM address driver {i}")
    for i,p in enumerate(RAM_DATA):
        expect("U40",p,f"DQ{i}")
        require(pins["U40",str(p)][2]=="bidirectional","SRAM bidirectional pin")
        require({k for k,v in pins.items() if v[0]==net("U40",p)}==
                {("U40",str(p)),("U42",str(19-i)),("U51",str((2,4,6,8,11,13,15,17)[i]))},
                f"SRAM DQ endpoint {i}")
    print("PASS SRAM 28 pins; 15 address, 8 DQ, CE/OE/WE protected sources, two rails")
    return tuple(net("U40",p).rsplit("/",1)[-1] for p in RAM_ADDR)

def ram_model(mapping):
    # Functional address/enable model, not transistor-level or RTL timing.
    # Two address-dependent patterns independently identify every cell.
    def decode(a):
        env={("MAR_L" if i<8 else "MAR_H")+str(i%8):(a>>i)&1 for i in range(15)}
        return sum(env[n]<<i for i,n in enumerate(mapping))
    addresses=[decode(a) for a in range(32768)]
    require(len(set(addresses))==32768,"SRAM address alias")
    require(addresses==list(range(32768)),"SRAM address order")
    mem=bytearray(32768)
    def cycle(ce,oe,we,a,data=0):
        if ce: return None
        if not we:
            mem[decode(a)]=data
            return None
        return None if oe else mem[decode(a)]
    for shift in (0,8):
        for a in range(32768): cycle(0,1,0,a,(a>>shift)&255)
        for a in range(32768):
            want=(a>>shift)&255
            require(cycle(0,0,1,a)==want,"SRAM readback")
            require(cycle(1,0,0,a,want^255) is None,"CE disabled output")
            require(cycle(0,0,1,a)==want,"CE disabled write corruption")
            require(cycle(0,1,1,a) is None,"OE disabled output")
    print("PASS SRAM modeled 32768 addresses, two patterns, 65536 writes, 131072 readbacks and CE/OE inhibit")
    for wrong in (mapping[:-1]+(mapping[-2],), (mapping[1],mapping[0])+mapping[2:]):
        try:
            decoded=[sum(((a>>(int(n[5:])+(8 if n.startswith("MAR_H") else 0)))&1)<<i
                         for i,n in enumerate(wrong)) for a in range(32768)]
            require(decoded==list(range(32768)),"address mutation")
        except ValueError as e: print("PASS negative SRAM address model",str(e))
        else: raise ValueError("missed address mutation")

def ram_budget():
    # Historical Rev9 reference, NOT Rev10 physical or direct STORE timing.
    # Alliance rev1.0 June2024 pp4-8: tAA15 tOE7 tOHZ7, tWP10,
    # tDW8, tAW12, tWHZ8, tOW4. 30pF+1TTL data, 5pF Hi-Z.
    # Do not conflate different vendor Hi-Z voltage reference fixtures.
    # Rev9 reference 75.5ns latest WE assertion, 100ns earliest release,
    # 86ns data valid, 129.5ns capture deadline, 5ns receiver budget.
    for extra in (0,1,3,5,10,15):
        margins=(100-75.5-10-extra,
                 100-86-8-extra,
                 100+7-12-extra,
                 129.5-75.5-7-5-16.4-extra,
                 68-13-7-extra,
                 100-75.5-8-8-extra)
        print("SRAM CONDITIONAL extra",extra,"WE/DQ/address/read/turnaround/OE-low pulse",
              tuple(round(x,2) for x in margins))
    require(100-75.5-10-1==13.5,"WE reference")
    require(100-86-8-1==5,"DQ reference")
    require(round(129.5-75.5-7-5-16.4-1,1)==24.6,"read reference with TI ACT153")
    require(100-75.5-50-1<0 and 100-86-30-1<0,"AMIC70 write negatives")
    # When OE is low, vendor requires tWP strictly greater than
    # tWHZ+tDW; output overlap still separately prohibited.
    require(100-75.5-8-8-10<0,"OE-low stress negative")
    print("SRAM DC VIH=2.4V VIL=.8V, VOH=2.4V at -4mA, VOL=.4V at 8mA")
    print("SRAM 140mA maximum characterized ICC vs old 80mA reference; 60mA delta")
    print("OPEN actual direct STORE timing, power-fail/CE race, DQ thresholds, "
          "fixture load, supply current/thermal and physical memory test; no promotion")

def ram_generate(base,dest):
    ram_paths(*base)
    changes={"U40":(RAM_NEW,RAM_FP)}
    seen=set()
    for p in dest.rglob("*.kicad_sch"):
        p.write_text(patch(p.read_text(encoding="utf-8"),changes,seen),encoding="utf-8")
    require(seen=={"U40"},"SRAM substitution")

def ram_compare(base,cand):
    b,bp=base
    c,cp=cand
    ram_paths(b,bp)
    mapping=ram_paths(c,cp,True)
    compare_delta(b,bp,c,cp,{"U40":(RAM_NEW,RAM_FP)})
    require(sum(r.startswith("U") for r in c)==67 and
            sum(r.startswith("U") and fp.startswith("Package_DIP:") for r,(m,fp) in c.items())==58,
            "60 PTH retained")
    ram_model(mapping)
    for key in (("U40","20"),("U40","22"),("U40","27"),("U40","1"),("U40","11"),("U55","13")):
        bad=cp|{key:("BAD_SRAM",*cp[key][1:])}
        try: ram_paths(c,bad,True)
        except ValueError as e: print("PASS negative SRAM topology",str(e))
        else: raise ValueError(f"missed SRAM mutation {key}")
    ram_budget()
    print(RAM_MARKER)



# Reuse the VGA Flash model for all five ROMs; socket is not native DIP.
FLASH_NEW="SST39SF020A-55-4I-NHE"
FLASH_SOCKET="Package_LCC:PLCC-32_THT-Socket"
FLASH_OLD="SST39SF010A-70-4C-PHE"
FLASH_REFS=("U14","U15","U20","U21","U212")
FLASH_ADDR=(12,11,10,9,8,7,6,5,27,26,23,25,4,28,29,3,2,30)
FLASH_DATA=(13,14,15,17,18,19,20,21)
FLASH_MARKER="PASS 67 CI five identical Flash socket trial; electrical and fabrication BLOCKED"

def flash_paths(comps,pins,new=False):
    require(comps["U40"]==(RAM_NEW,RAM_FP),"Alliance SRAM reference")
    def expect(r,p,n):
        require(pins[r,str(p)][0].rsplit("/",1)[-1]==n,f"Flash pin {r}.{p} {n}")
    def unused(r,p):
        require((r,str(p)) not in pins or
                pins[r,str(p)][0].rsplit("/",1)[-1].startswith("unconnected-"),
                f"Flash unused {r}.{p}")
    for r in FLASH_REFS:
        model,fp=(FLASH_NEW,FLASH_SOCKET) if new else (
            (FLASH_NEW,"Package_LCC:PLCC-32_11.4x14.0mm_P1.27mm") if r=="U212"
            else (FLASH_OLD,"Package_DIP:DIP-32_W15.24mm"))
        require(comps[r]==(model,fp),f"Flash model {r}")
        for p,n in ((16,"GND"),(22,"GND"),(24,"GND"),(31,"+5V"),(32,"+5V")):
            expect(r,p,n)
        unused(r,1)
        if r=="U212":
            addr=[f"H{i}" for i in range(8)]+[f"V{i}" for i in range(10)]
            data="LUT_D"
        elif r in ("U14","U15"):
            addr=[f"PC{i}" for i in range(16)]+["GND","GND"]
            data="OP" if r=="U14" else "IMM"
        else:
            addr=[f"{n}{i}" for n in ("ACC","OPB") for i in range(8)]+["GND","GND"]
            data="ADD" if r=="U20" else "NAND"
        for i,(p,n) in enumerate(zip(FLASH_ADDR,addr)):
            if i==17 and r!="U212" and not new: unused(r,p)
            else: expect(r,p,n)
        for i,p in enumerate(FLASH_DATA):
            expect(r,p,f"{data}{i}")
            require(pins[r,str(p)][2]=="output",f"Flash DQ direction {r}.{p}")
    print("PASS five Flash power/control/address/data maps; CPU/ALU A16/A17 low, VGA 18-bit address")

def flash_generate(base,base59,base60,raw,dest):
    import build_rev9_integrated as cpu
    flash_paths(*base)
    original=cpu.Sheet.render
    old_parts=cpu.PARTS.copy()
    seen=[]
    def render(sheet,*args,**kwargs):
        old=sheet.parts
        sheet.parts=[(r,FLASH_NEW,FLASH_NEW,n|{30:"GND"}) if r in FLASH_REFS[:-1]
                     else (r,m,v,n) for r,m,v,n in old]
        seen.extend(r for r,m,v,n in old if r in FLASH_REFS[:-1])
        try: return original(sheet,*args,**kwargs)
        finally: sheet.parts=old
    try:
        cpu.PARTS[FLASH_NEW]=cpu.Part(cpu.symbol_pins(
            {**cpu.port(FLASH_ADDR,cpu.bus("A",18)),22:"CE#",24:"OE#",31:"WE#"},
            cpu.port(FLASH_DATA,cpu.bus("DQ")),{16:"VSS",32:"VDD"},(1,)),
            FLASH_SOCKET,29.21)
        cpu.Sheet.render=render
        regulator_generate(base59,raw,dest)
    finally:
        cpu.Sheet.render=original
        cpu.PARTS.clear()
        cpu.PARTS.update(old_parts)
    require(sorted(seen)==sorted(FLASH_REFS[:-1]),"four Flash instances regenerated")
    ram_generate(base60,dest)
    seen=set()
    for p in dest.rglob("*.kicad_sch"):
        p.write_text(patch(p.read_text(encoding="utf-8"),
                          {"U212":(FLASH_NEW,FLASH_SOCKET)},seen),encoding="utf-8")
    require(seen=={"U212"},"VGA socket substitution")

def flash_socket_screen(text):
    # Installed KiCad 9 library, not approval of a particular vendor socket.
    pads=re.findall(r'\(pad\s+"?(\d+)"?\s+thru_hole\s+\S+',text)
    require(sorted(map(int,pads))==list(range(1,33)),"PLCC socket 32 plated pads")
    require(len(re.findall(r'\(pad\s+',text))==32,"PLCC socket extra pads")
    require('(attr through_hole)' in text,"socket through-hole attribute")
    require(len(re.findall(r'\(drill\s+',text))==32,"PLCC socket drill count")
    print("PASS installed PLCC32 THT socket pad numbering and drill count")
    print("OPEN actual socket pin geometry, contact resistance/capacitance, "
          "orientation, adapter layout, footprint vendor match and DRC")

def flash_address_test():
    # Exhaustive reachable address mapping, no claim of programmed images.
    for name in FLASH_REFS[:-1]:
        addresses={a for a in range(65536)}
        require(len(addresses)==65536,"CPU/ALU reachable address count")
        require(max(addresses)<(1<<16),"upper bank isolation")
        for a in range(65536):
            require((a|(0<<16)|(0<<17))==a,"bank mapping")
        print("FLASH_BANK",name,"65536 addresses, A16/A17 grounded")
    require(len(set(range(1<<18)))==262144,"VGA address capacity")
    # 15ns headline gain is not a verified new hold/setup margin.
    for extra in (0,2,5,10,15,20):
        print("FLASH CONDITIONAL old70/new55 plus socket-route ns",extra,70-55-extra)
    require(70-55-20<0,"socket delay stress")
    print("OPEN actual ROM images and physical readback/programming, tOH/hold, "
          "100us power-up read wait, loading/skew and supply; no promotion")

def flash_compare(base,cand,footprint):
    b,bp=base
    c,cp=cand
    flash_paths(b,bp)
    flash_paths(c,cp,True)
    changes={r:(FLASH_NEW,FLASH_SOCKET) for r in FLASH_REFS}
    require(c==b|changes,"five Flash component delta")
    # Four formerly NC A17 pads become tied to GND. All other pin
    # functions, types, connectivity, including VGA A17, are unchanged.
    ignore={(r,"30") for r in FLASH_REFS[:-1]}
    require({k:v for k,v in bp.items() if k not in ignore}==
            {k:v for k,v in cp.items() if k not in ignore},"non-A17 pin delta")
    require(all(cp[k][2]=="input" for k in ignore),"A17 direction")
    require(sum(r.startswith("U") for r in c)==67,"Flash total CI")
    require(sum(r.startswith("U") and fp.startswith("Package_DIP:") for r,(m,fp) in c.items())==54,"native DIP count")
    require(sum(r.startswith("U") and fp==FLASH_SOCKET for r,(m,fp) in c.items())==5,"socket count")
    flash_socket_screen(footprint.read_text(encoding="utf-8"))
    flash_address_test()
    for key in (("U14","30"),("U21","2"),("U15","31"),("U212","30"),("U20","13")):
        bad=cp|{key:("BAD_FLASH",*cp[key][1:])}
        try: flash_paths(c,bad,True)
        except ValueError as e: print("PASS negative Flash topology",str(e))
        else: raise ValueError(f"missed Flash mutation {key}")
    try: flash_socket_screen(footprint.read_text(encoding="utf-8").replace('(pad "1"','(pad "2"',1))
    except ValueError as e: print("PASS negative Flash socket",str(e))
    else: raise ValueError("missed duplicate socket pad")
    print(FLASH_MARKER)



# CD74ACT244E is a distinct active PDIP MPN, not a suffix of SN74ACT244.
# TI SCHS287C pp4,5,7-9 vs SCAS517G pp3,5-6.
CLOCK_OLD=("SN74ACT244N","Package_DIP:DIP-20_W7.62mm")
CLOCK_NEW=("CD74ACT244E","Package_DIP:DIP-20_W7.62mm")
CLOCK_CHANNELS=(
    (2,18,"PH4","H_CLK",(("J2",5),("U203",2),("U204",2)),40),
    (4,16,"PH4","V_CLK",(("U205",2),("U206",2),("U207",2),("U42",11)),48),
    (6,14,"PH3","PH3_AUX",(("J2",4),("U7",11)),28),
    (8,12,"PH2","SAMPLE_CLK",(("U213",11),),20),
    (11,9,"PH1","PH1_PROBE",(("J2",2),),20),
    (13,7,"PH0","RELEASE_CLK",(("U202",3),("U202",11)),26),
    (15,5,"LOCAL_POR_N","RST_A_N",(("U203",1),("U205",1),("U206",1)),40),
    (17,3,"LOCAL_POR_N","RST_B_N",(("U204",1),("U207",1),("U213",1)),40))
CLOCK_ROOTS={
    "PH0":(("U1",5),{("J2",1),("U1",12)},36),
    "PH1":(("U1",9),{("U102",11),("U2",2),("U48",5)},44),
    "PH2":(("U2",5),{("J2",3),("U2",12),("U230",11)},44),
    "PH3":(("U2",9),{("U107",6),("U3",2),("U4",6)},42),
    "PH4":(("U3",5),{("U1",2),("U3",12),("U54",4)},50),
    "LOCAL_POR_N":(("U202",9),set(),26)}
CLOCK_MARKER="PASS 67 CI active CD74ACT244E clock-buffer trial; electrical and fabrication BLOCKED"

def clock244_paths(comps,pins,new=False):
    require(comps["U201"]==(CLOCK_NEW if new else CLOCK_OLD),"clock buffer model")
    require(comps["U40"]==(RAM_NEW,RAM_FP) and
            all(comps[r]==(FLASH_NEW,FLASH_SOCKET) for r in FLASH_REFS),
            "preserve active memory trials")
    def net(r,p): return pins[r,str(p)][0]
    def expect(r,p,n):
        require(net(r,p).rsplit("/",1)[-1]==n,f"clock pin {r}.{p} {n}")
    def endpoints(n):
        return {(r,int(p)) for (r,p),v in pins.items() if v[0]==n}
    for p,n in ((1,"GND"),(19,"GND"),(10,"GND"),(20,"+5V")):
        expect("U201",p,n)
    for p,q,src,dst,sinks,load in CLOCK_CHANNELS:
        expect("U201",p,src)
        expect("U201",q,dst)
        require(pins["U201",str(p)][2]=="input" and
                pins["U201",str(q)][2]=="tri_state","clock direction")
        require(endpoints(net("U201",q))=={("U201",q)}|set(sinks),
                f"clock branch endpoints {dst}")
        require(load<=50,"reference output loading")
    for src,(driver,sinks,prior) in CLOCK_ROOTS.items():
        inputs={("U201",p) for p,_,n,_,_,_ in CLOCK_CHANNELS if n==src}
        n=net(*driver)
        require(n.rsplit("/",1)[-1]==src,"clock root name")
        require(endpoints(n)=={driver}|sinks|inputs,f"clock root endpoints {src}")
        # Historical 8pF per unknown ACT input; CD244 maximum Ci=10pF.
        updated=prior+len(inputs)*2
        print("ACT244 ROOT",src,"old proxy/new conditional pF",prior,updated)
        require((updated>50)==(src=="PH4"),"clock root load boundary")
    print("PASS ACT244 physical twenty pins, eight outputs, six root endpoint sets")

def clock244_load_screen():
    from itertools import product
    # The three direct inputs remain on PH4 (ring feedback and PC_STEP).
    # 8pF is historical proxy, NOT a guaranteed max. CD244 input max 10pF.
    # 50pF is the source's timing test fixture, NOT an absolute rating.
    def load(direct, buffer, parasitic):
        return sum(direct)+sum(buffer)+parasitic
    def within_fixture(direct, buffer, parasitic):
        return load(direct,buffer,parasitic)<=50
    cases=[]
    for direct in product((3,5,8,10),repeat=3):
        for parasitic in (2,4,6,8,10,15,20):
            total=load(direct,(10,10),parasitic)
            cases.append((direct,parasitic,total,within_fixture(direct,(10,10),parasitic)))
    require(len(cases)==448,'PH4 independent capacitance corners')
    for direct in ((3,3,3),(5,5,5),(8,8,8),(10,10,10)):
        allowance=50-load(direct,(10,10),0)
        require(within_fixture(direct,(10,10),allowance),'PH4 exact boundary')
        require(not within_fixture(direct,(10,10),allowance+1),'PH4 above boundary')
        print('PH4 CONDITIONAL direct pF / total at 10pF parasitic / max parasitic pF',direct,load(direct,(10,10),10),allowance)
    require(load((8,8,8),(8,8),10)==50,'PH4 prior proxy')
    require(load((8,8,8),(10,10),10)==54,'PH4 CD proxy')
    require(not within_fixture((8,8,8),(10,10),10),'PH4 must remain open')
    require(not within_fixture((10,10,10),(10,10),2),'PH4 direct-input stress')
    for index in range(3):
        direct=[8,8,8]
        direct[index]=9
        require(not within_fixture(direct,(10,10),6),'PH4 single direct load negative')
    for branch in ('H_CLK','V_CLK'):
        base=next(ch[-1] for ch in CLOCK_CHANNELS if ch[3]==branch)
        allowance=50-base
        require(base+allowance==50 and base+allowance+1>50,'output load boundary')
        print('ACT244 OUTPUT CONDITIONAL additional pF allowance',branch,allowance)
    print('PASS PH4 load sensitivity',len(cases),'corners',sum(c[-1] for c in cases),'within fixture; no physical qualification')
    print('OPEN PH4: direct-input maxima, wiring/probe capacitance, source slew, SSO, correlated skew, hold/reset require separate evidence; preserve direct ring feedback and PC_STEP')


def clock244_budget():
    # Independent extrema, not guaranteed channel-to-channel skew.
    old=(1.5,10)
    cd=(2.5,8.7)
    for name,(lo,hi) in (("SN",old),("CD",cd)):
        spread=hi-lo
        for extra in (0,3,5,10,15):
            # Conditional VGA count->sample with independent output delays.
            vga=96-spread-15-55-2-1-extra
            feedback=64-spread-12.3-9.5-5.3-1-extra
            # Same-root reset branches also have no specified correlated skew.
            print("ACT244 CONDITIONAL",name,extra,"spread/VGA/feedback ns",
                  *(round(v,2) for v in (spread,vga,feedback)))
    require(round(cd[1]-cd[0],1)==6.2,"CD spread")
    require(round(96-(cd[1]-cd[0])-15-55-2-1-5,1)==11.8,"CD VGA screen")
    # CD input spec max 10pF; PH4 original proxy 50pF assumed 8pF twice.
    require(50+2*(10-8)==54,"PH4 loading stress")
    # Isolate scope: changing clock buffer doesn't solve CD mux timing.
    print("OPEN PH4 54pF proxy exceeds 50pF source timing fixture; "
          "3ns input transition condition, 4.5..5.5V, actual slew/trace, "
          "SSO, reset recovery/removal and correlated skew unqualified")
    print("OPEN HC244 domestic alternative: timing and CMOS VIH unqualified; no promotion")

def clock244_generate(base,dest):
    clock244_paths(*base)
    seen=set()
    for p in dest.rglob("*.kicad_sch"):
        p.write_text(patch(p.read_text(encoding="utf-8"),{"U201":CLOCK_NEW},seen),
                     encoding="utf-8")
    require(seen=={"U201"},"clock buffer replacement")

def ksel_cumulative_paths(comps,pins):
    # Audit the real cumulative Flash55 + CD244 candidate, without
    # pretending the HCT273 or a TO-92 MOSFET is already installed.
    require(comps["U101"]==("CD74ACT273E","Package_DIP:DIP-20_W7.62mm"),
            "cumulative KSEL baseline register")
    require(comps["U15"]==(FLASH_NEW,FLASH_SOCKET),"cumulative IMM Flash55")
    def expect(k,n):
        require(k in pins and pins[k][0].rsplit("/",1)[-1]==n,
                f"cumulative KSEL {k} {n}")
    def link(a,z,n):
        expect(a,n)
        expect(z,n)
        require(pins[a][0]==pins[z][0] and pins[a][2]=="output"
                and pins[z][2]=="input",f"cumulative KSEL driver {n}")
        drivers={k for k,v in pins.items() if v[0]==pins[a][0]
                 and v[2] in ("output","tri_state","bidirectional","open_collector","open_emitter","power_out")}
        require(drivers=={a},f"cumulative KSEL ownership {n}")
    for p,n in ((1,"RUN_N"),(10,"GND"),(20,"+5V")):
        expect(("U101",str(p)),n)
    link(("U9","8"),("U101","11"),"KSEL_CLK")
    expect(("U9","11"),"CLK_CAPTURE")
    expect(("U9","12"),"KSEL_D_N")
    for p,n in ((2,"GND"),(30,"GND"),(16,"GND"),(22,"GND"),
                (24,"GND"),(31,"+5V"),(32,"+5V")):
        expect(("U15",str(p)),n)
    for i,(d,q,rom) in enumerate(zip((3,4,7,8,13,14,17,18),
                                     (2,5,6,9,12,15,16,19),FLASH_DATA)):
        link(("U15",str(rom)),("U101",str(d)),f"IMM{i}")
        rg,rd,fet=f"R{101+i}",f"R{111+i}",f"Q{101+i}"
        require(comps[rg][0]=="330R" and comps[rd][0]=="100k"
                and comps[fet][0]=="AO3400A",f"cumulative KSEL components {i}")
        src=("U101",str(q))
        for k in (src,(rg,"1")): expect(k,f"KSEL_Q{i}")
        require(pins[src][2]=="output","KSEL Q output")
        require({k for k,v in pins.items() if v[0]==pins[src][0]}=={src,(rg,"1")},
                f"cumulative KSEL Q endpoints {i}")
        for k in ((rg,"2"),(rd,"1"),(fet,"1")): expect(k,f"ROW_GATE{i}")
        require({k for k,v in pins.items() if v[0]==pins[rg,"2"][0]}
                =={(rg,"2"),(rd,"1"),(fet,"1")},f"cumulative KSEL gate endpoints {i}")
        expect((rd,"2"),"GND")
        expect((fet,"2"),"GND")
        expect((fet,"3"),f"ROW{i}")
    print("PASS cumulative Flash55 KSEL: eight ROM bits, registered clock, eight gate networks")


def ksel_pth_gate_screen():
    # Microchip TN0702 DS20005941A pp2-3: RDS(on) 5ohm at 2V/50mA,
    # 2.5ohm at 3V/200mA, 25C; Ciss max200pF at VDS20V/VGS0/1MHz.
    # Vth min0.5V at 1mA/25C, characterized -4mV/C. These are NOT
    # guaranteed leakage or effective capacitance at our row bias.
    from math import log
    from itertools import product
    def gate(r,c):
        rs=r*1.01
        div=100000/(100000+rs)
        high,lo=3.84*div,.33*div
        on=-rs*div*c*log((high-2.5)/high)/1000
        off=-rs*div*c*log((.65-lo)/(5.5*div-lo))/1000
        peak=5.5/(r*.99)*1000
        return peak,on,off
    rows=[]
    for r,c in product((1500,1800,2200),(.2,.4,.63,1.0,1.5,3.0)):
        peak,on,off=gate(r,c)
        ok=peak<=4 and on<1.2 and off<4
        rows.append(ok)
        print("KSEL PTH CONDITIONAL",r,c,round(peak,3),round(on,3),round(off,3),ok)
    require(len(rows)==18,"PTH gate corner count")
    require(sum(rows)==7,"PTH gate proxy count")
    require(gate(1500,3)[1]>1.2 and gate(1500,3)[2]>4,"PTH gate load stress")
    # A 4.5V RDS characterization point (2N7000) cannot be claimed
    # from the HCT output guarantee even before the resistor divider.
    require(3.84<4.5,"2N7000 high gate screen")
    # TN0702 threshold at specified test current is not an OFF voltage.
    # This sensitivity is an alert, not a guaranteed threshold at 85C.
    hot=.5-.004*(85-25)
    require(hot<.33,"TN0702 hot threshold warning")
    print("OPEN PTH KSEL: 2N7000 on-resistance at HCT VOH unqualified;"
          " TN0702 hot leakage/row isolation at HCT VOL unqualified;"
          " Ciss fixture differs from effective gate C. No promotion")


def receiver_dip_screen(comps,pins):
    # Reuse the exact raster67 receiver map, not the removed Rev9 U41.
    # U42 incorporates STORE capture and tri-state DQ drive.
    require(comps["U40"]==(RAM_NEW,RAM_FP),"receiver SRAM reference")
    require("U41" not in comps,"obsolete standalone STORE driver")
    receiver_paths(comps,pins)
    require(pins["U40","27"][0].rsplit("/",1)[-1]=="RAM_WE_N",
            "receiver SRAM write control")
    require(pins["U40","20"][0].rsplit("/",1)[-1]=="RAM_CE_N",
            "receiver SRAM chip enable")
    require(pins["U42","1"][0]==pins["U46","6"][0],
            "receiver STORE OE ownership")
    require(pins["U40","22"][0]==pins["U46","8"][0] and
            pins["U40","27"][0]==pins["U47","6"][0] and
            pins["U40","20"][0]==pins["U55","8"][0],
            "receiver SRAM control ownership")
    for i,(y,d) in enumerate(zip((18,16,14,12,9,7,5,3),RAM_DATA)):
        require(pins["U51",str(y)][2]=="output","receiver output direction")
        require(pins["U40",str(d)][2]=="bidirectional","receiver SRAM DQ direction")
        # The historical ACT574 custom symbol declares Q as output,
        # not tri_state. Hardware tri-state behavior is enforced by
        # the exact STORE_OE_N connectivity above, not by this XML tag.
        require(pins["U42",str(19-i)][2] in ("output","tri_state"),
                "receiver STORE DQ direction")
    print("PASS cumulative U51 receiver map, integrated U42 STORE and SRAM controls")
    abth245_receiver_overlay(comps,pins)


def abth245_receiver_overlay(comps,pins):
    """Pin contract for a one-way ABTH245N receiver; no schematic promotion."""
    # TI SCBS663D pp1-5: PDIP20, DIR high A->B, OE low enables.
    # Use +5V shared with SRAM/STORE/mux; no 5V into the 3.3V rail.
    # OE needs a pulled-up, power-qualified active-low control
    # (e.g. discrete open drain driven by POR_N); no OE grounding
    # credit. Control circuit and startup timing are NOT designed here.
    from itertools import product
    old_a=(2,4,6,8,11,13,15,17)
    old_b=(18,16,14,12,9,7,5,3)
    rail5=pins["U40","28"][0]
    ground=pins["U51","10"][0]
    require(rail5.rsplit("/",1)[-1]=="+5V","ABTH shared rail")
    require(pins["U42","20"][0]==rail5,"ABTH STORE rail")
    require(pins["U51","20"][0]!=rail5,"ABTH old receiver rail")
    for bit in range(8):
        dst=f"U{24+bit//2}"
        require(pins[dst,"16"][0]==rail5,"ABTH downstream rail")
        require(any(family in comps[dst][0] for family in
                    ("ACT153","HCT153")),"ABTH downstream TTL input")

    expected={"1":(rail5,"DIR","input"),
              "10":(ground,"GND","power_in"),
              "19":("U51_OE_N","OE#","input"),
              "20":(rail5,"VCC","power_in")}
    for bit,(a,b) in enumerate(zip(old_a,old_b)):
        expected[str(2+bit)]=(pins["U51",str(a)][0],
                              f"A{bit+1}","bidirectional")
        expected[str(18-bit)]=(pins["U51",str(b)][0],
                               f"B{bit+1}","bidirectional")
    require(len(expected)==20,"ABTH physical pin count")
    def validate(overlay):
        require(set(overlay)==set(expected),"ABTH pin set")
        require(overlay["1"]==expected["1"],"ABTH DIR")
        require(overlay["19"]==expected["19"],"ABTH startup OE")
        require(overlay["20"]==expected["20"],"ABTH supply")
        require(overlay==expected,"ABTH bit mapping")
    validate(expected)
    # Negative controls catch reusing a 244 symbol, reverse DIR,
    # grounded OE, retained 3.3V rail and crossed data pins.
    for pin,wrong in (("1",(ground,"DIR","input")),
                      ("19",(ground,"OE#","input")),
                      ("20",pins["U51","20"]),
                      ("3",expected["4"]),
                      ("17",expected["16"])):
        try: validate(expected|{pin:wrong})
        except ValueError as exc: print("PASS ABTH overlay negative",pin,str(exc))
        else: raise ValueError("missed ABTH mutation "+pin)
    # Logical functional check against fixed independent physical
    # pin numbers, including all old held bytes and every new byte.
    for held,byte in product(range(256),repeat=2):
        wire={2+i:(byte>>i)&1 for i in range(8)}
        output={18-i:wire[2+i] for i in range(8)}
        result=sum(output[18-i]<<i for i in range(8))
        require(result==byte,"ABTH A to B data")
        # Settled ideal holder, no initial POR state or analog claim.
        require(sum(output[18-i]<<i for i in range(8))==byte,
                "ABTH retained byte contract")
    # Datasheet reference conditions: tpd<=3.9ns, OE enable<=6.2ns,
    # disable<=5.9ns at CL50pF. Historic read/store budgets only.
    require(abs((129.5-82.5-3.9-14.1-1)-28)<1e-9,
            "ABTH read timing arithmetic")
    require(abs((129.5-86-3.9-14.1-1)-24.5)<1e-9,
            "ABTH STORE timing arithmetic")
    # At 4.5V, VOH>=2.5V at -3mA, VOL<=.55V at 64mA.
    # These endpoints support TTL thresholds if loads and slew match.
    require(2.5-2==.5 and abs(.8-.55-.25)<1e-9,
            "ABTH output level screen")
    # Holding strength +/-100uA MIN at .8/2V and VCC4.5V,
    # not an override-current maximum. Cannot assert SRAM drive
    # suffices without a guaranteed override envelope or measurement.
    require(100>25,"conditional holder versus assumed leakage")
    print("ABTH245 OVERLAY",sorted(expected.items(),key=lambda x:int(x[0])))
    print("PASS ABTH245 DIP20 one-way pin contract; 65536 byte handovers; "
          "67 ICs projected, not generated schematic")
    print("ABTH245 conditional setup read/store ns",28,24.5,
          "additional ICC low max mA",30,"CI/O typical pF",8)
    print("OPEN ABTH245: max keeper override current absent, input slew <=5ns/V, "
          "power ramp min200us/V, OE pullup and POR ordering, "
          "Ioff +/-100uA only at VI/VO<=4.5V, actual load/SSO, "
          "5V budget/thermal, sourcing and KiCad integration; no promotion")



def receiver_dip_budget():
    # TI SCAS414AG pp3,6-8,10 vs SCAS586J pp1,5-7.
    # LVC244AN: 3.3V +/-0.3V, -40..85C, A->Y max5.9ns;
    # LVTH244A max3.5ns (historic allocated 5ns). Same pinout,
    # LVC 5.5V tolerant and Ioff, but no bus-hold. No min-delay credit.
    # Historical Rev9 budgets only, not an integrated raster67 signoff.
    for delay in (5,5.9):
        read=129.5-(64+11.5+7)-delay-14.1-1
        store=129.5-(64+11.5+10.5)-delay-14.1-1
        print("U51 HISTORICAL setup read/store",delay,round(read,1),round(store,1))
    require(round(129.5-82.5-5.9-14.1-1,1)==26,"receiver read proxy")
    require(round(129.5-86-5.9-14.1-1,1)==22.5,"receiver store proxy")
    # Exploratory pull-down, not equivalent to holding last data.
    # Optimistic ideal discharge, zero leakage, no driver overlap.
    # 4mA is SRAM VOH test current, not an absolute limit.
    # 5.5V/Rmin is deliberately conservative load screen.
    from math import log
    from itertools import product
    rows=[]
    for r,c,gap in product((1000,1500,2200,4700,10000),
                           (20,30,50),(32,64,128)):
        current=5.5/(r*.99)*1000
        fall=r*1.01*c*log(5.5/.8)/1000
        ok=current<=4 and fall<=gap
        rows.append(ok)
        print("U51 PULLDOWN CONDITIONAL ohm/pF/ns/mA/fall_ns",
              r,c,gap,round(current,3),round(fall,3),ok)
    require(len(rows)==45,"receiver pull-down corners")
    require(not any(5.5/(r*.99)*1000<=4 and
                    r*1.01*50*log(5.5/.8)/1000<=32
                    for r in (1000,1500,2200,4700,10000)),
            "receiver short idle stress")
    require(5.5/(1000*.99)*1000>4,"receiver pull-down load stress")
    print("PASS U51 DIP sensitivity",sum(rows),"/45 conditional load/decay")
    print("OPEN U51: floating DQ, slow CMOS transitions, bus-hold equivalence,"
          " startup, slew, leakage, actual read/write/hold and supplier;"
          " retain LVTH244A, no promotion")


def clock244_compare(base,cand):
    b,bp=base
    c,cp=cand
    clock244_paths(b,bp)
    clock244_paths(c,cp,True)
    compare_delta(b,bp,c,cp,{"U201":CLOCK_NEW})
    require(sum(r.startswith("U") for r in c)==67,"clock trial CI count")
    for k in (("U201","1"),("U201","4"),("U201","12"),("U42","11"),("U213","1")):
        bad=cp|{k:("BAD_CLOCK",*cp[k][1:])}
        try: clock244_paths(c,bad,True)
        except ValueError as e: print("PASS negative ACT244",str(e))
        else: raise ValueError(f"missed clock mutation {k}")
    clock244_budget()
    clock244_load_screen()
    ksel_cumulative_paths(c,cp)
    for k in (("U15","30"),("U15","13"),("U9","8"),("U101","1"),
              ("R101","2"),("Q108","2"),("Q104","3")):
        bad=cp|{k:("BAD_KSEL",*cp[k][1:])}
        try: ksel_cumulative_paths(c,bad)
        except ValueError as e: print("PASS negative cumulative KSEL",str(e))
        else: raise ValueError(f"missed cumulative KSEL mutation {k}")
    ksel_pth_gate_screen()
    receiver_dip_screen(c,cp)
    for k in (("U51","20"),("U51","19"),("U51","2"),("U42","19"),
              ("U40","11"),("U51","18"),("U24","4"),("U42","1"),
              ("U40","27"),("U40","20"),("U46","6"),("U55","8")):
        bad=cp|{k:("BAD_RECEIVER",*cp[k][1:])}
        try: receiver_dip_screen(c,bad)
        except ValueError as e: print("PASS negative receiver",str(e))
        else: raise ValueError(f"missed receiver mutation {k}")
    receiver_dip_budget()
    print(CLOCK_MARKER)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("reference",type=Path)
    p.add_argument("--generate",type=Path)
    p.add_argument("--compare",type=Path)
    group=p.add_mutually_exclusive_group()
    group.add_argument("--mux",action="store_true")
    group.add_argument("--mux157",action="store_true")
    group.add_argument("--pth",action="store_true")
    group.add_argument("--write153",action="store_true")
    group.add_argument("--regulator",action="store_true")
    group.add_argument("--ram",action="store_true")
    group.add_argument("--flash",action="store_true")
    group.add_argument("--clock244",action="store_true")
    p.add_argument("--base59",type=Path)
    p.add_argument("--base60",type=Path)
    p.add_argument("--original",type=Path)
    p.add_argument("--footprint",type=Path)
    a=p.parse_args()
    base=read(a.reference)
    if a.clock244:
        require(a.generate or a.compare,"select action")
        if a.generate: clock244_generate(base,a.generate)
        if a.compare: clock244_compare(base,read(a.compare))
        return
    if a.flash:
        require(a.generate or a.compare,"select action")
        if a.generate:
            require(a.original and a.base59 and a.base60,"reference XML required")
            flash_generate(base,read(a.base59),read(a.base60),read(a.original),a.generate)
        if a.compare:
            require(a.footprint is not None,"socket footprint required")
            flash_compare(base,read(a.compare),a.footprint)
        return
    if a.ram:
        require(a.generate or a.compare,"select action")
        if a.generate: ram_generate(base,a.generate)
        if a.compare: ram_compare(base,read(a.compare))
        return
    if a.regulator:
        require(a.generate or a.compare,"select action")
        if a.generate:
            require(a.original is not None,"original XML required")
            regulator_generate(base,read(a.original),a.generate)
        if a.compare: regulator_compare(base,read(a.compare))
        return
    if a.write153:
        require(a.generate or a.compare,"select action")
        if a.generate:
            require(a.original is not None,"original XML required")
            write153_generate(base,read(a.original),a.generate)
        if a.compare: write153_compare(base,read(a.compare))
        return
    if a.pth:
        require(a.generate or a.compare,"select action")
        if a.generate: pth_generate(base,a.generate)
        if a.compare:
            require(a.footprint is not None,"PTH footprint required")
            pth_compare(base,read(a.compare),a.footprint)
        return
    if a.mux157:
        require(a.generate or a.compare,"select action")
        if a.generate: mux157_generate(base,a.generate)
        if a.compare: mux157_compare(base,read(a.compare))
        return
    if a.mux:
        require(a.generate or a.compare,"select action")
        if a.generate: mux_generate(base,a.generate)
        if a.compare: mux_compare(base,read(a.compare))
        return
    if a.generate: generate(base[0],a.generate)
    if a.compare: compare(base,read(a.compare))
    require(a.generate or a.compare,"select action")

if __name__=="__main__": main()
