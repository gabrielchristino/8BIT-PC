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


def divider_limits(top, bottom, tolerance):
    falling, rising = [], []
    for a,b,threshold,leak in product((1-tolerance,1+tolerance),
                                       (1-tolerance,1+tolerance),
                                       (.396,.404),(-25e-9,25e-9)):
        rt=top*a
        gain=1+rt/(bottom*b)
        falling.append(threshold*gain+leak*rt)
        rising.append((threshold+.010)*gain+leak*rt)
    return min(falling),max(falling),max(rising)

class RailClockAndMemoryScreen(unittest.TestCase):
    def test_thresholds(self):
        lo,hi,release=divider_limits(66000,10000,.01)
        self.assertAlmostEqual(lo,2.9562120445544555)
        self.assertAlmostEqual(hi,3.1259331666666665)
        self.assertAlmostEqual(release,3.2032665)
        self.assertGreater(lo,2.7)
        self.assertLess(release,3.2505)
        self.assertLess(lo,3.135)  # does NOT qualify LMK at nominal 3.3V
        self.assertLess(4.50,4.75) # MCP100-475 worst trip vs CDC
        self.assertGreater(4.75/.396,.4/.396)
        self.assertGreater(4.75*.414/.396,4.95)
        lo5,hi5,release5=divider_limits(111000,10000,.001)
        self.assertAlmostEqual(lo5,4.780045357417583)
        self.assertAlmostEqual(hi5,4.900155552777777)
        self.assertAlmostEqual(release5,5.021377775)
        self.assertGreater(lo5,4.75)
        self.assertLess(release5,5.1*.99)
        self.assertLess(5.1*1.01,5.25)
        self.assertLess(divider_limits(111000,10000,.01)[0],4.75)
        print("STATIC RAIL screen",lo,hi,release,lo5,hi5,release5)

    def test_clock_interface(self):
        self.assertLess(.9*3.3,5/2+1)
        for v in (2.7,3.135,3.3,3.465):
            self.assertGreater(.9*v,v/2+1)
            self.assertLess(.1*v,v/2-1)
            self.assertGreater(v-.5,2)
        self.assertLess(.5,.8)
        self.assertLess(3.3,5) # forbidden split direction VDDI < VDDC
        self.assertLess(20,32)
        self.assertGreater(175,32)
        counts=[]
        for gate_max,mux_max in ((0,10),(10,8)):
            n=good=0
            worst=float("inf")
            for width,gr,gf,mr,mf,cdc in product((14.4,16,17.6),
                    tuple(sorted({0,gate_max})),tuple(sorted({0,gate_max})),
                    (0,mux_max),(0,mux_max),(-1,1)):
                high=width+gf-gr+mf-mr+cdc
                m=min(high,32-high)
                n+=1
                good+=m>=7
                worst=min(worst,m)
            counts.append((n,good,round(worst,1)))
        self.assertEqual(counts,[(24,16,3.4),(96,64,-4.6)])
        print("PULSE screen",counts)

    def test_memory_inhibit(self):
        def mode(ce_n,oe_n,we_n):
            return "off" if ce_n else "write" if not we_n else "read" if not oe_n else "idle"
        for power,ready,oe,we in product((0,1),repeat=4):
            ce=int(not(power and ready))
            self.assertEqual(mode(ce,oe,we),mode(0,oe,we) if power and ready else "off")
        self.assertEqual(mode(0,1,0),"write")
        self.assertEqual(mode(1,1,0),"off")
        # CE can terminate an already active write. No atomicity promise.
        def write_valid(ce_end):
            end=min(32,ce_end)
            return end>=10 and end>=9 and end-4>=9
        self.assertFalse(write_valid(8))
        self.assertFalse(write_valid(12))
        self.assertTrue(write_valid(13))
        self.assertTrue(write_valid(32))
        lo5=divider_limits(111000,10000,.001)[0]
        # Hypothetical total reaction budget, NOT a guaranteed supervisor delay.
        reaction_us=10.052
        good=[]
        for slope in (.001,.002,.003,.01,.02,.03,.1):
            after=lo5-slope*reaction_us
            good.append((after>=4.75,after>=4.50))
        self.assertEqual(good,[(True,True),(True,True),(False,True),
                              (False,True),(False,True),(False,False),(False,False)])
        print("BROWNOUT conditional slope screen",good)
        print("BLOCKER: no guaranteed assertion latency or in-flight write integrity")


class ActClockFanoutScreen(unittest.TestCase):
    def test_loads(self):
        groups=(5,3,5,5,1)
        self.assertEqual(sum(groups),19)
        self.assertEqual(tuple(10+8*n for n in groups),(50,34,50,50,18))
        self.assertEqual(5*2.5+5,17.5)
        self.assertGreater(17.5,15)
        self.assertLess(8+5,15)
        self.assertEqual(5*8+10,50)
        self.assertEqual(max(10+10*n for n in groups),60)
        self.assertAlmostEqual((6*45+202+22.5)*1e-12*25*31.25e6,.386328125)
    def test_pulses(self):
        results=[]
        for stages,minimum in product((1,2),(1.5,0)):
            total=good=0
            worst=float("inf")
            for width,*ds in product((14.4,16,17.6),*((minimum,10),)*(2*stages),(-1,1)):
                d,route=ds[:-1],ds[-1]
                high=width+sum(d[1::2])-sum(d[::2])+route
                margin=min(high,32-high)-7
                total+=1
                good+=margin>=0
                worst=min(worst,margin)
            results.append((total,good,round(worst,1)))
        self.assertEqual(results,[(24,18,-2.1),(24,16,-3.6),(96,60,-10.6),(96,52,-13.6)])
        print("ACT244 pulse corner screen",results)
    def test_cross_branch(self):
        def margins(qmin,spread):
            return qmin-.5-spread-2,32-13-5-.5-spread-3.5-1
        self.assertEqual(margins(3,.5),(0,8.5))
        self.assertEqual(margins(3,8.5),(-8,.5))
        self.assertEqual(margins(0,10),(-12.5,-1))
        self.assertEqual(margins(3,0),(.5,9))
        # Common predriver cancels for a given edge, but does not
        # repair branch skew or duty-cycle distortion.
        for common,a,b in product((0,10),repeat=3):
            self.assertEqual((common+b)-(common+a),b-a)
        print("BLOCKER: ACT244 cross-branch hold and pulse budgets not closed")


