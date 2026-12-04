`timescale 1ns/1ps
module tb_sram_write_window;
 parameter integer FAULT=0;
 reg run=0,ce_n=0,oe_n=1,we_n=1;
 reg [14:0] addr=0;
 reg [7:0] cpu=8'bz,ram=8'bz;
 wire [7:0] dq;
 assign dq=cpu; assign dq=ram;
 sram_write_window_monitor dut(run,ce_n,oe_n,we_n,addr,dq,cpu,ram);
 initial begin
   if(FAULT==7) begin
     // Previous setup/hold/pulse checks pass, but tWC is 14.5ns.
     #5;addr=15'h0012;cpu=8'ha5;
     #1;run=1;
     #1;we_n=0;
     #11;we_n=1;
     #1.5;addr=15'h0013;
     #10;$fatal(1,"expected address cycle fault not detected");
   end
   #5;addr=15'h0012;
   #5;run=1;
   #10;we_n=0;
   fork
     begin #(FAULT==1?25:10);cpu=8'ha5;end
     begin #16;if(FAULT==2) addr=15'h0013; if(FAULT==3) oe_n=0;end
     begin #(FAULT==5?8:32);we_n=1;end
     begin #32.5;if(FAULT==4) cpu=8'h5a;end
     begin #18;if(FAULT==6) ram=8'ha5;end
   join
   #10;
   if(FAULT!=0) $fatal(1,"expected monitor fault not detected");
   dut.report();
   if(dut.late_writes!=1 || dut.max_late!=10 || dut.min_setup!=22)
     $fatal(1,"late-data fixture measurements");
   $finish;
 end
endmodule
