`timescale 1ns/1ps
module tb_flash;
 reg [16:0] addr=0;
 reg ce_n=0,oe_n=0,we_n=1;
 wire [7:0] add,nand_data,op,imm;
 flash_read #(.IMAGE("reports/alu_add.hex")) f0(addr,ce_n,oe_n,we_n,add);
 flash_read #(.IMAGE("reports/alu_nand.hex")) f1(addr,ce_n,oe_n,we_n,nand_data);
 flash_read #(.IMAGE("reports/rom_op.hex")) f2(addr,ce_n,oe_n,we_n,op);
 flash_read #(.IMAGE("reports/rom_imm.hex")) f3(addr,ce_n,oe_n,we_n,imm);
 reg [7:0] a=0;
 reg [1:0] en=0;
 wire [7:0] y;
 act244 buf0(a,en,y);
 reg [3:0] x=0,b=0;
 reg [2:0] c=0;
 wire [3:0] n,g;
 wire [2:0] h;
 act00 n0(x,b,n); act08 g0(x,b,g); act11 h0(x[2:0],b[2:0],c,h);
 integer i,j,k;
 reg [7:0] expected_add,expected_nand;
 initial begin
  for(i=0;i<131072;i=i+1) begin
   addr=i; #1;
   expected_add=addr[7:0]+addr[15:8];
   expected_nand=~(addr[7:0]&addr[15:8]);
   if(i<65536) begin
    if(add!==expected_add || nand_data!==expected_nand) $fatal(1,"ALU %h",addr);
    if(op[7:6]!==0) $fatal(1,"opcode upper bits");
   end else if({add,nand_data,op,imm}!==32'hffffffff) $fatal(1,"erased bank");
  end
  addr=0;#1;if(op!==8'h08 || imm!==8'hc3) $fatal(1,"boot ROM");
  oe_n=1;#1;if({add,nand_data,op,imm}!==32'bz) $fatal(1,"OE");
  oe_n=0;ce_n=1;#1;if({add,nand_data,op,imm}!==32'bz) $fatal(1,"CE");
  ce_n=0;we_n=0;#1;if({add,nand_data,op,imm}!==32'bz) $fatal(1,"WE read inhibit");
  for(i=0;i<256;i=i+1) for(j=0;j<4;j=j+1) begin
   a=i;en=j;#1;
   if(y[3:0] !== (en[0]?4'bz:a[3:0]) || y[7:4] !== (en[1]?4'bz:a[7:4])) $fatal(1,"buffer");
  end
  for(i=0;i<16;i=i+1) for(j=0;j<16;j=j+1) for(k=0;k<8;k=k+1) begin
   x=i;b=j;c=k;#1;
   if(n!==~(x&b) || g!==(x&b) || h!==(x[2:0]&b[2:0]&c)) $fatal(1,"gates");
  end
  $display("PASS ROM images, exhaustive ALU, buffers and gates");$finish;
 end
endmodule
