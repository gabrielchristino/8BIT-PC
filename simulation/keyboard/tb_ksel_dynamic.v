`timescale 1ns/1ps
module tb_ksel_dynamic;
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

// Change each row after selection, well before its sampling deadline.
reg [63:0] expected=64'h96a53cc3817e42bd;
integer row;
initial begin
 run=0;matrix=~expected;
 for(k=0;k<256;k=k+1) dut.u40.mem[k]=8'ha5;
 #9000;run=1;
 for(row=0;row<8;row=row+1) begin
   wait(ksel== (8'b1<<row));
   #500;matrix[row*8+:8]=expected[row*8+:8];
 end
 wait(ksel==0);
 #1000;
 if(writes!=8) $fatal(1,"dynamic write count %d",writes);
 for(k=0;k<256;k=k+1)
   if(k>=128 && k<136) begin
     if(dut.u40.mem[k]!==expected[(k-128)*8+:8]) $fatal(1,"dynamic bitmap %d",k);
   end else if(dut.u40.mem[k]!==8'ha5) $fatal(1,"dynamic guard");
 // Abort in each phase while a row is selected, away from a write.
 for(c=0;c<5;c=c+1) begin
   run=0;#9000;run=1;
   wait(ksel==1);
   wait(ph[c]===1'b1);#4;
   run=0;#4;
   if(ksel!==0 || dut.in_data!==0 || dut.stage1!==0 || we_n!==1 || store_n!==1)
     $fatal(1,"abort phase %d",c);
   #9000;
   if(ksel!==0 || we_n!==1) $fatal(1,"held reset");
 end
 // Restart and prove a complete scan after aborts.
 matrix=expected;writes=0;
 for(k=0;k<256;k=k+1) dut.u40.mem[k]=8'ha5;
 #9000;run=1;
 repeat(565) @(posedge frame_clk);
 #30;
 if(writes!=8 || ksel!==0 || out_data!==8'h95) $fatal(1,"restart");
 for(k=0;k<256;k=k+1)
   if(k>=128 && k<136) begin
     if(dut.u40.mem[k]!==expected[(k-128)*8+:8]) $fatal(1,"restart bitmap");
   end else if(dut.u40.mem[k]!==8'ha5) $fatal(1,"restart guard");
 $display("PASS dynamic changes on 8 rows, 5 RUN abort phases, full restart");
 $finish;
end
initial begin #100000000;$fatal(1,"timeout");end
endmodule
