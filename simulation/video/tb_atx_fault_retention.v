`timescale 1ns/1ps
// Existing U55, phase_ring, U8 and SRAM-control RTL, plus a candidate
// PWR_OK front end. Front-end delays are independent screening proxies,
// not an electrical model or a minimum pulse-width guarantee.
module tb_atx_fault_retention;
    parameter integer PROFILE=0;
    // Default preserves the #148 direct fixture. PH1/PH2 are comparisons.
    parameter integer QUAL_PHASE=0;
    // Exact split POR endpoints of the flags72-atx KiCad candidate.
    parameter integer SPLIT_POR=0, POR_A_NS=1, POR_B_NS=10;
    localparam integer HCT=(PROFILE==0?0:PROFILE==1?15:40);
    localparam integer FFQ=(PROFILE==0?0:PROFILE==1?8:13);
    localparam integer GATE=(PROFILE==0?0:PROFILE==1?5:10);
    localparam integer GUARD_BOUND=2*HCT+FFQ+3*GATE+(QUAL_PHASE==0?0:160+FFQ);
    reg clk=0, clock_enable=1, local_good=1, pg=0, manual_n=1;
    reg no_latch=0,no_guard=0,watch=0,warning=0;
    wire stage,por,ce_n,frame,req_sample,run;
    wire pg_bad,pg_clean,fault,fault_n,fault_n_del,permit,req_in,exec_allow,admit;
    wire pending,write_req,store_oe_n,ram_oe_n,ram_we_n,pc_clk;
    wire [4:0] ph;
    act74 u55a(clk,1'b1,1'b1,local_good,stage,);
    act74 u55b(clk,stage,1'b1,local_good,por,ce_n);
    wire por_a,por_b;
    generate
        if(SPLIT_POR==0) begin : common_reset
            assign por_a=por;
            assign por_b=por;
            phase_ring ring(clk,por,ph,frame);
        end else begin : distributed_reset
            assign #(POR_A_NS) por_a=por;
            assign #(POR_B_NS) por_b=por;
            // U231C drives U1/U2; U231D drives U3/U8/U230B.
            // U230A and CE remain on U55 complementary outputs.
            act74 u1a(clk,ph[4],por_a,1'b1,ph[0],);
            act74 u1b(clk,ph[0],1'b1,por_a,ph[1],);
            act74 u2a(clk,ph[1],1'b1,por_a,ph[2],);
            act74 u2b(clk,ph[2],1'b1,por_a,ph[3],);
            act74 u3a(clk,ph[3],1'b1,por_b,ph[4],);
            act74 u3b(clk,ph[4],1'b1,por_b,frame,);
        end
    endgenerate
    // U105D/E candidate, separate retention FF (not an occupied U8 half).
    assign #(HCT) pg_bad=~pg;
    assign #(HCT) pg_clean=~pg_bad;
    act74 retained(pg_bad,1'b1,1'b1,por,fault,fault_n);
    assign #(FFQ) fault_n_del=fault_n;
    assign #(GATE) permit=pg_clean & (no_latch | fault_n_del);
    wire qualified_permit;
    generate
        if(QUAL_PHASE==0) begin : direct
            assign qualified_permit=permit;
        end else begin : retimed
            wire sampled_permit;
            // Second half of the same candidate ACT74. POR clears both.
            act74 qualify(ph[QUAL_PHASE],permit,1'b1,por_b,sampled_permit,);
            assign #(FFQ) qualified_permit=sampled_permit;
        end
    endgenerate
    assign #(GATE) req_in=manual_n & qualified_permit;
    act74 u8a(frame,req_in,1'b1,por_b,req_sample,);
    act74 u8b(frame,req_sample,1'b1,por_b,run,);
    assign exec_allow=req_sample & run;
    // Only admission gains the asynchronous permit. Never gate PC or WE.
    assign #(GATE) admit=exec_allow & (no_guard | qualified_permit);
    sram_control control(clk,run,frame,admit,ph,6'h15,
                         pending,write_req,store_oe_n,ram_oe_n,ram_we_n);
    act74 u9a(clk,ph[4]&exec_allow,1'b1,run,pc_clk,);
    always #16 if(clock_enable) clk=~clk;

    integer width, wi, offset, cases=0, active=0, retained_count=0;
    integer completed=0, raw_admissions=0, raw_extra=0, late_admissions=0;
    integer extra_cases=0, max_extra=0, stopped=0;
    realtime start_we=-1, warn_at=-1, stop_at=-1, gate_at=-1;
    realtime worst_drain=0, worst_guard=0;
    reg gate_sample;
    integer ring_checks=0, emergency_checks=0;
    always @(posedge clk) begin
        #0.001;
        if(SPLIT_POR && local_good && por_a && por_b) begin
            check(ph!=0 && (ph & (ph-5'b00001))==0 && frame==ph[0],"split POR one-hot/FRAME");
            ring_checks=ring_checks+1;
        end
    end
    realtime pc_start=-1;
    integer pc_pulses=0, bus_checks=0;
    // Sample settled zero-delay control outputs, not analog DQ or setup.
    always @(posedge clk) begin
        #0.001;
        if(watch && QUAL_PHASE!=0) begin
            check(store_oe_n || ram_oe_n,"STORE driver and SRAM read overlap");
            if(!ram_we_n) check(!store_oe_n && ram_oe_n && !ce_n,"WE without STORE drive");
            bus_checks=bus_checks+1;
        end
    end
    always @(posedge pc_clk) if(watch && QUAL_PHASE!=0) pc_start=$realtime;
    always @(negedge pc_clk) if(watch && QUAL_PHASE!=0 && pc_start>=0) begin
        check($realtime-pc_start>=31.999,"truncated PC pulse");
        pc_pulses=pc_pulses+1;
        pc_start=-1;
    end
    task check(input cond,input string reason);
        if(cond!==1'b1) $fatal(1,"profile=%0d width=%0d offset=%0d: %s",PROFILE,width,offset,reason);
    endtask
    always @(negedge ram_we_n) if(watch) begin
        check(local_good && run && !ce_n,"unexpected WE start");
        check(start_we<0,"overlapping WE");
        start_we=$realtime;
    end
    always @(posedge ram_we_n) if(watch && start_we>=0) begin
        check($realtime-start_we>=31.999,"truncated normal WE pulse");
        if(warning) completed=completed+1;
        start_we=-1;
    end
    always @(negedge run) if(watch && warning && stop_at<0) stop_at=$realtime;
    always @(negedge admit) if(watch && warning && gate_at<0) gate_at=$realtime;
    always @(posedge frame) if(watch && warning) begin
        gate_sample=admit;
        #0.001;
        if(pending===1'b1) begin
            raw_admissions=raw_admissions+1;
            raw_extra=raw_extra+1;
            if(gate_sample===1'b0) late_admissions=late_admissions+1;
        end
    end
    task boot;
        begin
            watch=0; warning=0; start_we=-1; pc_start=-1;
            clock_enable=1; manual_n=1; pg=0; local_good=0;
            #200;
            check(ce_n && ram_we_n && !fault && !run,"local emergency at boot");
            if(SPLIT_POR) check(!por_a && !por_b && ph==5'b00001 && !frame,"split reset seed");
            local_good=1;
            repeat(4) @(posedge frame);
            #1;
            check(!ce_n && !run && !pending && ram_we_n,"PWR_OK-low startup");
            pg=1;
            wait(run===1'b1);
            #1;
            check(!fault && !ce_n,"authorized startup");
            watch=1;
            @(posedge frame); #1;
            check(run && write_req && pending && ram_we_n,"steady STORE admission");
        end
    endtask
    function integer pulse(input integer n);
        case(n)
            0: pulse=1;
            1: pulse=5;
            2: pulse=20;
            3: pulse=80;
            4: pulse=160;
            default: pulse=1000;
        endcase
    endfunction
    initial begin
        no_latch=$test$plusargs("no_latch");
        no_guard=$test$plusargs("no_guard");
        check(PROFILE>=0 && PROFILE<=2,"invalid delay profile");
        check(!SPLIT_POR || (QUAL_PHASE==2 && PROFILE==2 && POR_A_NS>=1 && POR_A_NS<=10 && POR_B_NS>=1 && POR_B_NS<=10),"split POR fixture bounds");
        check(QUAL_PHASE>=0 && QUAL_PHASE<=2,"invalid qualifying phase");
        check(QUAL_PHASE==0 || (PROFILE>0 && !no_latch && !no_guard),"retimed comparison uses delayed positive profiles");
        check(PROFILE==0 || !(no_latch||no_guard),"mutation only uses ideal profile");
        #1;
        for(wi=(PROFILE==0?0:4);wi<6;wi=wi+1) begin
            width=pulse(wi);
            for(offset=0;offset<160;offset=offset+1) begin
                boot;
                @(negedge frame);
                #(offset+0.5);
                check((ram_we_n===1'b0)==(offset>=32 && offset<64),"wrong WE aperture");
                if(!ram_we_n) active=active+1;
                warning=1; warn_at=$realtime;
                stop_at=-1; gate_at=-1; raw_extra=0;
                pg=0;
                #(width); pg=1;
                #800;
                cases=cases+1;
                if(stop_at>=0) begin
                    stopped=stopped+1;
                    if(stop_at-warn_at>worst_drain) worst_drain=stop_at-warn_at;
                end
                if(!run && !pending && ram_we_n && store_oe_n && ram_oe_n)
                    retained_count=retained_count+1;
                if(raw_extra>0) extra_cases=extra_cases+1;
                if(raw_extra>max_extra) max_extra=raw_extra;
                if(!no_latch && !no_guard) begin
                    check(fault && !run && !pending && ram_we_n && store_oe_n && ram_oe_n,
                          "fault did not retain idle state");
                    check(!ce_n && !pc_clk,"warning must preserve CE and stop PC clock");
                    check(gate_at>=warn_at && gate_at-warn_at<=GUARD_BOUND,"guard closure deadline");
                    check(stop_at>=warn_at && stop_at-warn_at<=320+GUARD_BOUND,"drain deadline");
                    if(gate_at-warn_at>worst_guard) worst_guard=gate_at-warn_at;
                    // A request in flight before the guard settles can be
                    // sampled on ONE FRAME, not once the guard is stable.
                    check(raw_extra<=(QUAL_PHASE==0?(PROFILE==0?0:1):2),"too many admissions during guard propagation");
                end
            end
        end
        watch=0; warning=0;
        check(late_admissions==0,"admission after guard closed");
        if(no_latch) begin
            check(cases==960 && retained_count==0 && stopped<cases,"missing retention counterexample");
            $display("PASS negative NO_LATCH cases=%0d stopped=%0d retained=%0d raw_admissions=%0d",
                     cases,stopped,retained_count,raw_admissions);
        end else if(no_guard) begin
            check(cases==960 && retained_count==cases && raw_admissions>0,"missing admission counterexample");
            $display("PASS negative NO_GUARD cases=%0d retained=%0d raw_admissions=%0d",
                     cases,retained_count,raw_admissions);
        end else begin
            check(cases==(PROFILE==0?960:320) && retained_count==cases,"coverage/retention");
            check(active==(PROFILE==0?192:64),"active WE coverage");
            if(PROFILE==0) begin
                check(completed==576 && raw_admissions==0 && worst_drain==319.5,"ideal reference mismatch");
            end else begin
                check(extra_cases>0,"delayed boundary not exercised");
            end
            $display("PASS ATX_RTL profile=%0d cases=%0d active=%0d retained=%0d completed=%0d raw_admissions=%0d extra_cases=%0d max_extra=%0d late_admissions=%0d worst_guard_ns=%0.3f worst_drain_ns=%0.3f",
                     PROFILE,cases,active,retained_count,completed,raw_admissions,extra_cases,max_extra,late_admissions,worst_guard,worst_drain);

            if(QUAL_PHASE!=0) begin
                check(pc_pulses>0 && bus_checks>0,"missing PC/bus monitor coverage");
                // Independent edge arithmetic predictions (fixed delay only).
                if(QUAL_PHASE==1 && PROFILE==1)
                    check(raw_admissions==312 && worst_drain==475.5 && completed==504,"PH1 intermediate reference");
                if(QUAL_PHASE==2 && PROFILE==1)
                    check(raw_admissions==248 && worst_drain==443.5 && completed==440,"PH2 intermediate reference");
                if(QUAL_PHASE==1 && PROFILE==2)
                    check(raw_admissions==382 && worst_drain==510.5 && completed==574,"PH1 larger-delay reference");
                if(QUAL_PHASE==2 && PROFILE==2)
                    check(raw_admissions==318 && worst_drain==478.5 && completed==510,"PH2 larger-delay reference");
                $display("PASS ATX_RETIMED phase=%0d profile=%0d PC_pulses=%0d bus_checks=%0d",QUAL_PHASE,PROFILE,pc_pulses,bus_checks);
            end

            // Preserve manual reset without clearing fault or deselecting SRAM.
            boot; watch=0;
            manual_n=0; #800;
            check(!run && !ce_n && ram_we_n && !fault,"nominal manual reset");
            manual_n=1; #800; check(run,"manual restart");
            pg=0; #200; pg=1; #800;
            check(fault && !run,"long warning retained");
            manual_n=0; #400; manual_n=1; #800;
            check(fault && !run && ram_we_n,"manual reset must not erase power fault");
            // Startup with PWR_OK low again must remain inhibited.
            boot; watch=0;

            // Independent local fault while PWR_OK remains high and clock stops.
            @(negedge ram_we_n); #1;
            clock_enable=0;
            check(pg && !ram_we_n && run,"local failure witness");
            local_good=0;
            if(SPLIT_POR) begin
                #0.001;
                check(ce_n && !por,"CE independent of delayed POR branches");
                #(POR_B_NS+0.001);
                check(ce_n && ram_we_n && !run && !pending,"split emergency after branch delay");
                emergency_checks=emergency_checks+1;
            end
            #200;
            check(ce_n && ram_we_n && !run && !pending,"local fault emergency");
            boot; watch=0;
            @(negedge ram_we_n); #1; clock_enable=0;
            pg=0; #200; pg=1; #400;
            check(fault && run && !ram_we_n,"stopped clock cannot drain");
            local_good=0; #200;
            check(ce_n && ram_we_n && !run,"emergency independent of stopped clock");
            if(PROFILE==2) begin
                boot; watch=0;
                #1; pg=0; #1; pg=1; #800;
                check(!fault && run,"inertial short-pulse counterexample");
                $display("PASS negative: illustrative 40ns inertial input can miss 1ns warning");
            end
            if(SPLIT_POR) begin
                check(ring_checks>0 && emergency_checks==1,"split POR coverage");
                // A separate boot with PWR_OK already high. No manual
                // authorization is lost if the local supervisor releases later.
                watch=0; warning=0; clock_enable=1; manual_n=1;
                local_good=0; pg=1; #200;
                check(ce_n && !run && !fault,"PG-high reset hold");
                local_good=1;
                #800;
                check(run && !ce_n && !fault && qualified_permit,"PG-high authorized start");
                $display("PASS ATX_SPLIT_POR A=%0d B=%0d ring_checks=%0d emergency_checks=%0d",POR_A_NS,POR_B_NS,ring_checks,emergency_checks);
            end
            $display("PASS startup/manual reset/retained return/local emergency/stopped clock profile=%0d",PROFILE);
        end
        $display("BLOCKED electrical pulse capture, coincident edges, metastability, actual address/DQ, source reserve and physical timing");
        $finish;
    end
    initial begin
        #15000000;
        $fatal(1,"ATX retained RTL timeout");
    end
endmodule
