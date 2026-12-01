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
  $fclose(fd);$fclose(wrfd);$display("PASS integrated CPU 210000 cycles");$finish;
 end
 always @(posedge ram_we_n) if(run && wrfd && !store_oe_n)
  $fdisplay(wrfd,"%04h,%02h",{mar_h[6:0],mar_l},dq);
 always @(negedge clk) if(run) begin
  if(!store_oe_n && !ram_oe_n) $fatal(1,"DQ contention");
  if(!ram_we_n && (store_oe_n || !ram_oe_n || ^dq===1'bx)) begin
   $display("DIAG t=%0t cycle=%0d PC=%h PH=%b pending=%b STORE_N=%b OE_N=%b WE_N=%b DQ=%h store=%h addr=%h",$time,i,pc,ph,pending,store_oe_n,ram_oe_n,ram_we_n,dq,dut.store,{mar_h[6:0],mar_l});
   $fatal(1,"unsafe write");
  end
 end
endmodule
