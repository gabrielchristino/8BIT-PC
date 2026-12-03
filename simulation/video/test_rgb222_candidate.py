"""RGB222 comparison, existing two-bit blue ladder on all three channels."""
import unittest
from rgb332_ladder import BLUE, BLUE_SHUNT, BLEED, LOAD, REFERENCE, SWITCH_RESISTANCE, voltage, parallel
from test_rgb332_dac import voltage_ratio_bounds
from test_rgb332_spice import measure, RON

def rgb(out, visible):
    return tuple((out >> shift) & 3 for shift in (4,2,0)) if visible else (0,0,0)

class RGB222(unittest.TestCase):
    def test_palette_and_auxiliary_isolation(self):
        palette=set()
        for out in range(256):
            self.assertEqual(rgb(out,True),rgb(out&63,True))
            self.assertEqual(rgb(out,False),(0,0,0))
            palette.add(rgb(out,True))
        self.assertEqual(len(palette),64)
        print("PASS 256 OUT values, 64 colors, two auxiliary bits isolated, blanking")

    def test_dc_and_current(self):
        levels=[voltage_ratio_bounds(code,BLUE,BLUE_SHUNT) for code in range(4)]
        lo,hi=(ratio*rail for ratio,rail in zip(levels[-1],REFERENCE,strict=True))
        self.assertGreaterEqual(lo,.665)
        self.assertLessEqual(hi,.770)
        step=REFERENCE[0]*min(b[0]-a[1] for a,b in zip(levels,levels[1:]))
        self.assertGreater(step,.10)
        zlo=parallel((BLUE_SHUNT*.99,*(r*.99 for r in BLUE)))
        zhi=parallel((BLUE_SHUNT*1.01,*(r*1.01+SWITCH_RESISTANCE[1] for r in BLUE)))
        self.assertGreaterEqual(zlo,67.5)
        self.assertLessEqual(zhi,82.5)
        short=REFERENCE[1]*sum(1/(r*.99) for r in (*BLUE,*BLUE,*BLUE,BLEED))
        self.assertLess(short,.065)
        print(f"RGB222 all channels white={lo:.6f}..{hi:.6f}V, source={zlo:.3f}..{zhi:.3f}ohm, minimum step={step:.6f}V; total short={short*1000:.3f}mA")

    def test_spice_1p5m(self):
        steps=((200,2),(360,3),(520,0))
        values=measure(30,cable=True,length_m=1.5,weights=BLUE,shunt=BLUE_SHUNT,
                       initial=1,steps=steps)
        weights=tuple(r+RON for r in BLUE)
        load=LOAD+.15
        errors={}
        for name,code in (('carry',2),('white',3),('blank',0)):
            target=voltage(code,weights,BLUE_SHUNT,load,3.3)*LOAD/load
            errors[name]=max(abs(values[f'{name}_{edge}']-target) for edge in ('min','max'))
        print("RGB222 1.5m cable errors:",errors,flush=True)
        for name,error in errors.items():
            with self.subTest(transition=name):
                self.assertLessEqual(error,.007)

if __name__=='__main__':
    unittest.main(verbosity=2)
