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
