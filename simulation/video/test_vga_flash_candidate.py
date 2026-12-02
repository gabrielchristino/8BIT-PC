"""Single Flash + ACT273 raster: ten-package architectural screen."""
import unittest
from test_vga_lut_candidate import count_nibbles
from test_vga_scan_budget import (FRAME_NS, PH3_NS, COUNTER_Q_NS,
    DATA_ROUTE_NS, COUNTER_LOAD_SETUP_NS, INVERTER_NS)

def word(a):
    x,y=a&255,a>>8
    return (int(x>=198) | (int(x%16==15)<<1)
        | (int(x>=198 and y>=524)<<2) | (int(y%16==15)<<3)
        | (int(y%256==255)<<4) | (int(163<=x<187)<<5)
        | (int(490<=y<492)<<6) | (int(x<159 and y<480)<<7))

def image():
    return bytes(word(a) for a in range(1<<18))

class Raster:
    def __init__(self,rom):
        self.rom=rom
        self.reset()
    def reset(self):
        self.x=self.y=self.q=0
    def sample(self):
        self.q=self.rom[self.x|(self.y<<8)]
    def count(self):
        q=self.q
        line=bool(q&1)
        self.x=count_nibbles(self.x,(True,bool(q&2)),8,line)
        self.y=count_nibbles(self.y,(True,bool(q&8),bool(q&16)),
                             12,bool(q&4),line)&1023
    def output(self,color):
        return not bool(self.q&32),not bool(self.q&64),color if self.q&128 else 0

def margins(access,skew):
    # ACT273: 2 ns setup/hold, 12.3 ns max CP-Q, vendor reference load.
    return (PH3_NS-skew-COUNTER_Q_NS-access-DATA_ROUTE_NS-2,
            FRAME_NS-PH3_NS-skew-12.3-INVERTER_NS-DATA_ROUTE_NS-COUNTER_LOAD_SETUP_NS,
            FRAME_NS-PH3_NS-skew-2)

class FlashRaster(unittest.TestCase):
    def test_two_frames(self):
        dut=Raster(image())
        self.assertEqual(dut.output(255),(True,True,0))
        dut.sample()
        colors=set()
        for i in range(208950):
            x,y=i%199,i//199%525
            self.assertEqual((dut.x,dut.y),(x,y))
            color=0 if 11750<=i<11887 else i&255
            self.assertEqual(dut.output(color),
                (not 163<=x<187,not 490<=y<492,color if x<159 and y<480 else 0))
            if x<159 and y<480: colors.add(color)
            dut.count()
            dut.sample()
        self.assertEqual(len(colors),256)
        self.assertEqual((dut.x,dut.y),(0,0))
        dut.reset()
        self.assertEqual(dut.output(255),(True,True,0))
        print("PASS 208950 ticks, 256 colors, reset")

    def test_all_states(self):
        dut=Raster(image())
        for y in range(1024):
            for x in range(256):
                dut.x,dut.y=x,y
                dut.sample()
                self.assertEqual(dut.output(255),
                    (not 163<=x<187,not 490<=y<492,255 if x<159 and y<480 else 0))
                dut.count()
                self.assertEqual((dut.x,dut.y),
                    (0,0 if y>=524 else y+1) if x>=198 else (x+1,y))
        print("PASS 262144 address transitions including invalid states")

    def test_negative(self):
        rom=bytearray(image())
        rom[163]^=32
        dut=Raster(rom)
        dut.x=163
        dut.sample()
        self.assertNotEqual(dut.output(0),(False,True,0))
        rom[198|(524<<8)]^=4
        dut.x,dut.y=198,524
        dut.sample()
        dut.count()
        self.assertNotEqual((dut.x,dut.y),(0,0))
        dut=Raster(bytes([255])*(1<<18))
        dut.sample()
        self.assertNotEqual(dut.output(255),(True,True,0))

    def test_timing(self):
        self.assertAlmostEqual(margins(55,20)[0],-1)
        self.assertAlmostEqual(margins(55,10)[0],9)
        self.assertAlmostEqual(margins(55,10)[1],22.4)
        self.assertAlmostEqual(margins(55,10)[2],52)
        self.assertLess(margins(70,10)[0],0)
        self.assertGreaterEqual(min(margins(55,10)),5)
        print("Conditional 55ns/10ns setup, feedback, hold:",margins(55,10))

if __name__=="__main__":
    unittest.main(verbosity=2)
