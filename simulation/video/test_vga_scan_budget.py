"""Conditional timing and load screen for the discrete VGA raster."""

import unittest


MASTER_TICK_NS = 32
FRAME_NS = 5 * MASTER_TICK_NS
PH3_NS = 3 * MASTER_TICK_NS
PH1_NS = MASTER_TICK_NS

# TI limits at 5 V ±0.5 V and -40 to 85 °C, with the vendor test loads.
COUNTER_Q_NS = 15
COUNTER_RCO_NS = 15.2
REGISTER_Q_NS = 13
REGISTER_SETUP_NS = 3.5
COUNTER_LOAD_SETUP_NS = 5.3
COUNTER_CLEAR_RECOVERY_NS = 5.3
BUFFER_MAX_NS = 10
INVERTER_NS = 9
NAND2_NS = 9.5
NAND4_NS = 12.3
NOR2_NS = 12.2
OR2_NS = 10

# Layout allowances. The ACT74 CI figure is typical, so screen with 8 pF.
PHASE_SKEW_NS = (13 - 4) + (10 - 1.5) + 2.5
DATA_ROUTE_NS = 5
HOLD_ALLOWANCE_NS = 1
BOARD_CAPACITANCE_PF = 10
ACT74_INPUT_ALLOWANCE_PF = 8
ACT161_INPUT_PF = 10


def sample_setup(sample_edge, skew):
    arrival = {
        "hsync": COUNTER_Q_NS + max(INVERTER_NS, NAND2_NS) + 2 * NAND4_NS + NOR2_NS,
        "vsync": COUNTER_Q_NS + INVERTER_NS + NAND4_NS + NOR2_NS,
        "blank": COUNTER_Q_NS + 3 * NAND4_NS + INVERTER_NS,
        "vertical load": COUNTER_Q_NS + NAND4_NS + OR2_NS,
        "upper carry": max(COUNTER_RCO_NS + INVERTER_NS, COUNTER_Q_NS + NAND4_NS) + NOR2_NS,
    }
    return {path: sample_edge - skew - delay - DATA_ROUTE_NS - REGISTER_SETUP_NS
            for path, delay in arrival.items()}


def branch_load_pf(counter_inputs, register_inputs):
    return (BOARD_CAPACITANCE_PF + counter_inputs * ACT161_INPUT_PF
            + register_inputs * ACT74_INPUT_ALLOWANCE_PF)


class ScanBudget(unittest.TestCase):
    def test_gate_delays_and_phase_selection(self):
        setup = sample_setup(PH3_NS, PHASE_SKEW_NS)
        for path, margin in setup.items():
            with self.subTest(path=path):
                self.assertGreaterEqual(margin, 5)
        print("PH3 setup margins ns:", setup)
        ph2 = sample_setup(2 * MASTER_TICK_NS, PHASE_SKEW_NS)
        self.assertLess(ph2["hsync"], 0)
        self.assertLess(ph2["blank"], 0)
        self.assertLess(sample_setup(PH3_NS, PHASE_SKEW_NS + 8)["blank"], 0)

    def test_feedback_reset_and_pulses(self):
        load_setup = (FRAME_NS - PH3_NS - PHASE_SKEW_NS - REGISTER_Q_NS
                      - DATA_ROUTE_NS - COUNTER_LOAD_SETUP_NS)
        sample_hold = FRAME_NS - PH3_NS - PHASE_SKEW_NS - HOLD_ALLOWANCE_NS
        count_hold = PH3_NS - PHASE_SKEW_NS - HOLD_ALLOWANCE_NS
        reset_at_sample = PH3_NS - PH1_NS - PHASE_SKEW_NS - REGISTER_Q_NS - BUFFER_MAX_NS - DATA_ROUTE_NS
        reset_at_counter = reset_at_sample + FRAME_NS - PH3_NS - COUNTER_CLEAR_RECOVERY_NS
        pulse = MASTER_TICK_NS - (13 - 3) - (10 - 1.5) - 2.5
        for margin in (load_setup, sample_hold, count_hold, reset_at_sample, reset_at_counter):
            self.assertGreaterEqual(margin, 10)
        self.assertGreaterEqual(pulse, max(6, 5.4))
        print(f"load setup={load_setup:.1f}ns, sample and count hold windows={sample_hold:.1f}/{count_hold:.1f}ns, "
              f"reset release margins={reset_at_sample:.1f}/{reset_at_counter:.1f}ns, pulse={pulse:.1f}ns")

    def test_buffer_groups(self):
        groups = {
            "frame horizontal": (2, 0),
            "frame vertical": (3, 0),
            "sample A": (0, 4),
            "sample B": (0, 4),
            "release": (0, 2),
            "reset A": (3, 1),
            "reset B": (2, 2),
            "reset C": (0, 5),
        }
        self.assertEqual(len(groups), 8)
        loads = {name: branch_load_pf(*counts) for name, counts in groups.items()}
        self.assertTrue(all(load <= 50 for load in loads.values()))
        self.assertGreater(branch_load_pf(5, 0), 50)
        print("local branch load allowances pF:", loads)


if __name__ == "__main__":
    unittest.main(verbosity=2)
