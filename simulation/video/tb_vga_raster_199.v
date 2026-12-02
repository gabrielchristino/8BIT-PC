`timescale 1ns/1ps
module tb_vga_raster_199;
 parameter DELAYED = 0;
 localparam H_TOTAL=199, V_TOTAL=525;
 localparam SAMPLE_CHECK_NS=DELAYED ? 16 : 1;
 reg clk=0,por_n=1,run=1,broken=0,early_sample=0;
 always #16 clk=~clk;
 wire [4:0] ph;
 wire frame_clk;
 phase_ring phases(clk,por_n,ph,frame_clk);
 reg [7:0] cpu_color;
 always @(posedge frame_clk or negedge run)
   if(!run) cpu_color<=0;
   else cpu_color<=cpu_color+1'b1;
 wire scan_reset_n=por_n & (~broken | run);
 wire sample_clk=early_sample ? ph[2] : ph[3];
 wire video_frame_clk;
 // Adversarial skew: the local count edge arrives 20 ns after the source edge.
 assign #(DELAYED ? 20 : 0) video_frame_clk=frame_clk;
 wire hsync_n,vsync_n,visible;
 wire [7:0] rgb332,h;
 wire [11:0] v;
 vga_raster_199 #(
   .COUNTER_Q(DELAYED ? 20 : 0), .COUNTER_CARRY(DELAYED ? 20.2 : 0),
   .REGISTER_Q(DELAYED ? 13 : 0), .INV(DELAYED ? 9 : 0),
   .NAND2(DELAYED ? 9.5 : 0), .NAND4(DELAYED ? 12.3 : 0),
   .NOR2(DELAYED ? 12.2 : 0), .OR2(DELAYED ? 10 : 0)
 ) dut(video_frame_clk,sample_clk,ph[1],scan_reset_n,cpu_color,hsync_n,vsync_n,visible,rgb332,h,v);
 integer release_edges;
 always @(posedge ph[1] or negedge por_n) begin
   if(!por_n) release_edges=0;
   else if(release_edges<2) release_edges=release_edges+1;
 end
 integer x,y;
 always @(posedge frame_clk or negedge por_n) begin
   if(!por_n || release_edges<2) begin x=0;y=0;end
   else if(x+1==H_TOTAL) begin
     x=0;
     y=(y+1==V_TOTAL) ? 0 : y+1;
   end else x=x+1;
 end

 realtime last_sample=0;
 always @(posedge sample_clk) last_sample=$realtime;
 always @(hsync_n or vsync_n or visible)
   if(scan_reset_n && release_edges==2 && $realtime-last_sample>(DELAYED ? 13 : 0))
     $fatal(1,"raster output changed outside the sample edge");

 reg expected_active;
 reg [255:0] colors_seen=0;
 integer i,h_low=0,v_low=0,active_ticks=0,lines=0,frames=0;
 task compare_sample;
   begin
     @(posedge sample_clk);#SAMPLE_CHECK_NS;
     if(h!==x || v!==y) $fatal(1,"raster position mismatch x=%d y=%d h=%d v=%d",x,y,h,v);
     expected_active=x<159 && y<480;
     if(hsync_n!==!(x>=163 && x<187) || vsync_n!==!(y>=490 && y<492) || visible!==expected_active)
       $fatal(1,"sync/blank mismatch x=%d y=%d",x,y);
     if(rgb332!==(expected_active ? cpu_color : 8'b0))
       $fatal(1,"RGB332 mismatch x=%d y=%d",x,y);
     if(expected_active) colors_seen[cpu_color]=1;
   end
 endtask

 task release_por;
   begin
     por_n=1;run=1;
     @(posedge ph[1]);#SAMPLE_CHECK_NS;
     if({hsync_n,vsync_n,visible,rgb332}!==11'b11000000000 || h!==0 || v!==0)
       $fatal(1,"unsafe output after first release edge");
     @(posedge ph[1]);#SAMPLE_CHECK_NS;
   end
 endtask

 initial begin
   broken=$test$plusargs("reset_on_run");
   early_sample=$test$plusargs("sample_on_ph2");
   por_n=0;run=0;#100;
   if({hsync_n,vsync_n,visible,rgb332}!==11'b11000000000) $fatal(1,"unsafe power-reset output");
   release_por;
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
   release_por;
   repeat(H_TOTAL+2) compare_sample;
   $display("PASS 208950 raster ticks, 1050 lines, 2 frames, 256 colors, independent CPU reset and restart delayed=%0d",DELAYED);
   $finish;
 end
 initial begin #40000000;$fatal(1,"timeout");end
endmodule
