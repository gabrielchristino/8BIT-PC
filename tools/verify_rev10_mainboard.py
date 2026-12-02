"""Audit the Rev10 CPU/keyboard schematic against the exported Rev9 reference."""

import argparse
from pathlib import Path
from xml.etree.ElementTree import parse

from verify_rev9_integrated import read, require
from verify_rev10_keyboard_interface import verify as verify_keyboard
from verify_rev10_video_raster import verify_video
from verify_rev10_video_output import verify_output


REMOVED = {"U35", "U36", "C35", "C36", "J5", "R1", "R2"}
CHANGED = {
    ("U4", 5): "OP6", ("U9", 8): "KSEL_CLK", ("U9", 10): "RUN_N",
    ("U9", 11): "CLK_CAPTURE", ("U9", 12): "KSEL_D_N", ("U9", 13): "+5V",
    ("U14", 20): "OP6", ("U14", 21): "OP7",
    **{(f"U{22 + bit}", pin): f"IN{bit}" for bit in range(2, 8) for pin in (1, 12)},
}
NEW_PINS = {
    ("U107", 1): "OP6", ("U107", 2): "OP7", ("U107", 3): "GND",
    ("U107", 4): "REQ_BLOCK", ("U107", 5): "GND", ("U107", 6): "PH3",
    ("U107", 8): "GND", ("U107", 14): "KSEL_D_N", ("U107", 16): "+5V",
    ("C108", 1): "+5V", ("C108", 2): "GND",
}


def compare_cpu(baseline, candidate, peripheral_references):
    base_parts, base_pins, _ = baseline
    parts, pins, drivers = candidate
    require(set(base_parts) - set(parts) == REMOVED, "unexpected removal from the Rev9 reference")
    require(set(parts) - set(base_parts) == peripheral_references | {"U107", "C108"},
            "unexpected added component")
    require(parts["U107"] == "CD74ACT138M96" and parts["C108"] == "100nF",
            "KSEL decoder or decoupling mismatch")
    for ref, value in base_parts.items():
        if ref not in REMOVED:
            require(parts.get(ref) == value, f"changed Rev9 component {ref}")
    for key, want in base_pins.items():
        if key[0] in REMOVED or key in CHANGED:
            continue
        got = pins.get(key, "")
        require(got == want or (got.startswith("unconnected-") and want.startswith("unconnected-")),
                f"unexpected Rev9 pin change {key[0]}.{key[1]}: {want} -> {got}")
    for (ref, pin), signal in (CHANGED | NEW_PINS).items():
        require(pins.get((ref, pin)) == signal, f"{ref}.{pin} must connect to {signal}")
    for signal, output in (("KSEL_CLK", ("U9", 8)), ("KSEL_D_N", ("U107", 14)),
                           ("OP6", ("U14", 20)), ("OP7", ("U14", 21))):
        require(drivers.get(signal) == {output}, f"wrong drivers of {signal}")
    require({key for key, signal in pins.items() if signal == "OP6"} ==
            {("U14", 20), ("U4", 5), ("U107", 1)}, "wrong OP6 load")
    require({key for key, signal in pins.items() if signal == "OP7"} ==
            {("U14", 21), ("U107", 2)}, "wrong OP7 load")

    output_pins = (2, 5, 6, 9, 12, 15, 16, 19)
    for bit, output in enumerate(output_pins):
        inputs = {key for key, value in pins.items() if value == f"IN{bit}"}
        require(inputs == {("U103", output), (f"U{22 + bit}", 1), (f"U{22 + bit}", 12)},
                f"wrong IN{bit} source or mux input")
    for bit in range(8):
        dq = {key for key, value in pins.items() if value == f"DQ{bit}"}
        require(dq == {key for key, value in base_pins.items() if value == f"DQ{bit}"},
                f"unexpected new load on DQ{bit}")


def validate_decode(pins):
    def decode(ref, signals):
        address = sum(signals[pins[ref, pin]] << bit for bit, pin in enumerate((1, 2, 3)))
        allowed = signals[pins[ref, 6]] and not (signals[pins[ref, 4]] or signals[pins[ref, 5]])
        return address if allowed else None

    for word in range(256):
        signals = {f"OP{bit}": (word >> bit) & 1 for bit in range(8)}
        signals.update({"GND": 0, "+5V": 1})
        for phase in (0, 1):
            for blocked in (0, 1):
                signals.update(PH3=phase, REQ_BLOCK=blocked)
                legacy, keyboard = decode("U4", signals), decode("U107", signals)
                valid = phase and not blocked
                expected_destination = (word >> 2) & 7 if valid and not word & 0x40 else None
                expected_ksel = bool(valid and word >> 6 == 1)
                require(legacy == expected_destination and (keyboard == 1) == expected_ksel,
                        f"decode mismatch for word {word:#04x}, phase {phase}, block {blocked}")


def negative_tests(baseline, candidate, peripheral_references):
    parts, pins, drivers = candidate
    for key, bad, error in ((("U4", 5), "GND", "U4.5"),
                            (("U9", 11), "CLK_SRAM", "U9.11"),
                            (("U29", 12), "GND", "U29.12")):
        altered = pins | {key: bad}
        try:
            compare_cpu(baseline, (parts, altered, drivers), peripheral_references)
        except ValueError as exc:
            require(error in str(exc), f"unexpected error in mutation {key}: {exc}")
        else:
            raise ValueError(f"undetected wiring mutation {key}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rev9", type=Path)
    parser.add_argument("rev10", type=Path)
    parser.add_argument("--video-footprint", type=Path,
                        default=Path(__file__).resolve().parents[1] / "hardware/rev10_mainboard"
                        / "ISA1_Video.pretty/Assmann_A-HDF_15_A-KG_T.kicad_mod")
    args = parser.parse_args()
    baseline, candidate = read(args.rev9), read(args.rev10)
    root = parse(args.rev10).getroot()
    peripheral_parts = verify_keyboard(root, integrated=True) | verify_video(root)
    peripheral_parts |= verify_output(root, args.video_footprint)
    compare_cpu(baseline, candidate, peripheral_parts)
    validate_decode(candidate[1])
    negative_tests(baseline, candidate, peripheral_parts)
    print(f"PASS {len(candidate[0])} physical references, preserved Rev9 CPU wiring, 8 IN channels, "
          "1024 tagged decoder cases, no added DQ loads")
    print("PASS rejected lost destination inhibit, wrong KSEL clock source and grounded IN7")
