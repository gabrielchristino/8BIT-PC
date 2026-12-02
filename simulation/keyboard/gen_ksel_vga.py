"""Patch only idle slots of the original VGA routines; preserve all OUT events."""
from pathlib import Path
from build_roms import build_program
op,imm=build_program()
for name,data in (("ref_op",op),("ref_imm",imm)):
    Path("reports/"+name+".hex").write_text("".join(f"{b:02x}\n" for b in data))
pages=sorted({imm[(chunk<<8)+4] for chunk in range(175)})
for page in pages:
    base=page<<8
    used=set()
    def put(c,opcode,value=0):
        a=base+c-6
        assert 6<=c<596 and op[a]==0 and c not in used
        used.add(c)
        op[a],imm[a]=opcode,value
    def slot(start):
        return next(c for c in range(start,596) if op[base+c-6]==0 and c not in used)
    clear_mh=slot(6);put(clear_mh,16,0)
    cursor=clear_mh+1
    for row in range(8):
        off=slot(cursor);put(off,32)
        sel=slot(off+3);put(sel,32,1<<row)
        assert sel-off>=3
        addr=slot(sel+1);put(addr,12,128+row)
        read=slot(max(addr+1,sel+55));put(read,7)
        assert read-sel>=55
        store=slot(read+1);put(store,21)
        cursor=store+1
    off=slot(cursor);put(off,32)
    restore=slot(off+1);put(restore,12,0)
    print("routine",hex(page),"keyboard slots",len(used),"last",restore)
for name,data in (("rom_op",op),("rom_imm",imm)):
    Path("reports/"+name+".hex").write_text("".join(f"{b:02x}\n" for b in data))
