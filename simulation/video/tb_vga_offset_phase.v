`timescale 1ns/1ps
// Real phase ring, shifted counter clock, same ROM.
// Compare at PH3 against an independently indexed raster; check POR and RUN.
module tb_vga_offset_phase;
 parameter integer DELAYED=0;
 reg clk=0,por_n=1,run=1;
 always #16 clk=~clk;
 wire [4:0] ph;
 wire frame;
 phase_ring phases(clk,por_n,ph,frame);
 wire count_clk,sample_clk;
 assign #(DELAYED?20:0) count_clk=ph[4];
 assign sample_clk=ph[3];
 reg [7:0] color=0;
 always @(posedge ph[4] or negedge run)
   if(!run) color<=0; else color<=color+1'b1;
 wire hs,vs,visible,init;
 wire [7:0] rgb,h;
 wire [11:0] v;
 vga_offset_compact #(.CQ(DELAYED?15:0),.RCO(DELAYED?20:0),
 .FFQ(DELAYED?13:0),.GATE(DELAYED?10:0),.ROM(DELAYED?70:0))
 dut(count_clk,sample_clk,ph[1],por_n,color,hs,vs,visible,rgb,h,v,init);
 integer i,x,y;
 task start;
   begin
     por_n=0;#100;
     if({hs,vs,visible,rgb}!==11'b11000000000) $fatal(1,"unsafe POR");
     por_n=1;
     // The second release edge precedes the first valid PH4 preload.
     repeat(2) @(posedge ph[1]);
     @(posedge count_clk);
   end
 endtask
 task check_pixel(input integer index);
   begin
     @(posedge sample_clk);#16;
     x=index%199;y=(index/199)%525;
     if(h!==x+57 || v!==y+3571) $fatal(1,"shifted count mismatch at %d h=%d v=%d",index,h,v);
     if(hs!==!(x>=163&&x<187)||vs!==!(y>=490&&y<492)||visible!==(x<159&&y<480))
       $fatal(1,"shifted sync/blank mismatch at %d",index);
     if(rgb!==(visible?color:8'b0)) $fatal(1,"shifted color mismatch at %d",index);
   end
 endtask
 initial begin
   start;
   for(i=0;i<208950;i=i+1) begin
     if(i==11750 || i==97520) run=0;
     if(i==11887 || i==97595) run=1;
     check_pixel(i);
   end
   start;run=1;
   for(i=0;i<201;i=i+1) check_pixel(i);
   $display("PASS shifted raster 208950 positions plus 201 restart checks, independent RUN, delayed=%0d",DELAYED);
   $finish;
 end
 initial begin #40000000;$fatal(1,"timeout");end
endmodule