class NativeDipClockTreeScreen(unittest.TestCase):
    def test_cd74act244e_clock_tree(self):
        # U58 replacement only, no schematic change. TI SCHS287C
        # pp8-9: CD74ACT244E at 5V, CL50pF, tr/tf3ns,
        # tPLH/tPHL 2.5..8.7ns (-40..85C), CI max10pF.
        # Keep oscillator's existing 15pF reference load and
        # 31.25MHz. The 50pF buffer load is a test reference,
        # not an absolute rating. No inference of channel skew.
        ring=tuple(("U"+str(r),p) for r,p in
                   ((1,3),(1,11),(2,3),(2,11),(3,3)))
        frame=("U3",11)
        capture=(("U5",3),("U5",11),("U6",3),("U6",11),
                 ("U7",3),("U9",11),("U55",11))
        sram=(("U45",3),("U46",3),("U46",11),("U47",3),
              ("U9",3),("U55",3))
        original=set(ring+(frame,)+capture+sram)
        self.assertEqual(len(original),19)
        # Four leaves fit behind ONE predriver at 10pF/input and
        # 10pF route. Keep ring feedback together, capture U55A/B
        # on same physical output, no parallel driver outputs.
        groups=(ring,capture[:5],sram[:5],
                (frame,capture[5],capture[6],sram[5]))
        def validate(groups):
            flat=tuple(p for g in groups for p in g)
            if len(flat)!=len(set(flat)) or set(flat)!=original:
                raise ValueError("clock endpoint conservation")
            if not any(set(ring)<=set(g) for g in groups):
                raise ValueError("split ring feedback")
            if not any({("U55",3),("U55",11)}<=set(g) for g in groups):
                raise ValueError("split POR stages")
            return tuple(10+8*len(g) for g in groups)
        self.assertEqual(validate(groups),(50,50,50,42))
        with self.assertRaisesRegex(ValueError,"conservation"):
            validate((groups[0][:-1],*groups[1:]))
        with self.assertRaisesRegex(ValueError,"split ring"):
            validate((groups[0][:-1]+(groups[3][0],),
                      *groups[1:3],(groups[0][-1],)+groups[3][1:]))
        with self.assertRaisesRegex(ValueError,"split POR"):
            validate((groups[0],groups[1],
                      groups[2][:-1]+(groups[3][-1],),
                      groups[3][:-1]+(groups[2][-1],)))
        # A common output for all six ring+FRAME FFs would remove
        # that inter-output skew, but exceeds the 50pF reference
        # with 8pF/sink and 10pF routing allocation.
        self.assertEqual(10+8*6,58)
        self.assertLessEqual(10+6*6,50) # conditional lower load
        # One stage: four inputs maximum 40pF + 5pF route.
        # Two stages: oscillator sees one input; predriver sees
        # four inputs plus 10pF, exactly the reference limit.
        self.assertEqual(5+4*10,45)
        self.assertGreater(45,15)
        self.assertEqual(5+10,15)
        self.assertEqual(10+4*10,50)
        self.assertGreater(10+5*10,50)
        self.assertEqual(max(10+10*len(g) for g in groups),60)
        # Common predriver does not cancel duty distortion.
        # Reuse the historical pulse requirement of 7ns and
        # +/-1ns routing/duty perturbation. Independent extrema
        # at 50pF are a pessimistic screen, not measured skew.
        results=[]
        for stages in (1,2):
            total=good=0
            worst=float("inf")
            for width,*ds in product((14.4,16,17.6),
                                      *((2.5,8.7),)*(2*stages),(-1,1)):
                delays,route=ds[:-1],ds[-1]
                high=width+sum(delays[1::2])-sum(delays[::2])+route
                margin=min(high,32-high)-7
                total+=1
                good+=margin>=0
                worst=min(worst,margin)
            results.append((total,good,round(worst,3)))
        self.assertEqual(results,[(24,24,0.2),(96,84,-6)])
        # Two equal worst-case duty-distortion allocations of
        # 3.2ns are necessary for this symmetric allocation,
        # and sufficient for the pulse-only arithmetic.
        self.assertAlmostEqual((14.4-7-1)/2,3.2)
        self.assertGreaterEqual(14.4-2*3.1-1,7)
        self.assertLess(14.4-2*3.3-1,7)
        # FRAME remains on another output. Holding the reference
        # local skew and Qmin=3, only 0.5ns remains for channel
        # skew after guard+reserve=2ns; 6.2ns is not a guaranteed
        # intra-chip skew, but an uncorrelated sensitivity bound.
        self.assertAlmostEqual(3-.5-2,.5)
        self.assertLess(3-.5-(8.7-2.5)-2,0)
        print("NATIVE DIP CLOCK TREE groups/load",tuple(map(len,groups)),
              validate(groups),"XO direct/two-stage pF",45,15,
              "predriver pF",50)
        print("NATIVE DIP CLOCK TREE pulse corners",results,
              "max equal duty distortion per stage ns",3.2)
        print("OPEN U58: actual XO slew at load, buffer SSO/branch "
              "skew and pulse shape, layout, POR and CPU/SRAM "
              "integration; no CD74ACT244E promotion")


class HighDriveOscillatorDipScreen(unittest.TestCase):
    def test_single_stage_high_drive_xo(self):
        # Abracon ACO family datasheet rev 01.20.16 pp1-2
        # https://abracon.com/Oscillators/ACO.pdf
        # 4.5..5.5V, option L -40..85C, C +/-50ppm,
        # S 45/55 or T1 47.5/52.5%, 50pF option 25..100MHz,
        # tr/tf max10ns at 50pF. Exact 31.25MHz combination,
        # availability and joint options NOT confirmed by vendor.
        # Compare to CD74ACT244E timing at 3ns input edges.
        # ACO family can drive four 10pF inputs plus 5pF route;
        # SG-8101CA existing 15pF reference cannot.
        self.assertLessEqual(4*10+5,50)
        self.assertGreater(4*10+5,15)
        self.assertLessEqual(4*10+10,50)
        self.assertGreater(4*10+15,50)
        self.assertGreater(10,3) # incompatible timing fixture
        self.assertGreater(.9*4.5,2)
        self.assertLess(.1*5.5,.8)
        # Keep all six ring+FRAME FFs on one output (no inter-output
        # skew on this path), U55 A/B on another common output.
        # Historical 19 endpoints from rev10_master_clock_reuse.py.
        # Separate hypothesis, no new netlist or changed clock phase.
        ring_frame=(("U1",3),("U1",11),("U2",3),("U2",11),
                    ("U3",3),("U3",11))
        capture=(("U5",3),("U5",11),("U6",3),("U6",11),("U7",3))
        sram=(("U45",3),("U46",3),("U46",11),("U47",3))
        other=(("U9",3),("U9",11),("U55",3),("U55",11))
        groups=(ring_frame,capture,sram,other)
        flat=[pin for group in groups for pin in group]
        self.assertEqual(len(flat),19)
        self.assertEqual(len(set(flat)),19)
        def max_load(c,route):
            return max(route+c*len(g) for g in groups)
        for c in (3,6,8,10):
            for route in (5,10,15):
                print("HIGH DRIVE XO CONDITIONAL leaf load",c,route,
                      max_load(c,route),max_load(c,route)<=50)
        self.assertEqual(max_load(8,10),58)
        self.assertEqual(max_load(6,10),46)
        self.assertAlmostEqual((50-10)/6,6.666666666666667)
        # At a single stage use ACT244E independent delay extrema
        # from the 50pF/3ns fixture. Add an independent hypothetical
        # uncertainty in pulse-width distortion due to slower XO
        # edges and threshold definition, NOT a measured bound.
        # ACO symmetry reference is VDD/2 (HCMOS) or 1.4V (TTL);
        # neither implies identical receiver edge times automatically.
        results=[]
        for symmetry in (.45,.475):
            for extra in (0,.5,1,2,3):
                margins=[]
                for ppm,duty,rise,fall,route,err in product(
                        (-50,50),(symmetry,.5,1-symmetry),(2.5,8.7),
                        (2.5,8.7),(-1,1),tuple(sorted({-extra,extra}))):
                    period=32/(1+ppm*1e-6)
                    high=period*duty+fall-rise+route+err
                    margins.append(min(high,period-high)-7)
                results.append((symmetry,extra,len(margins),
                                sum(m>=0 for m in margins),
                                round(min(margins),3)))
        expected=[(0.45,0,48,48,0.199),
                  (0.45,0.5,96,92,-0.301),
                  (0.45,1,96,92,-0.801),
                  (0.45,2,96,88,-1.801),
                  (0.45,3,96,84,-2.801),
                  (0.475,0,48,48,0.999),
                  (0.475,0.5,96,96,0.499),
                  (0.475,1,96,94,-0.001),
                  (0.475,2,96,88,-1.001),
                  (0.475,3,96,82,-2.001)]
        self.assertEqual(results,expected)
        for row in results:
            print("HIGH DRIVE XO CONDITIONAL pulse",row)
        self.assertGreater(results[5][-1],results[0][-1])
        self.assertLess(results[7][-1],0)
        self.assertLess(results[-1][-1],0)
        print("PASS high-drive oscillator comparison; no qualified part")
        print("OPEN exact 31.25MHz PTH oscillator, joint options, "
              "10ns slew vs 3ns buffer fixture, load, cross-branch "
              "PC/KSEL/SRAM/POR timing and physical qualification")


def precise_monitor_limits(top, bottom, tolerance):
    falling, rising = [], []
    for a,b,v,i in product((1-tolerance,1+tolerance),
                           (1-tolerance,1+tolerance),
                           (1.15*.99,1.15*1.01),(-1e-7,1e-7)):
        rt=top*a
        gain=1+rt/(bottom*b)
        falling.append(v*gain+i*rt)
        rising.append(v*1.00825*gain+i*rt)
    return min(falling),max(falling),max(rising)

