"""Separate 70-IC candidate with independent registered terminal flags.

Keep the compact69 reference untouched. Only the listed pins may change.
No electrical qualification or fabrication approval.
"""
import argparse
from pathlib import Path
import rev10_compact_raster_candidate as compact
import build_rev9_integrated as cpu
import build_rev10_video_raster as raster
import build_rev10_keyboard_interface as keyboard
from rev10_spare_inventory import nc
from verify_rev9_integrated import read,require

V,G="+5V","GND"
REG="CD74ACT273M96"
GLOBAL={"INIT","LINE_N","H_LOAD_N","V0_FLAG","V1_FLAG","V2_FLAG","V_FULL"}
# External gate allocation; exact unused pins only.
EXTRA={
 ("U48",12):"INIT",("U48",13):"LINE_N",("U48",11):"H_LOAD_N",
 ("U49",11):"V0_FLAG",("U49",10):"V1_FLAG",("U49",9):"V2_FLAG",("U49",8):"V_FULL",
}
# Explicit connectivity delta against compact69. All other pins unchanged.
DELTA={
 ("U204",7):"H0_FLAG",("U204",10):V,
 ("U205",7):"LINE_EN",
 ("U206",7):"V_MID_EN",("U206",10):V,
 ("U207",7):"V_UPPER_EN",("U207",10):V,
 ("U208",3):"FRAME_CLK",("U208",5):"INIT",
 ("U203",9):"H_LOAD_N",("U204",9):"H_LOAD_N",
 ("U221",1):"H0_FLAG",("U221",2):"H1_FLAG",("U221",3):"LINE_N",
 ("U221",4):"LINE_EN",("U221",5):"V_FULL",
 ("U222",1):"H0_FLAG",("U222",2):"H1_FLAG",("U222",3):"LINE_EN",
 ("U222",4):"LINE_EN",("U222",5):"V0_FLAG",("U222",6):"V_MID_EN",
 ("U222",9):"V_MID_EN",("U222",10):"V1_FLAG",("U222",8):"V_UPPER_EN",
 ("U222",12):"INIT",("U222",13):"V_NOT_LAST",("U222",11):"V_LOAD_N",
 **EXTRA,
}
REGISTER={1:"RST_C_N",10:G,11:"RELEASE_CLK",20:V,
          3:"H_RCO_LOW",4:"H_RCO_HIGH",7:"V_RCO_LOW",8:"V_RCO_MID",13:"V_RCO_HIGH",
          14:G,17:G,18:G,2:"H0_FLAG",5:"H1_FLAG",6:"V0_FLAG",9:"V1_FLAG",12:"V2_FLAG",
          15:None,16:None,19:None}

def generate(output):
    orig_devices=compact.devices
    orig_external=compact.EXTERNAL
    orig_parts=raster.VIDEO_PARTS
    orig_sram=cpu.build_sram_sheet
    def devices():
        for ref,model,nets in orig_devices():
            yield ref,model,{**nets,**{p:n for (r,p),n in DELTA.items() if r==ref}}
        yield "U213",REG,REGISTER
    def sram(*args,**kwargs):
        sheet=orig_sram(*args,**kwargs)
        for ref,model,value,nets in sheet.parts:
            if ref in ("U48","U49"):
                updates={p:n for (r,p),n in EXTRA.items() if r==ref}
                output_pin=11 if ref=="U48" else 8
                require(all(nets.get(p)==(None if p==output_pin else G) for p in updates),
                        f"{ref} spare gate not parked")
                nets.update(updates)
        return sheet
    try:
        compact.devices=devices
        compact.EXTERNAL=orig_external|GLOBAL
        raster.VIDEO_PARTS={**orig_parts,REG:cpu.Part(keyboard.REGISTER_PINS,cpu.SO20,26.67)}
        cpu.build_sram_sheet=sram
        compact.generate(output)
    finally:
        compact.devices=orig_devices
        compact.EXTERNAL=orig_external
        raster.VIDEO_PARTS=orig_parts
        cpu.build_sram_sheet=orig_sram

def local(n):
    return n.split("/")[-1] if n else n

def matches(got,want):
    if want is None: return nc(got)
    if want in GLOBAL or want in (V,G,"FRAME_CLK"): return got==want
    return local(got)==want

