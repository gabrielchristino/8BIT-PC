"""Generate the active keyboard block for future ISA-1 mainboard integration."""

import argparse
from pathlib import Path

from build_rev9_divider import CAP_PINS, FF_PINS, ROOT, block, component, power_flag, power_flag_symbol, uid
from build_rev9_integrated import SO14, SO20, symbol_pins
from build_rev10_keyboard_panel import HEADER, HEADER_FOOTPRINT, HEADER_PINS, note, wire
from isa1_kicad_project import write_project


PROJECT = "rev10_keyboard_interface"
LIBRARY = "Keyboard_Interface"
FRONTEND = "rev10_keyboard_frontend"
DEFAULT_OUTPUT = ROOT / "hardware" / PROJECT
REGISTER = "CD74ACT273M96"
INVERTER = "SN74HCT14DR"
MOSFET = "AO3400A"
TO92_MOSFET = "TN0702N3-G"
TO92_FOOTPRINT = "Package_TO_SOT_THT:TO-92_Inline"
RESET_FF = "SN74ACT74D"
VCC, GND = "+5V", "GND"
REGISTER_D = (3, 4, 7, 8, 13, 14, 17, 18)
REGISTER_Q = (2, 5, 6, 9, 12, 15, 16, 19)
INVERTER_A = (1, 3, 5, 9, 11, 13)
INVERTER_Y = (2, 4, 6, 8, 10, 12)
REGISTER_PINS = symbol_pins({1: "MR_N", 11: "CP", **{pin: f"D{bit}" for bit, pin in enumerate(REGISTER_D)}},
                            {pin: f"Q{bit}" for bit, pin in enumerate(REGISTER_Q)}, {10: GND, 20: VCC})
INVERTER_PINS = symbol_pins({pin: f"A{bit + 1}" for bit, pin in enumerate(INVERTER_A)},
                            {pin: f"Y{bit + 1}" for bit, pin in enumerate(INVERTER_Y)}, {7: GND, 14: VCC})
MOSFET_PINS = ((1, "G", "passive", "left", 0), (2, "S", "passive", "right", -2.54),
               (3, "D", "passive", "right", 2.54))
PARTS = {
    REGISTER: ("U", REGISTER_PINS, 26.67, SO20),
    INVERTER: ("U", INVERTER_PINS, 26.67, SO14),
    RESET_FF: ("U", FF_PINS, 12.7, SO14),
    MOSFET: ("Q", MOSFET_PINS, 5.08, "Package_TO_SOT_SMD:SOT-23_Handsoldering"),
    "R0805": ("R", CAP_PINS, 2.54, "Resistor_SMD:R_0805_2012Metric"),
    "C0805": ("C", CAP_PINS, 2.54, "Capacitor_SMD:C_0805_2012Metric"),
    "C1206": ("C", CAP_PINS, 2.54, "Capacitor_SMD:C_1206_3216Metric"),
    HEADER: ("J", HEADER_PINS, 15.24, HEADER_FOOTPRINT),
}
INPUT_PORTS = ("KSEL_CLK", "RUN_N", "PH1", "PH3", "FRAME_CLK", *(f"IMM{bit}" for bit in range(8)))
OUTPUT_PORTS = tuple(f"IN{bit}" for bit in range(8))
PORTS = {**dict.fromkeys(INPUT_PORTS, "input"), **dict.fromkeys(OUTPUT_PORTS, "output")}
BENCH_PINS = tuple((index, name, "output" if direction == "input" else "input",
                    "right", 25.4 - 2.54 * (index - 1))
                   for index, (name, direction) in enumerate(PORTS.items(), 1))


def bus_pins(pins, name):
    return {pin: f"{name}{bit}" for bit, pin in enumerate(pins)}


