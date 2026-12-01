`timescale 1ns/1ps
module tb_asymmetric;
 reg clk=0,run=1;
 always #16 clk=~clk;
 wire [15:0] pc;
 wire [7:0] out_data,acc,opb,mar_l,mar_h,dq;
 wire [4:0] ph;
 wire frame_clk,pending,store_oe_n,ram_oe_n,ram_we_n;
 cpu_core dut(clk,run,2'b00,pc,out_data,acc,opb,mar_l,mar_h,ph,frame_clk,dq,pending,store_oe_n,ram_oe_n,ram_we_n);
 integer overlaps=0,writes=0,i;
 wire [7:0] cpu_drive=dut.u41.y;
 wire [7:0] ram_drive=dut.u40.drive;
 // U41 output must be isolated from resolved DQ by generated core.
 always @(cpu_drive or ram_drive) if(run && cpu_drive!==8'bz && ram_drive!==8'bz) overlaps=overlaps+1;
 always @(posedge ram_we_n) if(run && pending) writes=writes+1;
 initial begin
  #1;run=0;#200;run=1;
  for(i=0;i<2000;i=i+1) begin @(posedge frame_clk);#18; end
  $display("ASYMMETRIC overlaps=%0d writes=%0d",overlaps,writes);
  if(!writes) $fatal(1,"no writes");
  if(overlaps) $fatal(1,"driver overlap");
  $finish;
 end
endmodule
