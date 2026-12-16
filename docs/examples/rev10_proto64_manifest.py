#!/usr/bin/env python3
"""Map the selected #377 candidate; inventory/connection manifest, not a validated wiring layout."""
import argparse
import csv
import hashlib
import re
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

EXPECTED = "198f53bc1d46a9a7c58263b2a8da7a02bb9d49f66d5a959096756885a9b77f1d"
BLOCKS = {
    "PB01": "U55 U57 U59 U230 U231 C55 C57 C59 C60 C61 C63 C64-C67 C230 C231 R4 R60 J1 J60",
    "PB02": "U1-U4 U201 C1-C4 C201 J2 J3",
    "PB03": "U5-U9 U107 C5-C9 C108 J4",
    "PB04": "U10-U13 U16 C10-C13 C16",
    "PB05": "U14 U15 C14 C15",
    "PB06": "U20 U21 U29 C20 C21 C29",
    "PB07": "U22-U25 C22-C25",
    "PB08": "U26 U27 U30 U31 C26 C27 C30 C31",
    "PB09": "U32-U34 U48 U49 C32-C34 C48 C49 J6 J7",
    "PB10": "U40 U42 U51 C40 C42 C51 Q51 R51-R53",
    "PB11": "U44-U47 U54 C44-C47 C54",
    "PB12": "U203-U207 C203-C207",
    "PB13": "U202 U212 U213 U221 C202 C212 C213 C221 C224 TP201-TP203",
    "PB14": "U101 C101 C107 J101 Q101-Q108 R101-R108 R111-R118",
    "PB15": "U102-U105 C102-C105 R121-R128",
    "PB16": "U301 U302 C301 C302 C307 C308",
    "MCLK": "U58 X56 R3 R5 J8 C56 C58 C62",
    "MVGA": "R301-R306 R313 R314 J301 TP302-TP304",
}
POWER = {"+5V", "+3V3", "GND"}

def require(condition, message):
    if not condition:
        raise ValueError(message)

def expand(spec):
    for x in spec.split():
        if "-" not in x:
            yield x
            continue
        m = re.fullmatch(r"([A-Z]+)(\d+)-\1(\d+)", x)
        require(m is not None, f"invalid range {x}")
        prefix, a, b = m.groups()
        require(int(a) <= int(b), f"reversed range {x}")
        yield from (f"{prefix}{i}" for i in range(int(a), int(b)+1))

def mapping(blocks, refs):
    result = {}
    for block, spec in blocks.items():
        for ref in expand(spec):
            require(ref not in result, f"duplicate {ref}")
            result[ref] = block
    require(set(result) == refs, f"missing={sorted(refs-set(result))}; extra={sorted(set(result)-refs)}")
    return result

def inspect(xml_path, output):
    require(hashlib.sha256(xml_path.read_bytes()).hexdigest() == EXPECTED, "not the approved #377 XML")
    root = ET.parse(xml_path).getroot()
    comps = root.findall("components/comp")
    refs = {c.attrib["ref"] for c in comps}
    require(len(refs) == len(comps) == 206, "component count")
    owners = mapping(BLOCKS, refs)
    require(sum(r.startswith("U") for r in refs) == 64, "CI count")
    # Rejection controls for the placement auditor.
    for change in ({**BLOCKS, "PB01": BLOCKS["PB01"]+" U20"},
                   {**BLOCKS, "PB06": BLOCKS["PB06"].replace("C29","")},
                   {**BLOCKS, "PB06": BLOCKS["PB06"]+" U999"}):
        try:
            mapping(change, refs)
        except ValueError:
            pass
        else:
            raise ValueError("placement negative accepted")
    slot = Counter()
    for c in comps:
        ref = c.attrib["ref"]; fp = c.findtext("footprint",""); block = owners[ref]
        match = re.search(r"DIP-(\d+)_",fp)
        if match: slot[block] += int(match.group(1))//2+2
        elif "PLCC-32" in fp: slot[block] += 20
        elif ref == "X56": slot[block] += 9 # conservative DIP14-equivalent envelope
    require(all(slot[b] <= 63 for b in BLOCKS if b.startswith("PB")), "DIP envelope exceeds 63")
    output.mkdir(parents=True, exist_ok=True)
    with (output/"blocks.csv").open("w",newline="") as f:
        w = csv.writer(f); w.writerow(["block","ref","value","footprint"])
        for c in sorted(comps,key=lambda c:(owners[c.attrib["ref"]],c.attrib["ref"])):
            r=c.attrib["ref"];w.writerow([owners[r],r,c.findtext("value"),c.findtext("footprint")])
    nets=root.findall("nets/net"); counts=Counter(); incidence=Counter(); feeds=Counter(); endpoints=set()
    with (output/"terminals.csv").open("w",newline="") as f:
        w=csv.writer(f);w.writerow(["net","classification","block","ref","pin","pinfunction","pintype"])
        for net in nets:
            name=net.attrib["name"];nodes=net.findall("node")
            blocks={owners[n.attrib["ref"]] for n in nodes};n=len(nodes);b=len(blocks)
            kind="power" if name in POWER else "single_node_review_no_jumper" if n<2 else "signal"
            for node in nodes:
                a=node.attrib; endpoint=(a["ref"],a["pin"])
                require(endpoint not in endpoints, f"duplicate terminal {endpoint}");endpoints.add(endpoint)
                w.writerow([name,kind,owners[a["ref"]],a["ref"],a["pin"],a.get("pinfunction",""),a.get("pintype","")])
            if kind=="power":
                counts["power_internal"]+=n-b
                feeds[name]=(n,b)
            elif kind=="signal":
                counts["signal_nets"]+=1;counts["signal_internal"]+=n-b;counts["signal_external"]+=b-1
                if b>1:
                    counts["crossing_nets"]+=1
                    incidence.update(blocks)
            else: counts["single_node"]+=1
    require(len(endpoints)==1418 and len(nets)==380,"unexpected netlist dimensions")
    print("refs",len(refs),"nodes",len(endpoints),"nets",len(nets),"negative controls 3/3 PASS")
    print("counts",dict(counts),"power",dict(feeds))
    for block,spec in BLOCKS.items():
        rr=list(expand(spec));print(block,len(rr),sum(r.startswith("U") for r in rr),slot[block],incidence[block],spec)
    signal=counts["signal_internal"]*.05+counts["signal_external"]*.15
    power=counts["power_internal"]*.03
    print("wire estimates with 25% cushion:",round(signal*1.25,3),round(power*1.25,3))
    return counts

if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("xml",type=Path);p.add_argument("output",type=Path)
    a=p.parse_args()
    inspect(a.xml,a.output)
