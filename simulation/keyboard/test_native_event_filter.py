"""Check the native scan filter's policy, arithmetic and resource budget."""

import random
import unittest

from mechanical_sram import EVENT_START, HISTORY_SAMPLES, HISTORY_START, ROW_COUNT, STABLE_START
from native_event_filter import (
    BLOCKED, BLOCKED_BIT, GATE, MAILBOX, RAW_TOTAL, RELEASE_TOTAL, STABLE_TOTAL,
    filter_program, publish, score_row, table_contents,
)
from test_native_scan import execute_debounce_kernel


def model_memory():
    memory = bytearray(32768)
    for address, value in table_contents().items():
        memory[address] = value
    return memory


class NativeFilter(unittest.TestCase):
    def test_all_classifier_inputs_and_budget(self):
        ram = model_memory()
        code = score_row(0)
        for raw in range(256):
            ram[HISTORY_START] = raw
            execute_debounce_kernel(code, ram)
            expected = 0 if not raw else 1 if raw & (raw - 1) == 0 else 2
            self.assertEqual(ram[RAW_TOTAL], expected)
            self.assertEqual(ram[RELEASE_TOTAL], expected)
            self.assertEqual(ram[STABLE_TOTAL], 0)
        self.assertLess(len(filter_program()), 700)
        self.assertLess(max(len(score_row(row)) for row in range(ROW_COUNT)) + len(publish()), 140)
        self.assertEqual(len(table_contents()), 403)

    def test_capture_policy_sram_guard_and_anti_wrap(self):
        ram = model_memory()
        code = filter_program()
        rng = random.Random(0x15A1)
        mask = (1 << 64) - 1
        cases = [(mask, mask, mask, mask, True)]
        cases.extend((1 << n, 1 << n, 1 << n, 0, False) for n in range(64))
        cases.extend((0, 0, mask, 1 << n, True) for n in range(64))
        cases.append((0, 0, 0, 0, True))
        for _ in range(512):
            raw = sum(1 << n for n in rng.sample(range(64), rng.randrange(4)))
            stable = raw if rng.randrange(2) else rng.getrandbits(64)
            older = 0 if rng.randrange(2) else rng.getrandbits(64)
            cases.append((raw, stable, rng.getrandbits(64), older, bool(rng.randrange(2))))
        for raw, stable, changes, older, was_blocked in cases:
            for row in range(ROW_COUNT):
                history = HISTORY_START + row * HISTORY_SAMPLES
                ram[history] = (raw >> (8 * row)) & 255
                ram[history + 1] = (older >> (8 * row)) & 255
            ram[STABLE_START:EVENT_START] = stable.to_bytes(8, "little")
            ram[EVENT_START:EVENT_START + ROW_COUNT] = changes.to_bytes(8, "little")
            ram[BLOCKED] = BLOCKED_BIT if was_blocked else 0
            before = ram[:]
            writes = execute_debounce_kernel(code, ram)
            overlap = raw.bit_count() > 1 or stable.bit_count() > 1
            blocked = overlap or (was_blocked and bool(raw | stable | older))
            expected = 0 if overlap or was_blocked else raw & stable & changes
            mailbox = int.from_bytes(ram[MAILBOX:MAILBOX + ROW_COUNT], "little")
            self.assertEqual(mailbox if ram[GATE] else 0, expected)
            self.assertEqual(ram[BLOCKED], BLOCKED_BIT if blocked else 0)
            self.assertTrue(all(0xC2 <= address <= 0xC8 or MAILBOX <= address < MAILBOX + ROW_COUNT
                                for address in writes))
            for address in set(writes):
                ram[address] = before[address]
            self.assertEqual(ram, before)

    def test_mutated_multikey_classifier_is_observable(self):
        ram = model_memory()
        ram[HISTORY_START] = 3
        ram[STABLE_START] = ram[EVENT_START] = 1
        execute_debounce_kernel(filter_program(), ram)
        self.assertEqual((ram[BLOCKED], ram[GATE]), (BLOCKED_BIT, 0))
        ram[BLOCKED] = 0
        ram[0x103] = 1  # Break the two-bit classifier entry.
        execute_debounce_kernel(filter_program(), ram)
        self.assertEqual((ram[BLOCKED], ram[GATE], ram[MAILBOX]), (0, 255, 1))


if __name__ == "__main__":
    unittest.main(verbosity=2)
