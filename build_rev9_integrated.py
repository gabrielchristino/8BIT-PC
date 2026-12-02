"""Gera a Rev. 9 candidata, com fases, CPU/barramento e memória em folhas separadas."""

import json
from dataclasses import dataclass

from build_rev9_divider import (
    CAP_PINS, DECODER_PINS, FF_PINS, HEADER_PINS, ROOT, block, capture_components,
    component, divider_components, power_flag_symbol, uid,
)


PROJECT = "rev9_integrated"
V, G, CLK, RUN = "+5V", "GND", "CLK_31M25", "RUN_N"
SO14 = "Package_SO:SOIC-14_3.9x8.7mm_P1.27mm"
SO16 = "Package_SO:SOIC-16_3.9x9.9mm_P1.27mm"
SO20 = "Package_SO:SOIC-20W_7.5x12.8mm_P1.27mm"
MPN_FLASH = "SST39SF010A-70-4C-PHE"
MPN_RAM = "CY7C199CN-15PXC"
MPN_MUX = "CD74ACT151M96"
MPN_COUNTER = "CD74ACT161M96"
MPN_REGISTER = "SN74ACT574DWR"
MPN_DRIVER = "SN74ACT244DWR"
MPN_RECEIVER = "SN74LVTH244ADW"
MPN_XO = "SG-8101CA 31.250000MHz TCHPB"
CLK_CAPTURE, CLK_SRAM = "CLK_CAPTURE", "CLK_SRAM"
V3 = "+3V3"


def bus(name, bits=8):
    return [f"{name}{index}" for index in range(bits)]


def port(pins, nets):
    return dict(zip(pins, nets, strict=True))


FLASH_A = (12, 11, 10, 9, 8, 7, 6, 5, 27, 26, 23, 25, 4, 28, 29, 3, 2)
FLASH_D = (13, 14, 15, 17, 18, 19, 20, 21)
RAM_A = (10, 9, 8, 7, 6, 5, 4, 3, 25, 24, 21, 23, 2, 26, 1)
RAM_D = (11, 12, 13, 15, 16, 17, 18, 19)
MUX_D = (4, 3, 2, 1, 15, 14, 13, 12)
MUX_S = (11, 10, 9)
REG_D = tuple(range(2, 10))
REG_Q = tuple(range(19, 11, -1))
DRV_A = (2, 4, 6, 8, 11, 13, 15, 17)
DRV_Y = (18, 16, 14, 12, 9, 7, 5, 3)
GATES = ((1, 2, 3), (4, 5, 6), (9, 10, 8), (12, 13, 11))
NOR_GATES = ((2, 3, 1), (5, 6, 4), (8, 9, 10), (11, 12, 13))


def symbol_pins(inputs, outputs, power, idle=()):
    def side(names, kind, direction, top):
        return [(pin, name, kind, direction, top - 2.54 * index) for index, (pin, name) in enumerate(names.items())]

    return (*side(inputs, "input", "left", 22.86), *side(outputs, "output", "right", 22.86),
            *side(power, "power_in", "right", -17.78), *side(dict.fromkeys(idle, "NC"), "no_connect", "right", -25.4))


@dataclass(frozen=True)
class Part:
    pins: tuple
    footprint: str
    height: float = 26.67


