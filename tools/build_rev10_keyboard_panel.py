"""Generate the standalone KiCad schematic for the Rev10 switch panel."""

import argparse
import json
from pathlib import Path

from build_rev9_divider import ROOT, block, component, uid
from simulation.keyboard.mechanical_layout import load_layout


PROJECT = "rev10_keyboard_panel"
DEFAULT_OUTPUT = ROOT / "hardware" / PROJECT
LIBRARY = "Keyboard_Panel"
SWITCH = "MX2A-L1NW"
DIODE = "BAT54"
HEADER = "61202021621"
DATASHEETS = {
    SWITCH: "https://www.cherry.de/fileadmin/media/Industrial/Switch/MX_RED/Data_sheet_MX2A_Red.pdf",
    DIODE: "https://assets.nexperia.com/documents/data-sheet/BAT54.pdf",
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


def render_schematic(symbols):
    lines = [
        f'(kicad_sch (version 20230121) (generator eeschema) (uuid "{uid(PROJECT)}") (paper "A1")',
        '(title_block (title "ISA-1 Rev10 - painel passivo do teclado") (rev "Candidato"))',
        "(lib_symbols", *symbols, ")",
        note("64 teclas mecânicas • COL → contato → anodo BAT54 → catodo → ROW", 205.74, 33.02),
    ]
    for key in load_layout():
        row, col = key.matrix_row, key.matrix_col
        x, y = 50.8 + col * 93.98, 63.5 + row * 48.26
        switch, diode = f"SW{key.scan + 1}", f"D{key.scan + 1}"
        diode_x = x + 38.1
        lines += placed(switch, SWITCH, switch_footprint(key.width_quarter_u), x, y, SWITCH_PINS, 3.81)
        lines += placed(diode, DIODE, DIODE_FOOTPRINT, diode_x, y, DIODE_PINS, 5.08)
        lines += [
            note(f"{key.key} · {row}/{col}", x + 19.05, y + 13.97),
            wire(x - 17.78, y, x - 12.7, y),
            label(f"COL{col}", x - 17.78, y, "right"),
            wire(x + 12.7, y, x + 19.05, y),
            wire(x + 19.05, y, diode_x - 12.7, y),
            label(f"K{key.scan:02d}_SW", x + 19.05, y),
            wire(diode_x + 12.7, y, diode_x + 17.78, y),
            label(f"ROW{row}", diode_x + 17.78, y),
            f'(no_connect (at {diode_x + 12.7:g} {y + 3.81:g}) (uuid "{uid(f"{PROJECT}:{diode}:nc")}"))',
        ]
    connector = {pin: f"ROW{pin - 1}" for pin in range(1, 9)}
    connector.update({pin: f"COL{pin - 11}" for pin in range(11, 19)})
    connector.update(dict.fromkeys((9, 10, 19, 20), "PANEL_GND"))
    lines += placed("J1", HEADER, HEADER_FOOTPRINT, 68.58, 467.36, HEADER_PINS, 15.24, connector)
    lines.append(note("J1 • linhas 1–8, colunas 11–18, terra 9/10/19/20", 190.5, 467.36))
    return "\n".join([*lines, ")", ""])


def generate(output):
    output.mkdir(parents=True, exist_ok=True)
    symbols = [block(model, ref, pins, height).replace('"Divider:', f'"{LIBRARY}:', 1)
               for model, ref, pins, height in ((SWITCH, "SW", SWITCH_PINS, 3.81),
                                                (DIODE, "D", DIODE_PINS, 5.08),
                                                (HEADER, "J", HEADER_PINS, 15.24))]
    (output / f"{PROJECT}.kicad_sch").write_text(render_schematic(symbols), encoding="utf-8", newline="\n")
    library_symbols = [symbol.replace(f'"{LIBRARY}:', '"', 1) for symbol in symbols]
    library = "\n".join(["(kicad_symbol_lib (version 20220914) (generator kicad_symbol_editor)",
                         *library_symbols, ")", ""])
    (output / f"{LIBRARY}.kicad_sym").write_text(library, encoding="utf-8", newline="\n")
    lib_table = (f'(sym_lib_table\n  (version 7)\n  (lib (name "{LIBRARY}")(type "KiCad")'
                 f'(uri "${{KIPRJMOD}}/{LIBRARY}.kicad_sym")(options "")(descr "ISA-1 Rev10 keyboard panel"))\n)\n')
    (output / "sym-lib-table").write_text(lib_table, encoding="utf-8", newline="\n")
    footprint_libraries = ("Button_Switch_Keyboard", "Package_TO_SOT_SMD", "Connector_IDC")
    footprint_table = ["(fp_lib_table", "  (version 7)"]
    for name in footprint_libraries:
        footprint_table.append(f'  (lib (name "{name}")(type "KiCad")'
                               f'(uri "${{KICAD9_FOOTPRINT_DIR}}/{name}.pretty")(options "")(descr ""))')
    (output / "fp-lib-table").write_text("\n".join([*footprint_table, ")", ""]), encoding="utf-8", newline="\n")
    project = output / f"{PROJECT}.kicad_pro"
    if not project.exists():
        project.write_text(json.dumps({"meta": {"filename": project.name, "version": 1}}, indent=2) + "\n",
                           encoding="utf-8", newline="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    generate(parser.parse_args().output)