def lmk_rc_margin(r,c,width):
    # Hypothetical linear lumped RC, not the LMK IBIS or a bound.
    from math import exp, log, inf
    tau=r*c*1e-3
    a,b=exp(-width/tau),exp(-(32-width)/tau)
    high,low=2.8,.2
    start=(low*(1-b)+b*high*(1-a))/(1-a*b)
    end=high+(start-high)*a
    if start>.8 or end<2:
        return -inf
    tr=tau*log((high-start)/(high-2))
    tf=tau*log((end-low)/(.8-low))
    return min(width-tr,32-width-tf)-7

class DedicatedFanoutScreen(unittest.TestCase):
    def test_interface_and_distribution(self):
        self.assertAlmostEqual(2.8-2,.8)
        self.assertAlmostEqual(.8-.2,.6)
        self.assertGreater(5,3.6)  # external 5V clock cannot connect directly
        six=(5,5,5,2,1,1)
        eight=(5,1,2,2,3,2,2,2)
        for groups in (six,eight):
            self.assertEqual(sum(groups),19)
            self.assertEqual(max(10+8*n for n in groups),50)
            self.assertEqual(max(10+10*n for n in groups),60)
        self.assertEqual(sum(10+8*n for n in six),212)
        self.assertEqual(sum(10+8*n for n in eight),232)
        # Conditional comparison, only if skew can be reproduced at loads.
        self.assertAlmostEqual(3-.5-.055-2,.445)
        self.assertLess(0-.5-.055-2,0)
        print("LMK DC margin high/low 0.8/0.6V; actual load skew OPEN")

    def test_rc_sensitivity(self):
        rows=[]
        for c in (18,26,34,50,60):
            vals=[lmk_rc_margin(r,c,w) for r,w in product(
                    (35,50,75,100),(14.4,16,17.6))]
            rows.append((c,len(vals),sum(v>=0 for v in vals),round(min(vals),3)))
        self.assertEqual(rows,[(18,12,12,4.761),(26,12,12,3.59),
                               (34,12,12,2.433),(50,12,12,.210),
                               (60,12,11,-1.099)])
        self.assertLess(lmk_rc_margin(100,60,17.6),0)
        print("LMK hypothetical RC pulse margin",rows)

    def test_precise_supervisors(self):
        a=precise_monitor_limits(30100,10000,.001)
        b=precise_monitor_limits(17650,10000,.001)
        self.assertAlmostEqual(a[0],4.555531086923078)
        self.assertAlmostEqual(a[2],4.706110306620371)
        self.assertAlmostEqual(b[0],3.14217437489011)
        self.assertAlmostEqual(b[2],3.243947590717593)
        self.assertGreater(a[0],4.5)
        self.assertLess(a[2],4.75)
        self.assertGreater(b[0],3.135)
        self.assertLess(b[2],3.2505)
        for top,floor,ceiling in ((30100,4.5,4.75),(17650,3.135,3.2505)):
            lo,_,hi=precise_monitor_limits(top,10000,.01)
            self.assertTrue(lo<floor or hi>ceiling)
        # 10us is an illustration, not a specified maximum delay.
        self.assertLess(b[0]-.001*10,3.135)
        print("TPS389001 static screen",a,b,"brownout reaction OPEN")


def hold_up_cap_uf(trip,floor,current_a,reaction_us,reserve_v):
    # Constant-current, isolated rail; effective C, not nameplate C.
    headroom=trip-floor-reserve_v
    if headroom<=0:
        return None
    return current_a*reaction_us/headroom

class PowerFailHoldUp(unittest.TestCase):
    def test_capacitor_budget(self):
        self.assertAlmostEqual(hold_up_cap_uf(4.6,4.5,.1,10,0),10)
        self.assertIsNone(hold_up_cap_uf(4.5,4.5,.1,10,0))
        self.assertIsNone(hold_up_cap_uf(3.142174,3.135,.1,10,.01))
        rails=(("existing MCP100 -> SRAM",4.5,4.5),
               ("precise 5V -> SRAM only",precise_monitor_limits(30100,10000,.001)[0],4.5),
               ("5.1V concept -> CDC",divider_limits(111000,10000,.001)[0],4.75),
               ("3.3V concept -> LMK",precise_monitor_limits(17650,10000,.001)[0],3.135))
        for label,trip,floor in rails:
            rows=[]
            for current,latency,reserve in product((.1,.25,.5),(10.052,20.052,50.052),(0,.01,.025)):
                c=hold_up_cap_uf(trip,floor,current,latency,reserve)
                rows.append((current,latency,reserve,None if c is None else round(c,3)))
                if c is not None:
                    self.assertGreaterEqual(trip-current*latency/c-reserve+1e-12,floor)
                    self.assertLess(trip-current*latency/(c*.9)-reserve,floor)
            print("HOLD_UP effective uF hypothetical",label,rows)
        print("BLOCKED: source isolation, guaranteed latency, maximum current, effective capacitance and rail sequencing unknown")


def sram_cut_order(ce,por,run,write_clear,store_clear,store_hiz,ce_route,
                   por_route,run_route,we_route,oe_route,dq_route,age):
    """Stopped clock, active write at raw supervisor assertion t=0.
    Independent delays are sensitivity assumptions, not guaranteed bounds.
    Address stable; data becomes valid 4ns after write starts. No subsequent
    clock/derived edge, no out-of-rail behavior modeled.
    """
    ce_high=ce+ce_route
    run_low=por+por_route+run+run_route
    we_high=run_low+write_clear+we_route
    # U42 ACT574 /OE is released through U46A's /Q.
    # Earliest data release may precede full high impedance; zero lower
    # bound on the delay from OE change to loss of valid drive.
    data_lost=run_low+store_clear+oe_route+store_hiz+dq_route
    end=min(ce_high,we_high)
    return {
        "end_ns":end,
        "data_hold_guard_ns":data_lost-end-1,
        "pulse_margin_ns":age+end-9,
        "address_and_ce_margin_ns":age+end-10,
        "data_setup_margin_ns":age+end-4-9,
    }

class ComplementaryCeTiming(unittest.TestCase):
    def test_stopped_clock_active_write(self):
        # /Q and Q change from same asynchronous CLR but their delay
        # correlation is unknown, particularly with 20/90pF proxy loads.
        # Do not transfer reference-load propagation maxima to the PCB.
        count=0
        counts={}
        worst={}
        for ff_min in (0,3):
            for age in (0,8,16):
                good=0
                minima={}
                for ds in product((ff_min,20),repeat=5):
                    for hz,*routes in product((0,12),(0,2),(0,5),(0,2),(0,1),(0,1),(0,1)):
                        m=sram_cut_order(*ds,hz,*routes,age)
                        good+=all(v>=0 for k,v in m.items() if k!="end_ns")
                        for k,v in m.items():
                            if k!="end_ns":
                                minima[k]=min(minima.get(k,float("inf")),v)
                        count+=1
                counts[ff_min,age]=good
                worst[ff_min,age]=minima
        self.assertEqual(count,24576)
        self.assertTrue(all(0<n<4096 for n in counts.values()))
        self.assertTrue(all(m["data_hold_guard_ns"]<0 for m in worst.values()))
        # Early deselect preserves address containment but can truncate an
        # in-progress write below required pulse/data setup.
        early=sram_cut_order(0,20,20,20,20,0,0,0,0,0,0,0,0)
        self.assertEqual(early["end_ns"],0)
        self.assertLess(early["data_setup_margin_ns"],0)
        # Late CE and WE, early POR/RUN/OE: loss of store before end.
        late=sram_cut_order(20,0,0,20,0,0,2,0,0,1,0,0,16)
        self.assertLess(late["data_hold_guard_ns"],0)
        # Mature write with CE first and store remaining driven.
        safe=sram_cut_order(3,20,20,20,20,0,0,0,0,0,0,0,16)
        self.assertTrue(all(v>=0 for k,v in safe.items() if k!="end_ns"))
        print("POR /CE stopped-clock write screen",count,"conditional cases")
        for key in sorted(counts):
            print("CE_CUT",key,counts[key],"/4096",worst[key])
        print("BLOCKED: ordering of complementary outputs and data release not guaranteed; interrupted write may be invalid")

    def test_first_access_ce_release(self):
        # Conditional: first FRAME can be arbitrarily soon after Q rises,
        # next FRAME is >=160ns later. U8 samples RUN only on next FRAME.
        # This is ONLY the CE access contribution, not address/OE readiness.
        minima=[]
        for period in (160,32):
            rows=[]
            for ce,q,route,first_frame in product((0,20),(0,20),(0,5),(0,32)):
                ce_valid=ce+route
                earliest_run=q+first_frame+period
                rows.append(earliest_run-ce_valid-15-1)
            minima.append(min(rows))
        self.assertEqual(minima,[119,-9])
        print("CE_RELEASE conditional margin normal FRAME / malformed early FRAME:",minima)
        print("OPEN: POR ring startup, actual output delays, address/OE validity and receiver timing")