PARTS = {
    MPN_FLASH: Part(symbol_pins({**port(FLASH_A, bus("A", 17)), 22: "CE#", 24: "OE#", 31: "WE#"},
                               port(FLASH_D, bus("DQ")), {16: "VSS", 32: "VDD"}, (1, 30)), "Package_DIP:DIP-32_W15.24mm", 29.21),
    MPN_RAM: Part(symbol_pins({**port(RAM_A, bus("A", 15)), 20: "CE#", 22: "OE#", 27: "WE#"},
                             {}, {14: "VSS", 28: "VDD"}), "Package_DIP:DIP-28_W7.62mm"),
    MPN_MUX: Part(symbol_pins({**port(MUX_D, bus("D")), **port(MUX_S, ("A", "B", "C")), 7: "G#"},
                             {5: "Y", 6: "W"}, {8: "GND", 16: "VCC"}), SO16),
    MPN_COUNTER: Part(symbol_pins({1: "CLR#", 2: "CLK", 3: "A", 4: "B", 5: "C", 6: "D", 7: "ENP", 9: "LOAD#", 10: "ENT"},
                                 {14: "QA", 13: "QB", 12: "QC", 11: "QD", 15: "RCO"}, {8: "GND", 16: "VCC"}), SO16),
    MPN_REGISTER: Part(symbol_pins({**port(REG_D, bus("D")), 1: "OE#", 11: "CLK"}, port(REG_Q, bus("Q")), {10: "GND", 20: "VCC"}), SO20),
    MPN_DRIVER: Part(symbol_pins({**port(DRV_A, bus("A")), 1: "1OE#", 19: "2OE#"}, port(DRV_Y, bus("Y")), {10: "GND", 20: "VCC"}), SO20),
    MPN_RECEIVER: Part(symbol_pins({**port(DRV_A, bus("A")), 1: "1OE#", 19: "2OE#"}, port(DRV_Y, bus("Y")), {10: "GND", 20: "VCC"}), SO20),
    "SN74ACT74D": Part(FF_PINS, SO14, 12.7),
    "Header6": Part(HEADER_PINS, "Connector_PinHeader_2.54mm:PinHeader_1x06_P2.54mm_Vertical", 10.16),
    "Header3": Part(HEADER_PINS[:3], "Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical", 7.62),
    "Capacitor": Part(CAP_PINS, "Capacitor_SMD:C_0805_2012Metric", 2.54),
    "Capacitor1206": Part(CAP_PINS, "Capacitor_SMD:C_1206_3216Metric", 2.54),
    "Resistor": Part(CAP_PINS, "Resistor_SMD:R_0805_2012Metric", 2.54),
}
PARTS[MPN_RAM] = Part((*PARTS[MPN_RAM].pins, *((pin, f"DQ{bit}", "bidirectional", "right", 22.86 - 2.54 * bit)
                                            for bit, pin in enumerate(RAM_D))), PARTS[MPN_RAM].footprint)
PARTS[MPN_DRIVER] = Part(tuple((pin, name, "tri_state" if pin in DRV_Y else kind, side, y)
                               for pin, name, kind, side, y in PARTS[MPN_DRIVER].pins), SO20)
for model in ("SN74ACT00D", "CD74ACT02M96", "SN74ACT08D", "SN74ACT32D"):
    pins = NOR_GATES if model == "CD74ACT02M96" else GATES
    PARTS[model] = Part(symbol_pins({pin: f"{index + 1}{letter}" for index, (a, b, _) in enumerate(pins)
                                    for pin, letter in ((a, "A"), (b, "B"))},
                                   {out: f"{index + 1}Y" for index, (_, _, out) in enumerate(pins)}, {7: "GND", 14: "VCC"}), SO14)
ACT11 = ((1, 2, 13, 12), (3, 4, 5, 6), (11, 10, 9, 8))
PARTS["SN74ACT11D"] = Part(symbol_pins(
    {pin: f"{gate}{letter}" for gate, pins in enumerate(ACT11, 1) for pin, letter in zip(pins[:3], "ABC")},
    {out: f"{gate}Y" for gate, (*_, out) in enumerate(ACT11, 1)}, {7: "GND", 14: "VCC"}), SO14)


def small_pins(inputs, outputs, power, power_out=()):
    """Pinos de componentes de alimentação e clock."""
    return tuple(
        (pin, name, kind, side, 7.62 - 2.54 * index - offset)
        for group, kind, side, offset in (
            (inputs, "input", "left", 0), (outputs, "output", "right", 0),
            (power, "power_in", "left", 15.24), (power_out, "power_out", "right", 15.24),
        )
        for index, (pin, name) in enumerate(dict(group).items())
    )


