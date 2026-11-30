"""Valida as ROMs com um modelo por ciclo da ISA, sem modelo elétrico."""

from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
from sys import exit
from xml.etree.ElementTree import ParseError

from verify_design_8 import report as verify_rev8
from verify_design_9 import CAPTURE_NETLIST, DEFAULT_NETLIST, verify_capture, verify_divider
from verify_rev9_integrated import DEFAULT_NETLIST as INTEGRATED_NETLIST, report as verify_integrated


ROOT = Path(__file__).resolve().parent
ROM_SIZE = 131_072
ACTIVE_BANK_SIZE = ROM_SIZE // 2
LINE_CYCLES = 200
FRAME_LINES = 525
FRAME_CYCLES = LINE_CYCLES * FRAME_LINES
CLOCK_HZ = 6_250_000


class VerificationError(Exception):
    pass


def check(condition, message):
    if not condition:
        raise VerificationError(message)


def load_rom(filename):
    image = (ROOT / filename).read_bytes()
    check(len(image) == ROM_SIZE, f"Tamanho incorreto de {filename}: {len(image)}")
    return image


def check_alu(add, nand_image):
    erased = b'\xff' * ACTIVE_BANK_SIZE
    check(add[ACTIVE_BANK_SIZE:] == nand_image[ACTIVE_BANK_SIZE:] == erased, "Banco superior da ULA não está apagado")
    for address in range(ACTIVE_BANK_SIZE):
        a = address & 0xFF
        b = address >> 8
        if add[address] != (a + b) % 256 or nand_image[address] != (0xFF ^ (a & b)):
            raise VerificationError(f"Tabela da ULA divergente no endereço {address:#07x}")


def nand(a, b):
    return not (a and b)


def source_enables_n(op):
    op0 = bool(op & 1)
    op1 = bool(op & 2)
    not_op0 = nand(op0, op0)
    not_op1 = nand(op1, op1)
    return (
        nand(not_op1, not_op0),
        nand(not_op1, op0),
        nand(op1, not_op0),
        nand(op1, op0),
    )


def destination_outputs_n(op, strobe):
    """74ACT138 com o strobe ativo alto em G1 e G2A/G2B em GND."""
    address = (op >> 2) & 7
    return tuple(not strobe or output != address for output in range(8))


def ram_write_n(y5_n, ram_oe_n):
    return nand(nand(y5_n, y5_n), ram_oe_n)


def pc_load_n(op, acc_negative):
    op2, op3, op4 = (bool(op & mask) for mask in (0x04, 0x08, 0x10))
    allow_jump = nand(op2, nand(acc_negative, acc_negative))
    jump_group_n = nand(op3, op4)
    return nand(nand(jump_group_n, jump_group_n), allow_jump)


def check_control():
    for op in range(256):
        enables_n = source_enables_n(op)
        check(enables_n == tuple(source != (op & 3) for source in range(4)), f"OE incorreto para OP={op:#04x}")
        dest = (op >> 2) & 7
        active = destination_outputs_n(op, strobe=True)
        idle = destination_outputs_n(op, strobe=False)
        rising = [output for output in range(5) if not active[output] and idle[output]]
        check(rising == ([dest] if dest < 5 else []), f"Clock de destino incorreto para OP={op:#04x}")
        check(ram_write_n(idle[5], enables_n[2]), f"WE ativo fora do strobe para OP={op:#04x}")
        writes = not ram_write_n(active[5], enables_n[2])
        check(writes == (dest == 5 and (op & 3) != 2), f"WE incorreto para OP={op:#04x}")
        for acc_negative in (False, True):
            jump = dest == 6 or (dest == 7 and acc_negative)
            check(pc_load_n(op, acc_negative) != jump, f"PC_LOAD incorreto para OP={op:#04x}")


