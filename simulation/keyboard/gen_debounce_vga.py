"""Place a single four-sample row reduction in each VGA routine pattern."""

from pathlib import Path

from build_roms import (
    LINE_CYCLES, LINES_PER_CHUNK, LINES_PER_FRAME, LOAD_B, MAR_H, MAR_L, OUT,
    build_program,
)
from test_native_scan import HISTORY, history_row_program


SAVED_ACC = 0xC0
CHUNK_CYCLES = LINE_CYCLES * LINES_PER_CHUNK


def place_row(op, imm, page, code):
    # Cycle 6 establishes OPB=0. From there the only gaps allowed in the
    # kernel are OUT IMM instructions, which preserve ACC, OPB and MAR.
    base = page << 8
    idle = []
    for cycle in range(7, CHUNK_CYCLES - 4):
        address = base + cycle - 6
        instruction = (op[address], imm[address])
        if instruction == (LOAD_B, 0):
            idle.append(address)
        elif instruction[0] != OUT:
            raise ValueError(f"register or memory barrier at {address:#06x}")
        if len(idle) == len(code):
            for address, (opcode, operand) in zip(idle, code):
                op[address], imm[address] = opcode, operand
            return idle[-1] - base + 6
    raise ValueError(f"row reduction exceeds VGA idle slots on page {page:#04x}")


def build_candidate():
    op, imm = build_program()
    pages = sorted({imm[(chunk << 8) + 4]
                    for chunk in range(LINES_PER_FRAME // LINES_PER_CHUNK)})
    kernel = history_row_program(HISTORY[:4])
    for page in pages:
        if (op[page << 8], imm[page << 8]) != (LOAD_B, 0):
            raise ValueError(f"OPB is not cleared at entry to page {page:#04x}")
        # Run the kernel's MAR_H clear before saving ACC via ADD with OPB=0.
        # MAR_L was zero at the call; MAR_H held the target page.
        code = [kernel[0], (MAR_L, SAVED_ACC), (0x15, 0), *kernel[1:],
                (MAR_L, SAVED_ACC), (0x06, 0), (LOAD_B, 0),
                (MAR_L, 0), (MAR_H, page)]
        finish = place_row(op, imm, page, code)
        print(f"routine {page:#04x}: {len(code)} slots, last cycle {finish}")
    return op, imm


def main():
    reference = build_program()
    candidate = build_candidate()
    for prefix, (op, imm) in (("ref", reference), ("rom", candidate)):
        for name, data in (("op", op), ("imm", imm)):
            Path(f"reports/{prefix}_{name}.hex").write_text(
                "".join(f"{byte:02x}\n" for byte in data))


if __name__ == "__main__":
    main()
