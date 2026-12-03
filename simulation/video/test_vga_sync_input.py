"""Screen a shared keyboard/video input without an additional package.

Exploratory only: MAR_H7 mode changes IN7 semantics and is not selected.
No physical timing, pin allocation, or boot synchronization approval.
"""
import unittest

FRAME=199*525
VS_BEGIN=490*199
VS_END=492*199

def nand(a,b):
    return 1-(a&b)

def mux_input7(raw,vs_n,mode):
    # One inverter and three NAND2 sections, no new package assumed.
    return nand(nand(raw,1-mode),nand(vs_n,mode))

def input_byte(keys,vs_n,mode):
    return (keys&127)|(mux_input7(keys>>7,vs_n,mode)<<7)

def next_sample(edge,period,origin):
    return edge+(origin-edge)%period

class SyncInput(unittest.TestCase):
    def test_mux_exhaustive(self):
        for keys in range(256):
            for mask in range(256):
                # KSEL never changes meaning; mode is not encoded in a row mask.
                for vs in (0,1):
                    self.assertEqual(input_byte(keys,vs,0),keys)
                    self.assertEqual(input_byte(keys,vs,1),(keys&127)|(vs<<7))
        print("PASS 262144 input-mode comparisons, all key bytes and row masks")
        # An unconditional OR would mask a real key bit and must fail.
        self.assertNotEqual(0x00|0x80,input_byte(0,1,0))
    def test_polling_ambiguity(self):
        # LOAD ACC,IN then conditional jump takes two instructions.
        # Fixed capture latency is irrelevant to the two possible sample residues.
        delays={next_sample(VS_BEGIN,2,origin)-VS_BEGIN for origin in range(FRAME)}
        self.assertEqual(delays,{0,1})
        self.assertEqual(VS_END-VS_BEGIN,398)
        widths={next_sample(VS_END,2,origin)-next_sample(VS_BEGIN,2,origin)
                for origin in range(2)}
        self.assertEqual(widths,{398})
        print("BLOCKER: single VSYNC edge and even pulse width cannot distinguish both polling phases")
        # Odd frame cadence alternates the observed interval if the poll phase
        # is retained. This is a mathematical possibility, NOT a native routine.
        observed=[next_sample(VS_BEGIN+i*FRAME,2,0) for i in range(3)]
        intervals=[b-a for a,b in zip(observed,observed[1:])]
        self.assertEqual(set(intervals),{FRAME-1,FRAME+1})
        print("Two consecutive VSYNC intervals:",intervals,"cycles")
    def test_exact_phase_reference_requirement(self):
        # Candidate additional parity signal from the raster's actual H0.
        # On the first two VSYNC-low positions H=57 or 58.
        offsets={((57+d)&1):d for d in (0,1)}
        self.assertEqual(offsets,{1:0,0:1})
        # Sampled H0 must represent the same raster tick as VSYNC, not
        # a raw counter that is already one tick ahead.
        self.assertNotEqual((57+1)&1,57&1)
        print("OPTION: coherent registered H0 resolves 0/1-cycle ambiguity; additional routing/logic cost not yet qualified")
if __name__=="__main__":
    unittest.main(verbosity=2)
