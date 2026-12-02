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

def release_budget(pull, supply, leakage, seconds=8e-6, target=2.3):
    """Maximum lumped capacitance to cross target from zero in time."""
    high = supply - leakage * pull
    if high <= target:
        return 0.0
    return seconds / (-pull * math.log1p(-target/high))

def low_resistance_budget(pull, supply, vf, contact, keys):
    """Maximum shared row resistance under illustrative 0.4V target."""
    current = supply / pull
    return max(0.0, (0.4-vf-current*contact)/(keys*current))

class BudgetTests(unittest.TestCase):
    def test_release_boundary(self):
        for nominal in (2200,4700,10000,22000):
            pull = nominal*1.05
            cap = release_budget(pull,4.5,100e-6)
            print(f"R={nominal} release capacitance budget pF={cap*1e12:.1f}")
            if cap:
                high=4.5-100e-6*pull
                for scale,expected in ((.99,True),(1.01,False)):
                    voltage=high*(-math.expm1(-8e-6/(pull*cap*scale)))
                    self.assertEqual(voltage>=2.3,expected)
        self.assertEqual(release_budget(22000,4.5,200e-6),0)
    def test_shared_row_boundary(self):
        for nominal in (2200,4700,10000,22000):
            pull=nominal*.95
            ron=low_resistance_budget(pull,5.5,.32,10,8)
            print(f"R={nominal} row resistance budget ohm={ron:.2f}")
            self.assertGreater(ron,0)
            current=5.5/pull
            for scale,expected in ((.99,True),(1.01,False)):
                low=.32+current*(10+8*ron*scale)
                self.assertEqual(low<=.4,expected)
        self.assertEqual(low_resistance_budget(10000,5.5,.45,10,8),0)

def transition_time(start, end, threshold, tau):
    """Time to threshold for monotonic first-order settling."""
    if start == end:
        return 0.0 if start == threshold else math.inf
    rising = end > start
    if (rising and start >= threshold) or (not rising and start <= threshold):
        return 0.0
    if (rising and end <= threshold) or (not rising and end >= threshold):
        return math.inf
    return tau * math.log((start-end)/(threshold-end))

def transient_screen(pull, supply, cap, row_cap, floating_rows, leakage,
                     vf, ron, contact, keys, off_delay, on_delay,
                     off_gap=160e-9, window=8e-6):
    # Stress abstraction: every attached floating row capacitance assigned to
    # one released column, initially at zero. No diode nonlinearities or
    # charge injection; not a bound for an arbitrary distributed network.
    high = supply-leakage*pull
    low = vf + supply/pull*(keys*ron+contact)
    overlap = off_delay > off_gap+on_delay
    # Delay the start of recovery until old driver releases.
    rise = max(0.0,off_delay-off_gap) + transition_time(
        0, high, 2.3, pull*(cap+floating_rows*row_cap)) if high>2.3 else math.inf
    # Symmetric loaded-row approximation; use pessimistic DC low and
    # effective series resistance, not a transistor switching model.
    fall = on_delay + transition_time(supply,low,0.4,
        (keys*ron+contact)*(cap+row_cap)) if low<0.4 else math.inf
    return rise, fall, overlap, not overlap and max(rise,fall)<=window

class TransientTests(unittest.TestCase):
    def test_threshold_math(self):
        self.assertAlmostEqual(transition_time(0,5,2.5,1),math.log(2))
        self.assertAlmostEqual(transition_time(5,0,2.5,1),math.log(2))
        self.assertEqual(transition_time(0,2,2,1),math.inf)
    def test_failure_modes(self):
        args=(4700,5,200e-12,100e-12,7,10e-6,.30,6,10,8)
        self.assertTrue(transient_screen(*args,50e-9,50e-9)[3])
        self.assertTrue(transient_screen(*args,400e-9,50e-9)[2])
        self.assertFalse(transient_screen(*args,400e-9,50e-9)[3])
        self.assertFalse(transient_screen(*args,50e-9,50e-9,window=1e-9)[3])
        self.assertFalse(transient_screen(10000,4.5,200e-12,100e-12,7,
            400e-6,.30,6,10,8,50e-9,50e-9)[3])
    def test_extended_gap(self):
        args=(4700,5,200e-12,100e-12,7,10e-6,.30,6,10,8)
        for off in (50e-9,400e-9):
            for on in (50e-9,200e-9):
                self.assertFalse(transient_screen(*args,off,on,off_gap=480e-9)[2])
        self.assertTrue(transient_screen(*args,600e-9,50e-9,off_gap=480e-9)[2])
        self.assertTrue(transient_screen(*args,400e-9,50e-9,off_gap=160e-9)[2])
        print("PASS extended 480ns gap within assumed delay grid; negative overlap detected")
    def test_grid(self):
        for nominal in (4700,10000):
            counts=[0,0,0,0]
            for supply in (4.5,5.5):
                for cap in (50e-12,200e-12,1000e-12):
                    for row_cap in (50e-12,200e-12,1000e-12):
                        for rows in (0,1,7):
                            for leakage in (10e-6,100e-6):
                                for keys in (1,8):
                                    for off in (50e-9,400e-9):
                                        for on in (50e-9,200e-9):
                                            rise,fall,overlap,ok=transient_screen(
                                                nominal,supply,cap,row_cap,rows,leakage,
                                                .32,6,10,keys,off,on)
                                            counts[0]+=1
                                            counts[1]+=ok
                                            counts[2]+=overlap
                                            counts[3]+=max(rise,fall)>8e-6
            print(f"transient R={nominal} total={counts[0]} pass={counts[1]} overlap={counts[2]} late_or_DC={counts[3]}")
            self.assertGreater(counts[1],0)
            self.assertLess(counts[1],counts[0])
            self.assertGreater(counts[2],0)
            self.assertGreater(counts[3],0)

if __name__ == "__main__":
    unittest.main(verbosity=2)
