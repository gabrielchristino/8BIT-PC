"""Conditional ATX admission timing screen; no metastability or PVT claim."""
from itertools import product
import unittest

FRAME = 160.0
PH2 = 64.0  # relative to FRAME at t=0
SETUP = 4.5  # ACT74 3.5ns + engineering reserve 1ns
HOLD = 2.0   # exploratory hold 1ns + reserve 1ns, not vendor D hold


def capture_options(arrival, phase):
    """Possible first low sample, assuming at most one uncertain edge.

    A transition inside the aperture may be sampled at this or next edge.
    This abstraction does NOT bound metastability resolution in hardware.
    """
    for i in range(5):
        edge = phase + i * FRAME
        if arrival <= edge - SETUP:
            return (edge,)
        if arrival <= edge + HOLD:
            return (edge, edge + FRAME)
    raise ValueError('outside screening horizon')


def budget(phase, skew=21., qmax=13., route=5., gates=2, gate_max=10.):
    if not 0 < phase <= FRAME or min(skew,qmax,route,gates,gate_max)<0:
        raise ValueError('invalid budget')
    # Conservative min clock-to-Q/path = 0. Phase=160 is same-edge.
    return FRAME-phase-skew-qmax-route-gates*gate_max-SETUP, phase-skew-HOLD


def screen():
    result = {name: dict(corners=0, ambiguous=0, extra_max=0, drain_max=0.)
              for name in ('direct','ph2')}
    # Independent illustrative propagation maxima, min=0; not actual
    # pulse detection or correlated silicon. Long/captured warning only.
    for h1,h2,q,g,route,offset in product((0.,40.),(0.,40.),(0.,13.),
                                          (0.,10.),(0.,5.),range(160)):
        raw = offset + .5
        arrival = raw + min(h1+h2,h1+q)+g+route
        # Direct uses a common late-path bound of two more gates
        # (admission AND plus existing TAG_PENDING AND). Request input
        # has one gate; this is a conservative shared arrival abstraction.
        # For the retimed variant the post-PH2 path is covered by budget().
        for name,phase,delay in (('direct',FRAME,2*g),('ph2',PH2,0.)):
            s = result[name]
            choices = capture_options(arrival+delay,phase)
            s['corners'] += 1
            s['ambiguous'] += len(choices)>1
            for first in choices:
                qualified = first if name=='direct' else first + FRAME-PH2
                extra = sum(raw < edge < qualified for edge in (160.,320.,480.,640.))
                drain = qualified + FRAME - raw
                s['extra_max'] = max(s['extra_max'],extra)
                s['drain_max'] = max(s['drain_max'],drain)
    return result


class PhaseQualification(unittest.TestCase):
    def test_aperture(self):
        self.assertEqual(capture_options(59.5,64.),(64.,))
        self.assertEqual(capture_options(60.,64.),(64.,224.))
        self.assertEqual(capture_options(66.,64.),(64.,224.))
        self.assertEqual(capture_options(66.5,64.),(224.,))

    def test_budget(self):
        self.assertEqual(budget(PH2),(32.5,41.))
        self.assertLess(budget(FRAME)[0],0)  # same-edge negative
        self.assertLess(budget(PH2,route=40.)[0],0)
        self.assertLess(budget(PH2,skew=70.)[1],0)
        print('ATX_PHASE_BUDGET setup_hold_ns',budget(PH2))

    def test_screen(self):
        s=screen()
        print('ATX_PHASE_SCREEN',s)
        for row in s.values():
            self.assertEqual(row['corners'],5120)
            self.assertGreater(row['ambiguous'],0)
        self.assertEqual(s['direct']['extra_max'],1)
        self.assertEqual(s['ph2']['extra_max'],2)
        self.assertLessEqual(s['ph2']['drain_max'],500.)
        self.assertGreater(s['ph2']['drain_max'],s['direct']['drain_max'])


if __name__=='__main__':
    unittest.main(verbosity=2)
