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
 integer reads_after_oe_release=0, forwarded_reads=0, sram_reads=0;
 integer forward_after_disable=0;
 integer reads_by_dst[0:4];
 // Measure actual continuous undriven intervals, not the count
 // of sampled idle cycles. Track only complete intervals while
 // RUN is high; separately report right-censored final interval.
 // Do not modify DQ, OE, clocks or the independent trace oracle.
 realtime dq_idle_begin=-1, dq_idle_max=0, dq_idle_sum=0;
 realtime dq_idle_max_after_high=0, dq_idle_max_after_low=0;
 integer dq_idle_count=0, dq_idle_over_320=0;
 integer dq_idle_after_high=0, dq_idle_after_low=0;
 integer dq_idle_unknown_origin=0, dq_idle_interrupted=0;
 reg [7:0] dq_last_driven=0, dq_idle_origin=0;
 reg dq_last_valid=0, dq_origin_valid=0;
 always @(dq or run) begin : dq_idle_edges
   realtime duration;
   if(run!==1'b1) begin
     if(dq_idle_begin>=0) dq_idle_interrupted=dq_idle_interrupted+1;
     dq_idle_begin=-1;
     dq_last_valid=0;
   end else if(dq===8'bz) begin
     if(dq_idle_begin<0) begin
       dq_idle_begin=$realtime;
       dq_idle_origin=dq_last_driven;
       dq_origin_valid=dq_last_valid;
     end
   end else begin
     if(dq_idle_begin>=0) begin
       duration=$realtime-dq_idle_begin;
       dq_idle_begin=-1;
       if(duration>0) begin
         dq_idle_count=dq_idle_count+1;
         dq_idle_sum=dq_idle_sum+duration;
         if(duration>dq_idle_max) dq_idle_max=duration;
         // Diagnostic only: 20pF*0.4V/25uA=320ns.
         // Not a measured leakage, guaranteed retention or gate.
         if(duration>=320) dq_idle_over_320=dq_idle_over_320+1;
         if(!dq_origin_valid)
           dq_idle_unknown_origin=dq_idle_unknown_origin+1;
         else begin
           if(|dq_idle_origin) begin
             dq_idle_after_high=dq_idle_after_high+1;
             if(duration>dq_idle_max_after_high)
               dq_idle_max_after_high=duration;
           end
           if(dq_idle_origin!==8'hff) begin
             dq_idle_after_low=dq_idle_after_low+1;
             if(duration>dq_idle_max_after_low)
               dq_idle_max_after_low=duration;
           end
         end
       end
     end
     dq_last_valid=(^dq!==1'bx);
     if(dq_last_valid) dq_last_driven=dq;
   end
 end

 reg last_write_valid=0;
 reg [14:0] last_write_addr;
 reg [7:0] last_write_data;
 // The buffered STORE monitor independently checks the PH4 capture.
 // Record only legal STOREs, never the prohibited RAM->RAM opcode.
 always @(posedge dut.store_clk) if(run &&
     dut.opcode[4:2]===3'b101 && ^dut.opcode[5:0]!==1'bx &&
     dut.opcode[1:0]!==2'b10) begin
   last_write_valid=(^{mar_h[6:0],mar_l,dut.bus_data}!==1'bx);
   last_write_addr={mar_h[6:0],mar_l};
   last_write_data=dut.bus_data;
 end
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
       // The stress ROM explicitly exercises read-after-STORE
       // forwarding. Accept precisely one resolved physical driver,
       // never both (even if the two bytes happen to agree).
       if ((ram_oe_n!==1'b0 && ram_oe_n!==1'b1) ||
           (store_oe_n!==1'b0 && store_oe_n!==1'b1) ||
           ^dq===1'bx || dut.mem_data!==dq || dut.bus_data!==dq ||
           !((dut.store===8'bz && ^dut.u40.drive!==1'bx &&
              dut.u40.drive===dq) ||
             (dut.u40.drive===8'bz && ^dut.store!==1'bx &&
              dut.store===dq)))
         $fatal(1,"U51 invalid selected read capture dst=%0d op=%h dq=%h mem=%h bus=%h RAM_DRIVE=%h STORE_DRIVE=%h OE_N=%b STORE_N=%b",
                rd,dut.opcode,dq,dut.mem_data,dut.bus_data,dut.u40.drive,
                dut.store,ram_oe_n,store_oe_n);
       if(dut.store!==8'bz) begin
         // Independent tag of the most recent legal STORE capture.
         // A forwarded byte must address exactly the pending write,
         // not merely be a known or coincidentally matching value.
         if(!last_write_valid || last_write_addr!=={mar_h[6:0],mar_l} ||
            last_write_data!==dq)
           $fatal(1,"U51 forwarding tag mismatch addr=%h last=%h dq=%h last_data=%h",
                  {mar_h[6:0],mar_l},last_write_addr,dq,last_write_data);
         forwarded_reads=forwarded_reads+1;
         if(store_oe_n===1'b1) forward_after_disable=forward_after_disable+1;
       end else begin
         sram_reads=sram_reads+1;
         if(ram_oe_n===1'b1) begin
           reads_after_oe_release=reads_after_oe_release+1;
           if(oe_release>=0 && $realtime-oe_release>max_release_age)
             max_release_age=$realtime-oe_release;
           if(reads_after_oe_release<=3)
             $display("U51 CONDITIONAL post-OE read dst=%0d age=%0.3fns dq=%h",
                      rd,$realtime-oe_release,dq);
         end
       end
       read_edge=$realtime;
       captured_bus=dut.bus_data;
       watch_read_hold=1;
       mem_captures=mem_captures+1;
       reads_by_dst[rd]=reads_by_dst[rd]+1;
     end else other_captures=other_captures+1;
   end
 end endgenerate
 // This is a settled combinational invariant, not a destination
 // capture aperture. A delayed DQ assignment and negedge clk can
 // occur in the same simulation slot; mem_data is a continuous
 // assignment scheduled after DQ. Sample one precision tick
 // later (1ps at 1ns/1ps), leaving every register-edge assertion
 // above at the original, unshifted capture instant.
 always @(negedge clk) begin
   #0.001;
   if(run && dq===8'bz) begin
     idle_samples=idle_samples+1;
     if(dut.mem_data!==8'hxx)
       $fatal(1,"U51 idle poison not active after settle dq=%h raw=%h mem=%h RAM_DRIVE=%h STORE_DRIVE=%h",
              dq,dut.receiver_raw,dut.mem_data,dut.u40.drive,dut.store);
   end
 end
"""
anchor=" initial begin\n  #1;run=0;"
assert tb.count(anchor)==1
tb=tb.replace(anchor,monitor+anchor)
mark='  $display("PASS integrated CPU cycles=%0d",i);$finish;'
assert tb.count(mark)==1
tb=tb.replace(mark,"""  if(!mem_captures || !idle_samples || !other_captures ||
     !sram_reads || !forwarded_reads ||
     mem_captures!=sram_reads+forwarded_reads)
    $fatal(1,"U51 missing read/forward/idle/non-read coverage");
  if(!dq_idle_count || !dq_idle_after_high || !dq_idle_after_low ||
     dq_idle_max<=0 || dq_idle_sum<dq_idle_max)
    $fatal(1,"U51 missing continuous idle interval coverage");
  $display("U51 DQ IDLE completed=%0d total_ns=%0.3f max_ns=%0.3f ge320ns=%0d",
           dq_idle_count,dq_idle_sum,dq_idle_max,dq_idle_over_320);
  $display("U51 DQ IDLE origin high=%0d low=%0d unknown=%0d max_after_high_ns=%0.3f max_after_low_ns=%0.3f",
           dq_idle_after_high,dq_idle_after_low,dq_idle_unknown_origin,
           dq_idle_max_after_high,dq_idle_max_after_low);
  $display("U51 DQ IDLE reset_interrupted=%0d final_censored_ns=%0.3f",
           dq_idle_interrupted,dq_idle_begin>=0?$realtime-dq_idle_begin:0.0);
  $display("OPEN DQ analog slew/retention: high-Z duration is a digital observation only");
  $display("U51 READ OWNERSHIP sram=%0d forwarded=%0d",sram_reads,forwarded_reads);
  $display("U51 CONDITIONAL aperture post_OE=%0d forward_after_disable=%0d max_OE_age=%0.3fns min_observed_bus_hold=%0.3fns",
           reads_after_oe_release,forward_after_disable,max_release_age,min_bus_hold);
  if(reads_after_oe_release || forward_after_disable)
    $display("OPEN U51 command-to-driver timing: require minimum release and real capture/hold qualification");
  $display("PASS U51 idle poison read captures=%0d idle samples=%0d other captures=%0d destinations=%0d/%0d/%0d/%0d/%0d",
           mem_captures,idle_samples,other_captures,reads_by_dst[0],reads_by_dst[1],
           reads_by_dst[2],reads_by_dst[3],reads_by_dst[4]);
"""+mark)
(out/"tb_cpu_core.v").write_text(tb)
print("Generated isolated U51 idle-poison test; no physical change")
