// Functional models only; no propagation, setup/hold or electrical checks.
module act151(input wire [7:0] d,input wire [2:0] s,input wire g_n,output wire y,w);
 assign y=g_n?1'b0:d[s];
 assign w=~y;
endmodule
module act574(input wire clk,oe_n,input wire [7:0] d,output wire [7:0] q);
 reg [7:0] state;
 always @(posedge clk) state<=d;
 assign q=oe_n?8'bz:state;
endmodule
module act161(input wire clk,clr_n,load_n,enp,ent,input wire [3:0] d,output reg [3:0] q,output wire rco);
 always @(posedge clk or negedge clr_n)
  if(!clr_n) q<=0;
  else if(!load_n) q<=d;
  else if(enp && ent) q<=q+1'b1;
 assign rco=ent & (&q);
endmodule
module act138(input wire [2:0] a,input wire g1,g2a_n,g2b_n,output wire [7:0] y_n);
 assign y_n=(g1 && !g2a_n && !g2b_n)? ~(8'b1<<a):8'hff;
endmodule
