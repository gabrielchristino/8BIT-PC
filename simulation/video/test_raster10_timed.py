"""Phase-relocated ten-package raster: conditional timing, not signoff.

The existing functional 256KiB Flash image is unchanged. The new experiment
uses ACT161 RTL, a registered Flash word, split H/V clock events and two-stage
local reset. No new board or production firmware. Test only 55ns speed grade
with reduced branch skew; keep explicit rejection of 70ns and 21ns skew.
"""
from itertools import product
from pathlib import Path
import subprocess
from test_vga_flash_candidate import image

R=Path("reports")
def budget(access, skew, route=2):
    # Count PH4 -> next PH2 = 96ns, PH2 -> PH4 = 64ns.
    # Reserve 1ns, ACT273 setup/hold 2ns; min propagation zero.
    return (96-skew-15-access-route-2-1,
            64-skew-12.3-9-route-5.3-1,
            64-skew-2-1)

def run(h,v,s,access,reason=None,plus=None):
    exe=R/"raster10.vvp"
    tag=f"{h}-{v}-{s}-{access}"+("-negative" if reason else "")
    subprocess.run(["iverilog","-g2012","-s","tb_raster10_timed",
        *[f"-Ptb_raster10_timed.{k}={n}" for k,n in
          (("HD",h),("VD",v),("SD",s),("ACCESS",access))],
        "-o",str(exe),"simulation/act74.v","simulation/act_datapath.v",
        "simulation/phase_ring.v","simulation/video/tb_raster10_timed.v"],check=True)
    with (R/f"raster10-{tag}.txt").open("w") as f:
        result=subprocess.run(["vvp",str(exe),*([plus] if plus else [])],
                              stdout=f,stderr=subprocess.STDOUT,timeout=180)
    log=(R/f"raster10-{tag}.txt").read_text()
    print(log,end="",flush=True)
    if reason:
        assert result.returncode==1 and reason in log,(tag,result.returncode,log)
    else:
        assert result.returncode==0 and "PASS RASTER10" in log,(tag,result.returncode)
    print("RASTER10", "NEGATIVE DETECTED" if reason else "PASS",tag,flush=True)

def main():
    R.mkdir(exist_ok=True)
    print("RASTER10 budgets (decode, feedback, register hold), ns")
    for access,skew in product((55,70),(0,10,21)):
        print(access,skew,budget(access,skew))
    assert min(budget(55,10))>=5
    assert budget(55,21)[0]<=0 and budget(70,10)[0]<0
    data=image()
    assert len(data)==262144
    (R/"raster10.hex").write_text("".join(f"{b:02x}\n" for b in data))
    for h,v,s in product((0,10),repeat=3):
        run(h,v,s,55)
    run(21,21,0,55,"raster10 decode setup")
    run(10,10,0,70,"raster10 decode setup")
    run(0,0,0,55,"raster10 count mismatch","+bad_carry")
    print("PASS RASTER10: eight conditional profiles, three required negatives; physical timing BLOCKED")

if __name__=="__main__":
    main()
