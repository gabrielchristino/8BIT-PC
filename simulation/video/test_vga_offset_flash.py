"""Offset-counter VGA with one rewritable Flash; architectural model only."""
import unittest
from test_vga_scan_budget import (FRAME_NS, PHASE_SKEW_NS, COUNTER_Q_NS,
    DATA_ROUTE_NS, REGISTER_SETUP_NS, COUNTER_LOAD_SETUP_NS, NAND2_NS)

H_START = 256 - 199
V_START = 4096 - 525
PH4_NS = 128

# A0..7 horizontal physical count; A8..17 low ten vertical bits.
# Upper vertical bits are 11 in the entire legal range.
def word(address):
    x = (address & 255) - H_START
    y = ((address >> 8) & 1023) - (V_START & 1023)
    valid = 0 <= x < 199 and 0 <= y < 525
    return (int(not (valid and 163 <= x < 187))
            | (int(not (valid and 490 <= y < 492)) << 1)
            | (int(valid and x < 159 and y < 480) << 2))


def image():
    return bytes(word(a) for a in range(1 << 18))


def advance(value, width, enp, load, preset):
    # ACT161: RCO = ENT & all Q, independent of ENP.
    if load:
        return preset
    result, ent = 0, True
    for shift in range(0, width, 4):
        q = (value >> shift) & 15
        result |= ((q + int(enp and ent)) & 15) << shift
        ent = ent and q == 15
    return result


class Raster:
    def __init__(self, rom):
        self.rom = rom
        self.reset()

    def reset(self):
        self.h = self.v = 0
        self.init = False
        self.out = 3  # sync inactive, black

    def count(self):
        h_terminal = self.h == 255
        v_terminal = self.v == 4095
        self.h = advance(self.h, 8, True, not self.init or h_terminal, H_START)
        self.v = advance(self.v, 12, h_terminal,
                         not self.init or (h_terminal and v_terminal), V_START)
        self.init = True

    def sample(self):
        self.out = self.rom[self.h | ((self.v & 1023) << 8)] if self.init else 3

    def outputs(self, color):
        return bool(self.out & 1), bool(self.out & 2), color if self.out & 4 else 0


class OffsetRasterTest(unittest.TestCase):
    def test_two_frames(self):
        dut = Raster(image())
        self.assertEqual(dut.outputs(255), (True, True, 0))
        dut.count()
        dut.sample()
        seen = set()
        for tick in range(2 * 199 * 525):
            x, y = tick % 199, tick // 199 % 525
            self.assertEqual((dut.h, dut.v), (x + H_START, y + V_START))
            color = 0 if 11750 <= tick < 11887 else tick & 255
            self.assertEqual(dut.outputs(color),
                (not 163 <= x < 187, not 490 <= y < 492,
                 color if x < 159 and y < 480 else 0))
            if x < 159 and y < 480:
                seen.add(color)
            dut.count()
            dut.sample()
        self.assertEqual(len(seen), 256)
        self.assertEqual((dut.h, dut.v), (H_START, V_START))
        dut.reset()
        self.assertEqual(dut.outputs(255), (True, True, 0))
        dut.count()
        dut.sample()
        self.assertEqual((dut.h, dut.v), (H_START, V_START))
        print("PASS 208950 offset-counter positions, 256 colors, reset")

    def test_carry_and_negative(self):
        for n in range(4096):
            self.assertEqual(advance(n, 12, False, False, 0), n)
            self.assertEqual(advance(n, 12, True, False, 0), (n+1) % 4096)
        dut = Raster(image())
        dut.count()
        dut.h, dut.v = 255, 4095
        dut.count()
        self.assertEqual((dut.h, dut.v), (H_START, V_START))
        rom = bytearray(image())
        rom[(V_START & 1023) * 256 + H_START + 163] ^= 1
        dut = Raster(rom)
        dut.count()
        dut.h += 163
        dut.sample()
        self.assertNotEqual(dut.outputs(255), (False, True, 0))
        # Incorrect preload and incorrect vertical ENP both observable.
        self.assertNotEqual(advance(255, 8, True, True, H_START+1), H_START)
        self.assertNotEqual(advance(V_START, 12, True, False, V_START), V_START)

    def test_conditional_timing(self):
        def margin(edge, access, extra=0):
            return edge - PHASE_SKEW_NS - COUNTER_Q_NS - access - DATA_ROUTE_NS - REGISTER_SETUP_NS - extra
        self.assertAlmostEqual(margin(PH4_NS, 70), 14.5)
        self.assertLess(margin(96, 70), 0)
        self.assertLess(margin(PH4_NS, 70, 15), 0)
        # Conservative exploratory 20 ns per RCO stage, 2 gate stages
        # (NAND and AND, 10 ns allowance each), 5 ns per interconnect.
        # These are screening assumptions, NOT guaranteed ENT path limits.
        feedback = FRAME_NS - PHASE_SKEW_NS - 3*20 - 2*10 - 5*5 - COUNTER_LOAD_SETUP_NS
        self.assertAlmostEqual(feedback, 29.7)
        self.assertLess(feedback - 30, 0)
        print(f"PH4 Flash setup={margin(PH4_NS,70):.1f}ns, conditional carry/load={feedback:.1f}ns")
        # PH4 outputs may reach the next pixel boundary; assess separately.
        # No load/enable feedback uses the Flash or output registers.


if __name__ == "__main__":
    unittest.main(verbosity=2)
