"""Generate and audit cumulative AND + single STORE candidate (82 ICs).

Compare against the independently audited AND-only netlist, not a synthetic
baseline. Preserve U41, SRAM arbitration, phase clocks and all other pins.
"""
import argparse
from pathlib import Path
from collections import Counter
import build_rev9_integrated as cpu
import rev10_and_consolidation as and_candidate
from verify_rev9_integrated import read, require
from rev10_spare_inventory import audit, nc

def generate(output):
    original=cpu.build_sram_sheet
    def sram(*args,**kwargs):
        sheet=original(*args,**kwargs)
        parts={ref:(model,value,nets) for ref,model,value,nets in sheet.parts}
        require(parts["U42"][:2]==parts["U43"][:2],"register mismatch")
        for bit,pin in enumerate(cpu.REG_Q):
            require(parts["U42"][2][pin]==f"STORE_NEXT{bit}","unexpected U42 output")
            require(parts["U43"][2][pin]==f"STORE{bit}","unexpected U43 output")
            parts["U42"][2][pin]=f"STORE{bit}"
        sheet.parts=[part for part in sheet.parts if part[0]!="U43"]
        return sheet
    try:
        cpu.build_sram_sheet=sram
        and_candidate.generate(output)
    finally:
        cpu.build_sram_sheet=original

def compare(base,candidate):
    bp,bn,bd=base
    cp,cn,cd=candidate
    removed={"U43","C43"}
    changed={("U42",pin):f"STORE{bit}" for bit,pin in enumerate(cpu.REG_Q)}
    require(set(bp)-set(cp)==removed and not set(cp)-set(bp),"wrong removal")
    require(all(bp[ref]==value for ref,value in cp.items()),"part changed")
    for key in set(bn)|set(cn):
        if key[0] in removed:
            require(key not in cn,"removed pin present")
            continue
        want=changed.get(key,bn.get(key))
        got=cn.get(key)
        require(got==want or (nc(got) and nc(want)),f"unexpected pin change {key}: {got} != {want}")
    for bit,(q,d,buf) in enumerate(zip(cpu.REG_Q,cpu.REG_D,cpu.DRV_A,strict=True)):
        sig=f"STORE{bit}"
        old=f"STORE_NEXT{bit}"
        require({key for key,v in bn.items() if v==old}=={("U42",q),("U43",d)},f"original stage {bit}")
        require({key for key,v in bn.items() if v==sig}=={("U43",q),("U41",buf)},f"original STORE {bit}")
        require({key for key,v in cn.items() if v==sig}=={("U42",q),("U41",buf)},f"candidate STORE {bit}")
        require(cd.get(sig)=={("U42",q)} and old not in cd and old not in cn.values(),f"driver {bit}")
    for sig in set(bd)|set(cd):
        if sig.startswith("STORE_NEXT") or sig in {f"STORE{i}" for i in range(8)} or nc(sig):
            continue
        require(bd.get(sig)==cd.get(sig),f"unexpected driver change {sig}")
    require(cn.get(("U42",11))=="PH4" and cn.get(("U42",1))=="GND","capture/OE changed")
    require(all(bd[f"DQ{i}"]==cd[f"DQ{i}"] for i in range(8)),"DQ drivers changed")
    require(Counter(row[0] for row in audit(bp,bn) if row[4]=="free")==Counter(row[0] for row in audit(cp,cn) if row[4]=="free"),"spare inventory changed")
    require(len(bp)==248 and len(cp)==246,"physical count")
    require(sum(ref.startswith("U") for ref in cp)==82,"IC count")
    require(sum(ref.startswith("C") for ref in cp)==96,"capacitor count")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--generate",type=Path)
    p.add_argument("--compare",nargs=2,type=Path)
    a=p.parse_args()
    if a.generate:
        generate(a.generate)
    if a.compare:
        baseline,candidate=map(read,a.compare)
        compare(baseline,candidate)
        for key,value in ((("U42",cpu.REG_Q[0]),"STORE1"),(("U42",11),"FRAME_CLK"),(("U42",1),"STORE_OE_N")):
            parts,pins,drivers=candidate
            try:
                compare(baseline,(parts,pins|{key:value},drivers))
            except ValueError:
                pass
            else:
                raise ValueError(f"missed mutation {key}")
        print("PASS 83 -> 82 ICs, 248 -> 246 references, 96 capacitors")
        print("PASS eight direct STORE paths, unchanged DQ drivers, PH4/OE, all other pins, three negative controls")
        print("No physical timing or fabrication approval")

if __name__=="__main__":
    main()
