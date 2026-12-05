"""Raster10 with existing U221 NAND gates and a U105 HCT14 inverter.
Logical/timing fixture only, not netlist or physical qualification.
Preserve U221C/D keyboard/VSYNC mux. LUT bit2 is now active-low V_LOAD.
TI SCAS523F p6 ACT00 max9.5ns, rounded to10; SCLS225G p6 HCT14
max40ns at4.5V/50pF. Explicit 2ns routes, not measured PCB delays.
"""
from itertools import product
from pathlib import Path
import subprocess
from test_vga_flash_candidate import image
from test_raster10_reset import fixture as reset_fixture, once

R=Path("reports")

def fixture():
    src=reset_fixture().read_text()
    src=once(src,"parameter integer RELPH=0, RD=0, FQ=0, RB=0, RR=0;",
        "parameter integer RELPH=0, RD=0, FQ=0, RB=0, RR=0, ND=10, ID=40;")
    src=once(src,'$readmemh("reports/raster10.hex",lut);',
        '$readmemh("reports/raster10-reuse.hex",lut);')
    src=once(src,"not #(INV) i0(h_load_n,q[0]),i1(v_load_n,q[2]),i2(hs,q[5]),i3(vs,q[6]);",
        """nand #(ND+ROUTE) u221a(h_load_n,q[0],q[0]);
 assign v_load_n=q[2];
 nand #(ND+ROUTE) u221b(vs,q[6],q[6]);
 not #(ID+ROUTE) u105f(hs,q[5]);
 reg key=0,mode=0;
 wire mode_n,sync_term_n,key_term_n,key_mux7;
 not #(ID+ROUTE) u105c(mode_n,mode);
 nand #(ND+ROUTE) u16d(sync_term_n,mode,vs);
 nand #(ND+ROUTE) u221c(key_term_n,key,mode_n);
 wire bad_mux=$test$plusargs("bad_mux");
 nand #(ND+ROUTE) u221d(key_mux7,key_term_n,bad_mux ? key_term_n : sync_term_n);
 reg [7:0] mux_seen=0;""")
    src=src.replace("Q273+INV+ROUTE+5.3+RESERVE","Q273+ROUTE+ND+ROUTE+5.3+RESERVE")
    src=once(src,"@(posedge sc);#25;",
        """key=i[1];mode=i[0];
       @(posedge sc);#58;""")
    src=once(src,"if(q[7]) colors[color]=1;",
        """if(key_mux7!==(mode ? vs : key))
         $fatal(1,"raster10 reuse mux mismatch");
       mux_seen[{mode,key,vs}]=1;
       if(q[7]) colors[color]=1;""")
    src=once(src,"   #1;\n   begin : reset_sweep",
        """   #1;reset_at(0);exercise(208950);
   if(mux_seen!==8'hff) $fatal(1,"raster10 reuse mux coverage");
   begin : reset_sweep""")
    src=once(src,"resets!=16 || checks!=6400","resets!=17 || checks!=215350")
    out=R/"raster10-reuse-generated.v"
    out.write_text(src)
    return out

def run(tb,h,v,s,nd,idelay,reason=None,plus=None,bad_rom=False):
    original=image()
    data=original if bad_rom else bytes(b^4 for b in original)
    (R/"raster10-reuse.hex").write_text("".join(f"{b:02x}\n" for b in data))
    params=dict(HD=h,VD=v,SD=s,ACCESS=55,RELPH=0,RD=10,FQ=13,RB=10,RR=2,ND=nd,ID=idelay)
    tag="-".join(map(str,params.values()))+("-negative" if reason else "")
    if bad_rom: tag+="-rom"
    if plus: tag+="-mux"
    exe=R/"raster10-reuse.vvp"
    subprocess.run(["iverilog","-g2012","-s","tb_raster10_timed",
        *[f"-Ptb_raster10_timed.{k}={val}" for k,val in params.items()],
        "-o",str(exe),"simulation/act74.v","simulation/act_datapath.v",
        "simulation/phase_ring.v",str(tb)],check=True)
    log=R/f"raster10-reuse-{tag}.txt"
    with log.open("w") as out:
        result=subprocess.run(["vvp",str(exe),*([plus] if plus else [])],
                              stdout=out,stderr=subprocess.STDOUT,timeout=180)
    content=log.read_text()
    print(content,end="",flush=True)
    if reason:
        assert result.returncode==1 and reason in content,(tag,result.returncode,content)
    else:
        assert result.returncode==0 and "checks=215350 resets=17" in content,(tag,result.returncode)
    print("RASTER10_REUSE", "NEGATIVE DETECTED" if reason else "PASS",tag,flush=True)

def main():
    R.mkdir(exist_ok=True)
    tb=fixture()
    # With worst-case sampled skew, H feedback has 54ns total window.
    # Observer at +58ns is before earliest changed count output +69ns.
    # Not a CPU aperture: integration with real MAR_H7/KSEL remains open.
    assert 54-(12.3+2+10+2+5.3+1)>0
    assert 12.3+2+40+2<58<54+15
    for h,v,s in product((0,10),repeat=3):
        run(tb,h,v,s,10,40)
    run(tb,0,0,0,0,0)
    run(tb,0,0,0,10,40,"raster10 count mismatch",bad_rom=True)
    run(tb,0,0,0,10,40,"raster10 reuse mux mismatch",plus="+bad_mux")
    run(tb,0,0,0,10,50,"raster10 sync/color mismatch")
    print("PASS RASTER10_REUSE: 9 profiles, 1938150 positions, 153 resets, 3 negatives")
if __name__=="__main__":
    main()
