"""Compare two 70-IC raster candidates using TI datasheet limits.

CD74ACT273 SCHS249C pp6-7: setup/hold/removal 2ns, Q max12.3ns,
CI max10pF, CPD max45pF per flip-flop; CL50pF.
CD74ACT161 SCHS298B pp7-8: RCO max15.2ns, LOAD setup5.3ns.
SN74ACT74 SCAS520J pp5-6: Q3..13ns, setup3.5ns.
SN74ACT00 SCAS523F p6: max9.5ns.
SN74ACT08 SCAS535E p5: max10ns.
SN74ACT11 SCAS531E p6: max10.5ns.
SN74ACT244 SCAS517G p6: 1.5..10ns.
Conditions -40..85C, 4.5..5.5V, vendor reference loads.
No guarantee of PCB routing, skew or actual load; explicit reserve.
"""
import unittest

RCO=15.2
Q273,SETUP273,HOLD273=12.3,2,2
Q74,SETUP74=13,3.5
NAND,AND2,AND3=9.5,10,10.5
LOAD_SETUP=5.3
SKEW=(13-3)+(10-1.5)+2.5 # worst both polarities, allocated route skew
RESERVE=1.0

def budgets(route=5,skew=SKEW):
    return {
       "prefix H capture":64-skew-RCO-NAND-2*route-SETUP74-RESERVE,
       "prefix V capture":64-skew-RCO-AND3-2*route-SETUP273-RESERVE,
       "prefix V LOAD":96-skew-max(Q74,Q273)-NAND-AND2-3*route-LOAD_SETUP-RESERVE,
       "flags capture":64-skew-RCO-route-SETUP273-RESERVE,
       "flags H LOAD":96-skew-Q273-NAND-AND2-3*route-LOAD_SETUP-RESERVE,
       "flags V LOAD":96-skew-Q273-max(AND2,AND3)-NAND-AND2-4*route-LOAD_SETUP-RESERVE,
       # Unknown ACT161 ENP setup: budget until edge, not signoff.
       "flags V2 ENP available":96-skew-Q273-3*AND2-4*route-RESERVE,
       "flags capture hold":160-64-skew-HOLD273-RESERVE,
       "flags output hold available":64-skew-RESERVE,
    }

class FlagsBudget(unittest.TestCase):
    def test_path_budgets(self):
        self.assertEqual(SKEW,21)
        b=budgets()
        for name,expected in (("prefix H capture",3.8),("prefix V capture",4.3),
          ("prefix V LOAD",21.2),("flags capture",19.8),("flags H LOAD",21.9),
          ("flags V LOAD",6.4),("flags V2 ENP available",11.7),
          ("flags capture hold",72),("flags output hold available",42)):
            self.assertAlmostEqual(b[name],expected)
        self.assertLess(budgets(route=7)["flags V LOAD"],0)
        self.assertLess(budgets(skew=28)["flags V LOAD"],0)
        for name,value in b.items(): print(f"{name}: {value:.1f}ns")
        print("OPEN: ACT161 ENP setup and LOAD hold not specified; available window is not a guaranteed margin")
    def test_loads(self):
        # Gates/ACT74 8pF proxies, ACT273/ACT161 10pF max, PCB10pF.
        # RST_C drives HS/VS/visible resets and new ACT273 /MR.
        loads={"H_CLK":30,"V_CLK":40,"RELEASE_CLK":36,
               "RST_A_N":40,"RST_B_N":38,"RST_C_N":44,
               "H0_flag":36,"LINE_EN":36,"V_mid_en":28,
               "V_LOAD_N":40,"RCO_to_273":20}
        self.assertLessEqual(max(loads.values()),50)
        self.assertGreater(loads["RST_C_N"]+8,50)
        print("Conditional loads pF",loads)
        print("OPEN: FRAME +1 FF, actual clock/reset fanout and recovery, gate/FF cap proxies and PCB extraction")
        # CPD estimate assumes all eight internal FFs clocked at 6.25 MHz.
        internal_mw=8*45e-12*5**2*6.25e6*1000
        self.assertAlmostEqual(internal_mw,56.25)
        print(f"ACT273 internal CPD budget proxy {internal_mw:.2f}mW at 5V, excludes output loads and input-level ICC")
if __name__=="__main__": unittest.main(verbosity=2)
