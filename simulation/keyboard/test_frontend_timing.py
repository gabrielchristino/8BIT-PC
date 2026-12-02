"""Screen candidate front-end timing and gate load with explicit assumptions."""

import math
import unittest


def synchronizer_margins(phase, skew_ns, minimum_data_ns, maximum_data_ns, tick_ns=32):
    # Stage 2 samples at FRAME, coincident with PH0 in the logical ring.
    # TI SCHS249C specifies 2 ns setup/hold for the ACT273 at its test limits.
    hold_window = phase * tick_ns
    setup_window = (5 - phase) * tick_ns
    return setup_window - skew_ns - maximum_data_ns - 2, hold_window - skew_ns + minimum_data_ns - 2


def gate_crossing_us(resistor, pulldown, capacitance_nf, source_high, source_low, threshold, rise):
    divider = pulldown / (resistor + pulldown)
    high, low = source_high * divider, source_low * divider
    if not low < threshold < high:
        return math.inf
    fraction = (high - threshold) / (high - low) if rise else (threshold - low) / (high - low)
    return -resistor * divider * capacitance_nf * math.log(fraction) / 1000


class Frontend(unittest.TestCase):
    def test_phased_capture_slack(self):
        # CP->Q max 12.3 ns under the datasheet conditions (-40..85 C,
        # CL 50 pF). Trace delay <=5 ns and pairwise clock skew <=3 ns
        # are budgets. Use zero as a conservative fast-data bound.
        setup, hold = synchronizer_margins(1, 3, 0, 12.3 + 5)
        self.assertAlmostEqual(setup, 105.7)
        self.assertEqual(hold, 27)
        print(f"PH1-to-FRAME setup={setup:.1f}ns hold={hold:.1f}ns at assumed 3ns skew")

    def test_same_clock_and_excessive_skew_negative(self):
        # Even with the 3.5 ns datasheet minimum CP->Q (test conditions),
        # same-edge capture fails this 3 ns late-capture example.
        setup, hold = synchronizer_margins(0, 3, 3.5, 12.3 + 5)
        self.assertGreater(setup, 0)
        self.assertEqual(hold, -1.5)
        self.assertLess(synchronizer_margins(1, 31, 0, 12.3 + 5)[1], 0)
        self.assertLess(synchronizer_margins(4, 20, 0, 12.3 + 5)[0], 0)

    def test_gate_resistor_current_and_rc_sensitivity(self):
        r_gate, r_pulldown = 330, 100000
        # Ideal instantaneous drive across R; compare with the DC
        # characterization point, not a guaranteed transient waveform.
        self.assertLess(5.5 / (r_gate * .99), .024)
        self.assertGreater(5.5 / (100 * .99), .024)
        r_slow = r_gate * 1.01
        # Model effective capacitances near typical Ciss and with stress.
        for capacitance_nf in (.63, 1.5, 3):
            on = gate_crossing_us(r_slow, r_pulldown, capacitance_nf, 3.8, 0, 2.5, True)
            off = gate_crossing_us(r_slow, r_pulldown, capacitance_nf, 5.5, .44, .65, False)
            self.assertLess(on, 1.2)
            self.assertLess(off, 4)
            print(f"gate C={capacitance_nf:g}nF turn-on proxy={on:.3f}us turn-off proxy={off:.3f}us")
        slow = gate_crossing_us(r_slow, r_pulldown, 30, 3.8, 0, 2.5, True)
        self.assertGreater(slow, 8.8)
        self.assertEqual(gate_crossing_us(r_slow, r_pulldown, 1.5, 2, .44, 2.5, True), math.inf)


if __name__ == "__main__":
    unittest.main(verbosity=2)
