"""Generate cumulative 81-IC direct STORE candidate without altering baseline.

Compare the exported KiCad XML against the independently audited 82-IC
candidate. Verify all DQ pins, OE ownership and removal of the eight STORE nets.
"""
import argparse
from pathlib import Path
from collections import Counter
import build_rev9_integrated as cpu
import rev10_single_store_candidate as single
from verify_rev9_integrated import read, require
from rev10_spare_inventory import audit, nc

def generate(output):
    # Apply after the single-STORE generator has made its changes, by
    # wrapping its call to the mainboard generator. The previous generator
    # verifies U42/U43 before removing U43, so modifying U42 earlier is unsafe.
    mainboard=single.and_candidate.mainboard
    original_mainboard=mainboard.generate
    def final_generate(*args,**kwargs):
        original_sram=cpu.build_sram_sheet
        def sram(*a,**kw):
            sheet=original_sram(*a,**kw)
            parts={ref:(model,value,nets) for ref,model,value,nets in sheet.parts}
            require("U43" not in parts and "U17" not in parts,"unexpected stage")
            require(parts["U42"][2][1]=="GND","unexpected U42 OE")
            require(parts["U42"][2][11]=="PH4","unexpected U42 clock")
            require(parts["U41"][2][1]==parts["U41"][2][19]=="STORE_OE_N","unexpected U41 OE")
            for bit,(q,ain,yout) in enumerate(zip(cpu.REG_Q,cpu.DRV_A,cpu.DRV_Y,strict=True)):
                require(parts["U42"][2][q]==parts["U41"][2][ain]==f"STORE{bit}","unexpected STORE path")
                require(parts["U41"][2][yout]==f"DQ{bit}","unexpected DQ path")
                parts["U42"][2][q]=f"DQ{bit}"
            parts["U42"][2][1]="STORE_OE_N"
            sheet.parts=[part for part in sheet.parts if part[0]!="U41"]
            return sheet
        try:
            cpu.build_sram_sheet=sram
            original_mainboard(*args,**kwargs)
        finally:
            cpu.build_sram_sheet=original_sram
    try:
        mainboard.generate=final_generate
        single.generate(output)
    finally:
        mainboard.generate=original_mainboard

def compare(base,candidate):
    bp,bn,bd=base
    cp,cn,cd=candidate
    removed={"U41","C41"}
    changed={("U42",pin):f"DQ{bit}" for bit,pin in enumerate(cpu.REG_Q)}
    changed["U42",1]="STORE_OE_N"
    require(set(bp)-set(cp)==removed and not set(cp)-set(bp),"wrong component delta")
    require(all(bp[ref]==value for ref,value in cp.items()),"part model changed")
    for key in set(bn)|set(cn):
        if key[0] in removed:
            require(key not in cn,"removed pin present")
            continue
        want=changed.get(key,bn.get(key))
        got=cn.get(key)
        require(got==want or (nc(got) and nc(want)),f"unexpected pin delta {key}: {got} != {want}")
    for key,value in changed.items():
        require(cn.get(key)==value,f"missing changed pin {key}")
    for bit,(q,a,y,ram) in enumerate(zip(cpu.REG_Q,cpu.DRV_A,cpu.DRV_Y,cpu.RAM_D,strict=True)):
        dq=f"DQ{bit}"
        old=f"STORE{bit}"
        require({key for key,v in bn.items() if v==old}=={("U42",q),("U41",a)},f"original STORE {bit}")
        require(old not in cn.values() and old not in cd,f"residual STORE {bit}")
        require({key for key,v in bn.items() if v==dq}=={("U40",ram),("U41",y),("U51",a)},f"original DQ {bit}")
        require({key for key,v in cn.items() if v==dq}=={("U40",ram),("U42",q),("U51",a)},f"candidate DQ {bit}")
        require(bd.get(dq)=={("U40",ram),("U41",y)},f"original driver {bit}")
        require(cd.get(dq)=={("U40",ram),("U42",q)},f"candidate driver {bit}")
    require({key for key,v in bn.items() if v=="STORE_OE_N"}=={("U46",6),("U41",1),("U41",19)},"original OE fanout")
    require({key for key,v in cn.items() if v=="STORE_OE_N"}=={("U46",6),("U42",1)},"candidate OE fanout")
    require(bd.get("STORE_OE_N")==cd.get("STORE_OE_N")=={("U46",6)},"OE driver")
    for sig in set(bd)|set(cd):
        if sig in {f"{prefix}{i}" for prefix in ("STORE","DQ") for i in range(8)} or nc(sig):
            continue
        require(bd.get(sig)==cd.get(sig),f"unexpected driver delta {sig}")
    require(cn.get(("U42",11))=="PH4","clock changed")
    require(Counter(row[0] for row in audit(bp,bn) if row[4]=="free")==Counter(row[0] for row in audit(cp,cn) if row[4]=="free"),"spare inventory changed")
    require(len(bp)==246 and len(cp)==244,"physical count")
    require(sum(ref.startswith("U") for ref in cp)==81,"IC count")
    require(sum(ref.startswith("C") for ref in cp)==95,"capacitor count")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--generate",type=Path)
    p.add_argument("--compare",nargs=2,type=Path)
    a=p.parse_args()
    if a.generate:
        generate(a.generate)
    if a.compare:
        base,candidate=map(read,a.compare)
        compare(base,candidate)
        parts,pins,drivers=candidate
        mutations=[
            (parts,pins|{("U42",1):"GND"},drivers),
            (parts,pins|{("U42",cpu.REG_Q[0]):"DQ1"},drivers),
            (parts,pins|{("U42",11):"FRAME_CLK"},drivers),
            (parts,pins,drivers|{"DQ0":drivers["DQ0"]|{("U30",cpu.REG_Q[0])}}),
            (parts,pins|{("U51",cpu.DRV_A[0]):"STORE0"},drivers),
        ]
        for i,mutant in enumerate(mutations):
            try:
                compare(base,mutant)
            except ValueError:
                pass
            else:
                raise ValueError(f"missed mutation {i}")
        print("PASS 82 -> 81 ICs, 246 -> 244 references, 95 capacitors")
        print("PASS all 8 DQ loads/drivers, OE fanout 2 -> 1, PH4, unchanged arbitration and five negative controls")
        print("No physical timing, power-up or fabrication approval")

if __name__=="__main__":
    main()
