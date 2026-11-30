"""Gera o bloco de fases da Rev. 9 em formato nativo do KiCad 7."""

import json
from pathlib import Path
from uuid import UUID, uuid5


PROJECT = "rev9_phase_divider"
CAPTURE_PROJECT = "rev9_phase_capture"
ROOT = Path(__file__).resolve().parent
NAMESPACE = UUID("c7c161d1-344f-4f61-a89e-373ff3c11aa4")
PHASES = ("PH0", "PH1", "PH2", "PH3", "PH4")


def uid(name):
    return uuid5(NAMESPACE, name)


def property_line(name, value, x, y, hidden=False):
    hide = " hide" if hidden else ""
    return f'(property "{name}" "{value}" (at {x:g} {y:g} 0) (effects (font (size 1.27 1.27)){hide}))'


def block(symbol, reference, pins, half_height):
    body = f'(rectangle (start -10.16 {half_height:g}) (end 10.16 {-half_height:g}) (stroke (width 0.254) (type default)) (fill (type background)))'
    pin_lines = []
    for number, name, kind, side, y in pins:
        x, rotation = (-12.7, 0) if side == "left" else (12.7, 180)
        pin_lines.append(f'(pin {kind} line (at {x:g} {y:g} {rotation}) (length 2.54) '
                         f'(name "{name}" (effects (font (size 1.016 1.016)))) '
                         f'(number "{number}" (effects (font (size 1.016 1.016)))))')
    return (f'(symbol "Divider:{symbol}" (pin_names (offset 1.016)) (in_bom yes) (on_board yes) '
            + property_line("Reference", reference, 0, half_height + 3.81) + property_line("Value", symbol, 0, half_height + 1.27)
            + f'(symbol "{symbol}_0_1" {body}) (symbol "{symbol}_1_1" {" ".join(pin_lines)}))')


FF_PINS = (
    (1, "~{CLR1}", "input", "left", 8.89), (2, "D1", "input", "left", 6.35),
    (3, "CLK1", "input", "left", 3.81), (4, "~{PRE1}", "input", "left", 1.27),
    (13, "~{CLR2}", "input", "left", -2.54), (12, "D2", "input", "left", -5.08),
    (11, "CLK2", "input", "left", -7.62), (10, "~{PRE2}", "input", "left", -10.16),
    (5, "Q1", "output", "right", 6.35), (6, "~{Q1}", "output", "right", 3.81),
    (9, "Q2", "output", "right", -5.08), (8, "~{Q2}", "output", "right", -7.62),
    (14, "VCC", "power_in", "right", 8.89), (7, "GND", "power_in", "right", -10.16),
)
HEADER_PINS = tuple((pin, str(pin), "passive", "left", 10.16 - 2.54 * pin) for pin in range(1, 7))
CAP_PINS = ((1, "1", "passive", "left", 0), (2, "2", "passive", "right", 0))
DECODER_PINS = (
    (1, "A", "input", "left", 10.16), (2, "B", "input", "left", 7.62), (3, "C", "input", "left", 5.08),
    (4, "~{G2A}", "input", "left", 1.27), (5, "~{G2B}", "input", "left", -1.27),
    (6, "G1", "input", "left", -3.81), (8, "GND", "power_in", "left", -10.16),
    (16, "VCC", "power_in", "left", -12.7),
    *((pin, f"~{{Y{output}}}", "output", "right", 10.16 - 2.54 * output)
      for output, pin in enumerate((15, 14, 13, 12, 11, 10, 9, 7))),
)
DESTINATIONS = ("OPB", "ACC", "OUT", "MAR_L", "MAR_H")
RESET = "RESET_N"
CLOCK = "CLK_31M25"
SUPPLY = "+5V"
GROUND = "GND"
COMMON = {3: CLOCK, 11: CLOCK, 7: GROUND, 14: SUPPLY}
FLIP_FLOPS = (
    {**COMMON, 1: SUPPLY, 2: PHASES[4], 4: RESET, 5: PHASES[0], 9: PHASES[1], 10: SUPPLY, 12: PHASES[0], 13: RESET},
    {**COMMON, 1: RESET, 2: PHASES[1], 4: SUPPLY, 5: PHASES[2], 9: PHASES[3], 10: SUPPLY, 12: PHASES[2], 13: RESET},
    {**COMMON, 1: RESET, 2: PHASES[3], 4: SUPPLY, 5: PHASES[4], 9: "PC_CLK", 10: SUPPLY, 12: PHASES[4], 13: RESET},
)


