"""Straight-line ISA-1 filter for a completed mechanical keyboard sweep."""

from build_roms import LOAD_B, MAR_H, MAR_L, SRC_RAM, WRITE_RAM
from mechanical_sram import EVENT_START, HISTORY_SAMPLES, HISTORY_START, ROW_COUNT, STABLE_START


LOAD_ACC = 4
ADD = 1
NAND = 0x21
CLASSIFY_PAGE = 1
CONTROL_PAGE = 2
STABLE_FLAGS = 0x20
RELEASE_FLAGS = 0x40
GATE_TABLE = 0xA0
BLOCK_TABLE = 0xB0
BLOCKED_BIT = 8
RAW_TOTAL, STABLE_TOTAL, RELEASE_TOTAL, INDEX, GATE, BLOCKED, TEMP = range(0xC2, 0xC9)
MAILBOX = 0xD0


def table_contents():
    """Test and boot image for the filter's SRAM lookup tables."""
    values = {CLASSIFY_PAGE * 256 + byte: min(byte.bit_count(), 2) for byte in range(256)}
    flags = {}
    max_total = 2 * ROW_COUNT
    for total in range(max_total + 1):
        flags[total] = int(total >= 2)
        flags[STABLE_FLAGS + total] = 2 * int(total >= 2)
    for total in range(max_total * (HISTORY_SAMPLES + 1) + 1):
        flags[RELEASE_FLAGS + total] = 4 * int(total != 0)
    for index in range(16):
        overlap = bool(index & 3)
        nonempty = bool(index & 4)
        was_blocked = bool(index & BLOCKED_BIT)
        flags[GATE_TABLE + index] = 0 if (overlap or was_blocked) else 0xFF
        flags[BLOCK_TABLE + index] = BLOCKED_BIT if overlap or (was_blocked and nonempty) else 0
    values.update({CONTROL_PAGE * 256 + offset: value for offset, value in flags.items()})
    return values


def lookup(source, page, offset=0):
    """Load a table byte into ACC and restore the data page."""
    # MAR_L can load from SRAM on a zero-base table.
    index = ([(LOAD_ACC | SRC_RAM, 0), (LOAD_B, offset), (MAR_L | ADD, 0)]
             if offset else [(MAR_L | SRC_RAM, 0)])
    return [(MAR_L, source), *index, (MAR_H, page), (LOAD_ACC | SRC_RAM, 0), (MAR_H, 0)]


def add_acc(destination):
    return [(MAR_L, destination), (LOAD_B | SRC_RAM, 0), (WRITE_RAM | ADD, 0)]


def store_acc(destination):
    return [(LOAD_B, 0), (MAR_L, destination), (WRITE_RAM | ADD, 0)]


def intersect(left, right, destination):
    # Store the NAND's result, then invert it using the same byte twice.
    return [(MAR_L, left), (LOAD_ACC | SRC_RAM, 0), (MAR_L, right), (LOAD_B | SRC_RAM, 0),
            (MAR_L, TEMP), (WRITE_RAM | NAND, 0), (MAR_L, TEMP), (LOAD_ACC | SRC_RAM, 0),
            (LOAD_B | SRC_RAM, 0), (MAR_L, destination), (WRITE_RAM | NAND, 0)]


def score_row(row):
    newest = HISTORY_START + HISTORY_SAMPLES * row
    stable = STABLE_START + row
    candidate = MAILBOX + row
    code = [(MAR_H, 0)]
    if row == 0:
        for address in (RAW_TOTAL, STABLE_TOTAL, RELEASE_TOTAL):
            code.extend(((MAR_L, address), (WRITE_RAM, 0)))
    for address in range(newest, newest + HISTORY_SAMPLES):
        code.extend(lookup(address, CLASSIFY_PAGE))
        code.extend(add_acc(RELEASE_TOTAL))
        if address == newest:
            code.extend(add_acc(RAW_TOTAL))
    code.extend(lookup(stable, CLASSIFY_PAGE))
    code.extend(add_acc(RELEASE_TOTAL))
    code.extend(add_acc(STABLE_TOTAL))
    code.extend(intersect(newest, stable, candidate))
    code.extend(intersect(candidate, EVENT_START + row, candidate))
    return code


def publish():
    # Pack the three snapshot flags and the persistent blocked flag into
    # a four-bit decision. GATE qualifies the entire candidate bitmap.
    code = [(MAR_H, 0), (MAR_L, BLOCKED), (LOAD_ACC | SRC_RAM, 0), *store_acc(INDEX)]
    for source, offset in ((RAW_TOTAL, 0), (STABLE_TOTAL, STABLE_FLAGS), (RELEASE_TOTAL, RELEASE_FLAGS)):
        code.extend(lookup(source, CONTROL_PAGE, offset))
        code.extend(add_acc(INDEX))
    for offset, target in ((BLOCK_TABLE, BLOCKED), (GATE_TABLE, GATE)):
        code.extend(lookup(INDEX, CONTROL_PAGE, offset))
        code.extend(store_acc(target))
    return code


def filter_program():
    return [word for row in range(ROW_COUNT) for word in score_row(row)] + publish()
