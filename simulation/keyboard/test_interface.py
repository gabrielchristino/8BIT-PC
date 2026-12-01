"""Logical interface screening, not analog or CPU timing qualification."""
import unittest
from itertools import combinations
from test_layout import KEYS, Keyboard

def read_matrix(pressed, mar):
    row, col = (mar >> 4) & 3, mar & 15
    # Selected row grounded by analog switch; others floating.
    # Selected column sensed; all columns pulled up.
    reached_rows={row}
    reached_cols=set()
    while True:
        before=(len(reached_rows),len(reached_cols))
        for k in pressed:
            r,c=divmod(k,16)
            if r in reached_rows: reached_cols.add(c)
            if c in reached_cols: reached_rows.add(r)
        if before==(len(reached_rows),len(reached_cols)): break
    return int(col not in reached_cols)

def scan(pressed):
    return {a for a in range(64) if not read_matrix(pressed,a)}

class Interface(unittest.TestCase):
    def test_address_and_polarity(self):
        for k in range(64):
            for bank in (0,64,128,192):
                self.assertEqual(read_matrix({k},bank+k),0)
                self.assertEqual(read_matrix(set(),bank+k),1)
            self.assertEqual(scan({k}),{k})
    def test_all_pairs_blocked(self):
        for pair in combinations(range(64),2):
            observed=scan(set(pair))
            self.assertEqual(observed,set(pair))
            kb=Keyboard()
            for _ in range(6): self.assertIsNone(kb.frame(observed))
            for _ in range(6): self.assertIsNone(kb.frame({pair[0]}))
            for _ in range(5): self.assertIsNone(kb.frame(set()))
            events=[kb.frame({16}) for _ in range(5)]
            self.assertEqual(events[-1],("q",()))
    def test_cross_module_ghost(self):
        self.assertEqual(scan({0,4,16}),{0,4,16,20})
    def test_sequential_shift(self):
        kb=Keyboard()
        events=[]
        for k in ("SHIFT","Q","Q","FN","1"):
            for frame in [{KEYS.index(k)}]*5+[set()]*5:
                e=kb.frame(frame)
                if e is not None: events.append(e)
        self.assertEqual(events,[("Q",()),("q",()),("F1",())])

if __name__=="__main__":
    unittest.main(verbosity=2)
