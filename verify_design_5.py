#!/usr/bin/env python3
"""Auditoria estática e contraprovas da netlist Rev. 5C."""

from dataclasses import dataclass


OSC_PERIOD_NS = 40.0
CYCLE_NS = 4 * OSC_PERIOD_NS
LAST_QUARTER_NS = 3 * OSC_PERIOD_NS
OSC_FALL_NS = LAST_QUARTER_NS + OSC_PERIOD_NS / 2

# Limites TI para SN74ACT74, SN74ACT08, SN74ACT00, CD74ACT138,
# SN74ACT245 e SN74ACT574. Tempos excluem atraso de roteamento.
FF_RISE_MAX_NS = 13.0
FF_FALL_MAX_NS = 11.5
AND_MIN_NS = 1.0
AND_MAX_NS = 10.0
NAND_MIN_NS = 1.0
NAND_FALL_MAX_NS = 8.0
DECODER_G1_MIN_NS = 2.8
TRANSCEIVER_ENABLE_MAX_NS = 12.0
TRANSCEIVER_DATA_MAX_NS = 9.0
REGISTER_SETUP_NS = 2.5
SRAM_SETUP_NS = 9.0


@dataclass(frozen=True)
class CheckResult:
    name: str
    passed: bool
    detail: str


def simulate_johnson_2bit(cycles=2):
    q0 = q1 = 0
    states = [(q1, q0)]
    for _ in range(cycles * 4):
        q0, q1 = 1 - q1, q0
        states.append((q1, q0))
    return states


def verify_hardware():
    states = simulate_johnson_2bit()
    pc_clk = [False] + [bool(q1 and not q0) for q1, q0 in states[:-1]]
    pc_edges = [index for index in range(1, len(pc_clk)) if pc_clk[index] and not pc_clk[index - 1]]
    changes_one_bit = all(
        (q1 != old_q1) + (q0 != old_q0) == 1
        for (old_q1, old_q0), (q1, q0) in zip(states, states[1:])
    )
    opcode_mismatches = sum((op & 7) != ((op >> 2) & 7) for op in range(256))

    # A máscara pode chegar depois da queda do OSC. No fechamento, o
    # próximo OSC sobe antes de FF1B e AND1A conseguirem remover a máscara.
    window_open_max = LAST_QUARTER_NS + FF_RISE_MAX_NS + AND_MAX_NS
    window_close_max = CYCLE_NS + FF_FALL_MAX_NS + AND_MAX_NS
    extra_pulse_start = CYCLE_NS + AND_MIN_NS
    extra_pulse_end = window_close_max + AND_MIN_NS

    # Contraprova com atrasos dentro das faixas: WIN sobe a 127 ns e
    # AND1B acrescenta 1 ns nas duas bordas. Mesmo supondo uma única fonte
    # e OE com só uma NAND, a captura pode preceder o setup do dado.
    sample_pulse_open = LAST_QUARTER_NS + 6.0 + AND_MIN_NS + AND_MIN_NS
    sample_pulse_close = OSC_FALL_NS + AND_MIN_NS
    sample_capture = sample_pulse_close + DECODER_G1_MIN_NS
    sample_bus_valid = sample_pulse_open + NAND_FALL_MAX_NS + TRANSCEIVER_ENABLE_MAX_NS
    sample_setup_deadline = sample_bus_valid + REGISTER_SETUP_NS

    # ~WE pode fechar quatro portas após a descida do OSC; o dado ainda
    # percorre o 245 da SRAM. No wrap, ~OSC e o bloqueio da escrita podem
    # mudar antes de o antigo SRAM_ACTIVE_WIN cair, reabrindo WE.
    sample_we_end = OSC_FALL_NS + 3 * NAND_MIN_NS + AND_MIN_NS
    sample_write_ready = sample_bus_valid + TRANSCEIVER_DATA_MAX_NS + SRAM_SETUP_NS
    sample_we_reopened = CYCLE_NS + 3 * NAND_MIN_NS + AND_MIN_NS
    sample_active_win_end = CYCLE_NS + FF_FALL_MAX_NS + AND_MAX_NS
    opcode_valid_max = 13.0 + 15.0 + 70.0
    write_open_min = 2 * OSC_PERIOD_NS + 4.0 + 2 * AND_MIN_NS + NAND_MIN_NS

    return (
        CheckResult("Johnson e PC_CLK", changes_one_bit and pc_edges == [4, 8],
                    f"FF2A registra WIN; bordas ideais do PC nos passos {pc_edges}, separadas por {CYCLE_NS:g} ns."),
        CheckResult("Codificação de destino da ISA", opcode_mismatches == 0,
                    f"OP[2:0] difere de OP[4:2] em {opcode_mismatches}/256 bytes. OP=0x08 deve selecionar Y2 (OUT), mas liga Y0 (OPB)."),
        CheckResult("Conexões unívocas de controle", False,
                    "A tabela e as equações discordam sobre os pinos WIN/PULSE. O ~OE do 245 da SRAM tem duas atribuições; falta amarrar FF2B.D se ficar em reserva."),
        CheckResult("Pulso útil no último quarto", window_open_max < OSC_FALL_NS,
                    f"WIN pode chegar a {window_open_max:g} ns, depois da queda de OSC a {OSC_FALL_NS:g} ns. Nesse canto o pulso pode faltar."),
        CheckResult("Ausência de pulso na virada", window_close_max <= CYCLE_NS,
                    f"OSC sobe a {CYCLE_NS:g} ns com WIN ainda alto. Um cenário dentro dos limites gera pulso extra de {extra_pulse_start:g} a {extra_pulse_end:g} ns."),
        CheckResult("Exclusividade das fontes", False,
                    "Ligar ~BUS_EN direto aos OEs dos drivers fixos habilita IMM, ULA e entrada juntos. Cada OE precisa do seletor da fonte e da fase."),
        CheckResult("Setup de BUS antes da captura", sample_setup_deadline <= sample_capture,
                    f"Mesmo com uma única fonte, há um cenário com BUS válido a {sample_bus_valid:g} ns, setup concluído a {sample_setup_deadline:g} ns e captura a {sample_capture:g} ns."),
        CheckResult("Ciclo de escrita na SRAM", sample_write_ready <= sample_we_end and sample_active_win_end <= sample_we_reopened and write_open_min >= opcode_valid_max,
                    f"WE pode abrir a {write_open_min:g} ns com OP ainda em transição até {opcode_valid_max:g} ns. Exemplo: fecha a {sample_we_end:g} ns para dado com setup a {sample_write_ready:g} ns e pode reabrir a {sample_we_reopened:g} ns na virada."),
    )


def main():
    checks = verify_hardware()
    for result in checks:
        status = "PASS" if result.passed else "FAIL"
        print(f"[{status}] {result.name} — {result.detail}")
    return 0 if all(result.passed for result in checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
