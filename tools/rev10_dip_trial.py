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


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("reference",type=Path)
    p.add_argument("--generate",type=Path)
    p.add_argument("--compare",type=Path)
    p.add_argument("--mux",action="store_true")
    a=p.parse_args()
    base=read(a.reference)
    if a.mux:
        require(a.generate or a.compare,"select action")
        if a.generate: mux_generate(base,a.generate)
        if a.compare: mux_compare(base,read(a.compare))
        return
    if a.generate: generate(base[0],a.generate)
    if a.compare: compare(base,read(a.compare))
    require(a.generate or a.compare,"select action")

if __name__=="__main__": main()
