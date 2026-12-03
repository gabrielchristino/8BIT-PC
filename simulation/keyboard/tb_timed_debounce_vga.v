`timescale 1ns/1ps
module tb_timed_debounce_vga #(parameter PHASED_INPUT=0,TAGGED_KSEL=0,CHUNK_CYCLES=600);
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
 reg late_columns=0, filtered=0;
 wire [7:0] columns=late_columns ? columns_10us : columns_8us;
 cpu_core_ksel_candidate #(.PHASED_INPUT(PHASED_INPUT),.TAGGED_KSEL(TAGGED_KSEL))
   dut(clk,run,columns,pc,out_data,acc,opb,ml,mh,ph,frame_clk,dq,pending,store_n,oe_n,we_n,ksel);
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
     if(last_selection[scheduled_row]!=0 && $time-last_selection[scheduled_row]!=18*CHUNK_CYCLES*160)
       $fatal(1,"row %0d period %0d ns",scheduled_row,$time-last_selection[scheduled_row]);
     last_selection[scheduled_row]=$time;
     previous_mask=ksel;
     selections=selections+1;
   end
 end

 reg booting=1;
 reg [15:0] boot_cycles [0:0];
 function filter_tables(input integer address);
   filter_tables=(address>=16'h0100 && address<=16'h01ff) ||
                 (address>=16'h0200 && address<=16'h0210) ||
                 (address>=16'h0220 && address<=16'h0230) ||
                 (address>=16'h0240 && address<=16'h0290) ||
                 (address>=16'h02a0 && address<=16'h02bf);
 endfunction
 function filter_runtime(input integer address);
   filter_runtime=(address>=8'hc2 && address<=8'hc8) ||
                  (address>=8'hd0 && address<=8'hd7);
 endfunction
 function row_write(input integer address, row);
   row_write=row>=0 && ((address>=8'h80+4*row && address<=8'h83+4*row) ||
                       address==8'ha0+row || address==8'ha8+row ||
                       (address>=8'hb8 && address<=8'hbe) ||
                       (filtered && ((address>=8'hc2 && address<=8'hc8) || address==8'hd0+row)));
 endfunction
 always @(posedge we_n) if(run && pending && !store_n) begin
   if(^{mh,ml,dq}===1'bx) $fatal(1,"invalid SRAM write %h:%h = %h",mh,ml,dq);
   if(booting) begin
     if(!(mh==0 && ((ml>=1 && ml<=72) || (ml>=8'h80 && ml<=8'haf) || ml==8'hc1)) &&
        !(filtered && (filter_tables({mh,ml}) || {mh,ml}==16'h00c6 || {mh,ml}==16'h00c7 ||
                       ({mh,ml}>=16'h00d0 && {mh,ml}<=16'h00d7))))
       $fatal(1,"unexpected boot write %h:%h",mh,ml);
   end else if(mh!=0 || !(ml==0 || ml==8'hc0 || ml==8'hc1 || row_write(ml,scheduled_row)))
     $fatal(1,"unexpected operating write %h:%h",mh,ml);
 end

 function [7:0] sample_pattern(input integer row, observation);
   reg [7:0] pressed;
   begin
     pressed=8'h81^(row<<3);
     if(filtered) begin
       sample_pattern=0;
       if(row==2 && observation<=6) sample_pattern=8'h02;
       if(row==7 && (observation==4 || (observation>=11 && observation<=15)))
         sample_pattern=observation==15 ? 8'h30 : 8'h10;
       if(row==0 && observation==19) sample_pattern=8'h80;
     end else begin
       case(observation%12)
         1: sample_pattern=pressed^8'h01;
         6,7,8,9: sample_pattern=0;
         10,11: sample_pattern=~pressed;
         default: sample_pattern=pressed;
       endcase
     end
   end
 endfunction

 reg [7:0] history [0:31];
 reg [7:0] stable [0:7];
 reg [7:0] events [0:7];
 reg [7:0] prior;
 integer cycle,chunk,row,k,bit_index,base,observation,expected_selections;
 integer accepted,sweeps;
 reg was_blocked;

 task check_events;
   integer index;
   reg [63:0] raw_bitmap,stable_bitmap,changes_bitmap,published,expected;
   reg overlap,history_empty,permit;
   begin
     history_empty=1;
     for(index=0;index<32;index=index+1)
       if(history[index]!=0) history_empty=0;
     for(index=0;index<8;index=index+1) begin
       raw_bitmap[8*index+:8]=history[4*index];
       stable_bitmap[8*index+:8]=stable[index];
       changes_bitmap[8*index+:8]=events[index];
       published[8*index+:8]=dut.u40.mem[8'hd0+index];
     end
     overlap=(((raw_bitmap-1'b1)&raw_bitmap)!=0) ||
             (((stable_bitmap-1'b1)&stable_bitmap)!=0);
     permit=!overlap && !was_blocked;
     expected=permit ? (raw_bitmap & stable_bitmap & changes_bitmap) : 0;
     was_blocked=overlap || (was_blocked && (!history_empty || stable_bitmap!=0));
     if(dut.u40.mem[8'hc7]!==(was_blocked ? 8'h08 : 8'h00) ||
        dut.u40.mem[8'hc6]!==(permit ? 8'hff : 8'h00) ||
        published!==(raw_bitmap & stable_bitmap & changes_bitmap))
       $fatal(1,"published event mismatch chunk=%d block=%h gate=%h bitmap=%h",
              chunk,dut.u40.mem[8'hc7],dut.u40.mem[8'hc6],published);
     if(expected!=0) accepted=accepted+1;
     sweeps=sweeps+1;
   end
 endtask

 task exercise(input integer chunks);
   begin
     booting=1;
     run=0;
     scheduled_row=-1;
     selections=0;
     expected_selections=0;
     accepted=0;
     sweeps=0;
     was_blocked=0;
     for(row=0;row<8;row=row+1) begin
       last_selection[row]=0;
       stable[row]=0;
       events[row]=0;
     end
     for(k=0;k<32;k=k+1) history[k]=0;
     #9000;run=1;
     for(cycle=0;cycle<boot_cycles[0];cycle=cycle+1) begin
       @(posedge frame_clk);#30;
       if(out_data!==refout || ksel!==0) $fatal(1,"boot output divergence");
     end
     for(k=8'h80;k<=8'haf;k=k+1)
       if(dut.u40.mem[k]!==0) $fatal(1,"boot did not clear %h",k);
     if(dut.u40.mem[8'hc1]!==1) $fatal(1,"invalid boot phase");
     if(filtered) begin
       if(dut.u40.mem[8'hc6]!==0 || dut.u40.mem[8'hc7]!==0)
         $fatal(1,"boot did not clear publication state");
       for(k=8'hd0;k<=8'hd7;k=k+1)
         if(dut.u40.mem[k]!==0) $fatal(1,"boot did not clear event bitmap");
     end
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
       for(cycle=0;cycle<CHUNK_CYCLES;cycle=cycle+1) begin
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
       if(filtered && scheduled_row==0 && dut.u40.mem[8'hc6]!==0)
         $fatal(1,"publication state remained valid at start of sweep");
       if(filtered && scheduled_row==7) check_events;
     end
     for(k=0;k<32768;k=k+1)
       if(!((k<=72) || (k>=8'h80 && k<=8'haf) || (k>=8'hb8 && k<=8'hbe) || k==8'hc0 || k==8'hc1)
          && !(filtered && (filter_tables(k) || filter_runtime(k)))
          && dut.u40.mem[k]!==8'ha5) $fatal(1,"SRAM guard %h",k);
     if(filtered) begin
       if(accepted!=(chunks==350 ? 2 : 1)) $fatal(1,"accepted event count %d",accepted);
       $display("PASS %0d sweep publications, %0d accepted presses",sweeps,accepted);
     end
     $display("PASS %0d VGA cycles, %0d row samples, fixed %0d-cycle cadence, 32 KiB SRAM guard",chunks*CHUNK_CYCLES,selections,18*CHUNK_CYCLES);
   end
 endtask

 initial begin
   late_columns=$test$plusargs("late_columns");
   filtered=$test$plusargs("filtered");
   $readmemh("reports/timed_boot_cycles.hex",boot_cycles);
   for(k=0;k<32768;k=k+1) dut.u40.mem[k]=8'ha5;
   exercise(350);
   if(filtered && (dut.u40.mem[8'hc7]!==8'h08 || dut.u40.mem[8'h80]!==8'h80))
     $fatal(1,"restart fixture needs blocked state and stale history");
   exercise(62);
   $display("PASS two VGA frames and restart with stale SRAM, four-observation boundary and disagreement");
   $finish;
 end
 initial begin #50000000;$fatal(1,"timeout");end
endmodule
