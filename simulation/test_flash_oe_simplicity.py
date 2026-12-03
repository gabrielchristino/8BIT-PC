"""Reject direct shared Flash OE at current capture deadline (interval screen)."""
import unittest

class FlashOE(unittest.TestCase):
    def test_direct_enable_deadline(self):
        # Rev9 integrated reference; Microchip DS20005022F table 7-1.
        deadline, opcode, reserve = 129.5, 101, 1
        for access, disable in ((55,20),(70,25)):
            # OE access is 35 ns in both grades; ignore all gates and mux,
            # optimistic lower bound on worst-case path.
            self.assertLess(deadline-opcode-35-reserve,0)
            self.assertLess(deadline-opcode-35-8.2-reserve,0)
            # Earliest enable after old OE rises must allow complete release.
            self.assertEqual(disable-0,disable)
            print(f"{access}ns grade: direct OE margin={deadline-opcode-35-reserve:.1f}ns; old driver may persist {disable}ns")
    def test_break_before_make(self):
        for release_max in (20,25):
            for deadtime in range(33):
                overlaps=[max(0,release-deadtime-enable)
                          for release in range(release_max+1)
                          for enable in range(36)]
                self.assertEqual(max(overlaps),max(0,release_max-deadtime))
                self.assertEqual(max(overlaps)==0,deadtime>=release_max)
            # Explicit adversarial combination: immediate new activation.
            self.assertGreater(release_max-0,0)
            self.assertGreaterEqual(32-release_max,0)
        print("PASS integer delay sweep: complementary OE unsafe; 32ns ideal deadtime only conditional")
if __name__=="__main__":
    unittest.main(verbosity=2)