def reservoir_budget(source_min,warning_min,warning_max,cutoff,current,
                     latency_us,esr,efficiency,regulated):
    """Conditional capacitor sizing, not a supply design.
    Warning monitors the isolated reservoir, before its load path.
    25mV input allocation; output of a regulator must stay independently
    within its specified rail budget. ESR is an additional sag allowance.
    """
    if not (0<efficiency<=1 and current>0 and latency_us>0 and esr>=0):
        raise ValueError("invalid reservoir assumptions")
    if source_min-.025<=warning_max or warning_min>warning_max:
        return None
    t=latency_us+.320+1.0  # logical drain plus illustrative engineering guard
    if regulated:
        power=5.151*current/efficiency
        worst_current=power/cutoff
        floor=cutoff+worst_current*esr
        if warning_min<=floor:
            return None
        c=2*power*t/(warning_min**2-floor**2)
    else:
        floor=cutoff+current*esr
        if warning_min<=floor:
            return None
        c=current*t/(warning_min-floor)
    return c

class EarlyWarningReservoir(unittest.TestCase):
    def test_source_architecture(self):
        # Existing CDC requires 4.75V; 5.1V precision-monitor concept
        # can assert as high as 4.900156V. Reserve 25mV ABOVE this.
        _,emergency_max,release=divider_limits(111000,10000,.001)
        floor=emergency_max+.025
        self.assertGreater(floor,4.75)
        self.assertGreater(5.049-.025,release)
        self.assertLess(5.151+.025,5.25)
        profiles=(
            ("USB_5V_CDC",4.75,4.95,4.99,floor,False),
            ("regulated_5p1_direct",5.049,4.95,4.99,floor,False),
            ("9V_upstream",8.55,7.5,8.0,6.,True),
            ("12V_upstream",11.4,10.,10.5,6.,True),
        )
        for name,src,lo,hi,cut,reg in profiles:
            rows=[]
            for i,t,r in product((.1,.25,.5),(10.,20.,50.),(.02,.05,.1)):
                c=reservoir_budget(src,lo,hi,cut,i,t,r,.8,reg)
                rows.append((i,t,r,c))
                if c is None:
                    continue
                if reg:
                    p=5.151*i/.8
                    limit=cut+p/cut*r
                    end=(lo**2-2*p*(t+1.32)/c)**.5
                    self.assertAlmostEqual(end,limit)
                    self.assertLess(.9*c*(lo**2-limit**2)/(2*p),t+1.32)
                else:
                    limit=cut+i*r
                    self.assertAlmostEqual(lo-i*(t+1.32)/c,limit)
                    self.assertLess(.9*c*(lo-limit)/i,t+1.32)
            finite=[c for _,_,_,c in rows if c is not None]
            sample=next(c for i,t,r,c in rows if (i,t,r)==(.25,20.,.05))
            print("RESERVOIR",name,"finite",len(finite),"/27",
                  "effective_uF_min_max",([round(min(finite),3),round(max(finite),3)] if finite else []),
                  "example_effective_uF",None if sample is None else round(sample,3),
                  "example_nominal_uF_at_70pct",None if sample is None else round(sample/.7,3))
            if name=="USB_5V_CDC":
                self.assertEqual(len(finite),0)
            elif reg:
                self.assertEqual(len(finite),27)
            else:
                self.assertTrue(0<len(finite)<27)
        # Local rail collapse bypasses upstream stored energy.
        self.assertIsNone(reservoir_budget(8.55,6.,6.1,6.,.25,20.,.05,.8,True))
        self.assertIsNone(reservoir_budget(8.55,7.5,8.53,6.,.25,20.,.05,.8,True))
        with self.assertRaises(ValueError):
            reservoir_budget(8.55,7.5,8.,6.,.25,20.,.05,0,True)
        print("BLOCKED: regulator input floor, guaranteed warning delay, load, effective capacitance, isolation, and local-rail faults")

def ltc2960_limits(top,bottom,tol,hyst):
    # 2960fa p3: falling threshold .394..406V; tUV test at VTH-40mV.
    # Leakage sensitivity uses +/-10nA specified at input .420V.
    trip,release,overdrive=[],[],[]
    for a,b,v,leak in product((1-tol,1+tol),(1-tol,1+tol),
                              (.394,.406),(-10e-9,10e-9)):
        rt=top*a
        gain=1+rt/(bottom*b)
        trip.append(v*gain+leak*rt)
        release.append((v+hyst)*gain+leak*rt)
        overdrive.append((v-.040)*gain+leak*rt)
    return min(trip),max(trip),max(release),min(overdrive)

class ActualWarningDetectorScreen(unittest.TestCase):
    def test_ltc2960_reference_delay(self):
        count=0
        for name,src,top in (("9V",8.55,187000),("12V",11.4,249000)):
            for pin,hyst in (("ADJ",.015),("IN+",.025)):
                for tol in (.001,.01):
                    lo,hi,release,od=ltc2960_limits(top,10000,tol,hyst)
                    self.assertLess(od,lo)
                    self.assertGreater(release,hi)
                    rows=[]
                    for i,esr,cut in product((.1,.25,.5),(.02,.05,.1),(5.8,6.,6.5)):
                        c=reservoir_budget(src,od,release,cut,i,500.,esr,.8,True)
                        rows.append((i,esr,cut,c))
                        if c is not None:
                            power=5.151*i/.8
                            floor=cut+power/cut*esr
                            self.assertAlmostEqual(c*(od**2-floor**2)/(2*power),501.32)
                        count+=1
                    vals=[c for _,_,_,c in rows if c is not None]
                    example=next(c for i,r,cut,c in rows if (i,r,cut)==(.25,.05,6.))
                    print("LTC2960_SCREEN",name,pin,tol,
                          "trip",round(lo,6),round(hi,6),"release_max",round(release,6),
                          "overdrive_floor",round(od,6),"finite",len(vals),"/27",
                          "effective_uF_range",[round(min(vals),3),round(max(vals),3)] if vals else [],
                          "example_effective_uF",None if example is None else round(example,3))
                    if pin=="ADJ" and tol==.001:
                        self.assertEqual(len(vals),27)
        self.assertEqual(count,216)
        # 10k pull-up can exceed 500uA reference sink-current test;
        # 12k 1% is a candidate only, not a selected R4 value.
        self.assertGreater(5.176/9900,.0005)
        self.assertLess(5.176/11880+1e-6,.0005)
        self.assertIsNone(reservoir_budget(8.55,6.2,8.0,6.5,.25,500,.05,.8,True))
        self.assertIsNone(reservoir_budget(8.55,7.0,8.53,6.,.25,500,.05,.8,True))
        # With 40mV overdrive excluded, the required C would be understated.
        lo,hi,release,od=ltc2960_limits(187000,10000,.001,.015)
        a=reservoir_budget(8.55,lo,release,6.,.25,500,.05,.8,True)
        b=reservoir_budget(8.55,od,release,6.,.25,500,.05,.8,True)
        self.assertGreater(b,a)
        print("BLOCKED: tUV max at reference VCC=7V and VTH-40mV, not validated over actual ramp, VCC or pull-up")

def rail_nominal_window(release, ceiling, reserve, low_factor, high_factor):
    """Necessary static screen only; factors exclude any unallocated errors."""
    if not (0 < low_factor <= 1 <= high_factor and reserve >= 0):
        raise ValueError("invalid rail assumptions")
    return (release+reserve)/low_factor, (ceiling-reserve)/high_factor

