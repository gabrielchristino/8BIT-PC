"""Generate direct tri-state STORE candidates, preserving single STORE reference."""
from pathlib import Path
import runpy
runpy.run_path("simulation/gen_single_store.py")
out=Path("reports/direct-store")
out.mkdir(parents=True,exist_ok=True)
for p in Path("reports/single-store").glob("cpu_core*.v"):
    src=p.read_text()
    old="act574 u42(ph[4],1'b0,bus_data,store);"
    buf="act244 u41(store,{2{store_oe_n}},dq);"
    assert src.count(old)==src.count(buf)==1,p
    # Separate driver from resolved DQ for overlap instrumentation.
    src=src.replace(old,"act574_direct u42(ph[4],store_oe_n,bus_data,store);")
    src=src.replace(buf,"assign dq=store;")
    (out/p.name).write_text(src)
# Baseline monitors dut.store (now independent tri-state driver).
tb=Path("simulation/tb_asymmetric.v").read_text()
assert tb.count("dut.u41.y")==1
(out/"tb_asymmetric.v").write_text(tb.replace("dut.u41.y","dut.store"))
print("PASS isolated direct STORE RTL and independent driver monitor")
