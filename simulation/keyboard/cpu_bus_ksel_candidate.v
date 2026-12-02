// Rev9 U20-U34 logical datapath. Control clocks and RAM receiver external.
module cpu_bus_ksel_candidate(input wire [5:0] op,input wire [7:0] imm,mem_data,
 input wire [7:0] in_bits,input wire [4:0] dst_clk,
 output wire [7:0] bus_data,opb,acc,out_data,mar_l,mar_h);
 wire [7:0] add,nand_data;
 wire [7:0] in_data=in_bits;
 wire [2:0] sel={op[5],op[1:0]};
 flash_read #(.IMAGE("reports/alu_add.hex")) u20({1'b0,opb,acc},1'b0,1'b0,1'b1,add);
 flash_read #(.IMAGE("reports/alu_nand.hex")) u21({1'b0,opb,acc},1'b0,1'b0,1'b1,nand_data);
 genvar i;
 generate for(i=0;i<8;i=i+1) begin: muxes
  act151 m({in_data[i],mem_data[i],nand_data[i],imm[i],in_data[i],mem_data[i],add[i],imm[i]},sel,1'b0,bus_data[i],);
 end endgenerate
 act574 u30(dst_clk[0],1'b0,bus_data,opb);
 act574 u31(dst_clk[1],1'b0,bus_data,acc);
 act574 u32(dst_clk[2],1'b0,bus_data,out_data);
 act574 u33(dst_clk[3],1'b0,bus_data,mar_l);
 act574 u34(dst_clk[4],1'b0,bus_data,mar_h);
endmodule
