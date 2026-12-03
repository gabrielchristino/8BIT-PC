"""Separate 70-IC PH3 redistribution candidate on PH0 INIT reference.

Repurpose U201 channel A; preserve decoder and master clocks. Shared scan
clock covers four FF inputs including U47B; do not short buffer outputs.
"""
import argparse
from pathlib import Path
import build_rev9_divider as divider
import rev10_keyboard_reset_candidate as keyboard
import rev10_registered_flags_candidate as flags
import rev10_flags_ph0_init_candidate as ph0
from rev10_flags_clock_reset_audit import branch
from rev10_spare_inventory import nc
from verify_rev9_integrated import read,require
from itertools import product

DELTA={("U201",14):"PH3_AUX",("U208",11):"SCAN_CLK_B",
       ("J2",4):"PH3_AUX",("U7",11):"PH3_AUX"}

def generate(output):
    orig_component=divider.component
    orig_target=keyboard.TARGET
    orig_delta,orig_global=flags.DELTA,flags.GLOBAL
    def component(ref,model,value,footprint,x,y,pins,nets,height,project):
        if ref=="J2":
            require(nets.get(4)=="PH3","unexpected J2 phase")
            nets={**nets,4:"PH3_AUX"}
        return orig_component(ref,model,value,footprint,x,y,pins,nets,height,project)
    try:
        require(orig_target[11]=="PH3","unexpected keyboard reset phase")
        divider.component=component
        keyboard.TARGET={**orig_target,11:"PH3_AUX"}
        flags.DELTA={**orig_delta,("U201",14):"PH3_AUX",("U208",11):"SCAN_CLK_B"}
        flags.GLOBAL=orig_global|{"PH3_AUX"}
        ph0.generate(output)
    finally:
        divider.component=orig_component
        keyboard.TARGET=orig_target
        flags.DELTA,flags.GLOBAL=orig_delta,orig_global

def compare(base,candidate,verbose=True):
    bp,bn,bd=base
    cp,cn,cd=candidate
    require(bp==cp and len(cp)==222 and sum(r.startswith("U") for r in cp)==70,"component delta")
    require(sum(r.startswith("C") for r in cp)==84,"capacitor count")
    source,sinks,_,_=branch(base,"SCAN_CLK_A")
    require(source=={("U201",14)} and sinks=={("U208",11)},"reference scan A topology")
    old_a=bn["U201",14]
    require(bn["U7",11]==bn["J2",4]=="PH3","reference PH3 consumers")
    require(bn["U208",3]=="PH0" and bn["U213",1]=="FLAGS_MR_N","latest reference required")
    for key in set(bn)|set(cn):
        want=DELTA.get(key,bn.get(key))
        got=cn.get(key)
        require(want==got or (nc(want) and nc(got)),f"unexpected pin {key}: {got} != {want}")
    for key,want in DELTA.items(): require(cn.get(key)==want,f"missing delta {key}")
    for net in set(bd)|set(cd):
        if nc(net) or net in (old_a,"PH3_AUX"): continue
        require(bd.get(net,set())==cd.get(net,set()),f"driver delta {net}")
    require(old_a not in cn.values(),"orphan scan A")
    expected={
      "PH3":({("U2",9)},{("U107",6),("U201",6),("U201",8),("U3",2),("U4",6)},50),
      "PH3_AUX":({("U201",14)},{("J2",4),("U7",11)},28),
      "SCAN_CLK_B":({("U201",12)},{("U208",11),("U209",3),("U209",11),("U47",11)},42),
    }
    for net,want in expected.items():
        actual=branch(candidate,net)
        require(actual[:3]==want,f"branch delta {net}: {actual[:3]}")
        if verbose: print(net,actual[:3],"pF proxy")
    require(cn["U201",6]==cn["U201",8]=="PH3","buffer source altered")
    require(cn["U201",1]==cn["U201",19]=="GND","buffer not enabled")
    require(cn["U7",13]=="RUN_N" and cn["U7",12]=="+5V" and cn["U7",10]=="+5V","keyboard release FF")
    if verbose: print("PASS 70 ICs, 222 refs, 84 caps; four pin changes only; CPU PH3 decode unchanged")

def keyboard_reset_budget():
    # Relative phase skew allocation 21 ns includes ACT74 phase Q range,
    # independent ACT244 range and branch route mismatch. Conservative
    # for a direct and a buffered branch; not a measured bound.
    skew=21
    qmax=13
    route=5
    reserve=1
    ff_guard=3.5 # recovery engineering guard, not datasheet limit
    mr_removal=2
    # RUN Q at FRAME -> PH3 U7B; U7B Q -> next FRAME / PH1 ACT273.
    stage=96-skew-qmax-route-ff_guard-reserve
    frame=64-skew-qmax-route-mr_removal-reserve
    ph1=96-skew-qmax-route-mr_removal-reserve
    require((stage,frame,ph1)==(52.5,22,54),"reset budget")
    n=0
    for s0,s1,q0,q1,r0,r1 in product((-21,0,21),(-21,0,21),(0,13),(0,13),(0,5),(0,5)):
        require(96+s0-q0-r0>=ff_guard+reserve,"RUN -> release aperture")
        require(64+s1-q1-r1>=mr_removal+reserve,"release -> FRAME aperture")
        require(96+s1-q1-r1>=mr_removal+reserve,"release -> PH1 aperture")
        n+=1
    require(n==144,"envelope coverage")
    require(64-45-qmax-route-mr_removal-reserve<0,"late reset negative")
    print("PASS",n,"conditional keyboard-reset event combinations; RUN -> PH3 / FRAME / PH1 margins",stage,frame,ph1)
    print("OPEN: U7B recovery, reset assertion during RUN fall, actual scan load/skew and full keyboard/CPU timed equivalence")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--generate",type=Path)
    p.add_argument("--compare",nargs=2,type=Path)
    a=p.parse_args()
    if a.generate: generate(a.generate)
    if a.compare:
        base,candidate=map(read,a.compare)
        compare(base,candidate)
        keyboard_reset_budget()
        parts,pins,drivers=candidate
        for key,net in ((("U7",11),"PH3"),(("U208",11),"PH4"),(("J2",4),"PH3"),
                        (("U201",6),"PH4"),(("U4",6),"PH3_AUX"),(("U107",6),"PH3_AUX")):
            try: compare(base,(parts,pins|{key:net},drivers),False)
            except ValueError as exc: print("PASS PH3 distribution negative",key,str(exc))
            else: raise ValueError(f"missed mutation {key}")
        print("PASS six PH3 connectivity negative controls")
if __name__=="__main__": main()
