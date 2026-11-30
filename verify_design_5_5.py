#!/usr/bin/env python3
"""Contraprovas de compatibilidade e temporização da netlist proposta para a Rev. 6."""

from verify_design_5 import CheckResult


ISA_SOURCES = ("IMM", "ULA", "SRAM", "IN")
REV6_SOURCES = ("IMM", "SRAM", "ULA", "IN")
ISA_DESTINATIONS = ("OPB", "ACC", "OUT", "MAR_L", "MAR_H", "SRAM", "JMP", "JNEG")
REV6_DESTINATIONS = ("OPB", "ACC", "OUT", "MAR_L", "SRAM", "JMP", "JZ", "NOP")

# Atrasos referidos ao oscilador, em ns, sem incluir propagação da placa.
# TI SN74ACT74, SN74ACT08, SN74ACT00, CD74ACT161, CD74ACT138,
# SN74ACT245 e Microchip SST39SF010A-70.
FF_RISE_MIN, FF_RISE_MAX = 4.0, 13.0
FF_FALL_MIN, FF_FALL_MAX = 3.0, 11.5
FF_SETUP = 3.5
AND_MIN, AND_MAX = 1.0, 10.0
NAND_RISE_MIN, NAND_RISE_MAX = 1.0, 9.5
NAND_FALL_MIN, NAND_FALL_MAX = 1.0, 8.0
PC_Q_MIN, PC_Q_MAX = 4.2, 15.0
PC_LOAD_SETUP = 5.3
FLASH_AA_MAX, FLASH_OH_MIN, FLASH_OE_MAX = 70.0, 0.0, 35.0
DECODER_ADDR_MIN = 3.1
TRANSCEIVER_DISABLE_MAX = 11.0


