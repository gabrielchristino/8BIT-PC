"""Reset release screen for the ten-package raster; keep #167 intact.
Both existing ACT74 halves use PH0 instead of PH1, with a common buffered
release clock. Reset distribution is a shared delay proxy, not PCB signoff.
"""
from itertools import product
from pathlib import Path
import subprocess
from test_vga_flash_candidate import image

R=Path("reports")
V=Path("simulation/video")
def once(src,old,new):
    assert src.count(old)==1,old
    return src.replace(old,new)

def fixture():
    src=(V/"tb_raster10_timed.v").read_text()
    src=once(src,"parameter integer HD=0, VD=0, SD=0, ACCESS=55;",
        """parameter integer HD=0, VD=0, SD=0, ACCESS=55;
 parameter integer RELPH=0, RD=0, FQ=0, RB=0, RR=0;""")
    src=once(src," act74 rr1(ph[1],1'b1,1'b1,por,release1,);\n act74 rr2(ph[1],release1,1'b1,por,release2,);\n assign #13 local_n=release2;",
        """ wire release_clk, stage1_raw, stage2_raw;
 assign #(RD) release_clk=ph[RELPH];
 act74 rr1(release_clk,1'b1,1'b1,por,stage1_raw,);
 assign #(FQ) release1=stage1_raw;
 act74 rr2(release_clk,release1,1'b1,por,stage2_raw,);
 assign #(FQ) release2=stage2_raw;
 assign #(RB+RR) local_n=release2;
 realtime released_at=-10000;
 always @(posedge local_n) released_at=$realtime;
""")
    src=once(src," always @(posedge sc) if(local_n) begin\n",
        """ always @(posedge sc) if(local_n) begin
   if($realtime-released_at < 3) $fatal(1,"raster10 reset sample recovery guard");
""")
    for clock in ("hc","vc"):
        src=once(src,f" always @(posedge {clock}) if(local_n) begin\n",
            f""" always @(posedge {clock}) if(local_n) begin
   if($realtime-released_at < 6.3) $fatal(1,"raster10 reset counter recovery guard");
""")
    src=once(src,"   #1;reset_at(0);\n   exercise(208950);\n   if(colors!=={256{1'b1}}) $fatal(1,\"raster10 color coverage\");\n   reset_at(7);exercise(200);",
        """   #1;
   begin : reset_sweep
     integer n;
     for(n=0;n<16;n=n+1) begin
       // Vary release relative to master-clock edge. Each boot crosses
       // two line boundaries, and checks reset blanking before restart.
       reset_at(n*2);exercise(400);
     end
   end
   if(resets!=16 || checks!=6400 || colors!=={256{1'b1}})
     $fatal(1,"raster10 reset coverage");
""")
    # Short boot traces restart at the same raster position. Shift the
    # stimulus across boots so blanking cannot hide the same 40 colors.
    src=once(src,"color=i[7:0]^8'h9b;",
        "color=(i+17*resets)^8'h9b;")
    src=once(src,'$fatal(1,"raster10 reset coverage");',
        '$fatal(1,"raster10 reset coverage: resets=%0d checks=%0d colors=%0d",resets,checks,$countones(colors));')
    out=R/"raster10-reset-generated.v"
    out.write_text(src)
    return out

def run(tb,h,v,s,phase,rd,fq,rb,rr,reason=None):
    params=dict(HD=h,VD=v,SD=s,ACCESS=55,RELPH=phase,RD=rd,FQ=fq,RB=rb,RR=rr)
    tag="-".join(map(str,params.values()))+("-negative" if reason else "")
    exe=R/"raster10-reset.vvp"
    subprocess.run(["iverilog","-g2012","-s","tb_raster10_timed",
        *[f"-Ptb_raster10_timed.{k}={v}" for k,v in params.items()],
        "-o",str(exe),"simulation/act74.v","simulation/act_datapath.v",
        "simulation/phase_ring.v",str(tb)],check=True)
    log=R/f"raster10-reset-{tag}.txt"
    with log.open("w") as out:
        result=subprocess.run(["vvp",str(exe)],stdout=out,stderr=subprocess.STDOUT,timeout=180)
    content=log.read_text()
    print(content,end="",flush=True)
    if reason:
        assert result.returncode==1 and reason in content,(tag,result.returncode,content)
    else:
        assert result.returncode==0 and "checks=6400 resets=16" in content,(tag,result.returncode)
    print("RASTER10_RESET", "NEGATIVE DETECTED" if reason else "PASS",tag,flush=True)

def main():
    R.mkdir(exist_ok=True)
    (R/"raster10.hex").write_text("".join(f"{b:02x}\n" for b in image()))
    tb=fixture()
    # 32 matched corners for PH0; vary H/V/sample independently.
    for h,v,s in product((0,10),repeat=3):
        for rd,fq,rb,rr in ((0,0,0,0),(10,13,10,2),(0,13,10,2),(10,0,0,0)):
            run(tb,h,v,s,0,rd,fq,rb,rr)
    # PH1 late reset misses the first sample; near-edge release violates
    # the deliberately explicit 3ns engineering recovery guard.
    run(tb,0,0,0,1,10,13,10,2,"raster10 count before first sample")
    run(tb,0,0,0,1,10,13,6,2,"raster10 reset sample recovery guard")
    print("PASS RASTER10_RESET: 32 profiles, 512 resets, 204800 positions, 2 negatives")

if __name__=="__main__":
    main()
