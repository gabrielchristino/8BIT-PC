#!/usr/bin/env python3
"""Mult Comercial procurement screen: selected 64-IC reference, no hardware promotion.

Local mode uses the #377 terminal manifest. CI additionally compares every
endpoint and U-component against the newly generated KiCad XML. The numeric
comparisons are differential screens, not measured board timing.
"""
import argparse
import csv
import json
import re
import shutil
from collections import Counter, defaultdict
from copy import deepcopy
from itertools import product
from pathlib import Path
from xml.etree import ElementTree as ET

MARKER = "PASS Mult 64 procurement matrix topology and differential screens; electrical qualification BLOCKED"
ROOT = Path(__file__).resolve().parents[1]
EXPECTED = {"cart": (13, 68), "restock": (3, 13), "trial": (1, 2)}
# Output pins according to the standard family pinouts; 245 is bidirectional.
OUTPUT = {
    "74HC161": (11,12,13,14,15), "74HCT161": (11,12,13,14,15),
    "74HC00": (3,6,8,11), "74HC08": (3,6,8,11),
    "74HCT00": (3,6,8,11), "74HCT08": (3,6,8,11),
    "74HC11": (6,8,12), "74HC244": (3,5,7,9,12,14,16,18),
    "74HCT244": (3,5,7,9,12,14,16,18),
    "74HCT153": (7,9), "74HCT138": (7,9,10,11,12,13,14,15),
    "74HCT273": (2,5,6,9,12,15,16,19),
    "74HCT157": (4,7,9,12), "74HCT14": (2,4,6,8,10,12),
    "74HCT74": (5,6,8,9), "74HC574": (12,13,14,15,16,17,18,19),
    "74ACT245": (),
}
PINS = {**dict.fromkeys(("74HC00","74HC08","74HC11","74HCT00","74HCT08","74HCT14","74HCT74"),14),
        **dict.fromkeys(("74HC161","74HCT161","74HCT153","74HCT138","74HCT157"),16),
        **dict.fromkeys(("74HC244","74HCT244","74HCT273","74HC574","74ACT245"),20)}
