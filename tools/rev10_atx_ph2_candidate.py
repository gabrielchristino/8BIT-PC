"""Generate isolated 72-IC ATX logic candidate over flags70-por-ce.

Retain U55/U58 and the local supervisor placeholder. No PSU, supervisor,
layout, electrical or fabrication approval. All original pin changes explicit.
"""
import argparse
from pathlib import Path
import build_rev9_integrated as cpu
import build_rev10_keyboard_interface as keyboard
import rev10_sram_por_ce_candidate as prior
from build_rev9_divider import uid
from verify_rev9_integrated import read, require
from rev10_spare_inventory import nc

V,G="+5V","GND"
RING_A={("U1",4),("U1",13),("U2",1),("U2",13)}
RING_B={("U3",1),("U3",13),("U8",1),("U8",13)}
OLD={**dict.fromkeys(RING_A|RING_B,"POR_N"),
     ("U8",2):"RESET_REQ_N",
     ("U105",9):G,("U105",8):None,("U105",11):G,("U105",10):None,
     ("U54",10):"EXEC_ALLOW",("U54",12):G,("U54",13):G,("U54",11):None}
DELTA={**dict.fromkeys(RING_A,"ATX_POR_A_N"),
       **dict.fromkeys(RING_B,"ATX_POR_B_N"),
       ("U8",2):"ATX_REQ_N",
       ("U105",9):"ATX_PG_RAW",("U105",8):"ATX_PG_BAD",
       ("U105",11):"ATX_PG_BAD",("U105",10):"ATX_PG_CLEAN",
       ("U54",10):"ATX_ADMIT",("U54",12):"ATX_PG_CLEAN",
       ("U54",13):"ATX_FAULT_N",("U54",11):"ATX_PERMIT"}
FF={1:"POR_N",2:V,3:"ATX_PG_BAD",4:V,5:None,6:"ATX_FAULT_N",7:G,
    8:None,9:"ATX_QUAL",10:V,11:"PH2",12:"ATX_PERMIT",13:"ATX_POR_B_N",14:V}
AND={1:"RESET_REQ_N",2:"ATX_QUAL",3:"ATX_REQ_N",
     4:"EXEC_ALLOW",5:"ATX_QUAL",6:"ATX_ADMIT",7:G,
     9:"POR_N",10:V,8:"ATX_POR_A_N",12:"POR_N",13:V,11:"ATX_POR_B_N",14:V}
ADDED={"U230":"SN74ACT74D","U231":"SN74ACT08D","C230":"100nF","C231":"100nF",
       "R60":"47k","J60":"ATX PWR_OK (signal only)"}
PINS={"U230":FF,"U231":AND,"C230":{1:V,2:G},"C231":{1:V,2:G},
      "R60":{1:"ATX_PG_RAW",2:G},"J60":{1:"ATX_PG_RAW",2:G,3:None}}
DRIVERS={"ATX_PG_BAD":{("U105",8)},"ATX_PG_CLEAN":{("U105",10)},
         "ATX_PERMIT":{("U54",11)},"ATX_FAULT_N":{("U230",6)},
         "ATX_QUAL":{("U230",9)},"ATX_REQ_N":{("U231",3)},
         "ATX_ADMIT":{("U231",6)},"ATX_POR_A_N":{("U231",8)},
         "ATX_POR_B_N":{("U231",11)}}

def same(got,want):
    return got==want or (nc(got) and nc(want))

def screen(base):
    p,n,d=base
    require(len(p)==222 and sum(k.startswith("U") for k in p)==70,"baseline count")
    require(not set(ADDED)&set(p),"new reference collision")
    for k,v in OLD.items():
        require(same(n.get(k),v),f"baseline pin drift {k}: {n.get(k)}")
    require(p["U55"]=="SN74ACT74D" and p["U58"]=="CDC328AD","clock/POR baseline")
    require(p["U105"]=="SN74HCT14DR" and p["U54"]=="SN74ACT08D","gate models")
    require({k for k,v in n.items() if v=="POR_N"}==RING_A|RING_B|{("U55",9),("U202",1),("U202",13)},"POR endpoints")
    require({k for k,v in n.items() if v=="RAM_CE_N"}=={("U55",8),("U40",20)},"CE path")
    require(n["U59",1]=="POWER_GOOD_N","supervisor baseline")
    require({k for k,v in n.items() if v=="PH2"}=={("U2",5),("U2",12),("J2",3)},"PH2 endpoints")
    require(not {v for v in DELTA.values() if v.startswith("ATX_")}&set(n.values()),"ATX net collision")

