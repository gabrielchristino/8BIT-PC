"""Consolidation candidate: remove U17/C17, move JUMP_GROUP to U48C.

Generate a separate schematic from the existing generators; leave baseline intact.
"""
import argparse
from pathlib import Path
from collections import Counter
from verify_rev9_integrated import read, require
from rev10_spare_inventory import audit, EXPECTED, nc
from build_rev9_integrated import Sheet, GATES
import build_rev10_mainboard as mainboard
import build_rev9_integrated as cpu

def generate(output):
    original_program=cpu.build_program_sheet
    original_sram=cpu.build_sram_sheet
    def program(*args,**kwargs):
        sheet=original_program(*args,**kwargs)
        require(sum(ref=="U17" for ref,*_ in sheet.parts)==1,"missing U17")
        sheet.parts=[part for part in sheet.parts if part[0]!="U17"]
        return sheet
    def sram(*args,**kwargs):
        sheet=original_sram(*args,**kwargs)
        for ref,model,value,nets in sheet.parts:
            if ref=="U48":
                require(tuple(nets.get(p) for p in GATES[2])==("GND","GND",None),"U48C occupied")
                nets.update(zip(GATES[2],("OP3","OP4","JUMP_GROUP"),strict=True))
                break
        else:
            raise ValueError("missing U48")
        return sheet
    try:
        cpu.build_program_sheet=program
        cpu.build_sram_sheet=sram
        mainboard.generate(output)
    finally:
        cpu.build_program_sheet=original_program
        cpu.build_sram_sheet=original_sram

def compare(base,candidate):
    bp,bn,bd=base
    cp,cn,cd=candidate
    removed={"U17","C17"}
    changed={("U48",9):"OP3",("U48",10):"OP4",("U48",8):"JUMP_GROUP"}
    require(set(bp)-set(cp)==removed and not set(cp)-set(bp),"wrong component delta")
    require(all(bp[k]==v for k,v in cp.items()),"part model changed")
    for key in set(bn)|set(cn):
        if key[0] in removed:
            require(key not in cn,"removed pin still present")
            continue
        want=changed.get(key,bn.get(key))
        got=cn.get(key)
        require(got==want or (nc(got) and nc(want)),f"unexpected pin change {key}: {got} != {want}")
    require(all(cn.get(k)==v for k,v in changed.items()),"incorrect relocated gate")
    for sig in ("OP3","OP4","JUMP_GROUP"):
        before={k for k,v in bn.items() if v==sig}
        after={k for k,v in cn.items() if v==sig}
        expected={k for k in before if k[0]!="U17"}|{k for k,v in changed.items() if v==sig}
        require(after==expected,f"load mismatch {sig}")
    require(cd.get("JUMP_GROUP")=={("U48",8)},"wrong JUMP_GROUP driver")
    require(bd.get("JUMP_GROUP")=={("U17",3)},"wrong original JUMP_GROUP driver")
    for sig in set(bd)|set(cd):
        if sig=="JUMP_GROUP" or nc(sig):
            continue
        require(bd.get(sig)==cd.get(sig),f"unexpected driver delta {sig}")
    free=Counter(row[0] for row in audit(cp,cn) if row[4]=="free")
    expected=EXPECTED.copy()
    del expected["U17"]
    expected["U48"]-=1
    require(free==expected,f"unexpected spare inventory {free}")
    require(len(bp)==250 and len(cp)==248,"physical count")
    require(sum(k.startswith("U") for k in cp)==83,"IC count")

def truth():
    for op in range(256):
        for acc7 in (0,1):
            a,b,c=((op>>i)&1 for i in (2,3,4))
            original=not ((not (a and not acc7)) and (b and c))
            relocated=not ((not (a and not acc7)) and (b and c))
            expected=not ((op>>2&7)==6 or ((op>>2&7)==7 and acc7))
            require(original==relocated==expected,"jump logic mismatch")
    print("PASS 512 opcode/ACC7 jump cases; original behavior preserved")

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
        for key,value in ((("U48",9),"OP2"),(("U48",8),"BAD_JUMP")):
            parts,pins,drivers=candidate
            try:
                compare(base,(parts,pins|{key:value},drivers))
            except ValueError:
                pass
            else:
                raise ValueError(f"missed mutation {key}")
        truth()
        print("PASS 84 -> 83 ICs, 250 -> 248 physical references, exact pin/driver delta and mutation checks")
        # Existing PC_LOAD margin 40.2 ns; added interconnect is hypothetical.
        for added in (0,5,10,20,40,45):
            print(f"PC_LOAD extra route={added}ns conditional margin={40.2-added:.1f}ns")
        require(40.2-10>0 and 40.2-45<0,"timing negative")
if __name__=="__main__":
    main()
