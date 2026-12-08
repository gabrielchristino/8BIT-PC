"""Bound the Rev10 switched-resistor RGB332 candidate at a 75-ohm load."""

import math
import unittest


from rgb332_ladder import (BLUE, BLUE_SHUNT, BLEED, LOAD, LOAD_TOLERANCE, RED_GREEN, REFERENCE,
                          RG_SHUNT, SWITCH_RESISTANCE, parallel, voltage)


def voltage_ratio_bounds(code, weights, shunt):
    # For a fixed code, higher active conductance raises voltage.
    # Higher ground conductance lowers it. This also covers interior values.
    branch_limits = tuple((weight * .99 + SWITCH_RESISTANCE[0], weight * 1.01 + SWITCH_RESISTANCE[1])
                          for weight in weights)
    lower_branches = tuple(upper if code & (1 << index) else lower
                           for index, (lower, upper) in enumerate(branch_limits))
    upper_branches = tuple(lower if code & (1 << index) else upper
                           for index, (lower, upper) in enumerate(branch_limits))
    return (voltage(code, lower_branches, shunt * .99, LOAD * (1 - LOAD_TOLERANCE), 1),
            voltage(code, upper_branches, shunt * 1.01, LOAD * (1 + LOAD_TOLERANCE), 1))


class Rgb332Dac(unittest.TestCase):
    def test_dc_amplitude_impedance_and_levels(self):
        for name, weights, shunt, step_limit in (
                ("red/green", RED_GREEN, RG_SHUNT, .06), ("blue", BLUE, BLUE_SHUNT, .10)):
            with self.subTest(channel=name):
                levels = [voltage_ratio_bounds(code, weights, shunt) for code in range(1 << len(weights))]
                self.assertEqual(levels[0], (0, 0))
                white_min, white_max = (ratio * rail for ratio, rail in zip(levels[-1], REFERENCE, strict=True))
                self.assertGreaterEqual(white_min, .665)
                self.assertLessEqual(white_max, .77)
                # Adjacent levels on the same rail. The bound allows independent branch variation.
                step = REFERENCE[0] * min(b[0] - a[1] for a, b in zip(levels, levels[1:]))
                self.assertGreater(step, step_limit)
                z_min = parallel((shunt * .99, *(weight * .99 for weight in weights)))
                z_max = parallel((shunt * 1.01, *(weight * 1.01 + SWITCH_RESISTANCE[1] for weight in weights)))
                self.assertGreaterEqual(z_min, 67.5)
                self.assertLessEqual(z_max, 82.5)
                print(f"{name}: white={white_min:.6f}..{white_max:.6f}V "
                      f"source={z_min:.3f}..{z_max:.3f}ohm min step on same rail={step:.6f}V")

    def test_permuted_bits_and_direct_act_buffer_negative(self):
        permuted = tuple(reversed(RED_GREEN))
        self.assertGreater(voltage_ratio_bounds(1, permuted, RG_SHUNT)[0], voltage_ratio_bounds(2, permuted, RG_SHUNT)[1])
        # Original 5 V ACT244 candidate at 1% resistor/load corners.
        # 35 ohms is an engineering proxy for driven output, not a datasheet limit.
        direct = (1870, 931, 464)
        low = voltage(7, tuple(r * 1.01 + 35 for r in direct), 105 * .99, 75 * .99, 4.5)
        high = voltage(7, tuple(r * .99 for r in direct), 105 * 1.01, 75 * 1.01, 5.5)
        self.assertLess(low, .63)
        self.assertGreater(high, .77)
        previous_blue_white = REFERENCE[0] * voltage_ratio_bounds(3, (453, 301), 130)[0]
        self.assertLess(previous_blue_white, .665)
        print(f"direct ACT244 wide-rail negative: white={low:.6f}..{high:.6f}V, "
              f"previous switched blue worst white={previous_blue_white:.6f}V")

    def test_loaded_current_and_supply_capacity(self):
        for weights, shunt in ((RED_GREEN, RG_SHUNT), (BLUE, BLUE_SHUNT)):
            for index, resistor in enumerate(weights):
                # Other switches grounded and all resistances at minimum maximize the branch current.
                return_path = parallel((shunt * .99, LOAD * (1 - LOAD_TOLERANCE),
                                        *(weight * .99 for i, weight in enumerate(weights) if i != index)))
                self.assertLess(REFERENCE[1] / (resistor * .99 + return_path), .010)
        self.assertGreater(REFERENCE[0] / (BLEED * 1.01), .001)
        short_branch = REFERENCE[1] / (min(RED_GREEN + BLUE) * .99)
        self.assertLess(short_branch, .060)
        total_short = REFERENCE[1] * sum(1 / (r * .99) for r in (*RED_GREEN, *RED_GREEN, *BLUE, BLEED))
        self.assertLess(total_short, .065)
        # Reserve 75 mA for the DAC supply. RthetaJA applies to the specified reference board.
        power = (5.5 - REFERENCE[0]) * .075 + 5.5 * .000425
        junction = 85 + power * 193.4
        self.assertLess(junction, 125)
        print(f"DAC branch short={short_branch * 1000:.3f}mA, aggregate={total_short * 1000:.3f}mA, "
              f"LDO board estimate Tj={junction:.2f}C")

    def test_pth_ldo_reference_screen(self):
        # MCP1700-3302E/TO DS20001826F pp3-4:
        # +/-3% at VIN=4.3V, IOUT=100uA, over TJ;
        # line +/-1%/V (4.3..6V), load +/-1.5% (0.1..250mA).
        # Sum independent allowances at 5.5V conservatively. This
        # is a conditional screen, not a statistical or physical bound.
        options = (("LP5907 reference", .02),
                   ("MCP1700 initial", .03),
                   ("MCP1700 line/load screen", .03+.012+.015))
        for name, tolerance in options:
            low, high = 3.3*(1-tolerance), 3.3*(1+tolerance)
            rg = [voltage_ratio_bounds(code, RED_GREEN, RG_SHUNT) for code in range(8)]
            blue = [voltage_ratio_bounds(code, BLUE, BLUE_SHUNT) for code in range(4)]
            # Enumerate every RGB332 word with independent branch bounds.
            count = 0
            for word in range(256):
                channels = (rg[word>>5], rg[(word>>2)&7], blue[word&3])
                for lo, hi in channels:
                    self.assertLessEqual(0, lo*low)
                    self.assertLessEqual(lo*low, hi*high)
                count += 1
            self.assertEqual(count, 256)
            for channel, levels in (("RG", rg), ("B", blue)):
                white_min, white_max = levels[-1][0]*low, levels[-1][1]*high
                # Diagnostic: even an ideal uniform gain adjustment cannot
                # meet both endpoints if its feasible interval is empty.
                gain_min, gain_max = .665/white_min, .77/white_max
                print(f"PTH LDO CONDITIONAL {name} {channel}: "
                      f"white={white_min:.6f}..{white_max:.6f}V "
                      f"ideal gain interval={gain_min:.6f}..{gain_max:.6f}")
                if tolerance == .02:
                    self.assertGreaterEqual(white_min, .665)
                    self.assertLessEqual(white_max, .77)
                else:
                    self.assertLess(white_min, .665)
                if tolerance > .05:
                    self.assertGreater(gain_min, gain_max)
            # The existing 75mA supply reserve is below the MCP1700
            # rating, but does not establish dynamic rail response.
            if tolerance > .02:
                self.assertGreater(4.75-high-.350, 0)
        print("OPEN MCP1700 PTH: white minimum fails; combined tolerance "
              "also defeats ideal gain-only correction; noise density at "
              "1kHz not comparable to LP5907 integrated noise; "
              "PSRR, transient load, startup, reverse current, "
              "effective capacitance and thermal remain open. No promotion.")

    def test_first_order_settling(self):
        # These switching numbers use the datasheet test loads, plus a separately lumped load.
        before_settling_ns = 13 + 10 + 22
        ns_per_nf = -math.log(.01) * parallel((82.5, LOAD * (1 + LOAD_TOLERANCE)))
        at_400_pf = before_settling_ns + ns_per_nf * .404
        at_2000_pf = before_settling_ns + ns_per_nf * 2
        self.assertLess(at_400_pf, 128)
        self.assertGreater(at_2000_pf, 160)
        print(f"1% settling proxy: 400pF + 4pF protection proxy={at_400_pf:.2f}ns, 2nF={at_2000_pf:.2f}ns")


if __name__ == "__main__":
    unittest.main(verbosity=2)