class RegulatorAccuracyScreen(unittest.TestCase):
    def test_regulator_reference_accuracy(self):
        _,_,release=divider_limits(111000,10000,.001)
        ceiling,reserve=5.25,.025
        lower,upper=release+reserve,ceiling-reserve
        optimum=(lower+upper)/2
        tolerance=(upper-lower)/(upper+lower)
        self.assertAlmostEqual(tolerance,.01739028871421282)
        self.assertAlmostEqual(optimum*(1-tolerance),lower)
        self.assertAlmostEqual(optimum*(1+tolerance),upper)
        # TI SLVSAG7F p5: TPS62130A initial FB accuracy, not full output.
        # PWM requires VIN >= VOUT+1V; power-save COUT=22uF.
        profiles=(("hypothetical_total_1pct",.99,1.01,True),
                  ("TPS62130A_PWM",.982,1.018,False),
                  ("TPS62130A_PWM_restricted_TA",.985,1.016,True),
                  ("TPS62130A_power_save",.977,1.028,False))
        for name,a,b,possible in profiles:
            lo,hi=rail_nominal_window(release,ceiling,reserve,a,b)
            self.assertEqual(lo<hi,possible)
            if possible:
                v=(lo+hi)/2
                self.assertGreater(v*a-reserve,release)
                self.assertLess(v*b+reserve,ceiling)
            # Neither endpoint can rescue an empty window.
            else:
                self.assertGreater(lo*b+reserve,ceiling)
                self.assertLess(hi*a-reserve,release)
            print("REGULATOR_SCREEN",name,"nominal_window_V",round(lo,6),round(hi,6))
        self.assertLess(5.1*.985-reserve,release)
        self.assertGreater(5.1*1.028+reserve,ceiling)
        # PG falling threshold minima: 87% and 89% of setting.
        # Even the largest admissible setting cannot guarantee assertion
        # before CDC328A leaves its 4.75V operating range.
        for threshold in (.87,.89):
            self.assertLess(threshold*ceiling,4.75)
        with self.assertRaises(ValueError):
            rail_nominal_window(release,ceiling,reserve,0,1)
        print("BLOCKED: TPSM33615 +/-1% FB at 1V/no load/200kHz is not a complete 5V output bound; neither PG replaces emergency supervision")


class SharedSupervisorWarningScreen(unittest.TestCase):
    def test_same_rail_warning_window(self):
        # TPS386000 SBVS105F pp7-8: independently bounded channels;
        # no matching specification credited. Leakage at VSENSE=.42V.
        _, emergency_max, _ = divider_limits(111000,10000,.001)
        floor=emergency_max+.025
        tol,bottom=.001,10000
        # Analytic minimum Rtop for the warning falling corner.
        top_min=(floor-.396)/((1-tol)*(.396/(bottom*(1+tol))-25e-9))
        lo,hi,release=divider_limits(top_min,bottom,tol)
        self.assertAlmostEqual(lo,floor)
        self.assertAlmostEqual(top_min,114674.05680639889)
        self.assertAlmostEqual(release,5.1738801864764845)
        # Even an ideal resistor divider with zero leakage cannot satisfy
        # both independent threshold corners under the total 1% rail budget.
        ideal_release=floor*.414/.396
        best_nominal=(5.25-.025)/1.01
        best_rail_low=best_nominal*.99-.025
        self.assertGreater(ideal_release,best_rail_low)
        self.assertGreater(release,best_rail_low)
        for top in (114500,115000):
            a,b,c=divider_limits(top,bottom,tol)
            self.assertFalse(a>floor and c<best_rail_low)
        self.assertLess(divider_limits(114500,bottom,tol)[0],floor)
        self.assertGreater(divider_limits(115000,bottom,tol)[0],floor)
        self.assertGreater(divider_limits(115000,bottom,tol)[2],best_rail_low)
        print("SHARED_SUPERVISOR same_rail min_R",top_min,
              "min_worst_release",release,"best_rail_low",best_rail_low)

    def test_upstream_warning_static_only(self):
        # SVS4 has one output for both comparators. Keep SENSE4H low
        # in this UV-only concept; RESET4 must not be wired into POR.
        for name,source_min,top in (("9V",8.55,187000),
                                    ("12V",11.4,249000)):
            lo,hi,release=divider_limits(top,10000,.001)
            self.assertGreater(lo,6.5)  # hypothetical regulator floor
            self.assertGreater(release,hi)
            self.assertLess(release,source_min-.025)
            # An upstream short after the isolation element is not
            # protected by source-side detection alone.
            self.assertGreater(lo,divider_limits(111000,10000,.001)[1])
            print("SHARED_SUPERVISOR upstream",name,"trip",lo,hi,
                  "release",release,"static_margin",source_min-.025-release)
        print("BLOCKED: no maximum SENSE assertion latency in SBVS105F; 4us typical input pulse width is not a delay bound; shared VDD/common cause and local faults remain open")


def max16010a_static(top):
    # 19-3693 Rev6 p2, A (0.5% nominal hysteresis) variant.
    # Use specified thresholds independently; input leakage at 2V
    # is a sensitivity assumption at the switching threshold.
    fall, rise, overdrive = [], [], []
    for a,b,leak in product((.999,1.001),(.999,1.001),(-100e-9,100e-9)):
        rt=top*a
        gain=1+rt/(10000*b)
        fall.extend(v*gain+leak*rt for v in (1.21,1.26))
        rise.append(1.265*gain+leak*rt)
        overdrive.append(1.11*gain+leak*rt)
    return min(fall),max(fall),max(rise),min(overdrive)


def isolated_reserve(start, cutoff, current, delay_us, esr, reverse_a):
    # Conservative constant power envelope for bounded reverse leakage.
    # start is capacitor internal voltage, not the source pin.
    if min(start,cutoff,current,delay_us)<=0 or min(esr,reverse_a)<0:
        raise ValueError("invalid energy assumptions")
    power=5.151*current/.8+start*reverse_a
    floor=cutoff+power/cutoff*esr
    if start<=floor:
        return None
    return 2*power*(delay_us+1.32)/(start**2-floor**2)


class IsolatedInputReserveScreen(unittest.TestCase):
    def test_source_side_detector_and_reservoir(self):
        # 0.75V allocated diode + wiring loss (not guaranteed Vf).
        # 20mA reverse leakage sensitivity, SS34 100C reference.
        # 20/500us are hypotheses, not qualified detector delays.
        count=0
        for name,source_min,top in (("9V",8.55,54900),("12V",11.4,76800)):
            lo,hi,release,od=max16010a_static(top)
            self.assertLess(release,source_min-.025)
            self.assertLess(od,lo)
            for kind,start in (("abrupt",source_min-.75),("slow",od-.75)):
                values=[]
                for current,delay,esr,leak in product((.1,.25,.5),(20.,500.),(.02,.05,.1),(.0005,.02)):
                    c=isolated_reserve(start,6.5,current,delay,esr,leak)
                    count+=1
                    if c is not None:
                        p=5.151*current/.8+start*leak
                        floor=6.5+p/6.5*esr
                        self.assertAlmostEqual(c*(start**2-floor**2)/(2*p),delay+1.32)
                        self.assertLess(.9*c*(start**2-floor**2)/(2*p),delay+1.32)
                        values.append(c)
                expected=0 if name=="9V" and kind=="slow" else 36
                self.assertEqual(len(values),expected)
                example=isolated_reserve(start,6.5,.25,500,.05,.02)
                print("ISOLATED_RESERVE",name,kind,"start",start,"finite",len(values),
                      "example_uF",example)
        self.assertEqual(count,144)
        self.assertIsNone(isolated_reserve(6.5,6.5,.25,500,.05,.02))
        self.assertGreater(isolated_reserve(8.,6.5,.25,500,.05,.02),
                           isolated_reserve(8.,6.5,.25,500,.05,0))
        # Local short, missing clock and a failed isolation diode are
        # outside this source-loss energy model; retain emergency POR.
        print("BLOCKED: MAX16010 2us max is at VCC=14V, +/-100mV step, no load; no timing claim on falling reservoir or slow ramp")

    def test_passive_inrush_tradeoff(self):
        # Illustrative 1A peak source constraint, not a chosen adapter.
        # Ignoring diode drop at startup gives conservative R minimum.
        p=5.151*.5/.8
        for name,vmin,vmax in (("9V",8.55,9.45),("12V",11.4,12.6)):
            r=vmax/1.
            # Maximum deliverable steady power with fixed series R,
            # even with an ideal diode, is Vmin^2/(4R).
            available=vmin**2/(4*r)
            self.assertLess(available,p)
            self.assertGreater(vmax/.2,1.)
            print("INRUSH_SCREEN",name,"R_min",r,"max_power_W",available,"required_W",p)
        print("BLOCKED: use characterized source limiting or controlled precharge; diode surge rating is not a source current limit")


