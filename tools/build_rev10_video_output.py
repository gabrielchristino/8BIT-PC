"""Render the regulated RGB332 DAC and the DE-15 port for the Rev10 mainboard."""

from build_rev9_divider import block, component, uid
from build_rev9_integrated import GATES, PARTS, Part, SO14, symbol_pins
from build_rev10_keyboard_panel import note
from simulation.video.rgb332_ladder import BLUE, BLUE_SHUNT, BLEED, RED_GREEN, RG_SHUNT


LIBRARY = "Video_Output"
SHEET = "rev10_video_output"
TITLE = "Saída VGA RGB332"
LOCAL_FOOTPRINTS = "ISA1_Video"
CONNECTOR = "A-HDF 15 A-KG/T"
CONNECTOR_FOOTPRINT = "Assmann_A-HDF_15_A-KG_T"
GND, VCC, RGB_VREF = "GND", "+5V", "RGB_VREF"
BUFFER = "SN74ACT08DR"
SWITCH = "TMUX1134PWR"
LDO = "LP5907MFX-3.3/NOPB"
PROTECTION = "TPD7S019-15DBQR"
SOURCE = {
    "R": ("VGA_RED", RED_GREEN, RG_SHUNT),
    "G": ("VGA_GREEN", RED_GREEN, RG_SHUNT),
    "B": ("VGA_BLUE", BLUE, BLUE_SHUNT),
}
MUX_CONTACTS = (
    (1, 2, 4, 3), (10, 9, 7, 8), (11, 12, 14, 13), (20, 19, 17, 18),
)
VGA_PORTS = (("VGA_RED", 1), ("VGA_GREEN", 2), ("VGA_BLUE", 3),
             ("VGA_HSYNC", 13), ("VGA_VSYNC", 14))
PORTS = {GND, VCC, "VGA_VISIBLE", "VGA_HSYNC_N", "VGA_VSYNC_N",
         *(f"OUT{bit}" for bit in range(8))}

SWITCH_PINS = (
    *symbol_pins({sel: f"SEL{channel}" for channel, (sel, _, _, _) in enumerate(MUX_CONTACTS, 1)},
                 {}, {5: "VSS", 6: "GND", 16: "VDD"}, (15,)),
    *((pin, f"S{channel + 1}{letter}", "passive", "left", 10.16 - 2.54 * (channel * 2 + index))
      for channel, (_, first, second, _) in enumerate(MUX_CONTACTS)
      for index, (pin, letter) in enumerate(((first, "A"), (second, "B")))),
    *((drain, f"D{channel}", "passive", "right", 22.86 - 2.54 * (channel - 1))
      for channel, (_, _, _, drain) in enumerate(MUX_CONTACTS, 1)),
)

TPD_PINS = (
    *symbol_pins({10: "DDC_IN1", 11: "DDC_IN2", 13: "SYNC_IN1", 15: "SYNC_IN2"},
                 {9: "DDC_OUT1", 12: "DDC_OUT2", 14: "SYNC_OUT1", 16: "SYNC_OUT2"},
                 {1: "VCC_SYNC", 2: "VCC_VIDEO", 6: "GND", 7: "VCC_DDC"}),
    *((pin, name, "passive", "left", 7.62 - 2.54 * index)
      for index, (pin, name) in enumerate(((3, "VIDEO1"), (4, "VIDEO2"), (5, "VIDEO3"), (8, "BYP")))),
)
REGULATOR_PINS = (
    (1, "IN", "power_in", "left", 5.08), (2, "GND", "power_in", "left", 0),
    (3, "EN", "input", "left", -5.08), (4, "NC", "no_connect", "right", -5.08),
    (5, "OUT", "power_out", "right", 5.08),
)
DE15_CONTACTS = {
    1: "RED", 2: "GREEN", 3: "BLUE", 4: "ID2", 5: "GND", 6: "RED RTN", 7: "GREEN RTN", 8: "BLUE RTN",
    9: "+5 V DDC", 10: "SYNC RTN", 11: "ID0", 12: "SDA", 13: "HSYNC", 14: "VSYNC", 15: "SCL", 16: "SHIELD",
}
OUTPUT_PARTS = {
    BUFFER: Part(PARTS["SN74ACT08D"].pins, SO14),
    SWITCH: Part(SWITCH_PINS, "Package_SO:TSSOP-20_4.4x6.5mm_P0.65mm"),
    LDO: Part(REGULATOR_PINS, "Package_TO_SOT_SMD:SOT-23-5", 10.16),
    PROTECTION: Part(TPD_PINS, "Package_SO:SSOP-16_3.9x4.9mm_P0.635mm", 27.94),
    CONNECTOR: Part(tuple((pin, name, "passive", "left", 19.05 - 2.54 * (pin - 1))
                          for pin, name in DE15_CONTACTS.items()),
                    f"{LOCAL_FOOTPRINTS}:{CONNECTOR_FOOTPRINT}", 22.86),
    "Capacitor": PARTS["Capacitor"],
    "Resistor": PARTS["Resistor"],
    "VideoTestPoint": Part(((1, "TP", "passive", "left", 0),), "TestPoint:TestPoint_Pad_D1.5mm", 2.54),
}


