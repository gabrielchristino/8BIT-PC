`timescale 1ns/1ps
// Compare U7B PH3 vs buffered PH3_AUX with the actual logical ring,
// U8 reset-drain FFs, and U102/U103 capture sequence. No full CPU or
// transistor/metastability model. Input columns are stable before PH1.
module tb_keyboard_ph3_aux;
 parameter integer PROFILE=0;
 localparam realtime Q74=(PROFILE==0)?0:((PROFILE==1||PROFILE==3)?13:3);
 localparam realtime Q273=(PROFILE==0)?0:((PROFILE==1||PROFILE==3)?12.3:3.5);
 localparam realtime ROUTE=(PROFILE==0)?0:5;
 localparam realtime AUX=(PROFILE==0)?0:((PROFILE==1||PROFILE==4)?10:1.5);
 localparam realtime FDEL=(PROFILE==0)?0:((PROFILE==2||PROFILE==3)?10:1.5);
 localparam realtime P1DEL=(PROFILE==0)?0:((PROFILE==2||PROFILE==4)?10:1.5);
 reg clk=0,por_n=1,request_n=0;
 always #16 clk=~clk;
 wire [4:0] ph;
 wire frame_raw,frame_clk,ph1,ph3_aux;
 phase_ring ring(clk,por_n,ph,frame_raw);
 assign #(FDEL) frame_clk=frame_raw;
 assign #(P1DEL) ph1=ph[1];
 assign #(AUX) ph3_aux=ph[3];
 wire req_raw,req_sample,run_raw,run_n;
 // U8A and U8B, both clocked by FRAME, async POR clear.
 act74 u8a(frame_clk,request_n,1'b1,por_n,req_raw,);
 assign #(Q74+ROUTE) req_sample=req_raw;
 act74 u8b(frame_clk,req_sample,1'b1,por_n,run_raw,);
 assign #(Q74) run_n=run_raw;
 reg early=0,late=0;
 wire alt_clk=early?ph1:(late?frame_clk:ph3_aux);
 wire reset0_raw,reset1_raw,reset0,reset1;
 act74 u7_ref(ph[3],1'b1,1'b1,run_n,reset0_raw,);
 act74 u7_alt(alt_clk,1'b1,1'b1,run_n,reset1_raw,);
 assign #(Q74+ROUTE) reset0=reset0_raw,reset1=reset1_raw;
 reg [7:0] columns=8'ha5;
 reg [7:0] a0_raw,b0_raw,a1_raw,b1_raw;
 wire [7:0] a0,b0,a1,b1;
 assign #(Q273) a0=a0_raw,b0=b0_raw,a1=a1_raw,b1=b1_raw;
 always @(posedge ph1 or negedge reset0)
  if(!reset0) a0_raw<=0; else a0_raw<=columns;
 always @(posedge frame_clk or negedge reset0)
  if(!reset0) b0_raw<=0; else b0_raw<=a0;
 always @(posedge ph1 or negedge reset1)
  if(!reset1) a1_raw<=0; else a1_raw<=columns;
 always @(posedge frame_clk or negedge reset1)
  if(!reset1) b1_raw<=0; else b1_raw<=a1;
 integer checks=0,restarts=0,i,j;
 reg [7:0] expected;
 task clear_check;
  begin
   if({reset0,reset1,a0,b0,a1,b1}!==34'b0)
    $fatal(1,"keyboard reset clear mismatch");
  end
 endtask
 initial begin
  early=$test$plusargs("early");
  late=$test$plusargs("late");
  #1;por_n=0;
  #100;clear_check();por_n=1;
  // Reset request stays low while the POR-seeded ring runs.
  repeat(3) @(posedge frame_clk);
  #40;clear_check();
  for(i=0;i<5;i=i+1) begin
   // Different external request offsets within a master cycle.
   @(negedge clk); #(i*7+1);request_n=1;
   @(posedge run_n);
   if(reset0!==0 || reset1!==0) $fatal(1,"keyboard release before phase");
   // First PH1 after RUN must still be masked.
   @(posedge ph1); #20;
   if(reset0!==0 || reset1!==0 || a0!==0 || a1!==0)
    $fatal(1,"keyboard release before PH3");
   @(posedge ph[3]); #29;
   if(reset0!==1 || reset1!==1) $fatal(1,"keyboard release missing after PH3");
   @(posedge frame_clk); #14;
   if(b0!==0 || b1!==0) $fatal(1,"keyboard first FRAME not empty");
   for(j=0;j<256;j=j+1) begin
    expected=j[7:0] ^ (i*37);
    columns=expected;
    @(posedge ph1); #14;
    if(a0!==expected || a1!==expected) $fatal(1,"keyboard PH1 sample mismatch");
    columns=~expected; // change after PH1; must not bypass stage 1
    @(posedge frame_clk); #14;
    if(b0!==expected || b1!==expected) $fatal(1,"keyboard FRAME sample mismatch");
    checks=checks+1;
   end
   @(negedge clk); #(i*7+1);request_n=0;
   @(negedge run_n);
   #40;clear_check();
   // Functional reset must leave the phase ring running.
   @(posedge ph[3]); @(posedge frame_clk); #14;clear_check();
   restarts=restarts+1;
  end
  if(checks!=1280 || restarts!=5) $fatal(1,"coverage");
  $display("PASS PH3_AUX keyboard profile=%0d transfers=%0d reset cycles=%0d",PROFILE,checks,restarts);
  $finish;
 end
 initial begin #1000000; $fatal(1,"keyboard PH3_AUX watchdog");end
endmodule
