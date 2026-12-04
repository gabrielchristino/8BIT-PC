// Cumulative flags70-ph1dist candidate: complementary U55B output.
// Zero-delay digital model; no analog assertion or interrupted-write guarantee.
`timescale 1ns/1ps
module tb_sram_por_complement;
    reg clk=0, power=1, req=1;
    reg [5:0] op=6'h15; // dst5, immediate/store request
    wire stage,por,frame,req_sample,run;
    wire [4:0] ph;
    wire pending,write_req,store_oe_n,ram_oe_n,ram_we_n;
    wire ce_n;
    act74 u55a(clk,1'b1,1'b1,power,stage,);
    act74 u55b(clk,stage,1'b1,power,por,ce_n);
    phase_ring ring(clk,por,ph,frame);
    act74 u8a(frame,req,1'b1,por,req_sample,);
    act74 u8b(frame,req_sample,1'b1,por,run,);
    sram_control baseline(clk,run,frame,req_sample&run,ph,op,
                          pending,write_req,store_oe_n,ram_oe_n,ram_we_n);
    // U55B /Q drives CE; U47B remains reserved for raster.
    integer edges=0,write_cuts=0,tests=0;
    task check(input cond,input string reason);
        if(cond!==1'b1) $fatal(1,"%s",reason);
    endtask
    task tick;
        begin
            #16 clk=1; #16 clk=0; #1;
            edges=edges+1;
            if(power) begin
                check(ce_n===!por,"complementary POR");
                if(run) check(ce_n===0,"CE must be active before execution");
            end
        end
    endtask
    task boot;
        begin
            power=0; #2;
            check(ce_n===1 && ram_we_n===1,"async inhibit");
            power=1; #2;
            check(ce_n===1,"no reenable without clock");
            repeat(30) tick;
            check(run && !ce_n,"startup and authorization");
        end
    endtask
    always @(negedge ce_n) begin
        #1;
        if(power) begin
            check(ram_we_n===1,"CE reenabled during write");
            check(por===1 && run===0,"CE release must precede RUN");
        end
    end
    integer phase;
    initial begin
        #1;
        for(phase=0;phase<10;phase=phase+1) begin
            req=1;
            boot;
            repeat(phase%5) tick;
            if(phase>=5) begin #16 clk=1; #1; end
            if(!ram_we_n) write_cuts=write_cuts+1;
            // Cut while clock is stopped at each phase; allow digital settling.
            power=0; #2;
            check(ce_n===1 && ram_we_n===1,"inhibit with master stopped");
            // Negative control: legacy /CE=0 alone cannot exclude a stuck-low WE.
            check((!1'b0 && !1'b0) && !(!ce_n && !1'b0),"stuck-WE counterexample");
            #96; clk=0;
            power=1; #96;
            check(ce_n===1,"early enable after recovery without clock");
            repeat(30) tick;
            check(run && !ce_n,"recovery after clock resumes");
            tests=tests+1;
        end
        check(write_cuts>0,"test never interrupted active write");
        req=0;
        repeat(15) tick;
        check(!run && !ce_n && ram_we_n,"manual reset preserves CE and drains WE");
        req=1;
        repeat(15) tick;
        check(run && !ce_n,"manual reset recovery");
        $display("PASS %0d high/low-clock phase cuts, %0d active-write cuts, %0d master edges, manual reset and stopped-clock restart",tests,write_cuts,edges);
        $display("BLOCKED: analog supervisor latency, partial-write integrity and reset release timing");
        $finish;
    end
endmodule
