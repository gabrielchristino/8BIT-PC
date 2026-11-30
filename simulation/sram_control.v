// Rev9 SRAM control subset U44-U49, U54. Functional, zero delay.
module sram_control(input wire clk,run,frame_clk,exec_allow,
 input wire [4:0] ph,input wire [5:0] op,
 output wire pending,write_req,store_oe_n,ram_oe_n,ram_we_n);
 wire sampled;
 wire dst5=op[4]&op[2];
 act151 u44({4'b0,dst5,1'b0,dst5,dst5},{op[3],op[1:0]},1'b0,write_req,);
 act74 u45a(clk,write_req,1'b1,run,sampled,);
 act74 u45b(frame_clk,sampled&exec_allow,1'b1,run,pending,);
 act74 u46a(clk,~ph[0]&~ph[4]&pending,1'b1,run,,store_oe_n);
 act74 u46b(clk,~ph[0]&~ph[4]&~pending,1'b1,run,,ram_oe_n);
 act74 u47a(clk,pending&ph[1],1'b1,run,,ram_we_n);
endmodule