def buck_feedback_window(tolerance, extra, reserve=.025):
    # SLUSEE1C p5 VFB 497.5..502.5mV; FB leakage 1nA typical
    # only at non-switching reference. +/-100nA is an allocation.
    if not 0<=tolerance<1 or not 0<=extra<1 or reserve<0:
        raise ValueError("invalid feedback budget")
    corners=[]
    for a,b,v,leak in product((1-tolerance,1+tolerance),
                              (1-tolerance,1+tolerance),
                              (.4975,.5025),(-100e-9,100e-9)):
        top=92700*a
        corners.append(v*(1+top/(10000*b))+leak*top)
    return min(corners)*(1-extra)-reserve,max(corners)*(1+extra)+reserve

def buck_off_margin(vin,vout,current,f_mhz,dcr,hs,ls):
    # CCM average volt-second balance; hot resistances are allocations.
    duty=(vout+current*(dcr+ls))/(vin-current*(hs-ls))
    return (1-duty)*1000/f_mhz-140

class PrecisionBuckCandidate(unittest.TestCase):
    def test_feedback_and_power_good(self):
        _,_,release=divider_limits(111000,10000,.001)
        lo,hi=buck_feedback_window(.001,.005)
        self.assertAlmostEqual(lo,5.040395585263386)
        self.assertAlmostEqual(hi,5.230176345404052)
        self.assertGreater(lo,release)
        self.assertLess(hi,5.25)
        badlo,badhi=buck_feedback_window(.01,.005)
        self.assertLess(badlo,release)
        self.assertGreater(badhi,5.25)
        self.assertLess(buck_feedback_window(.001,.01)[0],release)
        self.assertGreater(buck_feedback_window(.001,.01)[1],5.25)
        # TPS62933 +/-2% FB full temperature is insufficient even
        # before divider error. PGOOD of TPS543320 is not emergency POR.
        low,high=rail_nominal_window(release,5.25,.025,.98,1.02)
        self.assertGreater(low,high)
        self.assertLess(.81*5.25,4.75)
        print("BUCK_FB",lo,hi,"margins",lo-release,5.25-hi)

    def test_ccm_inductor_and_frequency_screen(self):
        # FSEL 17.4k nominal750kHz, 675..825kHz. Candidate L=4.7uH,
        # effective >=3.76uH assumed including temperature and bias.
        # Data sheet Table 8-2 covers 1MHz/5V with Vin >=8V, not
        # the 750kHz / 6.5V candidate. Stability remains open.
        margins=[]
        peaks=[]
        for vin,vout,i,f,l in product((6.5,8.,12.6),(5.04,5.25),
                                      (2.54120214453125,3.),
                                      (.675,.825),(3.76,5.64)):
            margin=buck_off_margin(vin,vout,i,f,.03,.05,.028)
            ripple=vout*(1-vout/vin)/(l*f)
            peak=i+ripple/2
            margins.append(margin)
            peaks.append(peak)
            self.assertGreater(margin,0)
            self.assertLess(peak,4.6)
            self.assertLess(i-ripple/2,3.8)
        self.assertAlmostEqual(min(margins),50.27703205508612)
        self.assertAlmostEqual(max(peaks),3.60332939322301)
        self.assertGreater(max(peaks),2.9) # low current-limit mode fails
        self.assertLess(buck_off_margin(6.5,5.25,3.,2.42,.03,.05,.028),0)
        self.assertLess(buck_off_margin(6.5,5.25,3.,1.1,.03,.05,.028),5)
        print("BUCK_CCM corners",len(margins),"off_margin_ns",min(margins),
              "peak_A",max(peaks))
        print("BLOCKED: total accuracy, hot resistance allocations, actual L/Isat, loop stability, transients, thermal, surge and startup; not a qualified 6.5V cutoff")


def output_step_screen(c_uf, esr, step, f_mhz=.675, l_uh=5.64,
                       slew_v=1., ripple_a=1.20665878644602):
    """Exploratory additive delay + linear current ramp, NOT a loop model."""
    from math import pi
    if min(c_uf,f_mhz,l_uh,slew_v)<=0 or min(esr,step,ripple_a)<0:
        raise ValueError("invalid transient allocation")
    delay_us=1/(2*pi*f_mhz/10)  # TI Eq10 bandwidth estimate
    q_uc=step*delay_us+l_uh*step**2/(2*slew_v)
    ripple_v=ripple_a/(8*f_mhz*c_uf)+ripple_a*esr
    return q_uc/c_uf+step*esr+ripple_v/2

class BuckPassiveScreen(unittest.TestCase):
    def test_step_budget_and_inductor(self):
        # XAL7070-472MEC max DCR at 25C; copper scaling illustrative.
        # Additional 10/30% inductance reductions are sensitivity only.
        from math import sqrt
        hot_dcr=.0143*(1+.00393*100)
        self.assertLess(hot_dcr,.03)
        for drop in (0,.1,.3):
            l=4.7*.8*(1-drop)
            ripple=5.25*(1-5.25/12.6)/(l*.675)
            peak=3+ripple/2
            rms=sqrt(3**2+ripple**2/12)
            self.assertLess(peak,4.6)
            self.assertLess(rms,10.5)  # reference 20C rise, not a rating
            print("PASSIVE_INDUCTOR",drop,"L_uH",l,"peak_A",peak,
                  "copper_W",rms**2*hot_dcr)
        vals=[output_step_screen(c,.004,1.5) for c in (80,160,376,752)]
        for got,want in zip(vals,(.13333211980495327,.07087271868892266,
                                  .03499178613290506,.02170255185289855)):
            self.assertAlmostEqual(got,want)
        self.assertTrue(all(v>.025 for v in vals[:3]))
        self.assertLess(vals[-1],.025)
        self.assertGreater(output_step_screen(752,.004,3),.025)
        self.assertGreater(output_step_screen(752,.008,1.5),.025)
        self.assertGreater(output_step_screen(752,.004,1.5,slew_v=.5),.025)
        for c,e,d in product((80,160,376,752),(.002,.004,.008),(.5,1.5,3.)):
            print("PASSIVE_STEP",c,e,d,output_step_screen(c,e,d))
        print("BLOCKED: estimates assume fBW=fs/10 and 1V net slew; not a closed-loop response or guaranteed transient bound")

    def test_startup_and_loop_requirements(self):
        from math import pi,sqrt
        # Two hypothetical 470uF +/-20% caps, no additional derating.
        cmin,cmax=752.,1128.
        low_ratio=2*pi*.675*sqrt(3.76*cmin)
        high_ratio=2*pi*.825*sqrt(5.64*cmax)
        self.assertGreater(low_ratio,100)  # outside plotted Fig 8-3 range
        esr_zero_khz=1000/(2*pi*cmin*.004)
        self.assertLess(esr_zero_khz,67.5) # TI Eq21 requires attention
        cff_pf=2e12/(pi*92700*750000)
        self.assertAlmostEqual(cff_pf,9.15670294667503)
        # MODE 18.2k: high limit, 4pF ramp, nominal 4ms soft-start.
        cap_current=cmax*5.25/4000
        self.assertAlmostEqual(cap_current,1.4805)
        self.assertGreater(cap_current+2.54120214453125,3)
        self.assertLess(cap_current+.5,3)
        self.assertGreater(cmax*5.25/1000,3)
        print("PASSIVE_LOOP ratio",low_ratio,high_ratio,"ESR_zero_kHz",
              esr_zero_khz,"CFF_initial_pF",cff_pf,"startup_cap_A",cap_current)
        print("BLOCKED: need real AC gain/phase and startup load; no approval of MODE/CFF or capacitor bank")


