"""Render the Rev10 discrete raster sheet for the integrated CPU project."""

from build_rev9_divider import block, component, uid
from build_rev9_integrated import DRV_A, DRV_Y, GATES, NOR_GATES, PARTS, Part, SO14, symbol_pins
from build_rev10_keyboard_panel import note


LIBRARY = "Video_Raster"
SHEET = "rev10_video_raster"
TITLE = "Raster VGA"
VCC, GND = "+5V", "GND"
COUNTER, FF, DRIVER = "CD74ACT161M96", "SN74ACT74DR", "SN74ACT244DWR"
GATE_PINS = {
    "CD74ACT20M96": ((1, 2, 4, 5, 6), (9, 10, 12, 13, 8)),
    "SN74ACT04DR": ((1, 2), (3, 4), (5, 6), (9, 8), (11, 10), (13, 12)),
    "SN74ACT00DR": GATES,
    "CD74ACT02M96": NOR_GATES,
    "SN74ACT32DR": GATES,
}

GATE_LOGIC = {
    "CD74ACT20M96": (
        ("H_LAST_N", "H7", "H6", "H2", "H1"),
        ("V_LAST_N", "V9", "V3", "V2", VCC),
        ("V_MID_NOT_FULL", "V7", "V6", "V5", "V4"),
        ("H_AT_LEAST_3", "NH4", "NH3", "NH2", "H_LOW2_N"),
        ("H_BELOW_27_A", "H4", "H3", "H2", VCC),
        ("H_BELOW_27_B", "H4", "H3", "H1", "H0"),
        ("H_GROUP_N", "H7", "NH6", "H5", VCC),
        ("H_WINDOW_N", "H_AT_LEAST_3", "H_BELOW_27_A", "H_BELOW_27_B", VCC),
        ("V_HI_N", "V8", "V7", "V6", "V5"),
        ("V_LO_N", "NV4", "V3", "NV2", "V1"),
        ("H_LOW_FOUR_N", "H4", "H3", "H2", "H1"),
        ("H_BOUNDARY_N", "H7", "H0", "H_LOW_FOUR", VCC),
        ("BLANK", "H_BOUNDARY_N", "H_LATER_N", "NV9", "V_HI_N"),
    ),
    "SN74ACT04DR": (
        ("NH2", "H2"), ("NH3", "H3"), ("NH4", "H4"), ("NH5", "H5"), ("NH6", "H6"),
        ("NV2", "V2"), ("NV4", "V4"), ("NV9", "V9"), ("V_RCO_N", "V_RCO"), ("H_LOW_FOUR", "H_LOW_FOUR_N"),
    ),
    "SN74ACT00DR": (
        ("H_LOW2_N", "H1", "H0"), ("H_LATER", "NH6", "NH5"), ("H_LATER_N", "H7", "H_LATER"),
    ),
    "CD74ACT02M96": (
        ("V_UPPER_CARRY", "V_RCO_N", "V_MID_NOT_FULL"),
        ("HSYNC", "H_GROUP_N", "H_WINDOW_N"), ("VSYNC", "V_HI_N", "V_LO_N"),
    ),
    "SN74ACT32DR": (("V_FRAME_LOAD_N", "H_LAST_N", "V_LAST_N"),),
}

PORTS = {VCC, GND, "FRAME_CLK", "PH1", "PH3", "POR_N", "VGA_HSYNC_N", "VGA_VSYNC_N", "VGA_VISIBLE"}
TESTPOINT = "VideoTestPoint"
VIDEO_PARTS = {
    COUNTER: PARTS[COUNTER], FF: PARTS["SN74ACT74D"], DRIVER: PARTS[DRIVER],
    "Capacitor": PARTS["Capacitor"], "Capacitor1206": PARTS["Capacitor1206"],
    TESTPOINT: Part(((1, "TP", "passive", "left", 0),), "TestPoint:TestPoint_Pad_D1.5mm", 2.54),
}


def gate_part(model, sections):
    labels = {}
    outputs = {}
    for unit, (*inputs, output) in enumerate(sections, 1):
        labels.update({pin: f"{unit}{letter}" for pin, letter in zip(inputs, "ABCD")})
        outputs[output] = f"{unit}Y"
    return Part(symbol_pins(labels, outputs, {7: "GND", 14: "VCC"},
                            (3, 11) if model == "CD74ACT20M96" else ()), SO14)


VIDEO_PARTS.update({model: gate_part(model, sections) for model, sections in GATE_PINS.items()})


def raster_symbols():
    return [block(model, "C" if model.startswith("Capacitor") else "TP" if model == TESTPOINT else "U",
                  part.pins, part.height).replace('"Divider:', f'"{LIBRARY}:', 1)
            for model, part in VIDEO_PARTS.items()]


def register_pair(clock, first, second):
    common = {3: clock, 11: clock, 7: GND, 14: VCC}
    for pins, signals in zip(((1, 2, 4, 5, 6), (13, 12, 10, 9, 8)), (first, second), strict=True):
        common.update(zip(pins, signals, strict=True))
    return common


