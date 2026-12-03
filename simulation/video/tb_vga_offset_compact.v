`timescale 1ns/1ps
module tb_vga_offset_compact;
 parameter integer DELAYED=0;
 reg frame=0,sample=0,release_clk=0,por_n=1;
 reg [7:0] color=0;
 wire hs,vs,vis,init;
 wire [7:0] rgb,h;
 wire [11:0] v;
 vga_offset_compact #(.CQ(DELAYED?15:0),.RCO(DELAYED?20:0),
 .FFQ(DELAYED?13:0),.GATE(DELAYED?10:0),.ROM(DELAYED?70:0))
 dut(frame,sample,release_clk,por_n,color,hs,vs,vis,rgb,h,v,init);
 integer i,x,y,checks=0,early=0;
 integer sample_at=128;
 task tick;
   input integer check_pixel;
   input integer index;
   begin
     frame=1;
     #16;frame=0;
     #16;release_clk=1;
     #16;release_clk=0;
     #(sample_at-48);sample=1;
     #16;sample=0;
     #(155-sample_at-16);
     if(check_pixel) begin
       x=index%199;y=(index/199)%525;
       if(h!==x+57 || v!==y+3571) $fatal(1,"count mismatch at %d h=%d v=%d",index,h,v);
       if(hs!==!(x>=163 && x<187) || vs!==!(y>=490 && y<492) ||
          vis!==(x<159 && y<480)) $fatal(1,"sync/blank mismatch at %d",index);
       if(rgb!==((x<159 && y<480)?color:8'b0)) $fatal(1,"color mismatch at %d",index);
       checks=checks+1;
     end
     #5;
   end
 endtask
 initial begin
   if($test$plusargs("early_sample")) sample_at=64;
   #1;por_n=0;#100;
   if(hs!==1 || vs!==1 || vis!==0) $fatal(1,"reset outputs");
   por_n=1;
   // Two PH1 edges release reset; the first following FRAME loads offsets.
   tick(0,0);tick(0,0);
   for(i=0;i<208950;i=i+1) begin
     color=i[7:0];
     tick(1,i);
   end
   // Restart during a non-terminal count and repeat startup.
   for(i=0;i<137;i=i+1) tick(0,0);
   por_n=0;#100;
   if(hs!==1 || vs!==1 || vis!==0) $fatal(1,"restart outputs");
   por_n=1;
   tick(0,0);tick(0,0);
   color=8'hff;tick(1,0);
   $display("PASS offset raster physical counter cascade: %0d positions, reset restart",checks);
   $finish;
 end
endmodule