def direct_source_window(nominal, tolerance, deviation, resistance, current):
    """Conditional bounds at PCB, not a qualification of a commercial PSU."""
    if nominal<=0 or not 0<=tolerance<1 or min(deviation,resistance,current)<0:
        raise ValueError("invalid source budget")
    return (nominal*(1-tolerance)-deviation-current*resistance,
            nominal*(1+tolerance)+deviation)

def direct_hold_up_uf(start, floor, current, esr, delay_us):
    """Isolated capacitor, constant current, source no longer contributes.
    No credit for unverified source hold-up or reverse blocking."""
    if min(start,floor,current)<=0 or min(esr,delay_us)<0:
        raise ValueError("invalid reserve budget")
    headroom=start-floor-current*esr
    if headroom<=0:
        return None
    return current*(delay_us+1.32)/headroom

class CommercialFiveVoltSourceScreen(unittest.TestCase):
    def test_direct_source_contract(self):
        _,_,release=divider_limits(111000,10000,.001)
        # Design allocations, NOT an available supply's specifications.
        # Total round-trip resistance includes connector, protection and wiring.
        lo,hi=direct_source_window(5.17,.005,.025,.025,3.)
        self.assertAlmostEqual(lo,5.04415)
        self.assertAlmostEqual(hi,5.22085)
        self.assertGreater(lo,release+.01)
        self.assertLess(hi,5.25-.01)
        # Ordinary 5V +/-5%, even before wiring and ripple, cannot
        # guarantee release of the existing candidate supervisor.
        self.assertLess(direct_source_window(5.,.05,0.,0.,3.)[0],release)
        # Illustrative +/-2%, 40mV centred ripple at nominal5.15.
        # LRS-35-5 NOTE7: <50% load ripple may exceed stated spec;
        # this is an optimistic illustration, not a full source bound.
        badlo,badhi=direct_source_window(5.15,.02,.04,.015,3.)
        self.assertLess(badlo,release)
        self.assertGreater(badhi,5.25)
        self.assertLess(direct_source_window(5.17,.005,.025,.05,3.)[0],release)
        self.assertGreater(direct_source_window(5.25,.005,.025,0.,3.)[1],5.25)
        self.assertGreater(3.,2.54120214453125)
        for current in (.5,1.35,2.54120214453125,3.):
            print("DIRECT_SOURCE",current,direct_source_window(5.17,.005,.025,.025,current))
        print("DIRECT_SOURCE reference allocation only; source model, PVT and OVP not qualified")

    def test_direct_hold_up_sensitivity(self):
        for start,esr,current,delay in product((5.04,4.95),(.01,.02,.05),
                                              (1.35,2.54120214453125,3.),
                                              (2.,20.,500.)):
            c=direct_hold_up_uf(start,4.75,current,esr,delay)
            self.assertIsNotNone(c)
            self.assertAlmostEqual(start-current*esr-current*(delay+1.32)/c,4.75)
            print("DIRECT_RESERVE",start,esr,current,delay,c)
        self.assertAlmostEqual(direct_hold_up_uf(5.04,4.75,3.,.02,20.),278.08695652173907)
        self.assertAlmostEqual(direct_hold_up_uf(4.95,4.75,3.,.02,500.),10742.571428571415)
        self.assertIsNone(direct_hold_up_uf(4.78,4.75,3.,.02,2.))
        self.assertGreater(direct_hold_up_uf(4.95,4.75,3.,.02,20.),
                           direct_hold_up_uf(5.04,4.75,3.,.02,20.))
        print("BLOCKED direct input: source loss detection, reverse isolation, fast emergency POR, inrush, short and actual loads; not guaranteed hold-up")


def fast_comparator_window(top, reference, tolerance=.001, offset=.010):
    """Allocated errors, not a qualified comparator/ref circuit.
    Returns static low/high and low minus 20mV input overdrive.
    A shared reference is assumed constant during each event.
    """
    if min(top,reference)<=0 or not 0<=tolerance<1 or offset<0:
        raise ValueError("invalid comparator allocation")
    static,overdrive=[],[]
    for a,b,err,bias in product((1-tolerance,1+tolerance),
                                (1-tolerance,1+tolerance),
                                (-offset,offset),(-5e-9,5e-9)):
        rt=top*a
        gain=1+rt/(10000*b)
        static.append((reference+err)*gain+bias*rt)
        overdrive.append((reference+err-.020)*gain+bias*rt)
    return min(static),max(static),min(overdrive)

def shared_reference_screen(warning_top=10100, emergency_top=9530,
                            tolerance=.001, offset=.010):
    # REF3325 +/-0.7% total allocation; common error only in this screen.
    # TLV3202 +/-10mV input allocation includes offset and unqualified
    # hysteresis/CM/supply/noise and residual reference errors.
    rows=[(fast_comparator_window(warning_top,ref,tolerance,offset),
           fast_comparator_window(emergency_top,ref,tolerance,offset))
          for ref in (2.4825,2.5175)]
    return rows

class DirectFastSupervisorScreen(unittest.TestCase):
    def test_comparator_threshold_and_order(self):
        rows=shared_reference_screen()
        warn_lo=min(w[0] for w,e in rows)
        warn_hi=max(w[1] for w,e in rows)
        em_lo=min(e[0] for w,e in rows)
        em_hi=max(e[1] for w,e in rows)
        em_od=min(e[2] for w,e in rows)
        gap=min(w[2]-e[1] for w,e in rows)
        self.assertAlmostEqual(warn_lo,4.96468508996054)
        self.assertAlmostEqual(warn_hi,5.08543621116066)
        self.assertAlmostEqual(em_lo,4.824037020527124)
        self.assertAlmostEqual(em_hi,4.941077434887237)
        self.assertAlmostEqual(em_od-4.75,.03501510244520567)
        self.assertAlmostEqual(gap,.051869791490439354)
        # Sense upstream of isolation, not at arbitrary source terminals.
        # 10mV startup noise allocation; minimum measured sense voltage
        # must exceed this value and startup must wait for reference.
        self.assertLess(warn_hi+.010,5.10)
        self.assertGreater(em_od,4.75)
        # Independent reference corners lose ordering; common error is
        # only credited if the reference stays stable during the event.
        self.assertLess(min(w[2] for w,e in rows)-em_hi,0)
        self.assertLess(gap-3*.025,0)
        self.assertLess(min(e[2] for w,e in
                            shared_reference_screen(tolerance=.01)),4.75)
        self.assertLess(4.520,4.75) # MAX16020 L threshold minimum
        print("FAST_SUPERVISOR",warn_lo,warn_hi,em_lo,em_hi,
              "overdrive_em_margin_V",em_od-4.75,
              "shared_order_gap_V",gap,"sense_min_V",warn_hi+.010)
        print("BLOCKED: REF startup/settling, real PVT/hysteresis and ramp/load timing, common-reference failure")

    def test_source_isolation_and_reserve(self):
        rows=shared_reference_screen()
        gap=min(w[2]-e[1] for w,e in rows)
        em_hi=max(e[1] for w,e in rows)
        em_od=min(e[2] for w,e in rows)
        # Slow case: source voltage at warning overdrive, subtract path
        # loss and full capacitor ESR step; no credit for source current
        # after warning. Capacitor internal voltage at that point is an
        # allocation, not derived from an actual isolation circuit.
        count=finite=0
        for path,esr,current,delay in product((.005,.010,.025),
                (.002,.005,.010,.020),(1.35,2.54120214453125,3.),
                (.2,2.,20.)):
            count+=1
            headroom=gap-current*(path+esr)
            c=None if headroom<=0 else current*(delay+1.32)/headroom
            if c is not None:
                finite+=1
                self.assertAlmostEqual(headroom-current*(delay+1.32)/c,0)
            print("FAST_RESERVE",path,esr,current,delay,c)
        self.assertEqual((count,finite),(108,66))
        example=3*1.52/(gap-3*(.010+.002))
        self.assertAlmostEqual(example,287.33836879628456)
        self.assertLess(gap-3*(.010+.010),0)
        abrupt=direct_hold_up_uf(5.04415,em_hi,3.,.020,.2)
        self.assertAlmostEqual(abrupt,105.86785319290918)
        # Emergency after full overdrive; .2us complete response is
        # a target including logic, NOT a datasheet maximum on ramp.
        emergency=3*.2/(em_od-4.75)
        self.assertAlmostEqual(emergency,17.135463217305343)
        print("FAST_RESERVE_SUMMARY",count,finite,"slow_example_uF",example,
              "abrupt_example_uF",abrupt,"emergency_example_uF",emergency)
        print("BLOCKED: source loss isolation/inrush, ESR/ESL and discharge waveform; stopped clock or local short cannot guarantee drain")


