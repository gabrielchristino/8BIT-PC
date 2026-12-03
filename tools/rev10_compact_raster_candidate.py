"""Generate an isolated cumulative 69-IC compact-raster schematic candidate.

Logical connection candidate only. Clock branch skew, cascaded carry, DAC,
input mode compatibility and physical timing remain unqualified.
"""
import argparse
from pathlib import Path
from collections import Counter
import build_rev9_integrated as cpu
import build_rev10_video_raster as raster
import build_rev10_keyboard_interface as keyboard
import build_rev10_mainboard as mainboard
import rev10_keyboard_reset_candidate as prior
from rev10_sync_mux_allocation import PLAN, RASTER, DRIVEN, validate_base, validate_plan
from verify_rev9_integrated import read, require
from rev10_spare_inventory import nc, audit

V,G="+5V","GND"
FLASH=cpu.MPN_FLASH
AND="SN74ACT08D"
NAND="SN74ACT00DR"
EXTERNAL={"PH4","MAR_H7","KEY_RAW7","SYNC_MODE_N","SYNC_TERM_N","KEY_MUX7"}

def devices():
    # Same eight independent buffered branches as baseline, but PH4 count.
    # Reset groups distribute the five counters and four FF reset inputs.
    ins=("PH4","PH4","PH3","PH3","PH1","LOCAL_POR_N","LOCAL_POR_N","LOCAL_POR_N")
    outs=("H_CLK","V_CLK","SCAN_CLK_A","SCAN_CLK_B","RELEASE_CLK","RST_A_N","RST_B_N","RST_C_N")
    yield "U201",raster.DRIVER,{1:G,19:G,10:G,20:V,**dict(zip(cpu.DRV_A,ins)),**dict(zip(cpu.DRV_Y,outs))}
    yield "U202",raster.FF,raster.register_pair("RELEASE_CLK",
        ("POR_N",V,V,"POR_STAGE1_N",None),("POR_N","POR_STAGE1_N",V,"LOCAL_POR_N",None))
    # Natural terminal counts 0xFF / 0xFFF. ENT cascades, ENP is
    # H terminal for every vertical stage. No raw binary comparator.
    for ref,axis,base,pre,clk,reset,load,enp,ent,rco in (
        ("U203","H",0,9,"H_CLK","RST_A_N","H_LOAD_N",V,V,"H_RCO_LOW"),
        ("U204","H",4,3,"H_CLK","RST_B_N","H_LOAD_N",V,"H_RCO_LOW","H_RCO_HIGH"),
        ("U205","V",0,3,"V_CLK","RST_A_N","V_LOAD_N","H_RCO_HIGH",V,"V_RCO_LOW"),
        ("U206","V",4,15,"V_CLK","RST_A_N","V_LOAD_N","H_RCO_HIGH","V_RCO_LOW","V_RCO_MID"),
        ("U207","V",8,13,"V_CLK","RST_B_N","V_LOAD_N","H_RCO_HIGH","V_RCO_MID","V_RCO_HIGH"),
    ):
        yield ref,raster.COUNTER,{1:reset,2:clk,7:enp,8:G,9:load,10:ent,15:rco,16:V,
            **{3+i:V if pre>>i&1 else G for i in range(4)},
            **{p:f"{axis}{base+i}" if (axis=="H" and base+i!=0) or (axis=="V" and base+i<10) else None
               for i,p in enumerate((14,13,12,11))}}
    # INIT is captured by the same H count clock. At first count, LOAD
    # remains asserted and both counters preload; subsequent terminal wrap.
    yield "U208",raster.FF,{1:"RST_B_N",2:V,3:"H_CLK",4:V,5:"INIT",
        7:G,8:None,9:"VGA_HSYNC_N",10:"RST_C_N",11:"SCAN_CLK_A",12:"LUT_HS_N",13:V,14:V}
    yield "U209",raster.FF,raster.register_pair("SCAN_CLK_B",
        (V,"LUT_VS_N","RST_C_N","VGA_VSYNC_N",None),
        ("RST_C_N","LUT_VISIBLE",V,"VGA_VISIBLE",None))
    addr=[*(f"H{i}" for i in range(1,8)),*(f"V{i}" for i in range(10))]
    yield "U212",FLASH,{16:G,22:G,24:G,31:V,32:V,
        **dict(zip(cpu.FLASH_A,addr,strict=True)),
        **dict(zip(cpu.FLASH_D,("LUT_HS_N","LUT_VS_N","LUT_VISIBLE",None,None,None,None,None),strict=True))}
    yield "U221",NAND,{7:G,14:V,**{p:n for (r,p),n in (PLAN|RASTER).items() if r=="U221"}}
    yield "U222",AND,{7:G,14:V,1:"INIT",2:"H_NOT_LAST",3:"H_LOAD_N",
        4:"INIT",5:"V_NOT_LAST",6:"V_LOAD_N",9:G,10:G,8:None,12:G,13:G,11:None}

