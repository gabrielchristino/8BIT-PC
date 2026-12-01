`timescale 1ns/1ps
// Abstract path fixture, not vendor timing models.
// Rev9 report: data arrival <=116.4ns, earliest capture 129.5ns.
module tb_capture_timing;
 parameter integer FLASH=70, MUX=14, LAUNCH=32, CAPTURE=130, FEEDBACK=6, EXPECT_BAD=0;
 reg [7:0] source=0;
 reg [7:0] feedback=0;
 wire [7:0] flash_data, mux_data;
 assign #(FLASH) flash_data=source;
 assign #(MUX) mux_data=flash_data;
 wire [7:0] d=mux_data ^ feedback;
 realtime changed=0, edge_time=-1000;
 integer setup_bad=0, hold_bad=0;
 reg [7:0] captured;
 always @(d) begin
   changed=$realtime;
   if($realtime-edge_time<1) hold_bad=hold_bad+1;
 end
 initial begin
   #200;
   #(LAUNCH); source=8'h5a;
   #(CAPTURE-LAUNCH);
   edge_time=$realtime;
   if($realtime-changed<1 || d!==8'h5a) setup_bad=setup_bad+1;
   captured=d;
   #(FEEDBACK); feedback=8'hff;
   #100;
   if(EXPECT_BAD==0 && (setup_bad || hold_bad || captured!==8'h5a)) $fatal(1,"nominal capture");
   if(EXPECT_BAD==1 && !setup_bad) $fatal(1,"missed late data");
   if(EXPECT_BAD==2 && !hold_bad) $fatal(1,"missed hold violation");
   $display("PASS capture fixture flash=%0d mux=%0d capture=%0d feedback=%0d setup=%0d hold=%0d",FLASH,MUX,CAPTURE,FEEDBACK,setup_bad,hold_bad);
   $finish;
 end
endmodule
