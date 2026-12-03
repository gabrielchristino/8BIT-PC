"""Offset raster with existing 128 KiB Flash: omit horizontal bit zero."""
import unittest
from test_vga_offset_flash import Raster, H_START, V_START, word, image

def address(h,v):
    return (h>>1)|((v&1023)<<7)

def compact_image():
    # Odd representative preserves first legal position H=57.
    return bytes(word(((a&127)<<1)|1|((a>>7)<<8)) for a in range(1<<17))

class CompactRaster(Raster):
    def sample(self):
        self.out=self.rom[address(self.h,self.v)] if self.init else 3

class CompactFlashTest(unittest.TestCase):
    def test_legal_address_equivalence(self):
        rom=compact_image()
        self.assertEqual(len(rom),131072)
        for y in range(525):
            for x in range(199):
                h,v=x+H_START,y+V_START
                self.assertEqual(rom[address(h,v)],word(h|((v&1023)<<8)))
        print("PASS 104475 legal positions with 17 address bits")

    def test_two_frames_reset_and_colors(self):
        a,b=Raster(image()),CompactRaster(compact_image())
        self.assertEqual(b.outputs(255),(True,True,0))
        a.count(); b.count()
        seen=set()
        for i in range(208950):
            a.sample(); b.sample()
            color=i&255
            self.assertEqual((a.h,a.v,a.outputs(color)),(b.h,b.v,b.outputs(color)))
            self.assertEqual(b.outputs(color),(not 163<=i%199<187,
                not 490<=i//199%525<492,color if i%199<159 and i//199%525<480 else 0))
            if i%199<159 and i//199%525<480: seen.add(color)
            a.count(); b.count()
        self.assertEqual(len(seen),256)
        b.reset(); b.sample()
        self.assertEqual(b.outputs(255),(True,True,0))
        print("PASS 208950 compact Flash ticks, 256 colors, reset")

    def test_alias_and_mutation(self):
        rom=compact_image()
        # H=56 is invalid but aliases H=57. Document, do not claim fault containment.
        self.assertEqual(address(56,V_START),address(57,V_START))
        self.assertNotEqual(rom[address(56,V_START)],word(56|((V_START&1023)<<8)))
        # Dropping H2 instead would alias physical H=216 and H=220.
        self.assertEqual(216 & ~4,220 & ~4)
        self.assertNotEqual(word(216|((V_START&1023)<<8)),word(220|((V_START&1023)<<8)))
        bad=bytearray(rom)
        bad[address(H_START+163,V_START)]^=1
        dut=CompactRaster(bad)
        dut.count(); dut.h+=163; dut.sample()
        self.assertNotEqual(dut.outputs(255),(False,True,0))

if __name__=="__main__":
    unittest.main(verbosity=2)