def simulate(op_rom, imm_rom, alu_banks, cycles, keyboard=0b11):
    pc = 0
    acc = opb = out = mar_l = mar_h = None
    ram = {}
    trace = bytearray()
    contention_count = 0
    blocked_writes = 0
    sources = Counter()

    for cycle in range(cycles):
        op, imm = op_rom[pc], imm_rom[pc]
        select = op & 0b11
        destination = (op >> 2) & 0b111
        # Tabela lógica da ISA, sem atrasos ou transientes dos sinais de OE.
        enables_n = source_enables_n(op)
        enables = tuple(not value for value in enables_n)
        driver_count = sum(enables)
        contention_count += driver_count > 1
        check(driver_count > 0, f"BUS sem fonte no ciclo {cycle}")
        ram_oe = enables[2]
        # Modelo lógico com a instrução estável durante a fase de escrita.
        active_destinations_n = destination_outputs_n(op, strobe=True)
        ram_write = not ram_write_n(active_destinations_n[5], enables_n[2])
        blocked_writes += destination == 5 and ram_oe
        sources[select] += 1

        if ram_oe or ram_write:
            check(mar_l is not None and mar_h is not None, f"MAR indefinido no ciclo {cycle}")
            ram_address = ((mar_h & 0x7F) << 8) | mar_l
        if enables[0]:
            bus = imm
        elif enables[1]:
            check(acc is not None and opb is not None, f"ACC ou OPB indefinido no ciclo {cycle}")
            bus = alu_banks[(op >> 5) & 1][(opb << 8) | acc]
        elif ram_oe:
            check(ram_address in ram, f"Leitura antes de inicializar SRAM no ciclo {cycle}")
            bus = ram[ram_address]
        else:
            bus = keyboard & 0b11

        # A queda do strobe faz a saída selecionada do 138 subir.
        if destination == 0:
            opb = bus
        elif destination == 1:
            acc = bus
        elif destination == 2:
            out = bus
        elif destination == 3:
            mar_l = bus
        elif destination == 4:
            mar_h = bus
        elif ram_write:
            ram[ram_address] = bus

        check(out is not None, f"OUT indefinido no ciclo {cycle}")
        trace.append(out)

        # O próximo flanco de subida de SYS_CLK carrega ou incrementa o PC.
        if destination == 7:
            check(acc is not None, f"ACC indefinido em JNEG no ciclo {cycle}")
        acc_negative = acc is not None and (acc & 0x80) != 0
        jump = not pc_load_n(op, acc_negative)
        if jump:
            check(mar_h is not None, f"MAR_H indefinido em salto no ciclo {cycle}")
            pc = (mar_h << 8) | imm
        else:
            pc = (pc + 1) & 0xFFFF

    return trace, contention_count, blocked_writes, sources, pc


def check_operand_register(alu_banks):
    # LOAD_B recebe IMM, um resultado anterior da ULA, SRAM e PS/2.
    instructions = (
        (0x08, 0x00), (0x04, 0xEF), (0x00, 0x34), (0x09, 0), (0x29, 0),
        (0x01, 0), (0x09, 0), (0x0C, 0), (0x10, 0), (0x14, 0x13),
        (0x16, 0), (0x02, 0), (0x09, 0), (0x03, 0), (0x09, 0),
        (0x15, 0), (0x0A, 0), (0x35, 0), (0x0A, 0),
    )
    op, imm = (bytes(column) for column in zip(*instructions))
    trace, contentions, blocked_writes, _, _ = simulate(op, imm, alu_banks, len(op), keyboard=2)
    expected = {3: 0x23, 4: 0xDB, 6: 0x12, 12: 0x02, 14: 0xF1, 16: 0xF1, 18: 0xFD}
    for cycle, result in expected.items():
        check(trace[cycle] == result, f"ULA divergente no ciclo {cycle} do teste de OPB")
    check(contentions == 0 and blocked_writes == 1, "Intertravamento de escrita da SRAM incorreto")


def check_sram_turnaround(alu_banks):
    # Seleciona leitura e escrita em ciclos adjacentes, no mesmo endereço.
    op = bytes([0x08, 0x0C, 0x10, 0x14, 0x0A, 0x14, 0x0A])
    imm = bytes([0, 0x23, 0x01, 0x3C, 0, 0xA7, 0])
    trace, contentions, blocked_writes, _, _ = simulate(op, imm, alu_banks, len(op))
    check(trace[3:] == bytes([0, 0x3C, 0x3C, 0xA7]), "Falha em escrita → leitura → escrita da SRAM")
    check(contentions == 0 and blocked_writes == 0, "Controle lógico da SRAM incorreto na troca de direção")


def check_alu_feedback(alu_banks):
    op = bytes([0x08, 0x04, 0x00, 0x05, 0x01, 0x09])
    imm = bytes([0, 3, 5, 0, 0, 0])
    trace, contentions, blocked_writes, sources, _ = simulate(op, imm, alu_banks, len(op))
    check(trace[-1] == 21 and sources[1] == 3 and contentions == blocked_writes == 0,
          "ULA→ACC→ULA→OPB divergiu da ISA")


def falling_edges(trace, mask):
    return [index for index in range(1, len(trace)) if trace[index - 1] & mask and not trace[index] & mask]


