"""Exploratory U51 idle-poison test on isolated buffered STORE RTL.

Logical dependency test, not floating-input or power-off qualification.
Preserve original CPU and independent architectural oracle.
"""
from pathlib import Path
import runpy

runpy.run_path("simulation/gen_buffered_store.py")
src=Path("reports/buffered-store")
out=Path("reports/receiver-idle")
out.mkdir(parents=True,exist_ok=True)
core=(src/"cpu_core.v").read_text()
old="act244 u51(dq,2'b00,mem_data);"
assert core.count(old)==1
core=core.replace(old,"""wire [7:0] receiver_raw;
 act244 u51(dq,2'b00,receiver_raw);
 // No previous-byte retention credit during an undriven interval.
 wire poison_read=$test$plusargs("poison_read") && (opcode[1:0]===2'b10);
 assign mem_data=(poison_read || (^dq===1'bx) || (^receiver_raw===1'bx))
                 ? 8'hxx : receiver_raw;""")
(out/"cpu_core.v").write_text(core)

tb=(src/"tb_cpu_core.v").read_text()
monitor="""
 integer mem_captures=0, idle_samples=0, other_captures=0;
 integer reads_by_dst[0:4];
 initial begin
   for(integer n=0;n<5;n=n+1) reads_by_dst[n]=0;
 end
 genvar rd;
 generate for(rd=0;rd<5;rd=rd+1) begin: receiver_aperture
   always @(posedge dut.dst_clk[rd]) if(run) begin
     if(dut.opcode[1:0]===2'b10) begin
       if(ram_oe_n!==1'b0 || store_oe_n!==1'b1 ||
          ^dq===1'bx || ^dut.u40.drive===1'bx ||
          dut.u40.drive!==dq || dut.mem_data!==dq ||
          dut.bus_data!==dq)
         $fatal(1,"U51 invalid selected read capture dst=%0d dq=%h mem=%h bus=%h",
                rd,dq,dut.mem_data,dut.bus_data);
       mem_captures=mem_captures+1;
       reads_by_dst[rd]=reads_by_dst[rd]+1;
     end else other_captures=other_captures+1;
   end
 end endgenerate
 always @(negedge clk) if(run && dq===8'bz) begin
   idle_samples=idle_samples+1;
   if(dut.mem_data!==8'hxx) $fatal(1,"U51 idle poison not active");
 end
"""
anchor=" initial begin\n  #1;run=0;"
assert tb.count(anchor)==1
tb=tb.replace(anchor,monitor+anchor)
mark='  $display("PASS integrated CPU cycles=%0d",i);$finish;'
assert tb.count(mark)==1
tb=tb.replace(mark,"""  if(!mem_captures || !idle_samples || !other_captures)
    $fatal(1,"U51 missing read/idle/non-read coverage");
  $display("PASS U51 idle poison read captures=%0d idle samples=%0d other captures=%0d destinations=%0d/%0d/%0d/%0d/%0d",
           mem_captures,idle_samples,other_captures,reads_by_dst[0],reads_by_dst[1],
           reads_by_dst[2],reads_by_dst[3],reads_by_dst[4]);
"""+mark)
(out/"tb_cpu_core.v").write_text(tb)
print("Generated isolated U51 idle-poison test; no physical change")
