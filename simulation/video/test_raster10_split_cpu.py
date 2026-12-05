"""Split RGB blanking with actual six-mux CPU OUT and raster10 reuse.

U48D ACT08 and U49C ACT11 buffer the two groups of four ACT08
blanking gates; U221A/B NANDs use one signal input and one fixed high.
TI SCAS535E p5 (ACT08 1..10ns), SCAS531E p6 (ACT11 1..10.5ns),
5V +/-0.5V, reference load 50pF. Route 2ns per modeled path.
CPU outside muxes is functional, output delay explicit. RGB_SEL logic
only: no analog TMUX/receiver aperture, no native keyboard integration.
"""
from pathlib import Path
import sys
from test_raster10_reuse import fixture as reuse_fixture, once
from test_vga_flash_candidate import image
from simulation.video.test_sixmux_coexist import R,W,V,execute,compile_run

def fixture():
    src=reuse_fixture().read_text()
    src=once(src,"parameter integer RELPH=0, RD=0, FQ=0, RB=0, RR=0, ND=10, ID=40;",
        """parameter integer RELPH=0, RD=0, FQ=0, RB=0, RR=0, ND=10, ID=40;
 parameter realtime BA=10, BB=10.5, BG=10;""")
    src=once(src," phase_ring ring(clk,por,ph,frame);",
        """ wire [15:0] pc;
 wire [7:0] out_data,acc,opb,ml,mh,dq,ksel;
 wire pending,store_n,oe_n,we_n;
 cpu_core_ksel_candidate #(.PHASED_INPUT(1),.TAGGED_KSEL(1))
 cpu(clk,por,8'b0,pc,out_data,acc,opb,ml,mh,ph,frame,dq,pending,store_n,oe_n,we_n,ksel);
 reg [7:0] expected;
 integer out_count=0;
 always @(posedge cpu.dst_clk[2]) if(por) begin
   expected=pc[7:0];
   out_count=out_count+1;
 end""")
    src=once(src,"u221a(h_load_n,q[0],q[0]);","u221a(h_load_n,q[0],1'b1);")
    src=once(src,"u221b(vs,q[6],q[6]);","u221b(vs,q[6],1'b1);")
    src=once(src," reg [7:0] color=0;\n wire [7:0] rgb=color & {8{q[7]}};",
        """ wire [7:0] color;
 assign #15 color=out_data;
 wire vis_a,vis_b_raw,vis_b;
 wire bad_split=$test$plusargs("bad_split");
 and #(BA+ROUTE) u48d(vis_a,q[7],1'b1);
 and #(BB+ROUTE) u49c(vis_b_raw,q[7],1'b1,1'b1);
 assign vis_b=(bad_split && local_n) ? 1'b1 : vis_b_raw;
 wire [7:0] rgb;
 assign #(BG+ROUTE) rgb[3:0]=color[3:0]&{4{vis_a}};
 assign #(BG+ROUTE) rgb[7:4]=color[7:4]&{4{vis_b}};""")
    src=once(src,"       color=(i+17*resets)^8'h9b;\n","")
    src=once(src,"       @(posedge sc);#58;",
        """       @(posedge sc);#44;
       x=i%199;y=(i/199)%525;
       if(out_data!==expected || color!==expected)
         $fatal(1,"raster10 actual CPU OUT oracle mismatch i=%0d",i);
       if(rgb!==((x<159&&y<480)?expected:8'b0))
         $fatal(1,"raster10 split RGB mismatch i=%0d got=%h expected=%h",i,rgb,expected);
       if(vis_a!==(x<159&&y<480) || vis_b!==(x<159&&y<480))
         $fatal(1,"raster10 split blanking mismatch");
       #14;""")
    src=once(src,"q[7]!==(x<159&&y<480) || rgb!==((x<159&&y<480)?color:8'b0))",
        "q[7]!==(x<159&&y<480))")
    src=once(src,"   if(resets!=17 || checks!=215350 || colors!=={256{1'b1}})",
        "   if(resets!=17 || checks!=215350 || out_count<215350 || colors!=={256{1'b1}})")
    src=once(src,'   $display("PASS RASTER10 H=', 
        '   $display("PASS SPLIT actual OUT captures=%0d 256 colors",out_count);\n   $display("PASS RASTER10 H=')
    out=W/"raster10-split-cpu.v"
    out.write_text(src)
    return out

def main():
    R.mkdir(exist_ok=True)
    execute([sys.executable,"simulation/gen_direct_store.py"])
    execute([sys.executable,str(V/"test_vga_cpu_out.py")],R/"raster10-split-cpu-rom.txt")
    (R/"raster10-reuse.hex").write_text("".join(f"{b^4:02x}\n" for b in image()))
    tb=fixture()
    core=R/"direct-store/cpu_core_ksel_candidate.v"
    # Two observers: RGB at +44ns < next raw CPU PH4 (>=54ns);
    # HS/VS and count at +58ns < earliest delayed count update (+69ns).
    # These are engineering sampling points, NOT analog receiver apertures.
    assert 12.3+2+10.5+2+10+2 < 44 < 54
    profiles=(
      ("zero",0,15,0,0,0,0,0,0),
      ("min",0,15,0,10,10,1,1,1),
      ("max",0,15,10,0,10,10,10.5,10),
      ("max",2,17,0,0,10,10,10.5,10),
      ("max",0,15,10,10,0,1,10.5,10),
      ("max",0,15,10,10,0,10,1,10),
    )
    def run(profile,tag,plus=(),reason=None):
        corner,extra,delay,h,v,s,a,b,g=profile
        params=(f"HD={h}",f"VD={v}",f"SD={s}","ACCESS=55",
                "RELPH=0","RD=10","FQ=13","RB=10","RR=2",
                "ND=10","ID=40",f"BA={a}",f"BB={b}",f"BG={g}")
        compile_run("tb_raster10_timed",70,corner,extra,delay,core,tb,[],
                    params,list(plus),f"raster10-split-{tag}",reason=reason)
        if not reason:
            log=R/f"sixmux-coexist-raster10-split-{tag}.txt"
            content=log.read_text()
            assert "PASS SPLIT actual OUT captures=" in content
            assert "checks=215350 resets=17" in content
    for i,profile in enumerate(profiles):
        run(profile,str(i))
    run(profiles[2],"bad-blank",("+bad_split",),reason="raster10 split RGB mismatch")
    # Late branch B can violate visibility before a nonzero RGB bit exposes it.
    run(("max",0,15,0,0,0,10,35,10),"late-blank",reason="raster10 split blanking mismatch")
    print("PASS RASTER10_SPLIT: six profiles, 1292100 positions, 102 resets, two negatives; RGB_SEL only")

if __name__=="__main__":
    main()
