"""Six-mux coexistence screen: tagged 8-bit IN, native keyboard firmware and VGA.

Reuse existing ROM builders, independent testbench oracles and qualified
arc fixture models from #162. Only generated copies are modified. The CPU
outside the muxes is functional (not the high-delay legacy CPU of #162);
the native sync test retains its established delayed raster profile.
The independent raster here is the older compact-offset RTL, NOT the
latest registered-flag raster. No ATX electrical model or POR skew.
"""
from pathlib import Path
import subprocess
import sys

from simulation.test_rev10_sixmux_timing import model

R = Path("reports")
W = R / "sixmux-coexist"
W.mkdir(parents=True, exist_ok=True)
P = Path("simulation")
K = P / "keyboard"
V = P / "video"
COMMON = [str(p) for p in sorted(P.glob("*.v"))]
KEY = [str(K / n) for n in ("ksel_tag_clock.v", "keyboard_control_candidate.v")]

def execute(args, log=None, expected=0, reason=None):
    if log is None:
        subprocess.run(args, check=True, timeout=180)
        return
    with log.open("w") as f:
        result = subprocess.run(args, stdout=f, stderr=subprocess.STDOUT, timeout=180)
    content = log.read_text()
    print(content, end="", flush=True)
    if result.returncode != expected or (reason and reason not in content):
        raise RuntimeError((args, result.returncode, expected, reason))

def replace_once(src, old, new):
    assert src.count(old) == 1, old
    return src.replace(old, new)

def bus(arch, corner, extra, fault=False):
    src = (K / "cpu_bus_ksel_candidate.v").read_text()
    old = "act151 m({in_data[i],mem_data[i],nand_data[i],imm[i],in_data[i],mem_data[i],add[i],imm[i]},sel,1'b0,bus_data[i],);"
    if arch == 72:
        new = "timed151 m(imm[i],add[i],mem_data[i],in_data[i],imm[i],nand_data[i],mem_data[i],in_data[i],op[0],op[1],op[5],bus_data[i]);"
        kinds = (151,)
    elif arch == 70:
        new = """wire alu;
  timed157 a(add[i],nand_data[i],op[5],alu);
  timed153 m(imm[i],alu,mem_data[i],in_data[i],op[0],op[1],bus_data[i]);"""
        kinds = (157,153)
    else:
        raise ValueError(arch)
    src = replace_once(src, old, new)
    if fault:
        # Model a broken IN0 connection, preserving other seven bits.
        assert arch == 70
        src = replace_once(src, "wire [7:0] in_data=in_bits;",
                           "wire [7:0] in_data={in_bits[7:1],1'b0};")
    out = W / "bus.v"
    out.write_text("\x60timescale 1ns/1ps\n" + src + "\n" +
                   "\n".join(model(k, corner, extra) for k in kinds))
    return str(out)

def buffered_core(path, delay):
    src = path.read_text()
    src = replace_once(src, "act574_direct u42(ph[4],store_oe_n,bus_data,store);",
                       f"""reg store_clk=0;
 always @(ph[4]) store_clk <= #{delay} ph[4];
 act574_direct u42(store_clk,store_oe_n,bus_data,store);""")
    out = W / path.name
    out.write_text("\x60timescale 1ns/1ps\n" + src)
    return str(out)

def compile_run(top, arch, corner, extra, delay, core, tb, other, params,
                plus, tag, fault=False, reason=None):
    executable = W / "test.vvp"
    execute(["iverilog","-g2012","-gspecify","-s",top,
             *[f"-P{top}.{p}" for p in params],"-o",str(executable),
             *COMMON,*KEY,buffered_core(core,delay),bus(arch,corner,extra,fault),
             str(tb),*map(str,other)])
    execute(["vvp",str(executable),*plus],R/f"sixmux-coexist-{tag}.txt",
            expected=1 if reason else 0,reason=reason)
    print("SIXMUX_COEXIST", "NEGATIVE DETECTED" if reason else "PASS",tag,flush=True)

def main():
    execute([sys.executable,"simulation/gen_direct_store.py"])
    core = R/"direct-store/cpu_core_ksel_candidate.v"
    tb = K/"tb_timed_debounce_vga.v"
    params = ("PHASED_INPUT=1","TAGGED_KSEL=1","CHUNK_CYCLES=597")
    profiles = (("zero",0,15),("min",0,15),("max",0,15),("max",2,17))
    execute([sys.executable,str(K/"gen_retimed_vga.py"),"--events"],
            R/"sixmux-coexist-keyboard-rom.txt")
    for corner,extra,delay in profiles:
        for arch in (72,70):
            compile_run("tb_timed_debounce_vga",arch,corner,extra,delay,core,tb,
                        [K/"cpu_core_vga_reference.v"],params,["+filtered"],
                        f"keyboard-{arch}-{corner}-{extra}-{delay}")
    # Preserve the matching unfiltered ROM for the existing late-column negative.
    execute([sys.executable,str(K/"gen_retimed_vga.py")],
            R/"sixmux-coexist-unfiltered-rom.txt")
    compile_run("tb_timed_debounce_vga",70,"max",0,15,core,tb,
                [K/"cpu_core_vga_reference.v"],params,[],"keyboard-unfiltered-70")
    compile_run("tb_timed_debounce_vga",70,"max",0,15,core,tb,
                [K/"cpu_core_vga_reference.v"],params,["+late_columns"],
                "keyboard-late-negative-70",reason="history mismatch chunk=0 slot=0")
    # Regenerate real compact raster LUT and native VSYNC acquisition program.
    execute([sys.executable,str(V/"gen_compact_raster.py")],
            R/"sixmux-coexist-raster-rom.txt")
    execute([sys.executable,str(V/"gen_vga_sync_boot.py"),"--pre-receiver"],
            R/"sixmux-coexist-sync-rom.txt")
    core = R/"cpu_core_sync_candidate.v"
    tb = V/"tb_vga_sync_boot.v"
    other = [V/"vga_offset_compact.v"]
    params = ("DELAYED=1","INPUT_LATENCY=2")
    for corner,extra,delay in profiles:
        for arch in (72,70):
            compile_run("tb_vga_sync_boot",arch,corner,extra,delay,core,tb,other,
                        params,[],f"sync-{arch}-{corner}-{extra}-{delay}")
    compile_run("tb_vga_sync_boot",70,"max",0,15,core,tb,other,params,[],
                "sync-in0-negative-70",fault=True,reason="keyboard mode restore mismatch")
    print("PASS sixmux coexistence: 16 matched scenarios + 1 unfiltered + 2 negatives")

if __name__ == "__main__":
    main()