PARTS["SG-8101CA"] = Part(small_pins({1: "OE"}, {3: "OUT"}, {4: "VDD", 2: "GND"}),
                          "Oscillator:Oscillator_SMD_SeikoEpson_SG8002CA-4Pin_7.0x5.0mm_HandSoldering", 12.7)
PARTS["AP2112K-3.3TRG1"] = Part(small_pins({3: "EN"}, {}, {1: "VIN", 2: "GND"}, {5: "VOUT"}),
                                "Package_TO_SOT_SMD:SOT-23-5", 12.7)
PARTS["MCP100-475DI/TO"] = Part(small_pins({}, {1: "RESET#"}, {2: "VSS", 3: "VDD"}),
                                 "Package_TO_SOT_THT:TO-92_Inline", 12.7)
PARTS["CDC328AD"] = Part(symbol_pins({12: "A", 15: "1T/C", 13: "2T/C", 10: "3T/C", 9: "4T/C"},
    {16: "1Y1", 2: "1Y2", 3: "2Y1", 5: "2Y2", 6: "3Y", 8: "4Y"},
    {14: "VCC", 11: "VCC", 1: "GND", 4: "GND", 7: "GND"}), SO16)


class Sheet:
    """Cada folha mantém referências únicas e compartilha sinais por rótulos globais."""

    def __init__(self, name, title):
        self.name, self.title = name, title
        self.parts = []

    def add(self, ref, model, nets, value=None):
        self.parts.append((ref, model, value or model, nets))

    def render(self, output=ROOT, project=PROJECT, revision=9):
        models = sorted({model for _, model, _, _ in self.parts} | {"Capacitor"})
        prefixes = {"Header6": "J", "Header3": "J", "Capacitor": "C", "Capacitor1206": "C",
                    "Resistor": "R", "SG-8101CA": "X"}
        symbols = [block(model, prefixes.get(model, "U"),
                         PARTS[model].pins, PARTS[model].height) for model in models]
        lines = schematic_header(self.name, self.title, symbols, "A2", revision)
        for index, (ref, model, value, nets) in enumerate(self.parts):
            x = 53.34 + index % 6 * 86.36
            y = 63.5 + index // 6 * 78.74
            part = PARTS[model]
            lines += component(ref, model, value, part.footprint, x, y, part.pins, nets, part.height, project)
            if ref.startswith(("U", "X")):
                cap = PARTS["Capacitor"]
                rail = V3 if model in ("SG-8101CA", MPN_RECEIVER) else V
                lines += component(f"C{ref[1:]}", "Capacitor", "100nF", cap.footprint,
                                   x, y + 33.02, cap.pins, {1: rail, 2: G}, cap.height, project)
        child_path = f'/{uid(project)}/{uid(self.name + ":sheet")}'
        lines = [line.replace(f'(path "/{uid(project)}"', f'(path "{child_path}"') for line in lines]
        save_schematic(self.name, lines, output)
        return symbols


def gates(sheet, ref, family, equations):
    nets = {7: G, 14: V}
    for index, (a, b, y) in enumerate(NOR_GATES if family == "02" else GATES):
        if index < len(equations):
            nets.update(dict(zip((a, b, y), equations[index], strict=True)))
        else:
            nets.update({a: G, b: G})
    sheet.add(ref, "CD74ACT02M96" if family == "02" else f"SN74ACT{family}D", nets)


def ff(sheet, ref, first, second):
    nets = {7: G, 14: V}
    for pins, values in (((2, 3, 1, 4, 5, 6), first), ((12, 11, 13, 10, 9, 8), second)):
        nets.update({pin: value for pin, value in zip(pins, values, strict=True) if value is not None})
    sheet.add(ref, "SN74ACT74D", nets)


