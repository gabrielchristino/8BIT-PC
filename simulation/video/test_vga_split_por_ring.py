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


# Startup contract only: no clock-gating circuit is implemented or qualified.
def start_trace(arrivals,first=64,edges=12):
    q=SEED
    out=[]
    for k in range(edges):
        q=step(q,tuple(a<first+k*TICK for a in arrivals))
        out.append(q)
    return out

def clock_schedule(transitions,first=64):
    if not transitions or transitions[0]!=(first,1):
        raise ValueError("unexpected first clock edge")
    for i,(t,level) in enumerate(transitions):
        if level!=1-i%2:
            raise ValueError("clock level sequence")
        if i and t-transitions[i-1][0]<7:
            raise ValueError("short clock pulse")
        if i%2==0 and t!=first+i//2*TICK:
            raise ValueError("unexpected clock edge")

def margins(offset_min,offset_max,skew,buf_max,route_max):
    return offset_min-skew-2,TICK-offset_max-13-buf_max-route_max-skew-1

class OppositePhasePOR(unittest.TestCase):
    def test_budget(self):
        self.assertEqual(margins(14,18,3.5,0,5),(8.5,-8.5))
        self.assertEqual(margins(14,18,3.5,10,5),(8.5,-18.5))
        self.assertEqual(margins(14,18,3.5,10,3),(8.5,-16.5))
        self.assertEqual(margins(16,16,3.5,0,5),(10.5,-6.5))
        # U55A -> U55B, when only U55B moves to the falling edge.
        self.assertEqual(14-3.5-13-5-3.5-1,-12)
        # Required launch offset interval with original same-phase skew.
        self.assertEqual((2+3,32-13-5-3-1),(5,10))
        self.assertEqual((2+3,32-13-10-5-3-1),(5,0))
        print("BLOCKER: opposite edge alone does not meet POR or U55 stage setup budget")

    def test_corners(self):
        for name,buf,route_max,counts in (
            ("direct",0,5,(16384,8922,7462)),
            ("split",10,5,(65536,14595,50941)),
            ("split_short",10,3,(65536,22617,42919)),
        ):
            total=safe=late=0
            delays=(0,buf) if buf else (0,)
            for offset,q,ba,bb in product((14,18),(0,13),delays,delays):
                for route in product((0,route_max),repeat=6):
                    for skew in product((-3.5,3.5),repeat=6):
                        a=tuple(offset+q+(ba if i<4 else bb)+route[i]-skew[i] for i in range(6))
                        total+=1
                        self.assertGreaterEqual(min(a),2)
                        good=max(a)<=31
                        safe+=good
                        late+=not good
                        self.assertLessEqual(max(a),63)
                        self.assertEqual(start_trace(a),[expected(k+1) for k in range(12)])
            self.assertEqual((total,safe,late),counts)
            print("OPPOSITE POR",name,total,safe,late)

    def test_start_contract(self):
        for width in (14,16,18):
            transitions=[(64+k*TICK+d,l) for k in range(12) for d,l in ((0,1),(width,0))]
            clock_schedule(transitions)
        for a,ones in (((65,20,20,20,20,20),2),((20,65,20,20,20,20),0)):
            self.assertTrue(all(sum(q[:5])==ones for q in start_trace(a)))
        for bad in ([(32,1),(48,0),(64,1)],[(64,1),(69,0),(96,1)],[(64,1),(80,0),(90,1)]):
            with self.assertRaises(ValueError):
                clock_schedule(bad)
        self.assertEqual(64-(18+13+10+5+3.5)-1,13.5)
        print("PASS ideal delayed-start contract and five negative controls; no clock gate implemented")


