`timescale 1ns/1ps
module tb_act;
 reg [7:0] d=0;
 reg [2:0] s=0;
 reg g_n=0,clk=0,oe_n=0,clr_n=1,load_n=1,enp=1,ent=1;
 reg g1=1,g2a_n=0,g2b_n=0;
 wire y,w,rco;
 wire [7:0] q,dec;
 wire [3:0] count;
 wire [15:0] pc;
 wire [3:0] carry;
 reg [15:0] target=0;
 act151 mux(d,s,g_n,y,w);
 act574 rr(clk,oe_n,d,q);
 act161 cc(clk,clr_n,load_n,enp,ent,d[3:0],count,rco);
 act138 dd(s,g1,g2a_n,g2b_n,dec);
 genvar k;
 generate for(k=0;k<4;k=k+1) begin: counters
  if(k==0) act161 c(clk,clr_n,load_n,1'b1,1'b1,target[k*4+:4],pc[k*4+:4],carry[k]);
  else act161 c(clk,clr_n,load_n,1'b1,carry[k-1],target[k*4+:4],pc[k*4+:4],carry[k]);
 end endgenerate
 task pulse; begin #2;clk=1;#2;clk=0;#2;end endtask
 integer i,j,e;
 initial begin
  for(i=0;i<256;i=i+1) for(j=0;j<8;j=j+1) for(e=0;e<2;e=e+1) begin
   d=i;s=j;g_n=e;#1;
   if(y !== (e?1'b0:d[j]) || w !== ~y) $fatal(1,"mux");
  end
  for(j=0;j<8;j=j+1) for(e=0;e<8;e=e+1) begin
   s=j;{g1,g2a_n,g2b_n}=e;#1;
   if(dec !== ((e==4)? ~(8'b1<<s):8'hff)) $fatal(1,"decoder");
  end
  for(i=0;i<256;i=i+1) begin
   d=i;oe_n=0;pulse;
   if(q !== d) $fatal(1,"register capture");
   d=~d;#1;if(q !== (8'hff ^ d)) $fatal(1,"register hold");
   oe_n=1;#1;if(q !== 8'bz) $fatal(1,"register OE");
   oe_n=0;#1;if(q !== (8'hff ^ d)) $fatal(1,"register retention");
  end
  clr_n=0;#1;if(pc!==0 || count!==0) $fatal(1,"clear");
  clr_n=1;
  for(i=1;i<=65536;i=i+1) begin
   pulse;if(pc !== i[15:0]) $fatal(1,"PC carry %d",i);
  end
  target=16'hb37e;d=8'h0e;load_n=0;pulse;
  if(pc!==target || count!==14) $fatal(1,"load");
  load_n=1;enp=0;pulse;if(count!==14) $fatal(1,"ENP");
  enp=1;ent=0;pulse;if(count!==14 || rco!==0) $fatal(1,"ENT");
  ent=1;pulse;if(count!==15 || rco!==1) $fatal(1,"RCO");
  pulse;if(count!==0) $fatal(1,"wrap");
  $display("PASS ACT151/574/161/138 and 16-bit PC exhaustive count");
  $finish;
 end
endmodule
