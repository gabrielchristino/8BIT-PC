"""Gera as imagens das quatro Flash para a ISA especificada."""

from pathlib import Path


ROM_SIZE = 1 << 17
ACTIVE_BANK_SIZE = ROM_SIZE // 2
ROOT = Path(__file__).resolve().parent

SRC_IMM = 0
SRC_RAM = 2
LOAD_B = 0
OUT = 2 << 2
MAR_L = 3 << 2
MAR_H = 4 << 2
WRITE_RAM = 5 << 2
JMP = 6 << 2

LINE_CYCLES = 200
LINES_PER_FRAME = 525
LINES_PER_CHUNK = 3
BAR_COLORS = (0x03, 0x0C, 0x30, 0x0F, 0x33, 0x3C, 0x3F, 0x15)


def build_alu():
    erased = b'\xff' * ROM_SIZE
    add = bytearray(erased)
    nand = bytearray(erased)
    for address in range(ACTIVE_BANK_SIZE):
        operand_a = address & 0xFF
        operand_b = address >> 8
        add[address] = (operand_a + operand_b) & 0xFF
        nand[address] = ~(operand_a & operand_b) & 0xFF
    return add, nand


def build_program(line_cycles=LINE_CYCLES):
    if line_cycles not in (199, 200):
        raise ValueError('unsupported line geometry')
    # O banco inacessível (A16=1) permanece apagado. O banco OP ativo usa
    # LOAD_B para preencher endereços sem outra operação.
    op = bytearray(1 << 16) + bytearray(b'\xff' * (1 << 16))
    imm = bytearray(b'\xff' * ROM_SIZE)
    occupied = set()

    def emit(address, opcode, immediate=0):
        if address in occupied or not 0 <= address < (1 << 16):
            raise ValueError(f"Endereço de programa inválido ou repetido: {address:#06x}")
        occupied.add(address)
        op[address] = opcode
        imm[address] = immediate

    # Cada página de chamada grava a próxima página na SRAM[0]. As rotinas
    # compartilhadas usam esse valor para retornar no último ciclo do bloco.
    routine_pages = {}
    chunk_cycles = LINES_PER_CHUNK * line_cycles
    chunk_count = LINES_PER_FRAME // LINES_PER_CHUNK
    for chunk in range(chunk_count):
        first_line = chunk * LINES_PER_CHUNK
        lines = range(first_line, first_line + LINES_PER_CHUNK)
        pattern = tuple((line < 480, 490 <= line < 492) for line in lines)
        if pattern not in routine_pages:
            page = 0xE0 + 3 * len(routine_pages)
            routine_pages[pattern] = page
            events = {}
            for line_index, (visible, vsync_active) in enumerate(pattern):
                offset = line_index * line_cycles
                vsync = 0 if vsync_active else 0x80
                if visible:
                    for bar, color in enumerate(BAR_COLORS):
                        events[offset + bar * 20] = (OUT, vsync | 0x40 | color)
                events[offset + line_cycles - 40] = (OUT, vsync | 0x40)
                events[offset + line_cycles - 36] = (OUT, vsync)
                events[offset + line_cycles - 12] = (OUT, vsync | 0x40)
                if not visible:
                    events[offset] = (OUT, vsync | 0x40)

            events[chunk_cycles - 4] = (MAR_H, 0)
            events[chunk_cycles - 3] = (MAR_H | SRC_RAM, 0)
            events[chunk_cycles - 1] = (JMP, 0)
            # Os seis primeiros ciclos são executados na página de chamada.
            for cycle in range(6, chunk_cycles):
                emit((page << 8) + cycle - 6, *events.get(cycle, (LOAD_B, 0)))

        base = chunk << 8
        first_visible, first_vsync_active = pattern[0]
        initial_out = (0 if first_vsync_active else 0x80) | 0x40
        if first_visible:
            initial_out |= BAR_COLORS[0]
        emit(base, OUT, initial_out)
        emit(base + 1, MAR_H, 0)
        emit(base + 2, MAR_L, 0)
        emit(base + 3, WRITE_RAM, (chunk + 1) % chunk_count)
        emit(base + 4, MAR_H, routine_pages[pattern])
        emit(base + 5, JMP, 0)

    return op, imm


def main():
    op, imm = build_program()
    alu_add, alu_nand = build_alu()
    images = (("alu_add.bin", alu_add), ("alu_nand.bin", alu_nand), ("rom_op.bin", op), ("rom_imm.bin", imm))
    for filename, image in images:
        (ROOT / filename).write_bytes(image)
        print(f"{filename}: {len(image):,} bytes")


if __name__ == "__main__":
    main()
