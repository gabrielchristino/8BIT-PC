"""Architectural ALU/mux comparison; preserve the existing CPU and ROMs."""
import unittest
from pathlib import Path

def baseline(op,imm,add,nand,ram,inp):
    return (imm,add,ram,inp,imm,nand,ram,inp)[((op>>5)&1)*4+(op&3)]

def mux4(op,imm,alu,ram,inp):
    return (imm,alu,ram,inp)[op&3]

class BusComparison(unittest.TestCase):
    def test_existing_luts_and_merged_image(self):
        add=Path("alu_add.bin").read_bytes()
        nand=Path("alu_nand.bin").read_bytes()
        self.assertEqual(len(add),131072)
        self.assertEqual(len(nand),131072)
        merged=add[:65536]+nand[:65536]
        self.assertEqual(len(merged),131072)
        for b in range(256):
            for a in range(256):
                addr=(b<<8)|a
                self.assertEqual(merged[addr],(a+b)&255)
                self.assertEqual(merged[65536+addr],~(a&b)&255)
                for mode in (0,1):
                    self.assertEqual(merged[(mode<<16)|addr],
                                     (add,nand)[mode][addr])
        print("PASS 131072 ALU entries, merged image matches existing ROMs")

    def test_all_opcode_selectors(self):
        # Include every destination and tag combination, all eight input bits.
        # Independent one-bit truth tables prove the eight-bit bitwise mux.
        for op in range(256):
            for pattern in range(32):
                imm,add,nand,ram,inp=((pattern>>i)&1 for i in range(5))
                ref=baseline(op,imm,add,nand,ram,inp)
                self.assertEqual(mux4(op,imm,(add,nand)[(op>>5)&1],ram,inp),ref)
        for op in range(256):
            for value in range(256):
                operands=(value,value^255,value^85,value^170,value^51)
                imm,add,nand,ram,inp=operands
                self.assertEqual(mux4(op,imm,(add,nand)[(op>>5)&1],ram,inp),
                                 baseline(op,*operands))
        self.assertNotEqual(mux4(0x21,0,0x12,0,0),baseline(0x21,0,0x12,0x34,0,0))
        self.assertEqual(baseline(0x23,0,0,0,0,0xff),0xff)
        print("PASS 8192 selector truth cases + 65536 byte cases; negative bank selection")

    def test_conditional_timing(self):
        # Reference rev9_integrated_timing.txt: opcode latest 101 ns;
        # data deadline 129.5 ns, reserve 1 ns separately.
        deadline=129.5
        op=101
        reserve=1
        baseline_margin=deadline-116.4-reserve
        serial=deadline-(op+70+16.4)-reserve
        # Optimistically assume ALU data is ready by the opcode.
        cascaded=deadline-(op+13.2+16.4)-reserve
        # SN74ACT153 newer device timing at exactly 5 V, not full rail range.
        newer=deadline-(op+13.2+8.2)-reserve
        self.assertAlmostEqual(baseline_margin,12.1)
        self.assertAlmostEqual(serial,-58.9)
        self.assertAlmostEqual(cascaded,-2.1)
        self.assertAlmostEqual(newer,6.1)
        self.assertLess(deadline-(op+55)-reserve,0)
        print(f"Conditional ns: baseline={baseline_margin:.1f}, serial={serial:.1f}, cascaded={cascaded:.1f}, newer nominal rail={newer:.1f}")

class ReceiverFeedbackScreen(unittest.TestCase):
    def test_lvc244_feedback_with_startup_bias(self):
        # U51 only: SN74LVC244AN at 3.3V; one Rf from each
        # MEM_DATA output back to its DQ input and one Rpd from
        # each DQ to GND. Requires a separate validated OE startup
        # contract (current U51 OE is grounded). No schematic change.
        # TI SCAS414AG pp6-7: VIH=2, VIL=.8 at 2.7..3.6V,
        # VOH>=2.4 at 3V/-12mA, VOL<=.4 at 2.7V/12mA,
        # II +/-5uA at 3.6V/VI endpoints, Ioff +/-10uA at VCC=0.
        # Use 2.4/.4 as conservative conditional driven endpoints
        # at regulated 3.3V, not an I-V model. AS7C256C-15PCN
        # (June 2024 datasheet) guarantees 2.4V/-4mA, .4V/8mA.
        # External resistors bypass high-Z isolation; explicitly
        # do not equate resistor feedback with the LVTH bus holder.
        from itertools import product

        def corners(rf,rpd,leak):
            rows=[]
            for a,b in product((.99,1.01),repeat=2):
                r,s=rf*a,rpd*b
                # Independent adverse total leakage proxy into DQ.
                # OE disabled, both external bus drivers high-Z:
                # combined leakage includes MEM_DATA via Rf.
                g=1/r+1/s
                rows.append(((2.4/r-leak)/g,(.4/r+leak)/g,
                             leak*s,
                             2.4/r+2.4/s+leak,
                             (3.6-.4)/r+leak,
                             5.5/r+leak))
            return (min(x[0] for x in rows),
                    *tuple(max(x[i] for x in rows) for i in range(1,6)))

        def accept(m):
            high,low,off,source,sink,fb=m
            return (high>=2 and low<=.8 and off<=.8 and
                    source<=.004 and sink<=.008 and fb<=.012)

        grid=(1000,1500,2200,3300,4700,6800,10000)
        pulls=(10000,15000,22000,33000,47000,68000,100000)
        for leak,expected in ((5e-6,34),(25e-6,9),(40e-6,5),(50e-6,4)):
            count=sum(accept(corners(r,p,leak)) for r,p in product(grid,pulls))
            self.assertEqual(count,expected)
            print("U51 FEEDBACK BIAS CONDITIONAL",leak*1e6,"uA",
                  count,"/49")
        candidate=corners(1500,15000,40e-6)
        self.assertTrue(accept(candidate))
        self.assertTrue(accept(corners(1500,15000,50e-6)))
        self.assertFalse(accept(corners(10000,10000,40e-6)))
        self.assertFalse(accept(corners(1500,100000,40e-6)))
        self.assertFalse(accept(corners(220,15000,40e-6)))
        # Power-off control: Ioff applies to the device, NOT
        # a resistor across input/output. A clamped-low downstream
        # node can be fed from an active 5.5V DQ fault/driver.
        # This is conditional external current, not internal Ioff.
        bypass=5.5/(1500*.99)
        self.assertGreater(bypass,10e-6)
        print("U51 FEEDBACK BIAS candidate 1.5k/15k",candidate,
              "conditional off bypass mA/pin",1000*bypass,
              "all eight mA",8000*bypass)
        print("PASS U51 passive feedback/static bias sensitivity; "
              "16 additional resistors, not an approved substitution")
        print("OPEN U51: output-enable/reset ordering, actual DQ/MEM_DATA "
              "leakage and power sequencing, reverse current at VO>VCC, "
              "feedback stability/slew and timing, national sourcing")

if __name__=="__main__":
    unittest.main(verbosity=2)