def generate(output):
    old_clock,old_sram,old_front=cpu.build_clock_sheet,cpu.build_sram_sheet,keyboard.component
    def clock(*a,**kw):
        s=old_clock(*a,**kw)
        s.add("U230","SN74ACT74D",{k:v for k,v in FF.items() if v is not None})
        s.add("U231","SN74ACT08D",AND.copy())
        s.add("R60","Resistor",PINS["R60"].copy(),"47k")
        s.add("J60","Header3",{1:"ATX_PG_RAW",2:G},ADDED["J60"])
        return s
    def sram(*a,**kw):
        s=old_sram(*a,**kw)
        for ref,model,value,nets in s.parts:
            if ref=="U54":
                for key,v in OLD.items():
                    if key[0]==ref: require(same(nets.get(key[1]),v),f"occupied {key}")
                nets.update({pin:v for (r,pin),v in DELTA.items() if r==ref})
        return s
    def front(ref,model,value,footprint,x,y,pins,nets,height,project):
        if ref!="U105":
            return old_front(ref,model,value,footprint,x,y,pins,nets,height,project)
        for key,v in OLD.items():
            if key[0]==ref: require(same(nets.get(key[1]),v),f"occupied {key}")
        nets={**nets,**{pin:v for (r,pin),v in DELTA.items() if r==ref}}
        lines=old_front(ref,model,value,footprint,x,y,pins,nets,height,project)
        return [l.replace("(label ","(global_label ",1).replace('" (at ','" (shape passive) (at ',1)
                if l.startswith('(label "ATX_') else l for l in lines]
    try:
        cpu.build_clock_sheet=clock
        cpu.build_sram_sheet=sram
        keyboard.component=front
        prior.generate(output)
    finally:
        cpu.build_clock_sheet=old_clock
        cpu.build_sram_sheet=old_sram
        keyboard.component=old_front
    # Root labels are emitted by the integrated generator after the
    # divider components. Replace only the UUID-bound existing labels.
    root=output/"rev10_mainboard.kicad_sch"
    lines=root.read_text(encoding="utf-8").splitlines()
    for ref,pin in sorted(RING_A|RING_B|{("U8",2)}):
        marker=str(uid(f"{ref}:{pin}:net"))
        found=[i for i,l in enumerate(lines) if marker in l]
        require(len(found)==1,f"root label missing {ref}.{pin}")
        i=found[0]
        before=f'"{OLD[ref,pin]}"'
        require(before in lines[i] and lines[i].startswith("(global_label "),f"root label drift {ref}.{pin}")
        lines[i]=lines[i].replace(before,f'"{DELTA[ref,pin]}"',1)
    root.write_text("\n".join(lines)+"\n",encoding="utf-8")

def compare(base,cand,verbose=True):
    screen(base)
    bp,bn,bd=base
    cp,cn,cd=cand
    require(cp==bp|ADDED,"component delta")
    require(len(cp)==228 and sum(k.startswith("U") for k in cp)==72
            and sum(k.startswith("C") for k in cp)==86,"physical counts")
    want={**bn,**DELTA,**{(r,p):v for r,ns in PINS.items() for p,v in ns.items()}}
    for k in set(want)|set(cn):
        require(same(cn.get(k),want.get(k)),f"unexpected pin {k}: {cn.get(k)} != {want.get(k)}")
    expected={n:d for n,d in bd.items() if not nc(n)}
    expected.update(DRIVERS)
    require(expected=={n:d for n,d in cd.items() if not nc(n)},"unexpected driver delta")
    require({k for k,v in cn.items() if v=="POR_N"}=={("U55",9),("U202",1),("U202",13),("U230",1),("U231",9),("U231",12)},"POR root")
    require({k for k,v in cn.items() if v=="ATX_POR_A_N"}==RING_A|{("U231",8)},"POR A")
    require({k for k,v in cn.items() if v=="ATX_POR_B_N"}==RING_B|{("U231",11),("U230",13)},"POR B")
    require({k for k,v in cn.items() if v=="RAM_CE_N"}=={("U55",8),("U40",20)},"CE independence")
    if verbose:
        print("PASS exact 17 original pin changes; 72 ICs / 228 refs / 86 caps")
        print("PASS ATX PH2 retention, 50/42/50pF POR proxies, continuous master clock; CE unchanged")
        print("BLOCKED U59 placeholder, PWR_OK interface/partial power, POR/clock margins, actual PSU and fabrication")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--generate",type=Path)
    p.add_argument("--compare",nargs=2,type=Path)
    a=p.parse_args()
    if a.generate: generate(a.generate)
    if a.compare:
        b,c=map(read,a.compare)
        compare(b,c)
        parts,pins,drivers=c
        for key,net in ((("U230",11),"PH1"),(("U230",1),"RUN_N"),
                        (("U105",9),G),(("U8",2),"RESET_REQ_N"),
                        (("U54",10),"EXEC_ALLOW"),(("U40",20),G),
                        (("U1",4),"POR_N"),(("U231",12),G)):
            try: compare(b,(parts,pins|{key:net},drivers),False)
            except ValueError as exc: print("PASS negative",key,str(exc))
            else: raise ValueError(f"missed mutation {key}")
        print("PASS eight pin mutations")
if __name__=="__main__": main()
