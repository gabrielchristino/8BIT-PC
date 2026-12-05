"""Coexistence with the registered-flag raster and PH0 INIT.

Reuse #163 bus/core generation and existing independent sync/color oracles.
Generated testbenches only. CPU outside muxes remains functional.
No physical clock, load, reset-drain or ATX qualification.
"""
from pathlib import Path
import sys
from simulation.video.test_sixmux_coexist import (
    R, W, V, execute, compile_run, replace_once,
)

def flags_tb(name, count_delay, sync):
    src = (V / (name + ".v")).read_text()
    src = replace_once(src, "assign #(DELAYED?20:0) count_clk=ph[4];",
                      f"""assign #({count_delay}) count_clk=ph[4];
 wire release_clk,sample_clk,init_clk;
 assign #(DELAYED?10:0) release_clk=ph[1],sample_clk=ph[3];
 assign #(DELAYED?10:0) init_clk=ph[0];
 wire bad_init=$test$plusargs("bad_init");""")
    start = src.index(" vga_offset_compact #(")
    end = src.index(";",start)+1
    por = "por_n" if sync else "run"
    color = "out_data" if sync else "color"
    src = src[:start] + f""" vga_flags_reset_ph3 #(.CQ(DELAYED?15:0),.RCO(DELAYED?15.2:0),
 .FFQ(DELAYED?13:0),.GATE(DELAYED?10:0),.ROM(DELAYED?70:0),
 .RESET_BUF(DELAYED?10:0),.RESET_ROUTE(DELAYED?5:0))
 raster(count_clk,count_clk,count_clk,count_clk,count_clk,
        (bad_init?sample_clk:init_clk),sample_clk,release_clk,{por},
        3'b0,1'b0,{color},hs,vs,vis,rgb,h,v,init);""" + src[end:]
    # Check after the actual delayed sample, before the next raw PH4.
    # 10ns + 14ns < 32ns. Do not shift the CPU capture oracle.
    if sync:
        src = replace_once(src, "always @(posedge ph[3]) if(ready) begin\n   #16;",
                           "always @(posedge sample_clk) if(ready) begin\n   #14;")
        # Verify the RGB blanking path too, while CPU RUN is stopped.
        line = '   if(run && mh[7]===1\x27b1 && ksel!==8\x27b0)'
        src = replace_once(src,line,
            '   if(vis===1\x27b0 && rgb!==8\x27b0) $fatal(1,"RGB not blanked");\n'+line)
    else:
        src = replace_once(src,"@(posedge ph[3]);#16;","@(posedge sample_clk);#14;")
    # The first PH4 after the second PH1 must perform the preload.
    # Prove startup phase via the existing independent position oracle.
    out = W / ("flags-" + name + ".v")
    out.write_text(src)
    return out

def main():
    execute([sys.executable,"simulation/gen_direct_store.py"])
    execute([sys.executable,str(V/"gen_compact_raster.py")],
            R/"sixmux-flags-raster-rom.txt")
    execute([sys.executable,str(V/"gen_vga_sync_boot.py"),"--pre-receiver"],
            R/"sixmux-flags-sync-rom.txt")
    core=R/"cpu_core_sync_candidate.v"
    other=[V/"vga_flags_reset_ph3.v"]
    params=("DELAYED=1","INPUT_LATENCY=2")
    profiles=(("zero",0,15),("min",0,15),("max",0,15),("max",2,17))
    for corner,extra,delay in profiles:
        for arch in (72,70):
            compile_run("tb_vga_sync_boot",arch,corner,extra,delay,core,
                        flags_tb("tb_vga_sync_boot",delay,True),other,params,[],
                        f"flags-sync-{arch}-{corner}-{extra}-{delay}")
    # Preserve the same sync ROM and intentionally release INIT too early.
    # This negative must lose the first raster preload, not merely timeout.
    compile_run("tb_vga_sync_boot",70,"max",0,15,core,
                flags_tb("tb_vga_sync_boot",15,True),other,params,["+bad_init"],
                "flags-init-negative-70",reason="independent raster count mismatch")
    # Full 256-color OUT oracle with the current registered flags.
    execute([sys.executable,str(V/"test_vga_cpu_out.py")],
            R/"sixmux-flags-color-rom.txt")
    core=R/"direct-store/cpu_core_ksel_candidate.v"
    for arch in (72,70):
        for corner,extra,delay in (("max",0,15),("max",2,17)):
            compile_run("tb_vga_cpu_out",arch,corner,extra,delay,core,
                        flags_tb("tb_vga_cpu_out",delay,False),other,
                        ("DELAYED=1",),[],f"flags-color-{arch}-{extra}-{delay}")
    print("PASS registered flags coexistence: 12 matched scenarios + 1 negative")

if __name__=="__main__":
    main()
