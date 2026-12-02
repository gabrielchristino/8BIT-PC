// Functional integration with external RUN; no reset-drain or electrical delays.
module cpu_core_ksel_candidate #(parameter PHASED_INPUT=0,TAGGED_KSEL=0)(input wire clk,run,input wire [7:0] columns,
 output wire [15:0] pc,output wire [7:0] out_data,acc,opb,mar_l,mar_h,
 output wire [4:0] ph,output wire frame_clk,
 output wire [7:0] dq,output wire pending,store_oe_n,ram_oe_n,ram_we_n,output wire [7:0] ksel);
 wire [7:0] opcode,imm,bus_data,mem_data,store_next,store;
 wire [4:0] dst_clk;
 wire pc_load_n,pc_clk,write_req;
 wire [3:0] carry;
 wire [15:0] target={mar_h,imm};
 phase_ring phases(clk,run,ph,frame_clk);
 act74 u9(clk,ph[4],1'b1,run,pc_clk,);
 genvar i;
 generate for(i=0;i<4;i=i+1) begin: counters
  act161 counter(pc_clk,run,pc_load_n,1'b1,(i==0?1'b1:carry[i-1]),target[i*4+:4],pc[i*4+:4],carry[i]);
 end endgenerate
 flash_read #(.IMAGE("reports/rom_op.hex")) u14({1'b0,pc},1'b0,1'b0,1'b1,opcode);
 flash_read #(.IMAGE("reports/rom_imm.hex")) u15({1'b0,pc},1'b0,1'b0,1'b1,imm);
 wire [7:0] stage1,in_data;
 wire sample_clk=PHASED_INPUT ? ph[1] : frame_clk;
 keyboard_control_candidate #(.TAGGED_KSEL(TAGGED_KSEL))
   control(clk,run,ph[3],sample_clk,frame_clk,opcode,acc[7],imm,columns,dst_clk,pc_load_n,ksel,stage1,in_data);
 cpu_bus_ksel_candidate datapath(opcode[5:0],imm,mem_data,in_data,dst_clk,bus_data,opb,acc,out_data,mar_l,mar_h);
 act574 u42(ph[4],1'b0,bus_data,store_next);
 act574 u43(frame_clk,1'b0,store_next,store);
 sram_control memory_control(clk,run,frame_clk,run,ph,opcode[5:0],pending,write_req,store_oe_n,ram_oe_n,ram_we_n);
 act244 u41(store,{2{store_oe_n}},dq);
 act244 u51(dq,2'b00,mem_data);
 sram_async u40({mar_h[6:0],mar_l},dq,1'b0,ram_oe_n,ram_we_n);
endmodule
