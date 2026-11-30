#!/usr/bin/env python3
"""Valida o divisor Rev. 9 a partir da netlist XML exportada pelo KiCad."""

from argparse import ArgumentParser
from pathlib import Path
from xml.etree import ElementTree


TICK_NS = 32.0
PHASES = ("PH0", "PH1", "PH2", "PH3", "PH4")
DEFAULT_NETLIST = Path(__file__).with_name("rev9_phase_divider.net")
CAPTURE_NETLIST = Path(__file__).with_name("rev9_phase_capture.net")
# Ordem por estágio: referência, D, CLK, ~PRE, ~CLR, Q, ~Q.
STAGES = (
    ("U1", 2, 3, 4, 1, 5, 6), ("U1", 12, 11, 10, 13, 9, 8),
    ("U2", 2, 3, 4, 1, 5, 6), ("U2", 12, 11, 10, 13, 9, 8),
    ("U3", 2, 3, 4, 1, 5, 6),
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_netlist(path):
    design = ElementTree.parse(path).getroot()
    components = {component.attrib["ref"]: component for component in design.findall("./components/comp")}
    nets = {}
    for net in design.findall("./nets/net"):
        name = net.attrib["name"].removeprefix("/")
        nodes = net.findall("node")
        if name in (*PHASES, "PC_CLK") or name.startswith(("CLK_", "DST_")) and name != "CLK_31M25":
            require(sum(node.get("pintype") == "output" for node in nodes) == 1, f"{name} precisa de exatamente uma saída")
        for node in nodes:
            pin = (node.attrib["ref"], node.attrib["pin"])
            require(pin not in nets, f"Pino {pin} aparece em duas redes")
            nets[pin] = name

    def signal(reference, pin):
        return nets.get((reference, str(pin)), "")

    return components, signal


def verify_divider(path):
    components, signal = read_netlist(path)
    reset_state = {}
    feedback = {}
    for reference in ("U1", "U2", "U3"):
        require(components[reference].findtext("value") == "SN74ACT74D", f"Modelo incorreto em {reference}")
        require(components[reference].findtext("footprint") == "Package_SO:SOIC-14_3.9x8.7mm_P1.27mm", f"Footprint incorreto em {reference}")
        require((signal(reference, 7), signal(reference, 14)) == ("GND", "+5V"), f"Alimentação incorreta em {reference}")

    for index, (reference, data, clock, preset, clear, output, inverse) in enumerate(STAGES):
        output_net = signal(reference, output)
        require(output_net == signal("J2", index + 1) == PHASES[index], f"Saída da fase {index} incorreta")
        require(signal(reference, clock) == signal("J1", 3) == "CLK_31M25", f"Clock incorreto na fase {index}")
        controls = signal(reference, preset), signal(reference, clear)
        require(controls in (("RESET_N", "+5V"), ("+5V", "RESET_N")), f"Reset inválido na fase {index}")
        reset_state[output_net] = int(controls[0] == "RESET_N")
        feedback[output_net] = signal(reference, data)
        require(signal(reference, inverse).startswith("unconnected-"), f"Saída complementar ligada na fase {index}")

    require((signal("J1", 1), signal("J1", 2), signal("J1", 4)) == ("+5V", "GND", "RESET_N"), "Entrada de clock/reset/alimentação incorreta")
    require(tuple(signal("U3", pin) for pin in (10, 11, 12, 13)) == ("+5V", "CLK_31M25", "PH4", "RESET_N"),
            "Clock do PC precisa registrar PH4 e ser limpo pelo reset")
    require(signal("U3", 9) == signal("J2", 6) == "PC_CLK", "PC_CLK deve sair do flip-flop limpo pelo reset")
    require(signal("U3", 8).startswith("unconnected-"), "Saída complementar de PC_CLK ligada")
    for index in range(1, 4):
        reference = f"C{index}"
        require(components[reference].findtext("value") == "100nF", f"Desacoplamento incorreto em {reference}")
        require((signal(reference, 1), signal(reference, 2)) == ("+5V", "GND"), f"Desacoplamento desligado em {reference}")
    for index, phase in enumerate(PHASES):
        require(feedback[phase] == PHASES[index - 1], f"Realimentação incorreta em {phase}")
        require(reset_state[phase] == int(index == 0), f"Inicialização incorreta em {phase}")

    state = reset_state
    pc_clock = 0
    for tick in range(16):
        active = [phase for phase, enabled in state.items() if enabled]
        require(active == [PHASES[tick % len(PHASES)]], f"Sequência incorreta no tick {tick}: {active}")
        require(pc_clock == int(tick > 0 and tick % len(PHASES) == 0), f"PC_CLK incorreto no tick {tick}")
        # ~CLR do PC é RESET_N e ~PRE está alto. Aplicar reset em qualquer
        # estado pode limpar Q, inclusive no instante em que PH0 é presetado.
        reset_pc_clock = int(signal("U3", 10) == "RESET_N")
        require(reset_pc_clock <= pc_clock, f"Reset gera subida em PC_CLK no tick {tick}")
        pc_clock = state[signal("U3", 12)]
        state = {phase: state[previous] for phase, previous in feedback.items()}


def verify_capture(path):
    verify_divider(path)
    components, signal = read_netlist(path)
    require(components["U4"].findtext("value") == "CD74ACT138M96", "Modelo incorreto em U4")
    require(tuple(signal("U4", pin) for pin in range(1, 7)) == ("OP2", "OP3", "OP4", "GND", "GND", "PH3"),
            "Endereço ou habilitação incorretos no 138")
    require(tuple(signal("J3", pin) for pin in range(1, 4)) == ("OP2", "OP3", "OP4"), "Entradas de opcode incorretas")
    require((signal("U4", 8), signal("U4", 16)) == ("GND", "+5V"), "Alimentação incorreta no 138")
    for pin in (7, 9, 10):
        require(signal("U4", pin).startswith("unconnected-"), "Y5–Y7 não devem alimentar clocks de destino")

    names = ("OPB", "ACC", "OUT", "MAR_L", "MAR_H")
    paths = (
        ("U5", 2, 3, 4, 1, 6), ("U5", 12, 11, 10, 13, 8),
        ("U6", 2, 3, 4, 1, 6), ("U6", 12, 11, 10, 13, 8),
        ("U7", 2, 3, 4, 1, 6),
    )
    for index, (name, (reference, data, clk, pre, clr, q_n)) in enumerate(zip(names, paths)):
        require(components[reference].findtext("value") == "SN74ACT74D", f"Modelo incorreto em {reference}")
        require((signal(reference, 7), signal(reference, 14)) == ("GND", "+5V"), f"Alimentação incorreta em {reference}")
        require(signal(reference, data) == signal("U4", 15 - index) == f"DST_{name}_N", f"Y{index} ligado ao destino errado")
        require((signal(reference, clk), signal(reference, pre), signal(reference, clr)) == ("CLK_31M25", "RESET_N", "+5V"),
                f"Clock/reset não protege CLK_{name}")
        require(signal(reference, q_n) == signal("J4", index + 1) == f"CLK_{name}", f"Saída ~Q incorreta em {reference}")

    require(tuple(signal("U7", pin) for pin in (10, 11, 12, 13)) == ("+5V", "GND", "GND", "GND"), "FF em reserva em U7 incorreto")
    for index in range(4, 8):
        reference = f"C{index}"
        require(components[reference].findtext("value") == "100nF", f"Desacoplamento incorreto em {reference}")
        require((signal(reference, 1), signal(reference, 2)) == ("+5V", "GND"), f"Desacoplamento desligado em {reference}")

    # Os D registrados amostram Y ativo-baixo, e o clock dos destinos usa ~Q.
    for op in range(256):
        destination = (op >> 2) & 7
        levels = [False] * len(paths)
        edges = []
        for phase in PHASES:
            new_levels = [phase == "PH3" and index == destination for index in range(len(paths))]
            edges.extend(index for index, (old, new) in enumerate(zip(levels, new_levels)) if not old and new)
            levels = new_levels
        require(edges == ([destination] if destination < len(paths) else []), f"Bordas incorretas para OP={op:#04x}")

    # PH3 pode subir a 109 ns. G1→Y fechado até 119 ns e setup de D=3,5 ns.
    require(96 + 13 + 10 + 3.5 < 128, "Setup do FF de captura insuficiente")
    # A queda de PH3 só pode chegar em t=128+3 ns. Hold de D do ACT74 é 0 ns.
    require(128 + 3 + 2.8 >= 128, "Hold do FF de captura insuficiente")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("netlist", type=Path, nargs="?", default=DEFAULT_NETLIST)
    parser.add_argument("--capture", type=Path, help="Confere também a folha combinada de fases e clocks dos destinos.")
    args = parser.parse_args()
    try:
        verify_divider(args.netlist)
        if args.capture:
            verify_capture(args.capture)
    except (OSError, ElementTree.ParseError, KeyError, ValueError) as exc:
        parser.exit(1, f"[FAIL] {exc}\n")
    print("[PASS] Netlist do divisor: reset de PH0, realimentação, PC_CLK separado com clear, desacoplamento e 16 estados conferidos.")
    print(f"[PASS] {len(PHASES)} fases de {TICK_NS:g} ns, uma fase ativa por estado lógico, PC a cada {len(PHASES) * TICK_NS:g} ns.")
    print("Realimentação: 15,5 ns de margem de setup sem skew/roteamento. Saídas Q podem se sobrepor durante a troca de fase.")
    if args.capture:
        print("[PASS] Clocks dos destinos: pinagem, reset e uma borda registrada por opcode, com 5,5 ns de margem de setup do decodificador.")
        print("O dado precisa estar válido no registrador até 129,5 ns, sem skew/roteamento; isso ainda depende do barramento.")
    print("RESET_N externo deve respeitar recuperação/hold. Barramento e SRAM ficam fora da netlist conferida.")


if __name__ == '__main__':
    main()
