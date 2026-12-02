// Isolated functional candidate; no gate delays or physical qualification.
module keyboard_control_candidate(input wire clk,run,ph3,frame_clk,
 input wire [5:0] op,input wire acc7,input wire [7:0] imm,columns,
 output wire [4:0] dst_clk,output wire pc_load_n,
 output reg [7:0] ksel,input_dummy,output reg [7:0] in_data);
 wire special=op==6'h20;
 wire [4:0] legacy_clk;
 cpu_control legacy(clk,run,ph3 & ~special,op,acc7,legacy_clk,pc_load_n);
 assign dst_clk=legacy_clk;
 always @(posedge clk or negedge run)
   if(!run) ksel<=0;
   else if(ph3 && special) ksel<=imm;
 always @(posedge frame_clk or negedge run)
   if(!run) begin input_dummy<=0;in_data<=0;end
   else begin input_dummy<=columns;in_data<=input_dummy;end
endmodule
