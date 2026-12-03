"""Real OUT phase and firmware cadence screen; not electrical qualification."""
from pathlib import Path
import unittest
from build_roms import build_alu, LINE_CYCLES, LINES_PER_FRAME, OUT, ROM_SIZE
from test_vga_scan_budget import PHASE_SKEW_NS

def images():
    out=Path("reports")
    out.mkdir(exist_ok=True)
    add,nand=build_alu()
    # Every instruction writes a different color; exercises the actual OUT
    # destination decoder/register, PC, ROM and bus, not a color counter.
    op=bytes([OUT])*65536+bytes([255])*65536
    imm=bytes(i&255 for i in range(65536))+bytes([255])*65536
    for name,data in (("rom_op",op),("rom_imm",imm),("alu_add",add),("alu_nand",nand)):
        assert len(data)==ROM_SIZE
        (out/(name+".hex")).write_text("".join(f"{b:02x}\n" for b in data))

class IntegrationBudget(unittest.TestCase):
    def test_real_out_phase(self):
        # PH3 decode is sampled by master clock on entry into PH4.
        # FRAME is PH0; do not confuse it with the OUT destination edge.
        out_edge=128
        for phase in (128,96,64):
            count=phase-128
            latest=phase+PHASE_SKEW_NS+13+10+5
            setup=phase-count-PHASE_SKEW_NS-15-70-5-3.5
            print(f"sample={phase} count={count}: Flash setup={setup:.1f}ns, blank select latest={latest:.1f}ns, margin to nominal OUT={out_edge-latest:.1f}ns")
        self.assertEqual(out_edge-(96+PHASE_SKEW_NS+13+10+5),-16)
        self.assertEqual(out_edge-(64+PHASE_SKEW_NS+13+10+5),16)
        # Not proof of aligned analog pixel edges; early blank can truncate a pixel.
        print("OPEN: actual OUT-to-DAC skew and receiver aperture")
    def test_firmware_cadence(self):
        hardware=199
        self.assertEqual(LINE_CYCLES,200)
        delta=(LINE_CYCLES-hardware)*LINES_PER_FRAME
        self.assertEqual(delta,525)
        print(f"OPEN: legacy software {LINE_CYCLES} cycles/line vs hardware {hardware}; {delta} cycles/frame drift")
        # This is a blocker, not an assertion that the native ROM is qualified.
if __name__=="__main__":
    images()
    unittest.main(verbosity=2)
