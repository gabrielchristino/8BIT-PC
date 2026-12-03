`timescale 1ns/1ps
// 70-IC comparison: independent nibble terminals and registered prefixes.
// Reuse U47B; one additional ACT273, two spare gates outside raster.
module vga_registered_prefix #(
 parameter realtime CQ=0, RCO=0, FFQ=0, GATE=0, ROM=0
)(
 input wire h0_clk,h1_clk,v0_clk,v1_clk,v2_clk,frame_clk,sample_clk,release_clk,por_n,
 input wire [2:0] fault,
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
 act74 initialize(frame_clk,1'b1,1'b1,local_n,init_raw,);
 assign #(FFQ) init=init_raw;
 wire [7:0] hq;
 wire [11:0] vq;
 wire hc0_raw,hc1_raw,vc0_raw,vc1_raw,vc2_raw;
 wire hc0,hc1,vc0,vc1,vc2;
 assign #(CQ) h=hq,v=vq;
 assign #(RCO) hc0=hc0_raw,hc1=hc1_raw,vc0=vc0_raw,vc1=vc1_raw,vc2=vc2_raw;
 // All ENT tied high: each RCO reports its OWN nibble terminal,
 // not a prefix that depends on another registered enable.
 wire raw_h_not_last,raw_v_mid,raw_v_full;
 nand #(GATE) pre_h(raw_h_not_last,hc0,hc1);
 and #(GATE) pre_vm(raw_v_mid,vc0,vc1);
 and #(GATE) pre_vf(raw_v_full,vc0,vc1,vc2);
 // Reuse U47B complementary outputs, one additional ACT273.
 wire line_n_raw,line_raw,line_n,line_en;
 act74 line_register(release_clk,raw_h_not_last,1'b1,local_n,line_n_raw,line_raw);
 assign #(FFQ) line_n=line_n_raw,line_en=line_raw;
 reg [7:0] prefix_raw;
 always @(posedge release_clk or negedge local_n)
  if(!local_n) prefix_raw<=8'b0;
  else prefix_raw<={4'b0,raw_v_full,raw_v_mid,vc0,hc0};
 wire [7:0] prefix;
 assign #(FFQ) prefix=prefix_raw;
 wire h_upper_en,v_mid_en,v_upper_en,v_not_last,h_load_n,v_load_n;
 assign h_upper_en=(fault==1)?hc0:prefix[0];
 and #(GATE) g_mid(v_mid_en,line_en,(fault==2)?vc0:prefix[1]);
 and #(GATE) g_high(v_upper_en,line_en,(fault==3)?raw_v_mid:prefix[2]);
 nand #(GATE) g_v(v_not_last,line_en,(fault==4)?raw_v_full:prefix[3]);
 and #(GATE) g_hload(h_load_n,init,line_n);
 and #(GATE) g_vload(v_load_n,init,v_not_last);
 act161 h0(h0_clk,local_n,h_load_n,1'b1,1'b1,4'h9,hq[3:0],hc0_raw);
 act161 h1(h1_clk,local_n,h_load_n,h_upper_en,1'b1,4'h3,hq[7:4],hc1_raw);
 act161 v0(v0_clk,local_n,v_load_n,line_en,1'b1,4'h3,vq[3:0],vc0_raw);
 act161 v1(v1_clk,local_n,v_load_n,v_mid_en,1'b1,4'hf,vq[7:4],vc1_raw);
 act161 v2(v2_clk,local_n,v_load_n,v_upper_en,1'b1,4'hd,vq[11:8],vc2_raw);
 reg [7:0] lut[0:131071];
 initial $readmemh("reports/compact-raster.hex",lut);
 wire [7:0] word;
 assign #(ROM) word=lut[{v[9:0],h[7:1]}];
 wire hs_raw,vs_raw,vis_raw;
 // Preset sync high, clear visible low while reset asserted.
 act74 sync_h(sample_clk,word[0],local_n,1'b1,hs_raw,);
 act74 sync_v(sample_clk,word[1],local_n,1'b1,vs_raw,);
 act74 active(sample_clk,word[2],1'b1,local_n,vis_raw,);
 assign #(FFQ) hs_n=hs_raw,vs_n=vs_raw,visible=vis_raw;
 assign rgb=color & {8{visible}};
endmodule
