"""Isolated 199-cycle candidate using the existing event scheduler.

No changes to the legacy 200-cycle ROMs or native scheduler defaults.
Legacy color/sync encodings preserved for comparison; startup raster lock
and an application using the complete RGB332 palette remain open.
"""
from pathlib import Path
from hashlib import sha256
import build_roms
import gen_timed_debounce_vga as timed
import gen_debounce_vga as debounce
from ksel_rom import encode_tagged_rom,audit_tagged_rom

def generate(events):
    old_build=timed.build_program
    old_timed=timed.CHUNK_CYCLES
    old_debounce=debounce.CHUNK_CYCLES
    try:
        timed.build_program=lambda: build_roms.build_program(199)
        timed.CHUNK_CYCLES=debounce.CHUNK_CYCLES=597
        ref,candidate,boot=timed.build_images(events)
    finally:
        timed.build_program=old_build
        timed.CHUNK_CYCLES=old_timed
        debounce.CHUNK_CYCLES=old_debounce
    candidate=encode_tagged_rom(*candidate),candidate[1]
    print("PASS tagged KSEL words:",audit_tagged_rom(*candidate))
    return ref,candidate,boot

def audit_geometry():
    # Independent exact schedule of the reference program's OUT events.
    op,imm=build_roms.build_program(199)
    for chunk in range(175):
        source=chunk<<8
        page=imm[source+4]
        actual={0:imm[source]}
        actual.update({cycle:imm[(page<<8)+cycle-6] for cycle in range(6,597)
                       if op[(page<<8)+cycle-6]==build_roms.OUT})
        expected={}
        for row in range(3):
            line=chunk*3+row
            offset=row*199
            sync=0 if 490<=line<492 else 0x80
            if line<480:
                for bar,color in enumerate(build_roms.BAR_COLORS):
                    expected[offset+20*bar]=sync|0x40|color
            else:
                expected[offset]=sync|0x40
            expected[offset+159]=sync|0x40
            expected[offset+163]=sync
            expected[offset+187]=sync|0x40
        if actual!=expected:
            raise ValueError(f"OUT schedule mismatch chunk={chunk}")
    assert 597*175==199*525==104475
    print("PASS all 525 line schedules, 175 chunks, 104475 cycles/frame")
    print("Scheduler 10746 cycles/row period = 1719.36 us; four observations span 5.15808 ms")
    print("OPEN: boot-to-raster phase alignment and legacy sync-bit color encoding")

if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--events",action="store_true")
    args=parser.parse_args()
    audit_geometry()
    reference,candidate,boot=generate(args.events)
    Path("reports").mkdir(exist_ok=True)
    debounce.write_images(reference,candidate)
    Path("reports/timed_boot_cycles.hex").write_text(f"{boot:04x}\n")
    for name,data in zip(("op","imm"),candidate):
        Path(f"reports/retimed-{name}.bin").write_bytes(data)
        print(name,"SHA256",sha256(data).hexdigest())
