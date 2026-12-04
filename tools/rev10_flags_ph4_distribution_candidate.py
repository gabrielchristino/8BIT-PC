"""Cumulative 70-IC PH4 distribution candidate; no fabrication approval.

Move only U42.11 to V_CLK and J2.5 to H_CLK. Promote the two previously
local raster clocks to global labels. Leave ring feedback and PC_STEP
direct, preserve reference candidate and previous audits.
"""
import argparse
from pathlib import Path
import build_rev9_divider as divider
import build_rev9_integrated as cpu
import rev10_registered_flags_candidate as flags
import rev10_flags_ph3_distribution_candidate as ph3
import rev10_ph4_distribution_plan as plan
from rev10_flags_clock_reset_audit import branch
from rev10_spare_inventory import nc
from verify_rev9_integrated import read,require

DELTA={("U42",11):"V_CLK",("J2",5):"H_CLK"}

def generate(output):
    old_component=divider.component
    old_render=cpu.Sheet.render
    old_global=flags.GLOBAL
    def component(ref,model,value,footprint,x,y,pins,nets,height,project):
        if ref=="J2":
            require(nets.get(5)=="PH4","unexpected diagnostic phase")
            nets={**nets,5:"H_CLK"}
        return old_component(ref,model,value,footprint,x,y,pins,nets,height,project)
    def render(sheet,*args,**kwargs):
        # Apply only after single/direct STORE generators checked the
        # original PH4 connection and completed the DQ/OE rewiring.
        stores=[nets for ref,model,value,nets in sheet.parts if ref=="U42"]
        if not stores:
            return old_render(sheet,*args,**kwargs)
        require(len(stores)==1,"STORE instance count")
        nets=stores[0]
        require(nets.get(11)=="PH4" and nets.get(1)=="STORE_OE_N","unexpected direct STORE")
        try:
            nets[11]="V_CLK"
            return old_render(sheet,*args,**kwargs)
        finally:
            nets[11]="PH4"
    try:
        divider.component=component
        cpu.Sheet.render=render
        flags.GLOBAL=old_global|{"H_CLK","V_CLK"}
        ph3.generate(output)
    finally:
        divider.component=old_component
        cpu.Sheet.render=old_render
        flags.GLOBAL=old_global

def compare(base,candidate,verbose=True):
    bp,bn,bd=base
    cp,cn,cd=candidate
    require(bp==cp and len(cp)==222 and sum(r.startswith("U") for r in cp)==70,"component delta")
    require(sum(r.startswith("C") for r in cp)==84,"capacitor count")
    plan.screen(base,False)
    # The raster clocks were local to one sheet. Only those two exact
    # names may change scope, never normalize unrelated net names.
    renamed={bn["U201",18]:"H_CLK",bn["U201",16]:"V_CLK"}
    require(len(renamed)==2 and all(n.split("/")[-1]==v for n,v in renamed.items()),"reference net names")
    require(all(n not in bn.values() or n in renamed for n in renamed.values()),"global collision")
    for key in set(bn)|set(cn):
        old=bn.get(key)
        want=DELTA.get(key,renamed.get(old,old))
        got=cn.get(key)
        require(want==got or (nc(want) and nc(got)),f"unexpected pin {key}: {got} != {want}")
    for key,want in DELTA.items(): require(cn.get(key)==want,f"missing delta {key}")
    want_drivers={}
    for n,d in bd.items():
        if not nc(n):
            name=renamed.get(n,n)
            require(name not in want_drivers,f"driver collision {name}")
            want_drivers[name]=d
    require(want_drivers=={n:d for n,d in cd.items() if not nc(n)},"unexpected driver delta")
    expected={
        "PH4":({("U3",5)},plan.PH4_SINKS-set(DELTA),50),
        "H_CLK":({("U201",18)},{("U203",2),("U204",2),("J2",5)},40),
        "V_CLK":({("U201",16)},{("U205",2),("U206",2),("U207",2),("U42",11)},48),
    }
    for name,want in expected.items():
        got=branch(candidate,name)
        require(got[:3]==want,f"branch {name}: {got[:3]} != {want}")
        if verbose: print(name,got[:3],"pF proxy")
    require(cn["U201",1]==cn["U201",19]=="GND","buffer not enabled")
    require(cn["U201",2]==cn["U201",4]=="PH4","buffer input")
    require(cn["U1",2]==cn["U3",12]==cn["U54",4]=="PH4","ring/PC feedback changed")
    require(cn["U42",1]=="STORE_OE_N","STORE OE")
    for bit,pin in enumerate(cpu.REG_Q):
        require(cd[f"DQ{bit}"]=={("U42",pin),("U40",cpu.RAM_D[bit])},"DQ ownership")
    if verbose: print("PASS 70 ICs, 222 refs, 84 capacitors; two moved endpoints; two global clock labels; all other connectivity preserved")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--generate",type=Path)
    p.add_argument("--compare",nargs=2,type=Path)
    a=p.parse_args()
    if a.generate: generate(a.generate)
    if a.compare:
        base,candidate=map(read,a.compare)
        compare(base,candidate)
        parts,pins,drivers=candidate
        mutants=[
            (pins|{("U42",11):"PH4"},drivers),
            (pins|{("U42",11):"H_CLK"},drivers),
            (pins|{("J2",5):"V_CLK"},drivers),
            (pins|{("U54",4):"V_CLK"},drivers),
            (pins|{("U1",2):"H_CLK"},drivers),
            (pins|{("U201",4):"PH3"},drivers),
            (pins,drivers|{"V_CLK":{("U201",16),("U201",18)}}),
            (pins|{("U42",1):"GND"},drivers),
        ]
        for i,(mp,md) in enumerate(mutants):
            try: compare(base,(parts,mp,md),False)
            except ValueError as exc: print("PASS PH4 connectivity negative",i,str(exc))
            else: raise ValueError(f"missed PH4 mutation {i}")
        print("PASS eight connectivity negatives; ideal raster replay and conditional timing separate")
        print("OPEN: STORE route <=2ns, PC/FRAME relative skew <=3ns, BUS valid <=116.4ns; load proxies, diagnostic probe, H/V relative skew and physical PCB unqualified")
if __name__=="__main__": main()
