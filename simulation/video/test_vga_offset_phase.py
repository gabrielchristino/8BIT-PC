"""Screen lookahead aliasing and phase relocation, not physical timing closure."""
import unittest
from collections import defaultdict
from test_vga_compact_offset import address,compact_image
from test_vga_offset_flash import H_START,V_START
from test_vga_scan_budget import PHASE_SKEW_NS

def output(x,y):
    return int(not 163<=x<187) | (int(not 490<=y<492)<<1) | (int(x<159 and y<480)<<2)

def conflicts(offset):
    values=defaultdict(set)
    for y in range(525):
        for x in range(199):
            n=(y*199+x+offset)%(199*525)
            values[address(x+H_START,y+V_START)].add(output(n%199,n//199))
    return sum(len(v)>1 for v in values.values())

class PhaseScreen(unittest.TestCase):
    def test_lookahead(self):
        counts={n:conflicts(n) for n in (-2,-1,0,1,2)}
        print("Compressed Flash conflicting addresses by pixel offset:",counts)
        self.assertEqual(counts[0],0)
        self.assertGreater(counts[1],0)
        self.assertGreater(counts[-1],0)
        # No change to ROM: move counter edge PH0 -> preceding PH4,
        # sample PH4 -> PH3. Count-to-sample remains 128 ns.
        self.assertEqual(len(compact_image()),131072)
    def test_budget(self):
        # Relative to FRAME: old count 0, capture 128; new count -32, capture 96.
        # These fixed allowances are illustrative and not independently qualified.
        for count,sample in ((0,128),(-32,96)):
            setup=sample-count-PHASE_SKEW_NS-15-70-5-3.5
            latest=sample+PHASE_SKEW_NS+13+10+5
            print(f"count={count}, sample={sample}: setup={setup:.1f} ns, blank select latest={latest:.1f} ns, next FRAME margin={160-latest:.1f} ns")
            self.assertEqual(setup,14.5)
        self.assertEqual(160-(96+PHASE_SKEW_NS+13+10+5),16)
        print("OPEN: alignment to actual CPU OUT clock, DAC settling and startup phase")
if __name__=="__main__":
    unittest.main(verbosity=2)
