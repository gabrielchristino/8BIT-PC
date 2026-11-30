`timescale 1ns/1ps
module tb_sc;
 reg clk=0,run=1,frame_clk=0,exec_allow=1;
 reg [4:0] ph=1;
 reg [5:0] op=0;
 wire pending,write_req,store_oe_n,ram_oe_n,ram_we_n;
 sram_control dut(clk,run,frame_clk,exec_allow,ph,op,pending,write_req,store_oe_n,ram_oe_n,ram_we_n);
 task pulse;begin #2;clk=1;#2;clk=0;#2;end endtask
 task frame;begin #2;frame_clk=1;#2;frame_clk=0;#2;end endtask
 integer i,j,k;
 reg expected,old_pending;
 initial begin
  #1;run=0;#2;
  if({pending,store_oe_n,ram_oe_n,ram_we_n}!==4'b0111) $fatal(1,"reset");
  run=1;
  for(k=0;k<2;k=k+1) for(i=0;i<64;i=i+1) begin
   op=i;exec_allow=k;#2;
   expected=(op[4:2]==5 && op[1:0]!=2);
   if(write_req!==expected) $fatal(1,"request %h",op);
   ph=16;pulse;frame;
   if(pending!==(expected & exec_allow)) $fatal(1,"tag");
   old_pending=pending;
   for(j=0;j<5;j=j+1) begin
    ph=5'b1<<j;pulse;
    if(store_oe_n !== !(old_pending && j>=1 && j<=3)) $fatal(1,"store window");
    if(ram_oe_n !== !(!old_pending && j>=1 && j<=3)) $fatal(1,"read window");
    if(ram_we_n !== !(old_pending && j==1)) $fatal(1,"WE window");
    if(!store_oe_n && !ram_oe_n) $fatal(1,"contention");
    if(!ram_we_n && (store_oe_n || !ram_oe_n)) $fatal(1,"unsafe write");
   end
  end
  $display("PASS SRAM control 128 opcode/authorization cases, five windows each");
  $finish;
 end
endmodule
