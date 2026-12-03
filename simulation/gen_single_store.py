"""Generate isolated single STORE register models; baseline never modified."""
from pathlib import Path

out=Path("reports/single-store")
out.mkdir(parents=True,exist_ok=True)
for name in ("cpu_core","cpu_core_reset","keyboard/cpu_core_ksel_candidate"):
    src=Path("simulation",name+".v").read_text()
    old="act574 u42(ph[4],1'b0,bus_data,store_next);\n act574 u43(frame_clk,1'b0,store_next,store);"
    assert src.count(old)==1,name
    new=src.replace(old,"act574 u42(ph[4],1'b0,bus_data,store);")
    (out/(Path(name).name+".v")).write_text(new)
print("PASS generated 3 isolated RTL variants; only STORE register connection changed")
