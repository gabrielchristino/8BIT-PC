`timescale 1ns/1ps
module tb_ksel_vga;
 reg clk=0,run=1;
 always #16 clk=~clk;
 wire [15:0] pc,refpc;
 wire [7:0] out_data,acc,opb,ml,mh,dq,ksel,refout;
 wire [4:0] ph;
 wire frame_clk,pending,store_n,oe_n,we_n;
 reg [63:0] matrix=64'h96a53cc3817e42bd;
 reg [7:0] raw;
 integer r;
 always @* begin
   raw=0;
   for(r=0;r<8;r=r+1) if(ksel[r]) raw=raw|matrix[r*8+:8];
 end
 wire [7:0] columns;
 assign #8000 columns=raw;
 cpu_core_ksel_candidate dut(clk,run,columns,pc,out_data,acc,opb,ml,mh,ph,frame_clk,dq,pending,store_n,oe_n,we_n,ksel);
 cpu_core_vga_reference baseline(.clk(clk),.run(run),.in_bits(2'b0),.pc(refpc),.out_data(refout));
 time last_off=0;
 integer selections=0;
 reg [7:0] previous_mask=0;
 always @(ksel or negedge run) begin
   if(!run) begin last_off=$time; previous_mask=0; end
   else if(ksel===8'b0) begin last_off=$time; previous_mask=0; end
   else begin
     if(^ksel===1'bx || (ksel & (ksel-1))!=0 || previous_mask!=0)
       $fatal(1,"invalid KSEL transition %h -> %h",previous_mask,ksel);
     if($time-last_off<480) $fatal(1,"KSEL off gap %0t",$time-last_off);
     previous_mask=ksel;
     selections=selections+1;
   end
 end
 integer n,k,checks=0,keyboard_writes=0,return_writes=0;
 always @(posedge we_n) if(run && pending && !store_n) begin
   if(mh!==0 || ^dq===1'bx) $fatal(1,"invalid write page/data mh=%h ml=%h data=%h",mh,ml,dq);
   if(ml===0) return_writes=return_writes+1;
   else if(ml>=128 && ml<=135) keyboard_writes=keyboard_writes+1;
   else $fatal(1,"unexpected SRAM write %h:%h",mh,ml);
 end
 initial begin
 run=0;
 for(k=0;k<32768;k=k+1) dut.u40.mem[k]=8'ha5;
 #9000;run=1;
 for(n=0;n<210000;n=n+1) begin
   @(posedge frame_clk);#30;
   if(pc!==refpc || out_data!==refout) $fatal(1,"video divergence cycle %d pc %h ref %h",n,pc,refpc);
   if(n>600 && n%600==599) begin
     for(k=0;k<8;k=k+1)
       if(dut.u40.mem[128+k]!==matrix[k*8+:8]) $fatal(1,"bitmap cycle %d row %d got %h expected %h",n,k,dut.u40.mem[128+k],matrix[k*8+:8]);
     checks=checks+1;
   end
 end
 for(k=1;k<32768;k=k+1)
   if((k<128 || k>135) && dut.u40.mem[k]!==8'ha5) $fatal(1,"guard");
 if(keyboard_writes!=2800 || return_writes!=350) $fatal(1,"write totals keyboard=%d return=%d",keyboard_writes,return_writes);
 if(selections!=2800) $fatal(1,"selection count %d",selections);
 $display("PASS 2800 one-hot KSEL selections, minimum 480ns command gap");
 $display("PASS 210000 cycle VGA/PC equivalence, %d bitmap checks, %d keyboard writes, %d return writes, full SRAM guard",checks,keyboard_writes,return_writes);
 $finish;
 end
 initial begin #100000000;$fatal(1,"timeout");end
endmodule
