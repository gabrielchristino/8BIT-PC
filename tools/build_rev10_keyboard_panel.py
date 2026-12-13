"""Generate the standalone KiCad schematic for the Rev10 switch panel."""

import argparse
import json
from pathlib import Path

from build_rev9_divider import ROOT, block, component, uid
from isa1_kicad_project import write_project
from simulation.keyboard.mechanical_layout import load_layout


PROJECT = "rev10_keyboard_panel"
DEFAULT_OUTPUT = ROOT / "hardware" / PROJECT
LIBRARY = "Keyboard_Panel"
SWITCH = "MX2A-L1NW"
DIODE = "BAT54"
AXIAL_DIODE = "BAT85S"
AXIAL_FOOTPRINT = "Diode_THT:D_DO-35_SOD27_P7.62mm_Horizontal"
AXIAL_PINS = ((2, "A", "passive", "left", 0), (1, "K", "passive", "right", 0))
HEADER = "61202021621"
DATASHEETS = {
    SWITCH: "https://www.cherry.de/fileadmin/media/Industrial/Switch/MX_RED/Data_sheet_MX2A_Red.pdf",
    DIODE: "https://assets.nexperia.com/documents/data-sheet/BAT54.pdf",
    AXIAL_DIODE: "https://www.vishay.com/docs/85513/bat85s.pdf",
    HEADER: "https://www.we-online.com/components/products/datasheet/61202021621.pdf",
}
DIODE_FOOTPRINT = "Package_TO_SOT_SMD:SOT-23_Handsoldering"
HEADER_FOOTPRINT = "Connector_IDC:IDC-Header_2x10_P2.54mm_Vertical"
SWITCH_PINS = ((1, "COL", "passive", "left", 0), (2, "SW", "passive", "right", 0))
DIODE_PINS = ((1, "A", "passive", "left", 0), (2, "NC", "no_connect", "right", -3.81),
              (3, "K", "passive", "right", 0))
HEADER_PINS = tuple((pin, str(pin), "passive", "left" if pin % 2 else "right", 11.43 - ((pin-1)//2)*2.54)
                    for pin in range(1, 21))


def switch_footprint(width_quarter_u):
    return f"Button_Switch_Keyboard:SW_Cherry_MX_{width_quarter_u / 4:.2f}u_PCB"


def label(name, x, y, align="left"):
    return (f'(label "{name}" (at {x:g} {y:g} 0) (effects (font (size 1.016 1.016)) '
            f'(justify {align} bottom)) (uuid "{uid(f"{PROJECT}:label:{name}:{x}:{y}")}"))')


def wire(x1, y1, x2, y2):
    return (f'(wire (pts (xy {x1:g} {y1:g}) (xy {x2:g} {y2:g})) (stroke (width 0) (type default)) '
            f'(uuid "{uid(f"{PROJECT}:wire:{x1}:{y1}:{x2}:{y2}")}"))')


def note(value, x, y):
    return (f'(text {json.dumps(value, ensure_ascii=False)} (at {x:g} {y:g} 0) '
            f'(effects (font (size 1.524 1.524))) (uuid "{uid(f"{PROJECT}:text:{x}:{y}")}"))')


def placed(ref, model, footprint, x, y, pins, height, nets=None):
    lines = component(ref, model, model, footprint, x, y, pins, nets or {}, height, PROJECT)
    lines[0] = lines[0].replace('lib_id "Divider:', f'lib_id "{LIBRARY}:', 1)
    lines[0] = lines[0].replace('"Datasheet" ""', f'"Datasheet" "{DATASHEETS[model]}"', 1)
    return lines if nets else lines[:1]


def render_schematic(symbols, axial=False):
    model, footprint, pins = (AXIAL_DIODE, AXIAL_FOOTPRINT, AXIAL_PINS) if axial else (DIODE, DIODE_FOOTPRINT, DIODE_PINS)
    lines = [
        f'(kicad_sch (version 20230121) (generator eeschema) (uuid "{uid(PROJECT)}") (paper "A1")',
        '(title_block (title "ISA-1 Rev10 - painel passivo do teclado") (rev "Candidato"))',
        "(lib_symbols", *symbols, ")",
        note(f"64 teclas mecânicas • COL → contato → anodo {model} → catodo → ROW", 205.74, 33.02),
    ]
    for key in load_layout():
        row, col = key.matrix_row, key.matrix_col
        x, y = 50.8 + col * 93.98, 63.5 + row * 48.26
        switch, diode = f"SW{key.scan + 1}", f"D{key.scan + 1}"
        diode_x = x + 38.1
        lines += placed(switch, SWITCH, switch_footprint(key.width_quarter_u), x, y, SWITCH_PINS, 3.81)
        lines += placed(diode, model, footprint, diode_x, y, pins, 5.08)
        lines += [
            note(f"{key.key} · {row}/{col}", x + 19.05, y + 13.97),
            wire(x - 17.78, y, x - 12.7, y),
            label(f"COL{col}", x - 17.78, y, "right"),
            wire(x + 12.7, y, x + 19.05, y),
            wire(x + 19.05, y, diode_x - 12.7, y),
            label(f"K{key.scan:02d}_SW", x + 19.05, y),
            wire(diode_x + 12.7, y, diode_x + 17.78, y),
            label(f"ROW{row}", diode_x + 17.78, y),
        ]
        if not axial:
            lines.append(f'(no_connect (at {diode_x + 12.7:g} {y + 3.81:g}) (uuid "{uid(f"{PROJECT}:{diode}:nc")}"))')
    connector = {pin: f"ROW{pin - 1}" for pin in range(1, 9)}
    connector.update({pin: f"COL{pin - 11}" for pin in range(11, 19)})
    connector.update(dict.fromkeys((9, 10, 19, 20), "PANEL_GND"))
    lines += placed("J1", HEADER, HEADER_FOOTPRINT, 68.58, 467.36, HEADER_PINS, 15.24, connector)
    lines.append(note("J1 • linhas 1–8, colunas 11–18, terra 9/10/19/20", 190.5, 467.36))
    return "\n".join([*lines, ")", ""])


def generate(output, axial=False):
    if axial and output.resolve() == DEFAULT_OUTPUT.resolve():
        raise ValueError("axial trial must not overwrite baseline")
    model, pins = (AXIAL_DIODE, AXIAL_PINS) if axial else (DIODE, DIODE_PINS)
    symbols = [block(model, ref, pins, height).replace('"Divider:', f'"{LIBRARY}:', 1)
               for model, ref, pins, height in ((SWITCH, "SW", SWITCH_PINS, 3.81),
                                                (model, "D", pins, 5.08),
                                                (HEADER, "J", HEADER_PINS, 15.24))]
    write_project(output, PROJECT, LIBRARY, symbols, render_schematic(symbols, axial),
                  ("Button_Switch_Keyboard", "Diode_THT" if axial else "Package_TO_SOT_SMD", "Connector_IDC"),
                  "ISA-1 Rev10 keyboard panel")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--axial", action="store_true")
    args = parser.parse_args()
    output = args.output or (DEFAULT_OUTPUT.with_name(PROJECT + "_axial") if args.axial else DEFAULT_OUTPUT)
    generate(output, args.axial)
