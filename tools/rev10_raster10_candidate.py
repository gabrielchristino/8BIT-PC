"""Generate a separate 67-IC raster10 candidate, not a released board.

Microchip DS20005022C (2016), figures 2/20, pp. 23-24:
SST39SF020A-55-4I-NHE, 256KiB, 55ns, PLCC32; A17 pin 30.
https://ww1.microchip.com/downloads/en/DeviceDoc/20005022C.pdf
Reference 70 stays unchanged. Timing/electrical/layout qualification open.
"""
import argparse
from pathlib import Path
from xml.etree import ElementTree as ET
import build_rev9_integrated as cpu
import build_rev9_divider as divider
import build_rev10_mainboard as board
import build_rev10_video_raster as raster
import build_rev10_video_output as output
import build_rev10_keyboard_interface as keyboard
import rev10_six_mux_candidate as prior
import rev10_raster10_gate_plan as gate
import rev10_raster10_clock_plan as clock
from rev10_spare_inventory import nc
from rev10_ic_budget import audit
from verify_rev9_integrated import read,require

G,V="GND","+5V"
FLASH="SST39SF020A-55-4I-NHE"
FP="Package_LCC:PLCC-32_11.4x14.0mm_P1.27mm"
SUPERVISOR="MCP100T-475I/TT"
SUPERVISOR_FP="Package_TO_SOT_SMD:SOT-23"
REMOVE={"U208","U209","U222","C208","C209","C222"}
A=(*cpu.FLASH_A,30)
D=cpu.FLASH_D
RD=(3,4,7,8,13,14,17,18)
RQ=(2,5,6,9,12,15,16,19)
Q=("Q0_LINE","Q1_H_CARRY","V_LOAD_N","Q3_V_CARRY","Q4_V_CARRY",
   "Q5_HSYNC","Q6_VSYNC","VGA_VISIBLE")
LUT=tuple(f"LUT_D{i}" for i in range(8))
GLOBAL={"PH0","PH2","PH1_PROBE","RELEASE_CLK","SAMPLE_CLK","RST_B_N",
        "Q5_HSYNC","VISIBLE_A","VISIBLE_B"}
# Final maps after all existing cumulative builders have run.
DELTA={
 # U59 D bondout (DS11187F pp1,8): reset=1, VDD=2, VSS=3.
 ("U59",2):V,("U59",3):G,
 ("J2",2):"PH1_PROBE",
 **{("U201",p):n for p,(out,n,dst) in clock.CHANNELS.items()},
 **{("U201",out):dst for p,(out,n,dst) in clock.CHANNELS.items()},
 ("U202",3):"RELEASE_CLK",("U202",11):"RELEASE_CLK",
 ("U203",14):"H0",
 ("U204",7):Q[1],("U204",10):V,
 ("U205",7):Q[0],("U205",10):V,
 ("U206",7):Q[0],("U206",10):Q[3],
 ("U207",7):Q[0],("U207",10):Q[4],
 **{(f"U{i}",p):G for i in range(203,208) for p in range(3,7)},
 **{(f"U{i}",15):None for i in range(203,208)},
 **{("U212",p):n for p,n in zip(A,tuple(f"H{i}" for i in range(8))+tuple(f"V{i}" for i in range(10)),strict=True)},
 **{("U212",p):n for p,n in zip(D,LUT,strict=True)},
 ("U213",1):"RST_B_N",("U213",11):"SAMPLE_CLK",
 **{("U213",p):n for p,n in zip(RD,LUT,strict=True)},
 **{("U213",p):n for p,n in zip(RQ,Q,strict=True)},
 ("U221",1):Q[0],("U221",2):V,("U221",3):"H_LOAD_N",
 ("U221",4):Q[6],("U221",5):V,("U221",6):"VGA_VSYNC_N",
 ("U105",13):Q[5],("U105",12):"VGA_HSYNC_N",
 **{k:n for k,n in gate.PARK.items() if k[0]=="U47"},
 ("U48",12):Q[7],("U48",13):V,("U48",11):"VISIBLE_A",
 ("U49",11):Q[7],("U49",10):V,("U49",9):V,("U49",8):"VISIBLE_B",
 **{(r,p):n for r,n in (("U301","VISIBLE_A"),("U302","VISIBLE_B")) for p in (2,5,10,13)},
}
# Keep H_LOAD_N/V_LOAD_N on the existing counter pins. U202 is the
# same two-stage independent POR release; no RUN connection is added.
NEW_DRIVERS={
 **{("U201",out):dst for out,_,dst in clock.CHANNELS.values()},
 ("U203",14):"H0",
 **{("U212",p):n for p,n in zip(D,LUT,strict=True)},
 **{("U213",p):n for p,n in zip(RQ,Q,strict=True)},
 ("U221",3):"H_LOAD_N",("U221",6):"VGA_VSYNC_N",
 ("U105",12):"VGA_HSYNC_N",("U48",11):"VISIBLE_A",("U49",8):"VISIBLE_B",
}
def updated(ref,nets):
    return {**nets,**{p:n for (r,p),n in DELTA.items() if r==ref}}

