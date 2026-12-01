"""Generate delayed variants of existing functional models, leaving originals intact.
Illustrative fixed delays, not datasheet corner models.
"""
from pathlib import Path
import argparse
p=argparse.ArgumentParser()
p.add_argument('--flash',type=int,default=35)
for name,default in (("ff",3),("mux",4),("reg",4),("counter",4),("decoder",4),("gate",3),("sram",5)):
    p.add_argument("--"+name,type=int,default=default)
a=p.parse_args()
out=Path("reports/delayed")
out.mkdir(parents=True,exist_ok=True)
for name in ("act74","act_datapath","logic_buffers","flash_read","sram_async"):
    s=Path("simulation/"+name+".v").read_text()
    if name=="act74":
        s=s.replace("q<=", f"q<= #{a.ff} ")
    elif name=="act_datapath":
        s=s.replace("assign y=", f"assign #{a.mux} y=").replace("state<=", f"state<= #{a.reg} ").replace("q<=", f"q<= #{a.counter} ").replace("assign rco=", f"assign #{a.gate} rco=").replace("assign y_n=", f"assign #{a.decoder} y_n=")
    elif name=="logic_buffers":
        s=s.replace("assign ", f"assign #{a.gate} ")
    elif name=="flash_read":
        s=s.replace("assign dq=", f"assign #{a.flash} dq=")
    elif name=="sram_async":
        s=s.replace("assign dq =", f"assign #({a.sram},{a.sram},{a.sram}) dq =")
    (out/(name+".v")).write_text("`timescale 1ns/1ps\n"+s)
print("Generated illustrative delayed component models")
