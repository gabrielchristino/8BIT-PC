#!/usr/bin/env python3
"""Auditoria da Rev. 8 com relógio parametrizável e margens em ns."""

from argparse import ArgumentParser
from math import isfinite

from verify_design_5 import CheckResult
from verify_design_5_5 import (
    AND_MAX,
    FF_FALL_MAX,
    FF_FALL_MIN,
    FF_RISE_MAX,
    FF_RISE_MIN,
    FLASH_AA_MAX,
    FLASH_OH_MIN,
    NAND_FALL_MAX,
    NAND_RISE_MAX,
    NAND_RISE_MIN,
    PC_Q_MAX,
    PC_Q_MIN,
    TRANSCEIVER_DISABLE_MAX,
)


TICK_NS = 32.0
NUM_PHASES = 5
VGA_CYCLE_NS = 160.0


def johnson_states():
    """Simula D0=~Q2, D1=Q0, D2=Q1 até voltar ao reset 000."""
    states = []
    state = 0
    while True:
        states.append(state)
        state = ((state << 1) & 7) | (1 ^ (state >> 2))
        if state == 0:
            return states


def write_req(op):
    """Equação combinacional da Rev. 8, independente de G1 e OP[7:5]."""
    op0, op1, op2, op3, op4 = (bool(op & (1 << bit)) for bit in range(5))
    return op4 and not op3 and op2 and not (op1 and not op0)


def verify_hardware(tick_ns, driver_disable_ns):
    states = johnson_states()
    closed_trace = " → ".join(f"{state:03b}" for state in (*states, states[0]))
    forced_wrap_bits = (states[NUM_PHASES - 1] ^ states[0]).bit_count()
    cycle_ns = NUM_PHASES * tick_ns
    phase3_start = 3 * tick_ns
    phase4_start = 4 * tick_ns

    write_req_ok = all(write_req(op) == (((op >> 2) & 7) == 5 and (op & 3) != 2) for op in range(256))

    # O restante é um orçamento condicional: concede um contador módulo 5,
    # PC lançado na virada e uma fase 3 registrada em uma saída direta.
    # A frequência de OSC não altera a propagação do PC nem tAA da Flash.
    op_valid = FF_RISE_MAX + PC_Q_MAX + FLASH_AA_MAX
    next_op_change = cycle_ns + FF_RISE_MIN + PC_Q_MIN + FLASH_OH_MIN
    phase_on_min = phase3_start + FF_RISE_MIN
    phase_on_max = phase3_start + FF_RISE_MAX
    source_select_valid = op_valid + NAND_RISE_MAX + AND_MAX

    # Realização direta com ANDs de duas entradas: as conjunções de
    # destino e de fonte são paralelas; o caminho OP4→WRITE_REQ tem 3 ANDs.
    write_req_valid = op_valid + 3 * AND_MAX
    bus_off = phase4_start + FF_FALL_MAX + NAND_RISE_MAX + driver_disable_ns

    # A2: ULA→245→BUS→245 da SRAM. Concede SRAM em modo de escrita e
    # operandos da ULA prontos antes da abertura da janela.
    enable_max = 12.0
    data_delay = 9.0
    sram_setup = 9.0
    alu_bus_valid = max(phase_on_max, source_select_valid) + NAND_FALL_MAX + enable_max
    sram_data_valid = alu_bus_valid + data_delay
    write_ready = sram_data_valid + sram_setup
    we_end_min = phase4_start + FF_FALL_MIN + NAND_RISE_MIN
    # A referência comum dos dois caminhos é a queda do sinal de fase.
    # O 245 em escrita pode liberar os próprios pinos DQ antes de WE↑.
    write_driver_disable_min = 1.0
    hold_margin = NAND_RISE_MIN + write_driver_disable_min - NAND_RISE_MAX

    return (
        CheckResult("Cadência VGA pretendida", cycle_ns == VGA_CYCLE_NS,
                    f"Módulo 5 a {tick_ns:g} ns/tick daria {cycle_ns:g} ns ({1000 / cycle_ns:.4g} MHz)."),
        CheckResult("Johnson de 3 bits como divisor por 5", len(states) == NUM_PHASES,
                    f"{closed_trace}. Divisor por {len(states)}: {len(states) * tick_ns:g} ns; truncar após o quinto estado muda {forced_wrap_bits} bits de uma vez."),
        CheckResult("WRITE_REQ independente de G1", write_req_ok,
                    "256 opcodes verificados; usa somente OP[4:0] e bloqueia 0x16."),
        CheckResult("WRITE_REQ antes de BUS_WIN", write_req_valid <= phase_on_min,
                    f"WRITE_REQ a {write_req_valid:g} ns; BUS_WIN a partir de {phase_on_min:g} ns (margem {phase_on_min - write_req_valid:+.1f} ns)."),
        CheckResult("Seleção estável na abertura do barramento", source_select_valid <= phase_on_min,
                    f"OP a {op_valid:g} ns; SEL a {source_select_valid:g} ns; abertura a partir de {phase_on_min:g} ns (margem {phase_on_min - source_select_valid:+.1f} ns)."),
        CheckResult("Hi-Z antes da próxima mudança de OP", bus_off <= next_op_change,
                    f"Mesmo concedendo fase registrada e uma NAND de OE, t_off,max={bus_off:g} ns (245={driver_disable_ns:g} ns), t_op_change,min={next_op_change:g} ns; margem {next_op_change - bus_off:+.1f} ns."),
        CheckResult("Setup de escrita ULA → SRAM", write_ready < we_end_min,
                    f"Dado na SRAM a {sram_data_valid:g} ns; com t_DW, fim de WE precisa ser após {write_ready:g} ns. ~WE pode subir a {we_end_min:g} ns (margem {we_end_min - write_ready:+.1f} ns)."),
        CheckResult("Hold na escrita com fechamento comum", hold_margin >= 0,
                    f"Se WE e o 245 de escrita forem desabilitados pela mesma fase, o 245 pode soltar DQ {abs(hold_margin):g} ns antes de WE subir."),
        CheckResult("Borda única de captura", False,
                    "A Rev. 8 não especifica a origem do clock de captura nem as equações de transição do módulo 5."),
    )


def report(tick_ns=TICK_NS, driver_disable_ns=TRANSCEIVER_DISABLE_MAX):
    checks = verify_hardware(tick_ns, driver_disable_ns)
    for result in checks:
        print(f"[{'PASS' if result.passed else 'FAIL'}] {result.name} — {result.detail}")
    return 0 if all(result.passed for result in checks) else 1


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--tick-ns", type=float, default=TICK_NS)
    parser.add_argument("--driver-disable-ns", type=float, default=TRANSCEIVER_DISABLE_MAX)
    args = parser.parse_args()
    if any(not isfinite(value) or value <= 0 for value in (args.tick_ns, args.driver_disable_ns)):
        parser.error("Os atrasos devem ser positivos e finitos.")
    return report(args.tick_ns, args.driver_disable_ns)


if __name__ == '__main__':
    raise SystemExit(main())
