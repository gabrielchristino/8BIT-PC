`timescale 1ns/1ps
// Simplified event model. Separate clock-to-state and OE delays;
// not an IBIS model. Enable delay can be pessimistic on data changes.
module act574_direct #(parameter realtime CQ=0, ON=0, OFF=0)
(input wire clk,oe_n,input wire [7:0] d,output wire [7:0] q);
 reg [7:0] state;
 always @(posedge clk) state<= #CQ d;
 assign #(ON,ON,OFF) q=oe_n?8'bz:state;
endmodule
