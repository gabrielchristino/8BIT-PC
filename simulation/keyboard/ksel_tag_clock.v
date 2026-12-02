// Candidate decode using the two spare outputs of the opcode Flash.
module ksel_tag_clock(input wire clk, run, ph3, req_block,
 input wire [1:0] tag, output wire legacy_block, ksel_clk);
 wire [7:0] decoded_n;
 assign legacy_block=tag[0];
 act138 decode({1'b0,tag},ph3,req_block,1'b0,decoded_n);
 act74 capture(clk,decoded_n[1],run,1'b1,,ksel_clk);
endmodule
