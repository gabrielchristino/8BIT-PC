"""Native pre-receiver VSYNC/KSEL on registered raster10 split blanking.

Separate generated fixture; previous raster and CPU OUT tests stay intact.
Event-delay screen only, not a netlist or analog timing qualification.
"""
from pathlib import Path
import sys
from test_raster10_split_cpu import fixture as split_fixture, once
from test_vga_flash_candidate import image
from simulation.video.test_sixmux_coexist import R,W,V,execute,compile_run

def fixture():
    src=split_fixture().read_text()
    start=src.index(" wire [15:0] pc;")
    end=src.index(" wire hc,vc,sc,",start)
    src=src[:start]+""" reg run=1;
 reg [7:0] keys=0;
 wire [15:0] pc;
 wire [7:0] out_data,acc,opb,ml,mh,dq,ksel;
 wire pending,store_n,oe_n,we_n;
 wire vs;
 cpu_core_sync_candidate #(.PHASED_INPUT(1),.TAGGED_KSEL(1),
 .MUX_DELAY(ND+ROUTE),.MODE_DELAY(ID+ROUTE))
 cpu(clk,run,por,vs,keys,pc,out_data,acc,opb,ml,mh,ph,frame,dq,pending,store_n,oe_n,we_n,ksel);
"""+src[end:]
    src=once(src,"wire h_load_n,v_load_n,hs,vs;","wire h_load_n,v_load_n,hs;")
    start=src.index(" reg key=0,mode=0;")
    end=src.index(" wire bad_carry=",start)
    src=src[:start]+src[end:]
    # Keep the split fixture's actual OUT, delay paths and both raster
    # observers. The native ROM has no defined OUT until its first OUT.
    src=src[:src.index(" task exercise;")]+"""
 localparam integer FRAME=199*525, VS_BEGIN=490*199, INPUT_LATENCY=2;
 integer position=-1, markers=0, fresh=0, out_count=0, k;
 reg ready=0,seen_early=0,seen_late=0;
 reg [7:0] expected_out;
 always @(posedge cpu.dst_clk[2]) if(ready && run) begin
   expected_out=keys;
   out_count=out_count+1;
 end
 always @(posedge sc) if(local_n && ready) begin
   position=(position+1)%FRAME;
   x=position%199;y=position/199;
   #44;
   if(vis_a!==(x<159&&y<480) || vis_b!==(x<159&&y<480))
     $fatal(1,"native split blanking mismatch");
   if(!(x<159&&y<480) && rgb!==8'b0)
     $fatal(1,"native blank RGB mismatch");
   if(out_count>0) begin
     if(out_data!==expected_out || color!==expected_out)
       $fatal(1,"native OUT mismatch");
     if(rgb!==((x<159&&y<480)?expected_out:8'b0))
       $fatal(1,"native split RGB mismatch");
   end
   #14;
   if(h!==x || v!==y) $fatal(1,"native independent raster count mismatch");
   if(hs!==!(x>=163&&x<187)||vs!==!(y>=490&&y<492)||q[7]!==(x<159&&y<480))
     $fatal(1,"native independent raster sync mismatch");
   checks=checks+1;
 end
 // CPU observations retain the native boot fixture's PH3/PH4 timing.
 // Position is advanced at the independent raster sample, not by CPU PC.
 always @(posedge ph[3]) begin
   #16;
   if(ready && run) begin
     if(ksel!==8'b0 && ksel!==8'h04) $fatal(1,"native KSEL not one-hot");
     if(mh[7]===1'b1 && ksel!==8'b0) $fatal(1,"native sync altered KSEL");
     if(pc===16'h0100) begin
       if(position!=VS_BEGIN+402+INPUT_LATENCY)
         $fatal(1,"native sync marker mismatch got=%0d",position);
       if(mh!==8'h01 || fresh!=markers+1) $fatal(1,"native marker ABI mismatch");
       markers=markers+1;
     end
     if(pc===16'h0105 && ksel!==8'h04) $fatal(1,"native tagged KSEL mismatch");
   end
 end
 always @(posedge ph[4]) begin
   #1;
   if(ready && run && pc===16'h8006 && acc[7]===1'b0) begin
     if(position==VS_BEGIN+INPUT_LATENCY) seen_early=1;
     else if(position==VS_BEGIN+INPUT_LATENCY+1) seen_late=1;
     else $fatal(1,"native fresh VSYNC mismatch position=%0d",position);
     fresh=fresh+1;
   end
 end
 always @(negedge we_n) if(ready) $fatal(1,"native unexpected SRAM WE");
 task boot(input integer start,input [7:0] key_byte);
   integer n,prior;
   begin
     run=0;keys=key_byte;prior=markers;
     wait(position==start-1);
     @(posedge frame);#1;run=1;
     wait(pc===16'h0106);#1;
     if(markers!=prior+1 || acc!==key_byte || out_data!==key_byte || ksel!==8'b0)
       $fatal(1,"native keyboard mode restore mismatch acc=%h out=%h",acc,out_data);
     for(n=0;n<32768;n=n+1)
       if(cpu.u40.mem[n]!==8'ha5) $fatal(1,"native SRAM guard mismatch %0d",n);
     run=0;
   end
 endtask
 initial begin
   #1;run=0;reset_at(0);
   for(k=0;k<32768;k=k+1) cpu.u40.mem[k]=8'ha5;
   ready=1;
   boot(VS_BEGIN-20,8'ha5);
   boot(VS_BEGIN-19,8'h5a);
   // Keep checking for a full frame while CPU remains reset, including
   // active RGB with the retained last OUT and all sync transitions.
   repeat(FRAME) @(posedge sc);
   #59;
   if(!seen_early || !seen_late || markers!=2 || fresh!=2 || out_count!=2 ||
      checks<3*FRAME || resets!=1 || run!==0)
     $fatal(1,"native coverage mismatch checks=%0d markers=%0d fresh=%0d OUT=%0d",checks,markers,fresh,out_count);
   $display("PASS RASTER10_NATIVE_SYNC both residues, latency=2, markers=2, KSEL, 8-bit IN/OUT, SRAM, independent positions=%0d",checks);
   $finish;
 end
 initial #120000000 $fatal(1,"native sync timeout");
endmodule
"""
    out=W/"raster10-native-sync.v"
    out.write_text(src)
    return out

