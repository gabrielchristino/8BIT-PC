"""Generate isolated buffered STORE CPU + monitored testbench.

Preserve original core, direct STORE reference, and existing check_cpu_trace.
Only U42 clock is moved; other CPU phase consumers remain direct.
A delayed assignment transports clock edges (including negative fixtures).
No physical ACT244 signal integrity or minimum-delay qualification.
"""
from pathlib import Path
import runpy

runpy.run_path("simulation/gen_direct_store.py")
out=Path("reports/buffered-store")
out.mkdir(parents=True,exist_ok=True)
src=Path("reports/direct-store/cpu_core.v").read_text()
old="act574_direct u42(ph[4],store_oe_n,bus_data,store);"
assert src.count(old)==1
src=src.replace("module cpu_core(","module cpu_core #(parameter realtime STORE_DELAY=0)(")
src=src.replace(old,"""reg store_clk=0;
 always @(ph[4]) store_clk <= #STORE_DELAY ph[4];
 act574_direct u42(store_clk,store_oe_n,bus_data,store);""")
(out/"cpu_core.v").write_text("`timescale 1ns/1ps\n"+src)

tb=Path("simulation/tb_cpu_core.v").read_text()
assert tb.count("module tb_core;")==1 and tb.count("cpu_core dut(")==1
tb=tb.replace("module tb_core;","module tb_core;\n parameter realtime STORE_DELAY=0;")
tb=tb.replace("cpu_core dut(","cpu_core #(.STORE_DELAY(STORE_DELAY)) dut(")
tb=tb.replace("@(posedge frame_clk);#2;","@(posedge frame_clk);#18;").replace("#40;run=1;","#200;run=1;")
monitor="""
 // Physical aperture checks for legal STORE, not irrelevant U42 captures.
 // Check a delayed capture against the same instruction's direct PH4 data.
 // Zero delay profiles are not used here; NBA produces distinct events.
 integer store_captures=0,imm_count=0,add_count=0,nand_count=0,in_count=0;
 integer overlaps=0;
 reg armed=0;
 reg [7:0] wanted;
 reg [5:0] tagged_op;
 realtime last_bus=-10000, last_store=-10000, rise_time=-10000, fall_time=-10000;
 realtime min_setup=1e9,min_hold=1e9;
 reg capture_valid=0;
 wire [7:0] ram_drive=dut.u40.drive;
 always @(dut.store or ram_drive)
   if(run && dut.store!==8'bz && ram_drive!==8'bz) overlaps=overlaps+1;
 always @(dut.bus_data) begin
   last_bus=$realtime;
   if(run && capture_valid) begin
     if($realtime-last_store<min_hold) min_hold=$realtime-last_store;
     if($realtime-last_store<2.0) $fatal(1,"STORE capture hold guard");
   end
 end
 always @(posedge ph[4]) if(run) begin
   if(armed) $fatal(1,"STORE previous capture missing");
   capture_valid=0;
   if(dut.opcode[4:2]===3'b101 && dut.opcode[1:0]!==2'b10 &&
      ^dut.opcode[5:0]!==1'bx) begin
     armed=1;
     wanted=dut.bus_data;
     tagged_op=dut.opcode[5:0];
     if(^wanted===1'bx) $fatal(1,"STORE undefined at direct PH4");
   end
 end
 always @(posedge dut.store_clk) if(run) begin
   if(fall_time>=0 && $realtime-fall_time<4) $fatal(1,"STORE clock low pulse");
   rise_time=$realtime;
   if(armed) begin
     if(dut.bus_data!==wanted || dut.opcode[5:0]!==tagged_op)
       $fatal(1,"STORE delayed capture differs from direct PH4");
     if($realtime-last_bus<min_setup) min_setup=$realtime-last_bus;
     if($realtime-last_bus<3.5) $fatal(1,"STORE capture setup guard");
     last_store=$realtime;
     capture_valid=1;
     armed=0;
     store_captures=store_captures+1;
     case(tagged_op[1:0])
       0: imm_count=imm_count+1;
       1: if(tagged_op[5]) nand_count=nand_count+1; else add_count=add_count+1;
       3: in_count=in_count+1;
       default: $fatal(1,"prohibited RAM STORE");
     endcase
   end
 end
 always @(negedge dut.store_clk) if(run) begin
   if(rise_time>=0 && $realtime-rise_time<4) $fatal(1,"STORE clock high pulse");
   fall_time=$realtime;
 end
 always @(posedge frame_clk) if(run && armed)
   $fatal(1,"STORE capture missed FRAME deadline");
"""
assert tb.count(" initial begin\n  #1;run=0;")==1
tb=tb.replace(" initial begin\n  #1;run=0;",monitor+"\n initial begin\n  #1;run=0;")
mark='  $display("PASS integrated CPU cycles=%0d",i);$finish;'
assert tb.count(mark)==1
tb=tb.replace(mark,"""  if(!store_captures || overlaps) $fatal(1,"STORE coverage or driver overlap");
  if($test$plusargs("all_sources") && !(imm_count && add_count && nand_count && in_count))
    $fatal(1,"STORE source coverage");
  $display("PASS buffered STORE captures=%0d IMM=%0d ADD=%0d NAND=%0d IN=%0d overlaps=%0d min_setup=%0.3fns min_hold=%0.3fns",
    store_captures,imm_count,add_count,nand_count,in_count,overlaps,min_setup,min_hold);
"""+mark)
(out/"tb_cpu_core.v").write_text(tb)
print("PASS generated isolated STORE clock variant and monitored CPU trace testbench")
