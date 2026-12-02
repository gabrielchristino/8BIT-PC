"""Candidate 8x8 keyboard protocol; functional abstraction, not RTL or analog qualification."""
import unittest
from itertools import combinations

KSEL=0x20
def decode(op, extended):
    if extended and op==KSEL: return ("ksel",0)
    return ((op>>2)&7,op&3)

class Keyboard:
    def __init__(self):
        self.reset()
    def reset(self):
        self.mask=self.stage1=self.stage2=0
    def select(self,mask):
        self.mask=mask & 255
    def tick(self,pressed):
        # Ideal directional diodes, low-side drivers. Multi-row gives OR.
        raw=0
        for key in pressed:
            if self.mask & (1<<(key//8)): raw |= 1<<(key%8)
        self.stage2,self.stage1=self.stage1,raw

class Debounce:
    def __init__(self):
        self.stable=0
        self.count=[0]*64
    def frame(self,raw):
        events=[]
        for k in range(64):
            bit=1<<k
            if bool(raw&bit)==bool(self.stable&bit):
                self.count[k]=0
            else:
                self.count[k]+=1
                if self.count[k]==5:
                    self.stable ^= bit
                    self.count[k]=0
                    events.append((k,bool(self.stable&bit)))
        return events

class TimedDebounce:
    """Reference policy, integer CPU cycles; not yet native firmware."""
    def __init__(self, dwell=31250, max_gap=1200):
        if dwell<=0 or max_gap<=0:
            raise ValueError("invalid timing")
        self.dwell=dwell
        self.max_gap=max_gap
        self.reset()

    def reset(self):
        self.stable=0
        self.since=[None]*64
        self.last=None

    def frame(self, raw, cycle):
        if not 0<=raw<1<<64 or cycle<0:
            raise ValueError("invalid frame")
        if self.last is not None:
            if cycle<=self.last:
                raise ValueError("nonmonotonic frame")
            if cycle-self.last>self.max_gap:
                self.since=[None]*64
        self.last=cycle
        events=[]
        for k in range(64):
            bit=1<<k
            if bool(raw&bit)==bool(self.stable&bit):
                self.since[k]=None
            elif self.since[k] is None:
                self.since[k]=cycle
            elif cycle-self.since[k]>=self.dwell:
                self.stable^=bit
                self.since[k]=None
                events.append((k,bool(self.stable&bit)))
        return events

class BitplaneDebounce:
    """Fixed 600-cycle cadence candidate; byte-oriented reference, not ISA code."""
    def __init__(self):
        self.reset()

    def reset(self):
        self.stable=[0]*8
        self.planes=[[0]*6 for _ in range(8)]
        self.last=None

    def frame(self, raw, cycle):
        if not 0<=raw<1<<64 or cycle<0:
            raise ValueError("invalid frame")
        if self.last is not None:
            if cycle<=self.last:
                raise ValueError("nonmonotonic frame")
            if cycle-self.last!=600:
                self.planes=[[0]*6 for _ in range(8)]
        self.last=cycle
        events=[]
        for row in range(8):
            diff=((raw>>(8*row))&255)^self.stable[row]
            carry=diff
            planes=self.planes[row]
            for i in range(6):
                old=planes[i]&diff
                planes[i]=old^carry
                carry=old&carry
            # 54 observations = 53 intervals = 31800 cycles.
            hit=diff
            for i in range(6):
                hit &= planes[i] if 54&(1<<i) else planes[i]^255
            self.stable[row]^=hit
            for i in range(6):
                planes[i]&=hit^255
            for col in range(8):
                if hit&(1<<col):
                    events.append((row*8+col,bool(self.stable[row]&(1<<col))))
        return events

class Tests(unittest.TestCase):
    def test_decode(self):
        self.assertEqual([op for op in range(64) if decode(op,False)!=decode(op,True)],[KSEL])
        self.assertEqual(decode(KSEL,True),("ksel",0))
        self.assertEqual(decode(0,True),(0,0))
        self.assertEqual(decode(0x16,True),(5,2)) # original forbidden RAM store unchanged
    def test_masks_sync_reset(self):
        k=Keyboard()
        pressed={0,9,63}
        for mask in range(256):
            k.select(mask)
            previous=k.stage1
            k.tick(pressed)
            self.assertEqual(k.stage2,previous)
            k.tick(pressed)
            expected=0
            for key in pressed:
                if mask & (1<<(key//8)): expected |= 1<<(key%8)
            self.assertEqual(k.stage2,expected)
            k.reset()
            self.assertEqual((k.mask,k.stage1,k.stage2),(0,0,0))
        print("PASS 256 masks, two-stage functional latency and reset")
    def test_matrix(self):
        count=0
        for n in range(5):
            for keys in combinations(range(64),n):
                rows=[0]*8
                for key in keys: rows[key//8] |= 1<<(key%8)
                self.assertEqual(tuple(k for k in range(64) if rows[k//8]&(1<<(k%8))),keys)
                count+=1
        self.assertEqual(count,679121)
        print("PASS",count,"ideal bitmap cases")
    def test_independent_debounce(self):
        d=Debounce()
        for i in range(4): self.assertEqual(d.frame(1|((i%2)<<1)),[])
        self.assertEqual(d.frame(1),[(0,True)])
        for i in range(4): self.assertEqual(d.frame(3),[])
        self.assertEqual(d.frame(3),[(1,True)])
        for i in range(4): self.assertEqual(d.frame(2),[])
        self.assertEqual(d.frame(2),[(0,False)])
        for i in range(4): self.assertEqual(d.frame(0),[])
        self.assertEqual(d.frame(0),[(1,False)])
    def test_timed_debounce(self):
        # 6.25MHz target, full frame every 600 cycles = 96us.
        # First observation plus 53 further frames reaches 5ms.
        for period in (300,600,1200):
            d=TimedDebounce()
            first=period
            for t in range(first,first+31250,period):
                self.assertEqual(d.frame(1,t),[])
            end=first+((31250+period-1)//period)*period
            self.assertEqual(d.frame(1,end),[(0,True)])
            self.assertEqual(d.frame(1,end+period),[])
            start=end+2*period
            for t in range(start,start+31250,period):
                self.assertEqual(d.frame(0,t),[])
            end=start+((31250+period-1)//period)*period
            self.assertEqual(d.frame(0,end),[(0,False)])
        print("PASS 5ms debounce independent of 300/600/1200 cycle sample cadence")

    def test_timed_bounce_and_gap(self):
        d=TimedDebounce()
        for t in range(0,36000,600):
            raw=1|((t//600%2)<<1)
            ev=d.frame(raw,t)
            self.assertEqual(ev,[(0,True)] if t==31800 else [])
        self.assertEqual(d.stable,1)
        # A missing observation interval cannot certify stability.
        d.reset()
        self.assertEqual(d.frame(1,0),[])
        self.assertEqual(d.frame(1,40000),[])
        for t in range(40600,71800,600):
            self.assertEqual(d.frame(1,t),[])
        self.assertEqual(d.frame(1,71800),[(0,True)])
        with self.assertRaises(ValueError):
            d.frame(1,71800)
        d.reset()
        self.assertEqual(d.stable,0)
        self.assertEqual(d.frame(1,0),[])
        print("PASS independent bouncing key, missing frame, duplicate timestamp, reset")

    def test_bitplane_equivalence(self):
        import random
        rng=random.Random(0x15A1)
        a=TimedDebounce()
        b=BitplaneDebounce()
        raw=0
        t=0
        for frame in range(1800):
            if frame%180==0:
                raw=(1<<64)-1 if frame%360==0 else 0
            elif frame%11==0:
                raw^=1<<rng.randrange(64)
            if frame%137==0:
                t+=1800 # both models discard pending observations
            self.assertEqual(a.frame(raw,t),b.frame(raw,t),(frame,t))
            self.assertEqual(a.stable,sum(v<<(8*i) for i,v in enumerate(b.stable)))
            self.assertTrue(all(0<=v<=255 for row in b.planes for v in row))
            t+=600
        print("PASS bitplane/reference equivalence across 1800 frames and missed observations")

    def test_bitplane_boundary(self):
        b=BitplaneDebounce()
        all_keys=(1<<64)-1
        for i in range(53):
            self.assertEqual(b.frame(all_keys,i*600),[])
        self.assertEqual(b.frame(all_keys,53*600),[(k,True) for k in range(64)])
        self.assertEqual(b.frame(all_keys,54*600),[])
        # A short or irregular cadence must not confirm early.
        b.reset()
        for i in range(100):
            self.assertEqual(b.frame(all_keys,i*300),[])
        with self.assertRaises(ValueError):
            b.frame(all_keys,99*300)
        b.reset()
        self.assertEqual(b.frame(0,0),[])
        print("PASS 54-observation boundary, 64 simultaneous events, irregular cadence rejection")

    def test_ghost_and_invalid_mask(self):
        k=Keyboard()
        for row,expected in [(0,3),(1,1)]:
            k.select(1<<row)
            k.tick({0,1,8});k.tick({0,1,8})
            self.assertEqual(k.stage2,expected)
        k.select(3);k.tick({0,9});k.tick({0,9})
        self.assertEqual(k.stage2,3) # invalid mask merges rows; not a valid scan
        k.select(0);k.tick({0,9});k.tick({0,9})
        self.assertEqual(k.stage2,0)

if __name__=="__main__": unittest.main(verbosity=2)
