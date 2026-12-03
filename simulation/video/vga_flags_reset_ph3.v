`timescale 1ns/1ps
// Isolated flags70 reset alternative: U47B releases ACT273 MR at PH3.
// Reset-buffer delays modeled independently; no transistor/metastability model.
module vga_flags_reset_ph3 #(
 parameter realtime CQ=0, RCO=0, FFQ=0, GATE=0, ROM=0, RESET_BUF=0, RESET_ROUTE=0
)(
 input wire h0_clk,h1_clk,v0_clk,v1_clk,v2_clk,frame_clk,sample_clk,release_clk,por_n,
 input wire [2:0] fault,
 input wire bypass_reset,
 input wire [7:0] color,
 output wire hs_n,vs_n,visible,
 output wire [7:0] rgb,
 output wire [7:0] h,
 output wire [11:0] v,
 output wire init
);
 wire stage_raw,local_raw,stage,local_n,init_raw;
 act74 release1(release_clk,1'b1,1'b1,por_n,stage_raw,);
 act74 release2(release_clk,stage,1'b1,por_n,local_raw,);
 assign #(FFQ) stage=stage_raw,local_n=local_raw;
 wire reset_b,reset_c,reset_a,mr_raw,mr_delayed,flags_mr_n;
 assign #(RESET_BUF) reset_a=local_n,reset_b=local_n,reset_c=local_n;
 act74 release_flags(sample_clk,1'b1,1'b1,reset_b,mr_raw,);
 assign #(FFQ+RESET_ROUTE) mr_delayed=mr_raw;
 assign flags_mr_n=bypass_reset ? reset_c : mr_delayed;
 act74 initialize(frame_clk,1'b1,1'b1,reset_b,init_raw,);
 assign #(FFQ) init=init_raw;
 wire [7:0] hq;
 wire [11:0] vq;
 wire hc0_raw,hc1_raw,vc0_raw,vc1_raw,vc2_raw;
 wire hc0,hc1,vc0,vc1,vc2;
 assign #(CQ) h=hq,v=vq;
 assign #(RCO) hc0=hc0_raw,hc1=hc1_raw,vc0=vc0_raw,vc1=vc1_raw,vc2=vc2_raw;
 // Capture five independent nibble terminal flags in one ACT273.
 // No clocked U47B, no dependency on a raw carry at the count edge.
 reg [7:0] flags_raw;
 always @(posedge release_clk or negedge flags_mr_n)
  if(!flags_mr_n) flags_raw<=8'b0;
  else flags_raw<={3'b0,vc2,vc1,vc0,hc1,hc0};
 wire [7:0] flags;
 assign #(FFQ) flags=flags_raw;
 wire line_en,line_n,h_upper_en,v_mid_en,v_upper_en,v_not_last,h_load_n,v_load_n;
 wire v_full,normal_upper,raw_v_mid,raw_v_full,mutant_upper;
 and #(GATE) g_line(line_en,flags[0],flags[1]);
 nand #(GATE) g_line_n(line_n,flags[0],flags[1]);
 assign h_upper_en=(fault==1)?hc0:flags[0];
 and #(GATE) g_mid(v_mid_en,line_en,(fault==2)?vc0:flags[2]);
 and #(GATE) g_high(normal_upper,v_mid_en,flags[3]);
 and #(GATE) g_full(v_full,flags[2],flags[3],flags[4]);
 // These raw paths exist ONLY in the mutation fixture, not the proposed circuit.
 and #(GATE) mut_mid(raw_v_mid,vc0,vc1);
 and #(GATE) mut_full(raw_v_full,vc0,vc1,vc2);
 and #(GATE) mut_high(mutant_upper,line_en,raw_v_mid);
 assign v_upper_en=(fault==3)?mutant_upper:normal_upper;
 nand #(GATE) g_v(v_not_last,line_en,(fault==4)?raw_v_full:v_full);
 and #(GATE) g_hload(h_load_n,init,line_n);
 and #(GATE) g_vload(v_load_n,init,v_not_last);
 act161 h0(h0_clk,reset_a,h_load_n,1'b1,1'b1,4'h9,hq[3:0],hc0_raw);
 act161 h1(h1_clk,reset_b,h_load_n,h_upper_en,1'b1,4'h3,hq[7:4],hc1_raw);
 act161 v0(v0_clk,reset_a,v_load_n,line_en,1'b1,4'h3,vq[3:0],vc0_raw);
 act161 v1(v1_clk,reset_a,v_load_n,v_mid_en,1'b1,4'hf,vq[7:4],vc1_raw);
 act161 v2(v2_clk,reset_b,v_load_n,v_upper_en,1'b1,4'hd,vq[11:8],vc2_raw);
 reg [7:0] lut[0:131071];
 initial $readmemh("reports/compact-raster.hex",lut);
 wire [7:0] word;
 assign #(ROM) word=lut[{v[9:0],h[7:1]}];
 wire hs_raw,vs_raw,vis_raw;
 // Preset sync high, clear visible low while reset asserted.
 act74 sync_h(sample_clk,word[0],reset_c,1'b1,hs_raw,);
 act74 sync_v(sample_clk,word[1],reset_c,1'b1,vs_raw,);
 act74 active(sample_clk,word[2],1'b1,reset_c,vis_raw,);
 assign #(FFQ) hs_n=hs_raw,vs_n=vs_raw,visible=vis_raw;
 assign rgb=color & {8{visible}};
endmodule