def render(symbols, project=PROJECT, global_ports=False, to92=False):
    parts = selected_parts(to92)
    lines = [
        f'(kicad_sch (version 20230121) (generator eeschema) (uuid "{uid(FRONTEND)}") (paper "A2")',
        '(title_block (title "ISA-1 Rev10 - interface ativa do teclado") (rev "Candidato"))',
        "(lib_symbols", *symbols, ")",
        note("Portas da CPU: IMM[7:0], KSEL_CLK, RUN_N, PH1, PH3, FRAME_CLK e IN[7:0]", 195.58, 24.13),
        note("Seleção de linha • reset de entrada • condicionamento • PH1 e FRAME", 208.28, 33.02),
    ]

    def device(ref, model, nets, x, y, value=None):
        _, pins, height, footprint = parts[model]
        for line in component(ref, model, value or model, footprint, x, y, pins, nets, height, project):
            lines.append(line.replace('lib_id "Divider:', f'lib_id "{LIBRARY}:', 1))

    for ref, clk, reset, source, target, x in (
        ("U101", "KSEL_CLK", "RUN_N", "IMM", "KSEL_Q", 50.8),
        ("U102", "PH1", "KBD_INPUT_RUN_N", "KEY_RAW", "KEY_STAGE1", 149.86),
        ("U103", "FRAME_CLK", "KBD_INPUT_RUN_N", "KEY_STAGE1", "IN", 248.92),
    ):
        ports = {1: reset, 10: GND, 11: clk, 20: VCC,
                 **bus_pins(REGISTER_D, source), **bus_pins(REGISTER_Q, target)}
        device(ref, REGISTER, ports, x, 82.55)
    for index, ref in enumerate(("U104", "U105")):
        ports = {7: GND, 14: VCC}
        for gate in range(6):
            col = 6 * index + gate
            ports[INVERTER_A[gate]] = f"COL{col}" if col < 8 else GND
            if col < 8:
                ports[INVERTER_Y[gate]] = f"KEY_RAW{col}"
        device(ref, INVERTER, ports, 347.98 + index * 93.98, 82.55)
    device("U106", RESET_FF, {1: "RUN_N", 2: VCC, 3: "PH3", 4: VCC,
                             5: "KBD_INPUT_RUN_N", 7: GND, 10: VCC, 11: GND,
                             12: GND, 13: GND, 14: VCC}, 533.4, 82.55)

    note_y = 120.65
    lines.append(note("Drivers open-drain por linha • gate 330 Ω / pull-down 100 kΩ", 122.0, note_y))
    for bit in range(8):
        x, y = 43.18 + bit % 4 * 137.16, 148.59 + bit // 4 * 60.96
        gate = f"ROW_GATE{bit}"
        device(f"R{101 + bit}", "R0805", {1: f"KSEL_Q{bit}", 2: gate}, x, y, "330R")
        device(f"R{111 + bit}", "R0805", {1: gate, 2: GND}, x, y + 20.32, "100k")
        model = TO92_MOSFET if to92 else MOSFET
        fet_nets = {1: GND, 2: gate, 3: f"ROW{bit}"} if to92 else {1: gate, 2: GND, 3: f"ROW{bit}"}
        device(f"Q{101 + bit}", model, fet_nets, x + 68.58, y + 10.16)

    lines.append(note("Pull-ups das colunas • 6,8 kΩ", 70.0, 247.65))
    for bit in range(8):
        device(f"R{121 + bit}", "R0805", {1: VCC, 2: f"COL{bit}"},
               43.18 + bit % 4 * 99.06, 264.16 + bit // 4 * 22.86, "6.8k")
    pins = {pin: f"ROW{pin - 1}" for pin in range(1, 9)}
    pins.update({pin: f"COL{pin - 11}" for pin in range(11, 19)})
    pins.update(dict.fromkeys((9, 10, 19, 20), GND))
    device("J101", HEADER, pins, 452.12, 279.4)
    lines.append(note("Painel passivo • sem alimentação no conector", 490.22, 310.0))

    lines.append(note("Desacoplamento local • C101–C106 nos ICs; C107 na entrada de +5 V", 132.08, 326.39))
    for index in range(7):
        model, value = ("C1206", "4.7uF") if index == 6 else ("C0805", "100nF")
        device(f"C{101 + index}", model, {1: VCC, 2: GND}, 43.18 + index * 76.2, 342.9, value)
    if not global_ports:
        for ref, rail, x in (("#FLG101", VCC, 43.18), ("#FLG102", GND, 119.38)):
            lines.extend(line.replace('lib_id "Divider:', f'lib_id "{LIBRARY}:', 1)
                         for line in power_flag(ref, rail, x, 365.76, project))
    ports = PORTS.copy()
    child_path = f'/{uid(project)}/{uid(FRONTEND + ":sheet")}'
    for index, line in enumerate(lines):
        line = line.replace(f'(path "/{uid(project)}"', f'(path "{child_path}"')
        if line.startswith("(label "):
            name = line.split('"', 2)[1]
            direction = ports.pop(name, None)
            if global_ports and name in (*PORTS, VCC, GND):
                line = line.replace("(label ", "(global_label ", 1).replace(
                    '" (at ', '" (shape passive) (at ', 1)
            elif direction:
                line = line.replace("(label ", "(hierarchical_label ", 1).replace(
                    '" (at ', f'" (shape {direction}) (at ', 1)
        lines[index] = line
    if ports:
        raise ValueError(f"unconnected sheet ports {sorted(ports)}")
    return "\n".join([*lines, ")", ""])


def render_bench(symbol):
    x, y = 60.96, 88.9
    sheet_x = 113.03
    bench = component("#CPU101", "CPU_Boundary", "Limites de bancada", "", x, y,
                      BENCH_PINS, {}, 27.94, PROJECT)[0]
    bench = bench.replace('lib_id "Divider:', f'lib_id "{LIBRARY}:', 1)
    bench = bench.replace("(in_bom yes) (on_board yes)", "(in_bom no) (on_board no)")
    lines = [
        f'(kicad_sch (version 20230121) (generator eeschema) (uuid "{uid(PROJECT)}") (paper "A4")',
        '(title_block (title "ISA-1 Rev10 - bancada da interface ativa do teclado") (rev "Candidato"))',
        "(lib_symbols", symbol, ")", bench,
        note("O símbolo de bancada representa as portas da CPU e não entra na placa.", 129.54, 46.99),
    ]
    sheet_name = f'(property "Sheetname" "Interface ativa" (at {sheet_x:g} 57.15 0) '
    sheet_file = f'(property "Sheetfile" "{FRONTEND}.kicad_sch" (at {sheet_x:g} 121.92 0) '
    align = '(effects (font (size 1.27 1.27)) (justify left bottom)))'
    pins = []
    for _, name, _, _, y_offset in BENCH_PINS:
        pin_y = y - y_offset
        pins.append(f'(pin "{name}" {PORTS[name]} (at {sheet_x:g} {pin_y:g} 180) '
                    f'(effects (font (size 1.27 1.27)) (justify left)) (uuid "{uid(FRONTEND + name)}"))')
        lines.append(wire(x + 12.7, pin_y, sheet_x, pin_y))
    lines.extend([f'(sheet (at {sheet_x:g} 58.42) (size 88.9 62.23) '
                  f'(stroke (width 0.254) (type default)) (fill (color 0 0 0 0)) '
                  f'(uuid "{uid(FRONTEND + ":sheet")}")', sheet_name + align, sheet_file + align,
                  *pins, f'(instances (project "{PROJECT}" (path "/{uid(PROJECT)}" (page "2")))))'])
    return "\n".join([*lines, ")", ""])


def selected_parts(to92=False):
    if not to92:
        return PARTS
    parts = dict(PARTS)
    del parts[MOSFET]
    # Microchip DS20005941A table 3-1: pin 1 S, pin 2 G, pin 3 D.
    parts[TO92_MOSFET] = ("Q", ((2, "G", "passive", "left", 0),
                                (1, "S", "passive", "right", -2.54),
                                (3, "D", "passive", "right", 2.54)),
                         5.08, TO92_FOOTPRINT)
    return parts


def frontend_symbols(to92=False):
    symbols = [block(model, reference, pins, height)
               for model, (reference, pins, height, _) in selected_parts(to92).items()] + [power_flag_symbol()]
    return [symbol.replace('"Divider:', f'"{LIBRARY}:', 1) for symbol in symbols]


def generate(output, to92=False):
    if to92 and output.resolve() == DEFAULT_OUTPUT.resolve():
        raise ValueError("TO92 trial must not overwrite baseline")
    symbols = frontend_symbols(to92)
    bench = block("CPU_Boundary", "#CPU", BENCH_PINS, 27.94).replace('"Divider:', f'"{LIBRARY}:', 1)
    bench = bench.replace("(in_bom yes) (on_board yes)", "(in_bom no) (on_board no)")
    write_project(output, PROJECT, LIBRARY, [*symbols, bench], render_bench(bench),
                  ("Package_SO", "Package_TO_SOT_THT" if to92 else "Package_TO_SOT_SMD", "Resistor_SMD", "Capacitor_SMD", "Connector_IDC"),
                  "ISA-1 Rev10 keyboard interface")
    (output / f"{FRONTEND}.kicad_sch").write_text(render(symbols, to92=to92), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--to92", action="store_true")
    args = parser.parse_args()
    output = args.output or (DEFAULT_OUTPUT.with_name(PROJECT + "_to92") if args.to92 else DEFAULT_OUTPUT)
    generate(output, args.to92)
