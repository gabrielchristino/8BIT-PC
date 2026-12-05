"""Dedicated supervisor screen for the 72-IC ATX candidate.

MIC2790/1/3 DS20007151A pp5-6,13. Reference step at VDD=3.3 V;
no assumption that the 2.2 us bound applies at small overdrive or 5 V.
Do not interpret a static threshold pass as a qualified emergency cut.
"""
from itertools import product
import unittest

FLOOR = 4.75
CEILING = 5.25


def mic_limits(top, bottom=10000., tolerance=.001):
    out = []
    for a, b, threshold, bias in product((1-tolerance,1+tolerance),
            (1-tolerance,1+tolerance),(.396,.404),(-15e-9,15e-9)):
        rt = top*a
        gain = 1 + rt/(bottom*b)
        out.append((threshold*gain+bias*rt,
                    threshold*1.025*gain+bias*rt,
                    threshold*.95*gain+bias*rt,
                    threshold*1.05*gain+bias*rt))
    return (min(x[0] for x in out),max(x[0] for x in out),
            max(x[1] for x in out),min(x[2] for x in out),max(x[3] for x in out))


def max_reaction_us(guaranteed_detection_v, slope_v_us, reserve_v=.010):
    if slope_v_us <= 0 or reserve_v < 0:
        raise ValueError('invalid slope/reserve')
    return max(0.,(guaranteed_detection_v-FLOOR-reserve_v)/slope_v_us)


class SupervisorWindow(unittest.TestCase):
    def test_static_vs_dynamic(self):
        lo,hi,release,step_low,step_high = mic_limits(112000.)
        self.assertAlmostEqual(lo,4.820660141538462)
        self.assertAlmostEqual(hi,4.9395403386586585)
        self.assertAlmostEqual(release,5.0629868051251234)
        self.assertGreater(lo,FLOOR)
        self.assertLess(release+.010,5.10)
        self.assertLess(step_low,FLOOR)
        print('MIC2790_112K_STATIC_AND_STEP',lo,hi,release,step_low,step_high)
        # Raising the threshold cannot make both endpoints of the
        # specified +/-5% step fit inside 4.75..5.25 at threshold corners.
        lower=FLOOR/(.396*.95)
        upper=CEILING/(.404*1.05)
        self.assertGreater(lower,upper)
        print('MIC2790_STEP_GAIN_NO_OVERLAP',lower,upper)
        # This is failure to establish a bound, not proof of actual delay.

    def test_threshold_sweep(self):
        static=bounded=0
        for k in range(1050,1201):
            lo,hi,release,step_low,step_high=mic_limits(k*100.)
            static+=lo>FLOOR and release+.010<5.10
            bounded+=step_low>FLOOR and step_high<CEILING
        self.assertGreater(static,0)
        self.assertEqual(bounded,0)
        print('MIC2790_DIVIDER_SCREEN',151,static,bounded)

    def test_measurement_budget(self):
        # Illustrative *measured/qualified* detection level, not a
        # specification for any particular supervisor. Entire response
        # includes supervisor, U55, CE route and SRAM deselect.
        for v,slope in product((4.80,4.85,4.90),(.001,.01,.05,.1)):
            t=max_reaction_us(v,slope)
            self.assertAlmostEqual(v-t*slope,FLOOR+.010)
            print('LOCAL_CUT_BUDGET_US',v,slope,t)
        self.assertEqual(max_reaction_us(4.75,.01),0.)
        self.assertAlmostEqual(max_reaction_us(4.85,.05),1.8)
        with self.assertRaises(ValueError): max_reaction_us(4.85,0)
        print('BLOCKED actual voltage ramp, overdrive, delay at local rail, startup and POR; no part qualified')


if __name__=='__main__': unittest.main(verbosity=2)
