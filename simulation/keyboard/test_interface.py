"""Logical interface screening, not analog or CPU timing qualification."""
import unittest
from itertools import combinations
from test_layout import KEYS, Keyboard

def read_matrix(pressed, mar):
    row, col = (mar >> 4) & 3, mar & 15
    # Selected row grounded by analog switch; others floating.
    # Selected column sensed; all columns pulled up.
    reached_rows={row}
    reached_cols=set()
    while True:
        before=(len(reached_rows),len(reached_cols))
        for k in pressed:
            r,c=divmod(k,16)
            if r in reached_rows: reached_cols.add(c)
            if c in reached_cols: reached_rows.add(r)
        if before==(len(reached_rows),len(reached_cols)): break
    return int(col not in reached_cols)

def scan(pressed):
    return {a for a in range(64) if not read_matrix(pressed,a)}

class Interface(unittest.TestCase):
    def test_address_and_polarity(self):
        for k in range(64):
            for bank in (0,64,128,192):
                self.assertEqual(read_matrix({k},bank+k),0)
                self.assertEqual(read_matrix(set(),bank+k),1)
            self.assertEqual(scan({k}),{k})
    def test_all_pairs_blocked(self):
        for pair in combinations(range(64),2):
            observed=scan(set(pair))
            self.assertEqual(observed,set(pair))
            kb=Keyboard()
            for _ in range(6): self.assertIsNone(kb.frame(observed))
            for _ in range(6): self.assertIsNone(kb.frame({pair[0]}))
            for _ in range(5): self.assertIsNone(kb.frame(set()))
            events=[kb.frame({16}) for _ in range(5)]
            self.assertEqual(events[-1],("q",()))
    def test_cross_module_ghost(self):
        self.assertEqual(scan({0,4,16}),{0,4,16,20})
    def test_sequential_shift(self):
        kb=Keyboard()
        events=[]
        for k in ("SHIFT","Q","Q","FN","1"):
            for frame in [{KEYS.index(k)}]*5+[set()]*5:
                e=kb.frame(frame)
                if e is not None: events.append(e)
        self.assertEqual(events,[("Q",()),("q",()),("F1",())])

class ElectricalScreen(unittest.TestCase):
    """Illustrative resistive corner, not qualified component limits."""
    @staticmethod
    def low(n, pull, row_on, contact):
        # n equal branches share the selected row switch.
        # Column sense is assumed high impedance.
        return 5*(contact+n*row_on)/(pull+contact+n*row_on)
    def test_parallel_pullups(self):
        for n in range(1,17):
            v=self.low(n,10000,200,100)
            print(f"parallel pullups n={n}: Vlow={v:.3f} V")
        self.assertLess(self.low(1,10000,200,100),0.8)
        self.assertGreater(self.low(16,10000,200,100),0.8)
    def test_single_pullup_candidate(self):
        # Include both analog switches and contact in the one active path.
        self.assertLess(self.low(1,10000,400,100),0.8)
        # Deliberately adverse resistance must be rejected.
        self.assertGreater(self.low(1,10000,2000,100),0.8)

class SinglePullupCorners(unittest.TestCase):
    # TI HC4051/4067: 225 ohm each at 4.5 V, -40..85 C,
    # full analog range, test current 1 mA. HCT14 threshold
    # envelope 0.5 V falling minimum, 2.1 V rising maximum.
    # Leakage, contact and capacitance are assumed board budgets.
    @staticmethod
    def corner(pull, contact, leakage, cap):
        import math
        path=450+contact
        rmin,rmax=pull*.99,pull*1.01
        low=(5.25/rmin+leakage)/(1/rmin+1/path)
        high=4.75-rmax*leakage
        rise=(-rmax*cap*math.log(1-2.1/high)
              if high>2.1 else float("inf"))
        fall=((rmax*path/(rmax+path))*cap*
              math.log((5.25-low)/(.5-low))
              if low<.5 else float("inf"))
        return low,high,rise,fall
    def test_corner_grid(self):
        from itertools import product
        for pull in (4700,10000,15000,22000,33000):
            passed=0
            for contact,leak,cap in product((100,300,1000),(9e-6,20e-6,100e-6),(200e-12,500e-12,2000e-12)):
                low,high,rise,fall=self.corner(pull,contact,leak,cap)
                ok=low<=.4 and high>=2.5 and max(rise,fall)<=20e-6
                passed+=ok
                print(f"single pull {pull} contact {contact} leak {leak} cap {cap}: {low:.3f} {high:.3f} {rise*1e6:.2f} {fall*1e6:.2f} {ok}")
            print(f"SUMMARY {pull}: {passed}/27")
    def test_positive_and_negative(self):
        lo,hi,tr,tf=self.corner(15000,300,20e-6,500e-12)
        self.assertLess(lo,.4)
        self.assertGreater(hi,2.5)
        self.assertLess(max(tr,tf),20e-6)
        self.assertGreater(self.corner(10000,1000,20e-6,500e-12)[0],.5)
        self.assertLess(self.corner(33000,300,100e-6,500e-12)[1],2.1)

class ChargeSharing(unittest.TestCase):
    # Lumped, instantaneous passive charge redistribution; no switch
    # injection or distributed RC. Worst initial nodes at opposite rails.
    def test_recovery(self):
        import math
        from itertools import product
        for pull in (10000,15000,22000):
            worst=0
            for common,branch,n in product((50e-12,200e-12),(50e-12,200e-12,500e-12),(1,4,16)):
                cap=common+n*branch
                initial=4.75*common/cap
                final=4.75-pull*1.01*20e-6
                t=0 if initial>=2.1 else pull*1.01*cap*math.log((final-initial)/(final-2.1))
                worst=max(worst,t)
                print(f"charge sharing R={pull} C={cap*1e12:.0f}pF initial={initial:.3f}V recovery={t*1e6:.2f}us")
            print(f"charge sharing worst {pull}: {worst*1e6:.2f}us")
            self.assertGreater(worst,20e-6)
    def test_envelope(self):
        import math
        # Start at zero for a conservative lumped rise estimate.
        for pull in (15000,22000):
            lo,hi,tr,tf=SinglePullupCorners.corner(pull,300,20e-6,500e-12)
            self.assertLessEqual(lo,.4)
            self.assertGreaterEqual(hi,2.5)
            self.assertLess(max(tr,tf),20e-6)
        self.assertGreater(SinglePullupCorners.corner(15000,300,20e-6,8.2e-9)[2],20e-6)

if __name__=="__main__":
    unittest.main(verbosity=2)
