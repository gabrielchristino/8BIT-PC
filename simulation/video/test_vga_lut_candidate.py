"""Rev10 raster LUT candidate: functional screen, not a physical implementation."""
import unittest
from test_vga_scan_budget import (
    FRAME_NS, PH3_NS, PHASE_SKEW_NS, COUNTER_Q_NS, DATA_ROUTE_NS,
    REGISTER_SETUP_NS, REGISTER_Q_NS, COUNTER_LOAD_SETUP_NS, OR2_NS,
)

# H ROM address A0..7=H, A8..12=V5..9; A13..14 tied low.
# V ROM address A0..9=V; A10..14 tied low.
# Both use four data outputs; remaining outputs unconnected.
# H: D0 H_LOAD_N, D1 H_UPPER_ENABLE, D2 HSYNC_N, D3 VISIBLE.
# V: D0 V_LAST_N, D1 V_MIDDLE_ENABLE, D2 V_UPPER_ENABLE, D3 VSYNC_N.
def horizontal_word(address):
    x = address & 255
    v_group = (address >> 8) & 31
    return (int(x < 198) | (int((x & 15) == 15) << 1)
            | (int(not 163 <= x < 187) << 2)
            | (int(x < 159 and v_group < 15) << 3))


def vertical_word(address):
    y = address & 1023
    return (int(y < 524) | (int((y & 15) == 15) << 1)
            | (int((y & 255) == 255) << 2)
            | (int(not 490 <= y < 492) << 3))


def images():
    return (bytes(horizontal_word(a) for a in range(32768)),
            bytes(vertical_word(a) for a in range(32768)))


def count_nibbles(value, enables, bits, load, enabled=True):
    if load:
        return 0
    if not enabled:
        return value
    result = 0
    for n in range(bits // 4):
        digit = (value >> (4*n)) & 15
        result |= ((digit + int(enables[n])) & 15) << (4*n)
    return result


class Raster:
    def __init__(self, hrom, vrom):
        self.hrom, self.vrom = hrom, vrom
        self.reset()

    def reset(self):
        self.x = self.y = 0
        # Asynchronous preset loads/sync inactive; clear enables/visible.
        self.hword = 0b0101
        self.vword = 0b1001

    def sample(self):
        self.hword = self.hrom[self.x | ((self.y >> 5) << 8)]
        self.vword = self.vrom[self.y]

    def count(self):
        h, v = self.hword, self.vword
        line = not (h & 1)
        frame = line and not (v & 1)
        self.x = count_nibbles(self.x, (True, bool(h & 2)), 8, line)
        self.y = count_nibbles(self.y, (True, bool(v & 2), bool(v & 4)),
                               12, frame, line) & 1023

    def outputs(self, color):
        return (bool(self.hword & 4), bool(self.vword & 8),
                color if self.hword & 8 else 0)


def setup_margin(rom_ns, extra=0):
    return PH3_NS - PHASE_SKEW_NS - COUNTER_Q_NS - rom_ns - DATA_ROUTE_NS - REGISTER_SETUP_NS - extra


class LutRasterTest(unittest.TestCase):
    def test_two_frames_and_reset(self):
        h, v = images()
        dut = Raster(h, v)
        self.assertEqual(dut.outputs(255), (True, True, 0))
        # Reset release precedes the first count, as in the reference.
        dut.sample()
        seen = set()
        for tick in range(2 * 199 * 525):
            x, y = tick % 199, (tick // 199) % 525
            self.assertEqual((dut.x, dut.y), (x, y))
            color = 0 if 11750 <= tick < 11887 else tick & 255
            expected = (not 163 <= x < 187, not 490 <= y < 492,
                        color if x < 159 and y < 480 else 0)
            self.assertEqual(dut.outputs(color), expected)
            if x < 159 and y < 480:
                seen.add(color)
            dut.count()
            dut.sample()
        self.assertEqual(len(seen), 256)
        self.assertEqual((dut.x, dut.y), (0, 0))
        dut.reset()
        self.assertEqual(dut.outputs(255), (True, True, 0))
        print("PASS 208950 functional LUT positions, 256 colors, reset")

    def test_invalid_counts_recover(self):
        h, v = images()
        dut = Raster(h, v)
        # Out-of-range horizontal positions return to zero on next count.
        for x in range(199, 256):
            dut.x, dut.y = x, 0
            dut.sample()
            dut.count()
            self.assertEqual((dut.x, dut.y), (0, 1))
        # Out-of-range vertical positions return to zero at line end.
        for y in range(525, 1024):
            dut.x, dut.y = 198, y
            dut.sample()
            dut.count()
            self.assertEqual((dut.x, dut.y), (0, 0))

    def test_mutation(self):
        h, v = images()
        bad = bytearray(h)
        bad[163] ^= 4
        dut = Raster(bad, v)
        dut.x = 163
        dut.sample()
        self.assertNotEqual(dut.outputs(255), (False, True, 0))
        bad = bytearray(v)
        bad[524] ^= 1
        dut = Raster(h, bad)
        dut.x, dut.y = 198, 524
        dut.sample()
        dut.count()
        self.assertNotEqual((dut.x, dut.y), (0, 0))

    def test_conditional_timing(self):
        self.assertAlmostEqual(setup_margin(45), 7.5)
        self.assertLess(setup_margin(55), 0)
        self.assertAlmostEqual(setup_margin(70), -17.5)
        self.assertLess(setup_margin(45, 8), 0)
        # Registered H_LOAD_N OR V_LAST_N feeds vertical synchronous load.
        feedback = (FRAME_NS - PH3_NS - PHASE_SKEW_NS - REGISTER_Q_NS
                    - OR2_NS - DATA_ROUTE_NS - COUNTER_LOAD_SETUP_NS)
        self.assertAlmostEqual(feedback, 10.7)
        print(f"conditional LUT setup 45/55/70 ns: {setup_margin(45)}/{setup_margin(55)}/{setup_margin(70)} ns; feedback {feedback:.1f} ns")


if __name__ == "__main__":
    unittest.main(verbosity=2)