class GatedClockContract(unittest.TestCase):
    """Screen a common gated source; latency is not a device simulation."""
    def test_enable_budget(self):
        # No credited minimum enable latency: TI SNAS791D p6 lists
        # only a maximum of five cycles for LMK1C110x enable/disable.
        for name,buf,route_max,counts in (
            ("direct",0,5,((8192,1,-22.5),(8192,8192,9.5),(8192,8192,41.5))),
            ("split",10,5,((32768,1,-32.5),(32768,24809,-.5),(32768,32768,31.5))),
            ("split_short",10,3,((32768,1,-30.5),(32768,32768,1.5),(32768,32768,33.5))),
        ):
            delays=(0,buf) if buf else (0,)
            total=0
            valid=[0,0,0]
            worst=[float("inf")]*3
            for q,ba,bb in product((0,13),delays,delays):
                for route in product((0,route_max),repeat=6):
                    for skew in product((-3.5,3.5),repeat=6):
                        a=tuple(q+(ba if k<4 else bb)+route[k]+skew[k] for k in range(6))
                        total+=1
                        for n in range(3):
                            margin=n*TICK-max(a)-1
                            valid[n]+=margin>=0
                            worst[n]=min(worst[n],margin)
                        self.assertEqual(start_trace(a),[expected(k+1) for k in range(12)])
            got=tuple((total,valid[n],worst[n]) for n in range(3))
            self.assertEqual(got,counts)
            print("GATED POR",name,got)
        # Same envelope at every one of the ten POR sinks, including
        # four non-ring inputs, not a proof of their functional reset.
        self.assertEqual(64-(13+10+5+3.5)-1,31.5)
        self.assertLess(32-(13+10+5+3.5)-1,0)
        self.assertLess(32-(13+10+6+3.5)-1,0)

    def test_common_start_schedule(self):
        # Ideal aligned first edge; sweep zero through five additional
        # periods, NOT a guaranteed minimum or an exact device latency.
        for latency,width in product(range(6),(14,16,18)):
            first=64+latency*TICK
            transitions=[(first+k*TICK+d,l) for k in range(12) for d,l in ((0,1),(width,0))]
            clock_schedule(transitions,first=first)
            self.assertEqual(start_trace((31.5,)*6,first=first),[expected(k+1) for k in range(12)])
        # If enable is immediate, the ring is not guaranteed one-hot.
        for a,ones in (((1,-1,-1,-1,-1,-1),2),((-1,1,-1,-1,-1,-1),0)):
            self.assertEqual(sum(start_trace(a,first=0)[0][:5]),ones)
        with self.assertRaises(ValueError):
            clock_schedule([(64,1),(69,0),(96,1)])
        # Five-cycle disable allowance is not asynchronous write protection.
        self.assertEqual(5*TICK,160)
        print("PASS ideal common start; 18 schedules; brownout write inhibit remains OPEN")


class SelfStartingRing(unittest.TestCase):
    """Ideal binary state screen; no metastability or downstream gating."""
    @staticmethod
    def advance(state, mask=15):
        q, frame = state
        return ((q << 1) & 31) | int((q & mask) == 0), (q >> 4) & 1

    @staticmethod
    def valid(state):
        q, frame = state
        return q != 0 and (q & (q-1)) == 0 and frame == (q & 1)

    def test_all_initial_states(self):
        from collections import Counter
        hist = Counter()
        for q, frame in product(range(32), range(2)):
            state = (q, frame)
            for n in range(6):
                if self.valid(state):
                    break
                state = self.advance(state)
            else:
                self.fail("failed recovery")
            hist[n] += 1
            for _ in range(10):
                self.assertTrue(self.valid(state))
                old = state[0]
                state = self.advance(state)
                self.assertEqual(state[0], ((old << 1) & 31) | (old >> 4))
        self.assertEqual(dict(hist), {0:5, 1:5, 2:10, 3:12, 4:16, 5:16})
        print("PASS 64 binary initial states; ring and FRAME recovery histogram", dict(sorted(hist.items())))

    def test_feedback_dependencies(self):
        good = []
        for mask in range(32):
            seen = {}
            for q in (0,1,2,4,8,16):
                key = q & mask
                seen.setdefault(key, set()).add(int(q in (0,16)))
            if all(len(v) == 1 for v in seen.values()):
                good.append(mask)
        self.assertEqual(good, [15,31])
        for mask in (7,11,13,14):
            omitted = 15 ^ mask
            self.assertEqual(self.advance((omitted,0), mask)[0], (omitted << 1) | 1)
        self.assertEqual(self.advance((16,0),31)[0],0)
        print("PASS all 32 tap subsets; four taps necessary; five feedback mutations detected")

    def test_startup_hazards_and_budget(self):
        hazards = 0
        for q in range(32):
            state = (q,0)
            bad = False
            for _ in range(4):
                q0 = state[0]
                bad |= bool(q0 & 16 and q0 & (q0-1))
                state = self.advance(state)
            hazards += bad
        self.assertEqual(hazards,26)
        self.assertEqual(self.advance((31,0)),(30,1))
        self.assertEqual(self.advance((0,0)),(1,0))
        # Existing documented reference limits, not measured PCB values.
        self.assertEqual(32-13-10.5-10-5-.5-3.5-1,-11.5)
        self.assertEqual(32-13-5-.5-3.5-1,9)
        self.assertLess(32-13-10-5-.5-3.5-1,0)
        print("BLOCKER: 26/32 initial ring states can have PH4 with other phases active; two-gate setup -11.5ns")