def generate(output):
    old_program=cpu.build_program_sheet
    old_front=keyboard.component
    old_kports=keyboard.PORTS
    old_rparts=raster.VIDEO_PARTS
    old_rports=raster.PORTS
    old_devices=raster.raster_devices
    old_render=mainboard.render_raster
    def program(*a,**kw):
        sheet=old_program(*a,**kw)
        for ref,model,value,nets in sheet.parts:
            if ref=="U16":
                require((nets.get(12),nets.get(13),nets.get(11))==(G,G,None),"U16D not free")
                nets.update({p:n for (r,p),n in PLAN.items() if r==ref})
        return sheet
    def frontend(ref,model,value,footprint,x,y,pins,nets,height,project):
        if ref in ("U102","U105"):
            nets=dict(nets)
            require(nets[18]=="KEY_RAW7" if ref=="U102" else nets.get(5)==G and nets.get(6) is None,
                    f"unexpected {ref} inputs")
            nets.update({p:n for (r,p),n in PLAN.items() if r==ref})
        return old_front(ref,model,value,footprint,x,y,pins,nets,height,project)
    def render(project,symbols):
        src=old_render(project,symbols)
        return src.replace("Raster VGA discreto","Raster VGA compacto LUT").replace(
            "Contagem em FRAME_CLK e captura em PH3.","Contagem em PH4 anterior e captura em PH3. LUT 128 KiB.")
    try:
        cpu.build_program_sheet=program
        keyboard.component=frontend
        keyboard.PORTS={**old_kports,"MAR_H7":"input","KEY_RAW7":"output","SYNC_MODE_N":"output","KEY_MUX7":"input"}
        raster.VIDEO_PARTS={**old_rparts,FLASH:cpu.PARTS[FLASH],AND:cpu.PARTS[AND]}
        raster.PORTS=old_rports|EXTERNAL
        raster.raster_devices=devices
        mainboard.render_raster=render
        prior.generate(output)
    finally:
        cpu.build_program_sheet=old_program
        keyboard.component=old_front
        keyboard.PORTS=old_kports
        raster.VIDEO_PARTS=old_rparts
        raster.PORTS=old_rports
        raster.raster_devices=old_devices
        mainboard.render_raster=old_render

