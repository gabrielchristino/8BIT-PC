"""Check that a failed VGA placement leaves the original ROM intact."""

import unittest

from build_roms import MAR_L, build_program
from gen_debounce_vga import CHUNK_CYCLES, place_row


class VgaPlacement(unittest.TestCase):
    def test_register_barrier(self):
        op, imm = build_program()
        page = imm[4]
        op[(page << 8) + 2] = MAR_L  # cycle 8, after one usable slot
        original = op[:], imm[:]
        with self.assertRaisesRegex(ValueError, "register or memory barrier"):
            place_row(op, imm, page, [(MAR_L, 1)] * 2)
        self.assertEqual((op, imm), original)

    def test_overflow(self):
        op, imm = build_program()
        original = op[:], imm[:]
        with self.assertRaisesRegex(ValueError, "exceeds VGA idle slots"):
            place_row(op, imm, imm[4], [(MAR_L, 1)] * CHUNK_CYCLES)
        self.assertEqual((op, imm), original)


if __name__ == "__main__":
    unittest.main(verbosity=2)
