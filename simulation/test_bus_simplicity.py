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

if __name__=="__main__":
    unittest.main(verbosity=2)