def raster_devices():
    # The source phases drive local buffer inputs. Each output has its own load group.
    outputs = ("H_CLK", "V_CLK", "SCAN_CLK_A", "SCAN_CLK_B", "RELEASE_CLK", "RST_A_N", "RST_B_N", "RST_C_N")
    inputs = ("FRAME_CLK", "FRAME_CLK", "PH3", "PH3", "PH1", "LOCAL_POR_N", "LOCAL_POR_N", "LOCAL_POR_N")
    yield "U201", DRIVER, {**dict(zip(DRV_A, inputs)), **dict(zip(DRV_Y, outputs)),
                           1: GND, 10: GND, 19: GND, 20: VCC}
    yield "U202", FF, register_pair("RELEASE_CLK",
        ("POR_N", VCC, VCC, "POR_STAGE1_N", None),
        ("POR_N", "POR_STAGE1_N", VCC, "LOCAL_POR_N", None))

    counters = (
        ("H", 0, "H_CLK", "RST_A_N", "H_LOAD_N", VCC, VCC, "H_RCO"),
        ("H", 4, "H_CLK", "RST_B_N", "H_LOAD_N", VCC, "H_UPPER_ENABLE", None),
        ("V", 0, "V_CLK", "RST_A_N", "V_LOAD_N", "LINE_ENABLE", VCC, "V_RCO"),
        ("V", 4, "V_CLK", "RST_A_N", "V_LOAD_N", "LINE_ENABLE", "V_MIDDLE_ENABLE", None),
        ("V", 8, "V_CLK", "RST_B_N", "V_LOAD_N", "LINE_ENABLE", "V_UPPER_ENABLE", None),
    )
    for idx, (axis, base, clk, reset, load, enp, ent, carry) in enumerate(counters, 203):
        bits = {pin: f"{axis}{base + bit}" if axis == "H" or 0 < base + bit < 10 else None
                for bit, pin in enumerate((14, 13, 12, 11))}
        yield f"U{idx}", COUNTER, {1: reset, 2: clk, **dict.fromkeys(range(3, 7), GND), 7: enp,
                                   8: GND, 9: load, 10: ent, 15: carry, 16: VCC, **bits}

    yield "U208", FF, register_pair("SCAN_CLK_A",
        (VCC, "H_LAST_N", "RST_A_N", "H_LOAD_N", "LINE_ENABLE"),
        (VCC, "V_FRAME_LOAD_N", "RST_B_N", "V_LOAD_N", None))
    yield "U209", FF, register_pair("SCAN_CLK_A",
        ("RST_B_N", "H_RCO", VCC, "H_UPPER_ENABLE", None),
        ("RST_C_N", "V_RCO", VCC, "V_MIDDLE_ENABLE", None))
    yield "U210", FF, register_pair("SCAN_CLK_B",
        ("RST_C_N", "V_UPPER_CARRY", VCC, "V_UPPER_ENABLE", None),
        ("RST_C_N", "HSYNC", VCC, None, "VGA_HSYNC_N"))
    yield "U211", FF, register_pair("SCAN_CLK_B",
        ("RST_C_N", "VSYNC", VCC, None, "VGA_VSYNC_N"),
        (VCC, "BLANK", "RST_C_N", None, "VGA_VISIBLE"))

    idx = 212
    for model, sections in GATE_PINS.items():
        gates = GATE_LOGIC[model]
        for start in range(0, len(gates), len(sections)):
            available = gates[start:start + len(sections)]
            nets = {7: GND, 14: VCC}
            for gate, (*inputs, output) in enumerate(sections):
                sink, *signals = available[gate] if gate < len(available) else (None, *([GND] * len(inputs)))
                nets.update(zip(inputs, signals, strict=True))
                nets[output] = sink
            yield f"U{idx}", model, nets
            idx += 1


def render_raster(project, symbols):
    lines = [
        f'(kicad_sch (version 20230121) (generator eeschema) (uuid "{uid(SHEET)}") (paper "A2")',
        '(title_block (title "ISA-1 Rev10 - Raster VGA discreto") (rev "Candidato"))',
        "(lib_symbols", *symbols, ")",
        note("199 ciclos por linha, 525 linhas por quadro. Contagem em FRAME_CLK e captura em PH3.", 184.15, 19.05),
        note("Reset de vídeo por POR_N com liberação em PH1. Sincronismo independente de RUN_N.", 184.15, 26.67),
    ]

    def add(ref, model, signals, x, y, value=None):
        part = VIDEO_PARTS[model]
        lines.extend(component(ref, model, value or model, part.footprint, x, y, part.pins, signals,
                               part.height, project))

    for index, (ref, model, nets) in enumerate(raster_devices()):
        x = 50.8 + index % 6 * 93.98
        y = 66.04 + index // 6 * 88.9
        add(ref, model, nets, x, y)
        add(f"C{ref[1:]}", "Capacitor", {1: VCC, 2: GND}, x, y + 36.83, "100nF")

    add("C224", "Capacitor1206", {1: VCC, 2: GND}, 520.7, 331.47, "4.7uF")
    lines.append(note("Pontos de teste de sincronismo e janela ativa", 126.0, 376.0))
    for idx, signal in enumerate(("VGA_HSYNC_N", "VGA_VSYNC_N", "VGA_VISIBLE"), 201):
        add(f"TP{idx}", TESTPOINT, {1: signal}, 66.04 + (idx - 201) * 106.68, 392.43, "TestPoint")

    child_path = f'/{uid(project)}/{uid(SHEET + ":sheet")}'
    for index, line in enumerate(lines):
        line = line.replace('lib_id "Divider:', f'lib_id "{LIBRARY}:', 1)
        line = line.replace(f'(path "/{uid(project)}"', f'(path "{child_path}"')
        if line.startswith("(label ") and line.split('"', 2)[1] in PORTS:
            line = line.replace("(label ", "(global_label ", 1).replace('" (at ', '" (shape passive) (at ', 1)
        lines[index] = line
    return "\n".join([*lines, ")", ""])
