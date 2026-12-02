`timescale 1ns/1ps
module tb_debounce_vga;
 reg clk=0,run=1;
 always #16 clk=~clk;
 wire [15:0] pc,refpc;
 wire [7:0] out_data,acc,opb,ml,mh,dq,ksel,refout,refacc,refopb,refml,refmh;
 wire [4:0] ph;
 wire frame_clk,pending,store_n,oe_n,we_n;
 cpu_core_ksel_candidate dut(clk,run,8'b0,pc,out_data,acc,opb,ml,mh,ph,frame_clk,dq,pending,store_n,oe_n,we_n,ksel);
 cpu_core_vga_reference baseline(.clk(clk),.run(run),.in_bits(2'b0),.pc(refpc),.out_data(refout),
                                .acc(refacc),.opb(refopb),.mar_l(refml),.mar_h(refmh));

 integer cycle,chunk,slot,bit_index,k,kernel_writes=0,return_writes=0;
 reg [7:0] old_stable,expected_stable;
 reg [7:0] samples [0:3];
 always @(posedge we_n) if(run && pending && !store_n) begin
   if(mh!==0 || ^{ml,dq}===1'bx) $fatal(1,"invalid write page/data %h:%h = %h",mh,ml,dq);
   if(ml===0) return_writes=return_writes+1;
   else if(ml>=8'hb7 && ml<=8'hc0) kernel_writes=kernel_writes+1;
   else $fatal(1,"unexpected SRAM write %h:%h",mh,ml);
 end

 initial begin
   run=0;
   #1;
   // ACC has no hardware reset. Give both cores the same nonzero live value.
   dut.datapath.u31.state=8'h9d;
   baseline.datapath.u31.state=8'h9d;
   for(k=0;k<32768;k=k+1) dut.u40.mem[k]=8'ha5;
   dut.u40.mem[8'hb7]=0;
   #8999;run=1;
   for(chunk=0;chunk<175;chunk=chunk+1) begin
     old_stable=dut.u40.mem[8'hb7];
     for(slot=0;slot<4;slot=slot+1) begin
       // Exercise alternating press/release and disagreement in every slot.
       samples[slot]=(chunk%2==0) ? 8'ha5 : 8'h5a;
       if(chunk%5==slot) samples[slot]=samples[slot]^8'h33;
       dut.u40.mem[8'hb0+slot]=samples[slot];
     end
     expected_stable=old_stable;
     for(bit_index=0;bit_index<8;bit_index=bit_index+1)
       if(samples[0][bit_index]==samples[1][bit_index] &&
          samples[0][bit_index]==samples[2][bit_index] &&
          samples[0][bit_index]==samples[3][bit_index])
         expected_stable[bit_index]=samples[0][bit_index];
     for(cycle=0;cycle<600;cycle=cycle+1) begin
       @(posedge frame_clk);#30;
       if(pc!==refpc || out_data!==refout || ksel!==0)
         $fatal(1,"video/PC/KSEL divergence chunk=%0d cycle=%0d",chunk,cycle);
       if(cycle==300 || cycle==599)
         if({acc,opb,ml,mh}!=={refacc,refopb,refml,refmh} || acc!==8'h9d)
           $fatal(1,"live register divergence chunk=%0d cycle=%0d",chunk,cycle);
     end
     if(dut.u40.mem[8'hb7]!==expected_stable ||
        dut.u40.mem[8'hbf]!==(old_stable^expected_stable))
       $fatal(1,"stable/event mismatch chunk=%0d stable=%h expected=%h event=%h",
              chunk,dut.u40.mem[8'hb7],expected_stable,dut.u40.mem[8'hbf]);
     if(dut.u40.mem[0]!==baseline.u40.mem[0]) $fatal(1,"return page mismatch");
     for(slot=0;slot<4;slot=slot+1)
       if(dut.u40.mem[8'hb0+slot]!==samples[slot]) $fatal(1,"history modified");
   end
   for(k=1;k<32768;k=k+1)
     if((k<8'hb0 || k>8'hc0) && dut.u40.mem[k]!==8'ha5) $fatal(1,"guard %h",k);
   if(return_writes!=175 || kernel_writes!=5075)
     $fatal(1,"write totals kernel=%0d return=%0d",kernel_writes,return_writes);
   $display("PASS 105000 VGA/PC cycles, 175 four-sample row reductions, 350 register checks, 32 KiB SRAM guard");
   $finish;
 end
 initial begin #30000000;$fatal(1,"timeout");end
endmodule
