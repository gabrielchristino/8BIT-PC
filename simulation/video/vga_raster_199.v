// Functional model of the 74-series raster, without gate delays.
module vga_raster_199(input wire frame_clk, sample_clk, por_n,
 input wire [7:0] out_rgb332, output wire hsync_n, vsync_n, visible,
 output wire [7:0] rgb332, output wire [7:0] h, output wire [11:0] v);
 wire [1:0] h_carry;
 wire [2:0] v_carry;
 // The first reachable match is 198 (0xc6) or 524 (0x20c).
 wire line_last=h[7]&h[6]&h[2]&h[1];
 wire frame_last=v[9]&v[3]&v[2];
 wire h_load_n=~line_last;
 wire v_load_n=~(line_last&frame_last);
 genvar part;
 generate
   for(part=0;part<2;part=part+1) begin: horizontal
     act161 counter(frame_clk,por_n,h_load_n,1'b1,
                    part==0 ? 1'b1 : h_carry[part-1],4'b0,h[part*4+:4],h_carry[part]);
   end
   for(part=0;part<3;part=part+1) begin: vertical
     act161 counter(frame_clk,por_n,v_load_n,line_last,
                    part==0 ? 1'b1 : v_carry[part-1],4'b0,v[part*4+:4],v_carry[part]);
   end
 endgenerate
 wire hblank=h[7] & (h[6] | h[5] | (&h[4:0]));
 wire vblank=v[9] | (&v[8:5]);
 wire low_five_at_least_three=h[4] | h[3] | h[2] | (h[1] & h[0]);
 wire low_five_at_least_twenty_seven=h[4] & h[3] & (h[2] | (h[1] & h[0]));
 wire hsync=h[7] & ~h[6] & h[5] & low_five_at_least_three & ~low_five_at_least_twenty_seven;
 wire vsync=v[11:1]==11'd245;
 // Capture after the counter edge. These latches never receive CPU RUN.
 act74 h_output(sample_clk,hsync,1'b1,por_n,,hsync_n);
 act74 v_output(sample_clk,vsync,1'b1,por_n,,vsync_n);
 act74 active_output(sample_clk,~(hblank|vblank),1'b1,por_n,visible,);
 assign rgb332=out_rgb332 & {8{visible}};
endmodule
