"""Generate the KSEL/VGA candidate with a native 18-chunk phase counter."""

import argparse
from pathlib import Path

from build_roms import (
    ACTIVE_BANK_SIZE, JMP, LINES_PER_CHUNK, LINES_PER_FRAME,
    LOAD_B, MAR_H, MAR_L, OUT, ROM_SIZE, SRC_RAM, WRITE_RAM, build_program,
)
from gen_debounce_vga import CHUNK_CYCLES, SAVED_ACC, idle_slots, write_images
from ksel_rom import KSEL, audit_tagged_rom, encode_tagged_rom
from mechanical_sram import EVENT_START, HISTORY_SAMPLES, HISTORY_START, PERIOD_CHUNKS, PHASE_ADDR, ROW_COUNT, STABLE_START
from native_event_filter import BLOCKED, GATE, MAILBOX, publish, score_row, table_contents
from test_native_scan import HEVENT, HISTORY, HSTABLE, history_row_program


LOAD_ACC = 4
ADD = 1
SRC_IN = 3
BOOT_CYCLES = 256
DISPATCH_END = 12
CHUNKS_PER_FRAME = LINES_PER_FRAME // LINES_PER_CHUNK


class Rom:
    def __init__(self):
        self.op = bytearray(ACTIVE_BANK_SIZE) + bytearray(b"\xff" * ACTIVE_BANK_SIZE)
        self.imm = bytearray(b"\xff" * ROM_SIZE)
        self.used = set()

    def emit(self, start, code):
        for address, (opcode, operand) in enumerate(code, start):
            if address in self.used or not 0 <= address < ACTIVE_BANK_SIZE:
                raise ValueError(f"invalid or repeated ROM address {address:#06x}")
            self.used.add(address)
            self.op[address], self.imm[address] = opcode, operand

    def image(self):
        return self.op, self.imm


def row_code(row):
    history = [HISTORY_START + HISTORY_SAMPLES * row + offset for offset in range(HISTORY_SAMPLES)]
    stable = STABLE_START + row
    event = EVENT_START + row
    samples = HISTORY[:HISTORY_SAMPLES]
    addresses = dict(zip([*samples, HSTABLE, HEVENT], [*history, stable, event]))
    kernel = [(opcode, addresses.get(operand, operand) if opcode == MAR_L else operand)
              for opcode, operand in history_row_program(samples)]
    shift = [(LOAD_B, 0)]
    for src, dst in reversed(list(zip(history, history[1:]))):
        shift.extend(((MAR_L, src), (LOAD_ACC | SRC_RAM, 0),
                      (MAR_L, dst), (WRITE_RAM | ADD, 0)))
    return history[0], shift, kernel


def schedule_body(template, row, next_table_offset, events):
    body = template[:]

    def place(start, code):
        slots = idle_slots(body.__getitem__, start, len(code))
        for cycle, instruction in zip(slots, code):
            body[cycle] = instruction
        return slots

    cursor = DISPATCH_END
    if row is not None:
        raw, shift, kernel = row_code(row)
        if place(12, [(KSEL, 0)]) != [12] or place(15, [(KSEL, 1 << row)]) != [15]:
            raise ValueError("unexpected KSEL command slot")
        invalidate = [(MAR_L, GATE), (WRITE_RAM, 0)] if events and row == 0 else []
        if place(16, [(MAR_H, 0), *invalidate, *shift])[-1] >= 69:
            raise ValueError("history shift overlaps sample")
        read = [(MAR_L, raw), (LOAD_ACC | SRC_IN, 0), (WRITE_RAM | ADD, 0), (KSEL, 0)]
        if place(69, read) != [69, 70, 71, 72]:
            raise ValueError("unexpected KSEL read slot")
        cursor = place(73, kernel)[-1] + 1
        if events:
            filter_code = score_row(row)
            if row == ROW_COUNT - 1:
                filter_code.extend(publish())
            cursor = place(cursor, filter_code)[-1] + 1

    # Phase holds a one-based table index in 1..18. All variants use the
    # same cyclic successor table, including across the 175-chunk frame.
    end = place(cursor, [(MAR_H, 0), (MAR_L, PHASE_ADDR), (LOAD_B | SRC_RAM, 0),
                         (LOAD_ACC, next_table_offset), (MAR_L | ADD, 0), (LOAD_ACC | SRC_RAM, 0),
                         (LOAD_B, 0), (MAR_L, PHASE_ADDR), (WRITE_RAM | ADD, 0),
                         (MAR_L, SAVED_ACC), (LOAD_ACC | SRC_RAM, 0), (MAR_L, 0)])[-1]
    return body[DISPATCH_END:], end


def boot(table):
    code = [(OUT, 0xC0), (MAR_H, 0), (LOAD_ACC, 0), (LOAD_B, 0)]
    for address, value in table:
        code.extend(((MAR_L, address), (WRITE_RAM, value)))
    # With stable/history zero, the dummy observations cannot cause an
    # early press or any release event during the first three samples.
    for address in range(HISTORY_START, EVENT_START + ROW_COUNT):
        code.extend(((MAR_L, address), (WRITE_RAM, 0)))
    code.extend(((MAR_L, PHASE_ADDR), (WRITE_RAM, 1)))
    if len(code) > BOOT_CYCLES - 2:
        raise ValueError("boot does not fit the first ROM page")
    code.extend([(LOAD_B, 0)] * (BOOT_CYCLES - 2 - len(code)))
    return [*code, (MAR_H, 1), (JMP, 0)]


