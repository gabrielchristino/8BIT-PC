`timescale 1ns/1ps
module tb_reset_delayed;
 reg clk=0,por_n=1,req_n=1;
 always #16 clk=~clk;
 wire [15:0] pc;
 wire [7:0] out_data,acc,opb,ml,mh,dq;
 wire [4:0] ph;
 wire frame_clk,pending,store_n,oe_n,we_n,run,allow;
 cpu_core_reset dut(clk,por_n,req_n,2'b00,pc,out_data,acc,opb,ml,mh,ph,frame_clk,dq,pending,store_n,oe_n,we_n,run,allow);
 integer j,writes=0,before_count;
 time dq_change=0, we_start=0;
 always @(dq) dq_change=$time;
 always @(negedge we_n) we_start=$time;
 always @(posedge we_n) if(run && we_start>0) begin
  if(^dq===1'bx || $time-dq_change<9 || $time-we_start<9) $fatal(1,"reset write timing");
 end
 always @(posedge we_n) if(run && !store_n) writes=writes+1;
 always @(negedge clk) if(por_n) begin
  if(!store_n && !oe_n) $fatal(1,"contention");
  if(!we_n && (store_n || !oe_n)) $fatal(1,"unsafe write");
 end
 initial begin
  #1;por_n=0;#200;por_n=1;
  for(j=0;j<5;j=j+1) begin
   wait(run && allow);
   wait(pending && ph==(5'b1<<j)); #2;
   before_count=writes;
   req_n=0;
   wait(!run); #30;
   if(pc!==0 || we_n!==1 || store_n!==1 || pending!==0) $fatal(1,"reset state phase %d",j);
   if(writes-before_count !== (j<3 ? 1 : 0)) $fatal(1,"drain count phase %d delta %d",j,writes-before_count);
   if(dut.u40.mem[0]!==8'h01) $fatal(1,"stored data lost phase %d",j);
   repeat(10) begin @(negedge clk); if(pc!==0 || we_n!==1) $fatal(1,"activity during reset"); end
   req_n=1;
   wait(run); #30;
   if(pc!==0) $fatal(1,"restart address");
  end
  $display("PASS functional reset requests at all five pending-store phases");
  $finish;
 end
 initial begin #1000000;$fatal(1,"reset timeout");end
endmodule