EXACT = {"SN74HC00N","SN74HC08N","SN74HCT00N","SN74HC574N","SN74HCT244N"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def load_csv(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def baseline(bom):
    p = {}
    for row in bom:
        if row["classe"] == "CI":
            refs = row["referencias"].split()
            require(len(refs) == int(row["instalados"]), "BOM quantity")
            for ref in refs:
                require(ref not in p, "duplicate BOM ref")
                p[ref] = (row["valor_ou_mpn"], row["footprint"])
    require(len(p) == 64 and len(set(p.values())) == 21, "64/21 baseline")
    require(sum(v[0] == "SST39SF020A-55-4I-NHE" for v in p.values()) == 4, "four Flash")
    return p


def manifest(rows):
    n = {}
    for r in rows:
        k = r["ref"], int(r["pin"])
        require(k not in n, "duplicate endpoint")
        n[k] = (r["net"], r["pinfunction"], r["pintype"])
    require(len(n) == 1418 and len({v[0] for v in n.values()}) == 380, "manifest dimensions")
    return n


def compare_xml(path, p, n):
    root = ET.parse(path).getroot()
    comps = root.findall("components/comp")
    actual = {c.get("ref"): (c.findtext("value"), c.findtext("footprint"))
              for c in comps if c.get("ref").startswith("U")}
    require(actual == p and len(comps) == 206, "generated XML BOM differs from selected 64")
    terminals = {}
    for net in root.findall("nets/net"):
        for node in net.findall("node"):
            key = node.get("ref"), int(node.get("pin"))
            require(key not in terminals, "duplicate XML pin")
            terminals[key] = (net.get("name"), node.get("pinfunction",""), node.get("pintype",""))
    # KiCad 10 appends _<pin> to every pinfunction during export; compare
    # the complete deterministic spelling delta, never ignore pin names.
    if terminals != n and root.findtext("design/tool","").startswith("Eeschema 10."):
        require(terminals == {k:(v[0],f"{v[1]}_{k[1]}",v[2]) for k,v in n.items()},
                "KiCad 10 XML topology differs from #377 manifest")
    else:
        require(terminals == n, "generated XML topology differs from #377 manifest")


# Explicit trial overlays: distinct from the selected schematic and from
# one another. Unknown-brand alternatives do not get a fictitious MPN.
TRIALS = {
    "documented": {
        "U201": "M74HC244B1R", "U4": "SN74HCT138N", "U107": "SN74HCT138N",
        **dict.fromkeys(("U101","U102","U103","U213"),"SN74HCT273N"),
    },
    "act-rejected": {"U51": "SN74ACT245N"},
}


def trial_parts(p, mode):
    return p | {r:(mpn,p[r][1]) for r,mpn in TRIALS[mode].items()}


def compare_non_logic(base, trial):
    def values(path):
        root = ET.parse(path).getroot()
        return {c.get("ref"):(c.findtext("value"),c.findtext("footprint"))
                for c in root.findall("components/comp") if not c.get("ref").startswith("U")}
    require(values(base)==values(trial), "non-IC component delta")


def generate_trial(p, mode, src, dest):
    require(not dest.exists(), "trial destination exists")
    shutil.copytree(src,dest)
    seen = set()
    for path in dest.glob("*.kicad_sch"):
        lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
        changed = False
        for i,line in enumerate(lines):
            if not line.startswith("(symbol (lib_id "):
                continue
            match = re.search(r'\(property "Reference" "(U\d+)"',line)
            if not match or match[1] not in TRIALS[mode]:
                continue
            ref = match[1]
            require(ref not in seen, f"duplicate schematic {ref}")
            seen.add(ref)
            old = f'(property "Value" "{p[ref][0]}"'
            new = f'(property "Value" "{TRIALS[mode][ref]}"'
            require(line.count(old)==1, f"wrong old value {ref}")
            lines[i] = line.replace(old,new)
            changed = True
        if changed:
            path.write_text("".join(lines),encoding="utf-8")
    require(seen == set(TRIALS[mode]), "incomplete trial")


def audit(data, p, n, verbose=False):
    groups = data["groups"]
    require(len(groups) == 17 and {g["model"] for g in groups} == set(OUTPUT), "model coverage")
    require(len({g["model"] for g in groups}) == len(groups), "duplicate group")
    require(sum(len(g["options"]) for g in groups) == 21, "21 listings")
    seen, urls = set(), set()
    for state, expected in EXPECTED.items():
        g = [g for g in groups if g["state"] == state]
        require((len(g),sum(x["quantity"] for x in g)) == expected, f"commercial totals {state}")
    for g in groups:
        model = g["model"]
        refs = set(g["refs"])
        require(len(refs) == len(g["refs"]) and not refs & seen, "overlapping refs")
        seen |= refs
        require(refs == {r for r,v in p.items() if v[0] == g["reference_mpn"]}, "reference coverage")
        require(g["quantity"] >= len(refs) and g["dip_pins"] == PINS[model], "quantity/package")
        for r in refs:
            size = PINS[model]
            require(p[r][1] == f"Package_DIP:DIP-{size}_W7.62mm", f"{r} DIP")
            require({i for rr,i in n if rr == r} == set(range(1,size+1)), f"{r} complete pins")
            require(n[r,size][0] == "+5V" and n[r,size//2][0] == "GND", f"{r} supplies")
            found = {i for (rr,i),v in n.items() if rr == r and
                     v[2].split("+")[0] in ("output","tri_state")}
            require(found == set(OUTPUT[model]), f"{r} family output pinout")
            if model in ("74HC244","74HCT244"):
                require(n[r,1][0] == n[r,19][0] == "GND", f"{r} always-enabled OE")
        for opt in g["options"]:
            url = opt["url"]
            require(url.startswith("https://www.multcomercial.com.br/") and url not in urls, "listing URL")
            urls.add(url)
            status = opt["screen_status"]
            require(status in ("exact","identity","legacy","screen","blocked"), "status")
            mpn = opt["advertised_mpn"]
            require(model in mpn, "wrong family")
            if status == "exact":
                require(mpn == g["reference_mpn"] and mpn in EXACT and
                        opt["advertised_manufacturer"] == "Texas Instruments", "false exact match")
            if model == "74ACT245":
                require(status == "blocked", "unsafe ACT promotion")
            if verbose:
                print(model, mpn, opt["advertised_manufacturer"], status, "refs", ",".join(sorted(refs)))
    require(seen == {r for r,v in p.items() if v[0].startswith(("SN74","CD74"))}, "all 57 logic ICs")
    require(len(seen) == 57, "logic count")


def endpoints(n, net):
    return {k for k,v in n.items() if v[0] == net}


def u51(n):
    require(n["U51",1][0] == n["U51",20][0] == "+5V", "U51 fixed direction")
    require(n["U51",10][0] == "GND", "U51 ground")
    require(endpoints(n,"U51_OE_N") == {("U51",19),("Q51",3),("R53",2)}, "OE network")
    require(n["R53",1][0] == "+5V", "OE pull-up")
    for net, pair in (("RAM_CE_N", {("U40",20),("U55",8)}),
                      ("RAM_OE_N", {("U40",22),("U46",8)}),
                      ("RAM_WE_N", {("U40",27),("U47",6)}),
                      ("STORE_OE_N", {("U42",1),("U46",6)})):
        require(endpoints(n,net) == pair, f"SRAM control {net}")
    for i, sram_pin in enumerate((11,12,13,15,16,17,18,19)):
        require(endpoints(n,f"DQ{i}") == {("U40",sram_pin),("U42",19-i),("U51",2+i)}, "DQ ownership")
        require(endpoints(n,f"MEM_DATA{i}") ==
                {("U51",18-i),(f"U{24+i//2}",4 if i%2==0 else 12)}, "read data destination")
    # Settled state control, inherited from rev10_sram_issi_screen.py:
    # U49 generates the read/write windows, U46/47 sample them. Not a
    # transistor or propagation-delay model.
    def active(phase,pending,run):
        win = phase in (1,2,3)
        return bool(run and win and not pending), bool(run and win and pending), bool(run and phase==1 and pending)
    for phase,pending,run in product(range(5),(0,1),(0,1)):
        rd,wr,we = active(phase,pending,run)
        require(not(rd and wr) and (not we or wr) and (run or not(rd or wr or we)), "SRAM logical control")
    for before,after in ((0,1),(1,0)):
        seq = [active(i,before,1) for i in (1,2,3,4)]+[active(i,after,1) for i in (0,1,2,3,4)]
        require(seq[3]==seq[4]==(False,False,False), "two idle ticks")
    # Map all 65536 possible old/new data values through actual A/B net
    # connections. In the intervening idle state neither U40 nor U42
    # drives DQ. ABTH can retain a previous valid value while powered;
    # ACT input is indeterminate. No claim that retention supplies data
    # at reset or that an idle byte should be consumed by firmware.
    def route(byte):
        return sum((byte>>i & 1) << int(n["U51",18-i][0].removeprefix("MEM_DATA")) for i in range(8))
    for old,new in product(range(256),repeat=2):
        require(route(old)==old and route(new)==new, "data path")
    print("U51: 8 DQ + 8 MEM_DATA contracts; 20 settled controls, 65536 old/new bytes, two idle ticks; ACT floating input counterexample")
    # Datasheets: ABTH SCBS663D p5; ACT SCAS452H pp5-6. 50 pF, ns.
    # 25C at 5 V ABTH vs ACT 5V +/-0.5V; do not claim exact room equivalence.
    abth = (3.9,6.2,5.9)
    act = (9,12,11)
    delta = tuple(round(a-b,1) for a,b in zip(act,abth))
    require(delta == (5.1,5.8,5.1), "ACT wide differential")
    print("U51 wide data/enable/disable maxima", abth, act, "delta", delta,
          "ns; Cio typical 8->15pF (not guaranteed), drive -32/+64 -> +/-24mA")
    # U51 drives only MEM_DATA (HCT153 inputs), not DQ, so the output
    # disable times are isolation sensitivities, NOT a DQ contention margin.
    # Vary an externally imposed dead-time; no assertion of real phase margin.
    for gap in (0,5,10,15,20):
        # For ACT disable max 11, enable min 1.5; different output drivers
        # require their actual min delay. Here early next owner = 0.
        print("U51 illustrative isolation gap",gap,"ns, old output release guard ABTH/ACT",
              round(gap-abth[2],1), gap-act[2])
    require(10-abth[2] > 0 and 10-act[2] < 0, "negative turnaround example")
    # Historical rev10_dip_trial.py receiver proxy only: prior ACT153
    # path, not HC/HCT #377 closure.
    for name,arrival in (("read",82.5),("store",86)):
        old = 129.5-arrival-abth[0]-14.1-1
        new = 129.5-arrival-act[0]-14.1-1
        require(round(old-new,1)==5.1, "read data delta")
        print("historical ACT153 receiver proxy", name, round(old,1),round(new,1),"ns (not #377)")
    print("BLOCK U51: bus-hold, Ioff, power-up/down 3-state guarantees absent; no promotion")


def load_screen(p,n):
    by_net = defaultdict(list)
    for k,v in n.items():
        by_net[v[0]].append((k,v[2]))
    # Pin-count-derived sensitivity, not a parasitic extraction or measurement.
    # Treat all logic inputs as 10pF placeholder unless specified, and flag
    # bidirectional/passive/connector loads rather than discarding them.
    for r in ("U201","U58","U4","U107","U101","U102","U103","U213"):
        for (rr,pin),(net,_,typ) in sorted(n.items()):
            if rr != r or typ not in ("output","tri_state") or net.startswith("unconnected"):
                continue
            others = [(k,t) for k,t in by_net[net] if k != (r,pin)]
            count = sum(t == "input" for _,t in others)
            unknown = [f"{k[0]}.{k[1]}:{t}" for k,t in others if t != "input"]
            loads = [count*10+c for c in (5,10,15)]
            print("load",r,pin,net,"inputs",count,"scenario pF",loads,"other",unknown or "-")
    clocks = [sum(t == "input" for _,t in by_net[net])
              for net in ("CLK_31M25","CLK_CAPTURE","CLK_SRAM")]
    require(clocks == [6,7,6], "clock branch loads")
    # The combined branch cannot be declared closed at 50pF using 10pF max.
    require(all(10*k+5 > 50 for k in clocks), "pessimistic clock condition")
    # HCT273 keyboard stage 1->stage 2 is a real direct path. Check all bits.
    for i,q,d in zip(range(8),(2,5,6,9,12,15,16,19),(3,4,7,8,13,14,17,18)):
        require(n["U102",q][0] == n["U103",d][0], f"keyboard stage {i}")
    # CD->SN HCT138 address path delta +1 ns at 25C and -40..85C;
    # HCT273 data setup +8/+10, CLR recovery +10/+12 (25C/wide);
    # ST HC244 clock path 18/23ns at 50pF, 26/33 at 150pF;
    # SN HC244 23ns at 50pF/25C; not credited
    # as clock skew since min propagation is unspecified.
    for profile,decoder,setup,recovery in (("room25",1,8,10),("wide",1,10,12)):
        for skew in (3,10,21):
            # The existing screen uses nominal duty 50% (25ns at 20MHz)
            # and 45-55% sensitivity. SN273 is not clocked at 20MHz
            # directly: compare only minimum pulse bounds; actual derived
            # clocks require their own phase, distortion and load check.
            pulse = 22.5
            tw = 20 if profile=="room25" else 25
            print("delta sensitivity",profile,"skew",skew,
                  "decoder addr max penalty",decoder,"273 setup penalty",setup,
                  "273 reset release penalty",recovery,
                  "20MHz input pulse sensitivity",pulse-tw,
                  "method: distinct real paths; do not sum unrelated paths")
    print("OPEN combined alternate timing: unknown exact MPN data, clock min/skew, load/slew, PVT, hold")


def negatives(data,p,n):
    cases = []
    bad = deepcopy(data); bad["groups"][0]["quantity"] += 1
    cases.append(lambda: audit(bad,p,n))
    bad2 = deepcopy(data); bad2["groups"][0]["options"][0]["screen_status"] = "exact"
    cases.append(lambda: audit(bad2,p,n))
    bad3 = deepcopy(data); bad3["groups"][-1]["options"][0]["screen_status"] = "screen"
    cases.append(lambda: audit(bad3,p,n))
    cases.append(lambda: audit(data,p|{"U51":("SN74ACT245N",p["U51"][1])},n))
    cases.append(lambda: audit(data,p,n|{("U201",19):("FLOAT",*n["U201",19][1:])}))
    cases.append(lambda: u51(n|{("U51",2):("DQ1",*n["U51",2][1:])}))
    cases.append(lambda: u51(n|{("R53",1):("GND",*n["R53",1][1:])}))
    cases.append(lambda: u51(n|{("U51",1):("GND",*n["U51",1][1:])}))
    for case in cases:
        try:
            case()
        except ValueError:
            continue
        raise ValueError("negative accepted")
    print(f"{len(cases)}/{len(cases)} negative controls rejected")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--xml",type=Path,help="CI-generated reference XML (required in CI)")
    ap.add_argument("--trial",choices=TRIALS)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--generate",nargs=2,type=Path,metavar=("SRC","DEST"))
    mode.add_argument("--compare",type=Path)
    args = ap.parse_args()
    d = json.loads((ROOT/"docs/REV10_MULT_64_CART.json").read_text(encoding="utf-8"))
    p = baseline(load_csv(ROOT/"docs/REV10_BOM_64_SELECTED.csv"))
    n = manifest(load_csv(ROOT/"docs/proto64/terminals.csv"))
    if args.trial or args.generate or args.compare:
        require(args.xml and args.trial and (args.generate or args.compare),"trial requires baseline XML and mode")
        compare_xml(args.xml,p,n)
        if args.generate:
            generate_trial(p,args.trial,*args.generate)
        else:
            compare_xml(args.compare,trial_parts(p,args.trial),n)
            compare_non_logic(args.xml,args.compare)
            print("PASS",args.trial,"trial exact MPN-only BOM delta, 64 ICs, unchanged 1418 endpoints; NOT approved")
        return
    if args.xml:
        compare_xml(args.xml,p,n)
        print("fresh KiCad XML matches 64 BOM and all 1418 endpoints")
    else:
        print("LOCAL MODE: #377 manifest only, no fresh XML/ERC")
    audit(d,p,n,True)
    u51(n)
    load_screen(p,n)
    negatives(d,p,n)
    print(MARKER)


if __name__ == "__main__":
    main()