def reg(sheet, ref, clock, data, out):
    sheet.add(ref, MPN_REGISTER, {1: G, 10: G, 11: clock, 20: V, **port(REG_D, data), **port(REG_Q, out)})


def mux(sheet, ref, addresses, data, out):
    sheet.add(ref, MPN_MUX, {5: out, 7: G, 8: G, 16: V, **port(MUX_S, addresses), **port(MUX_D, data)})


def build_program_sheet(revision=9, opcode_bits=6):
    s = Sheet(f"rev{revision}_program", "PC e Flash de programa")
    pc = bus("PC", 16)
    for index in range(4):
        source = bus("IMM") if index < 2 else bus("MAR_H")
        s.add(f"U{10 + index}", MPN_COUNTER,
              {1: RUN, 2: "PC_CLK", 7: V, 8: G, 9: "PC_LOAD_N", 10: V if index == 0 else f"RCO{index - 1}", 16: V,
               **({15: f"RCO{index}"} if index < 3 else {}),
               **port((3, 4, 5, 6), source[4 * (index % 2):4 * (index % 2 + 1)]),
               **port((14, 13, 12, 11), pc[4 * index:4 * (index + 1)])})
    for ref, output in (("U14", "OP"), ("U15", "IMM")):
        out_pins = FLASH_D[:opcode_bits] if output == "OP" else FLASH_D
        s.add(ref, MPN_FLASH, {16: G, 22: G, 24: G, 31: V, 32: V, **port(FLASH_A, [*pc, G]),
                              **port(out_pins, bus(output, len(out_pins)))})
    gates(s, "U16", "00", (("ACC7", "ACC7", "NEG_N"), ("OP2", "NEG_N", "JUMP_OK"), ("JUMP_OK", "JUMP_GROUP", "PC_LOAD_N")))
    gates(s, "U17", "08", (("OP3", "OP4", "JUMP_GROUP"),))
    return s


def build_bus_sheet(revision=9, keyboard=False):
    s = Sheet(f"rev{revision}_bus", "Multiplexação e registradores da ISA")
    for ref, name in (("U20", "ADD"), ("U21", "NAND")):
        s.add(ref, MPN_FLASH, {16: G, 22: G, 24: G, 31: V, 32: V,
                              **port(FLASH_A, [*bus("ACC"), *bus("OPB"), G]), **port(FLASH_D, bus(name))})
    for index in range(8):
        imm, add, ram, nand = (f"{source}{index}" for source in ("IMM", "ADD", "MEM_DATA", "NAND"))
        pin = f"IN{index}" if keyboard or index < 2 else G
        mux(s, f"U{22 + index}", ("OP0", "OP1", "OP5"), (imm, add, ram, pin, imm, nand, ram, pin), f"BUS{index}")
    for index, name in enumerate(("OPB", "ACC", "OUT", "MAR_L", "MAR_H")):
        reg(s, f"U{30 + index}", f"CLK_{name}", bus("BUS"), bus(name))
    if not keyboard:
        for index in range(2):
            ff(s, f"U{35 + index}", (f"PS2_{index}", "PC_CLK", V, RUN, f"SYNC{index}", None),
               (f"SYNC{index}", "PC_CLK", V, RUN, f"IN{index}", None))
        s.add("J5", "Header6", {1: "PS2_0", 2: "PS2_1", 3: V, 4: G}, "PS/2 externo: DATA, CLK, +5 V, GND")
        s.add("R1", "Resistor", {1: V, 2: "PS2_0"}, "4.7k")
        s.add("R2", "Resistor", {1: V, 2: "PS2_1"}, "4.7k")
    s.add("J6", "Header6", dict(enumerate(bus("OUT")[:6], 1)), "VGA: bits RGB para DAC externo")
    s.add("J7", "Header6", {1: "OUT6", 2: "OUT7", 3: G}, "VGA: HSYNC, VSYNC e GND")
    return s


