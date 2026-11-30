// Read-only functional model of SST39SF010A. Programming not modeled.
module flash_read #(parameter AW=17, parameter IMAGE="")(
 input wire [AW-1:0] addr,input wire ce_n,oe_n,we_n,
 output wire [7:0] dq);
 reg [7:0] mem[0:(1<<AW)-1];
 initial $readmemh(IMAGE,mem);
 assign dq=(!ce_n && !oe_n && we_n)?mem[addr]:8'bz;
endmodule
