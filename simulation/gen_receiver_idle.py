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
 integer reads_after_oe_release=0, reads_with_store_command=0;
 integer reads_by_dst[0:4];
 realtime oe_release=-1, max_release_age=0;
 realtime read_edge=-1, min_bus_hold=1e9;
 reg watch_read_hold=0;
 reg [7:0] captured_bus;
 always @(posedge ram_oe_n) oe_release=$realtime;
 always @(dut.bus_data) if(watch_read_hold && run &&
                            dut.bus_data!==captured_bus) begin
   if($realtime-read_edge<min_bus_hold) min_bus_hold=$realtime-read_edge;
   watch_read_hold=0;
 end
 initial begin
   for(integer n=0;n<5;n=n+1) reads_by_dst[n]=0;
 end
 genvar rd;
 generate for(rd=0;rd<5;rd=rd+1) begin: receiver_aperture
   always @(posedge dut.dst_clk[rd]) if(run) begin
     if(dut.opcode[1:0]===2'b10) begin
       // Delayed driver signals, not OE commands, determine
       // physical ownership in this event model. Commands may
       // precede the modeled high-Z transition. Report separately;
       // never treat a post-OE read as a guaranteed hardware aperture.
       if ((ram_oe_n!==1'b0 && ram_oe_n!==1'b1) ||
           (store_oe_n!==1'b0 && store_oe_n!==1'b1) ||
           dut.store!==8'bz || ^dq===1'bx ||
           ^dut.u40.drive===1'bx ||
           dut.u40.drive!==dq || dut.mem_data!==dq ||
           dut.bus_data!==dq)
         $fatal(1,"U51 invalid selected read capture dst=%0d op=%h dq=%h mem=%h bus=%h RAM_DRIVE=%h STORE_DRIVE=%h OE_N=%b STORE_N=%b",
                rd,dut.opcode,dq,dut.mem_data,dut.bus_data,dut.u40.drive,
                dut.store,ram_oe_n,store_oe_n);
       if(ram_oe_n===1'b1) begin
         reads_after_oe_release=reads_after_oe_release+1;
         if(oe_release>=0 && $realtime-oe_release>max_release_age)
           max_release_age=$realtime-oe_release;
         if(reads_after_oe_release<=3)
           $display("U51 CONDITIONAL post-OE read dst=%0d age=%0.3fns dq=%h",
                    rd,$realtime-oe_release,dq);
       end
       if(store_oe_n===1'b0) reads_with_store_command=reads_with_store_command+1;
       read_edge=$realtime;
       captured_bus=dut.bus_data;
       watch_read_hold=1;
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
  $display("U51 CONDITIONAL aperture post_OE=%0d store_command=%0d max_OE_age=%0.3fns min_observed_bus_hold=%0.3fns",
           reads_after_oe_release,reads_with_store_command,max_release_age,min_bus_hold);
  if(reads_after_oe_release || reads_with_store_command)
    $display("OPEN U51 command-to-driver timing: require minimum release and real capture/hold qualification");
  $display("PASS U51 idle poison read captures=%0d idle samples=%0d other captures=%0d destinations=%0d/%0d/%0d/%0d/%0d",
           mem_captures,idle_samples,other_captures,reads_by_dst[0],reads_by_dst[1],
           reads_by_dst[2],reads_by_dst[3],reads_by_dst[4]);
"""+mark)
(out/"tb_cpu_core.v").write_text(tb)
print("Generated isolated U51 idle-poison test; no physical change")
