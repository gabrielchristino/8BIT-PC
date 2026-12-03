`timescale 1ns/1ps
module tb_vga_registered_line;
 // Profiles: ideal; slow H/late V; slow V/late H; fast carry/late V;
 // fast carry/late H. Separate branch clocks, common clock within axis.
 parameter integer PROFILE=0;
 localparam integer HOFF=(PROFILE==2 || PROFILE==4)?11:0;
 localparam integer VOFF=(PROFILE==1 || PROFILE==3)?11:0;
 localparam realtime CQ=(PROFILE==0)?0:((PROFILE==1 || PROFILE==2)?15:3);
 localparam realtime RCO=(PROFILE==0)?0:((PROFILE==1 || PROFILE==2)?15.2:4.3);
 localparam realtime FFQ=(PROFILE==0)?0:((PROFILE==1 || PROFILE==2)?13:4);
 localparam realtime GATE=(PROFILE==0)?0:((PROFILE==1 || PROFILE==2)?10:1);
 localparam realtime ROM=(PROFILE==0)?0:((PROFILE==1 || PROFILE==2)?70:20);
 reg h_clk=0,v_clk=0,frame=0,sample=0,release_clk=0,por_n=1;
 reg raw_carry=0,early_init=0;
 reg [7:0] color=0;
 wire hs,vs,vis,init;
 wire [7:0] rgb,h;
 wire [11:0] v;
 vga_registered_line #(.CQ(CQ),.RCO(RCO),.FFQ(FFQ),.GATE(GATE),.ROM(ROM))
 dut(h_clk,v_clk,frame,sample,release_clk,por_n,raw_carry,early_init,color,hs,vs,vis,rgb,h,v,init);
 integer i,x,y,checks=0;
 task tick;
  input integer check_pixel;
  input integer index;
  begin
   fork
    begin #(1+HOFF);h_clk=1;#16;h_clk=0;end
    begin #(1+VOFF);v_clk=1;#16;v_clk=0;end
    begin #33;frame=1;#16;frame=0;end
    begin #65;release_clk=1;#16;release_clk=0;end
    begin #129;sample=1;#16;sample=0;end
    begin
     #155;
     if(check_pixel) begin
      x=index%199;y=(index/199)%525;
      if(h!==x+57 || v!==y+3571)
       $fatal(1,"registered raster count mismatch at %0d h=%0d v=%0d",index,h,v);
      if(hs!==!(x>=163 && x<187) || vs!==!(y>=490 && y<492) || vis!==(x<159 && y<480))
       $fatal(1,"registered sync/blank mismatch at %0d",index);
      if(rgb!==((x<159 && y<480)?color:8'b0))
       $fatal(1,"registered RGB mismatch at %0d",index);
      checks=checks+1;
     end
    end
    begin #160;end
   join
  end
 endtask
 initial begin
  raw_carry=$test$plusargs("raw_carry");
  early_init=$test$plusargs("early_init");
  #1;por_n=0;#100;
  if(hs!==1 || vs!==1 || vis!==0) $fatal(1,"reset outputs");
  por_n=1;
  tick(0,0);tick(0,0);
  for(i=0;i<208950;i=i+1) begin color=i[7:0];tick(1,i);end
  // Restart at an arbitrary point, not a raster boundary.
  for(i=0;i<137;i=i+1) tick(0,0);
  por_n=0;#100;
  if(hs!==1 || vs!==1 || vis!==0) $fatal(1,"restart outputs");
  por_n=1;
  tick(0,0);tick(0,0);
  for(i=0;i<200;i=i+1) begin color=i[7:0];tick(1,i);end
  $display("PASS registered line profile=%0d H offset=%0d V offset=%0d positions=%0d restart",PROFILE,HOFF,VOFF,checks);
  $finish;
 end
endmodule
