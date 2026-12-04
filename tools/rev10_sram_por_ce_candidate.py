"""Separate flags70-ph1dist candidate: U55B /Q -> U40 /CE.
No new FF or FRAME consumer; U47B remains assigned to raster flags.
Candidate only, not power-fail signoff.
"""
import argparse
from pathlib import Path
import build_rev9_integrated as cpu
import rev10_flags_ph1_distribution_candidate as ph1
from rev10_spare_inventory import nc
from verify_rev9_integrated import read,require

CE="RAM_CE_N"
DELTA={("U55",8):CE,("U40",20):CE}

def screen(data):
    parts,pins,drivers=data
    require(len(parts)==222 and sum(r.startswith("U") for r in parts)==70,"reference count")
    require(parts.get("U55")=="SN74ACT74D","POR FF model")
    require("CY7C199" in parts.get("U40",""),"SRAM model")
    for pin,net in ((9,"POR_N"),(10,"+5V"),(11,"CLK_CAPTURE"),(12,"POR_STAGE"),(13,"POWER_GOOD_N")):
        require(pins.get(("U55",pin))==net,"U55B pin "+str(pin))
    require(nc(pins.get(("U55",8))),"complementary POR output occupied")
    require(pins.get(("U40",20))=="GND","legacy CE not grounded")
    require(pins.get(("U40",22))=="RAM_OE_N" and pins.get(("U40",27))=="RAM_WE_N","SRAM control topology")
    require(pins.get(("U47",9))=="FLAGS_MR_N" and pins.get(("U47",11))=="SCAN_CLK_B" and
            pins.get(("U47",13))=="RST_B_N" and pins.get(("U213",1))=="FLAGS_MR_N","raster U47B allocation")
    require(pins.get(("U42",11))=="V_CLK" and pins.get(("J2",2))=="RELEASE_CLK","not cumulative PH1 reference")
    require(CE not in pins.values() and CE not in drivers,"CE net collision")

def generate(output):
    old_clock,old_sram=cpu.build_clock_sheet,cpu.build_sram_sheet
    def clock(*args,**kwargs):
        sheet=old_clock(*args,**kwargs)
        found=False
        for ref,model,value,nets in sheet.parts:
            if ref=="U55":
                require(model=="SN74ACT74D" and nets.get(8) is None and nets.get(9)=="POR_N","U55B output occupied")
                nets[8]=CE
                found=True
        require(found,"missing U55")
        return sheet
    def sram(*args,**kwargs):
        sheet=old_sram(*args,**kwargs)
        found=False
        for ref,model,value,nets in sheet.parts:
            if ref=="U40":
                require(nets.get(20)=="GND","U40 CE unexpected")
                nets[20]=CE
                found=True
        require(found,"missing U40")
        return sheet
    try:
        cpu.build_clock_sheet=clock
        cpu.build_sram_sheet=sram
        ph1.generate(output)
    finally:
        cpu.build_clock_sheet=old_clock
        cpu.build_sram_sheet=old_sram

def compare(base,candidate,verbose=True):
    screen(base)
    bp,bn,bd=base
    cp,cn,cd=candidate
    require(bp==cp and sum(r.startswith("C") for r in cp)==84,"BOM delta")
    for key in set(bn)|set(cn)|set(DELTA):
        want=DELTA.get(key,bn.get(key))
        got=cn.get(key)
        require(want==got or (nc(want) and nc(got)),f"unexpected pin {key}: {got} != {want}")
    expected={n:d for n,d in bd.items() if not nc(n)}
    expected[CE]={("U55",8)}
    require(expected=={n:d for n,d in cd.items() if not nc(n)},"unexpected driver delta")
    require({k for k,v in cn.items() if v==CE}==set(DELTA),"CE endpoints")
    if verbose:
        print("PASS exact two-pin delta U55.8 -> U40.20; no new IC, FRAME sink or supervisor sink")
        print("PASS U47B remains assigned to video FLAGS_MR_N; 70 ICs / 222 refs / 84 caps")
        print("BLOCKED physical assertion, complementary output loading, SRAM CE access and interrupted write timing")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--generate",type=Path)
    p.add_argument("--compare",nargs=2,type=Path)
    a=p.parse_args()
    if a.generate:
        generate(a.generate)
    if a.compare:
        base,cand=map(read,a.compare)
        compare(base,cand)
        parts,pins,drivers=cand
        for key,net in ((("U40",20),"GND"),(("U55",8),"POR_N"),(("U47",11),"FRAME_CLK"),
                        (("U47",9),"RAM_CE_N"),(("U40",27),"GND"),(("U102",11),"RAM_CE_N")):
            try:
                compare(base,(parts,pins|{key:net},drivers),False)
            except ValueError as exc:
                print("PASS negative",key,str(exc))
            else:
                raise ValueError("missed pin mutation "+str(key))
        bp,bn,bd=base
        try:
            screen((bp,bn|{("U55",8):"ALREADY_USED"},bd))
        except ValueError as exc:
            print("PASS occupied output negative",str(exc))
        else:
            raise ValueError("missed occupied complementary output")
if __name__=="__main__":
    main()
