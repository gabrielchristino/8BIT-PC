"""Audit a proposed zero-extra-package VSYNC mux pin allocation.

Input: actual exported cumulative 80-IC schematic XML.
Output: proposed pin map, NOT a netlist of the unbuilt 69-IC schematic.
U221 is reused only AFTER replacing the original 23-package raster.
"""
import argparse
import csv
from pathlib import Path
from itertools import product
from verify_rev9_integrated import read, require
from rev10_spare_inventory import audit, nc, QUAD

# Allocate only the free physical gates of the CPU and receiver.
# U221A/B are RESERVED for the compact raster counter loads.
# U221C/D are available in the proposed compact design, NOT the original.
PLAN = {
    ("U16",12):"MAR_H7", ("U16",13):"VGA_VSYNC_N", ("U16",11):"SYNC_TERM_N",
    ("U105",5):"MAR_H7", ("U105",6):"SYNC_MODE_N",
    ("U221",9):"KEY_RAW7", ("U221",10):"SYNC_MODE_N", ("U221",8):"KEY_TERM_N",
    ("U221",12):"KEY_TERM_N", ("U221",13):"SYNC_TERM_N", ("U221",11):"KEY_MUX7",
    ("U102",18):"KEY_MUX7",
}
# Proposed complete NAND package: retain both load equations.
RASTER = {( "U221",1):"H_RCO_HIGH",("U221",2):"H_RCO_HIGH",("U221",3):"H_NOT_LAST",
          ("U221",4):"H_RCO_HIGH",("U221",5):"V_RCO_HIGH",("U221",6):"V_NOT_LAST"}
DRIVEN = {"SYNC_TERM_N":("U16",11),"SYNC_MODE_N":("U105",6),
          "KEY_TERM_N":("U221",8),"KEY_MUX7":("U221",11)}

def endpoints(pins,net):
    return {key for key,value in pins.items() if value==net}

def validate_plan(plan):
    require(set(plan)==set(PLAN),"incorrect allocated pins")
    require(not set(plan)&set(RASTER),"compact raster load gate conflict")
    require(all(plan[pin]==net for net,pin in DRIVEN.items()),"mux output assignment")
    # Independently evaluate the physical pin equations, including wiring.
    for key,vs,mode in product((0,1),repeat=3):
        env={"KEY_RAW7":key,"VGA_VSYNC_N":vs,"MAR_H7":mode}
        def nand(ref,a,b,y):
            env[plan[ref,y]]=1-(env[plan[ref,a]]&env[plan[ref,b]])
        env[plan["U105",6]]=1-env[plan["U105",5]]
        nand("U16",12,13,11)
        nand("U221",9,10,8)
        nand("U221",12,13,11)
        require(env[plan["U102",18]]==(vs if mode else key),"mux truth table mismatch")
    require(plan==PLAN,"unexpected allocation delta")

def validate_base(parts,pins,drivers):
    require(sum(r.startswith("U") for r in parts)==80,"wrong reference stage")
    require(len(parts)==242,"wrong component count")
    rows={(r[0],r[3]):r for r in audit(parts,pins)}
    for ref,unit,family in (("U16",4,"ACT00"),("U105",3,"HCT14")):
        row=rows[ref,unit]
        require(row[2]==family and row[4]=="free",f"{ref} section {unit} unavailable: {row}")
    require("ACT00" in parts["U221"],"raster NAND model mismatch")
    require("ACT273" in parts["U102"],"receiver model mismatch")
    require("ACT574" in parts["U34"],"MAR_H model mismatch")
    raw=pins["U105",4]
    require(raw.split("/")[-1]=="KEY_RAW7","raw column net")
    require(endpoints(pins,raw)=={("U105",4),("U102",18)},"raw column endpoints")
    require(drivers.get(raw)=={("U105",4)},"raw column driver")
    mode=pins["U34",12]
    require(mode=="MAR_H7" and drivers.get(mode)=={("U34",12)},"MAR_H7 source")
    require(("U13",6) in endpoints(pins,mode),"MAR_H7 jump target missing")
    sync="VGA_VSYNC_N"
    require(len(drivers.get(sync,set()))==1,"VSYNC driver count")
    require(next(iter(drivers[sync]))[0]=="U211","baseline VSYNC source")
    # New nets must be genuinely new; do not silently join a live signal.
    for net in DRIVEN:
        require(not any(n.split("/")[-1]==net for n in pins.values()),f"net name collision: {net}")
    validate_plan(PLAN)
    print("Existing MAR_H7 endpoints:",sorted(endpoints(pins,mode)))
    print("Existing VGA_VSYNC_N endpoints:",sorted(endpoints(pins,sync)))
    print("Existing KEY_RAW7 endpoints:",sorted(endpoints(pins,raw)))
    # Per added path: 2 gate inputs to MAR_H7, 1 to VSYNC, one
    # replacement sink for raw key. Count pin loads, not pF signoff.
    print("Planned sink delta MAR_H7 +2, VSYNC +1, raw key 0")
    print("PASS U16D and U105C physically unused in actual 80-IC netlist")
    print("PASS proposed U221C/D plus reserved U221A/B; 69 IC projection, not actual schematic")
    print("PASS all 8 mux input combinations with allocated pins")

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("netlist",type=Path)
    ap.add_argument("report",type=Path)
    a=ap.parse_args()
    parts,pins,drivers=read(a.netlist)
    validate_base(parts,pins,drivers)
    for key,value in ((("U16",12),"LIVE"),(("U105",6),"LIVE"),
                      (("U102",18),"GND"),(("U34",12),"MAR_H6"),
                      (("U16",11),"SYNC_TERM_N")):
        try:
            validate_base(parts,pins|{key:value},drivers)
        except ValueError:
            pass
        else:
            raise ValueError(f"missed occupied pin or wrong endpoint {key}")
    for key,value in ((("U221",13),"KEY_TERM_N"),(("U105",5),"VGA_VSYNC_N"),
                      (("U102",18),"SYNC_TERM_N")):
        try:
            validate_plan(PLAN|{key:value})
        except (ValueError,KeyError):
            pass
        else:
            raise ValueError(f"missed mux mutation {key}")
    a.report.parent.mkdir(parents=True,exist_ok=True)
    with a.report.open("w",newline="",encoding="utf-8") as out:
        w=csv.writer(out)
        w.writerow(("reference","pin","proposed_net","scope"))
        for (ref,pin),net in sorted((PLAN|RASTER).items()):
            w.writerow((ref,pin,net,"compact_raster_proposed" if ref=="U221" else "existing_package_rewire_proposed"))
    print("PASS eight negative controls; no pin wiring or physical timing qualification")
if __name__=="__main__":
    main()
