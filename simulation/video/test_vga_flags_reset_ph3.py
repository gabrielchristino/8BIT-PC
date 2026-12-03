"""Compare separated ACT273 reset-release phases with conservative envelopes.

TI CD74ACT273 SCHS249C pp6,8: tREM=2ns FROM MR rising TO following CP rising.
Not an after-edge hold requirement. SN74ACT74 SCAS520J p5: inactive
PRE/CLR hold 1ns, data setup 3.5ns; recovery of U47B is screened with an
explicit engineering guard, not assigned an unsupported vendor limit.
"""
import unittest
from itertools import product

PERIOD=160
SKEW=21
ROUTE=5
Q_MAX=13
BUF_MAX=10
RESERVE=1
TREM=2
GUARD74=3.5

def separated(offset,skew=SKEW,route=ROUTE):
    # U202B release PH1 -> buffer -> proposed U47B clock at offset.
    stage_available=offset-skew-Q_MAX-BUF_MAX-route-RESERVE
    # No assumed minimum propagation. Keep away from the preceding PH1.
    previous_guard=offset-skew-RESERVE
    # U47B Q -> ACT273 MR must precede next PH1 by tREM.
    removal=PERIOD-offset-skew-Q_MAX-route-TREM-RESERVE
    return stage_available-GUARD74,previous_guard,removal

def load_proxy():
    # RST_B adds U47B CLR, SCAN_CLK_B adds U47B CP, RST_C loses ACT273.
    return {"RST_B_N":38+8,"SCAN_CLK_B":26+8,"RST_C_N":44-10,
            "FLAGS_MR_N":10+10}

class ResetPhase(unittest.TestCase):
    def test_phase_budgets(self):
        b={p:separated(t) for p,t in (("PH2",32),("PH3",64),("PH4",96),("FRAME",128))}
        self.assertEqual(b["PH3"],(10.5,42,54))
        self.assertLess(b["PH2"][0],0)
        self.assertLess(b["FRAME"][2],0)
        self.assertTrue(all(v>0 for v in b["PH4"]))
        # PH3 offers larger next-PH1 margin than PH4, existing local
        # scan branch has lower load than V/H count branch.
        self.assertGreater(b["PH3"][2],b["PH4"][2])
        self.assertLess(separated(64,skew=33)[0],0)
        for phase,result in b.items(): print(phase,"stage guard / preceding edge gap / MR-to-CP margin:",result)
        print("OPEN: ACT74 reset recovery proxy, actual branch load and clock distribution")

    def test_event_envelope(self):
        # Relative times, 0 minimum as deliberately conservative. Worst
        # separate relative skew on each path; do not assume correlation.
        count=0
        for stage_skew,out_skew,q0,b0,r0,q1,r1 in product(
            (-21,0,21),(-21,0,21),(0,13),(0,10),(0,5),(0,13),(0,5)):
            reset_at=q0+b0+r0
            stage_at=64+stage_skew
            self.assertGreaterEqual(stage_at-reset_at,GUARD74+RESERVE)
            # Relative output skew measured from release stage, so use
            # nominal offset plus independent skew, not a double count.
            mr_at=64+out_skew+q1+r1
            self.assertGreaterEqual(mr_at,RESERVE)
            self.assertGreaterEqual(PERIOD-mr_at,TREM+RESERVE)
            count+=1
        self.assertEqual(count,288)
        print("PASS",count,"bounded phase-reset event combinations")
        # Direct release may occur arbitrarily close to PH1 under the
        # zero-minimum conservative envelope: no proven exclusion.
        self.assertLess(0-2.5,RESERVE)
        # Deliberately late release can violate the actual before-edge tREM.
        self.assertLess(PERIOD-(128+21+13+5),TREM+RESERVE)

    def test_loads(self):
        loads=load_proxy()
        self.assertEqual(loads,{"RST_B_N":46,"SCAN_CLK_B":34,"RST_C_N":34,"FLAGS_MR_N":20})
        self.assertLessEqual(max(loads.values()),50)
        print("Conditional local loads pF:",loads)
        print("Global PH1/3/4/FRAME/POR loads remain unchanged and unqualified")
if __name__=="__main__": unittest.main(verbosity=2)
