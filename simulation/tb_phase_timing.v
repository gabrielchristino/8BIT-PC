`timescale 1ns/1ps
// Abstract ACT74 clock-to-Q timing model; not a vendor model.
module tb_phase_timing;
 parameter integer TICK=32, CQ=13, ROUTE=1, EXPECT_BAD=0;
 reg clk=0, reset=1;
 reg [4:0] q=5'b00001;
 wire [4:0] d;
 assign #(ROUTE) d={q[3:0],q[4]};
 always #(TICK/2) clk=~clk;
 always @(posedge clk) if(!reset) q <= #(CQ) d;
 realtime last_change=0,last_edge=0;
 integer setup_bad=0,hold_bad=0,sequence_bad=0,i;
 reg [4:0] expected=5'b00001;
 always @(d) begin
   if(!reset && $realtime-last_edge<1) hold_bad=hold_bad+1;
   last_change=$realtime;
 end
 always @(posedge clk) if(!reset) begin
   last_edge=$realtime;
   if($realtime-last_change<3.5) setup_bad=setup_bad+1;
 end
 initial begin
   @(negedge clk); reset=0;
   for(i=0;i<1000;i=i+1) begin
     @(posedge clk);
     expected={expected[3:0],expected[4]};
     @(negedge clk);
     if(CQ<TICK/2 && q!==expected) sequence_bad=sequence_bad+1;
   end
   if(!EXPECT_BAD && (setup_bad || hold_bad || sequence_bad)) $fatal(1,"nominal phase timing failed");
   if(EXPECT_BAD && !setup_bad) $fatal(1,"missed setup violation");
   $display("PASS delayed phase ring tick=%0d cq=%0d route=%0d setup=%0d hold=%0d sequence=%0d",TICK,CQ,ROUTE,setup_bad,hold_bad,sequence_bad);
   $finish;
 end
endmodule