def generate(dest):
    old_rcomp=raster.component
    old_kcomp=keyboard.component
    old_dcomp=divider.component
    old_render=cpu.Sheet.render
    supervisor="MCP100-475DI/TO"
    old_parts=raster.VIDEO_PARTS
    old_rports=raster.PORTS
    old_kports=keyboard.PORTS
    old_oports=output.PORTS
    old_odev=output.output_devices
    old_tables=board.write_library_tables
    flash_part=cpu.Part(cpu.symbol_pins(
        {**cpu.port(A,cpu.bus("A",18)),22:"CE#",24:"OE#",31:"WE#"},
        cpu.port(D,cpu.bus("DQ")), {16:"VSS",32:"VDD"},(1,)),FP,29.21)

    def rcomp(ref,model,value,footprint,x,y,pins,nets,height,project):
        if ref in REMOVE:
            return []
        if ref=="U212":
            model=value=FLASH
            footprint,pins,height=flash_part.footprint,flash_part.pins,flash_part.height
        return old_rcomp(ref,model,value,footprint,x,y,pins,updated(ref,nets),height,project)

    def kcomp(ref,model,value,footprint,x,y,pins,nets,height,project):
        return old_kcomp(ref,model,value,footprint,x,y,pins,updated(ref,nets),height,project)

    def dcomp(ref,model,value,footprint,x,y,pins,nets,height,project):
        return old_dcomp(ref,model,value,footprint,x,y,pins,updated(ref,nets),height,project)

    def render(sheet,*args,**kwargs):
        original=sheet.parts
        old_supervisor=cpu.PARTS[supervisor]
        has_u59=any(r=="U59" for r,m,v,n in original)
        sheet.parts=[(r,SUPERVISOR,SUPERVISOR,updated(r,n)) if r=="U59"
                     else (r,m,v,updated(r,n)) if r in ("U47","U48","U49") else (r,m,v,n)
                     for r,m,v,n in original]
        try:
            if has_u59:
                require(any(r=="U59" and m==supervisor for r,m,v,n in original),
                        "U59 model drift")
                require({p:name for p,name,*_ in old_supervisor.pins}==
                        {1:"RESET#",2:"VSS",3:"VDD"},"historical U59 symbol drift")
                corrected=tuple(({2:3,3:2}.get(p,p),*rest)
                                for p,*rest in old_supervisor.pins)
                require(SUPERVISOR not in cpu.PARTS,"candidate supervisor symbol collision")
                cpu.PARTS[SUPERVISOR]=cpu.Part(corrected,SUPERVISOR_FP,
                                               old_supervisor.height)
            return old_render(sheet,*args,**kwargs)
        finally:
            if has_u59:
                cpu.PARTS.pop(SUPERVISOR,None)
            cpu.PARTS[supervisor]=old_supervisor
            sheet.parts=original

    def odev():
        for r,m,n,x,y,v in old_odev():
            yield r,m,updated(r,n),x,y,v

    def tables(dest,libs,fps,**kw):
        return old_tables(dest,libs,(*fps,"Package_LCC"),**kw)

    try:
        raster.component=rcomp
        keyboard.component=kcomp
        divider.component=dcomp
        cpu.Sheet.render=render
        raster.VIDEO_PARTS={**old_parts,FLASH:flash_part}
        raster.PORTS=old_rports|GLOBAL|{"H_LOAD_N","V_LOAD_N"}
        keyboard.PORTS={**old_kports,Q[5]:"input","VGA_HSYNC_N":"output"}
        output.PORTS=old_oports|{"VISIBLE_A","VISIBLE_B"}
        output.output_devices=odev
        board.write_library_tables=tables
        prior.generate(dest)
    finally:
        raster.component=old_rcomp
        keyboard.component=old_kcomp
        divider.component=old_dcomp
        cpu.Sheet.render=old_render
        raster.VIDEO_PARTS=old_parts
        raster.PORTS=old_rports
        keyboard.PORTS=old_kports
        output.PORTS=old_oports
        output.output_devices=old_odev
        board.write_library_tables=old_tables
    p=dest/"rev10_video_raster.kicad_sch"
    s=p.read_text()
    s=s.replace("Contagem em PH4 anterior e captura em PH3. LUT 128 KiB.",
                "Contagem em PH4 e captura em PH2. LUT 256 KiB.")
    s=s.replace("Reset de vídeo por POR_N com liberação em PH1.",
                "Reset de vídeo por POR_N com liberação em PH0.")
    p.write_text(s)
    p=dest/"rev10_video_output.kicad_sch"
    p.write_text(p.read_text().replace("Apagamento por VGA_VISIBLE.","Apagamento por VISIBLE_A/B."))

