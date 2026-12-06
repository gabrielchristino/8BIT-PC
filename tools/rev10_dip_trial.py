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

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("reference",type=Path)
    p.add_argument("--generate",type=Path)
    p.add_argument("--compare",type=Path)
    a=p.parse_args()
    base=read(a.reference)
    if a.generate: generate(base[0],a.generate)
    if a.compare: compare(base,read(a.compare))
    require(a.generate or a.compare,"select action")

if __name__=="__main__": main()