def verify_video(trace):
    hsync = falling_edges(trace, 0x40)
    vsync = falling_edges(trace, 0x80)
    check(hsync == list(range(164, len(trace), LINE_CYCLES)), "Bordas de HSYNC incorretas")
    check(vsync == [490 * LINE_CYCLES, FRAME_CYCLES + 490 * LINE_CYCLES], "Bordas de VSYNC incorretas")
    colors = [trace[bar * 20] & 0x3F for bar in range(8)]
    check(len(set(colors)) == 8, "A primeira linha precisa ter oito cores distintas")

    for cycle, value in enumerate(trace):
        line, column = divmod(cycle % FRAME_CYCLES, LINE_CYCLES)
        hsync_low = 164 <= column < 188
        vsync_low = 490 <= line < 492
        rgb = colors[column // 20] if line < 480 and column < 160 else 0
        expected = (0 if hsync_low else 0x40) | (0 if vsync_low else 0x80) | rgb
        if value != expected:
            raise VerificationError(f"VGA divergente no ciclo {cycle}, linha {line}, coluna {column}")

    return hsync[1] - hsync[0], vsync[1] - vsync[0], colors


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--isa-only", action="store_true", help="Testa a ISA e o controle em lógica ideal, sem verificar setup.")
    parser.add_argument("--clock-hz", type=int, default=CLOCK_HZ, help="Frequência usada para converter os ciclos VGA em tempo no modelo.")
    parser.add_argument("--divider-netlist", type=Path, metavar="XML", help="Confere também o divisor na netlist KiCad exportada em XML.")
    parser.add_argument("--capture-netlist", type=Path, metavar="XML", help="Confere também a netlist dos clocks dos destinos.")
    parser.add_argument("--integrated-netlist", type=Path, default=INTEGRATED_NETLIST, metavar="XML",
                        help="Netlist integrada usada pela auditoria física Rev. 9.")
    parser.add_argument("--audit-revision", choices=(8, 9), type=int, default=9,
                        help="Auditoria física da Rev. 9 ou reprodução do orçamento histórico da Rev. 8.")
    args = parser.parse_args()
    if args.clock_hz <= 0:
        parser.error("--clock-hz precisa ser positivo.")

    print(f"Escopo: ROMs e modelo lógico da ISA. Frequência assumida no tempo do VGA: {args.clock_hz / 1e6:g} MHz.")
    alu_banks = (load_rom("alu_add.bin"), load_rom("alu_nand.bin"))
    op_rom = load_rom("rom_op.bin")
    imm_rom = load_rom("rom_imm.bin")
    check_alu(*alu_banks)
    check_control()
    check_operand_register(alu_banks)
    check_sram_turnaround(alu_banks)
    check_alu_feedback(alu_banks)
    print("OPB: soma e NAND conferidas. Clocks de destino, OE, WE e PC_LOAD conferidos em lógica ideal.")
    print("SRAM: dados conferidos em escrita → leitura e leitura → escrita consecutivas, em lógica ideal.")
    print("Controle com 74ACT138: 13 NANDs para OE (6), WE (2) e PC_LOAD (5), além da geração do strobe.")

    trace, contention_count, blocked_writes, sources, pc = simulate(op_rom, imm_rom, alu_banks, 2 * FRAME_CYCLES)
    check(pc == 0, f"PC não retornou à entrada do quadro: {pc:#06x}")
    check(contention_count == 0, "Conflito de drivers no modelo lógico de BUS")
    check(blocked_writes == 0, "O firmware tentou escrever usando a SRAM como fonte")
    check(sources[2] == 2 * FRAME_LINES // 3, "Número de leituras de retorno da SRAM inesperado")
    hperiod, vperiod, colors = verify_video(trace)
    print(f"Ciclos simulados: {len(trace):,}")
    print(f"BUS_CONTENTION_COUNT = {contention_count} (lógico)")
    print(f"HSYNC: {hperiod} ciclos; {1e6 * hperiod / args.clock_hz:.1f} us")
    print(f"VSYNC: {vperiod // hperiod} linhas; {1e3 * vperiod / args.clock_hz:.1f} ms; {args.clock_hz / vperiod:.2f} Hz")
    print("RGB das oito barras:", " ".join(f"0x{color:02X}" for color in colors))
    print(f"ULA: {2 * ACTIVE_BANK_SIZE} entradas conferidas. Seleções pelo firmware de vídeo: {sources[1]}")
    if args.divider_netlist or (not args.isa_only and args.audit_revision == 9):
        verify_divider(args.divider_netlist or DEFAULT_NETLIST)
        print("Netlist Rev. 9: pinagem, sequência do divisor e PC_CLK com clear assíncrono conferidos.")
    if args.capture_netlist or (not args.isa_only and args.audit_revision == 9):
        verify_capture(args.capture_netlist or CAPTURE_NETLIST)
        print("Netlist Rev. 9: decodificador e clocks registrados dos cinco destinos conferidos; dado nos registros ainda sem verificação física.")
    if args.isa_only:
        return 0
    if args.audit_revision == 8:
        return verify_rev8()
    return verify_integrated(args.integrated_netlist)


if __name__ == "__main__":
    try:
        exit(main())
    except (OSError, ParseError, KeyError, ValueError, VerificationError) as error:
        exit(f"Falha: {error}")
