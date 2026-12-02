"""Illustrative mechanical matrix DC/RC screen, NOT component qualification."""
import math
import unittest

def screen(pull, cap, vf, ron, contact, leakage, keys, supply):
    # Conservative row current ignores diode drop; leakage is aggregate assumed.
    current = supply / pull
    low = vf + keys * current * ron + current * contact
    high = supply - leakage * pull
    # Release from zero, worst constant leakage approximation.
    rise = math.inf if high <= 2.1 else -pull * cap * math.log1p(-2.1/high)
    # 55 cycles at 160ns less two sync cycles; remaining allowances not qualified.
    return low, high, rise, low <= 0.4 and high >= 2.3 and rise <= 8e-6

class ElectricalScreen(unittest.TestCase):
    def test_positive_negative(self):
        self.assertTrue(screen(4700,200e-12,.30,7.5,10,10e-6,8,5)[3])
        self.assertFalse(screen(4700,200e-12,.60,7.5,10,10e-6,8,5)[3])
        self.assertFalse(screen(22000,1000e-12,.30,7.5,10,10e-6,8,5)[3])
        self.assertFalse(screen(10000,200e-12,.30,7.5,10,400e-6,8,4.5)[3])
    def test_grid(self):
        for pull in (2200,4700,10000,22000):
            results = [screen(pull*f,cap,vf,ron,10,leak,keys,v)
                for f in (.95,1.05) for cap in (50e-12,200e-12,1000e-12)
                for vf in (.24,.32,.45,.60) for ron in (7.5,15)
                for leak in (1e-6,16e-6,100e-6) for keys in (1,8) for v in (4.5,5.5)]
            print(f"pull={pull} illustrative pass={sum(x[3] for x in results)}/{len(results)}")
            self.assertTrue(any(x[3] for x in results))
            self.assertTrue(any(not x[3] for x in results))

if __name__ == "__main__":
    unittest.main(verbosity=2)
