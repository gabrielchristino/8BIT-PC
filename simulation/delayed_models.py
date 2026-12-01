"""Generate delayed variants of existing functional models, leaving originals intact.
Illustrative fixed delays, not datasheet corner models.
"""
from pathlib import Path
import argparse
p=argparse.ArgumentParser()
p.add_argument('--flash',type=int,default=35)
for name,default in (("ff",3),("mux",4),("reg",4),("counter",4),("decoder",4),("gate",3),("sram",5)):
    p.add_argument("--"+name,type=int,default=default)
for name in ("buffer_on","buffer_off","sram_on","sram_off"):
    p.add_argument("--"+name.replace("_","-"),type=int)
a=p.parse_args()
bon=a.gate if a.buffer_on is None else a.buffer_on
boff=a.gate if a.buffer_off is None else a.buffer_off
son=a.sram if a.sram_on is None else a.sram_on
soff=a.sram if a.sram_off is None else a.sram_off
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
        s=s.replace(f"assign #{a.gate} y[", f"assign #({bon},{bon},{boff}) y[")
    elif name=="flash_read":
        s=s.replace("assign dq=", f"assign #{a.flash} dq=")
    elif name=="sram_async":
        s=s.replace("assign dq =", f"wire [7:0] drive; assign dq = drive; assign #({son},{son},{soff}) drive =")
    (out/(name+".v")).write_text("`timescale 1ns/1ps\n"+s)
print("Generated illustrative delayed component models")