def compare(base,candidate):
    bp,bn,bd=base
    cp,cn,cd=candidate
    validate_base(bp,bn,bd)
    expected={r:(m,n) for r,m,n in devices()}
    require(len(expected)==12,"compact raster package count")
    removed={f"{prefix}{i}" for i in range(201,224) if f"U{i}" not in expected for prefix in ("U","C")}
    require(set(bp)-set(cp)==removed and not set(cp)-set(bp),"component delta")
    require(len(cp)==220 and sum(r.startswith("U") for r in cp)==69 and sum(r.startswith("C") for r in cp)==83,"candidate counts")
    for ref,value in cp.items():
        want=expected[ref][0] if ref in expected else bp[ref]
        require(value==want,f"part mismatch {ref}")
    # Only specified mux pins outside raster may change. KEY_RAW7 becomes
    # global, so normalize the one pre-existing source pin, not arbitrary nets.
    outside={k:v for k,v in PLAN.items() if k[0]!="U221"}
    outside["U105",4]="KEY_RAW7"
    for key in set(bn)|set(cn):
        ref,pin=key
        if ref in removed or ref in expected:
            continue
        want=outside.get(key,bn.get(key))
        got=cn.get(key)
        require(got==want or (nc(got) and nc(want)),f"outside raster pin delta {key}: {got} != {want}")
    for key,net in outside.items():
        require(cn.get(key)==net,f"missing mux pin {key}")
    def local(net):
        return net.split("/")[-1] if net else net
    for ref,(model,nets) in expected.items():
        for pin in {p[0] for p in (raster.VIDEO_PARTS.get(model) or cpu.PARTS[model]).pins}:
            want=nets.get(pin)
            got=cn.get((ref,pin))
            require((nc(got) if want is None else local(got)==want),f"raster pin {ref}.{pin}: {got} != {want}")
        cap="C"+ref[1:]
        require(cp[cap]=="100nF" and cn[cap,1]==V and cn[cap,2]==G,f"decoupling {ref}")
    # Check exact mux paths across sheet boundaries and driver ownership.
    actual={key:local(cn[key]) for key in PLAN}
    validate_plan(actual)
    for net,driver in DRIVEN.items():
        matches=[name for name in cd if local(name)==net]
        require(len(matches)==1 and cd[matches[0]]=={driver},f"mux driver {net}")
    for net,ends in {
        "KEY_RAW7":{("U105",4),("U221",9)},
        "KEY_MUX7":{("U221",11),("U102",18)},
        "SYNC_MODE_N":{("U105",6),("U221",10)},
        "SYNC_TERM_N":{("U16",11),("U221",13)},
        "MAR_H7":{("U34",12),("U13",6),("U16",12),("U105",5)},
        "VGA_VSYNC_N":{("U209",5),("U16",13),("TP202",1),("U306",13)},
    }.items():
        require({k for k,n in cn.items() if local(n)==net}==ends,f"global endpoints {net}")
    # Compare sinks by subtracting the exact driver in EACH netlist.
    # The reference driver can belong to a removed raster package.
    # Never exclude a whole package: its other pins may be real sinks.
    for sig,old_driver,new_driver,extra in (
        ("VGA_HSYNC_N",("U210",8),("U208",9),set()),
        ("VGA_VSYNC_N",("U211",6),("U209",5),{("U16",13)}),
        ("VGA_VISIBLE",("U211",8),("U209",9),set()),
    ):
        require(bd.get(sig)=={old_driver},f"wrong reference driver {sig}: {bd.get(sig)}")
        require(cd.get(sig)=={new_driver},f"wrong candidate driver {sig}: {cd.get(sig)}")
        before={k for k,n in bn.items() if n==sig}
        after={k for k,n in cn.items() if n==sig}
        require(old_driver in before and new_driver in after,f"driver endpoint {sig}")
        old_sinks=before-{old_driver}
        new_sinks=after-{new_driver}
        require(not old_sinks&extra,f"reference unexpected new sink {sig}")
        require(new_sinks==old_sinks|extra,
                f"output sinks {sig}: old={sorted(old_sinks)} new={sorted(new_sinks)} expected={sorted(old_sinks|extra)}")
        print(f"PASS {sig}: {old_driver} -> {new_driver}; sinks {sorted(new_sinks)}")
    # No load on CPU RUN; no new output drivers outside allowed mux nets.
    require({k for k,n in cn.items() if n=="RUN_N"}=={k for k,n in bn.items() if n=="RUN_N"},"RUN load")
    require({k for k,n in cn.items() if n=="POR_N"}=={k for k,n in bn.items() if n=="POR_N"},"POR load")
    for sig in set(bd)|set(cd):
        if nc(sig) or local(sig) in set(DRIVEN)|{"KEY_RAW7","VGA_HSYNC_N","VGA_VSYNC_N","VGA_VISIBLE"}:
            continue
        before={k for k in bd.get(sig,set()) if k[0] not in expected and k[0] not in removed}
        after={k for k in cd.get(sig,set()) if k[0] not in expected}
        require(before==after,f"non-raster driver delta {sig}")
    print("PASS 80 -> 69 ICs, 242 -> 220 references, 94 -> 83 capacitors")
    print("PASS exact pin map, existing CPU/keyboard nets preserved except planned mux, sync outputs and reset sinks")
    print("OPEN physical clock distribution, cascaded counter carry, DAC phase, firmware/ISA and layout")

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
        for key,value in ((("U203",3),G),(("U205",7),V),(("U212",cpu.FLASH_A[0]),"H0"),
                          (("U208",3),"FRAME_CLK"),(("U221",13),"KEY_TERM_N"),
                          (("U102",18),"KEY_RAW7"),(("U201",cpu.DRV_A[0]),"FRAME_CLK"),
                          (("U209",1),"RUN_N")):
            try: compare(base,(parts,pins|{key:value},drivers))
            except ValueError: pass
            else: raise ValueError(f"missed negative {key}")
        # Independent driver ownership and sink mutations for all three
        # outputs. The compare() call also retains all prior pin checks.
        count=0
        for sig,driver in (("VGA_HSYNC_N",("U208",9)),
                           ("VGA_VSYNC_N",("U209",5)),
                           ("VGA_VISIBLE",("U209",9))):
            sinks={k for k,v in pins.items() if v==sig}-{driver}
            require(bool(sinks),f"fixture lacks sinks {sig}")
            sink=sorted(sinks)[0]
            mutations=(
                (pins|{sink:"BAD_DISCONNECTED"},drivers),
                (pins|{("U221",9):sig},drivers),
                (pins,drivers|{sig:{("U221",8)}}),
                (pins,drivers|{sig:{driver,("U221",8)}}),
            )
            for mutant_pins,mutant_drivers in mutations:
                try: compare(base,(parts,mutant_pins,mutant_drivers))
                except ValueError: count+=1
                else: raise ValueError(f"missed VGA output mutation {sig}")
        require(count==12,"output mutation coverage")
        print("PASS eight compact candidate negative controls plus twelve VGA output mutations")
if __name__=="__main__":
    main()
