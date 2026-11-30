// Functional asynchronous SRAM model; no electrical timing qualification.
module sram_async #(parameter AW=15)(
 input wire [AW-1:0] addr,
 inout wire [7:0] dq,
 input wire ce_n, oe_n, we_n
);
 reg [7:0] mem [0:(1<<AW)-1];
 assign dq = (!ce_n && !oe_n && we_n) ? mem[addr] : 8'bz;
 // Model only WE-controlled writes with CE and address held stable.
 always @(posedge we_n) if (!ce_n) mem[addr] <= dq;
endmodule
