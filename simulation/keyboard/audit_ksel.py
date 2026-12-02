"""Audit committed and generated opcode images, active 64KiB only."""
from pathlib import Path
from collections import Counter
from build_roms import build_program
for name,data in (("committed",Path("rom_op.bin").read_bytes()),("generated",build_program()[0])):
    assert len(data)==131072
    hits=[i for i,b in enumerate(data[:65536]) if b&63==32]
    print(name,"KSEL alias addresses:",len(hits),hits[:32])
    assert not hits, "existing image uses proposed KSEL alias"