def local(n):
    return n.split("/")[-1] if n else n

def compare(base,cand,verbose=True):
    gate.baseline(base)
    clock.check(base,clock.CHANNELS,clock.SINKS,False)
    bp,bn,bd=base
    cp,cn,cd=cand
    want={r:v for r,v in bp.items() if r not in REMOVE}
    want["U212"]=FLASH
    want["U59"]=SUPERVISOR
    require(cp==want and len(cp)==218 and sum(r.startswith("U") for r in cp)==67
            and sum(r.startswith("C") for r in cp)==81,"component delta 70 -> 67")
    for key in set(bn)|set(cn)|set(DELTA):
        if key[0] in REMOVE:
            require(key not in cn,f"removed endpoint {key}")
            continue
        got=cn.get(key)
        if key in DELTA:
            target=DELTA[key]
            require(nc(got) if target is None else local(got)==target,
                    f"changed pin {key}: {got} != {target}")
        else:
            # H_LOAD_N / V_LOAD_N retain their net names; permit only
            # these explicitly promoted labels to change scope.
            target=bn.get(key)
            require(got==target or (nc(got) and nc(target)) or
                    (local(target) in ("H_LOAD_N","V_LOAD_N") and got==local(target)),
                    f"unrelated pin {key}: {got} != {target}")
    # Derive driver endpoints from the unchanged reference plus explicit
    # new outputs. Check both membership and unique net ownership.
    expected={}
    for sig,ends in bd.items():
        if nc(sig): continue
        for key in ends:
            if key[0] not in REMOVE and key not in DELTA:
                expected[key]=cn[key]
    for key,sig in NEW_DRIVERS.items():
        require(local(cn[key])==sig,f"driver signal {key}")
        expected[key]=cn[key]
    actual={k:n for n,ends in cd.items() if not nc(n) for k in ends}
    require(actual==expected,"driver endpoint delta")
    for sig in set(NEW_DRIVERS.values()):
        names={n for n in cn.values() if local(n)==sig}
        require(len(names)==1,f"ambiguous net {sig}")
        n=next(iter(names))
        require(cd.get(n)=={k for k,v in NEW_DRIVERS.items() if v==sig},
                f"driver ownership {sig}")
    for sig,sinks in clock.SINKS.items():
        names={n for n in cn.values() if local(n)==sig}
        require(len(names)==1,f"clock scope {sig}")
        n=next(iter(names))
        require({k for k,v in cn.items() if v==n}-cd[n]==sinks,f"clock endpoints {sig}")
    for sig,sinks in (
        ("VGA_HSYNC_N",gate.OUTPUTS["VGA_HSYNC_N"][1]),
        ("VGA_VSYNC_N",gate.OUTPUTS["VGA_VSYNC_N"][1]),
        ("VGA_VISIBLE",{("TP203",1),("U48",12),("U49",11)}),
        ("VISIBLE_A",{("U301",p) for p in (2,5,10,13)}),
        ("VISIBLE_B",{("U302",p) for p in (2,5,10,13)}),
    ):
        require({k for k,v in cn.items() if v==sig}-cd[sig]==sinks,f"video endpoints {sig}")
    if verbose:
        print("PASS 70 -> 67 ICs, 224 -> 218 refs, 84 -> 81 caps")
        print("PASS exact pin and driver delta, split blanking, native VSYNC mux, ATX/CPU/SRAM retained")

