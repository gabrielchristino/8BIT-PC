"""Screen registered horizontal terminal and separate startup INIT phase.

No schematic changes. Model only H->V same-edge dependency, not the H/V
internal ACT161 cascades, V_RCO->LOAD feedback or analog clock/reset integrity.
"""
import unittest
from itertools import product
from test_vga_scan_budget import (
    FRAME_NS,MASTER_TICK_NS,PHASE_SKEW_NS,COUNTER_RCO_NS,
    REGISTER_SETUP_NS,REGISTER_Q_NS,COUNTER_LOAD_SETUP_NS,
    DATA_ROUTE_NS,NAND2_NS,OR2_NS,HOLD_ALLOWANCE_NS,
)
from test_vga_compact_clock_hold import ENT_RCO_MAX,load,vertical_edge

# Offsets relative to PH4 count (previous cycle).
# FRAME=32, PH1=64, PH2=96, PH3=128, next PH4=160.
def phase_budget(sample,skew=PHASE_SKEW_NS):
    # H_RCO_HIGH can change through the low counter and high ENT.
    incoming=sample-skew-COUNTER_RCO_NS-ENT_RCO_MAX-2*DATA_ROUTE_NS-REGISTER_SETUP_NS
    # Assume no guaranteed minimum propagation, conservatively.
    hold=FRAME_NS-sample-skew-HOLD_ALLOWANCE_NS
    # 2 gates and 3 routes in V_LOAD path, including FF output route.
    outgoing=FRAME_NS-sample-skew-REGISTER_Q_NS-NAND2_NS-OR2_NS-3*DATA_ROUTE_NS-COUNTER_LOAD_SETUP_NS
    # Registered terminal remains stable until next sample. Allow 1ns
    # reserve for ENP hold (0ns at reference); LOAD hold still unspecified.
    output_hold=sample-skew-HOLD_ALLOWANCE_NS
    return incoming,hold,outgoing,output_hold

def init_budget(skew=PHASE_SKEW_NS):
    # INIT clocked at FRAME following first PH4, no longer same-edge.
    # Assume 0 min delay (conservative), 1ns placeholder reserve.
    hold=MASTER_TICK_NS-skew-HOLD_ALLOWANCE_NS
    setup=FRAME_NS-MASTER_TICK_NS-skew-REGISTER_Q_NS-OR2_NS-2*DATA_ROUTE_NS-COUNTER_LOAD_SETUP_NS
    return hold,setup

def registered_boundary(h,v,skew,reg_setup_ok=True,early_init=False,first=False):
    """Stable sampled enable before count, independent of clock order.
    In ideal functional cases the line FF captures old H==255 on PH1.
    Negative inputs intentionally violate this contract.
    """
    terminal=(h==255) if reg_setup_ok else (h==254)
    init=not first or early_init
    h_next=57 if not init or h==255 else h+1
    v_next=3571 if not init or (terminal and v==4095) else (v+terminal)&4095
    return h_next,v_next

class RegisteredLine(unittest.TestCase):
    def test_phase_choice(self):
        budgets={phase:phase_budget(offset) for phase,offset in (("FRAME",32),("PH1",64),("PH2",96),("PH3",128))}
        for phase,values in budgets.items():
            print(phase,"conditional carry capture setup/hold, load setup/hold",tuple(round(v,1) for v in values))
        self.assertAlmostEqual(budgets["PH1"][0],5.5)
        self.assertAlmostEqual(budgets["PH1"][2],23.2)
        self.assertTrue(all(v>0 for v in budgets["PH1"]))
        self.assertLess(budgets["FRAME"][0],0)
        self.assertLess(budgets["PH2"][2],0)
        self.assertLess(budgets["PH3"][2],0)
        self.assertLess(phase_budget(64,26)[0],0)
        self.assertEqual(init_budget()[0],11)
        self.assertAlmostEqual(init_budget()[1],69.7)
        self.assertLess(init_budget(32)[0],0)
        print("INIT at FRAME conditional hold/setup",init_budget())
        print("OPEN: 5.5ns carry setup is conditional; reset removal and local feedback not qualified")

    def test_full_frame_and_restart(self):
        # Independent arithmetic raster oracle, no imported LUT or RTL.
        for skew in (-11,0,11):
            h,v=registered_boundary(0,0,skew,first=True)
            for t in range(2*199*525):
                self.assertEqual((h,v),(57+t%199,3571+t//199%525))
                h,v=registered_boundary(h,v,skew)
            self.assertEqual((h,v),(57,3571))
            self.assertEqual(registered_boundary(0,0,skew,first=True),(57,3571))
        print("PASS 626850 positions at three abstract clock-order profiles, POR restart")

    def test_boundary_counterexamples(self):
        for h,v,skew in product((253,254,255),(3571,4094,4095),(-11,-2,0,2,5,8,11)):
            got=registered_boundary(h,v,skew)
            want=(57 if h==255 else h+1,3571 if h==255 and v==4095 else v+int(h==255))
            self.assertEqual(got,want)
        self.assertNotEqual(vertical_edge(255,4095,11,4.3,3),(3571,3571))
        self.assertNotEqual(registered_boundary(255,4095,11,reg_setup_ok=False),(57,3571))
        self.assertNotEqual(registered_boundary(0,0,11,first=True,early_init=True),(57,3571))
        print("PASS 63 registered boundary cases; raw carry, wrong sample, early INIT negatives")

    def test_loading(self):
        raw=load(ff=1,gate=1)
        line_q=load(counter=3,gate=1)
        release_clk=load(ff=3)
        # Existing RST_B_N: two counters + INIT FF; new line FF.
        reset_b=load(counter=2,ff=2)
        self.assertEqual((raw,line_q,release_clk,reset_b),(26,48,34,46))
        self.assertLessEqual(max(raw,line_q,release_clk,reset_b),50)
        self.assertGreater(load(counter=3,gate=2),50)
        print("Load proxies pF: H_RCO_HIGH",raw,"LINE_EN",line_q,"PH1 branch",release_clk,"reset B",reset_b)
        print("OPEN: FRAME load +1 FF and U47B shared with SRAM WE; route, coupling and actual pF need audit")

if __name__=="__main__":
    unittest.main(verbosity=2)
