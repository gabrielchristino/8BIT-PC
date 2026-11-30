`timescale 1ns/1ps
module tb_phase;
 reg clk=0,por_n=1;
 wire [4:0] ph;
 wire frame_clk;
 phase_ring dut(clk,por_n,ph,frame_clk);
 always #16 clk=~clk;
 integer i,j;
 reg [4:0] covered=0;
 task reset_ring;
 begin
  por_n=0; #1;
  if(ph !== 5'b00001 || frame_clk !== 0) $fatal(1,"POR");
  #2; por_n=1;
 end
 endtask
 initial begin
  #2; reset_ring;
  for(j=0;j<5;j=j+1) begin
   for(i=1;i<=1000+j;i=i+1) begin
    @(posedge clk); #1;
    if(ph !== (5'b00001 << (i%5))) $fatal(1,"phase %d",i);
    if(frame_clk !== (i%5==0)) $fatal(1,"frame %d",i);
   end
   @(negedge clk); #2;
   if(ph !== (5'b00001 << j)) $fatal(1,"reset phase %d",j);
   covered=covered|ph;
   reset_ring;
  end
  if(covered!==5'b11111) $fatal(1,"reset coverage");
  $display("PASS phase ring: 5010 cycles, explicit reset coverage %b",covered);
  $finish;
 end
endmodule
