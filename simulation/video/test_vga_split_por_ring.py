"""Screen POR distribution into the 5-state phase ring and FRAME FF.

TI CDC328A SCAS327B pp4-5: same-phase output skew 0.5ns, reference
CL50pF + 500ohm and pulse generator <=10MHz. Not a measured PCB bound.
TI SN74ACT74 SCAS520J pp5-6: rising Q 4..13ns, falling Q 3..11.5ns,
data setup 3.5ns, PRE/CLR inactive setup 0ns; 1ns engineering guard
after edge used conservatively. ACT244 1.5..10ns from existing audit.
No transistor model, metastability, or full CPU reset equivalence.
"""
import unittest
from itertools import product

TICK=32
SEED=(1,0,0,0,0,0)
Q_RISE_MIN,Q_MAX=4,13
BUF_MIN,BUF_MAX=1.5,10
CDC_SKEW=.5
RESERVE=1
EDGE_GUARD=1

def envelope(buffered,clock_route=2.5,reset_route=5):
    # relative U55B capture clock vs each U1/U2/U3 master clock.
    # Route allowances unextracted; reset propagation min deliberately zero.
    skew=CDC_SKEW+clock_route
    first=Q_RISE_MIN+(BUF_MIN if buffered else 0)-skew
    last=Q_MAX+(BUF_MAX if buffered else 0)+reset_route+skew
    return first-EDGE_GUARD-RESERVE,TICK-last-RESERVE

def step(q,released):
    d=(q[4],q[0],q[1],q[2],q[3],q[4])
    return tuple(d[i] if released[i] else SEED[i] for i in range(6))

def trace(arrivals,edges=12):
    q=SEED
    out=[]
    for k in range(edges):
        t=k*TICK
        q=step(q,tuple(a<t for a in arrivals))
        out.append(q)
    return out

def expected(k):
    # reset remains asserted at edge 0, then PH1 at edge 1.
    phase=k%5
    return tuple(int(i==phase) for i in range(5))+(int(k>0 and phase==0),)

class PhaseReset(unittest.TestCase):
    def test_budget(self):
        direct=envelope(False)
        split=envelope(True)
        tighter=envelope(True,reset_route=3)
        self.assertEqual(direct,(-1,10))
        self.assertEqual(split,(.5,0))
        self.assertEqual(tighter,(.5,2))
        self.assertLess(envelope(True,clock_route=3.5)[1],0)
        # Same-clock ring FF data feedback (min falling Q 3ns).
        # This is separate from POR and not helped by buffering POR.
        hold=3-CDC_SKEW-2.5-1-RESERVE
        self.assertEqual(hold,-2)
        print("Conditional POR direct / split / split shorter reset route:",direct,split,tighter)
        print("Conditional ring data hold with allocated 2.5ns clock route skew:",hold)
        print("BLOCKER: direct POR driver 90pF proxy exceeds 50pF reference; split POR has zero setup reserve beyond allocated 1ns")
        print("OPEN: reference loads, CDC output load mismatch and actual phase-ring data/clock skew")

    def test_event_envelope(self):
        # Group A (U1/U2), group B (U3), independent 0/5ns per-pin reset
        # route delays, independent per-pin +/-3ns relative clock skew.
        # Correlated group delays, then intentionally independent endpoints.
        n=0
        for q,ba,bb in product((4,13),(1.5,10),(1.5,10)):
            for route in product((0,5),repeat=6):
                for skew in product((-3,3),repeat=6):
                    arrivals=tuple(q+(ba if i<4 else bb)+route[i]-skew[i] for i in range(6))
                    self.assertGreater(min(arrivals),0)
                    self.assertLess(max(arrivals),TICK)
                    self.assertEqual(trace(arrivals),[expected(k) for k in range(12)])
                    n+=1
        self.assertEqual(n,32768)
        print("PASS",n,"bounded split POR profiles,",n*12,"ring/FRAME edges")
        print("Functional event model assumes all reset transitions outside sampling aperture; not proof of electrical margins")

    def test_negative(self):
        # At first eligible edge t=32, if only one of PH0/PH1 is
        # released, the ring loses or duplicates the circulating token.
        all_early=(20,)*6
        for arrivals,ones in (((33,20,20,20,20,20),2),
                              ((20,33,20,20,20,20),0)):
            got=trace(arrivals)
            self.assertEqual(sum(got[1][:5]),ones)
            self.assertTrue(all(sum(q[:5])==ones for q in got[1:]))
            self.assertNotEqual(got,trace(all_early))
        # FRAME held one entire revolution: ring one-hot but missing frame.
        late_frame=(20,20,20,20,20,161)
        got=trace(late_frame)
        self.assertEqual(got[5][:5],expected(5)[:5])
        self.assertNotEqual(got[5][5],expected(5)[5])
        self.assertLess(envelope(True,reset_route=6)[1],0)
        print("PASS duplicate token, lost token, missed FRAME and late-route negative controls")


class ZeroMinimumPOR(unittest.TestCase):
    def test_zero_minimum_guard(self):
        # Independent corners, not a statistical model or a physical bound.
        for name, buffered, route_max, counts in (
            ('direct', False, 5, (8192, 4825, 3367, 0)),
            ('split', True, 5, (32768, 24809, 7959, 0)),
            ('split_short', True, 3, (32768, 21824, 10944, 0)),
        ):
            total = safe = early = late = 0
            delays = (0, 10) if buffered else (0,)
            for q, ba, bb in product((0, 13), delays, delays):
                for route in product((0, route_max), repeat=6):
                    for skew in product((-3, 3), repeat=6):
                        a = tuple(q+(ba if i<4 else bb)+route[i]-skew[i]
                                  for i in range(6))
                        total += 1
                        e, l = min(a)<2, max(a)>31
                        early += e
                        late += l
                        if not (e or l):
                            safe += 1
                            self.assertEqual(trace(a), [expected(k) for k in range(12)])
            self.assertEqual((total, safe, early, late), counts)
            self.assertGreater(early, 0)
            print('ZERO_MIN POR', name, total, safe, early, late)
        # With a zero launch delay and opposite clock skew, release
        # may straddle the launch edge itself, not just the next edge.
        for a, ones in (((3,-3,3,3,3,3),2), ((-3,3,3,3,3,3),0)):
            got=trace(a)
            self.assertTrue(all(sum(q[:5])==ones for q in got))
        self.assertEqual(trace((2,31,2,31,2,31)), [expected(k) for k in range(12)])
        self.assertNotEqual(trace((33,20,20,20,20,20)), [expected(k) for k in range(12)])
        print('PASS zero-min aperture boundary and launch-edge token-loss/duplication controls; POR NOT qualified')

if __name__=="__main__": unittest.main(verbosity=2)
