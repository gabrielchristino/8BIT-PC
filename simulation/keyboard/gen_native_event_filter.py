"""Generate ROM and SRAM fixtures for the standalone RTL filter test."""

from pathlib import Path

from build_roms import JMP, MAR_H, ROM_SIZE
from native_event_filter import filter_program, table_contents


def write_hex(name, data, width=2):
    Path("reports", f"{name}.hex").write_text("".join(f"{byte:0{width}x}\n" for byte in data))


def main():
    code = filter_program()
    stop = len(code) + 1
    code.extend(((MAR_H, stop >> 8), (JMP, stop & 0xFF)))
    for index, name in enumerate(("rom_op", "rom_imm")):
        write_hex(name, bytes(word[index] for word in code) + b"\xff" * (ROM_SIZE - len(code)))
    memory = bytearray(b"\xa5" * 32768)
    for addr, value in table_contents().items():
        memory[addr] = value
    write_hex("filter_sram", memory)
    write_hex("filter_cycles", [len(code)], width=4)
    print(f"native filter {len(code) - 2} instructions, {len(table_contents())} SRAM lookup bytes")


if __name__ == "__main__":
    main()
