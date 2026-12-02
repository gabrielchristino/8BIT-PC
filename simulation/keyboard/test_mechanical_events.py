"""Exercise the event consumer on SRAM produced by native row code."""

import unittest

from gen_timed_debounce_vga import row_code
from key_translation import MODS
from mechanical_events import MechanicalEvents
from mechanical_layout import load_layout
from mechanical_sram import COMPLETED_SWEEP_PHASE, PERIOD_CYCLES, PHASE_ADDR, ROW_COUNT
from test_native_scan import execute_debounce_kernel


ROW_PROGRAMS = [row_code(row) for row in range(ROW_COUNT)]
SCAN_BY_KEY = {key.key: key.scan for key in load_layout()}


class Sweeps:
    def __init__(self):
        self.memory = bytearray(32768)
        self.consumer = MechanicalEvents()
        self.cycle = 0

    def update(self, *keys):
        bitmap = sum(1 << SCAN_BY_KEY[key] for key in keys)
        for row, (raw_addr, shift, reduce) in enumerate(ROW_PROGRAMS):
            execute_debounce_kernel(shift, self.memory)
            self.memory[raw_addr] = (bitmap >> (8 * row)) & 0xFF
            execute_debounce_kernel(reduce, self.memory)
        self.memory[PHASE_ADDR] = COMPLETED_SWEEP_PHASE
        result = self.consumer.consume(self.memory, self.cycle)
        self.cycle += PERIOD_CYCLES
        return result

    def tap(self, key):
        observations = [self.update(key) for _ in range(4)]
        observations.extend(self.update() for _ in range(4))
        if any(observation is not None for i, observation in enumerate(observations) if i != 3):
            raise AssertionError(f"unexpected event timing for {key}: {observations}")
        return observations[3]


class EventPolicy(unittest.TestCase):
    def test_all_addresses_and_fourth_sweep(self):
        for key in SCAN_BY_KEY:
            with self.subTest(key=key):
                fixture = Sweeps()
                if key in MODS or key == "CAPS":
                    self.assertIsNone(fixture.tap(key))
                    self.assertEqual(fixture.consumer.caps, key == "CAPS")
                    self.assertEqual(fixture.consumer.mods, {key} if key in MODS else set())
                else:
                    self.assertEqual(fixture.tap(key), (" " if key == "SPACE" else key.lower() if len(key) == 1 else key, ()))

    def test_sequential_modifiers_and_no_repeat(self):
        fixture = Sweeps()
        for modifier in ("CAPS", "SHIFT", "CTRL"):
            self.assertIsNone(fixture.tap(modifier))
        self.assertEqual([fixture.update("A") for _ in range(8)],
                         [None, None, None, ("a", ("CTRL",)), None, None, None, None])
        for _ in range(4):
            self.assertIsNone(fixture.update())
        self.assertEqual(fixture.tap("B"), ("B", ()))
        for digit, index in zip("1234567890", range(1, 11)):
            self.assertIsNone(fixture.tap("FN"))
            self.assertEqual(fixture.tap(digit), (f"F{index}", ()))
        self.assertIsNone(fixture.tap("ALT"))
        self.assertEqual(fixture.tap("ESC"), ("ESC", ()))
        self.assertEqual(fixture.tap("ENTER"), ("ENTER", ()))

    def test_overlap_requires_complete_release(self):
        for second_key in ("W", "RIGHT"):
            with self.subTest(second_key=second_key):
                fixture = Sweeps()
                self.assertIsNone(fixture.update("Q"))
                self.assertIsNone(fixture.update("Q", second_key))
                self.assertTrue(fixture.consumer.blocked)
                self.assertEqual([fixture.update("Q") for _ in range(8)], [None] * 8)
                self.assertEqual([fixture.update() for _ in range(3)], [None] * 3)
                self.assertTrue(fixture.consumer.blocked)
                self.assertIsNone(fixture.update("Q"))
                self.assertEqual([fixture.update() for _ in range(4)], [None] * 4)
                self.assertFalse(fixture.consumer.blocked)
                self.assertEqual(fixture.tap("Q"), ("q", ()))

    def test_bad_boundary_duplicate_gap_and_restart(self):
        fixture = Sweeps()
        self.assertIsNone(fixture.tap("SHIFT"))
        self.assertEqual(fixture.consumer.mods, {"SHIFT"})
        with self.assertRaisesRegex(ValueError, "nonmonotonic"):
            fixture.consumer.consume(fixture.memory, fixture.cycle - PERIOD_CYCLES)
        fixture.memory[PHASE_ADDR] = 8
        with self.assertRaisesRegex(ValueError, "complete sweep"):
            fixture.consumer.consume(fixture.memory, fixture.cycle)
        fixture.cycle += PERIOD_CYCLES
        self.assertEqual([fixture.update("A") for _ in range(4)], [None] * 4)
        self.assertTrue(fixture.consumer.blocked)
        self.assertEqual(fixture.consumer.mods, set())
        # The firmware clears these bytes on RUN; reset clears host state.
        fixture.memory[:] = bytes(len(fixture.memory))
        fixture.consumer.reset()
        fixture.cycle = 0
        self.assertEqual(fixture.tap("A"), ("a", ()))


if __name__ == "__main__":
    unittest.main(verbosity=2)
