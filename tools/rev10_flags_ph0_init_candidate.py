"""Separate 70-IC PH0 INIT candidate; preserve PH3-reset reference.

Only U208.3 changes from FRAME_CLK to PH0. No new components or other
clock changes. Audit exported XML independently from generator.
"""
import argparse
from pathlib import Path
import rev10_flags_ph3_reset_candidate as reset
import rev10_registered_flags_candidate as flags
from rev10_spare_inventory import nc
from rev10_flags_clock_reset_audit import branch
from verify_rev9_integrated import read,require

def generate(output):
    old_delta,old_global=flags.DELTA,flags.GLOBAL
    require(old_delta.get(("U208",3))=="FRAME_CLK","unexpected INIT clock")
    try:
        flags.DELTA={**old_delta,("U208",3):"PH0"}
        flags.GLOBAL=old_global|{"PH0"}
        reset.generate(output)
    finally:
        flags.DELTA,flags.GLOBAL=old_delta,old_global

def compare(base,candidate,verbose=True):
    bp,bn,bd=base
    cp,cn,cd=candidate
    require(bp==cp and len(cp)==222 and sum(r.startswith("U") for r in cp)==70,"component delta")
    require(sum(r.startswith("C") for r in cp)==84,"capacitor count")
    require(bn.get(("U208",3))=="FRAME_CLK","reference INIT clock")
    require(cn.get(("U208",3))=="PH0","candidate INIT clock")
    require(cn.get(("U208",1))=="RST_B_N" and cn.get(("U208",2))=="+5V","INIT reset/data")
    require(cn.get(("U213",1))=="FLAGS_MR_N","PH3 reset lost")
    for key in set(bn)|set(cn):
        want="PH0" if key==("U208",3) else bn.get(key)
        got=cn.get(key)
        require(want==got or (nc(want) and nc(got)),f"unexpected pin {key}: {got} != {want}")
    for sig in set(bd)|set(cd):
        if nc(sig): continue
        require(bd.get(sig,set())==cd.get(sig,set()),f"driver delta {sig}")
    for sig,source,expected,pf in (
        ("PH0",{("U1",5)},{("J2",1),("U1",12),("U208",3)},36),
        ("FRAME_CLK",{("U3",9)},{("U103",11),("U45",11),("U8",3),("U8",11)},44)):
        actual=branch(candidate,sig)
        require(actual[:3]==(source,expected,pf),f"unexpected topology {sig}: {actual[:3]}")
        if verbose: print(sig,actual[:3],"pF proxy")
    if verbose: print("PASS 70 ICs, 222 refs, 84 capacitors; only U208.3 moved to PH0")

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
        for key,net in ((("U208",3),"FRAME_CLK"),(("U208",3),"PH3"),
                        (("U208",1),"RUN_N"),(("U213",1),"POR_N"),
                        (("U103",11),"PH0")):
            try: compare(base,(parts,pins|{key:net},drivers),False)
            except ValueError as exc: print("PASS PH0 connectivity negative",key,str(exc))
            else: raise ValueError(f"missed pin mutation {key}")
        print("PASS five PH0 connectivity negative controls")
if __name__=="__main__": main()
