"""Bound the Rev10 switched-resistor RGB332 candidate at a 75-ohm load."""

import math
import unittest


# Least significant bit first. These are the nominal 1% E96 values.
RED_GREEN = (1240, 619, 309)
BLUE = (453, 301)
SHUNT = 130
LOAD = 75
BLEED = 3010

# TI LP5907, SNVS798Q sec. 5.5, and TMUX1134, SCDS412B sec. 6.6.
REFERENCE = (3.3 * .98, 3.3 * 1.02)
SWITCH_RESISTANCE = (0.0, 9.8)


def parallel(resistors):
    return 1 / sum(1 / resistor for resistor in resistors)


def voltage(code, weights, shunt, load, reference):
    """Solve KCL for each code, with switches connected to either reference or ground."""
    active_conductance = sum(1 / weight for index, weight in enumerate(weights) if code & (1 << index))
    return reference * active_conductance * parallel((*weights, shunt, load))


def voltage_ratio_bounds(code, weights):
    # For a fixed code, higher active conductance raises voltage.
    # Higher ground conductance lowers it. This also covers interior values.
    branch_limits = tuple((weight * .99 + SWITCH_RESISTANCE[0], weight * 1.01 + SWITCH_RESISTANCE[1])
                          for weight in weights)
    lower_branches = tuple(upper if code & (1 << index) else lower
                           for index, (lower, upper) in enumerate(branch_limits))
    upper_branches = tuple(lower if code & (1 << index) else upper
                           for index, (lower, upper) in enumerate(branch_limits))
    return (voltage(code, lower_branches, SHUNT * .99, LOAD * .99, 1),
            voltage(code, upper_branches, SHUNT * 1.01, LOAD * 1.01, 1))


class Rgb332Dac(unittest.TestCase):
    def test_dc_amplitude_impedance_and_levels(self):
        for name, weights, step_limit in (("red/green", RED_GREEN, .06), ("blue", BLUE, .10)):
            with self.subTest(channel=name):
                levels = [voltage_ratio_bounds(code, weights) for code in range(1 << len(weights))]
                self.assertEqual(levels[0], (0, 0))
                white_min, white_max = (ratio * rail for ratio, rail in zip(levels[-1], REFERENCE, strict=True))
                self.assertGreaterEqual(white_min, .63)
                self.assertLessEqual(white_max, .77)
                # Adjacent levels on the same rail. The bound allows independent branch variation.
                step = REFERENCE[0] * min(b[0] - a[1] for a, b in zip(levels, levels[1:]))
                self.assertGreater(step, step_limit)
                z_min = parallel((SHUNT * .99, *(weight * .99 for weight in weights)))
                z_max = parallel((SHUNT * 1.01, *(weight * 1.01 + SWITCH_RESISTANCE[1] for weight in weights)))
                self.assertGreaterEqual(z_min, 67.5)
                self.assertLessEqual(z_max, 82.5)
                print(f"{name}: white={white_min:.6f}..{white_max:.6f}V "
                      f"source={z_min:.3f}..{z_max:.3f}ohm min step on same rail={step:.6f}V")

    def test_permuted_bits_and_direct_act_buffer_negative(self):
        permuted = tuple(reversed(RED_GREEN))
        self.assertGreater(voltage_ratio_bounds(1, permuted)[0], voltage_ratio_bounds(2, permuted)[1])
        # Original 5 V ACT244 candidate at 1% resistor/load corners.
        # 35 ohms is an engineering proxy for driven output, not a datasheet limit.
        direct = (1870, 931, 464)
        low = voltage(7, tuple(r * 1.01 + 35 for r in direct), 105 * .99, 75 * .99, 4.5)
        high = voltage(7, tuple(r * .99 for r in direct), 105 * 1.01, 75 * 1.01, 5.5)
        self.assertLess(low, .63)
        self.assertGreater(high, .77)
        print(f"direct ACT244 wide-rail negative: white={low:.6f}..{high:.6f}V")

    def test_loaded_current_and_supply_capacity(self):
        for weights in (RED_GREEN, BLUE):
            for index, resistor in enumerate(weights):
                # Other switches grounded and all resistances at minimum maximize the branch current.
                return_path = parallel((SHUNT * .99, LOAD * .99,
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

    def test_first_order_settling(self):
        # These switching numbers use the datasheet test loads, plus a separately lumped load.
        before_settling_ns = 13 + 10 + 22
        ns_per_nf = -math.log(.01) * parallel((82.5, LOAD * 1.01))
        at_400_pf = before_settling_ns + ns_per_nf * .4
        at_2000_pf = before_settling_ns + ns_per_nf * 2
        self.assertLess(at_400_pf, 128)
        self.assertGreater(at_2000_pf, 160)
        print(f"1% settling proxy: 400pF={at_400_pf:.2f}ns, 2nF={at_2000_pf:.2f}ns")


if __name__ == "__main__":
    unittest.main(verbosity=2)
