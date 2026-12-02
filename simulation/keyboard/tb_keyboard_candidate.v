`timescale 1ns/1ps
module tb_keyboard_candidate;
 reg clk=0,run=1,ph3=0,frame_clk=0,acc7=0;
 reg [5:0] op=0;
 reg [7:0] imm=0,columns=0;
 wire [4:0] dst,baseline;
 wire jump,basejump;
 wire [7:0] ksel,stage1,in_data;
 keyboard_control_candidate dut(clk,run,ph3,frame_clk,op,acc7,imm,columns,dst,jump,ksel,stage1,in_data);
 cpu_control refcpu(clk,run,ph3,op,acc7,baseline,basejump);
 task tick;begin #5;clk=1;#5;clk=0;#5;end endtask
 task sample;begin #5;frame_clk=1;#5;frame_clk=0;#5;end endtask
 integer i,j;
 reg [7:0] expected;
 initial begin
 run=0;#5;run=1;tick;expected=0;
 for(j=0;j<2;j=j+1) begin
 acc7=j;
 for(i=0;i<64;i=i+1) begin
 op=i;imm=8'ha5;ph3=1;tick;
 if(i==32) begin expected=imm;if(dst!==0) $fatal(1,"KSEL legacy clock");end
 else if(dst!==baseline) $fatal(1,"legacy destination %d",i);
 if(jump!==basejump || ksel!==expected) $fatal(1,"control mismatch %d",i);
 ph3=0;tick;
 if(dst!==0) $fatal(1,"clock outside phase");
 end end
 for(i=0;i<256;i=i+1) begin
 op=32;imm=i;ph3=1;tick;
 if(ksel!==imm) $fatal(1,"mask");
 ph3=0;tick;
 columns=i;expected=stage1;sample;
 if(in_data!==expected) $fatal(1,"first stage latency");
 sample;if(in_data!==columns) $fatal(1,"second stage latency");
 end
 run=0;#5;if(ksel!==0 || in_data!==0 || dst!==0) $fatal(1,"reset");
 $display("PASS 128 opcode/sign cases, 256 masks and synchronizer values, reset");
 $finish;
 end
endmodule
