"""Separate PH1 probe-only distribution candidate on flags70-ph4dist.

Move J2.2 to existing RELEASE_CLK; do not move U102 or SRAM control.
Promote only RELEASE_CLK from raster-local to global. No new IC.
"""
import argparse
from itertools import product
from pathlib import Path
import build_rev9_divider as divider
import rev10_registered_flags_candidate as flags
import rev10_flags_ph4_distribution_candidate as ph4
from rev10_flags_clock_reset_audit import branch,input_allowance,PCB_PF
from rev10_spare_inventory import nc
from verify_rev9_integrated import read,require

PROBE=("J2",2)
KBD=("U102",11)
PH1_SINKS={PROBE,KBD,("U2",2),("U201",11),("U48",5)}
RELEASE_SINKS={("U202",3),("U202",11),("U213",11)}

def screen(base,verbose=True):
    parts,pins,drivers=base
    require(len(parts)==222 and sum(r.startswith("U") for r in parts)==70,"reference count")
    require(branch(base,"PH1")[:3]==({("U1",9)},PH1_SINKS,54),"PH1 reference")
    require(branch(base,"RELEASE_CLK")[:3]==({("U201",9)},RELEASE_SINKS,36),"RELEASE reference")
    require(pins["U201",11]=="PH1" and pins["U102",11]=="PH1","direct PH1")
    require(pins["U42",11]=="V_CLK" and pins["J2",5]=="H_CLK","PH4 stage")
    require(pins["U7",11]=="PH3_AUX" and pins["U208",3]=="PH0","PH3/PH0 stage")
    require(pins["U213",1]=="FLAGS_MR_N","registered reset")
    all_sinks=PH1_SINKS|RELEASE_SINKS
    options={}
    for label,moved in (("reference",set()),("probe_only",{PROBE}),
                         ("keyboard_only",{KBD}),("both",{PROBE,KBD})):
        a,b=PH1_SINKS-moved,RELEASE_SINKS|moved
        require(not a&b and a|b==all_sinks,"endpoint conservation")
        options[label]=tuple(PCB_PF+sum(input_allowance(parts[r])[0] for r,p in group) for group in (a,b))
        if verbose: print(label,options[label],"pF proxy")
    require(options=={"reference":(54,36),"probe_only":(44,46),
                      "keyboard_only":(44,46),"both":(34,56)},"PH1 alternative budget")
    return options

def generate(output):
    old_component=divider.component
    old_global=flags.GLOBAL
    def component(ref,model,value,footprint,x,y,pins,nets,height,project):
        if ref=="J2":
            require(nets.get(2)=="PH1","unexpected PH1 probe")
            nets={**nets,2:"RELEASE_CLK"}
        return old_component(ref,model,value,footprint,x,y,pins,nets,height,project)
    try:
        divider.component=component
        flags.GLOBAL=old_global|{"RELEASE_CLK"}
        ph4.generate(output)
    finally:
        divider.component=old_component
        flags.GLOBAL=old_global

def compare(base,candidate,verbose=True):
    bp,bn,bd=base
    cp,cn,cd=candidate
    screen(base,False)
    require(bp==cp and sum(r.startswith("C") for r in cp)==84,"component delta")
    old_release=bn["U201",9]
    require(old_release.split("/")[-1]=="RELEASE_CLK","reference scope")
    require("RELEASE_CLK" not in bn.values() or old_release=="RELEASE_CLK","global collision")
    for key in set(bn)|set(cn):
        old=bn.get(key)
        want="RELEASE_CLK" if key==PROBE or old==old_release else old
        got=cn.get(key)
        require(want==got or (nc(want) and nc(got)),f"unexpected pin {key}: {got} != {want}")
    expected_drivers={("RELEASE_CLK" if n==old_release else n):d for n,d in bd.items() if not nc(n)}
    require(expected_drivers=={n:d for n,d in cd.items() if not nc(n)},"driver delta")
    require(branch(candidate,"PH1")[:3]==({("U1",9)},PH1_SINKS-{PROBE},44),"PH1 branch")
    require(branch(candidate,"RELEASE_CLK")[:3]==({("U201",9)},RELEASE_SINKS|{PROBE},46),"RELEASE branch")
    for sig in ("PH0","PH3","PH3_AUX","PH4","H_CLK","V_CLK","FRAME_CLK","POR_N","SCAN_CLK_B","RST_A_N","RST_B_N","RST_C_N","LOCAL_POR_N"):
        require(branch(base,sig)[:3]==branch(candidate,sig)[:3],f"unrelated branch {sig}")
    require(cn["U102",11]==cn["U2",2]==cn["U48",5]==cn["U201",11]=="PH1","critical PH1 endpoints")
    require(cn["U201",1]==cn["U201",19]=="GND","buffer enable")
    if verbose:
        print("PASS PH1 54 -> 44 pF; RELEASE_CLK 36 -> 46 pF proxy")
        print("PASS one moved endpoint; RELEASE_CLK global scope only; all other connectivity and 70 ICs/222 refs/84 caps preserved")

def sensitivity():
    # No physical capacitance claim: existing 10pF PCB allocation and
    # 8/8/10pF input proxies. External probe is a variable TOTAL header
    # allowance, not an extra 10pF added to the existing 10pF proxy.
    def load(pcb,probe):
        return pcb+34,pcb+26+probe
    assert load(10,10)==(44,46)
    n=0
    for pcb,probe in product((5,10,14),(0,5,10,14,15,20)):
        a,b=load(pcb,probe)
        print("PH1 load sensitivity",pcb,probe,a,b,"within proxy" if max(a,b)<=50 else "above reference")
        n+=1
    assert n==18 and load(10,14)==(44,50) and load(10,15)==(44,51)
    assert load(15,10)[1]>50 and load(17,0)[0]>50
    print("PASS 18 load sensitivities and three overload controls")
    print("OPEN: RELEASE_CLK is also used for reset synchronizers and registered flags; scope/probe loading must be qualified. No new critical clock path, but load and skew change; no physical signoff.")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--generate",type=Path)
    p.add_argument("--compare",nargs=2,type=Path)
    a=p.parse_args()
    if a.generate: generate(a.generate)
    if a.compare:
        base,candidate=map(read,a.compare)
        screen(base)
        compare(base,candidate)
        sensitivity()
        parts,pins,drivers=candidate
        mutants=[
            (pins|{PROBE:"PH1"},drivers),
            (pins|{KBD:"RELEASE_CLK"},drivers),
            (pins|{("U2",2):"RELEASE_CLK"},drivers),
            (pins|{("U48",5):"RELEASE_CLK"},drivers),
            (pins|{("U201",11):"PH3"},drivers),
            (pins|{("U213",11):"PH1"},drivers),
            (pins,drivers|{"RELEASE_CLK":{("U201",9),("U201",12)}}),
        ]
        for i,(mp,md) in enumerate(mutants):
            try: compare(base,(parts,mp,md),False)
            except ValueError as exc: print("PASS PH1 connectivity negative",i,str(exc))
            else: raise ValueError(f"missed PH1 mutation {i}")
        print("PASS seven connectivity negatives")
if __name__=="__main__": main()
