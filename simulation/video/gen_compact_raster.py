"""Emit the 17-address-bit raster Flash image and screen phase margins."""
from pathlib import Path
from test_vga_compact_offset import compact_image
from test_vga_scan_budget import PHASE_SKEW_NS, COUNTER_Q_NS, REGISTER_SETUP_NS, DATA_ROUTE_NS, REGISTER_Q_NS
from hashlib import sha256

out=Path("reports")
out.mkdir(exist_ok=True)
rom=compact_image()
(out/"compact-raster.bin").write_bytes(rom)
(out/"compact-raster.hex").write_text("".join(f"{x:02x}\n" for x in rom))
assert len(rom)==131072 and set(rom)<=set(range(8))
print("Raster Flash SHA256",sha256(rom).hexdigest())
setup=128-PHASE_SKEW_NS-COUNTER_Q_NS-70-DATA_ROUTE_NS-REGISTER_SETUP_NS
assert setup==14.5
# Output transition at the receiving DAC: this is not a closed timing budget.
# Allow 20ns relative phase skew, 13ns output FF, 10ns AND, 5ns route.
late=128+PHASE_SKEW_NS+REGISTER_Q_NS+10+DATA_ROUTE_NS
print(f"Conditional Flash setup {setup:.1f} ns; latest blanking select {late:.1f} ns vs next 160ns boundary")
assert late>160
print("OPEN: output phase alignment and DAC settling; no fabrication approval")
