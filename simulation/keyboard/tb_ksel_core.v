`timescale 1ns/1ps
module tb_ksel_core;
 reg clk=0,run=1;
 always #16 clk=~clk;
 wire [15:0] pc;
 wire [7:0] out_data,acc,opb,ml,mh,dq,ksel;
 wire [4:0] ph;
 wire frame_clk,pending,store_n,oe_n,we_n;
 reg [63:0] matrix=0;
 reg [7:0] raw;
 integer r;
 always @* begin
   raw=0;
   for(r=0;r<8;r=r+1) if(ksel[r]) raw=raw|matrix[r*8+:8];
 end
 wire [7:0] columns;
 assign #8000 columns=raw;
 cpu_core_ksel_candidate dut(clk,run,columns,pc,out_data,acc,opb,ml,mh,ph,frame_clk,dq,pending,store_n,oe_n,we_n,ksel);
 integer c,k,writes=0;
 always @(posedge we_n) if(run && pending && !store_n) begin
   if(mh!==0 || ml<128 || ml>135 || ^dq===1'bx) $fatal(1,"unexpected write");
   writes=writes+1;
 end
 initial begin
 for(c=0;c<68;c=c+1) begin
   run=0;writes=0;
   if(c==0) matrix=0;
   else if(c<=64) matrix=64'b1<<(c-1);
   else if(c==65) matrix=64'hffffffffffffffff;
   else if(c==66) matrix=64'h0000000000000103;
   else matrix=64'h8000000000000001;
   for(k=0;k<256;k=k+1) dut.u40.mem[k]=8'ha5;
   #9000;run=1;
   repeat(565) @(posedge frame_clk);
   #30;
   if(writes!=8 || ksel!==0 || out_data!==8'h95 || opb!==0) $fatal(1,"final state case %d writes %d",c,writes);
   for(k=0;k<256;k=k+1)
     if(k>=128 && k<136) begin
       if(dut.u40.mem[k]!==matrix[(k-128)*8+:8]) $fatal(1,"bitmap case %d byte %d",c,k);
     end else if(dut.u40.mem[k]!==8'ha5) $fatal(1,"scratch corruption");
 end
 $display("PASS 68 integrated KSEL cases, 544 writes, 8us input delay proxy");
 $finish;
 end
 initial begin #100000000;$fatal(1,"timeout");end
endmodule
