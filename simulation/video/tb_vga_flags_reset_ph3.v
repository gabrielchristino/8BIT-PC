`timescale 1ns/1ps
module tb_vga_flags_reset_ph3;
 // Positive 0 ideal; 1/2 slow opposing H/V with intra-axis 2.5 ns;
 // 3/4 fast opposing H/V with intra-axis 2.5 ns; 5 H high earlier
 // by 8ns demonstrates registered H_LOAD, without extra hardware.
 // 6 H high late, 7 V mid late, 8 V high early: formerly failing.
 // 9 V high late by 11ns: exposes raw two-nibble prefix and LOAD.
 parameter integer PROFILE=0;
 localparam realtime H0=(PROFILE==2 || PROFILE==4)?11:((PROFILE==5)?8:0);
 localparam realtime H1=(PROFILE==1 || PROFILE==3)?2.5:((PROFILE==2 || PROFILE==4)?13.5:((PROFILE==6)?8:0));
 localparam realtime V0=(PROFILE==1 || PROFILE==3)?11:((PROFILE==8)?8:0);
 localparam realtime V1=(PROFILE==1 || PROFILE==3)?13.5:((PROFILE==2 || PROFILE==4)?2.5:((PROFILE==7 || PROFILE==8)?8:0));
 localparam realtime V2=(PROFILE==1 || PROFILE==3 || PROFILE==9)?11:0;
 localparam realtime CQ=(PROFILE==0)?0:((PROFILE==1 || PROFILE==2)?15:3);
 localparam realtime RCO=(PROFILE==0)?0:((PROFILE==1 || PROFILE==2)?15.2:4.3);
 localparam realtime FFQ=(PROFILE==0)?0:((PROFILE==1 || PROFILE==2)?13:4);
 localparam realtime GATE=(PROFILE==0)?0:((PROFILE==1 || PROFILE==2)?10:1);
 localparam realtime ROM=(PROFILE==0)?0:((PROFILE==1 || PROFILE==2)?70:20);
 reg h0_clk=0,h1_clk=0,v0_clk=0,v1_clk=0,v2_clk=0,frame=0,sample=0,release_clk=0,por_n=1;
 reg [2:0] fault=0;
 reg bypass_reset=0;
 localparam realtime RB=(PROFILE==0)?0:((PROFILE==1 || PROFILE==2)?10:1.5);
 localparam realtime RR=(PROFILE==0)?0:5;
 realtime last_ph1=-1000;
 // 3ns two-sided exclusion window: engineering guard, NOT vendor removal after edge.
 always @(posedge release_clk) last_ph1=$realtime;
 always @(posedge dut.flags_mr_n) begin
  if(por_n && $realtime>100 && ($realtime-last_ph1)<3)
   $fatal(1,"flags reset release near PH1 guard");
 end
 integer fault_arg=0;
 reg [7:0] color=0;
 wire hs,vs,vis,init;
 wire [7:0] rgb,h;
 wire [11:0] v;
 vga_flags_reset_ph3 #(.CQ(CQ),.RCO(RCO),.FFQ(FFQ),.GATE(GATE),.ROM(ROM),.RESET_BUF(RB),.RESET_ROUTE(RR))
 dut(h0_clk,h1_clk,v0_clk,v1_clk,v2_clk,frame,sample,release_clk,por_n,fault,bypass_reset,color,hs,vs,vis,rgb,h,v,init);
 integer i,x,y,checks=0;
 task tick;
  input integer check_pixel;
  input integer index;
  begin
   fork
    begin #(1+H0);h0_clk=1;#16;h0_clk=0;end
    begin #(1+H1);h1_clk=1;#16;h1_clk=0;end
    begin #(1+V0);v0_clk=1;#16;v0_clk=0;end
    begin #(1+V1);v1_clk=1;#16;v1_clk=0;end
    begin #(1+V2);v2_clk=1;#16;v2_clk=0;end
    begin #33;frame=1;#16;frame=0;end
    begin #65;release_clk=1;#16;release_clk=0;end
    begin #129;sample=1;#16;sample=0;end
    begin
     #155;
     if(check_pixel) begin
      x=index%199;y=(index/199)%525;
      if(h!==x+57 || v!==y+3571)
       $fatal(1,"stage clock count mismatch at %0d h=%0d expected_h=%0d v=%0d expected_v=%0d",index,h,x+57,v,y+3571);
      if(hs!==!(x>=163 && x<187) || vs!==!(y>=490 && y<492) || vis!==(x<159 && y<480))
       $fatal(1,"stage clock sync/blank mismatch at %0d",index);
      if(rgb!==((x<159 && y<480)?color:8'b0))
       $fatal(1,"stage clock RGB mismatch at %0d",index);
      checks=checks+1;
     end
    end
    begin #160;end
   join
  end
 endtask
 initial begin
  if($value$plusargs("fault=%d",fault_arg)) fault=fault_arg[2:0];
  bypass_reset=$test$plusargs("bypass_reset");
  #1;por_n=0;#100;
  if(hs!==1 || vs!==1 || vis!==0) $fatal(1,"reset outputs");
  por_n=1;
  tick(0,0);tick(0,0);
  for(i=0;i<208950;i=i+1) begin color=i[7:0];tick(1,i);end
  for(i=0;i<137;i=i+1) tick(0,0);
  por_n=0;#100;
  if(hs!==1 || vs!==1 || vis!==0) $fatal(1,"restart outputs");
  por_n=1;
  tick(0,0);tick(0,0);
  for(i=0;i<200;i=i+1) begin color=i[7:0];tick(1,i);end
  $display("PASS PH3 reset separated profile=%0d offsets H=%0.1f/%0.1f V=%0.1f/%0.1f/%0.1f positions=%0d restart",PROFILE,H0,H1,V0,V1,V2,checks);
  $finish;
 end
endmodule
