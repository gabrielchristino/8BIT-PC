"""Audit the DAC path and the VGA connector against an independent pin map."""

import re
from collections import Counter

from verify_rev9_integrated import require
from verify_rev10_video_raster import NC, read_pins


P, G, REF = "+5V", "GND", "RGB_VREF"
VALUES = {
    "U301": "SN74ACT08DR", "U302": "SN74ACT08DR",
    "U303": "TMUX1134PWR", "U304": "TMUX1134PWR",
    "U305": "LP5907MFX-3.3/NOPB", "U306": "TPD7S019-15DBQR", "J301": "A-HDF 15 A-KG/T",
    **{f"R{index}": f"{resistance}R" for index, resistance in
       enumerate((442, 301, 1210, 604, 309, 1210, 604, 309, 133, 133, 143, 3010, 33.2, 33.2), 301)},
    "R315": "0.10R", "R316": "0.10R",
    **{f"C{index}": value for index, value in enumerate(
        ("100nF", "100nF", "100nF", "100nF", "2.2uF", "2.2uF", "100nF", "100nF", "220nF"), 301)},
    **dict.fromkeys(("TP301", "TP302", "TP303", "TP304"), "TestPoint"),
}
FOOTPRINTS = {
    "U301": "Package_SO:SOIC-14_3.9x8.7mm_P1.27mm", "U302": "Package_SO:SOIC-14_3.9x8.7mm_P1.27mm",
    "U303": "Package_SO:TSSOP-20_4.4x6.5mm_P0.65mm", "U304": "Package_SO:TSSOP-20_4.4x6.5mm_P0.65mm",
    "U305": "Package_TO_SOT_SMD:SOT-23-5", "U306": "Package_SO:SSOP-16_3.9x4.9mm_P0.635mm",
    "J301": "ISA1_Video:Assmann_A-HDF_15_A-KG_T",
    **{f"R{index}": "Resistor_SMD:R_0805_2012Metric" for index in range(301, 317)},
    **{f"C{index}": "Capacitor_SMD:C_0805_2012Metric" for index in range(301, 310)},
    **dict.fromkeys(("TP301", "TP302", "TP303", "TP304"), "TestPoint:TestPoint_Pad_D1.5mm"),
}
RED, GRN, BLU = "VGA_RED", "VGA_GREEN", "VGA_BLUE"


def expect(pins, ref, expected):
    for pin, signal in expected.items():
        require(pins.get((ref, pin), NC) == signal, f"{ref}.{pin} must connect to {signal}")


def port(pins):
    expect(pins, "J301", {1: RED, 2: GRN, 3: BLU, 4: NC, 5: G, 6: G, 7: G, 8: G, 9: NC,
                           10: G, 11: NC, 12: NC, 13: "VGA_HSYNC", 14: "VGA_VSYNC", 15: NC, 16: G})
    expect(pins, "U305", {1: P, 2: G, 3: P, 4: NC, 5: REF})
    expect(pins, "U306", {1: P, 2: P, 3: RED, 4: GRN, 5: BLU, 6: G, 7: G, 8: "VGA_ESD_BYP",
                           9: NC, 10: G, 11: G, 12: NC, 13: "VGA_VSYNC_N", 14: "VGA_VSYNC_DRIVE",
                           15: "VGA_HSYNC_N", 16: "VGA_HSYNC_DRIVE"})
    for ref, expected in {
        "R309": (RED, G), "R310": (GRN, G), "R311": (BLU, G), "R312": (REF, G),
        "R313": ("VGA_HSYNC_DRIVE", "VGA_HSYNC"), "R314": ("VGA_VSYNC_DRIVE", "VGA_VSYNC"),
        "R315": ("VGA_CIN_R", G), "R316": ("VGA_COUT_R", G),
        "C301": (P, G), "C302": (P, G), "C303": (REF, G), "C304": (REF, G),
        "C305": (P, "VGA_CIN_R"), "C306": (REF, "VGA_COUT_R"),
        "C307": (P, G), "C308": (P, G), "C309": ("VGA_ESD_BYP", G),
    }.items():
        expect(pins, ref, dict(enumerate(expected, 1)))
    for ref, expected in enumerate((REF, RED, GRN, BLU), 301):
        expect(pins, f"TP{ref}", {1: expected})

    here = {signal for (ref, _), signal in pins.items() if ref in VALUES}
    others = {signal for (ref, _), signal in pins.items() if ref not in VALUES}
    outside = {P, G, "VGA_HSYNC_N", "VGA_VSYNC_N", "VGA_VISIBLE", *(f"OUT{bit}" for bit in range(8))}
    require((here & others) - {NC} == outside, "unexpected DAC-to-CPU signal")


