`timescale 1ns/1ps
module tb_ksel_tag_clock;
 reg clk=0,run=1,ph3=0,req_block=0;
 reg [7:0] word=0;
 wire legacy_block,ksel_clk;
 wire [7:0] legacy_n;
 ksel_tag_clock dut(clk,run,ph3,req_block,word[7:6],legacy_block,ksel_clk);
 act138 legacy(word[4:2],ph3,req_block,legacy_block,legacy_n);

 task capture;
   begin #5;clk=1;#5;clk=0;#5;end
 endtask

 integer opcode,phase,blocked;
 reg match;
 reg [7:0] legacy_expected;
 initial begin
   run=0; #5; run=1;
   for(opcode=0;opcode<256;opcode=opcode+1)
     for(phase=0;phase<2;phase=phase+1)
       for(blocked=0;blocked<2;blocked=blocked+1) begin
         word=opcode;ph3=phase;req_block=blocked;
         match=phase && !blocked && word[7:6]==2'b01;
         legacy_expected=(phase && !blocked && !word[6]) ? ~(8'b1<<word[4:2]) : 8'hff;
         capture;
         if(ksel_clk!==match || legacy_n!==legacy_expected)
           $fatal(1,"decode mismatch word=%h phase=%d block=%d",word,phase,blocked);
         if(ksel_clk && legacy_n!==8'hff) $fatal(1,"two destinations active");
       end
   word=8'h60;ph3=1;req_block=0;capture;
   if(ksel_clk!==1) $fatal(1,"missing tagged pulse");
   run=0;#5;
   if(ksel_clk!==0) $fatal(1,"RUN did not clear tagged pulse");
   $display("PASS 1024 tag/phase/permission cases, exclusive legacy decode and asynchronous clear");
   $finish;
 end
endmodule
