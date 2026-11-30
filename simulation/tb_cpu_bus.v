`timescale 1ns/1ps
module tb_bus;
 reg [5:0] op=0;
 reg [7:0] imm=0,mem_data=0;
 reg [1:0] in_bits=0;
 reg [4:0] dst_clk=0;
 wire [7:0] bus_data,opb,acc,out_data,mar_l,mar_h;
 cpu_bus dut(op,imm,mem_data,in_bits,dst_clk,bus_data,opb,acc,out_data,mar_l,mar_h);
 task execute(input [5:0] opcode,input [7:0] value,input [7:0] expected);
 reg [2:0] dst;
 begin
  op=opcode;imm=value;dst=opcode[4:2];#2;
  if(bus_data!==expected) $fatal(1,"bus op=%h got=%h expected=%h",op,bus_data,expected);
  if(dst<5) begin
   dst_clk=5'b1<<dst;#2;dst_clk=0;#2;
   case(dst)
    0:if(opb!==expected) $fatal(1,"OPB");
    1:if(acc!==expected) $fatal(1,"ACC");
    2:if(out_data!==expected) $fatal(1,"OUT");
    3:if(mar_l!==expected) $fatal(1,"MAR_L");
    4:if(mar_h!==expected) $fatal(1,"MAR_H");
   endcase
  end
 end endtask
 integer i,j;
 reg [7:0] a,b,expected;
 initial begin
  execute(0,8'h34,8'h34);execute(4,8'h12,8'h12);
  execute(8,0,0);execute(12,0,0);execute(16,0,0);
  for(i=0;i<256;i=i+1) for(j=0;j<256;j=j+1) begin
   a=i;b=j;
   execute(0,b,b);execute(4,a,a);
   expected=a+b;execute(9,0,expected);
   expected=~(a&b);execute(41,0,expected);
   if(acc!==a || opb!==b || mar_l!==0 || mar_h!==0) $fatal(1,"unselected register changed");
  end
  for(i=0;i<256;i=i+1) begin
   mem_data=i;execute(14,0,mem_data);execute(18,0,mem_data);
  end
  for(i=0;i<4;i=i+1) begin
   in_bits=i;execute(11,0,{6'b0,in_bits});
  end
  $display("PASS Rev9 U20-U34 datapath, exhaustive ADD/NAND through mux and OUT");
  $finish;
 end
endmodule
