`timescale 1ns/1ps
module tb;
 parameter AW=15;
 reg [AW-1:0] addr=0;
 reg ce_n=1,oe_n=1,we_n=1,drive=0;
 reg [7:0] data=0;
 wire [7:0] dq;
 assign dq=drive?data:8'bz;
 sram_async #(.AW(AW)) dut(addr,dq,ce_n,oe_n,we_n);
 task write_byte(input [AW-1:0] a,input [7:0] d);
 begin
  addr=a; ce_n=0; oe_n=1; drive=1; data=d;
  #10; we_n=0; #60; we_n=1; #10; drive=0; #10;
  if(dq !== 8'bz) $fatal(1,"write release");
 end endtask
 task read_byte(input [AW-1:0] a,input [7:0] d);
 begin
  addr=a; ce_n=0; oe_n=0; #60;
  if(dq !== d) $fatal(1,"read mismatch addr=%h",a);
  oe_n=1; #10;
  if(dq !== 8'bz) $fatal(1,"OE release");
 end endtask
 integer i;
 initial begin
  #10;
  if(dq !== 8'bz) $fatal(1,"initial release");
  for(i=0;i<256;i=i+1) write_byte(i,i);
  write_byte({AW{1'b1}},8'ha5);
  for(i=0;i<256;i=i+1) read_byte(i,i);
  read_byte({AW{1'b1}},8'ha5);
  ce_n=1; oe_n=0; #10;
  if(dq !== 8'bz) $fatal(1,"CE release");
  oe_n=1; drive=1; data=0; we_n=0; #60; we_n=1; #10; drive=0;
  read_byte({AW{1'b1}},8'ha5);
  $display("PASS functional SRAM AW=%0d",AW); $finish;
 end
endmodule
