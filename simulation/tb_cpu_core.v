`timescale 1ns/1ps
module tb_core;
 reg clk=0,run=1;
 always #16 clk=~clk;
 wire [15:0] pc;
 wire [7:0] out_data,acc,opb,mar_l,mar_h,dq;
 wire [4:0] ph;
 wire frame_clk,pending,store_oe_n,ram_oe_n,ram_we_n;
 cpu_core dut(clk,run,2'b00,pc,out_data,acc,opb,mar_l,mar_h,ph,frame_clk,dq,pending,store_oe_n,ram_oe_n,ram_we_n);
 integer i,fd,wrfd;
 time dq_change=0, we_start=0, addr_change=0, we_end=0;
 integer checked=0, bad_dhold=0,bad_ahold=0;
 integer dhold=1, ahold=1;
 initial begin
  if($value$plusargs("dhold=%d",dhold)) begin end
  if($value$plusargs("ahold=%d",ahold)) begin end
 end
 integer bad_setup=0,bad_pulse=0,bad_addr=0,bad_end=0,early=0;
 always @(dq) begin dq_change=$time; if(run && we_end>0 && $time-we_end<dhold) bad_dhold=bad_dhold+1; end
 always @(mar_l or mar_h[6:0]) begin addr_change=$time; if(run && we_end>0 && $time-we_end<ahold) bad_ahold=bad_ahold+1; end
 always @(negedge ram_we_n) we_start=$time;
 always @(posedge ram_we_n) if(run && pending && we_start>0) begin
  checked=checked+1; we_end=$time;
  if(^dq===1'bx) bad_end=bad_end+1;
  if($time-dq_change<9) bad_setup=bad_setup+1;
  if($time-we_start<9) bad_pulse=bad_pulse+1;
  if($time-addr_change<15) bad_addr=bad_addr+1;
 end
 initial if($test$plusargs("vcd")) begin $dumpfile("reports/diagnostic.vcd"); $dumpvars(0,tb_core); end
 initial begin
  #1;run=0;#40;run=1;
  fd=$fopen("reports/cpu-trace.csv","w");
  if(!fd) $fatal(1,"trace open");
  wrfd=$fopen("reports/sram-writes.csv","w");
  if(!wrfd) $fatal(1,"write trace open");
  for(i=0;i<210000;i=i+1) begin
   @(posedge frame_clk);#2;
   if(^pc===1'bx || ^out_data===1'bx) $fatal(1,"undefined PC/OUT cycle %d",i);
   $fdisplay(fd,"%0d,%04h,%02h,%02h,%02h,%02h,%02h",i,pc,out_data,acc,opb,mar_l,mar_h);
  end
  $fclose(fd);$fclose(wrfd);
  $display("WRITE_TIMING early=%0d end=%0d setup=%0d pulse=%0d addr=%0d",early,bad_end,bad_setup,bad_pulse,bad_addr);
  $display("HOLD checked=%0d data=%0d address=%0d",checked,bad_dhold,bad_ahold);
  if($test$plusargs("holdcheck") && (!checked||bad_dhold||bad_ahold)) $fatal(1,"hold timing");
  if($test$plusargs("endcheck") && (bad_end||bad_setup||bad_pulse||bad_addr)) $fatal(1,"write end timing");
  $display("PASS integrated CPU cycles=%0d",i);$finish;
 end
 always @(posedge ram_we_n) if(run && wrfd && !store_oe_n)
  $fdisplay(wrfd,"%04h,%02h",{mar_h[6:0],mar_l},dq);
 always @(negedge clk) if(run) begin
  if(!store_oe_n && !ram_oe_n) $fatal(1,"DQ contention");
  if(!ram_we_n && (store_oe_n || !ram_oe_n || ^dq===1'bx)) begin
   if(early<5) $display("DIAG t=%0t cycle=%0d PC=%h PH=%b pending=%b STORE_N=%b OE_N=%b WE_N=%b DQ=%h store=%h addr=%h",$time,i,pc,ph,pending,store_oe_n,ram_oe_n,ram_we_n,dq,dut.store,{mar_h[6:0],mar_l});
   if($test$plusargs("endcheck") && !store_oe_n && ram_oe_n) early=early+1;
   else $fatal(1,"unsafe write");
  end
 end
endmodule