def compare(base,candidate):
    bp,bn,bd=base
    cp,cn,cd=candidate
    require(len(bp)==220 and sum(r.startswith("U") for r in bp)==69,"wrong reference stage")
    require(set(cp)-set(bp)=={"U213","C213"} and not set(bp)-set(cp),"component delta")
    require(len(cp)==222 and sum(r.startswith("U") for r in cp)==70 and sum(r.startswith("C") for r in cp)==84,"candidate counts")
    require(all(cp[r]==v for r,v in bp.items()),"existing component values changed")
    require(cp["U213"]==REG and cp["C213"]=="100nF","new parts")
    require(cn["C213",1]==V and cn["C213",2]==G,"new decoupling")
    for key in set(bn)|set(cn):
        if key[0] in ("U213","C213"): continue
        got=cn.get(key)
        if key in DELTA:
            require(matches(got,DELTA[key]),f"changed pin {key}: {got} != {DELTA[key]}")
        else:
            want=bn.get(key)
            require(got==want or (nc(got) and nc(want)),f"unexpected pin delta {key}: {got} != {want}")
    for key,want in DELTA.items(): require(matches(cn.get(key),want),f"missing changed pin {key}")
    for p,want in REGISTER.items(): require(matches(cn.get(("U213",p)),want),f"register pin {p}")
    for (r,p),want in EXTRA.items():
        require(nc(bn.get((r,p))) if (r,p) in (("U48",11),("U49",8)) else bn.get((r,p))==G,
                f"reference gate {r}.{p} not unused")
    # Check exact driver and endpoint ownership for changed and newly
    # registered paths, including the cross-sheet gates.
    topology={
      "H_RCO_LOW":(("U203",15),{("U213",3)}),
      "H_RCO_HIGH":(("U204",15),{("U213",4)}),
      "V_RCO_LOW":(("U205",15),{("U213",7)}),
      "V_RCO_MID":(("U206",15),{("U213",8)}),
      "V_RCO_HIGH":(("U207",15),{("U213",13)}),
      "H0_FLAG":(("U213",2),{("U204",7),("U221",1),("U222",1)}),
      "H1_FLAG":(("U213",5),{("U221",2),("U222",2)}),
      "V0_FLAG":(("U213",6),{("U222",5),("U49",11)}),
      "V1_FLAG":(("U213",9),{("U222",10),("U49",10)}),
      "V2_FLAG":(("U213",12),{("U49",9)}),
      "LINE_N":(("U221",3),{("U48",13)}),
      "LINE_EN":(("U222",3),{("U205",7),("U222",4),("U221",4)}),
      "V_MID_EN":(("U222",6),{("U206",7),("U222",9)}),
      "V_UPPER_EN":(("U222",8),{("U207",7)}),
      "V_FULL":(("U49",8),{("U221",5)}),
      "V_NOT_LAST":(("U221",6),{("U222",13)}),
      "INIT":(("U208",5),{("U48",12),("U222",12)}),
      "H_LOAD_N":(("U48",11),{("U203",9),("U204",9)}),
      "V_LOAD_N":(("U222",11),{("U205",9),("U206",9),("U207",9)}),
    }
    for sig,(driver,sinks) in topology.items():
        names={n for n in cn.values() if local(n)==sig}
        require(len(names)==1,f"ambiguous net {sig}: {names}")
        name=next(iter(names))
        require(cd.get(name)=={driver},f"driver {sig}")
        require({k for k,n in cn.items() if n==name}==sinks|{driver},f"endpoints {sig}")
    # No change in driver sets for the rest of the system.
    affected={*topology,"H_NOT_LAST"}
    for sig in set(bd)|set(cd):
        if nc(sig) or local(sig) in affected: continue
        require(bd.get(sig,set())==cd.get(sig,set()),f"driver delta outside flags {sig}")
    for p in (1,2,3,4,5,6,8,9,10,11,12,13,7,14):
        require(bn.get(("U47",p))==cn.get(("U47",p)),f"SRAM WE package delta {p}")
    print("PASS compact69 -> flags70: 70 ICs, 222 references, 84 capacitors")
    print("PASS exact pin delta, flag ownership, cross-sheet endpoints, U47 and SRAM untouched except allocated free gates")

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
        for key,net in ((("U204",10),"GND"),(("U213",11),"PH4"),(("U213",1),"RUN_N"),
                        (("U213",7),pins["U203",15]),(("U49",9),"GND"),
                        (("U48",13),"GND"),(("U47",3),"PH4"),(("U208",3),"PH4")):
            try: compare(base,(parts,pins|{key:net},drivers))
            except ValueError: pass
            else: raise ValueError(f"missed pin mutation {key}")
        print("PASS eight flags70 connectivity negative controls")
if __name__=="__main__": main()
