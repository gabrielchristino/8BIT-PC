"""Compose the approved split-POR/PH2 ATX fixture with the actual timed
eight-bit mux datapath, buffered direct STORE and a functional SRAM.

Fixed synthetic STORE opcode/source per run, not an instruction-stream CPU.
Reuse the existing 320-offset warning and emergency-control checks.
No new hardware; generated models only; no electrical qualification.
"""
import sys
from simulation.video.test_sixmux_coexist import R,W,V,P,bus,execute,replace_once

def fixture():
    src=(V/"tb_atx_fault_retention.v").read_text()
    src=replace_once(src,"parameter integer QUAL_PHASE=0;",
        "parameter integer QUAL_PHASE=0, SOURCE=0, STORE_DELAY=15;")
    src=replace_once(src,"ph,6'h15,","ph,store_op,")
    marker="    integer width, wi, offset, cases=0, active=0, retained_count=0;"
    datapath=r"""
    // Actual data selection and flash ALU, with test-driven operand states.
    // Fixed scratch address; change the input/operands after FRAME, not in
    // the STORE aperture. This is not a complete CPU instruction trace.
    wire [5:0] store_op = SOURCE==0 ? 6'h14 : SOURCE==1 ? 6'h15 :
                           SOURCE==2 ? 6'h35 : 6'h17;
    reg [7:0] imm_byte=8'h37, in_byte=8'ha5;
    wire [7:0] bus_data,acc,opb,out_data,ml,mh,store_drive,dq,ram_drive;
    wire [14:0] addr=15'h1234;
    cpu_bus_ksel_candidate data_path(store_op,imm_byte,8'b0,in_byte,
        5'b0,bus_data,opb,acc,out_data,ml,mh);
    initial begin
        data_path.u30.state=8'h36;
        data_path.u31.state=8'h91;
    end
    always @(posedge frame) begin
        #20;
        imm_byte=imm_byte+8'h37;
        in_byte=(in_byte+8'h26)|8'h01;
        data_path.u30.state=data_path.u30.state+8'h13;
        data_path.u31.state=data_path.u31.state+8'h29;
    end
    reg store_clk=0;
    always @(ph[4]) store_clk <= #STORE_DELAY ph[4];
    act574_direct #(.CQ(12),.ON(10),.OFF(11.5))
        u42(store_clk,store_oe_n,bus_data,store_drive);
    assign dq=store_drive;
    sram_async ram(addr,dq,ce_n,ram_oe_n,ram_we_n);
    assign ram_drive=ram.drive;
    sram_write_window_monitor window(watch && run,ce_n,ram_oe_n,ram_we_n,
        addr,dq,store_drive,ram_drive);
    reg [7:0] expected_store;
    integer data_checks=0, captures=0, k;
    reg [255:0] values=0;
    function [7:0] oracle;
      input [7:0] a,b,i,keys;
      begin
        case(SOURCE)
          0: oracle=i;
          1: oracle=a+b;
          2: oracle=~(a&b);
          3: oracle=keys;
          default: oracle=8'bx;
        endcase
      end
    endfunction
    always @(posedge store_clk) if(run) begin
        expected_store=oracle(acc,opb,imm_byte,in_byte);
        if(watch) begin
            if(bus_data!==expected_store || ^expected_store===1'bx)
                $fatal(1,"ATX STORE data mismatch source=%0d actual=%h expected=%h",
                       SOURCE,bus_data,expected_store);
            captures=captures+1;
        end
    end
    always @(posedge ram_we_n) if(watch && !ce_n && run) begin
        if(dq!==expected_store || ^dq===1'bx)
            $fatal(1,"ATX SRAM write data mismatch source=%0d",SOURCE);
        values[dq]=1;
        data_checks=data_checks+1;
        #0.001;
        if(ram.mem[addr]!==expected_store)
            $fatal(1,"ATX SRAM committed value mismatch");
    end
    initial for(k=0;k<32768;k=k+1) ram.mem[k]=8'ha5;
"""
    # Declare store_op before the original SRAM control instantiation.
    # The remaining monitor references the fixture's existing watch/run/CE.
    src=replace_once(src,"    sram_control control(",datapath+"\n    sram_control control(")
    src=replace_once(src,'        $display("BLOCKED electrical pulse capture,',
        '''        if(data_checks<320 || captures<320 || $countones(values)<2)
            $fatal(1,"missing ATX data coverage");
        if(window.writes!=data_checks) $fatal(1,"ATX WE coverage mismatch");
        window.report();
        for(k=0;k<32768;k=k+1)
            if(k!=addr && ram.mem[k]!==8'ha5)
                $fatal(1,"ATX SRAM guard corruption %0d",k);
        $display("PASS ATX_DATA source=%0d captures=%0d writes=%0d distinct=%0d full SRAM guard",
                 SOURCE,captures,data_checks,$countones(values));
        $display("BLOCKED electrical pulse capture,''')
    out=W/"atx-data.v"
    out.write_text(src)
    return str(out)

def sram():
    # Expose the actual model's read driver for the independent WE monitor;
    # do not change the read or write behavior.
    src=(P/"sram_async.v").read_text()
    src=replace_once(src," assign dq = (!ce_n && !oe_n && we_n) ? mem[addr] : 8'bz;",
        " wire [7:0] drive = (!ce_n && !oe_n && we_n) ? mem[addr] : 8'bz;\n assign dq=drive;")
    out=W/"atx-sram.v"
    out.write_text(src)
    return str(out)

def scenario(arch, source, extra, delay, a, b, tb, ram, fault=False):
    exe=W/"atx-data.vvp"
    top="tb_atx_fault_retention"
    params=(f"PROFILE=2","QUAL_PHASE=2","SPLIT_POR=1",
            f"POR_A_NS={a}",f"POR_B_NS={b}",f"SOURCE={source}",f"STORE_DELAY={delay}")
    execute(["iverilog","-g2012","-gspecify","-s",top,
             *[f"-P{top}.{p}" for p in params],"-o",str(exe),
             *[str(P/(n+".v")) for n in ("act74","act_datapath","phase_ring",
                 "sram_control","flash_read","act574_direct","sram_write_window_monitor")],
             bus(arch,"max",extra,fault),ram,tb])
    tag=f"{arch}-{source}-{extra}-{delay}-{a}-{b}"+("-negative" if fault else "")
    execute(["vvp",str(exe)],R/f"sixmux-atx-{tag}.txt",
            expected=1 if fault else 0,reason="ATX STORE data mismatch" if fault else None)
    print("SIXMUX_ATX", "NEGATIVE DETECTED" if fault else "PASS",tag,flush=True)

def main():
    execute([sys.executable,"simulation/rom_hex.py"])
    tb,ram=fixture(),sram()
    for arch in (72,70):
        for source in range(4):
            for extra,delay,a,b in ((0,15,1,10),(2,17,10,1)):
                scenario(arch,source,extra,delay,a,b,tb,ram)
    scenario(70,3,0,15,1,10,tb,ram,True)
    print("PASS ATX mux data coexistence: 16 cases, 5120 warning injections, 1 negative")

if __name__=="__main__":
    main()
