"""Rev10 six-mux timing experiment; run only in CI with Icarus.

Generated copies only. Timing tables: onsemi MC74AC157/153 (ACT tables,
p5), TI CD74ACT151 rev B section 4.6, Y output, -40..85 C,
5V +/-0.5V, CL=50pF. Not PCB timing guarantees. The other components
retain the existing illustrative high profile. No production ROM edits.
"""
from pathlib import Path
import subprocess
import sys

R=Path("reports")
W=R/"sixmux"
W.mkdir(parents=True,exist_ok=True)
TABLE={
    151: {"min": (4,4,5.2,5.2), "max": (14.1,14.1,18.4,18.4)},
    157: {"min": (1,1,1.5,2), "max": (8.5,8.5,10,10.5)},
    153: {"min": (2,2,2,2.5), "max": (11,11,13.5,13.5)},
}
def run(args, log=None, expected=0):
    if log:
        with open(log,"w") as f:
            result=subprocess.run(args,stdout=f,stderr=subprocess.STDOUT,timeout=180)
        print(Path(log).read_text(),end="",flush=True)
    else:
        result=subprocess.run(args,timeout=180)
    if result.returncode!=expected:
        raise RuntimeError((args,result.returncode,expected))

def model(kind,corner,extra=0):
    n={151:8,157:2,153:4}[kind]
    k={8:3,2:1,4:2}[n]
    dr,df,sr,sf=TABLE[kind][corner] if corner!="zero" else (0,0,0,0)
    # Extra is an explicit delay sensitivity, NOT a pF conversion.
    dr,df,sr,sf=(v+extra for v in (dr,df,sr,sf))
    data=[f"d{i}" for i in range(n)]
    sel=[f"s{i}" for i in range(k)]
    ports=",".join(data+sel)
    return (f"module timed{kind}(input {ports},output y);\n"
            + "wire ["+str(n-1)+":0] d={"+",".join(reversed(data))+"};\n"
            + "wire ["+str(k-1)+":0] s={"+",".join(reversed(sel))+"};\n"
            + "assign y=d[s];\nspecify\n"
            + "".join(f"({p} => y)=({dr},{df});\n" for p in data)
            + "".join(f"({p} => y)=({sr},{sf});\n" for p in sel)
            + "endspecify\nendmodule\n")

def fixture(corner):
    # Verify actual simulator propagation for data/selection, both edges.
    # A zero delay build is only a hold sensitivity, not a vendor bound.
    models="\n".join(model(k,corner) for k in TABLE)
    tb=["module tb_arc;"]
    checks=[]
    for kind,n,k in ((151,8,3),(157,2,1),(153,4,2)):
        dr,df,sr,sf=TABLE[kind][corner] if corner!="zero" else (0,0,0,0)
        tb += [f"reg d{kind}=0,s{kind}=0; wire y{kind};",
               f"integer changes{kind}=0, stamp{kind}=-1;",
               f"always @(y{kind}) begin changes{kind}=changes{kind}+1; stamp{kind}=$rtoi($realtime*1000.0+0.5); end",
               f"timed{kind} u{kind}("+",".join([f"d{kind}","1'b0"]+["1'b0"]*(n-2)+[f"s{kind}"]+["1'b0"]*(k-1)+[f"y{kind}"])+");"]
        for signal,value,edge,delay in ((f"d{kind}",1,"posedge",dr),(f"d{kind}",0,"negedge",df),(f"d{kind}",1,"posedge",dr),(f"s{kind}",1,"negedge",sf),(f"s{kind}",0,"posedge",sr)):
            expected_value=1 if edge=="posedge" else 0
            # A permanent observer is armed before stimulus, including zero-delay
            # events. The observation window exceeds every tested arc delay;
            # the timestamp, not the end of the window, is compared exactly.
            checks += [f"#30; t_ps=$rtoi($realtime*1000.0+0.5); before_count=changes{kind}; {signal}={value};",
                       f"#25; if(changes{kind} != before_count+1 || y{kind} !== 1'b{expected_value}) $fatal(1,\"ARC {kind} {signal} transition count or polarity\");",
                       f"if(stamp{kind}-t_ps != {round(delay*1000)}) $fatal(1,\"ARC {kind} {signal} expected {delay} ns got %0d ps\",stamp{kind}-t_ps);"]
    tb += ["integer t_ps,before_count; initial begin"]+checks+["$display(\"PASS independent data/select rise/fall arc fixture\"); $finish; end","initial #2000 $fatal(1,\"ARC timeout\");","endmodule"]
    src=W/"arc.v"
    src.write_text("`timescale 1ns/1ps\n"+models+"\n"+"\n".join(tb))
    exe=str(W/"arc.vvp")
    run(["iverilog","-g2012","-gspecify","-s","tb_arc","-o",exe,str(src)])
    run(["vvp",exe],R/f"sixmux-arc-{corner}.txt")
    if corner=="max":
        # Negative: compile without path timing; fixture MUST detect this.
        run(["iverilog","-g2012","-gno-specify","-s","tb_arc","-o",exe,str(src)])
        log=R/"sixmux-arc-negative.txt"
        run(["vvp",exe],log,expected=1)
        assert "ARC 151 d151 expected 14.1 ns got 0 ps" in log.read_text()
        # One-precision-tick mutation must also be rejected (no widened tolerance).
        correct=src.read_text()
        arc=f"(d0 => y)=({TABLE[151]['max'][0]},{TABLE[151]['max'][1]});"
        bad=f"(d0 => y)=({TABLE[151]['max'][0]+0.001:.3f},{TABLE[151]['max'][1]});"
        assert arc in correct
        src.write_text(correct.replace(arc,bad,1))
        run(["iverilog","-g2012","-gspecify","-s","tb_arc","-o",exe,str(src)])
        log=R/"sixmux-arc-one-ps-negative.txt"
        run(["vvp",exe],log,expected=1)
        assert "ARC 151 d151 expected 14.1 ns got 14101 ps" in log.read_text()
        src.write_text(correct)

