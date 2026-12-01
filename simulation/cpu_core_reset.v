// Rev9 functional reset chain U8/U54; ideal clocks, external POR.
module cpu_core_reset(input wire clk,por_n,reset_req_n,input wire [1:0] in_bits,
 output wire [15:0] pc,output wire [7:0] out_data,acc,opb,mar_l,mar_h,
 output wire [4:0] ph,output wire frame_clk,
 output wire [7:0] dq,output wire pending,store_oe_n,ram_oe_n,ram_we_n,run,exec_allow);
 wire [7:0] opcode,imm,bus_data,mem_data,store_next,store;
 wire [4:0] dst_clk;
 wire pc_load_n,pc_clk,write_req;
 wire [3:0] carry;
 wire [15:0] target={mar_h,imm};
 wire req_sample_n;
 phase_ring phases(clk,por_n,ph,frame_clk);
 act74 u8a(frame_clk,reset_req_n,1'b1,por_n,req_sample_n,);
 act74 u8b(frame_clk,req_sample_n,1'b1,por_n,run,);
 assign exec_allow=req_sample_n & run;
 act74 u9(clk,ph[4]&exec_allow,1'b1,run,pc_clk,);
 genvar i;
 generate for(i=0;i<4;i=i+1) begin: counters
  act161 counter(pc_clk,run,pc_load_n,1'b1,(i==0?1'b1:carry[i-1]),target[i*4+:4],pc[i*4+:4],carry[i]);
 end endgenerate
 flash_read #(.IMAGE("reports/rom_op.hex")) u14({1'b0,pc},1'b0,1'b0,1'b1,opcode);
 flash_read #(.IMAGE("reports/rom_imm.hex")) u15({1'b0,pc},1'b0,1'b0,1'b1,imm);
 cpu_control control(clk,run,ph[3]&exec_allow,opcode[5:0],acc[7],dst_clk,pc_load_n);
 cpu_bus datapath(opcode[5:0],imm,mem_data,in_bits,dst_clk,bus_data,opb,acc,out_data,mar_l,mar_h);
 act574 u42(ph[4],1'b0,bus_data,store_next);
 act574 u43(frame_clk,1'b0,store_next,store);
 sram_control memory_control(clk,run,frame_clk,exec_allow,ph,opcode[5:0],pending,write_req,store_oe_n,ram_oe_n,ram_we_n);
 act244 u41(store,{2{store_oe_n}},dq);
 act244 u51(dq,2'b00,mem_data);
 sram_async u40({mar_h[6:0],mar_l},dq,1'b0,ram_oe_n,ram_we_n);
endmodule
