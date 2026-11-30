`timescale 1ns/1ps
module tb_control;
 reg clk=0,run=1,ph3=0,acc7=0;
 reg [5:0] op=0;
 wire [4:0] dst_clk;
 wire pc_load_n;
 cpu_control dut(clk,run,ph3,op,acc7,dst_clk,pc_load_n);
 task pulse;begin #2;clk=1;#2;clk=0;#2;end endtask
 integer i,j;
 reg [4:0] expected;
 initial begin
  run=0;#2;if(dst_clk!==0) $fatal(1,"reset");
  run=1; pulse;
  for(i=0;i<64;i=i+1) for(j=0;j<2;j=j+1) begin
   op=i;acc7=j;ph3=0;#2;
   if(pc_load_n !== !((op[4:2]==6)||(op[4:2]==7 && acc7))) $fatal(1,"jump %h",op);
   pulse;if(dst_clk!==0) $fatal(1,"inactive phase");
   ph3=1;#2;if(dst_clk!==0) $fatal(1,"premature capture");
   pulse;expected=(op[4:2]<5)?(5'b1<<op[4:2]):0;
   if(dst_clk!==expected) $fatal(1,"destination %h",op);
   ph3=0;#2;if(dst_clk!==expected) $fatal(1,"registered hold");
   pulse;if(dst_clk!==0) $fatal(1,"release");
  end
  $display("PASS 64 opcodes x 2 sign states, registered destination and jump logic");
  $finish;
 end
endmodule