def rom(dest):
    # Independent word generation for the exported active-low V_LOAD_N.
    data=bytearray()
    for y in range(1024):
        for x in range(256):
            data.append(int(x>=198) | (int(x%16==15)<<1) |
                (int(not(x>=198 and y>=524))<<2) | (int(y%16==15)<<3) |
                (int(y%256==255)<<4) | (int(163<=x<187)<<5) |
                (int(490<=y<492)<<6) | (int(x<159 and y<480)<<7))
    require(len(data)==262144,"Flash capacity")
    dest.write_bytes(data)
    print("PASS 262144-byte raster ROM with active-low V_LOAD_N")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--generate",type=Path)
    p.add_argument("--compare",nargs=2,type=Path)
    p.add_argument("--rom",type=Path)
    a=p.parse_args()
    if a.generate: generate(a.generate)
    if a.rom: rom(a.rom)
    if a.compare:
        base,cand=map(read,a.compare)
        compare(base,cand)
        root=ET.parse(a.compare[1]).getroot()
        chips,_=audit(root)
        require(sum(chips.values())==67,"strict 67 IC budget")
        flash=next(c for c in root.findall("./components/comp") if c.get("ref")=="U212")
        require(flash.findtext("footprint")==FP,"Flash footprint")
        u59=next(c for c in root.findall("./components/comp") if c.get("ref")=="U59")
        require(u59.findtext("footprint")==SUPERVISOR_FP,"U59 SOT-23 footprint")
        parts,pins,drivers=cand
        for key,net in (
            (("U212",30),"GND"),(("U213",11),"PH3"),(("U213",1),"RUN_N"),
            (("U105",13),"GND"),(("U221",13),"KEY_TERM_N"),(("U301",2),"VGA_VISIBLE"),
            (("U202",3),"PH1"),(("U40",20),"GND"),(("U42",11),"PH4"),
        ):
            try: compare(base,(parts,pins|{key:net},drivers),False)
            except ValueError as e: print("PASS negative",key,str(e))
            else: raise ValueError(f"missed negative {key}")
        print("PASS 9 connectivity negatives; fabrication BLOCKED")
        for key,net in ((("U59",2),G),(("U59",3),V)):
            try: compare(base,(parts,pins|{key:net},drivers),False)
            except ValueError as e: print("PASS U59 rail negative",key,str(e))
            else: raise ValueError(f"missed U59 negative {key}")
        print("PASS candidate67 U59 exact two-pin supply correction")
        try: compare(base,(parts|{"U59":"MCP100-475DI/TO"},pins,drivers),False)
        except ValueError as e: print("PASS U59 historical model negative",str(e))
        else: raise ValueError("missed historical U59 model")

if __name__=="__main__":
    main()
