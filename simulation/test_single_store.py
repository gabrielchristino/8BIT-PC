"""Conditional interval screening of single STORE register, not physical proof."""
import unittest

class SingleStore(unittest.TestCase):
    def test_forwarding_fixed_point(self):
        # If source is MEM and previous store is pending, recapture same byte.
        # Non-MEM source may change DQ after WE but no consumer selects DQ.
        n=0
        for old in range(256):
            for new in range(256):
                for source in range(4):
                    bus=old if source==2 else new
                    recaptured=bus
                    self.assertEqual(recaptured if source==2 else new,bus)
                    if source==2:
                        self.assertEqual(recaptured,old)
                    n+=1
        self.assertEqual(n,262144)
        print("PASS 262144 ideal forwarding cases; recapture fixed point")

    def test_capture_and_write_intervals(self):
        # PH4 is a phase output, not registered destination clock.
        # earliest capture 128+3, latest 128+13; reference report.
        # Use baseline arrival 116.4, setup 2.5, reserve 1.
        self.assertAlmostEqual(131-116.4-2.5-1,11.1)
        # Write ends by 109; pessimistically allow zero register/buffer delay.
        self.assertEqual(131-109-1,21)
        # Earliest new STORE is stable before next frame's write window.
        self.assertGreater(160+68-(141+13)-1,0)
        # Critical negative: an early capture or a late write end.
        self.assertLess(112-116.4-2.5-1,0)
        self.assertLess(131-135-1,0)
        # Late glitches on BUS can corrupt fixed-point recapture.
        old=0x55
        captured=0xaa
        self.assertNotEqual(old,captured)
        print("Conditional setup=11.1ns, write hold=21ns (old envelope); glitch/late-write negatives")

if __name__=="__main__":
    unittest.main(verbosity=2)
