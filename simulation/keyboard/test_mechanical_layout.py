"""Audit the executable mapping and conventional physical stagger."""

import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from mechanical_layout import LAYOUT_PATH, load_layout
from test_layout import KEYS
from test_mechanical_candidate import Keyboard


class MechanicalLayout(unittest.TestCase):
    def test_physical_geometry(self):
        layout = load_layout()
        by_name = {key.key: key for key in layout}
        self.assertEqual(set(by_name), set(KEYS))
        physical_rows = [sorted((key for key in layout if key.physical_row == row),
                                key=lambda key: key.x_quarter_u) for row in range(5)]
        self.assertEqual([len(keys) for keys in physical_rows], [15, 15, 14, 13, 7])
        self.assertEqual([key.scan for keys in physical_rows for key in keys], list(range(64)))
        for row, (letters, first_x) in enumerate((("QWERTYUIOP", 6), ("ASDFGHJKL", 7), ("ZXCVBNM", 9)), 1):
            group = physical_rows[row][1:1 + len(letters)]
            self.assertEqual("".join(key.key for key in group), letters)
            self.assertEqual([key.x_quarter_u for key in group], list(range(first_x, first_x + 4 * len(letters), 4)))
        self.assertEqual(by_name["SPACE"].width_quarter_u, 25)
        self.assertEqual(by_name["UP"].x_quarter_u, by_name["DOWN"].x_quarter_u)
        self.assertEqual([by_name[key].x_quarter_u for key in ("LEFT", "DOWN", "RIGHT")], [52, 56, 60])
        self.assertEqual(max(key.x_quarter_u + key.width_quarter_u for key in layout), 65)

    def test_electrical_encoding(self):
        layout = load_layout()
        known = {0x00: "ESC", 0x0F: "TAB", 0x10: "Q", 0x1F: "A", 0x2D: "Z",
                 0x37: "?", 0x3B: "SPACE", 0x3F: "RIGHT"}
        for scan, key in known.items():
            self.assertEqual(layout[scan].key, key)
        for key in layout:
            keyboard = Keyboard()
            keyboard.select(1 << key.matrix_row)
            for _ in range(2):
                keyboard.tick({key.scan})
            self.assertEqual(keyboard.stage2, 1 << key.matrix_col)
            self.assertEqual(layout[8 * key.matrix_row + keyboard.stage2.bit_length() - 1], key)

    def test_invalid_mapping(self):
        def write_mutation(path, column, value):
            with LAYOUT_PATH.open(encoding="utf-8", newline="") as handle:
                records = list(csv.reader(handle))
            records[2][column] = value
            with path.open("w", encoding="utf-8", newline="") as handle:
                csv.writer(handle).writerows(records)

        with TemporaryDirectory() as tmp:
            candidate = Path(tmp) / "layout.csv"
            write_mutation(candidate, 2, "0")
            with self.assertRaisesRegex(ValueError, "every 8x8 matrix address once"):
                load_layout(candidate)
            write_mutation(candidate, 4, "3")
            with self.assertRaisesRegex(ValueError, "overlapping keys ESC and 1"):
                load_layout(candidate)


if __name__ == "__main__":
    unittest.main(verbosity=2)
