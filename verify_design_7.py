#!/usr/bin/env python3
"""Audita as equações da Rev. 7 e os dois mapeamentos de fase propostos."""

from verify_design_5 import CheckResult
from verify_design_5_5 import (
    AND_MAX,
    AND_MIN,
    FF_FALL_MAX,
    FF_FALL_MIN,
    FF_RISE_MAX,
    FF_SETUP,
    NAND_FALL_MAX,
    NAND_RISE_MAX,
    NAND_RISE_MIN,
    PC_Q_MIN,
    TRANSCEIVER_DISABLE_MAX,
)


def check_control_truth_table():
    """Avalia as equações ideais da Rev. 7 sem presumir atrasos nulos na placa."""
    cases = 0
    for op in range(256):
        op0, op1, op2, op3, op4 = (bool(op & (1 << bit)) for bit in range(5))
        sources = (not op1 and not op0, not op1 and op0, op1 and not op0, op1 and op0)
        source = op & 3
        destination = (op >> 2) & 7
        sram_source = sources[2]
        write_req = op4 and not op3 and op2 and not sram_source
        sram_dir = sram_oe_n = not sram_source
        for negative in (False, True):
            load_n = not (op4 and op3 and (not op2 or negative))
            for bus_win, write_win in ((False, False), (True, False), (True, True)):
                sram_245_oe_n = not ((sram_source or write_req) and bus_win)
                bus_drivers = (*[selected and bus_win for selected in sources[:2]],
                               not sram_245_oe_n and not sram_dir, sources[3] and bus_win)
                write_n = not (write_req and write_win)
                correct = (
                    bus_drivers == tuple(bus_win and i == source for i in range(4))
                    and (not sram_245_oe_n and sram_dir) == (bus_win and destination == 5 and source != 2)
                    and (not write_n) == (write_win and destination == 5 and source != 2)
                    and (write_n or sram_oe_n)
                    and (not load_n) == (destination == 6 or (destination == 7 and negative))
                )
                if not correct:
                    return CheckResult("ISA e intertravamento ideal", False, f"Falha para OP={op:#04x}.")
                cases += 1
    return CheckResult("ISA e intertravamento ideal", True,
                       f"{cases} combinações verificadas. 0x16 bloqueia escrita e JMP/JNEG preservam a codificação.")


def phase_trace(johnson):
    q0 = q1 = 0
    states = [(q1, q0)]
    for _ in range(8):
        q0, q1 = (1 - q1, q0) if johnson else (1 - q0, q1 ^ q0)
        states.append((q1, q0))
    return states


def rising_times(levels):
    return [step * 40 for step, (before, after) in enumerate(zip(levels, levels[1:]), 1) if not before and after]


def verify_hardware():
    binary = phase_trace(johnson=False)
    johnson = phase_trace(johnson=True)
    binary_pc_edges = rising_times([q1 for q1, _ in binary])
    johnson_pc_edges = rising_times([q0 for _, q0 in johnson])
    johnson_strobe = [i * 40 for i, (q1, q0) in enumerate(johnson[:4]) if not q1 and q0]

    # Orçamento de fases mesmo concedendo um PC separado no fechamento.
    sample_open_min = 100 + NAND_RISE_MIN
    win_d_on_max = 80 + FF_RISE_MAX + AND_MAX
    sample_close_min = 140 + NAND_RISE_MIN
    win_d_off_max = 120 + FF_FALL_MAX + AND_MAX

    # A máscara Q1&Q0 ainda pode estar alta na nova subida de OSC.
    strobe_tail_end = 160 + FF_FALL_MAX + AND_MAX + AND_MIN
    strobe_restart = 160 + AND_MIN
    driver_off_max = 160 + FF_FALL_MAX + 2 * AND_MAX + NAND_RISE_MAX + TRANSCEIVER_DISABLE_MAX
    next_op_change_min = 160 + 4.0 + PC_Q_MIN

    # O atraso da inversão de OSC cancela se for igual nas duas bordas.
    # Mesmo nesse caso, a duração garantida é inferior aos 31,5 ns alegados.
    write_width_guaranteed = 40 + FF_FALL_MIN + NAND_RISE_MIN - FF_RISE_MAX - NAND_FALL_MAX
    earliest_write_end = 140 + NAND_RISE_MIN + FF_FALL_MIN + NAND_RISE_MIN
    # Contraprova com OP válido a 98 ns e uma troca IN→ULA (OP1 cai).
    # Concede BUS_WIN e o transceptor da SRAM habilitados antes do dado.
    alu_bus_valid = 98 + NAND_RISE_MAX + AND_MAX + NAND_FALL_MAX + 12
    sram_setup_done = alu_bus_valid + 9 + 9

    return (
        check_control_truth_table(),
        CheckResult("Avanço do PC nas fases propostas", binary_pc_edges == johnson_pc_edges == [160, 320],
                    f"Binário com PC_CLK=Q1 sobe a {binary_pc_edges} ns. Johnson com PC_CLK=Q0 sobe a {johnson_pc_edges} ns e começa G1 a {johnson_strobe} ns no primeiro ciclo."),
        CheckResult("Setup do flip-flop WIN", sample_open_min - win_d_on_max >= FF_SETUP and sample_close_min - win_d_off_max >= FF_SETUP,
                    f"D pode subir a {win_d_on_max:g} ns para clock a {sample_open_min:g} ns e cair a {win_d_off_max:g} ns para clock a {sample_close_min:g} ns."),
        CheckResult("Ausência de nova borda de G1", strobe_tail_end <= strobe_restart,
                    f"A subida de OSC na virada pode gerar um segundo pulso entre {strobe_restart:g} e {strobe_tail_end:g} ns."),
        CheckResult("Isolamento do BUS na troca de OP", driver_off_max <= next_op_change_min,
                    f"Com PC idealmente realinhado, OP já pode mudar a {next_op_change_min:g} ns; um caminho AND–OR–NAND–245 pode só terminar de isolar a {driver_off_max:g} ns."),
        CheckResult("~WE: duração e dado válido", write_width_guaranteed >= 31.5 and sram_setup_done <= earliest_write_end,
                    f"O cálculo com mesmo atraso de OSC_N dá só {write_width_guaranteed:g} ns garantidos. Exemplo ULA→SRAM: setup até {sram_setup_done:g} ns, ~WE pode fechar a {earliest_write_end:g} ns."),
        CheckResult("Origem de WRITE_REQ na netlist", False,
                    "A equação exige destino 101 antes da abertura de WIN. A tabela também manda derivá-lo de ~Y5, que só decodifica enquanto G1 está alto."),
    )


def main():
    checks = verify_hardware()
    for result in checks:
        print(f"[{'PASS' if result.passed else 'FAIL'}] {result.name} — {result.detail}")
    return 0 if all(result.passed for result in checks) else 1


if __name__ == '__main__':
    raise SystemExit(main())
