// Logical transcription of Rev9 U1-U3, integrated POR_N.
module phase_ring(input wire clk,por_n,output wire [4:0] ph,output wire frame_clk);
 act74 u1a(clk,ph[4],por_n,1'b1,ph[0],);
 act74 u1b(clk,ph[0],1'b1,por_n,ph[1],);
 act74 u2a(clk,ph[1],1'b1,por_n,ph[2],);
 act74 u2b(clk,ph[2],1'b1,por_n,ph[3],);
 act74 u3a(clk,ph[3],1'b1,por_n,ph[4],);
 act74 u3b(clk,ph[4],1'b1,por_n,frame_clk,);
endmodule
