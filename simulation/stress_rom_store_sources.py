"""Extend the stress ROM with all legal STORE sources.

Keep the existing addresses, instruction count, branch/loop structure
and independent architectural oracle. IN is the existing constant 0 input.
"""
from pathlib import Path
import runpy
runpy.run_path("simulation/stress_rom.py")
path=Path("reports/rom_op.bin")
op=bytearray(path.read_bytes())
imm_path=Path("reports/rom_imm.bin")
imm=imm_path.read_bytes()
# Existing generated program ends with MAR_H=0, JMP 0.
# Do not scan the FF-filled unused Flash region.
end=next(i for i in range(1,len(op)) if op[i]==24 and imm[i]==0)+1
stores=[i for i in range(end) if op[i]==20]
assert len(stores)==136*3, len(stores)
for n,i in enumerate(stores):
    op[i]=(20,21,53,23)[n%4]
path.write_bytes(op)
Path("reports/rom_op.hex").write_text("".join(f"{v:02x}\n" for v in op))
print("PASS extended stress STORE sources", {code:sum(op[i]==code for i in stores) for code in (20,21,53,23)})
