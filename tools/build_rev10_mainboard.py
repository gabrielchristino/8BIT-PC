"""Generate the hierarchical Rev10 CPU, keyboard and video schematic."""

import argparse
from pathlib import Path

from build_rev9_divider import ROOT
from build_rev9_integrated import main as generate_cpu
from build_rev10_keyboard_interface import FRONTEND, LIBRARY, frontend_symbols, render
from build_rev10_video_raster import LIBRARY as VIDEO_LIBRARY, SHEET as VIDEO_SHEET, TITLE as VIDEO_TITLE
from build_rev10_video_raster import raster_symbols, render_raster
from build_rev10_video_output import LIBRARY as OUTPUT_LIBRARY, SHEET as OUTPUT_SHEET, TITLE as OUTPUT_TITLE
from build_rev10_video_output import LOCAL_FOOTPRINTS, output_symbols, render_output, write_connector_footprint
from isa1_kicad_project import write_library_tables, write_symbol_library


PROJECT = "rev10_mainboard"
DEFAULT_OUTPUT = ROOT / "hardware" / PROJECT


def generate(output):
    sheets = ((FRONTEND, "Interface ativa do teclado"), (VIDEO_SHEET, VIDEO_TITLE), (OUTPUT_SHEET, OUTPUT_TITLE))
    generate_cpu(output, PROJECT, keyboard=True, extra_sheets=sheets)
    symbols = frontend_symbols()
    (output / f"{FRONTEND}.kicad_sch").write_text(
        render(symbols, project=PROJECT, global_ports=True), encoding="utf-8", newline="\n")
    write_symbol_library(output, LIBRARY, symbols)
    video_symbols = raster_symbols()
    (output / f"{VIDEO_SHEET}.kicad_sch").write_text(
        render_raster(PROJECT, video_symbols), encoding="utf-8", newline="\n")
    write_symbol_library(output, VIDEO_LIBRARY, video_symbols)
    dac_symbols = output_symbols()
    (output / f"{OUTPUT_SHEET}.kicad_sch").write_text(
        render_output(PROJECT, dac_symbols), encoding="utf-8", newline="\n")
    write_symbol_library(output, OUTPUT_LIBRARY, dac_symbols)
    write_connector_footprint(output / f"{LOCAL_FOOTPRINTS}.pretty")
    write_library_tables(
        output, {"Divider": "ISA-1 CPU", LIBRARY: "ISA-1 Rev10 keyboard interface",
                 VIDEO_LIBRARY: "ISA-1 Rev10 VGA raster", OUTPUT_LIBRARY: "ISA-1 Rev10 VGA output"},
        ("Package_SO", "Package_DIP", "Package_TO_SOT_SMD", "Package_TO_SOT_THT",
         "Resistor_SMD", "Capacitor_SMD", "Connector_IDC", "Connector_PinHeader_2.54mm", "Oscillator", "TestPoint"),
        local_footprints=(LOCAL_FOOTPRINTS,),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    generate(parser.parse_args().output)
