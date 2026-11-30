// Functional model; simultaneous asserted preset/clear is unsupported.
module act74(input wire clk,d,pre_n,clr_n,output reg q,output wire q_n);
 assign q_n=~q;
 always @(posedge clk or negedge pre_n or negedge clr_n)
  if(!pre_n && !clr_n) q<=1'bx;
  else if(!pre_n) q<=1;
  else if(!clr_n) q<=0;
  else q<=d;
endmodule
