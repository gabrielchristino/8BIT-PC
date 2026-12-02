"""Encode and audit the opcode-Flash tag used by the discrete KSEL decoder."""

from build_roms import ACTIVE_BANK_SIZE, ROM_SIZE


KSEL = 0x20
KSEL_TAG = 0x40
TAGGED_KSEL = KSEL | KSEL_TAG
ROW_MASKS = {0, *(1 << bit for bit in range(8))}


def audit_tagged_rom(opcodes, immediates):
    if len(opcodes) != ROM_SIZE or len(immediates) != ROM_SIZE:
        raise ValueError("invalid opcode or immediate ROM size")
    if opcodes[ACTIVE_BANK_SIZE:] != b"\xff" * ACTIVE_BANK_SIZE:
        raise ValueError("inactive opcode bank is not erased")
    tagged = 0
    for address, opcode in enumerate(opcodes[:ACTIVE_BANK_SIZE]):
        if opcode == TAGGED_KSEL:
            if immediates[address] not in ROW_MASKS:
                raise ValueError(f"invalid KSEL row mask at {address:#06x}")
            tagged += 1
        elif opcode >= KSEL_TAG or opcode == KSEL:
            raise ValueError(f"invalid opcode tag at {address:#06x}: {opcode:#04x}")
    return tagged


def encode_tagged_rom(opcodes, immediates):
    if len(opcodes) != ROM_SIZE or any(opcode >= KSEL_TAG for opcode in opcodes[:ACTIVE_BANK_SIZE]):
        raise ValueError("expected a plain six-bit opcode image")
    tagged = bytearray(opcodes)
    for address, opcode in enumerate(tagged[:ACTIVE_BANK_SIZE]):
        if opcode == KSEL:
            tagged[address] = TAGGED_KSEL
    audit_tagged_rom(tagged, immediates)
    return tagged
