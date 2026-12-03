"""Exploratory active-high direct-row keyboard; no physical signoff."""
import unittest

def scan(mask, rows):
    # Diodes must point ROW -> COL, columns pulled down.
    col=0
    for r in range(8):
        if mask & (1<<r):
            col |= rows[r]
    return col ^ 255  # HCT14 output is active low for a pressed key

def col_high(voh, vf, series, pull, pressed):
    # Identical pressed branches; common series resistor per row.
    return max(0,(voh-vf)*pull/(pull+pressed*series))

class DirectRows(unittest.TestCase):
    def test_polarity_and_masks(self):
        for r in range(8):
            for bitmap in range(256):
                rows=[0]*8
                rows[r]=bitmap
                self.assertEqual(scan(1<<r,rows)^255,bitmap)
                self.assertEqual(scan(0,rows),255)
        for mask in range(256):
            rows=[1<<r for r in range(8)]
            self.assertEqual(scan(mask,rows)^255,mask)
        # Firmware must invert raw byte: idle otherwise interpreted as 8 keys.
        self.assertNotEqual(scan(0,[0]*8),0)
        print("PASS 2048 row/bitmap cases + 256 masks; active-low read contract")

    def test_dc_proxy(self):
        # Assumptions, not temperature-qualified diode/output guarantees.
        # 3.8V source, 0.5V diode drop, 330R row, 6.8k column.
        worst=col_high(3.8,.5,330*1.01,6800*.99,8)
        self.assertGreater(worst,2.1)
        self.assertLess(col_high(3.8,.8,330*1.01,6800*.99,8),2.2)
        # Worst ideal single-row hard short current; aggregate faults separate.
        self.assertLess(5.5/(330*.99),.024)
        self.assertGreater(8*5.5/(330*.99),.075)
        # Reverse leakage from 7 unselected rows, illustrative 100uA each:
        # can collapse a selected high; do not approve on nominal DC.
        self.assertGreater(7*100e-6*6800,2.1)
        print(f"Direct row illustrative high={worst:.3f}V; aggregate short/leakage gates open")
if __name__=="__main__":
    unittest.main(verbosity=2)
