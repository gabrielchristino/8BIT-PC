`timescale 1ns/1ps
// Abstract pin-level timing fixture. Bounds from Rev9 timing report,
// not vendor models. Independent driver enables detect even equal-data overlap.
module tb_dq_timing;
 reg rd=0,wr=0,we_n=1;
 reg [7:0] wdata=8'h55;
 wire rd_active,wr_active;
 parameter integer HZ=7, DISABLE=10, OE=7, EXTRA=0;
 parameter integer EXPECT_BAD=0;
 assign #(0,HZ) rd_active=rd;
 assign #(0,DISABLE) wr_active=wr;
 wire [7:0] dq;
 assign dq=rd_active?8'haa:8'bz;
 assign dq=wr_active?wdata:8'bz;
 integer overlaps=0, violations=0;
 realtime last_data;
 always @(dq) last_data=$realtime;
 always @(rd_active or wr_active) if(rd_active && wr_active) overlaps=overlaps+1;
 always @(posedge we_n) if($realtime>0) begin
   if(!wr_active || rd_active || dq!==wdata || $realtime-last_data<9) violations=violations+1;
 end
 initial begin
   #20;rd=1;
   #140;rd=0;
   // Read closes at 160, next write can drive at 228.
   #68;wr=1;
   #(18+EXTRA);wdata=8'h33;
   #1;we_n=0;
   #(13-EXTRA);we_n=1;
   #60;wr=0;
   #67;rd=1;
   #100;
   if(EXPECT_BAD==0 && (overlaps || violations)) $fatal(1,"unexpected DQ hazard");
   if(EXPECT_BAD==1 && !overlaps) $fatal(1,"missed overlap");
   if(EXPECT_BAD==2 && !violations) $fatal(1,"missed setup violation");
   $display("PASS DQ timing fixture HZ=%0d DISABLE=%0d EXTRA=%0d overlap=%0d setup=%0d",HZ,DISABLE,EXTRA,overlaps,violations);
   $finish;
 end
endmodule
