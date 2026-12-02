"""Check tagged opcode encoding and the candidate control timing budget."""

import unittest

from build_roms import ACTIVE_BANK_SIZE, ROM_SIZE, ROOT, build_program
from gen_timed_debounce_vga import build_images
from ksel_rom import KSEL, TAGGED_KSEL, audit_tagged_rom, encode_tagged_rom


def capture_margin(op_valid_ns, ph3_valid_ns, block_valid_ns):
    # SCHS329C §4.6, ACT138 at -40..85 C, 50 pF and 5 V ±0.5 V.
    arrival = max(op_valid_ns + 10.9, ph3_valid_ns + 10, block_valid_ns + 9.5)
    # Rev9 reference edge t=128 ns; reserve 1 ns in addition to 3.5 ns setup.
    return 128 - 3.5 - 1 - arrival


class TaggedRom(unittest.TestCase):
    def test_vga_image(self):
        _, (plain, immediate), _ = build_images(events=True)
        tagged = encode_tagged_rom(plain, immediate)
        self.assertEqual(audit_tagged_rom(tagged, immediate), 72)
        self.assertEqual([address for address in range(ACTIVE_BANK_SIZE) if tagged[address] != plain[address]],
                         [address for address in range(ACTIVE_BANK_SIZE) if plain[address] == KSEL])
        self.assertEqual(bytes(opcode & 63 for opcode in tagged[:ACTIVE_BANK_SIZE]), plain[:ACTIVE_BANK_SIZE])
        self.assertEqual(tagged[ACTIVE_BANK_SIZE:], plain[ACTIVE_BANK_SIZE:])
        for legacy in (build_program()[0], (ROOT / "rom_op.bin").read_bytes()):
            self.assertEqual(len(legacy), ROM_SIZE)
            self.assertTrue(all(opcode < 64 for opcode in legacy[:ACTIVE_BANK_SIZE]))

    def test_malformed_tags_masks_and_bank(self):
        op, imm = build_program()
        op[5] = KSEL
        imm[5] = 8
        good = encode_tagged_rom(op, imm)
        self.assertEqual(good[5], TAGGED_KSEL)
        for wrong in (0x20, 0x40, 0x80, 0xFF):
            bad = good[:]
            bad[5] = wrong
            with self.assertRaisesRegex(ValueError, "invalid opcode tag"):
                audit_tagged_rom(bad, imm)
        imm[5] = 3
        with self.assertRaisesRegex(ValueError, "invalid KSEL row mask"):
            audit_tagged_rom(good, imm)
        good[ACTIVE_BANK_SIZE] = 0
        with self.assertRaisesRegex(ValueError, "bank is not erased"):
            audit_tagged_rom(good, imm)

    def test_indirect_timing_budget(self):
        self.assertEqual(capture_margin(98, 109, 26), 4.5)
        self.assertLess(capture_margin(116, 109, 26), 0)
        self.assertLess(capture_margin(98, 116, 26), 0)
        # Register timing screen using SCAS520J CLK->Qbar and SCHS249C.
        self.assertGreaterEqual(32 + 3 - 13, 6)  # high pulse vs 273 min
        self.assertGreater(128 + 4 - 98 - 2 - 1, 0)  # IMM setup
        self.assertGreater(160 - (128 + 13) - 2 - 1, 0)  # IMM hold
        print("tagged decode modeled setup margin=4.5ns, with 1ns reserved")

if __name__ == "__main__":
    unittest.main(verbosity=2)