def power_flag_symbol():
    return ('(symbol "Divider:PWR_FLAG" (power) (pin_numbers hide) (pin_names (offset 0) hide) '
            '(in_bom no) (on_board no) '
            + property_line("Reference", "#FLG", 0, 2.54, True)
            + property_line("Value", "PWR_FLAG", 0, 3.81)
            + '(symbol "PWR_FLAG_0_1" '
            '(polyline (pts (xy 0 0) (xy 0 1.905) (xy -0.762 2.413) (xy 0 2.921) '
            '(xy 0.762 2.413) (xy 0 1.905)) (stroke (width 0.254) (type default)) (fill (type none)))) '
            '(symbol "PWR_FLAG_1_1" (pin power_out line (at 0 0 90) (length 0) '
            '(name "pwr" (effects (font (size 1.27 1.27)))) (number "1" (effects (font (size 1.27 1.27)))))))')


def power_flag(reference, net, x, y, project):
    return [
        f'(symbol (lib_id "Divider:PWR_FLAG") (at {x:g} {y:g} 0) (unit 1) (in_bom no) (on_board no) '
        f'(uuid "{uid(reference)}") '
        + property_line("Reference", reference, x, y, True) + property_line("Value", "PWR_FLAG", x, y - 3.81)
        + f'(instances (project "{project}" (path "/{uid(project)}" (reference "{reference}") (unit 1)))))',
        f'(label "{net}" (at {x:g} {y:g} 0) (effects (font (size 1.016 1.016)) (justify left bottom)) (uuid "{uid(reference + ":net")}"))',
    ]


def component(reference, symbol, value, footprint, x, y, pins, nets, half_height, project=PROJECT):
    lines = [f'(symbol (lib_id "Divider:{symbol}") (at {x:g} {y:g} 0) (unit 1) '
             f'(in_bom yes) (on_board yes) (uuid "{uid(reference)}") '
             + property_line("Reference", reference, x, y - half_height - 3.81)
             + property_line("Value", value, x, y - half_height - 1.27)
             + property_line("Footprint", footprint, x, y, True) + property_line("Datasheet", "", x, y, True)
             + f'(instances (project "{project}" (path "/{uid(project)}" (reference "{reference}") (unit 1)))))']
    for number, _, _, side, offset in pins:
        sign = -1 if side == "left" else 1
        pin_x, pin_y = x + sign * 12.7, y - offset
        net = nets.get(number)
        if net is None:
            lines.append(f'(no_connect (at {pin_x:g} {pin_y:g}) (uuid "{uid(f"{reference}:{number}:nc")}"))')
            continue
        label_x = pin_x + sign * 5.08
        lines.append(f'(wire (pts (xy {pin_x:g} {pin_y:g}) (xy {label_x:g} {pin_y:g})) (stroke (width 0) (type default)) (uuid "{uid(f"{reference}:{number}:wire")}"))')
        justification = "right" if sign == -1 else "left"
        lines.append(f'(label "{net}" (at {label_x:g} {pin_y:g} 0) (effects (font (size 1.016 1.016)) (justify {justification} bottom)) (uuid "{uid(f"{reference}:{number}:net")}"))')
    return lines


def divider_components(project, expose_ph4_n=False, external_por=False, expose_ph0_n=False):
    lines = []
    for index, nets in enumerate(FLIP_FLOPS, 1):
        if index == 3 and expose_ph4_n:
            nets = {**nets, 6: "PH4_N"}
        if index == 1 and expose_ph0_n:
            nets = {**nets, 6: "PH0_N"}
        x = (index * 81.28) - 27.94
        lines += component(f"U{index}", "SN74ACT74D", "SN74ACT74D", "Package_SO:SOIC-14_3.9x8.7mm_P1.27mm",
                           x, 63.5, FF_PINS, nets, 12.7, project)
        lines += component(f"C{index}", "Capacitor", "100nF", "Capacitor_SMD:C_0805_2012Metric",
                           x, 99.06, CAP_PINS, {1: SUPPLY, 2: GROUND}, 2.54, project)
    for reference, x, value, count, nets in (
        ("J1", 81.28, "Alimentacao, clock e reset", 5,
         {1: SUPPLY, 2: GROUND, 3: CLOCK, 4: RESET, **({5: "POR_N"} if external_por else {})}),
        ("J2", 180.34, "Fases registradas e PC_CLK", 6, dict(enumerate((*PHASES, "PC_CLK"), 1))),
    ):
        lines += component(reference, f"Header{count}", value,
                           f"Connector_PinHeader_2.54mm:PinHeader_1x{count:02}_P2.54mm_Vertical",
                           x, 139.7, HEADER_PINS[:count], nets, 10.16, project)
    lines += power_flag("#FLG01", SUPPLY, 35.56, 139.7, project)
    lines += power_flag("#FLG02", GROUND, 35.56, 151.13, project)
    return lines


