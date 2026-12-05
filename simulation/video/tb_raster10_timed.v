function raw() { [native code] }`timescale 1ns/1ps
// Ten-package architecture: 5 ACT161, ACT273, ACT04, ACT74, ACT244, Flash.
 // Event-delay screen; clock skew and routing are explicit hypotheses.
module tb_raster10_timed;
 parameter integer HD=0, VD=0, SD=0, ACCESS=55;
 localparam realtime CQ=15, Q273=12.3, INV=9, ROUTE=2, RESERVE=1;
 reg clk=0,por=1;
 always #16 clk=~clk;
 wire [4:0] ph;
 wire frame;
 phase_ring ring(clk,por,ph,frame);
 wire hc,vc,sc,release1,release2,local_n;
 assign #(HD) hc=ph[4];
 assign #(VD) vc=ph[4];
 // 96ns from previous PH4, 64ns until next PH4.
 assign #(SD) sc=ph[2];
 act74 rr1(ph[1],1'b1,1'b1,por,release1,);
 act74 rr2(ph[1],release1,1'b1,por,release2,);
 assign #13 local_n=release2;
 wire [7:0] h_raw,h;
 wire [11:0] v_raw,v;
 assign #(CQ) h=h_raw,v=v_raw;
 reg [7:0] lut[0:262143];
 initial $readmemh("reports/raster10.hex",lut);
 wire [7:0] word;
 assign #(ACCESS+ROUTE) word=lut[{v[9:0],h}];
 reg [7:0] flag_raw;
 always @(posedge sc or negedge local_n)
   if(!local_n) flag_raw<=0;
   else flag_raw<=word;
 wire [7:0] q;
 assign #(Q273+ROUTE) q=flag_raw;
 wire h_load_n,v_load_n,hs,vs;
 not #(INV) i0(h_load_n,q[0]),i1(v_load_n,q[2]),i2(hs,q[5]),i3(vs,q[6]);
 wire bad_carry=$test$plusargs("bad_carry");
 wire h_en=bad_carry ? 1'b0 : q[1];
 act161 h0(hc,local_n,h_load_n,1'b1,1'b1,4'b0,h_raw[3:0],);
 act161 h1(hc,local_n,h_load_n,h_en,1'b1,4'b0,h_raw[7:4],);
 act161 v0(vc,local_n,v_load_n,q[0],1'b1,4'b0,v_raw[3:0],);
 act161 v1(vc,local_n,v_load_n,q[0],q[3],4'b0,v_raw[7:4],);
 act161 v2(vc,local_n,v_load_n,q[0],q[4],4'b0,v_raw[11:8],);
 reg [7:0] color=0;
 wire [7:0] rgb=color & {8{q[7]}};
 realtime last_h=-1,last_v=-1,last_sample=-1;
 realtime min_decode=1e9,min_feedback=1e9,delta;
 integer checks=0, resets=0, x,y,i;
 reg [255:0] colors=0;
 always @(negedge local_n) begin last_h=-1;last_v=-1;last_sample=-1; end
 // Worst-case path accounting independently of whether a particular bit
 // changes in this simulation. Min propagation assumed zero for hold.
 always @(posedge hc) if(local_n) begin
   if(last_sample<0) $fatal(1,"raster10 count before first sample");
   if($realtime-last_sample < Q273+INV+ROUTE+5.3+RESERVE)
     $fatal(1,"raster10 feedback setup");
   if($realtime-last_sample < 2+RESERVE)
     $fatal(1,"raster10 ROM register hold");
   if($realtime-last_sample<min_feedback) min_feedback=$realtime-last_sample;
   last_h=$realtime;
 end
 always @(posedge vc) if(local_n) begin
   if(last_sample<0) $fatal(1,"raster10 count before first sample");
   if($realtime-last_sample < Q273+INV+ROUTE+5.3+RESERVE)
     $fatal(1,"raster10 feedback setup");
   if($realtime-last_sample < 2+RESERVE)
     $fatal(1,"raster10 ROM register hold");
   if($realtime-last_sample<min_feedback) min_feedback=$realtime-last_sample;
   last_v=$realtime;
 end
 always @(posedge sc) if(local_n) begin
   if(last_h>=0 && last_v>=0) begin
     delta=$realtime-((last_h>last_v)?last_h:last_v);
     if(delta<=CQ+ACCESS+ROUTE+2+RESERVE)
       $fatal(1,"raster10 decode setup");
     if(delta<min_decode) min_decode=delta;
   end
   last_sample=$realtime;
 end
 task reset_at;
   input integer extra;
   begin
     por=0; #(200+extra);
     if(q!==0 || rgb!==0 || hs!==1 || vs!==1 || h!==0 || v!==0)
       $fatal(1,"raster10 unsafe reset");
     resets=resets+1;
     por=1;
     wait(local_n===1'b1);
   end
 endtask
 task exercise;
   input integer ticks;
   begin
     for(i=0;i<ticks;i=i+1) begin
       color=i[7:0]^8'h9b;
       @(posedge sc);#25;
       x=i%199;y=(i/199)%525;
       if(h!==x || v!==y) $fatal(1,"raster10 count mismatch i=%0d H=%0d V=%0d",i,h,v);
       if(hs!==!(x>=163&&x<187) || vs!==!(y>=490&&y<492) ||
          q[7]!==(x<159&&y<480) || rgb!==((x<159&&y<480)?color:8'b0))
         $fatal(1,"raster10 sync/color mismatch i=%0d",i);
       if(q[7]) colors[color]=1;
       checks=checks+1;
     end
   end
 endtask
 initial begin
   #1;reset_at(0);
   exercise(208950);
   if(colors!=={256{1'b1}}) $fatal(1,"raster10 color coverage");
   reset_at(7);exercise(200);
   $display("PASS RASTER10 H=%0d V=%0d SAMPLE=%0d ROM=%0d checks=%0d resets=%0d decode_window=%0.3f feedback_window=%0.3f",
       HD,VD,SD,ACCESS,checks,resets,min_decode,min_feedback);
   $finish;
 end
 initial #40000000 $fatal(1,"raster10 watchdog");
endmodule
