`timescale 1ns/1ps

// Gates use zero delay in the functional regression. The delayed fixture
// sets each family to its published 50 pF corner and adds a route allowance.
module vga_raster_199 #(
 parameter realtime COUNTER_Q=0, COUNTER_CARRY=0, REGISTER_Q=0,
 parameter realtime INV=0, NAND2=0, NAND4=0, NOR2=0, OR2=0
)(
 input wire frame_clk, sample_clk, release_clk, por_n,
 input wire [7:0] out_rgb332,
 output wire hsync_n, vsync_n, visible,
 output wire [7:0] rgb332, h,
 output wire [11:0] v
);
 wire release_stage_raw, local_reset_raw, release_stage, local_reset_n;
 act74 reset_sync_1(release_clk,1'b1,1'b1,por_n,release_stage_raw,);
 act74 reset_sync_2(release_clk,release_stage,1'b1,por_n,local_reset_raw,);
 assign #(REGISTER_Q) release_stage=release_stage_raw;
 assign #(REGISTER_Q) local_reset_n=local_reset_raw;

 wire [7:0] horizontal_q;
 wire [11:0] vertical_q;
 wire h_carry_raw, v_carry_raw, h_carry, v_carry;
 assign #(COUNTER_Q) h=horizontal_q;
 assign #(COUNTER_Q) v=vertical_q;
 assign #(COUNTER_CARRY) h_carry=h_carry_raw;
 assign #(COUNTER_CARRY) v_carry=v_carry_raw;

 wire h_load_n, v_load_n, line_enable, h_upper_enable, v_middle_enable, v_upper_enable;
 act161 h_low(frame_clk,local_reset_n,h_load_n,1'b1,1'b1,4'b0,horizontal_q[3:0],h_carry_raw);
 act161 h_high(frame_clk,local_reset_n,h_load_n,1'b1,h_upper_enable,4'b0,horizontal_q[7:4],);
 act161 v_low(frame_clk,local_reset_n,v_load_n,line_enable,1'b1,4'b0,vertical_q[3:0],v_carry_raw);
 act161 v_middle(frame_clk,local_reset_n,v_load_n,line_enable,v_middle_enable,4'b0,vertical_q[7:4],);
 act161 v_high(frame_clk,local_reset_n,v_load_n,line_enable,v_upper_enable,4'b0,vertical_q[11:8],);

 wire h_last_n, v_last_n, v_frame_load_n, v_carry_n, v_middle_not_full, v_upper_carry;
 // These are the first reachable matches, at 198 and 524.
 nand #(NAND4) h_last(h_last_n,h[7],h[6],h[2],h[1]);
 nand #(NAND4) v_last(v_last_n,v[9],v[3],v[2],1'b1);
 or #(OR2) frame_last(v_frame_load_n,h_last_n,v_last_n);
 not #(INV) v_low_carry_inv(v_carry_n,v_carry);
 nand #(NAND4) v_mid_full(v_middle_not_full,v[7],v[6],v[5],v[4]);
 nor #(NOR2) v_final_carry(v_upper_carry,v_carry_n,v_middle_not_full);

 // Register loads and enables in PH3, then hold them over the count edge.
 wire h_load_raw, v_load_raw, line_enable_raw, h_en_raw, v_mid_en_raw, v_hi_en_raw;
 act74 capture_h_load(sample_clk,h_last_n,local_reset_n,1'b1,h_load_raw,line_enable_raw);
 act74 capture_v_load(sample_clk,v_frame_load_n,local_reset_n,1'b1,v_load_raw,);
 act74 capture_h_enable(sample_clk,h_carry,1'b1,local_reset_n,h_en_raw,);
 act74 capture_v_mid_enable(sample_clk,v_carry,1'b1,local_reset_n,v_mid_en_raw,);
 act74 capture_v_hi_enable(sample_clk,v_upper_carry,1'b1,local_reset_n,v_hi_en_raw,);
 assign #(REGISTER_Q) h_load_n=h_load_raw, v_load_n=v_load_raw, line_enable=line_enable_raw;
 assign #(REGISTER_Q) h_upper_enable=h_en_raw, v_middle_enable=v_mid_en_raw, v_upper_enable=v_hi_en_raw;

 wire nh2, nh3, nh4, nh5, nh6, nv2, nv4, nv9;
 not #(INV) hn2(nh2,h[2]), hn3(nh3,h[3]), hn4(nh4,h[4]), hn5(nh5,h[5]), hn6(nh6,h[6]);
 not #(INV) vn2(nv2,v[2]), vn4(nv4,v[4]), vn9(nv9,v[9]);

 // HSYNC is the intersection of coarse 0xa0..0xbf and fine 3..26.
 wire h_low2_n, h_at_least_3, h_below_27_a, h_below_27_b, h_group_n, h_window_n, hsync;
 nand #(NAND2) h_ll(h_low2_n,h[1],h[0]);
 nand #(NAND4) h_begin(h_at_least_3,nh4,nh3,nh2,h_low2_n);
 nand #(NAND4) h_end_a(h_below_27_a,h[4],h[3],h[2],1'b1);
 nand #(NAND4) h_end_b(h_below_27_b,h[4],h[3],h[1],h[0]);
 nand #(NAND4) h_group(h_group_n,h[7],nh6,h[5],1'b1);
 nand #(NAND4) h_window(h_window_n,h_at_least_3,h_below_27_a,h_below_27_b,1'b1);
 nor #(NOR2) hs_decode(hsync,h_group_n,h_window_n);

 // v[8:1] = 245 matches only 490 and 491 in the reachable vertical range.
 wire v_hi_n, v_lo_n, vsync;
 nand #(NAND4) v_hi(v_hi_n,v[8],v[7],v[6],v[5]);
 nand #(NAND4) v_lo(v_lo_n,nv4,v[3],nv2,v[1]);
 nor #(NOR2) vs_decode(vsync,v_hi_n,v_lo_n);

 // The first blanked horizontal position is 159. v_hi_n is shared with VSYNC.
 wire h_low_four_n, h_low_four, h_boundary_n, h_later, h_later_n, blank;
 nand #(NAND4) h_ones(h_low_four_n,h[4],h[3],h[2],h[1]);
 not #(INV) h_ones_inv(h_low_four,h_low_four_n);
 nand #(NAND4) h_boundary(h_boundary_n,h[7],h[0],h_low_four,1'b1);
 nand #(NAND2) h_hi(h_later,nh6,nh5);
 nand #(NAND2) h_after(h_later_n,h[7],h_later);
 nand #(NAND4) blank_decode(blank,h_boundary_n,h_later_n,nv9,v_hi_n);

 wire hsync_raw_n, vsync_raw_n, visible_raw;
 act74 h_output(sample_clk,hsync,1'b1,local_reset_n,,hsync_raw_n);
 act74 v_output(sample_clk,vsync,1'b1,local_reset_n,,vsync_raw_n);
 act74 active_output(sample_clk,blank,local_reset_n,1'b1,,visible_raw);
 assign #(REGISTER_Q) hsync_n=hsync_raw_n, vsync_n=vsync_raw_n, visible=visible_raw;
 assign rgb332=out_rgb332 & {8{visible}};
endmodule
