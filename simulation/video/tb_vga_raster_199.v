`timescale 1ns/1ps
module tb_vga_raster_199;
 localparam H_TOTAL=199, V_TOTAL=525;
 reg clk=0,por_n=1,run=1,broken=0;
 always #16 clk=~clk;
 wire [4:0] ph;
 wire frame_clk;
 phase_ring phases(clk,por_n,ph,frame_clk);
 reg [7:0] cpu_color;
 always @(posedge frame_clk or negedge run)
   if(!run) cpu_color<=0;
   else cpu_color<=cpu_color+1'b1;
 wire scan_reset_n=por_n & (~broken | run);
 wire hsync_n,vsync_n,visible;
 wire [7:0] rgb332,h;
 wire [11:0] v;
 vga_raster_199 dut(frame_clk,ph[2],scan_reset_n,cpu_color,hsync_n,vsync_n,visible,rgb332,h,v);
 integer x,y;
 always @(posedge frame_clk or negedge por_n) begin
   if(!por_n) begin x=0;y=0;end
   else if(x+1==H_TOTAL) begin
     x=0;
     y=(y+1==V_TOTAL) ? 0 : y+1;
   end else x=x+1;
 end

 time last_sample=0;
 always @(posedge ph[2]) last_sample=$time;
 always @(hsync_n or vsync_n or visible)
   if(scan_reset_n && $time!=last_sample) $fatal(1,"raster output changed outside PH2");

 reg expected_active;
 reg [255:0] colors_seen=0;
 integer i,h_low=0,v_low=0,active_ticks=0,lines=0,frames=0;
 task compare_sample;
   begin
     @(posedge ph[2]);#1;
     if(h!==x || v!==y) $fatal(1,"raster position mismatch x=%d y=%d h=%d v=%d",x,y,h,v);
     expected_active=x<159 && y<480;
     if(hsync_n!==!(x>=163 && x<187) || vsync_n!==!(y>=490 && y<492) || visible!==expected_active)
       $fatal(1,"sync/blank mismatch x=%d y=%d",x,y);
     if(rgb332!==(expected_active ? cpu_color : 8'b0))
       $fatal(1,"RGB332 mismatch x=%d y=%d",x,y);
     if(expected_active) colors_seen[cpu_color]=1;
   end
 endtask

 initial begin
   broken=$test$plusargs("reset_on_run");
   por_n=0;run=0;#100;
   if({hsync_n,vsync_n,visible,rgb332}!==11'b11000000000) $fatal(1,"unsafe power-reset output");
   por_n=1;run=1;
   for(i=0;i<2*H_TOTAL*V_TOTAL;i=i+1) begin
     if(i==11750 || i==490*H_TOTAL+10) run=0;
     if(i==11887 || i==490*H_TOTAL+85) run=1;
     compare_sample;
     if(!hsync_n) h_low=h_low+1;
     if(!vsync_n) v_low=v_low+1;
     if(visible) active_ticks=active_ticks+1;
     if(x==H_TOTAL-1) begin
       if(h_low!=24 || active_ticks!=(y<480 ? 159 : 0))
         $fatal(1,"wrong line width y=%d sync=%d active=%d",y,h_low,active_ticks);
       h_low=0;
       active_ticks=0;
       lines=lines+1;
       if(y==V_TOTAL-1) begin
         if(v_low!=2*H_TOTAL) $fatal(1,"wrong vertical width");
         v_low=0;
         frames=frames+1;
       end
     end
   end
   if(lines!=2*V_TOTAL || frames!=2 || colors_seen!=={256{1'b1}})
     $fatal(1,"coverage lines=%d frames=%d colors=%h",lines,frames,colors_seen);
   por_n=0;#97;
   if({hsync_n,vsync_n,visible,rgb332}!==11'b11000000000) $fatal(1,"unsafe reasserted POR output");
   por_n=1;
   repeat(H_TOTAL+2) compare_sample;
   $display("PASS 208950 raster ticks, 1050 lines, 2 frames, 256 colors, independent CPU reset and restart");
   $finish;
 end
 initial begin #40000000;$fatal(1,"timeout");end
endmodule
