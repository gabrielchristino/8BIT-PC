"""Conditional timing/load comparison for all registered raster enables.

ACT273 timing uses explicit 13ns Q/3.5ns setup proxies, not datasheet qualification.
ACT11 uses 10ns illustrative gate allowance. No PCB extraction.
"""
import unittest
from test_vga_scan_budget import PHASE_SKEW_NS,DATA_ROUTE_NS,COUNTER_RCO_NS,REGISTER_Q_NS,REGISTER_SETUP_NS,COUNTER_LOAD_SETUP_NS,NAND2_NS
from test_vga_compact_clock_hold import load

def margin(skew,gate):
    return 64-skew-COUNTER_RCO_NS-gate-2*DATA_ROUTE_NS-REGISTER_SETUP_NS

class PrefixBudget(unittest.TestCase):
    def test_setup(self):
        h=margin(PHASE_SKEW_NS,NAND2_NS)
        v=margin(PHASE_SKEW_NS,10)
        out=96-PHASE_SKEW_NS-REGISTER_Q_NS-NAND2_NS-10-3*DATA_ROUTE_NS-COUNTER_LOAD_SETUP_NS
        self.assertAlmostEqual(h,5.8)
        self.assertAlmostEqual(v,5.3)
        self.assertAlmostEqual(out,23.2)
        self.assertLess(margin(26,10),0)
        print(f"Conditional prefix setup H={h:.1f}ns V={v:.1f}ns, V_LOAD={out:.1f}ns")
        print("OPEN: ACT273 and ACT11 proxy, inter-sheet route, hold/recovery and real loading not qualified")
    def test_loads(self):
        # 273 input assumed 8pF, 2 FF release + line FF + 273 clock.
        loads={"H0_raw":load(ff=1,gate=1),"H1_raw":load(gate=1),
               "V0_raw":load(ff=1,gate=2),"V1_raw":load(gate=2),
               "V2_raw":load(gate=1),"LINE_EN":load(counter=1,gate=3),
               "RELEASE_CLK":load(ff=4)}
        self.assertEqual(loads["LINE_EN"],44)
        self.assertEqual(loads["RELEASE_CLK"],42)
        self.assertLessEqual(max(loads.values()),50)
        print("Conditional input load proxies pF:",loads)
if __name__=="__main__": unittest.main(verbosity=2)