def output_symbols():
    references = {"Capacitor": "C", "Resistor": "R", CONNECTOR: "J", "VideoTestPoint": "TP"}
    return [block(model, references.get(model, "U"), part.pins, part.height).replace('"Divider:', f'"{LIBRARY}:', 1)
            for model, part in OUTPUT_PARTS.items()]


def output_devices():
    for index in range(2):
        blanking = {7: GND, 14: VCC}
        switches = {5: GND, 6: GND, 16: RGB_VREF}
        for gate, ((a, b, output), (sel, high, low, drain)) in enumerate(zip(GATES, MUX_CONTACTS, strict=True)):
            bit = 4 * index + gate
            blanking.update({a: f"OUT{bit}", b: "VGA_VISIBLE", output: f"RGB_SEL{bit}"})
            switches.update({sel: f"RGB_SEL{bit}", high: RGB_VREF, low: GND, drain: f"RGB_BIT{bit}"})
        yield f"U{301 + index}", BUFFER, blanking, 55.88, 66.04 + index * 76.2, None
        yield f"U{303 + index}", SWITCH, switches, 140.97, 66.04 + index * 76.2, None
    yield "U305", LDO, {1: VCC, 2: GND, 3: VCC, 5: RGB_VREF}, 60.96, 215.9, None

    weights = []
    for color in "BGR":
        signal, values, _ = SOURCE[color]
        weights.extend((signal, resistance) for resistance in values)
    for bit, (signal, resistance) in enumerate(weights):
        yield f"R{301 + bit}", "Resistor", {1: f"RGB_BIT{bit}", 2: signal},             228.6 + (bit // 4) * 86.36, 38.1 + (bit % 4) * 31.75, f"{resistance}R"
    for index, (signal, _, shunt) in enumerate(SOURCE.values(), 309):
        yield f"R{index}", "Resistor", {1: signal, 2: GND}, 401.32, 45.72 + (index - 309) * 31.75, f"{shunt}R"
    yield "R312", "Resistor", {1: RGB_VREF, 2: GND}, 152.4, 215.9, f"{BLEED}R"
    for index, sync in enumerate(("HSYNC", "VSYNC"), 313):
        yield f"R{index}", "Resistor", {1: f"VGA_{sync}_DRIVE", 2: f"VGA_{sync}"},             367.03, 175.26 + (index - 313) * 20.32, "33.2R"

    yield "U306", PROTECTION, {1: VCC, 2: VCC, 3: "VGA_RED", 4: "VGA_GREEN", 5: "VGA_BLUE",
                                6: GND, 7: GND, 8: "VGA_ESD_BYP", 10: GND, 11: GND,
                                13: "VGA_VSYNC_N", 14: "VGA_VSYNC_DRIVE",
                                15: "VGA_HSYNC_N", 16: "VGA_HSYNC_DRIVE"}, 269.24, 193.04, None
    yield "J301", CONNECTOR, {**{pin: signal for signal, pin in VGA_PORTS},
                              **dict.fromkeys((5, 6, 7, 8, 10, 16), GND)}, 477.52, 184.15, None

    caps = ((VCC, GND, "100nF"), (VCC, GND, "100nF"), (RGB_VREF, GND, "100nF"), (RGB_VREF, GND, "100nF"),
            (VCC, "VGA_CIN_R", "2.2uF"), (RGB_VREF, "VGA_COUT_R", "2.2uF"),
            (VCC, GND, "100nF"), (VCC, GND, "100nF"), ("VGA_ESD_BYP", GND, "220nF"))
    for index, (rail, ret, value) in enumerate(caps):
        x = 53.34 + (index % 5) * 101.6
        y = 266.7 + (index // 5) * 25.4
        yield f"C{301 + index}", "Capacitor", {1: rail, 2: ret}, x, y, value
    for index, ret in enumerate(("VGA_CIN_R", "VGA_COUT_R"), 315):
        yield f"R{index}", "Resistor", {1: ret, 2: GND}, 459.74, 289.56 + (index - 315) * 19.05, "0.10R"
    for index, signal in enumerate((RGB_VREF, "VGA_RED", "VGA_GREEN", "VGA_BLUE"), 301):
        yield f"TP{index}", "VideoTestPoint", {1: signal}, 58.42 + (index - 301) * 104.14, 365.76, "TestPoint"


def render_output(project, symbols):
    lines = [
        f'(kicad_sch (version 20230121) (generator eeschema) (uuid "{uid(SHEET)}") (paper "A2")',
        '(title_block (title "ISA-1 Rev10 - DAC RGB332 e saída VGA") (rev "Candidato"))',
        "(lib_symbols", *symbols, ")",
        note("OUT[7:5] vermelho • OUT[4:2] verde • OUT[1:0] azul", 119.38, 19.05),
        note("Apagamento por VGA_VISIBLE. Saída RGB terminada em 75 Ω no receptor.", 124.46, 26.67),
        note("Modo fixo. Sem alimentação no pino 9. DDC sem conexão.", 462.28, 222.25),
        note("C305/C306 com ESR em série. Desacoplamento de U301 a U306.", 137.16, 247.65),
    ]
    for ref, model, nets, x, y, value in output_devices():
        part = OUTPUT_PARTS[model]
        lines.extend(component(ref, model, value or model, part.footprint, x, y, part.pins, nets,
                               part.height, project))
    child_path = f'/{uid(project)}/{uid(SHEET + ":sheet")}'
    for index, line in enumerate(lines):
        line = line.replace('lib_id "Divider:', f'lib_id "{LIBRARY}:', 1)
        line = line.replace(f'(path "/{uid(project)}"', f'(path "{child_path}"')
        if line.startswith("(label ") and line.split('"', 2)[1] in PORTS:
            line = line.replace("(label ", "(global_label ", 1).replace('" (at ', '" (shape passive) (at ', 1)
        lines[index] = line
    return "\n".join([*lines, ")", ""])


def write_connector_footprint(directory):
    """Create the Assmann family footprint from ASS 4897 CO rev15, sheets 3 and 4."""
    directory.mkdir(parents=True, exist_ok=True)
    lines = [
        f'(footprint "{CONNECTOR_FOOTPRINT}" (version 20241229) (generator pcbnew) (layer "F.Cu")',
        '  (descr "Assmann A-HDF 15 A-KG/T, ASS 4897 CO rev15, with screwlock")',
        '  (attr through_hole)',
        '  (fp_text reference "REF**" (at -4.31 -2.2) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))',
        '  (fp_text value "A-HDF 15 A-KG/T" (at -4.31 22) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))',
        '  (fp_rect (start -19.715 -1.3) (end 11.095 13.97) (stroke (width 0.1) (type solid)) (fill none) (layer "F.Fab"))',
        '  (fp_rect (start -20.25 -1.8) (end 11.6 19.3) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd"))',
        '  (fp_line (start -14.12 13.97) (end 5.5 13.97) (stroke (width 0.1) (type dash)) (layer "Dwgs.User"))',
        '  (fp_text user "PCB EDGE" (at -4.31 14.8) (layer "Dwgs.User") (effects (font (size 0.8 0.8) (thickness 0.12))))',
        '  (fp_line (start -0.9 -1.6) (end 0 -1.25) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))',
    ]
    for pin in range(1, 16):
        row, pos = divmod(pin - 1, 5)
        x = -2.29 * pos + (1.145 if row == 1 else 0)
        shape = "rect" if pin == 1 else "circle"
        lines.append(f'  (pad "{pin}" thru_hole {shape} (at {x:g} {row * 2.54:g}) '
                     '(size 1.8 1.8) (drill 1) (layers "*.Cu" "*.Mask"))')
    for x in (-16.805, 8.185):
        lines.append(f'  (pad "16" thru_hole circle (at {x:g} 2.54) (size 4.8 4.8) '
                     '(drill 3.4) (layers "*.Cu" "*.Mask"))')
    (directory / f"{CONNECTOR_FOOTPRINT}.kicad_mod").write_text(
        "\n".join([*lines, ")", ""]), encoding="ascii", newline="\n")
