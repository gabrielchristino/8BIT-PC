// Functional subset: U4-U7 destination clocks and U16/U17 jump logic.
// RUN is supplied externally; reset drain and SRAM authorization not modeled.
module cpu_control(input wire clk,run,ph3,input wire [5:0] op,input wire acc7,
 output wire [4:0] dst_clk,output wire pc_load_n);
 wire [7:0] decoded_n;
 wire [3:0] nand_y,and_y;
 act138 u4(op[4:2],ph3,1'b0,1'b0,decoded_n);
 genvar i;
 generate for(i=0;i<5;i=i+1) begin: capture
  // Active-low preset forces Q=1, hence Q_N (destination clock)=0.
  act74 ff(clk,decoded_n[i],run,1'b1,,dst_clk[i]);
 end endgenerate
 act08 u17({3'b0,op[3]},{3'b0,op[4]},and_y);
 act00 u16({1'b0,nand_y[1],op[2],acc7},{1'b0,and_y[0],nand_y[0],acc7},nand_y);
 assign pc_load_n=nand_y[2];
endmodule
