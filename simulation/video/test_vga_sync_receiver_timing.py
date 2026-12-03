"""Compare shared IN7 mux placement using existing conditional timing bounds.

This is an interval screen, not characterization or timing signoff.
"""
import unittest
from itertools import product
from test_vga_scan_budget import (
    MASTER_TICK_NS, PHASE_SKEW_NS, REGISTER_Q_NS,
    NAND2_NS, INVERTER_NS, DATA_ROUTE_NS, HOLD_ALLOWANCE_NS,
)
from test_vga_sync_input import FRAME, VS_BEGIN, recovery_oracle

# Existing Rev9 capture reference: ACT151 select-to-data allowance 15.4 ns
# (101 -> 116.4 ns); ACT574 setup 2.5 ns.
BUS_MUX_NS=15.4
ACC_SETUP_NS=2.5
RECEIVER_SETUP_NS=2.0
RECEIVER_HOLD_NS=2.0
MODE_Q_PROXY_NS=13.0

def post_margin(sample, skew):
    gap=4*MASTER_TICK_NS-sample
    return gap-skew-REGISTER_Q_NS-2*NAND2_NS-DATA_ROUTE_NS-BUS_MUX_NS-ACC_SETUP_NS-HOLD_ALLOWANCE_NS

def pre_margin(skew):
    # PH3 to PH1 of the following cycle: 96 ns.
    return 3*MASTER_TICK_NS-skew-REGISTER_Q_NS-2*NAND2_NS-DATA_ROUTE_NS-RECEIVER_SETUP_NS-HOLD_ALLOWANCE_NS

def pre_hold(skew):
    # PH1 to next PH3: 64 ns, assume zero minimum data-path delay.
    return 2*MASTER_TICK_NS-skew-RECEIVER_HOLD_NS-HOLD_ALLOWANCE_NS

def mode_setup(skew,extra_cycles=0):
    # MAR_H changes on PH4. The next PH1 is only 64 ns away.
    return (2*MASTER_TICK_NS+extra_cycles*5*MASTER_TICK_NS-skew-
            MODE_Q_PROXY_NS-INVERTER_NS-2*NAND2_NS-DATA_ROUTE_NS-
            RECEIVER_SETUP_NS-HOLD_ALLOWANCE_NS)

class SyncReceiverTiming(unittest.TestCase):
    def test_placement(self):
        skew=PHASE_SKEW_NS
        ph3=post_margin(3*MASTER_TICK_NS,skew)
        ph2=post_margin(2*MASTER_TICK_NS,skew)
        pre=pre_margin(skew)
        hold=pre_hold(skew)
        print(f"Conditional setup post PH3={ph3:.1f} ns, post PH2={ph2:.1f} ns, pre PH3->PH1={pre:.1f} ns; hold={hold:.1f} ns")
        self.assertLess(ph3,0)
        self.assertLess(ph2,0)
        self.assertAlmostEqual(pre,36)
        self.assertAlmostEqual(hold,41)
        self.assertLess(pre_margin(60),0)
        self.assertLess(pre_hold(64),0)

    def test_mode_transition(self):
        first=mode_setup(PHASE_SKEW_NS)
        second=mode_setup(PHASE_SKEW_NS,1)
        print(f"Mode change setup first PH1={first:.1f} ns, second PH1={second:.1f} ns")
        self.assertAlmostEqual(first,-5)
        self.assertAlmostEqual(second,155)
        # Receiver output then changes at FRAME before the guarded IN.
        # Existing keyboard capture path gains two gates before stage1,
        # not between FRAME and ACC. Its electrical settling remains open.

    def test_asymmetric_observation(self):
        # Abstract delays in whole CPU ticks, distinct falling/rising.
        # A constant latency is compensable; unequal delays change width.
        for fall,rise in product((1,2,3),repeat=2):
            width=398+rise-fall
            positions=set()
            for initial in range(FRAME):
                marker,_,_=recovery_oracle(initial,latency=fall,width=width)
                positions.add((initial+marker-VS_BEGIN)%FRAME)
            if fall==rise:
                self.assertEqual(positions,{402+fall})
            else:
                self.assertNotEqual(positions,{402+fall})
            print(f"fall={fall}, rise={rise}, width={width}, marker offsets={sorted(positions)}")
        print("BLOCKER: unequal sampled edge latency invalidates the single-pulse proof")
if __name__=="__main__":
    unittest.main(verbosity=2)