def datapath(arch,corner,extra):
    src=Path("simulation/cpu_bus.v").read_text()
    old="act151 m({in_data[i],mem_data[i],nand_data[i],imm[i],in_data[i],mem_data[i],add[i],imm[i]},sel,1'b0,bus_data[i],);"
    assert src.count(old)==1
    if arch==72:
        new="timed151 m(imm[i],add[i],mem_data[i],in_data[i],imm[i],nand_data[i],mem_data[i],in_data[i],op[0],op[1],op[5],bus_data[i]);"
        kinds=(151,)
    else:
        new="""wire alu;
  timed157 a(add[i],nand_data[i],op[5],alu);
  timed153 m(imm[i],alu,mem_data[i],in_data[i],op[0],op[1],bus_data[i]);"""
        kinds=(157,153)
    p=W/"cpu_bus.v"
    p.write_text("`timescale 1ns/1ps\n"+src.replace(old,new)+"\n"+"\n".join(model(k,corner,extra) for k in kinds))
    return str(p)

def monitor():
    # Each destination's actual capture clock. Unknown captures are counted
    # and remain subject to independent architectural trace comparison.
    src=(R/"buffered-store/tb_write_window.v").read_text()
    mark=" initial begin\n  #1;run=0;"
    assert src.count(mark)==1
    mon="""
 realtime bus_changed=-10000;
 always @(dut.bus_data) bus_changed=$realtime;
 genvar dest;
 generate for(dest=0;dest<5;dest=dest+1) begin: aperture
   realtime last_capture=-10000, min_setup=1e9,min_hold=1e9;
   integer captures=0,unknowns=0;
   always @(posedge dut.dst_clk[dest]) if(run) begin
     if(^dut.bus_data===1'bx) unknowns=unknowns+1;
     else begin
       captures=captures+1;
       if($realtime-bus_changed<min_setup) min_setup=$realtime-bus_changed;
       if($realtime-bus_changed<3.5) $fatal(1,"BUS setup destination %0d",dest);
       last_capture=$realtime;
     end
   end
   always @(dut.bus_data) if(run && last_capture>=0) begin
     if($realtime-last_capture<min_hold) min_hold=$realtime-last_capture;
     if($realtime-last_capture<2) $fatal(1,"BUS hold destination %0d",dest);
   end
   final $display("BUS_APERTURE dst=%0d captures=%0d unknown=%0d setup=%0.3f hold=%0.3f",dest,captures,unknowns,min_setup,min_hold);
 end endgenerate
"""
    p=W/"tb.v"
    p.write_text(src.replace(mark,mon+mark))
    return str(p)

def main():
    for corner in ("zero","min","max"):
        fixture(corner)
    run([sys.executable,"simulation/gen_store_write_window.py"])
    tb=monitor()
    run([sys.executable,"simulation/delayed_models.py","--flash","70","--ff","13","--mux","14","--reg","13","--counter","13","--decoder","14","--gate","10","--sram","15"])
    direct=(Path("simulation/act574_direct.v").read_text())
    assert "CQ=0, ON=0, OFF=0" in direct
    (W/"direct.v").write_text(direct.replace("CQ=0, ON=0, OFF=0","CQ=12, ON=10, OFF=11.5"))
    failed=[]
    # Match each architecture with the same ROM and other component delays.
    # Zero-min, extra propagation, and V_CLK skew are stress scenarios;
    # report their status separately, never promote a candidate from them.
    profiles=(("max",0,15),("min",0,15),("zero",0,15),("max",2,17))
    for rom in ("original","sources"):
        for corner,extra,delay in profiles:
            run([sys.executable,"simulation/rom_hex.py" if rom=="original" else "simulation/stress_rom_store_sources.py"])
            for arch in (72,70):
                tag=f"{arch}-{rom}-{corner}-extra{extra}-vclk{delay}"
                exe=str(W/"cpu.vvp")
                run(["iverilog","-g2012","-gspecify","-s","tb_core",f"-Ptb_core.STORE_DELAY={delay}","-o",exe,
                     *[str(R/"delayed"/(n+".v")) for n in ("act74","act_datapath","logic_buffers","flash_read","sram_async")],
                     *["simulation/"+n+".v" for n in ("phase_ring","cpu_control","sram_control","sram_write_window_monitor")],
                     datapath(arch,corner,extra),str(R/"buffered-store/cpu_core.v"),tb,str(W/"direct.v")])
                try:
                    run(["vvp",exe,"+endcheck","+holdcheck","+dhold=1","+ahold=1"]+(["+all_sources"] if rom=="sources" else []),R/f"sixmux-{tag}.txt")
                    run([sys.executable,"simulation/check_cpu_trace.py"]+(["reports"] if rom=="sources" else []),R/f"sixmux-trace-{tag}.txt")
                    print("SIXMUX PASS",tag,flush=True)
                except (RuntimeError,subprocess.TimeoutExpired) as e:
                    print("SIXMUX FAIL",tag,str(e),flush=True)
                    failed.append(tag)
    run([sys.executable,"simulation/rom_hex.py"])
    print("SIXMUX failed cases:",failed,flush=True)
    if failed:
        raise SystemExit(1)

if __name__=="__main__":
    main()
