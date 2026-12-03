"""80-IC cumulative candidate: move keyboard reset release U106A to U7B.
Generate separate hierarchy; audit real XML against the 81-IC reference.
"""
import argparse
from pathlib import Path
from collections import Counter
import build_rev9_divider as divider
import build_rev10_keyboard_interface as keyboard
import rev10_direct_store_candidate as direct
from verify_rev9_integrated import read, require
from rev10_spare_inventory import audit, nc

TARGET={13:"RUN_N",12:"+5V",11:"PH3",10:"+5V",9:"KBD_INPUT_RUN_N"}
SOURCE={1:"RUN_N",2:"+5V",3:"PH3",4:"+5V",5:"KBD_INPUT_RUN_N"}

def generate(output):
    original_root=divider.component
    original_front=keyboard.component
    original_ports=keyboard.PORTS
    def root_component(ref,model,value,footprint,x,y,pins,nets,height,project):
        if ref=="U7":
            require(model=="SN74ACT74D","wrong U7 model")
            require(tuple(nets.get(p) for p in (13,12,11,10,9,8))==("GND","GND","GND","+5V",None,None),"U7B occupied")
            nets={**nets,**TARGET}
        return original_root(ref,model,value,footprint,x,y,pins,nets,height,project)
    def front_component(ref,model,value,footprint,x,y,pins,nets,height,project):
        if ref=="U106":
            require(model=="SN74ACT74D" and all(nets.get(p)==v for p,v in SOURCE.items()),"U106 changed")
            return []
        if ref=="C106":
            require(value=="100nF","wrong C106")
            return []
        return original_front(ref,model,value,footprint,x,y,pins,nets,height,project)
    try:
        divider.component=root_component
        keyboard.component=front_component
        keyboard.PORTS={k:v for k,v in original_ports.items() if k!="PH3"}
        keyboard.PORTS["KBD_INPUT_RUN_N"]="input"
        direct.generate(output)
        sheet=output/(keyboard.FRONTEND+".kicad_sch")
        source=sheet.read_text(encoding="utf-8")
        source=source.replace("RUN_N, PH1, PH3, FRAME_CLK","RUN_N, PH1, KBD_INPUT_RUN_N, FRAME_CLK")
        source=source.replace("C101–C106 nos ICs","C101–C105 nos ICs")
        sheet.write_text(source,encoding="utf-8",newline="\n")
    finally:
        divider.component=original_root
        keyboard.component=original_front
        keyboard.PORTS=original_ports

def normalize_reference(base):
    """The original reset is sheet-local; the relocated reset must be global.

    Accept only this one intentional scope change, with exact old endpoints
    and driver. Never normalize any other net or candidate net.
    """
    parts,pins,drivers=base
    signal=pins.get(("U106",5))
    print("Reference U106 pins:", {p:pins.get(("U106",p)) for p in SOURCE})
    require(signal=="KBD_INPUT_RUN_N" or signal=="Interface ativa do teclado/KBD_INPUT_RUN_N",
            f"unexpected original reset net: {signal!r}")
    require({k for k,v in pins.items() if v==signal}=={("U106",5),("U102",1),("U103",1)},
            "original reset endpoints mismatch")
    require(drivers.get(signal)=={("U106",5)},"original reset driver mismatch")
    if signal=="KBD_INPUT_RUN_N":
        return base
    require("KBD_INPUT_RUN_N" not in pins.values() and "KBD_INPUT_RUN_N" not in drivers,
            "colliding global reset net")
    return (parts,{k:("KBD_INPUT_RUN_N" if v==signal else v) for k,v in pins.items()},
            {("KBD_INPUT_RUN_N" if k==signal else k):v for k,v in drivers.items()})

def compare(base,candidate):
    base=normalize_reference(base)
    bp,bn,bd=base
    cp,cn,cd=candidate
    removed={"U106","C106"}
    changed={("U7",p):v for p,v in TARGET.items()}
    require(bp.get("U106")==bp.get("U7")=="SN74ACT74D","wrong FF models")
    require(all(bn.get(("U106",p))==v for p,v in SOURCE.items()),f"source wiring mismatch: { {p:bn.get((\'U106\',p)) for p in SOURCE} }")
    require(tuple(bn.get(("U7",p)) for p in (13,12,11,10))==("GND","GND","GND","+5V"),"target inputs occupied")
    require(all(nc(bn.get(("U7",p))) for p in (9,8)),"target outputs occupied")
    require(set(bp)-set(cp)==removed and not set(cp)-set(bp),"component delta")
    require(all(bp[k]==v for k,v in cp.items()),"part model changed")
    for key in set(bn)|set(cn):
        if key[0] in removed:
            require(key not in cn,"removed pin present")
            continue
        want=changed.get(key,bn.get(key))
        got=cn.get(key)
        require(got==want or (nc(got) and nc(want)),f"unexpected pin delta {key}: {got} != {want}")
    for k,v in changed.items():
        require(cn.get(k)==v,f"missing relocated pin {k}")
    for sig in ("PH3","RUN_N","KBD_INPUT_RUN_N"):
        before={k for k,v in bn.items() if v==sig}
        after={k for k,v in cn.items() if v==sig}
        expected={k for k in before if k[0]!="U106"}|{k for k,v in changed.items() if v==sig}
        require(after==expected and len(before)==len(after),f"load delta {sig}")
    require(bd.get("KBD_INPUT_RUN_N")=={("U106",5)} and cd.get("KBD_INPUT_RUN_N")=={("U7",9)},"reset driver")
    require({k for k,v in cn.items() if v=="KBD_INPUT_RUN_N"}=={("U7",9),("U102",1),("U103",1)},"reset destinations")
    for sig in set(bd)|set(cd):
        if sig=="KBD_INPUT_RUN_N" or nc(sig): continue
        require(bd.get(sig)==cd.get(sig),f"driver delta {sig}")
    free=Counter(row[0] for row in audit(bp,bn) if row[4]=="free")
    require(free["U7"]==free["U106"]==1,"spare reference mismatch")
    del free["U7"],free["U106"]
    require(free==Counter(row[0] for row in audit(cp,cn) if row[4]=="free"),"spare inventory delta")
    require(len(bp)==244 and len(cp)==242,"reference count")
    require(sum(r.startswith("U") for r in cp)==80,"IC count")
    require(sum(r.startswith("C") for r in cp)==94,"capacitor count")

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
        for key,value in ((("U7",13),"POR_N"),(("U7",11),"FRAME_CLK"),(("U7",12),"GND"),(("U7",9),"PH3"),(("U102",1),"RUN_N"),(("U7",6),"BAD_MAR_H")):
            try:
                compare(base,(parts,pins|{key:value},drivers))
            except ValueError: pass
            else: raise ValueError(f"missed mutation {key}")
        print("PASS 81 -> 80 ICs, 244 -> 242 references, 94 capacitors")
        print("PASS U106A -> U7B, identical PH3/RUN_N pin loads, same reset sinks, all other pins/drivers unchanged, six negative controls")
        print("No timing, shared-package switching, power-up or fabrication approval")
if __name__=="__main__":
    main()