def build_sram_sheet(revision=9):
    s = Sheet(f"rev{revision}_sram", "SRAM com escrita postergada e encaminhamento em DQ")
    s.add("U40", MPN_RAM, {14: G, 20: G, 22: "RAM_OE_N", 27: "RAM_WE_N", 28: V,
                         **port(RAM_A, [*bus("MAR_L"), *bus("MAR_H", 7)]), **port(RAM_D, bus("DQ"))})
    s.add("U41", MPN_DRIVER, {1: "STORE_OE_N", 10: G, 19: "STORE_OE_N", 20: V,
                            **port(DRV_A, bus("STORE")), **port(DRV_Y, bus("DQ"))})
    s.add("U51", MPN_RECEIVER, {1: G, 10: G, 19: G, 20: V3,
                               **port(DRV_A, bus("DQ")), **port(DRV_Y, bus("MEM_DATA"))})
    reg(s, "U42", "PH4", bus("BUS"), bus("STORE_NEXT"))
    reg(s, "U43", "FRAME_CLK", bus("STORE_NEXT"), bus("STORE"))
    mux(s, "U44", ("OP0", "OP1", "OP3"), ("DST5_PRE", "DST5_PRE", G, "DST5_PRE", G, G, G, G), "WRITE_REQ")
    ff(s, "U45", ("WRITE_REQ", CLK_SRAM, RUN, V, "WRITE_SAMPLED", None),
       ("TAG_PENDING", "FRAME_CLK", RUN, V, "PENDING", "PENDING_N"))
    ff(s, "U46", ("WRITE_WINDOW_D", CLK_SRAM, RUN, V, None, "STORE_OE_N"),
       ("READ_WINDOW_D", CLK_SRAM, RUN, V, None, "RAM_OE_N"))
    ff(s, "U47", ("WE_WINDOW_D", CLK_SRAM, RUN, V, None, "RAM_WE_N"), (G, G, G, V, None, None))
    gates(s, "U48", "08", (("OP4", "OP2", "DST5_PRE"), ("PENDING", "PH1", "WE_WINDOW_D")))
    s.add("U49", "SN74ACT11D", {7: G, 14: V,
        **port(ACT11[0], ("PH0_N", "PH4_N", "PENDING", "WRITE_WINDOW_D")),
        **port(ACT11[1], ("PH0_N", "PH4_N", "PENDING_N", "READ_WINDOW_D")),
        **port(ACT11[2][:3], (G, G, G))})
    gates(s, "U54", "08", (("REQ_SAMPLE_N", RUN, "EXEC_ALLOW"), ("PH4", "EXEC_ALLOW", "PC_STEP"),
                            ("WRITE_SAMPLED", "EXEC_ALLOW", "TAG_PENDING")))
    return s


def build_clock_sheet(revision=9):
    s = Sheet(f"rev{revision}_clock", "Oscilador local, distribuição e reset de alimentação")
    s.add("X56", "SG-8101CA", {1: V3, 2: G, 3: "XO_OUT", 4: V3}, MPN_XO)
    s.add("U57", "AP2112K-3.3TRG1", {1: V, 2: G, 3: V, 5: V3})
    s.add("U58", "CDC328AD", {1: G, 3: CLK_CAPTURE, 4: G, 6: CLK_SRAM, 7: G, 9: G, 10: G,
                              11: V, 12: "CLK_SOURCE", 13: G, 14: V, 15: G, 16: CLK})
    s.add("U59", "MCP100-475DI/TO", {1: "POWER_GOOD_N", 2: G, 3: V})
    ff(s, "U55", (V, CLK_SRAM, "POWER_GOOD_N", V, "POR_STAGE", None),
       ("POR_STAGE", CLK_CAPTURE, "POWER_GOOD_N", V, "POR_N", None))
    s.add("R3", "Resistor", {1: "XO_OUT", 2: "XO_DAMPED"}, "22R")
    s.add("R4", "Resistor", {1: V, 2: "RESET_REQ_N"}, "10k")
    s.add("R5", "Resistor", {1: "CLK_SOURCE", 2: G}, "47k")
    s.add("J8", "Header3", {1: "XO_DAMPED", 2: "CLK_SOURCE", 3: "CLK_EXT"},
          "Clock: 1–2 local (padrão), 2–3 externo")
    for ref, value, rail in (
        ("C60", "4.7uF", V), ("C61", "4.7uF", V3), ("C62", "100nF", V),
        ("C63", "22uF", V), ("C64", "4.7uF", V), ("C65", "4.7uF", V), ("C66", "4.7uF", V),
        ("C67", "4.7uF", V3),
    ):
        s.add(ref, "Capacitor1206" if value != "100nF" else "Capacitor", {1: rail, 2: G}, value)
    return s


