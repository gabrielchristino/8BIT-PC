"""Inventory fully unused gates from the exported Rev10 KiCad XML netlist.

No output-only spare is counted as an independent gate. No placement or timing
approval is implied. Raster spares belong to the original 23-chip raster only.
"""
import argparse
import csv
from collections import Counter
from pathlib import Path
from verify_rev9_integrated import read

QUAD=((1,2,3),(4,5,6),(9,10,8),(12,13,11))
NOR=((2,3,1),(5,6,4),(8,9,10),(11,12,13))
INV=((1,2),(3,4),(5,6),(9,8),(11,10),(13,12))
TRIPLE=((1,2,13,12),(3,4,5,6),(11,10,9,8))
NAND4=((1,2,4,5,6),(9,10,12,13,8))
FF=((1,2,3,4,5,6),(13,12,11,10,9,8))
FAMILIES={"ACT00":QUAD,"ACT02":NOR,"ACT08":QUAD,"ACT32":QUAD,
          "ACT04":INV,"HCT14":INV,"ACT11":TRIPLE,"ACT20":NAND4,"ACT74":FF}
EXPECTED={"U7":1,"U16":1,"U17":3,"U47":1,"U48":2,"U49":1,
          "U54":1,"U105":4,"U106":1,"U218":1,"U220":2,"U221":1,
          "U222":1,"U223":3}

def nc(value):
    return value is None or value.startswith("unconnected-")

def audit(parts,pins):
    rows=[]
    for ref,mpn in sorted(parts.items(),key=lambda item:item[0]):
        if not ref.startswith("U"):
            continue
        family=next((k for k in FAMILIES if k in mpn),None)
        if family is None:
            continue
        for i,section in enumerate(FAMILIES[family],1):
            signals=tuple(pins.get((ref,p)) for p in section)
            if family=="ACT74":
                inputs,outputs=signals[:4],signals[4:]
                parked=inputs == ("GND","GND","GND","+5V") # /CLR, D, CLK, /PRE
            else:
                inputs,outputs=signals[:-1],signals[-1:]
                parked=all(v in ("GND","+5V") for v in inputs)
            if all(nc(v) for v in outputs):
                status="free" if parked else "review"
            else:
                status="used"
            rows.append((ref,mpn,family,i,status," ".join(map(str,section)),
                         " ".join(v or "-" for v in inputs)," ".join(v or "-" for v in outputs)))
    return rows

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("netlist",type=Path)
    p.add_argument("report",type=Path)
    args=p.parse_args()
    parts,pins,_=read(args.netlist)
    rows=audit(parts,pins)
    free=Counter(r[0] for r in rows if r[4]=="free")
    if free!=EXPECTED:
        raise ValueError(f"Spare inventory changed: actual={dict(free)} expected={EXPECTED}")
    # Negative controls: a tied output or live input cannot be counted free.
    for pin,net in ((6,"TEST_OUTPUT"),(4,"TEST_INPUT")):
        sample={("U1",4):"GND",("U1",5):"GND",("U1",6):None}
        sample["U1",pin]=net
        assert audit({"U1":"SN74ACT08D"},sample)[1][4]!="free"
    args.report.parent.mkdir(parents=True,exist_ok=True)
    with args.report.open("w",newline="",encoding="utf-8") as out:
        writer=csv.writer(out)
        writer.writerow(("ref","mpn","family","unit","status","pins","inputs","outputs"))
        writer.writerows(rows)
    print("PASS exact spare inventory:",dict(free))
    print("CPU/keyboard:",sum(n for r,n in free.items() if int(r[1:])<200),
          "baseline raster:",sum(n for r,n in free.items() if 200<=int(r[1:])<300))
    print("PASS negative controls; no timing or layout approval")
if __name__=="__main__":
    main()
