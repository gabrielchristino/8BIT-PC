`timescale 1ns/1ps
// CY7C199CN -15, 001-06435 Rev *J pp 8,10, Fig 5, notes 5,9,14-16.
// WE-controlled, CE low, OE high during write. 1ns engineering reserve
// over vendor minima, plus conservative start-to-start interval.
// Event model, NOT analog validity, threshold or PCB qualification.
module sram_write_window_monitor(
 input wire run,ce_n,oe_n,we_n,
 input wire [14:0] addr,
 input wire [7:0] dq,cpu_drive,ram_drive
);
 integer writes=0,late_writes=0;
 reg active=0,late=0;
 reg wrote_at_addr=0;
 integer address_cycles=0;
 realtime min_address_cycle=1e9;
 reg [14:0] held_addr;
 realtime start_t=-10000,last_start=-10000,last_end=-10000;
 realtime addr_t=-10000,data_t=-10000,first_valid=-10000;
 realtime min_pulse=1e9,min_setup=1e9,min_aw=1e9,min_sa=1e9,min_cycle=1e9,max_late=0;
 function automatic valid_data;
   input [7:0] d,c,r;
   begin valid_data=(^d!==1'bx && ^c!==1'bx && d===c && r===8'bz);end
 endfunction
 always @(addr) begin
   if(run && active) $fatal(1,"WE window address changed during write");
   if(run && $realtime-last_end<1) $fatal(1,"WE window address hold");
   // Figure 5: tWC is the address interval containing a write.
   if(run && wrote_at_addr) begin
     if($realtime-addr_t<16) $fatal(1,"WE window address cycle tWC");
     if($realtime-addr_t<min_address_cycle) min_address_cycle=$realtime-addr_t;
     address_cycles=address_cycles+1;
   end
   wrote_at_addr=0;
   addr_t=$realtime;
 end
 always @(dq or cpu_drive or ram_drive) begin
   if(run && cpu_drive!==8'bz && ram_drive!==8'bz) $fatal(1,"WE window driver overlap");
   if(run && $realtime-last_end<1) $fatal(1,"WE window data hold");
   data_t=$realtime;
   if(active && first_valid<0 && valid_data(dq,cpu_drive,ram_drive)) first_valid=$realtime;
 end
 always @(oe_n or ce_n) if(run && active && (oe_n!==1'b1 || ce_n!==1'b0))
   $fatal(1,"WE window OE/CE changed during write");
 always @(negedge we_n) if(run && we_n===1'b0) begin
   if(active) $fatal(1,"WE window nested pulse");
   if(ce_n!==1'b0 || oe_n!==1'b1) $fatal(1,"WE window OE/CE at start");
   if(^addr===1'bx || $realtime-addr_t<1) $fatal(1,"WE window address setup at start");
   if($realtime-last_start<16) $fatal(1,"WE window cycle spacing");
   if(last_start>=0 && $realtime-last_start<min_cycle) min_cycle=$realtime-last_start;
   start_t=$realtime;last_start=start_t;
   if(start_t-addr_t<min_sa) min_sa=start_t-addr_t;
   held_addr=addr;active=1;
   late=!valid_data(dq,cpu_drive,ram_drive);
   first_valid=late?-10000:start_t;
 end
 always @(posedge we_n) if(active) begin
   if(!run || ce_n!==1'b0 || oe_n!==1'b1) $fatal(1,"WE window terminated outside mode");
   if($realtime-start_t<10) $fatal(1,"WE window pulse width");
   if(addr!==held_addr || $realtime-addr_t<11) $fatal(1,"WE window address setup at end");
   if(!valid_data(dq,cpu_drive,ram_drive) || $realtime-data_t<10)
     $fatal(1,"WE window data setup at end");
   if(first_valid<0) $fatal(1,"WE window no valid data");
   if($realtime-start_t<min_pulse) min_pulse=$realtime-start_t;
   if($realtime-data_t<min_setup) min_setup=$realtime-data_t;
   if($realtime-addr_t<min_aw) min_aw=$realtime-addr_t;
   if(late) begin
     late_writes=late_writes+1;
     if(first_valid-start_t>max_late) max_late=first_valid-start_t;
   end
   writes=writes+1;last_end=$realtime;active=0;wrote_at_addr=1;
 end
 task report;
   begin
     if(!writes || active) $fatal(1,"WE window coverage");
     if(wrote_at_addr && $realtime-addr_t<16) $fatal(1,"WE window final address cycle tWC");
     $display("WE address cycles completed=%0d min_closed_interval=%0.3fns final_elapsed=%0.3fns",address_cycles,min_address_cycle,$realtime-addr_t);
     $display("PASS WE window writes=%0d late_start=%0d max_invalid_prefix=%0.3fns min_valid_before_end=%0.3fns min_pulse=%0.3fns min_addr_before_start=%0.3fns min_addr_before_end=%0.3fns min_start_spacing=%0.3fns",
       writes,late_writes,max_late,min_setup,min_pulse,min_sa,min_aw,min_cycle);
   end
 endtask
endmodule