def color_mapping(pins):
    sources = {}
    for ref in ("U301", "U302"):
        expect(pins, ref, {7: G, 14: P})
        for x, y, q in ((1, 2, 3), (4, 5, 6), (9, 10, 8), (12, 13, 11)):
            expect(pins, ref, {y: "VGA_VISIBLE"})
            source = pins[ref, x]
            require(source in {f"OUT{bit}" for bit in range(8)}, f"wrong RGB source {source}")
            require(pins[ref, q] not in sources, "shorted RGB blanking outputs")
            sources[pins[ref, q]] = int(source[-1])

    switches = {}
    for ref in ("U303", "U304"):
        expect(pins, ref, {5: G, 6: G, 15: NC, 16: REF})
        for sel, sa, sb, drain in ((1, 2, 4, 3), (10, 9, 7, 8), (11, 12, 14, 13), (20, 19, 17, 18)):
            # TMUX1134 section 8.5. High selects A and low selects B.
            expect(pins, ref, {sa: REF, sb: G})
            require(pins[ref, sel] in sources, "unconnected RGB switch selector")
            require(pins[ref, drain] not in switches, "shorted RGB switch outputs")
            switches[pins[ref, drain]] = sources[pins[ref, sel]]

    colors = {RED: [], GRN: [], BLU: []}
    for index in range(301, 309):
        ref = f"R{index}"
        channel = pins[ref, 2]
        require(channel in colors and pins[ref, 1] in switches, f"{ref}: invalid DAC branch")
        colors[channel].append((int(VALUES[ref].removesuffix("R")), switches[pins[ref, 1]]))
    positions = [[bit for _, bit in sorted(colors[channel], reverse=True)] for channel in (RED, GRN, BLU)]
    for color in range(256):
        for visible in (0, 1):
            actual = tuple(sum(((color >> bit) & visible) << index for index, bit in enumerate(wires))
                           for wires in positions)
            expected = ((color >> 5) & 7, (color >> 2) & 7, color & 3) if visible else (0, 0, 0)
            require(actual == expected, f"wrong RGB332 routing for {color:#04x}, visible={visible}")


def check_footprint(contents):
    pads = [(int(pin), float(x), float(y), float(drill)) for pin, x, y, drill in re.findall(
        r'\(pad "(\d+)" thru_hole \w+ \(at ([-.\d]+) ([-.\d]+)\).*?\(drill ([.\d]+)\)', contents)]
    require(Counter(pin for pin, *_ in pads) == Counter((*range(1, 17), 16)), "incorrect DE-15 drill count")
    signal = {pin: (x, y, drill) for pin, x, y, drill in pads if pin != 16}
    for row_num, row in enumerate((range(1, 6), range(6, 11), range(11, 16))):
        require(all(y == row_num * 2.54 and drill == 1 for _, y, drill in (signal[p] for p in row)),
                "incorrect connector row pitch or signal drill")
        require(all(abs(signal[b][0] - signal[a][0] + 2.29) < .0001 for a, b in zip(row, list(row)[1:])),
                "connector signal row mirrored or shifted")
    require(signal[1][0] == signal[11][0] == 0 and signal[6][0] == 1.145, "wrong connector stagger")
    mounting = sorted((x, y, drill) for pin, x, y, drill in pads if pin == 16)
    require(all(y == 2.54 and drill == 3.4 for _, y, drill in mounting), "wrong connector boardlock holes")
    require(abs(mounting[1][0] - mounting[0][0] - 24.99) < .0001
            and abs(mounting[1][0] - signal[6][0] - 7.04) < .0001, "boardlock offset mismatch")
    require('(start -14.12 13.97) (end 5.5 13.97)' in contents, "missing PCB-edge datum")


def verify_output(root, footprint_path):
    parts = {part.get("ref"): (part.findtext("value"), part.findtext("footprint"))
             for part in root.findall("./components/comp") if part.get("ref") in VALUES}
    require(parts == {ref: (value, FOOTPRINTS[ref]) for ref, value in VALUES.items()},
            "wrong DAC component values or footprints")
    pins = read_pins(root)
    port(pins)
    color_mapping(pins)
    check_footprint(footprint_path.read_text(encoding="ascii"))
    for changes, check, error in (
        ({("U303", 2): G}, color_mapping, "U303.2"),
        ({("U301", 1): "OUT1", ("U301", 4): "OUT0"}, color_mapping, "wrong RGB332 routing"),
        ({("J301", 9): P}, port, "J301.9"),
    ):
        try:
            check(pins | changes)
        except ValueError as exc:
            require(error in str(exc), f"unexpected DAC failure: {exc}")
        else:
            raise ValueError(f"undetected DAC mutation: {changes}")
    print("PASS VGA connector drills, RGB332 mapping for 512 cases, protection and ground returns")
    print("PASS rejected reversed switch source, crossed RGB bits and power on the disabled DDC pin")
    return set(parts)