def schematic_header(name, title, symbols, paper, revision=9):
    return [f'(kicad_sch (version 20230121) (generator eeschema) (uuid "{uid(name)}") (paper "{paper}")',
            f'(title_block (title "ISA-1 Rev. {revision} - {title}"))', '(lib_symbols', *symbols, ')']


def save_schematic(name, lines, output=ROOT):
    # Rótulos globais são os conectores desta hierarquia; cada folha tem
    # uma instância única e os nomes de rede externos são auditáveis.
    lines = [line.replace('(label ', '(global_label ', 1).replace('" (at ', '" (shape passive) (at ', 1)
             if line.startswith('(label ') else line for line in lines]
    (output / f"{name}.kicad_sch").write_text("\n".join([*lines, ')', '']), encoding="utf-8")


def main(output=ROOT, project=PROJECT, keyboard=False, extra_sheets=()):
    output.mkdir(parents=True, exist_ok=True)
    revision = 10 if keyboard else 9
    standalone_library = (ROOT / "Divider.kicad_sym").read_text(encoding="utf-8").splitlines()
    base_names = {"SN74ACT74D", "Header5", "Header6", "Capacitor", "PWR_FLAG", "CD74ACT138M96"}
    base_symbols = [symbol.replace('(symbol "', '(symbol "Divider:', 1)
                    for symbol in standalone_library if symbol.startswith('(symbol "') and symbol.split('"', 2)[1] in base_names]
    sheets = (build_program_sheet(revision, opcode_bits=8 if keyboard else 6),
              build_bus_sheet(revision, keyboard), build_sram_sheet(revision), build_clock_sheet(revision))
    extra_symbols = [symbol for sheet in sheets for symbol in sheet.render(output, project, revision)]
    root = schematic_header(project, "Fases, captura, reset e integração", base_symbols,
                            "A2" if keyboard else "A3", revision)
    clock_lines = divider_components(project, expose_ph4_n=True, expose_ph0_n=True) + capture_components(project)
    reset_connector = str(uid("J1:4:net"))
    phase_reset_labels = {str(uid(f"U{index}:{pin}:net")) for index, pins in ((1, (4, 13)), (2, (1, 13)), (3, (1, 13))) for pin in pins}
    for line in clock_lines:
        reset = "RESET_REQ_N" if reset_connector in line else "POR_N" if any(label in line for label in phase_reset_labels) else RUN
        line = line.replace('"RESET_N"', f'"{reset}"')
        if str(uid("U3:9:net")) in line:
            line = line.replace('"PC_CLK"', '"FRAME_CLK"')
        if str(uid("U4:4:net")) in line:
            line = line.replace('"GND"', '"REQ_BLOCK"')
        if keyboard and str(uid("U4:5:net")) in line:
            line = line.replace('"GND"', '"OP6"')
        if str(uid("J1:3:net")) in line:
            line = line.replace(f'"{CLK}"', '"CLK_EXT"')
        if any(str(uid(f"U{ref}:{pin}:net")) in line for ref in (5, 6, 7) for pin in (3, 11)):
            line = line.replace(f'"{CLK}"', f'"{CLK_CAPTURE}"')
        root.append(line)
    # FRAME_CLK continua durante o reset funcional. A primeira amostra
    # fecha captura/PC para o próximo limite de ciclo, sem abortar o store.
    reset_pins = {1: "POR_N", 2: "RESET_REQ_N", 3: "FRAME_CLK", 4: V, 5: "REQ_SAMPLE_N", 6: "REQ_BLOCK", 7: G,
                  9: RUN, 10: V, 11: "FRAME_CLK", 12: "REQ_SAMPLE_N", 13: "POR_N", 14: V}
    root += component("U8", "SN74ACT74D", "SN74ACT74D", SO14, 297.18, 63.5, FF_PINS, reset_pins, 12.7, project)
    root += component("C8", "Capacitor", "100nF", PARTS["Capacitor"].footprint, 297.18, 99.06,
                      CAP_PINS, {1: V, 2: G}, 2.54, project)
    pc_pins = {1: RUN, 2: "PC_STEP", 3: CLK_SRAM, 4: V, 5: "PC_CLK", 7: G, 10: V, 11: G, 12: G, 13: G, 14: V}
    if keyboard:
        pc_pins.update({8: "KSEL_CLK", 10: RUN, 11: CLK_CAPTURE, 12: "KSEL_D_N", 13: V})
        ksel_pins = {1: "OP6", 2: "OP7", 3: G, 4: "REQ_BLOCK", 5: G,
                     6: "PH3", 8: G, 14: "KSEL_D_N", 16: V}
        root += component("U107", "CD74ACT138M96", "CD74ACT138M96", SO16, 449.58, 63.5,
                          DECODER_PINS, ksel_pins, 15.24, project)
        root += component("C108", "Capacitor", "100nF", PARTS["Capacitor"].footprint, 449.58, 99.06,
                          CAP_PINS, {1: V, 2: G}, 2.54, project)
    root += component("U9", "SN74ACT74D", "SN74ACT74D", SO14, 373.38, 63.5, FF_PINS, pc_pins, 12.7, project)
    root += component("C9", "Capacitor", "100nF", PARTS["Capacitor"].footprint, 373.38, 99.06,
                      CAP_PINS, {1: V, 2: G}, 2.54, project)
    pages = [*((sheet.name, sheet.title) for sheet in sheets), *extra_sheets]
    for index, (name, title) in enumerate(pages, 1):
        row, column = divmod(index - 1, 5)
        x = 17.78 + column * 99.06
        y = 16.51 if row == 0 else 279.4 + (row - 1) * 25.4
        root.append(f'(sheet (at {x:g} {y:g}) (size 83.82 12.7) (stroke (width 0.254) (type default)) '
                    f'(fill (color 0 0 0 0)) (uuid "{uid(name + ":sheet")}") '
                    f'(property "Sheetname" "{title}" (at {x:g} {y - 1.27:g} 0) (effects (font (size 1.27 1.27)) (justify left bottom))) '
                    f'(property "Sheetfile" "{name}.kicad_sch" (at {x:g} {y + 13.97:g} 0) (effects (font (size 1.27 1.27)) (justify left top))) '
                    f'(instances (project "{project}" (path "/{uid(project)}" (page "{index + 1}")))))')
    save_schematic(project, root, output)
    unique = {line.split('"', 2)[1]: line for line in (*base_symbols, *extra_symbols)}
    (output / "Divider.kicad_sym").write_text("\n".join([standalone_library[0],
        *(line.replace('"Divider:', '"', 1) for line in unique.values()), ')', '']), encoding="utf-8")
    project_file = output / f"{project}.kicad_pro"
    if not project_file.exists():
        project_file.write_text(json.dumps({"meta": {"filename": project_file.name, "version": 1}}, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
