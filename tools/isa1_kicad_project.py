"""Write a reproducible KiCad project using installed footprint libraries."""

import json


def write_project(output, project, library_name, symbols, schematic, footprint_libraries, description):
    output.mkdir(parents=True, exist_ok=True)
    (output / f"{project}.kicad_sch").write_text(schematic, encoding="utf-8", newline="\n")
    write_symbol_library(output, library_name, symbols)
    write_library_tables(output, {library_name: description}, footprint_libraries)
    prj = output / f"{project}.kicad_pro"
    if not prj.exists():
        prj.write_text(json.dumps({"meta": {"filename": prj.name, "version": 1}}, indent=2) + "\n",
                       encoding="utf-8", newline="\n")


def write_symbol_library(output, library_name, symbols):
    library_symbols = [symbol.replace(f'"{library_name}:', '"', 1) for symbol in symbols]
    lib_text = "\n".join(["(kicad_symbol_lib (version 20220914) (generator kicad_symbol_editor)",
                          *library_symbols, ")", ""])
    (output / f"{library_name}.kicad_sym").write_text(lib_text, encoding="utf-8", newline="\n")


def write_library_tables(output, symbol_libraries, footprint_libraries, *, local_footprints=()):
    symbol_table = ["(sym_lib_table", "  (version 7)"]
    for name, description in symbol_libraries.items():
        symbol_table.append(f'  (lib (name "{name}")(type "KiCad")'
                            f'(uri "${{KIPRJMOD}}/{name}.kicad_sym")(options "")(descr "{description}"))')
    (output / "sym-lib-table").write_text("\n".join([*symbol_table, ")", ""]), encoding="utf-8", newline="\n")
    footprint_table = ["(fp_lib_table", "  (version 7)"]
    for name in footprint_libraries:
        footprint_table.append(f'  (lib (name "{name}")(type "KiCad")'
                               f'(uri "${{KICAD9_FOOTPRINT_DIR}}/{name}.pretty")(options "")(descr ""))')
    for name in local_footprints:
        footprint_table.append(f'  (lib (name "{name}")(type "KiCad")'
                               f'(uri "${{KIPRJMOD}}/{name}.pretty")(options "")(descr ""))')
    (output / "fp-lib-table").write_text("\n".join([*footprint_table, ")", ""]), encoding="utf-8", newline="\n")
