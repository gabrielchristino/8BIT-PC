"""Generate test-only ROMs, never overwrite production binaries."""
from pathlib import Path
import random
rng=random.Random(0x15A1)
op=bytearray([0xff])*131072
imm=bytearray([0xff])*131072
p=0
def emit(code,value=0):
    global p
    op[p]=code
    imm[p]=value
    p+=1
emit(8,0)
emit(0,0)
emit(4,0)
emit(16,0)
emit(12,0)
# Conditional jumps in page zero: exercise both sign states.
emit(4,0x7f)
emit(28,p+2) # not taken
emit(8,0x55)
emit(4,0x80)
emit(28,p+2) # taken
emit(8,0xee) # must be skipped
emit(8,0xaa)
for address in [0,1,255,256,16383,32767,32768,65535]+[rng.randrange(65536) for _ in range(128)]:
    emit(16,address>>8)
    emit(12,address&255)
    emit(20,rng.randrange(256))
    emit(20,rng.randrange(256))
    emit(6) # SRAM -> ACC, forwarding after store
    emit(10) # SRAM -> OUT
    emit(22) # prohibited SRAM -> SRAM
    emit(20,rng.randrange(256))
    emit(2) # SRAM -> OPB
    emit(9) # ADD -> OUT
    emit(41) # NAND -> OUT
# Repeat a self-contained program using a page-zero jump.
emit(16,0)
emit(24,0)
for name,data in (("rom_op",op),("rom_imm",imm)):
    Path("reports/"+name+".hex").write_text("".join(f"{b:02x}\n" for b in data))
    Path("reports/"+name+".bin").write_bytes(data)
print("Stress ROM instructions:",p)
