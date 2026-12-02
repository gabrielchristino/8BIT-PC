`timescale 1ns/1ps
module tb_native_event_filter;
 reg clk=0,run=1;
 always #16 clk=~clk;
 wire [15:0] pc;
 wire [7:0] out_data,acc,opb,ml,mh,dq,ksel;
 wire [4:0] ph;
 wire frame_clk,pending,store_n,oe_n,we_n;
 cpu_core_ksel_candidate dut(clk,run,8'b0,pc,out_data,acc,opb,ml,mh,ph,frame_clk,dq,pending,store_n,oe_n,we_n,ksel);
 reg [7:0] initial_memory [0:32767];
 reg [15:0] length [0:0];
 integer cases=0,bit_index;
 reg [63:0] bit_map;

 function writable(input integer address);
   writable=(address>=16'h00c2 && address<=16'h00c8) ||
            (address>=16'h00d0 && address<=16'h00d7);
 endfunction
 always @(posedge we_n) if(run && pending && !store_n) begin
   if(mh!==0 || ^{ml,dq}===1'bx || !writable({mh,ml}))
     $fatal(1,"invalid filter write %h:%h = %h",mh,ml,dq);
 end

 task check_case(input [63:0] raw, stable, changes, older, expected,
                 input was_blocked, blocked, permit);
   integer k,row;
   reg [63:0] result;
   begin
     run=0;
     for(k=0;k<32768;k=k+1) dut.u40.mem[k]=initial_memory[k];
     for(row=0;row<8;row=row+1) begin
       dut.u40.mem[8'h80+4*row]=raw[8*row+:8];
       dut.u40.mem[8'h81+4*row]=older[8*row+:8];
       dut.u40.mem[8'h82+4*row]=0;
       dut.u40.mem[8'h83+4*row]=0;
       dut.u40.mem[8'ha0+row]=stable[8*row+:8];
       dut.u40.mem[8'ha8+row]=changes[8*row+:8];
     end
     dut.u40.mem[8'hc7]=was_blocked ? 8'h08 : 8'h00;
     #200;run=1;
     repeat(length[0]+5) @(posedge frame_clk);
     #30;
     if(dut.u40.mem[8'hc7]!==(blocked ? 8'h08 : 8'h00) ||
        dut.u40.mem[8'hc6]!==(permit ? 8'hff : 8'h00))
       $fatal(1,"event policy case %0d block=%h gate=%h",cases,dut.u40.mem[8'hc7],dut.u40.mem[8'hc6]);
     for(row=0;row<8;row=row+1) begin
       result[8*row+:8]=dut.u40.mem[8'hd0+row] & dut.u40.mem[8'hc6];
       if(dut.u40.mem[8'h80+4*row]!==raw[8*row+:8] ||
          dut.u40.mem[8'h81+4*row]!==older[8*row+:8] ||
          dut.u40.mem[8'h82+4*row]!==0 || dut.u40.mem[8'h83+4*row]!==0 ||
          dut.u40.mem[8'ha0+row]!==stable[8*row+:8] ||
          dut.u40.mem[8'ha8+row]!==changes[8*row+:8])
         $fatal(1,"source changed case %0d row %0d",cases,row);
     end
     if(result!==expected) $fatal(1,"event bitmap case %0d got=%h expected=%h",cases,result,expected);
     for(k=0;k<32768;k=k+1)
       if(!writable(k) && (k<8'h80 || k>8'haf) && dut.u40.mem[k]!==initial_memory[k])
         $fatal(1,"SRAM guard case %0d address=%h",cases,k);
     cases=cases+1;
   end
 endtask

 initial begin
   $readmemh("reports/filter_sram.hex",initial_memory);
   $readmemh("reports/filter_cycles.hex",length);
   for(bit_index=0;bit_index<64;bit_index=bit_index+1) begin
     bit_map=64'b1<<bit_index;
     check_case(bit_map,bit_map,bit_map,0,bit_map,0,0,1);
   end
   check_case('h3,'h1,'h1,0,0,0,1,0); // raw overlap within row
   check_case('h101,'h1,'h1,0,0,0,1,0); // raw overlap across rows
   check_case('h1,'h101,'h1,0,0,0,1,0); // stable overlap
   check_case('h1,'h2,'h2,0,0,0,0,1); // different raw and stable
   check_case('h1,'h1,0,0,0,0,0,1); // held, no fresh event
   check_case(0,0,0,'h8000000000000000,0,1,1,0); // old sample still pressed
   check_case(0,0,0,0,0,1,0,0); // complete release clears lock
   check_case(~64'b0,~64'b0,~64'b0,~64'b0,0,0,1,0); // saturation
   $display("PASS %0d native event-filter cases, 64 scan addresses, full SRAM write guard",cases);
   $finish;
 end
 initial begin #30000000;$fatal(1,"timeout");end
endmodule