def generate(no_padding=False):
    execute([sys.executable,str(V/"gen_vga_sync_boot.py"),"--pre-receiver",
             *(["--no-padding"] if no_padding else [])])
    # Distinguish actual HCT14 mode path from the three ACT00 NAND paths.
    # Modify only the generated isolated core.
    core=R/"cpu_core_sync_candidate.v"
    src=once(core.read_text(),"MUX_DELAY=0)","MUX_DELAY=0, MODE_DELAY=0)")
    src=once(src,"not #(MUX_DELAY) mode_inv","not #(MODE_DELAY) mode_inv")
    core.write_text(src)
    return core

def main():
    R.mkdir(exist_ok=True)
    execute([sys.executable,"simulation/gen_direct_store.py"])
    (R/"raster10-reuse.hex").write_text("".join(f"{b^4:02x}\n" for b in image()))
    tb=fixture()
    core=generate()
    profiles=(
      ("zero",0,15,0,0,0,0,0,0),
      ("min",0,15,0,10,10,1,1,1),
      ("max",0,15,10,0,10,10,10.5,10),
      ("max",2,17,0,0,10,10,10.5,10),
      ("max",0,15,10,10,0,1,10.5,10),
      ("max",0,15,10,10,0,10,1,10),
    )
    def run(profile,tag,plus=(),fault=False,reason=None):
        corner,extra,delay,h,v,s,a,b,g=profile
        params=(f"HD={h}",f"VD={v}",f"SD={s}","ACCESS=55",
                "RELPH=0","RD=10","FQ=13","RB=10","RR=2",
                "ND=10","ID=40",f"BA={a}",f"BB={b}",f"BG={g}")
        compile_run("tb_raster10_timed",70,corner,extra,delay,core,tb,[],
                    params,list(plus),f"raster10-native-{tag}",fault=fault,reason=reason)
        if not reason:
            assert "PASS RASTER10_NATIVE_SYNC" in (R/f"sixmux-coexist-raster10-native-{tag}.txt").read_text()
    for i,profile in enumerate(profiles):
        run(profile,str(i))
    run(profiles[2],"bad-in0",fault=True,reason="native OUT mismatch")
    run(profiles[2],"bad-split",("+bad_split",),reason="native split blanking mismatch")
    core=generate(no_padding=True)
    run(profiles[2],"no-padding",reason="native sync marker mismatch")
    print("PASS RASTER10_NATIVE_SYNC: six profiles and three required negatives; physical timing BLOCKED")

if __name__=="__main__":
    main()
