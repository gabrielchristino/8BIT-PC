`timescale 1ns/1ps
// Compare only the INIT clock source, with the actual logical phase ring.
// PH0 is preset during POR; FRAME is cleared. They must not be assumed
// equivalent during startup. The local video reset must mask that difference.
module tb_vga_init_ph0;
 parameter integer PROFILE=0;
 localparam realtime CQ=(PROFILE==0)?0:((PROFILE==1)?15:3);
 localparam realtime RCO=(PROFILE==0)?0:((PROFILE==1)?15.2:4.3);
 localparam realtime FFQ=(PROFILE==0)?0:((PROFILE==1)?13:4);
 localparam realtime GATE=(PROFILE==0)?0:((PROFILE==1)?10:1);
 localparam realtime ROM=(PROFILE==0)?0:((PROFILE==1)?70:20);
 localparam realtime RB=(PROFILE==0)?0:((PROFILE==1)?10:1.5);
 localparam realtime RR=(PROFILE==0)?0:5;
 localparam realtime P0D=(PROFILE==0)?0:((PROFILE==1)?10:1.5);
 localparam realtime FD=(PROFILE==0)?0:((PROFILE==1)?1.5:10);
 reg clk=0,por_n=1,bad=0;
 always #16 clk=~clk;
 wire [4:0] ph;
 wire frame_raw;
 phase_ring ring(clk,por_n,ph,frame_raw);
 wire hclk,vclk,release_clk,sample_clk,p0clk,frame_clk;
 assign #(P0D) p0clk=ph[0];
 assign #(FD) frame_clk=frame_raw;
 assign #(RB) hclk=ph[4],vclk=ph[4],release_clk=ph[1],sample_clk=ph[3];
 wire initclk=bad?sample_clk:p0clk;
 wire hs0,vs0,vis0,init0,hs1,vs1,vis1,init1;
 wire [7:0] rgb0,rgb1,h0,h1;
 wire [11:0] v0,v1;
 reg [7:0] color=8'h9b;
 vga_flags_reset_ph3 #(.CQ(CQ),.RCO(RCO),.FFQ(FFQ),.GATE(GATE),.ROM(ROM),.RESET_BUF(RB),.RESET_ROUTE(RR))
 ref_dut(hclk,hclk,vclk,vclk,vclk,frame_clk,sample_clk,release_clk,por_n,3'b0,1'b0,color,hs0,vs0,vis0,rgb0,h0,v0,init0);
 vga_flags_reset_ph3 #(.CQ(CQ),.RCO(RCO),.FFQ(FFQ),.GATE(GATE),.ROM(ROM),.RESET_BUF(RB),.RESET_ROUTE(RR))
 alt_dut(hclk,hclk,vclk,vclk,vclk,initclk,sample_clk,release_clk,por_n,3'b0,1'b0,color,hs1,vs1,vis1,rgb1,h1,v1,init1);
 integer pos=-1,checks=0,reset_checks=0,i,target,x,y;
 always @(posedge hclk or negedge por_n) begin
   if(!por_n) begin pos=-1;color=8'h9b;end
   else if(ref_dut.reset_a===1'b1) begin
     pos=pos+1;color=pos[7:0]^8'h9b;
   end
 end
 always @(posedge sample_clk) begin
   #14;
   if(por_n && pos>=0) begin
     x=pos%199;y=(pos/199)%525;
     if(h0!==x+57 || v0!==y+3571) $fatal(1,"reference ring count mismatch pos=%0d",pos);
     if(h1!==x+57 || v1!==y+3571) $fatal(1,"PH0 INIT count mismatch pos=%0d H=%0d V=%0d",pos,h1,v1);
     if(hs0!==!(x>=163&&x<187) || vs0!==!(y>=490&&y<492) || vis0!==(x<159&&y<480))
       $fatal(1,"reference sync mismatch pos=%0d",pos);
     if({hs1,vs1,vis1,rgb1}!=={hs0,vs0,vis0,rgb0} ||
        rgb1!==((x<159&&y<480)?color:8'b0))
       $fatal(1,"PH0 INIT output mismatch pos=%0d",pos);
     checks=checks+1;
   end
 end
 task reset_at;
   input integer offset;
   begin
     por_n=0;
     #(100+offset);
     if({hs0,vs0,vis0,init0,hs1,vs1,vis1,init1}!==8'b11001100)
       $fatal(1,"POR not safe");
     if(ph!==5'b00001 || frame_raw!==0) $fatal(1,"phase reset seed");
     reset_checks=reset_checks+1;
     por_n=1;
   end
 endtask
 initial begin
   bad=$test$plusargs("bad_init");
   #1;reset_at(0);
   wait(checks==208950);
   for(i=0;i<5;i=i+1) begin
     #(i+1);
     reset_at(i*7);
     target=checks+200;
     wait(checks==target);
   end
   $display("PASS PH0 INIT profile=%0d positions=%0d POR checks=%0d",PROFILE,checks,reset_checks);
   $finish;
 end
 initial begin #40000000;$fatal(1,"watchdog");end
endmodule
