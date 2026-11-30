// Functional models; LVTH voltage and bus-hold behavior excluded.
module act244(input wire [7:0] a,input wire [1:0] oe_n,output wire [7:0] y);
 assign y[3:0]=oe_n[0]?4'bz:a[3:0];
 assign y[7:4]=oe_n[1]?4'bz:a[7:4];
endmodule
module act00(input wire [3:0] a,b,output wire [3:0] y);
 assign y=~(a&b);
endmodule
module act08(input wire [3:0] a,b,output wire [3:0] y);
 assign y=a&b;
endmodule
module act11(input wire [2:0] a,b,c,output wire [2:0] y);
 assign y=a&b&c;
endmodule
