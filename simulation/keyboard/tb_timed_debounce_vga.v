`timescale 1ns/1ps
module tb_timed_debounce_vga;
 reg clk=0,run=1;
 always #16 clk=~clk;
 wire [15:0] pc,refpc;
 wire [7:0] out_data,acc,opb,ml,mh,dq,ksel,refout,refacc,refmh;
 wire [4:0] ph;
 wire frame_clk,pending,store_n,oe_n,we_n;
 reg [63:0] matrix=0;
 reg [7:0] raw;
 integer r;
 always @* begin
   raw=0;
   for(r=0;r<8;r=r+1) if(ksel[r]) raw=raw|matrix[r*8+:8];
 end
 wire [7:0] columns_8us,columns_10us;
 assign #8000 columns_8us=raw;
 assign #10000 columns_10us=raw;
 reg late_columns=0;
 wire [7:0] columns=late_columns ? columns_10us : columns_8us;
 cpu_core_ksel_candidate dut(clk,run,columns,pc,out_data,acc,opb,ml,mh,ph,frame_clk,dq,pending,store_n,oe_n,we_n,ksel);
 cpu_core_vga_reference baseline(.clk(clk),.run(run),.in_bits(2'b0),.pc(refpc),
                                 .out_data(refout),.acc(refacc),.mar_h(refmh));

 integer selections=0,scheduled_row=-1;
 time last_selection [0:7];
 time last_off=0;
 reg [7:0] previous_mask=0;
 always @(ksel or negedge run) begin
   if(!run || ksel===8'b0) begin
     previous_mask=0;
     last_off=$time;
   end else begin
     if(scheduled_row<0 || ksel!==(8'b1<<scheduled_row) || previous_mask!=0 || $time-last_off<480)
       $fatal(1,"invalid KSEL transition %h -> %h for row %0d",previous_mask,ksel,scheduled_row);
     if(last_selection[scheduled_row]!=0 && $time-last_selection[scheduled_row]!=1728000)
       $fatal(1,"row %0d period %0d ns",scheduled_row,$time-last_selection[scheduled_row]);
     last_selection[scheduled_row]=$time;
     previous_mask=ksel;
     selections=selections+1;
   end
 end

 reg booting=1;
 always @(posedge we_n) if(run && pending && !store_n) begin
   if(mh!==0 || ^{ml,dq}===1'bx) $fatal(1,"invalid SRAM write %h:%h = %h",mh,ml,dq);
   if(booting) begin
     if(!((ml>=1 && ml<=72) || (ml>=8'h80 && ml<=8'haf) || ml==8'hc1))
       $fatal(1,"unexpected boot write %h",ml);
   end else if(!(ml==0 || ml==8'hc0 || ml==8'hc1 ||
                 (scheduled_row>=0 && ((ml>=8'h80+4*scheduled_row && ml<=8'h83+4*scheduled_row) ||
                                        ml==8'ha0+scheduled_row || ml==8'ha8+scheduled_row ||
                                        (ml>=8'hb8 && ml<=8'hbe)))))
     $fatal(1,"unexpected operating write %h",ml);
 end

 function [7:0] sample_pattern(input integer row, observation);
   reg [7:0] pressed;
   begin
     pressed=8'h81^(row<<3);
     case(observation%12)
       1: sample_pattern=pressed^8'h01;
       6,7,8,9: sample_pattern=0;
       10,11: sample_pattern=~pressed;
       default: sample_pattern=pressed;
     endcase
   end
 endfunction

 reg [7:0] history [0:31];
 reg [7:0] stable [0:7];
 reg [7:0] events [0:7];
 reg [7:0] prior;
 integer cycle,chunk,row,k,bit_index,base,observation,expected_selections;
 task exercise(input integer chunks);
   begin
     booting=1;
     run=0;
     scheduled_row=-1;
     selections=0;
     expected_selections=0;
     for(row=0;row<8;row=row+1) begin
       last_selection[row]=0;
       stable[row]=0;
       events[row]=0;
     end
     for(k=0;k<32;k=k+1) history[k]=0;
     #9000;run=1;
     for(cycle=0;cycle<256;cycle=cycle+1) begin
       @(posedge frame_clk);#30;
       if(out_data!==refout || ksel!==0) $fatal(1,"boot output divergence");
     end
     for(k=8'h80;k<=8'haf;k=k+1)
       if(dut.u40.mem[k]!==0) $fatal(1,"boot did not clear %h",k);
     if(dut.u40.mem[8'hc1]!==1) $fatal(1,"invalid boot phase");
     booting=0;
     dut.datapath.u31.state=8'h9d;
     baseline.datapath.u31.state=8'h9d;

     for(chunk=0;chunk<chunks;chunk=chunk+1) begin
       row=chunk%18;
       scheduled_row=(row<8) ? row : -1;
       if(row<8) begin
         observation=chunk/18;
         expected_selections=expected_selections+1;
         matrix[row*8+:8]=sample_pattern(row,observation);
         base=4*row;
         for(k=3;k>0;k=k-1) history[base+k]=history[base+k-1];
         history[base]=matrix[row*8+:8];
         prior=stable[row];
         // This oracle counts genuine observations, with no zero-padding
         // dependency. A disagreeing bit must retain its preceding state.
         if(observation>=3)
           for(bit_index=0;bit_index<8;bit_index=bit_index+1)
             if(history[base][bit_index]==history[base+1][bit_index] &&
                history[base][bit_index]==history[base+2][bit_index] &&
                history[base][bit_index]==history[base+3][bit_index])
               stable[row][bit_index]=history[base][bit_index];
         events[row]=prior^stable[row];
       end
       for(cycle=0;cycle<600;cycle=cycle+1) begin
         @(posedge frame_clk);#30;
         if(out_data!==refout) $fatal(1,"video divergence chunk=%0d cycle=%0d pc=%h refpc=%h",chunk,cycle,pc,refpc);
       end
       if(acc!==8'h9d || acc!==refacc || opb!==0 || ml!==0 || mh!==refmh || ksel!==0)
         $fatal(1,"register divergence chunk=%0d acc=%h opb=%h ml=%h mh=%h ksel=%h",chunk,acc,opb,ml,mh,ksel);
       if(dut.u40.mem[0]!==baseline.u40.mem[0] || dut.u40.mem[0]!==((chunk+1)%175)+1)
         $fatal(1,"return address divergence chunk=%0d",chunk);
       if(dut.u40.mem[8'hc1]!==((chunk+1)%18)+1 || selections!=expected_selections)
         $fatal(1,"phase or selection count divergence chunk=%0d",chunk);
       for(k=0;k<32;k=k+1)
         if(dut.u40.mem[8'h80+k]!==history[k])
           $fatal(1,"history mismatch chunk=%0d slot=%0d got=%h expected=%h",chunk,k,dut.u40.mem[8'h80+k],history[k]);
       for(k=0;k<8;k=k+1)
         if(dut.u40.mem[8'ha0+k]!==stable[k] || dut.u40.mem[8'ha8+k]!==events[k])
           $fatal(1,"stable/event mismatch chunk=%0d row=%0d",chunk,k);
     end
     for(k=0;k<32768;k=k+1)
       if(!((k<=72) || (k>=8'h80 && k<=8'haf) || (k>=8'hb8 && k<=8'hbe) || k==8'hc0 || k==8'hc1)
          && dut.u40.mem[k]!==8'ha5) $fatal(1,"SRAM guard %h",k);
     $display("PASS %0d VGA cycles, %0d row samples, fixed 10800-cycle cadence, 32 KiB SRAM guard",chunks*600,selections);
   end
 endtask

 initial begin
   late_columns=$test$plusargs("late_columns");
   for(k=0;k<32768;k=k+1) dut.u40.mem[k]=8'ha5;
   exercise(350);
   exercise(62);
   $display("PASS two VGA frames and restart with stale SRAM, four-observation boundary and disagreement");
   $finish;
 end
 initial begin #50000000;$fatal(1,"timeout");end
endmodule
