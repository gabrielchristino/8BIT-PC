"""Conditional same-edge carry/clock skew screen for the 69-IC candidate.

Sources: TI SCHS298B pp.7-8, CD74ACT161M96, -40..85 C,
CL=50 pF; SCAS517G section 5.6, SN74ACT244, 5 V +/-0.5 V.
Independent min/max envelope, NOT measured same-package channel skew.
No minimum propagation guarantee at actual PCB loading is inferred.
"""
import unittest
from itertools import product

CLK_RCO_MIN,CLK_RCO_MAX=4.3,15.2
ENT_RCO_MIN,ENT_RCO_MAX=2.8,9.8
EN_HOLD=0.0
BUF_MIN,BUF_MAX=1.5,10.0
ROUTE_SKEW=2.5  # allocated, not extracted
RESERVE=1.0
CTR_PF,FF_PF,GATE_PF,PCB_PF=10,8,8,10  # FF/gate allowances, not measured
V_PRELOAD,H_PRELOAD=3571,57
SKEW_LIMIT=BUF_MAX-BUF_MIN+ROUTE_SKEW

def hold(carry_min,skew):
    return carry_min-skew-EN_HOLD-RESERVE

def load(counter=0,ff=0,gate=0):
    return PCB_PF+counter*CTR_PF+ff*FF_PF+gate*GATE_PF

def vertical_edge(h,v,skew,carry_delay,load_delay):
    """Boundary event oracle: H_CLK at 0, V_CLK at skew.
    After H edge, H terminal indication changes at carry_delay;
    V_LOAD_N follows only after load_delay. Exact coincidences omitted.
    V terminal is initially stable. This local event screen intentionally
    excludes internal hazards, metastability, and the V cascade itself.
    """
    old_terminal=h==255
    next_h=H_PRELOAD if old_terminal else h+1
    new_terminal=next_h==255
    if old_terminal==new_terminal:
        sampled_en=old_terminal
        sampled_load=old_terminal and v==4095
    else:
        sampled_en=old_terminal if skew<carry_delay else new_terminal
        sampled_load=(old_terminal if skew<carry_delay+load_delay else new_terminal) and v==4095
    actual=V_PRELOAD if sampled_load else ((v+int(sampled_en))&4095)
    expected=V_PRELOAD if old_terminal and v==4095 else (v+int(old_terminal))&4095
    return actual,expected

class ClockHold(unittest.TestCase):
    def test_datasheet_envelope(self):
        self.assertEqual(SKEW_LIMIT,11)
        direct=hold(CLK_RCO_MIN,SKEW_LIMIT)
        cascaded=hold(CLK_RCO_MIN+ENT_RCO_MIN,SKEW_LIMIT)
        same_branch=hold(CLK_RCO_MIN,ROUTE_SKEW)
        self.assertAlmostEqual(direct,-7.7)
        self.assertAlmostEqual(cascaded,-4.9)
        self.assertAlmostEqual(same_branch,0.8)
        print(f"Conditional ENP hold: split branches direct={direct:.1f}ns, cascaded={cascaded:.1f}ns; shared branch proxy={same_branch:.1f}ns")
        self.assertLess(hold(0,ROUTE_SKEW),0)
        print("BLOCKER: minimum at actual capacitive load not guaranteed; EN setup and LOAD hold unspecified in ACT161 table")

    def test_boundary_events(self):
        # At H=254, terminal can appear before a late V edge, so vertical
        # advances one pixel early. At H=255, terminal can disappear first.
        self.assertEqual(vertical_edge(254,3571,11,7.1,3),(3572,3571))
        self.assertEqual(vertical_edge(255,3571,11,4.3,3),(3571,3572))
        self.assertEqual(vertical_edge(255,4095,11,4.3,3),(4095,3571))
        self.assertEqual(vertical_edge(255,4095,2,4.3,3),(3571,3571))
        failures=[]
        for h,v,skew in product((253,254,255),(3571,4094,4095),(-11,-2,0,2,5,8,11)):
            delay=7.1 if h==254 else 4.3
            got,want=vertical_edge(h,v,skew,delay,3)
            if got!=want: failures.append((h,v,skew,got,want))
            if skew<=2: self.assertEqual(got,want)
        self.assertTrue(failures)
        print("Boundary event counterexamples:",failures)
        print("PASS ideal/small-skew and deliberate late-V negative controls; no electrical simulation")

    def test_load_comparison(self):
        h,v=load(counter=2,ff=1),load(counter=3)
        all_clock=load(counter=5,ff=1)
        terminal=load(counter=3,gate=3)
        terminal_tied_high=load(counter=3,gate=2)
        self.assertEqual((h,v,all_clock,terminal,terminal_tied_high),(38,40,68,64,56))
        self.assertLessEqual(max(h,v),50)
        self.assertGreater(all_clock,50)
        self.assertGreater(terminal_tied_high,50)
        print(f"Load allowances pF: H_CLK={h}, V_CLK={v}, shared clock={all_clock}, H_RCO_HIGH={terminal}; tie spare NAND input high={terminal_tied_high}")
        print("OPEN: shared clock removes inter-output skew but exceeds 50pF test load; tie-high NAND equivalent but insufficient alone")
        # Never parallel ACT244 outputs to increase drive; consider a
        # qualified shared clock driver or explicit carry registration.

if __name__=="__main__":
    unittest.main(verbosity=2)