def verify_hardware():
    source_changes = {op for op in range(256) if ISA_SOURCES[op & 3] != REV6_SOURCES[op & 3]}
    destination_changes = {op for op in range(256) if ISA_DESTINATIONS[(op >> 2) & 7] != REV6_DESTINATIONS[(op >> 2) & 7]}
    changed_opcodes = len(source_changes | destination_changes)

    # As duas instruções abaixo isolam leitura e escrita com o pinout Rev. 6.
    # A=BUS e B=SRAM. DIR alto envia A→B; OE baixo habilita a saída da SRAM.
    write_op, read_op = 0x10, 0x01
    write_dir_high, read_dir_high = [((op >> 2) & 7) != 4 for op in (write_op, read_op)]
    write_sram_oe_n = write_dir_high  # Ligação literal a ~DST_SRAM.
    ram_to_ram_op = 0x11
    writes_while_read_selected = (ram_to_ram_op & 3) == 1 and ((ram_to_ram_op >> 2) & 7) == 4

    # Mantém o lançamento do PC por FF2A da revisão anterior. É o caso
    # mais favorável para setup de LOAD dentre as duas bordas propostas.
    pc_rise_min = 160 + FF_RISE_MIN
    next_op_change_min = pc_rise_min + PC_Q_MIN + FLASH_OH_MIN
    opcode_valid_max = FF_RISE_MAX + PC_Q_MAX + FLASH_AA_MAX
    select_window_open_min = 80 + FF_RISE_MIN
    # Caminho mais simples Q1 → NAND OE → 245 no fim do ciclo.
    last_driver_off_max = 160 + FF_FALL_MAX + NAND_RISE_MAX + TRANSCEIVER_DISABLE_MAX
    even_ideal_flash_enable = opcode_valid_max + FLASH_OE_MAX

    s3_assert_max = 120 + FF_RISE_MAX + AND_MAX
    s3_release_max = 160 + FF_FALL_MAX + AND_MAX
    cap_sample_first_min = 140 + NAND_RISE_MIN
    cap_sample_next_min = 180 + NAND_RISE_MIN
    cap_release_min = cap_sample_next_min + FF_FALL_MIN
    cap_assert_max = 140 + NAND_RISE_MAX + FF_RISE_MAX
    pc_load_deadline = pc_rise_min - PC_LOAD_SETUP

    # Com o CAP ainda alto, a mudança de DEST em 0x08 → 0x00 pode
    # produzir borda em CLK_OPB após decoder, inversão e AND.
    next_clock_min = next_op_change_min + DECODER_ADDR_MIN + NAND_RISE_MIN + AND_MIN

    # Implementação direta de WE: AND(S3, DST_SRAM) seguida de NAND
    # com ~OSC. Com DST já estável, o prequalificador ainda pode chegar
    # a 153 ns. Usar os atrasos tardios de descida e cedo de subida da
    # NAND permite somente 1 ns de pulso no orçamento independente.
    prequalified_write_max = s3_assert_max + AND_MAX
    we_assert_max = max(prequalified_write_max, 140 + NAND_RISE_MAX) + NAND_FALL_MAX
    we_release_min = 160 + NAND_FALL_MIN + NAND_RISE_MIN
    we_width_budget = we_release_min - we_assert_max

    return (
        CheckResult("ISA: fontes", not source_changes,
                    f"SRC 01 e 10 trocados em {len(source_changes)}/256 opcodes; o firmware usa 10 para ler a SRAM."),
        CheckResult("ISA: destinos", not destination_changes,
                    f"Seleção em OP[4:2] correta. Os destinos mudam em {len(destination_changes)}/256 opcodes; ao todo, {changed_opcodes}/256 mudam a fonte ou o destino. 0x10 era MAR_H, 0x14 era escrita, 0x18 era JMP e 0x1C–0x1F eram JNEG."),
        CheckResult("SRAM: polaridade e intertravamento", write_dir_high and not read_dir_high and write_sram_oe_n and not writes_while_read_selected,
                    "Com A=BUS e B=SRAM, ~DST_SRAM inverte DIR e mantém ~OE da SRAM baixo no ciclo de escrita. A equação de WE também permite SRC=SRAM com DST=SRAM (0x11)."),
        CheckResult("BUS: estabilidade e isolamento", select_window_open_min >= opcode_valid_max and last_driver_off_max <= next_op_change_min,
                    f"BUS_WIN pode abrir a {select_window_open_min:g} ns com OP em transição até {opcode_valid_max:g} ns. O driver anterior pode ficar ativo até {last_driver_off_max:g} ns com o próximo OP mudando a partir de {next_op_change_min:g} ns."),
        CheckResult("BUS: Flash da ULA até 125 ns", even_ideal_flash_enable <= 125,
                    f"Se a Flash recém-selecionada receber ~OE a {opcode_valid_max:g} ns, o dado só é garantido a {even_ideal_flash_enable:g} ns, mesmo com atraso de decodificação zero."),
        CheckResult("FF_CAP: setup e limpeza", cap_sample_first_min - s3_assert_max >= FF_SETUP and cap_sample_next_min - s3_release_max >= FF_SETUP,
                    f"S3 pode subir a {s3_assert_max:g} ns para clock a {cap_sample_first_min:g} ns. Na limpeza, pode cair a {s3_release_max:g} ns para clock a {cap_sample_next_min:g} ns. Setup exigido: {FF_SETUP:g} ns."),
        CheckResult("CAP_EN: uma captura por instrução", next_clock_min >= cap_release_min,
                    f"Com CAP_EN alto, 0x08 → 0x00 pode gerar nova subida em CLK_OPB a {next_clock_min:g} ns. CAP_EN só começa a poder cair a {cap_release_min:g} ns, mesmo sem perder a amostragem de limpeza."),
        CheckResult("PC: setup de ~LOAD", cap_assert_max <= pc_load_deadline,
                    f"CAP_EN pode subir a {cap_assert_max:g} ns e ~LOAD precisa estar estável a {pc_load_deadline:g} ns, antes mesmo da lógica de qualificação e inversão."),
        CheckResult("SRAM: largura mínima de ~WE", we_width_budget >= 9,
                    f"Para AND(S3,DST) seguida de NAND com ~OSC, o orçamento permite início a {we_assert_max:g} ns e fim a {we_release_min:g} ns ({we_width_budget:g} ns contra os 9 ns exigidos pela proposta)."),
    )


def main():
    checks = verify_hardware()
    for result in checks:
        print(f"[{'PASS' if result.passed else 'FAIL'}] {result.name} — {result.detail}")
    return 0 if all(result.passed for result in checks) else 1


if __name__ == '__main__':
    raise SystemExit(main())
