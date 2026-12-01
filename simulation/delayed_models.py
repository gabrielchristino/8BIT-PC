"""Generate delayed variants of existing functional models, leaving originals intact.
Illustrative fixed delays, not datasheet corner models.
"""
from pathlib import Path
import argparse
p=argparse.ArgumentParser()
p.add_argument('--flash',type=int,default=35)
a=p.parse_args()
out=Path("reports/delayed")
out.mkdir(parents=True,exist_ok=True)
for name in ("act74","act_datapath","logic_buffers","flash_read","sram_async"):
    s=Path("simulation/"+name+".v").read_text()
    if name=="act74":
        s=s.replace("q<=", "q<= #3 ")
    elif name=="act_datapath":
        s=s.replace("assign y=", "assign #4 y=").replace("state<=", "state<= #4 ").replace("q<=", "q<= #4 ").replace("assign rco=", "assign #3 rco=").replace("assign y_n=", "assign #4 y_n=")
    elif name=="logic_buffers":
        s=s.replace("assign ", "assign #3 ")
    elif name=="flash_read":
        s=s.replace("assign dq=", f"assign #{a.flash} dq=")
    elif name=="sram_async":
        s=s.replace("assign dq =", "assign #(5,5,5) dq =")
    (out/(name+".v")).write_text("`timescale 1ns/1ps\n"+s)
print("Generated illustrative delayed component models")
