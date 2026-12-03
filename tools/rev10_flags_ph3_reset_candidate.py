"""Isolated flags70 candidate with ACT273 reset separated in PH3.

Preserve the already audited flags70 candidate and all master clocks.
Only U47B and U213 MR change; cross-sheet labels explicitly audited.
"""
import argparse
from pathlib import Path
import build_rev9_integrated as cpu
import rev10_registered_flags_candidate as flags
from rev10_spare_inventory import nc
from rev10_flags_clock_reset_audit import branch
from verify_rev9_integrated import read,require

TARGET={13:"RST_B_N",12:"+5V",11:"SCAN_CLK_B",10:"+5V",9:"FLAGS_MR_N",8:None}
DELTA={**{("U47",p):n for p,n in TARGET.items()},("U213",1):"FLAGS_MR_N"}
SCOPE={"RST_B_N","SCAN_CLK_B"}

def generate(output):
    old_sram=cpu.build_sram_sheet
    old_global,old_register=flags.GLOBAL,flags.REGISTER
    def sram(*args,**kwargs):
        sheet=old_sram(*args,**kwargs)
        found=False
        for ref,model,value,nets in sheet.parts:
            if ref=="U47":
                require(model=="SN74ACT74D","unexpected U47 model")
                require(tuple(nets.get(p) for p in (13,12,11,10,9,8))==
                        ("GND","GND","GND","+5V",None,None),"U47B occupied")
                nets.update(TARGET)
                found=True
        require(found,"missing U47")
        return sheet
    try:
        cpu.build_sram_sheet=sram
        flags.GLOBAL=old_global|SCOPE|{"FLAGS_MR_N"}
        flags.REGISTER={**old_register,1:"FLAGS_MR_N"}
        flags.generate(output)
    finally:
        cpu.build_sram_sheet=old_sram
        flags.GLOBAL=old_global
        flags.REGISTER=old_register

def normalize_base(data):
    parts,pins,drivers=data
    names={}
    for signal in SCOPE:
        src,sinks,_,_=branch(data,signal)
        expected=({("U201",5)},{("U204",1),("U207",1),("U208",1)}) if signal=="RST_B_N" else (
                  {("U201",12)},{("U209",3),("U209",11)})
        require((src,sinks)==expected,f"reference {signal} topology")
        name=pins[next(iter(src))]
        require(name==signal or name.split("/")[-1]==signal,f"scope {signal}")
        if name!=signal:
            require(signal not in pins.values() and signal not in drivers,f"collision {signal}")
            names[name]=signal
    return parts,{k:names.get(n,n) for k,n in pins.items()},{names.get(n,n):d for n,d in drivers.items()}

def compare(base,candidate,verbose=True):
    bp,bn,bd=normalize_base(base)
    cp,cn,cd=candidate
    require(bp==cp and len(cp)==222 and sum(r.startswith("U") for r in cp)==70,"component delta")
    require(sum(r.startswith("C") for r in cp)==84,"capacitor count")
    require(tuple(bn.get(("U47",p)) for p in (13,12,11,10))==
            ("GND","GND","GND","+5V"),"U47B inputs occupied")
    require(all(nc(bn.get(("U47",p))) for p in (8,9)),"U47B outputs occupied")
    for key in set(bn)|set(cn):
        want=DELTA.get(key,bn.get(key))
        got=cn.get(key)
        require(want==got or (nc(want) and nc(got)),f"unexpected pin {key}: {got} != {want}")
    for key,want in DELTA.items():
        got=cn.get(key)
        require(got==want or (nc(got) and nc(want)),f"missing changed pin {key}")
    expected={
        "RST_B_N":({("U201",5)},{("U204",1),("U207",1),("U208",1),("U47",13)},46),
        "SCAN_CLK_B":({("U201",12)},{("U209",3),("U209",11),("U47",11)},34),
        "RST_C_N":({("U201",3)},{("U208",10),("U209",4),("U209",13)},34),
        "FLAGS_MR_N":({("U47",9)},{("U213",1)},20),
    }
    for net,(driver,sinks,pf) in expected.items():
        actual=branch(candidate,net)
        require(actual[:3]==(driver,sinks,pf),f"reset/clock topology {net}: {actual[:3]}")
        if verbose: print(net,actual[:3],"pF proxy")
    for net in set(bd)|set(cd):
        if nc(net) or net=="FLAGS_MR_N": continue
        require(bd.get(net,set())==cd.get(net,set()),f"unexpected driver delta {net}")
    for p in (1,2,3,4,5,6,7,14):
        require(bn.get(("U47",p))==cn.get(("U47",p)),f"SRAM WE half changed {p}")
    if verbose: print("PASS 70 ICs, 222 refs, 84 capacitors; exact PH3 reset delta; SRAM WE half preserved")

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
        for key,net in ((("U47",11),"PH1"),(("U47",13),"RUN_N"),
                        (("U47",12),"GND"),(("U213",1),"RST_C_N"),
                        (("U47",3),"PH4"),(("U208",3),"PH3")):
            try: compare(base,(parts,pins|{key:net},drivers),False)
            except ValueError as exc: print("PASS negative",key,str(exc))
            else: raise ValueError(f"missed pin mutation {key}")
        print("PASS six PH3 reset connectivity negative controls")
if __name__=="__main__": main()