def qualified(samples, delay):
    since = None
    out = []
    for t, good in enumerate(samples):
        if not good:
            since = None
        elif since is None:
            since = t
        out.append(since is not None and t-since >= delay)
    return out

def supervisory_sequence(rail5, rail3, d5, d3, dg):
    root = [a and b for a,b in zip(qualified(rail5,d5), qualified(rail3,d3))]
    return root, qualified(root,dg)

class SupervisorStartupContract(unittest.TestCase):
    """Contract after rail fault detection, not an analog supervisor model."""
    def test_detected_rail_faults(self):
        n = starts = 0
        for up5,up3,d5,d3,dg,fault,when,duration in product(
                (0,8),(0,8),(14,24),(14,24),(14,24),
                (1,2,3),(20,70),(1,5)):
            rail5 = [t>=up5 and not(fault&1 and when<=t<when+duration) for t in range(160)]
            rail3 = [t>=up3 and not(fault&2 and when<=t<when+duration) for t in range(160)]
            root, gate = supervisory_sequence(rail5,rail3,d5,d3,dg)
            for t in range(160):
                if not rail5[t] or not rail3[t]:
                    self.assertFalse(root[t] or gate[t])
                if gate[t]:
                    self.assertTrue(t>=dg and all(root[t-dg:t+1]))
                if gate[t] and (t==0 or not gate[t-1]):
                    starts+=1
                    # Abstract first edge, zero credited gate latency.
                    first = t*1000000
                    self.assertEqual(start_trace(((t-dg)*1000000+105,)*6,first=first),
                                     [expected(k+1) for k in range(12)])
            self.assertTrue(gate[-1])
            n+=1
        self.assertEqual((n,starts),(384,576))
        print("SUPERVISOR detected rail profiles",n,"restart events",starts)
        # Missing 3.3V reset channel, premature enable and circular startup.
        a=[True]*100
        b=[True]*60+[False]*40
        root,gate=supervisory_sequence(a,b,14,14,14)
        self.assertFalse(root[60] or gate[60])
        self.assertTrue(qualified(a,14)[60])
        self.assertTrue(root[14] and not gate[14] and gate[28])
        self.assertTrue(qualified(a,14)[14] and not gate[14])
        self.assertFalse(any(qualified([False]*100,14)))

    def test_reference_budgets(self):
        # TPS386000 threshold/timing, HCT14 CL50pF reference, LMK1C110x.
        self.assertEqual([10+4*8,10+4*8,10+2*8],[42,42,26])
        self.assertEqual(2*40+19+5+1,105)
        self.assertEqual(14000000-105,13999895)
        # Optimistic regulator lower limit; no resistor tolerance,
        # transient or monitor assertion latency credited.
        lower=3.135/.396
        upper=(3.3*.985)/(.404+.010)
        self.assertGreater(lower,upper)
        self.assertAlmostEqual(lower,7.9166666667)
        self.assertAlmostEqual(upper,7.8514492754)
        self.assertLess(.396*upper,3.135)
        self.assertGreater(.414*lower,3.3*.985)
        print("BLOCKER exact-divider gain interval",lower,upper)
        # 3.3V gate enable open drain level screen at 10k (1%).
        for v,r in product((3.135,3.465),(9900,10100)):
            self.assertGreater(v-r*50.3e-6,.75*v)
            self.assertLess(.4,.25*v)
            self.assertLess(v/r,0.001)
        # Exploratory SENSE3 monitor of pulled-up 5V POR root.
        rlo=1+99000/15150
        rhi=1+101000/14850
        self.assertGreater(rlo*.396,2.1)
        self.assertLess(rhi*.414,4.75*113850/(113850+10100)-10100*2e-6)
        print("PASS static enable screen; power sequencing and brownout timing OPEN")

if __name__=="__main__": unittest.main(verbosity=2)