def isolation_charge_screen(headroom, load, esr, interval_us, reverse_a, reverse_us):
    """Conservative allocated current/charge bounds, NOT a FET transient."""
    if min(load,interval_us)<=0 or min(esr,reverse_a,reverse_us)<0:
        raise ValueError("invalid isolation budget")
    usable=headroom-(load+reverse_a)*esr
    if usable<=0:
        return None
    return (load*interval_us+reverse_a*reverse_us)/usable

class DirectInputIsolationScreen(unittest.TestCase):
    def test_steady_path_and_ovp(self):
        gap=min(w[2]-e[1] for w,e in shared_reference_screen())
        # Controller regulation threshold + allocated hot FET/path loss.
        # Additive drop intentionally conservative for first FET.
        profiles=(("LM74700_single",.029,0.,13),
                  ("LM74800_dual",.0134,.002,19),
                  ("LM73100_typ_only",0.,.028,4),
                  ("LM74801_hysteretic",0.,.004,23))
        for name,reg,r,expected in profiles:
            finite=0
            for path,esr,load in product((.003,.005,.010),
                                         (.002,.005,.010),
                                         (1.35,2.54120214453125,3.)):
                headroom=gap-reg-load*(r+path+esr)
                finite+=headroom>0
                print("ISOLATION_DC",name,path,esr,load,headroom)
            self.assertEqual(finite,expected)
            print("ISOLATION_DC_SUMMARY",name,finite,27)
        # Conditional LM74800 screen. .002 ohm additional FET,
        # .003 wiring/ground, .002 ESR. No reverse pulse in slow case.
        remaining=gap-.0134-3*(.002+.003+.002)
        self.assertAlmostEqual(remaining,.017469791490438463)
        self.assertAlmostEqual(3*1.52/remaining,261.0220048989006)
        # OVP rising threshold 1.195..1.267 at datasheet conditions.
        # Even perfect resistors cannot guarantee no trip at normal
        # 5.22085V AND trip by 5.25V. Do not credit this as tight OVP.
        lowest_possible_max=5.22085*1.267/1.195
        self.assertGreater(lowest_possible_max,5.25)
        print("ISOLATION_OVP",lowest_possible_max,"BLOCKED tight ceiling")

    def test_reverse_charge_budget(self):
        emax=max(e[1] for w,e in shared_reference_screen())
        headroom=5.04415-emax
        # Peak and pulse length stress hypotheses, NOT bounds derived
        # from controller turnoff specs; worst ESR step retained.
        for esr,reverse_a,reverse_us in product((.002,.005,.010),
                                               (0.,3.,10.),
                                               (.2,1.,5.)):
            c=isolation_charge_screen(headroom,3.,esr,1.52,
                                      reverse_a,reverse_us)
            if c is not None:
                self.assertAlmostEqual(headroom-(3+reverse_a)*esr-
                                       (3*1.52+reverse_a*reverse_us)/c,0.)
            print("ISOLATION_REVERSE",esr,reverse_a,reverse_us,c)
        self.assertAlmostEqual(isolation_charge_screen(headroom,3.,.002,1.52,10.,1.),
                               188.91287682844919)
        self.assertIsNone(isolation_charge_screen(headroom,3.,.010,1.52,10.,1.))
        self.assertGreater(isolation_charge_screen(headroom,3.,.002,1.52,10.,1.),
                           isolation_charge_screen(headroom,3.,.002,1.52,0.,1.))
        print("BLOCKED: actual 5V reverse peak/charge, FET gate and SOA, startup, OVP, fuse and layout not qualified")


def atx_local_warning_window(source_at_warning, source_floor, fall_us,
                             current, path_r, emergency_high, logic_us):
    """Linear local-voltage screen from PWR_OK low, not a PSU model.

    No local capacitor or reverse isolation credited. A PSU may maintain
    its own regulation yet cross the local emergency threshold earlier.
    """
    if (source_at_warning<source_floor or fall_us<0 or
            min(current,path_r,logic_us)<0):
        raise ValueError("invalid ATX trace allocation")
    local_start=source_at_warning-current*path_r
    local_end=source_floor-current*path_r
    if local_start<=emergency_high:
        available=0.
    elif local_end>emergency_high:
        available=fall_us
    else:
        available=fall_us*(local_start-emergency_high)/(local_start-local_end)
    return available, available-(logic_us+1.32)

class AtxSupplyInterfaceScreen(unittest.TestCase):
    def test_power_good_input_levels(self):
        # Intel ATX3.0 table4-10; HCT14 SCLS225G table6.5 at endpoints.
        # HCT14 intermediate VCC and real cable/noise need confirmation.
        self.assertAlmostEqual(2.4-2.1,.3)
        self.assertAlmostEqual(.5-.4,.1)
        # Hypothetical 47k 1% pull-down; <=1uA leakage allocation
        # (datasheet tested at rails). Not a qualified fail-safe input.
        load=5./(47000*.99)+1e-6
        self.assertLess(load,200e-6)
        self.assertGreater(5./(10000*.99)+1e-6,200e-6)
        self.assertLess(47000*1.01*1e-6,.5)
        # Open wire discharge is not the same as driven TTL falling edge.
        # No cable capacitance, noise or power-off clamp guarantee credited.
        print("ATX_PG_STATIC",load,"A",
              "high_margin_V",2.4-2.1,"low_margin_V",.5-.4)
        print("BLOCKED: actual HCT gate availability, PWR_OK noise/edge, partial-power backfeed and logic integration")

    def test_warning_window_at_local_rail(self):
        _,emergency_high,_=(
            min(e[0] for w,e in shared_reference_screen()),
            max(e[1] for w,e in shared_reference_screen()),
            min(e[2] for w,e in shared_reference_screen()))
        count=passing=0
        for start,fall,path,current,logic_us in product(
                (4.80,4.95,5.05,5.20),(1.,10.,1000.),
                (.005,.015,.025),(1.35,2.54120214453125,3.),
                (.2,2.)):
            count+=1
            available,margin=atx_local_warning_window(
                start,4.75,fall,current,path,emergency_high,logic_us)
            passing+=margin>=0
            self.assertGreaterEqual(available,0.)
            self.assertLessEqual(available,fall)
            print("ATX_LOCAL_WINDOW",start,fall,path,current,logic_us,
                  available,margin)
        self.assertEqual(count,216)
        self.assertGreater(passing,0)
        self.assertLess(passing,count)
        # Counterexample: even 1ms of source regulation is not sufficient
        # if local emergency threshold has already been crossed.
        self.assertEqual(atx_local_warning_window(
            4.80,4.75,1000.,3.,.005,emergency_high,.2)[0],0.)
        good=atx_local_warning_window(
            5.05,4.75,1000.,3.,.015,emergency_high,.2)
        self.assertGreater(good[1],0.)
        self.assertLess(atx_local_warning_window(
            5.05,4.75,1.,3.,.015,emergency_high,.2)[1],0.)
        # Full ATX +/-5% at connector cannot guarantee local floor
        # after positive resistance; no claim of universal compatibility.
        self.assertLess(4.75-3*.005,4.75)
        print("ATX_LOCAL_SUMMARY",passing,count,"reference",good,
              "emergency_high",emergency_high)
        print("BLOCKED: measure selected PSU at actual cross-load, local rail and PWR_OK, also startup, short/open, backfeed and Flash program")

if __name__=="__main__": unittest.main(verbosity=2)