def emit_event_boot(candidate, reference, dispatch_table):
    # The reset vector and otherwise unused tails of the first call pages
    # hold the boot program. Use explicit SRAM high addresses across jumps.
    values = [*sorted(dispatch_table), *sorted(table_contents().items()), (PHASE_ADDR, 1)]
    clear = [*range(HISTORY_START, EVENT_START + ROW_COUNT), GATE, BLOCKED,
             *range(MAILBOX, MAILBOX + ROW_COUNT)]
    values.extend((address, 0) for address in clear)
    if len(values) != len({address for address, _ in values}):
        raise ValueError("boot tables overlap")

    tail = 0x20  # normal call stubs use offsets 0..11
    page = 0
    steps = 0
    while values:
        offset = tail if page else 0
        prefix = [] if page else [(OUT, 0xC0), (LOAD_ACC, 0), (LOAD_B, 0)]
        capacity = (256 - offset - len(prefix) - 2) // 3
        block, values = values[:capacity], values[capacity:]
        stores = [word for address, value in block
                  for word in ((MAR_H, address >> 8), (MAR_L, address & 255), (WRITE_RAM, value))]
        suffix = [(MAR_H, page + 1), (JMP, tail)] if values else [(MAR_H, 1), (JMP, 0)]
        candidate.emit((page << 8) + offset, [*prefix, *stores, *suffix])
        reference.emit((page << 8) + offset, [*prefix, *([(LOAD_B, 0)] * len(stores)), *suffix])
        steps += len(prefix) + len(stores) + len(suffix)
        page += 1
    return steps


def build_images(events=False):
    op, imm = build_program()
    pages = sorted({imm[(chunk << 8) + 4] for chunk in range(CHUNKS_PER_FRAME)})
    candidate, reference = Rom(), Rom()
    groups = {}
    table = []
    last_work_cycle = 0
    next_table_offset = len(pages) * PERIOD_CHUNKS
    table.extend((next_table_offset + phase + 1, (phase + 1) % PERIOD_CHUNKS + 1)
                 for phase in range(PERIOD_CHUNKS))

    start = (CHUNKS_PER_FRAME + 1) << 8
    for index, page in enumerate(pages):
        base = page << 8
        template = [None] * 6 + list(zip(op[base:base + CHUNK_CYCLES - 6],
                                        imm[base:base + CHUNK_CYCLES - 6]))
        if template[6:DISPATCH_END] != [(LOAD_B, 0)] * (DISPATCH_END - 6):
            raise ValueError("VGA has an event in the expanded dispatch window")
        offset = index * PERIOD_CHUNKS
        groups[page] = offset, start & 0xFF
        # Each pattern shares the low JMP operand across its nine variants.
        # The next group starts in the unused tail of the last variant.
        stride = ((CHUNK_CYCLES - DISPATCH_END + 255) // 256) * 256
        variants = [start + variant * stride for variant in range(ROW_COUNT + 1)]
        for variant, address in enumerate(variants):
            row = variant if variant < ROW_COUNT else None
            body, finish = schedule_body(template, row, next_table_offset, events)
            candidate.emit(address, body)
            last_work_cycle = max(last_work_cycle, finish)
        table.extend((offset + phase + 1, variants[min(phase, ROW_COUNT)] >> 8)
                     for phase in range(PERIOD_CHUNKS))
        start = variants[-1] + CHUNK_CYCLES - DISPATCH_END
        reference.emit(base, template[6:])

    for chunk in range(CHUNKS_PER_FRAME):
        source = chunk << 8
        base = (chunk + 1) << 8
        output = op[source], imm[source]
        next_page = (chunk + 1) % CHUNKS_PER_FRAME + 1
        call = [output, (MAR_H, 0), (MAR_L, 0), (WRITE_RAM, next_page)]
        page = imm[source + 4]
        offset, target_low = groups[page]
        candidate.emit(base, [*call, (MAR_L, SAVED_ACC), (WRITE_RAM | ADD, 0),
                              (MAR_L, PHASE_ADDR), (LOAD_B | SRC_RAM, 0),
                              (LOAD_ACC, offset), (MAR_L | ADD, 0),
                              (MAR_H | SRC_RAM, 0), (JMP, target_low)])
        reference.emit(base, [*call, (MAR_H, page), (JMP, 0)])

    if events:
        boot_cycles = emit_event_boot(candidate, reference, table)
    else:
        boot_cycles = BOOT_CYCLES
        candidate.emit(0, boot(sorted(table)))
        reference.emit(0, [(OUT, 0xC0), (LOAD_ACC, 0), *([(LOAD_B, 0)] * (BOOT_CYCLES - 4)),
                           (MAR_H, 1), (JMP, 0)])
    print(f"scheduler period={PERIOD_CHUNKS * CHUNK_CYCLES} cycles, boot={boot_cycles} cycles, "
          f"{len(candidate.used)} ROM words, highest address={max(candidate.used):#06x}, "
          f"last work cycle={last_work_cycle}, events={events}")
    return reference.image(), candidate.image(), boot_cycles


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--events", action="store_true", help="publish qualified key events")
    parser.add_argument("--tagged-ksel", action="store_true", help="encode KSEL in opcode Flash bit 6")
    args = parser.parse_args()
    reference, candidate, boot_cycles = build_images(args.events)
    if args.tagged_ksel:
        opcodes, immediates = candidate
        candidate = encode_tagged_rom(opcodes, immediates), immediates
        print(f"tagged KSEL words: {audit_tagged_rom(*candidate)}")
    write_images(reference, candidate)
    Path("reports/timed_boot_cycles.hex").write_text(f"{boot_cycles:04x}\n")
