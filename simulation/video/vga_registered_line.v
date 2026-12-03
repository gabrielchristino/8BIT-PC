`timescale 1ns/1ps
// Isolated registered-line alternative: reuse U47B and move INIT to FRAME.
// Event-delay screening, not electrical qualification; internal carries still open.
module vga_registered_line #(
 parameter realtime CQ=0, RCO=0, FFQ=0, GATE=0, ROM=0
)(
 input wire h_clk, v_clk, frame_clk, sample_clk, release_clk, por_n,
 input wire raw_carry, early_init,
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
 wire init_clock=early_init ? h_clk : frame_clk;
 act74 initialize(init_clock,1'b1,1'b1,local_n,init_raw,);
 assign #(FFQ) init=init_raw;
 wire [7:0] hq;
 wire [11:0] vq;
 wire hc0_raw,hc1_raw,vc0_raw,vc1_raw,vc2_raw;
 wire hc0,hc1,vc0,vc1,vc2;
 assign #(CQ) h=hq,v=vq;
 assign #(RCO) hc0=hc0_raw,hc1=hc1_raw,vc0=vc0_raw,vc1=vc1_raw,vc2=vc2_raw;
 wire h_not_last,v_not_last,h_load_n,v_load_n;
 wire line_raw,line_q,line_en;
 act74 line_register(release_clk,hc1,1'b1,local_n,line_raw,);
 assign #(FFQ) line_q=line_raw;
 assign line_en=raw_carry ? hc1 : line_q;
 nand #(GATE) g0(h_not_last,hc1,1'b1);
 nand #(GATE) g1(v_not_last,line_en,vc2);
 and #(GATE) g2(h_load_n,init,h_not_last);
 and #(GATE) g3(v_load_n,init,v_not_last);
 act161 h0(h_clk,local_n,h_load_n,1'b1,1'b1,4'h9,hq[3:0],hc0_raw);
 act161 h1(h_clk,local_n,h_load_n,1'b1,hc0,4'h3,hq[7:4],hc1_raw);
 act161 v0(v_clk,local_n,v_load_n,line_en,1'b1,4'h3,vq[3:0],vc0_raw);
 act161 v1(v_clk,local_n,v_load_n,line_en,vc0,4'hf,vq[7:4],vc1_raw);
 act161 v2(v_clk,local_n,v_load_n,line_en,vc1,4'hd,vq[11:8],vc2_raw);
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
