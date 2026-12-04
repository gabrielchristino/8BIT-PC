`timescale 1ns/1ps
// Compare existing synchronous manual-reset drain with emergency POR.
// Early warning is a hypothetical held-low open-drain RESET_REQ_N source.
// No change to schematic, no physical guarantee of warning or clock survival.
module tb_sram_early_warning;
    reg clk=0, clock_enable=1, power=1, req=1;
    wire stage,por,ce_n,frame,req_sample,run;
    wire [4:0] ph;
    wire pending,write_req,store_oe_n,ram_oe_n,ram_we_n;
    act74 u55a(clk,1'b1,1'b1,power,stage,);
    act74 u55b(clk,stage,1'b1,power,por,ce_n);
    phase_ring ring(clk,por,ph,frame);
    act74 u8a(frame,req,1'b1,por,req_sample,);
    act74 u8b(frame,req_sample,1'b1,por,run,);
    sram_control baseline(clk,run,frame,req_sample&run,ph,6'h15,
                          pending,write_req,store_oe_n,ram_oe_n,ram_we_n);
    always #16 if(clock_enable) clk=~clk;
    integer full_pulses=0,active_warnings=0,offset;
    realtime write_start=-1,warning_start,worst_drain=0,drain;
    reg monitor=0;
    task check(input cond,input string reason);
        if(cond!==1'b1) $fatal(1,"%s",reason);
    endtask
    always @(negedge ram_we_n)
        if(monitor) begin
            check(power && run && !ce_n,"unexpected write start");
            write_start=$realtime;
        end
    always @(posedge ram_we_n)
        if(monitor && write_start>=0) begin
            check($realtime-write_start>=31.999,"truncated normal write pulse");
            full_pulses=full_pulses+1;
            write_start=-1;
        end
    task boot;
        begin
            monitor=0;
            req=1;
            power=0;
            #4;
            check(ce_n===1 && ram_we_n===1,"emergency inhibit at boot");
            power=1;
            wait(run===1'b1);
            #1;
            check(!ce_n,"SRAM selected after boot");
            write_start=-1;
            monitor=1;
        end
    endtask
    initial begin
        #1;
        for(offset=0;offset<160;offset=offset+1) begin
            boot;
            // RUN is asserted at FRAME, but PENDING is still empty on
            // that edge. Wait for the NEXT FRAME to accept a real store.
            @(posedge frame); #1;
            check(run && write_req && pending && ram_we_n,
                  "steady-state store was not armed");
            // FRAME falls at PH1; WE asserts on the next master edge
            // (PH2) and deasserts one master period later (PH3).
            @(negedge frame);
            #(offset+0.5);
            check((ram_we_n===1'b0)==(offset>=32 && offset<64),
                  "warning offset does not cover intended WE aperture");
            if(!ram_we_n) active_warnings=active_warnings+1;
            warning_start=$realtime;
            req=0;
            @(negedge run);
            drain=$realtime-warning_start;
            if(drain>worst_drain) worst_drain=drain;
            #1;
            check(drain<=320,"warning drain exceeded two FRAME periods");
            check(!pending && ram_we_n && store_oe_n && ram_oe_n,"bus not idle after drain");
            repeat(10) begin
                @(posedge clk); #1;
                check(!run && !pending && ram_we_n && store_oe_n,"write resumed while warning held");
            end
            monitor=0;
            power=0; #1;
            check(ce_n && ram_we_n,"emergency inhibit after drain");
        end
        check(active_warnings==32 && full_pulses>=160,"incomplete active-write or pulse coverage");
        $display("PASS early-warning offsets=160 active-write-warnings=%0d complete-WE-pulses=%0d worst-drain-ns=%0.3f",active_warnings,full_pulses,worst_drain);
        // Negative: warning cannot drain when the clock stops mid-write.
        boot;
        @(negedge ram_we_n); #1;
        monitor=0;
        clock_enable=0;
        req=0; #350;
        check(run && !ram_we_n,"negative control: clock-stopped drain unexpectedly completed");
        power=0; #1;
        check(ce_n && ram_we_n,"emergency path must still inhibit");
        $display("PASS negative: stopped-clock warning cannot drain; emergency POR deselects");
        $display("BLOCKED: physical source reserve, supervisor latency, actual DQ/address and reset timing");
        $finish;
    end
    initial begin
        #5000000;
        $fatal(1,"early-warning timeout");
    end
endmodule
