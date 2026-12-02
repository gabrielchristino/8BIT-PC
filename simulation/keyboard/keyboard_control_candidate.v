// Isolated functional candidate; no gate delays or physical qualification.
module keyboard_control_candidate #(parameter TAGGED_KSEL=0)(input wire clk,run,ph3,sample_clk,frame_clk,
 input wire [7:0] opcode,input wire acc7,input wire [7:0] imm,columns,
 output wire [4:0] dst_clk,output wire pc_load_n,
 output reg [7:0] ksel,stage1,output reg [7:0] in_data);
 wire [5:0] op=opcode[5:0];
 wire legacy_block;
 cpu_control legacy(clk,run,ph3 & ~legacy_block,op,acc7,dst_clk,pc_load_n);
 generate if(TAGGED_KSEL) begin: rom_tag_decode
   wire ksel_clk;
   // This functional core has external RUN. The circuit model separately
   // exercises REQ_BLOCK, which comes from the physical reset-drain logic.
   ksel_tag_clock decode(clk,run,ph3,1'b0,opcode[7:6],legacy_block,ksel_clk);
   always @(posedge ksel_clk or negedge run)
     if(!run) ksel<=0;
     else ksel<=imm;
 end else begin: exact_opcode
   assign legacy_block=op==6'h20;
   always @(posedge clk or negedge run)
     if(!run) ksel<=0;
     else if(ph3 && legacy_block) ksel<=imm;
 end endgenerate
 always @(posedge sample_clk or negedge run)
   if(!run) stage1<=0;
   else stage1<=columns;
 always @(posedge frame_clk or negedge run)
   if(!run) in_data<=0;
   else in_data<=stage1;
endmodule
