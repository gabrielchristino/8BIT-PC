"""Use existing buffered STORE trace generator, add continuous WE monitor.

No production HDL or earlier test changed. STORE_DELAY=0 is the direct
reference (same-time NBA clock transport), 10/15ns the buffered variants.
"""
from pathlib import Path
import runpy
runpy.run_path("simulation/gen_buffered_store.py")
out=Path("reports/buffered-store")
tb=(out/"tb_cpu_core.v").read_text()
mark=" integer i,fd,wrfd;"
assert tb.count(mark)==1
tb=tb.replace(mark, """ sram_write_window_monitor write_window(run,1'b0,ram_oe_n,ram_we_n,
   {mar_h[6:0],mar_l},dq,dut.store,dut.u40.drive);
"""+mark)
mark='  $display("PASS integrated CPU cycles=%0d",i);$finish;'
assert tb.count(mark)==1
tb=tb.replace(mark, """  write_window.report();
  if(write_window.writes!=checked) $fatal(1,"WE monitor coverage mismatch");
"""+mark)
(out/"tb_write_window.v").write_text(tb)
print("PASS generated continuous WE monitor integration")
