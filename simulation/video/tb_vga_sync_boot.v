`timescale 1ns/1ps
// Functional direct-STORE CPU + independent compact raster.
// Event delays are illustrative, not electrical timing qualification.
module tb_vga_sync_boot;
 parameter integer DELAYED=0, INPUT_LATENCY=0;
 localparam integer GUARD=(INPUT_LATENCY==2?2:0);
 localparam integer FRAME=199*525, VS_BEGIN=490*199, VS_END=492*199;
 reg clk=0,por_n=1,run=1;
 always #16 clk=~clk;
 reg [7:0] keys=0;
 wire [15:0] pc;
 wire [7:0] out_data,acc,opb,ml,mh,dq,ksel;
 wire [4:0] ph;
 wire frame,pending,store_n,oe_n,we_n;
 wire hs,vs,vis,init;
 wire [7:0] rgb,h;
 wire [11:0] v;
 cpu_core_sync_candidate #(.PHASED_INPUT(1),.TAGGED_KSEL(1),.MUX_DELAY(DELAYED?5:0))
 cpu(clk,run,por_n,vs,keys,pc,out_data,acc,opb,ml,mh,ph,frame,dq,pending,store_n,oe_n,we_n,ksel);
 wire count_clk;
 assign #(DELAYED?20:0) count_clk=ph[4];
 vga_offset_compact #(.CQ(DELAYED?15:0),.RCO(DELAYED?20:0),
 .FFQ(DELAYED?13:0),.GATE(DELAYED?10:0),.ROM(DELAYED?70:0))
 raster(count_clk,ph[3],ph[1],por_n,out_data,hs,vs,vis,rgb,h,v,init);
 integer position=-1,checks=0,x,y,markers=0,fresh=0;
 reg ready=0,seen_early=0,seen_late=0;
 // Independent raster oracle keeps checking through CPU reset.
 always @(posedge ph[3]) if(ready) begin
   #16;
   position=checks%FRAME;
   x=position%199;y=position/199;
   if(h!==x+57 || v!==y+3571) $fatal(1,"independent raster count mismatch %0d",position);
   if(hs!==!(x>=163&&x<187)||vs!==!(y>=490&&y<492)||vis!==(x<159&&y<480))
     $fatal(1,"independent raster sync mismatch %0d",position);
   if(run && mh[7]===1'b1 && ksel!==8'b0)
     $fatal(1,"sync mode altered KSEL");
   if(run && pc===16'h0100) begin
     if(position!=VS_BEGIN+402+INPUT_LATENCY) $fatal(1,"sync marker raster phase mismatch got=%0d expected=%0d",position,VS_BEGIN+402+INPUT_LATENCY);
     if(mh!==8'h01 || fresh!=markers+1) $fatal(1,"marker ABI or edge count mismatch");
     markers=markers+1;
   end
   if(run && pc===(16'h0103+GUARD) && ksel!==8'h04) $fatal(1,"tagged KSEL failed after sync");
   checks=checks+1;
 end
 // The actual ACC register captures IN on entry to PH4.
 always @(posedge ph[4]) begin
   #1;
   if(run && pc===16'h8006 && acc[7]===1'b0) begin
     if(position==VS_BEGIN+INPUT_LATENCY) seen_early=1;
     else if(position==VS_BEGIN+INPUT_LATENCY+1) seen_late=1;
     else $fatal(1,"fresh VSYNC sample not at falling edge %0d",position);
     fresh=fresh+1;
   end
 end
 always @(negedge we_n) if(ready) $fatal(1,"unexpected SRAM write in sync ROM");
 task boot(input integer start,input [7:0] key_byte);
   integer k,prior;
   begin
     run=0; keys=key_byte;
     prior=markers;
     // Release just after FRAME, so PC=0 executes at the next PH3/PH4.
     wait(position==start-1);
     @(posedge frame);#1;run=1;
     wait(pc===(16'h0104+GUARD));#1;
     if(markers!=prior+1 || acc!==key_byte || out_data!==key_byte || ksel!==8'b0)
       $fatal(1,"keyboard mode restore mismatch acc=%h out=%h ksel=%h",acc,out_data,ksel);
     for(k=0;k<32768;k=k+1)
       if(cpu.u40.mem[k]!==8'ha5) $fatal(1,"SRAM guard mismatch %0d",k);
     $display("PASS sync boot start=%0d, keys=%h, marker=%0d, delayed=%0d",start,key_byte,VS_BEGIN+402+INPUT_LATENCY,DELAYED);
     run=0;
   end
 endtask
 integer k;
 initial begin
   #1;por_n=0;run=0;#99;por_n=1;
   repeat(2) @(posedge ph[1]);
   @(posedge count_clk);
   for(k=0;k<32768;k=k+1) cpu.u40.mem[k]=8'ha5;
   ready=1;
   boot(VS_BEGIN-20,8'ha5);
   boot(VS_BEGIN-19,8'h5a);
   if(!seen_early || !seen_late || markers!=2 || fresh!=2)
     $fatal(1,"missing early/late polling coverage");
   $display("PASS two native RTL boots, both polling residues, %0d independent raster positions, keyboard/KSEL, full SRAM guards",checks);
   $finish;
 end
 initial begin #120000000;$fatal(1,"sync boot timeout");end
endmodule
