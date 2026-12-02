"""Physical key geometry and matrix addresses for the mechanical keyboard."""

import csv
from dataclasses import dataclass
from pathlib import Path


LAYOUT_PATH = Path(__file__).with_suffix(".csv")
HEADER = ("key", "matrix_row", "matrix_col", "physical_row", "x_quarter_u", "width_quarter_u")


@dataclass(frozen=True)
class KeyPosition:
    key: str
    matrix_row: int
    matrix_col: int
    physical_row: int
    x_quarter_u: int
    width_quarter_u: int

    @property
    def scan(self):
        return 8 * self.matrix_row + self.matrix_col


def load_layout(path=LAYOUT_PATH):
    with path.open(encoding="utf-8", newline="") as handle:
        rows = csv.reader(handle)
        if tuple(next(rows, ())) != HEADER:
            raise ValueError("unexpected keyboard layout header")
        keys = [KeyPosition(row[0], *map(int, row[1:])) for row in rows]

    cells = {(key.matrix_row, key.matrix_col) for key in keys}
    if len(keys) != 64 or cells != {(row, col) for row in range(8) for col in range(8)}:
        raise ValueError("layout must use every 8x8 matrix address once")
    if len({key.key for key in keys}) != 64 or any(not key.key.strip() for key in keys):
        raise ValueError("layout keys must have distinct nonempty names")
    if any(key.physical_row not in range(5) or key.x_quarter_u < 0 or key.width_quarter_u < 4
           for key in keys):
        raise ValueError("invalid key geometry")
    for row in range(5):
        row_keys = sorted((key for key in keys if key.physical_row == row),
                          key=lambda key: key.x_quarter_u)
        for left, right in zip(row_keys, row_keys[1:]):
            if left.x_quarter_u + left.width_quarter_u > right.x_quarter_u:
                raise ValueError(f"overlapping keys {left.key} and {right.key}")
    return tuple(sorted(keys, key=lambda key: key.scan))
