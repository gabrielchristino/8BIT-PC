"""Generate the hierarchical Rev10 CPU and active keyboard schematic."""

import argparse
from pathlib import Path

from build_rev9_divider import ROOT
from build_rev9_integrated import main as generate_cpu
from build_rev10_keyboard_interface import FRONTEND, LIBRARY, frontend_symbols, render
from isa1_kicad_project import write_library_tables, write_symbol_library


PROJECT = "rev10_mainboard"
DEFAULT_OUTPUT = ROOT / "hardware" / PROJECT


def generate(output):
    generate_cpu(output, PROJECT, keyboard=True, extra_sheets=((FRONTEND, "Interface ativa do teclado"),))
    symbols = frontend_symbols()
    (output / f"{FRONTEND}.kicad_sch").write_text(
        render(symbols, project=PROJECT, global_ports=True), encoding="utf-8", newline="\n")
    write_symbol_library(output, LIBRARY, symbols)
    write_library_tables(
        output, {"Divider": "ISA-1 CPU", LIBRARY: "ISA-1 Rev10 keyboard interface"},
        ("Package_SO", "Package_DIP", "Package_TO_SOT_SMD", "Package_TO_SOT_THT",
         "Resistor_SMD", "Capacitor_SMD", "Connector_IDC", "Connector_PinHeader_2.54mm", "Oscillator"),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    generate(parser.parse_args().output)
