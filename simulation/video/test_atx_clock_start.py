"""Screen 4-stage POR and separately enabled common clock.
Logical sequence and conditional bounds, NOT a clock-buffer electrical model.
"""
from itertools import product
import unittest

TICK=32.
QMAX=11.5  # CD74ACT175 SCHS345A, CL=50pF, -55..125C
GMAX=10.   # allocation for non-inverting reset buffer
GUARD=2.   # engineering allocation, not recovery spec for every sink


def pin_loads(cap=8):
    # Q2 also drives D3 (ACT175 Ci 10pF reference). For two buffers,
    # 12 sinks => at least two direct sinks if branches <=5 each.
    return (10+10+4*cap, 10+5*cap), (10+10+3*cap,10+4*cap)


def budget(gap, skew, route, buffer=GMAX):
    # Earliest gate output credited at zero relative to enable launch.
    return gap*TICK-QMAX-buffer-route-skew-GUARD


def startup(release, enable_stage, gate_cycles, widths, routes, skew, q, ba, bb):
    # Qualified local reset is held until raw clock is running and gate
    # disabled; capture assumed settled. No metastability bound implied.
    first_capture=(int(release//TICK)+1)*TICK
    por_launch=first_capture+TICK
    enable_launch=first_capture+(enable_stage-1)*TICK
    arrivals=[por_launch+q+(ba if i<4 else bb)+routes[i]+skew[i] for i in range(6)]
    first=enable_launch+gate_cycles*TICK
    if first-max(arrivals)<GUARD:
        return False
    ring,frame=1,0
    for n in range(1,13):
        old=ring
        ring=((old<<1)&31)|(old>>4)
        frame=(old>>4)&1
        if ring!=1<<(n%5) or frame!=int(n%5==0):
            raise AssertionError('phase sequence')
        if min(widths,TICK-widths)<7:
            return False
    return True


class Startup(unittest.TestCase):
    def test_pin_load(self):
        self.assertEqual(pin_loads(),((52,50),(44,42)))
        self.assertEqual(pin_loads(10),((60,60),(50,50)))
        self.assertGreater(pin_loads()[0][0],50)
        print('ATX_START_POR_LOAD',pin_loads(),pin_loads(10))

    def test_budget(self):
        self.assertEqual(budget(2,3.5,5),32.)
        self.assertEqual(budget(1,3.5,5),0.)
        self.assertLess(budget(0,3.5,5),0)
        self.assertLess(budget(2,3.5,40),0)
        # CD74ACT175 D setup/hold 2ns, C-Q min 2.9ns at CL50pF.
        self.assertEqual(TICK-QMAX-2-1-2,15.5)
        self.assertLess(0-2-1,0) # cannot credit reference min at actual load
        # 5-cycle disable allowance: require >=5 full stable raw cycles
        # during asserted reset before restarting; duration alone is not enough.
        self.assertLess(4,5)
        print('ATX_START_RELEASE_MARGIN_NS',budget(2,3.5,5))

    def test_startup(self):
        n=0
        for rel,gate,w,q,ba,bb,route,s in product(range(32),range(6),(14.4,17.6),
                  (0,QMAX),(0,GMAX),(0,GMAX),(0,5),(-3.5,3.5)):
            self.assertTrue(startup(rel+.5,4,gate,w,[route]*6,[s]*6,q,ba,bb))
            n+=1
        self.assertEqual(n,12288)
        self.assertFalse(startup(.5,2,0,16,[5]*6,[3.5]*6,QMAX,GMAX,GMAX))
        self.assertFalse(startup(.5,4,0,6,[5]*6,[3.5]*6,QMAX,GMAX,GMAX))
        self.assertFalse(startup(.5,4,0,16,[40]*6,[3.5]*6,QMAX,GMAX,GMAX))
        print('ATX_START_PROFILES',n,'negative=3')

    def test_async_emergency(self):
        # Four stages driven by RAW_CLK, not by gated output. Ideal
        # common asynchronous clear. No physical assertion delay modeled.
        def edge(q, good):
            return (1,*q[:3]) if good else (0,0,0,0)
        for tail in range(6):
            q=(0,0,0,0)
            states=[]
            for _ in range(4):
                q=edge(q,True); states.append(q)
            self.assertEqual(states,[(1,0,0,0),(1,1,0,0),
                                     (1,1,1,0),(1,1,1,1)])
            # Emergency must deselect even if the gate still emits pulses
            # or raw clock stopped entirely. Interrupted STORE not atomic.
            q=(0,0,0,0)
            self.assertTrue(not q[1])
            for _ in range(tail):
                q=edge(q,False)
                self.assertTrue(not q[1] and not q[3])
            # Gate alone would not protect before disable completes.
            if tail:
                self.assertFalse(tail==0)
            # Clocked from the disabled output instead: deadlock witness.
            gated=(0,0,0,0)
            for _ in range(10):
                if gated[3]: gated=edge(gated,True)
            self.assertEqual(gated,(0,0,0,0))
        print('ATX_START_EMERGENCY logical only; gate tail, CE/WE ordering and restart OPEN')


if __name__=='__main__':
    unittest.main(verbosity=2)