def capture_components(project):
    lines = []
    decoded = tuple(f"DST_{destination}_N" for destination in DESTINATIONS)
    outputs = tuple(f"CLK_{destination}" for destination in DESTINATIONS)
    decode = {1: "OP2", 2: "OP3", 3: "OP4", 4: GROUND, 5: GROUND, 6: "PH3", 8: GROUND, 16: SUPPLY,
              **dict(zip((15, 14, 13, 12, 11), decoded))}
    lines += component("U4", "CD74ACT138M96", "CD74ACT138M96", "Package_SO:SOIC-16_3.9x9.9mm_P1.27mm",
                       53.34, 209.55, DECODER_PINS, decode, 15.24, project)
    for index in range(3):
        first = 2 * index
        nets = {**COMMON, 1: SUPPLY, 2: decoded[first], 4: RESET, 6: outputs[first]}
        if index < 2:
            nets.update({8: outputs[first + 1], 10: RESET, 12: decoded[first + 1], 13: SUPPLY})
        else:
            nets.update({10: SUPPLY, 11: GROUND, 12: GROUND, 13: GROUND})
        lines += component(f"U{index + 5}", "SN74ACT74D", "SN74ACT74D", "Package_SO:SOIC-14_3.9x8.7mm_P1.27mm",
                           134.62 + index * 81.28, 209.55, FF_PINS, nets, 12.7, project)
    for index in range(4):
        lines += component(f"C{index + 4}", "Capacitor", "100nF", "Capacitor_SMD:C_0805_2012Metric",
                           53.34 + index * 81.28, 245.11, CAP_PINS, {1: SUPPLY, 2: GROUND}, 2.54, project)
    for reference, x, y, value, nets in (
        ("J3", 274.32, 139.7, "Opcode de destino", {1: "OP2", 2: "OP3", 3: "OP4"}),
        ("J4", 373.38, 209.55, "Clocks dos destinos", dict(enumerate(outputs, 1))),
    ):
        lines += component(reference, "Header5", value, "Connector_PinHeader_2.54mm:PinHeader_1x05_P2.54mm_Vertical",
                           x, y, HEADER_PINS[:5], nets, 10.16, project)
    return lines


def main():
    symbols = [block("SN74ACT74D", "U", FF_PINS, 12.7), block("Header5", "J", HEADER_PINS[:5], 10.16),
               block("Header6", "J", HEADER_PINS, 10.16), block("Capacitor", "C", CAP_PINS, 2.54), power_flag_symbol()]
    decoder = block("CD74ACT138M96", "U", DECODER_PINS, 15.24)
    for project, paper, title, libraries in (
        (PROJECT, "A4", "Divisor por cinco", symbols),
        (CAPTURE_PROJECT, "A3", "Divisor e clocks registrados dos destinos", [*symbols, decoder]),
    ):
        lines = [f'(kicad_sch (version 20230121) (generator eeschema) (uuid "{uid(project)}") (paper "{paper}")',
                 f'(title_block (title "Rev. 9 - {title}"))', '(lib_symbols', *libraries, ')']
        lines += divider_components(project)
        if project == CAPTURE_PROJECT:
            lines += capture_components(project)
        lines.append(')')
        (ROOT / f"{project}.kicad_sch").write_text("\n".join(lines) + "\n", encoding="utf-8")
        project_path = ROOT / f"{project}.kicad_pro"
        if not project_path.exists():
            project_path.write_text(json.dumps({"meta": {"filename": project_path.name, "version": 1}}, indent=2) + "\n",
                                    encoding="utf-8")
    library_path = ROOT / "Divider.kicad_sym"
    existing = library_path.read_text(encoding="utf-8").splitlines() if library_path.exists() else []
    entries = {line.split('"', 2)[1]: line for line in existing if line.startswith('(symbol "')}
    for symbol in (*symbols, decoder):
        local = symbol.replace('"Divider:', '"', 1)
        entries[local.split('"', 2)[1]] = local
    library_path.write_text('\n'.join(['(kicad_symbol_lib (version 20220914) (generator kicad_symbol_editor)',
                                       *entries.values(), ')', '']), encoding="utf-8")
    (ROOT / "sym-lib-table").write_text('(sym_lib_table\n  (version 7)\n  (lib (name "Divider")(type "KiCad")'
                                        '(uri "${KIPRJMOD}/Divider.kicad_sym")(options "")(descr "Rev. 9 phase divider"))\n)\n',
                                        encoding="utf-8")


if __name__ == "__main__":
    main()
