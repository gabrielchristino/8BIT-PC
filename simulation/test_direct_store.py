"""Conditional timing screen, TI SCAS537F and SCAS517G.
Same 50pF fixtures; do not infer real PCB capacitance or zero current overlap.
"""
import unittest
class DirectStore(unittest.TestCase):
    def test_budget(self):
        # Reference Rev9 envelope used 10 ns enable and 10.5 ns disable.
        # U46 control latest 76 ns, WE end earliest 100 ns, tSD 9, reserve 1.
        self.assertEqual(100-(76+10)-9-1,4)
        self.assertEqual(100-(76+10.5)-9-1,3.5)
        # Off at latest 13 ns after frame, next RAM starts >=67 ns.
        self.assertEqual(67-13-11.5-1,41.5)
        self.assertEqual(67-13-10.5-1,42.5)
        # Earliest U42 capture after prior write completes.
        self.assertEqual(131-109-1,21)
        # Deliberate slow enable/disable should fail.
        self.assertLess(100-(76+15)-9-1,0)
        self.assertLess(67-13-54-1,0)
        print("PASS conditional direct STORE: setup 4ns; W->R 41.5ns; hold 21ns; negative limits")
if __name__=="__main__":
    unittest.main(verbosity=2)
