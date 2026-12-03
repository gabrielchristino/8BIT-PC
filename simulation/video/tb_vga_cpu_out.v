`timescale 1ns/1ps
// Full functional direct-STORE core, synthetic ROM writing OUT every cycle.
// Compare independently decoded expected color, not a synthetic color source.
module tb_vga_cpu_out;
 parameter integer DELAYED=0;
 reg clk=0,run=1;
 always #16 clk=~clk;
 wire [15:0] pc;
 wire [7:0] out_data,acc,opb,ml,mh,dq,ksel;
 wire [4:0] ph;
 wire frame,pending,store_n,oe_n,we_n;
 cpu_core_ksel_candidate #(.PHASED_INPUT(1),.TAGGED_KSEL(1))
 cpu(clk,run,8'b0,pc,out_data,acc,opb,ml,mh,ph,frame,dq,pending,store_n,oe_n,we_n,ksel);
 wire count_clk;
 assign #(DELAYED?20:0) count_clk=ph[4];
 wire [7:0] color;
 assign #(DELAYED?13:0) color=out_data;
 wire hs,vs,vis,init;
 wire [7:0] rgb,h;
 wire [11:0] v;
 vga_offset_compact #(.CQ(DELAYED?15:0),.RCO(DELAYED?20:0),
 .FFQ(DELAYED?13:0),.GATE(DELAYED?10:0),.ROM(DELAYED?70:0))
 raster(count_clk,ph[3],ph[1],run,color,hs,vs,vis,rgb,h,v,init);
 reg [7:0] expected;
 integer out_count=0,checks=0,i,x,y;
 reg [255:0] colors=0;
 // PC points to the executing instruction at the OUT capture edge.
 always @(posedge cpu.dst_clk[2]) if(run) begin
   expected=pc[7:0];
   out_count=out_count+1;
 end
 initial begin
   run=0;#100;run=1;
   repeat(2) @(posedge ph[1]);
   @(posedge count_clk);
   for(i=0;i<208950;i=i+1) begin
     @(posedge ph[3]);#16;
     x=i%199;y=(i/199)%525;
     if(h!==x+57 || v!==y+3571) $fatal(1,"CPU raster position mismatch at %d",i);
     if(hs!==!(x>=163&&x<187)||vs!==!(y>=490&&y<492)||vis!==(x<159&&y<480))
       $fatal(1,"CPU raster sync mismatch at %d",i);
     if(out_data!==expected || color!==expected) $fatal(1,"CPU OUT oracle mismatch at %d",i);
     if(rgb!==(vis?expected:8'b0)) $fatal(1,"CPU RGB mismatch at %d",i);
     if(vis) colors[expected]=1;
     checks=checks+1;
   end
   if(colors!=={256{1'b1}} || out_count<208950) $fatal(1,"CPU OUT coverage");
   $display("PASS actual CPU OUT, %0d raster positions, %0d OUT captures, 256 colors, delayed=%0d",checks,out_count,DELAYED);
   $finish;
 end
 initial begin #40000000;$fatal(1,"timeout");end
endmodule
