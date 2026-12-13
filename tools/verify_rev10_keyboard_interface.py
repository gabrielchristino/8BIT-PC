"""Audit the exported active keyboard sheet against independent pin maps."""

import argparse
from copy import deepcopy
from pathlib import Path
import xml.etree.ElementTree as ET


def verify(root, integrated=False, to92=False):
    gate_pin, source_pin = (2, 1) if to92 else (1, 2)
    expected = {
        "RUN_N": {("U101", 1), ("U106", 1)},
        "KSEL_CLK": {("U101", 11)},
        "PH1": {("U102", 11)},
        "FRAME_CLK": {("U103", 11)},
        "PH3": {("U106", 3)},
        "KBD_INPUT_RUN_N": {("U106", 5), ("U102", 1), ("U103", 1)},
        "+5V": {("U101", 20), ("U102", 20), ("U103", 20), ("U104", 14), ("U105", 14),
                *(("U106", pin) for pin in (2, 4, 10, 14))},
        "GND": {("U101", 10), ("U102", 10), ("U103", 10), ("U104", 7), ("U105", 7),
                *(("U105", pin) for pin in (5, 9, 11, 13)),
                *(("U106", pin) for pin in (7, 11, 12, 13)),
                *(("J101", pin) for pin in (9, 10, 19, 20))},
    }
    input_pins = (3, 4, 7, 8, 13, 14, 17, 18)
    output_pins = (2, 5, 6, 9, 12, 15, 16, 19)
    inverters = [(f"U{104 + col // 6}", p, q)
                 for col, (p, q) in enumerate(((1, 2), (3, 4), (5, 6), (9, 8),
                                                (11, 10), (13, 12), (1, 2), (3, 4)))]
    values = {"J101": "61202021621", "U106": "SN74ACT74D",
              **dict.fromkeys(("U101", "U102", "U103"), "CD74ACT273M96"),
              **dict.fromkeys(("U104", "U105"), "SN74HCT14DR")}
    for bit, (d, q, inverter) in enumerate(zip(input_pins, output_pins, inverters)):
        inv_ref, input_pin, output_pin = inverter
        fet, gate, pulldown, pullup = (f"Q{101 + bit}", f"R{101 + bit}",
                                      f"R{111 + bit}", f"R{121 + bit}")
        expected[f"IMM{bit}"] = {("U101", d)}
        expected[f"KSEL_Q{bit}"] = {("U101", q), (gate, 1)}
        expected[f"ROW_GATE{bit}"] = {(gate, 2), (pulldown, 1), (fet, gate_pin)}
        expected[f"ROW{bit}"] = {(fet, 3), ("J101", bit + 1)}
        expected[f"COL{bit}"] = {(pullup, 2), (inv_ref, input_pin), ("J101", bit + 11)}
        expected[f"KEY_RAW{bit}"] = {(inv_ref, output_pin), ("U102", d)}
        expected[f"KEY_STAGE1{bit}"] = {("U102", q), ("U103", d)}
        expected[f"IN{bit}"] = {("U103", q)}
        expected["GND"].update(((pulldown, 2), (fet, source_pin)))
        expected["+5V"].add((pullup, 1))
        values.update({fet: "TN0702N3-G" if to92 else "AO3400A", gate: "330R", pulldown: "100k", pullup: "6.8k"})
    for index in range(7):
        ref = f"C{101 + index}"
        values[ref] = "100nF" if index < 6 else "4.7uF"
        expected["+5V"].add((ref, 1))
        expected["GND"].add((ref, 2))

    components = root.findall("./components/comp")
    if integrated:
        components = [part for part in components if part.get("ref") in values]
    if len(components) != len(values) or {c.get("ref"): c.findtext("value") for c in components} != values:
        raise ValueError("active component inventory or value mismatch")
    if any(not part.findtext("footprint") for part in components):
        raise ValueError("active component has no footprint")

    if to92:
        for part in components:
            if part.get("ref") in {f"Q{101+i}" for i in range(8)}:
                if part.findtext("footprint") != "Package_TO_SOT_THT:TO-92_Inline":
                    raise ValueError("TO92 footprint mismatch")

    nc_expected = {*(("U105", pin) for pin in (6, 8, 10, 12)),
                   *(("U106", pin) for pin in (6, 8, 9))}
    nc_seen = set()
    actual = {}
    for net in root.findall("./nets/net"):
        name = net.attrib["name"].rsplit("/", 1)[-1]
        nodes = {(node.attrib["ref"], int(node.attrib["pin"])) for node in net.findall("node")
                 if not integrated or node.attrib["ref"] in values}
        if integrated and not nodes:
            continue
        if name.startswith("unconnected-"):
            if len(nodes) != 1:
                raise ValueError("ambiguous no-connect net")
            nc_seen.update(nodes)
        elif name in actual:
            raise ValueError(f"ambiguous hierarchical net {name}")
        else:
            actual[name] = nodes
    if nc_seen != nc_expected:
        raise ValueError("wrong isolated outputs")
    for name, expected_pins in expected.items():
        if actual.get(name) != expected_pins:
            raise ValueError(f"{name} wiring mismatch")
    if actual.keys() != expected.keys():
        raise ValueError("unexpected active nets")
    return set(values)


def negative_tests(root, to92=False):
    source_pin = "1" if to92 else "2"
    for first, second, error in (
        (("U102", "11"), ("U103", "11"), "PH1 wiring mismatch"),
        (("Q101", source_pin), ("Q101", "3"), "GND wiring mismatch"),
        (("U106", "3"), ("U106", "1"), "RUN_N wiring mismatch"),
    ):
        altered = deepcopy(root)
        a = altered.find(f'./nets/net/node[@ref="{first[0]}"][@pin="{first[1]}"]')
        b = altered.find(f'./nets/net/node[@ref="{second[0]}"][@pin="{second[1]}"]')
        a.set("ref", second[0])
        a.set("pin", second[1])
        b.set("ref", first[0])
        b.set("pin", first[1])
        try:
            verify(altered, to92=to92)
        except ValueError as exc:
            if error not in str(exc):
                raise
        else:
            raise ValueError(f"undetected mutation: {error}")

    if to92:
        for tag, value, error in (("footprint", "Package_TO_SOT_SMD:SOT-23_Handsoldering", "TO92 footprint mismatch"),
                                  ("value", "AO3400A", "active component inventory or value mismatch")):
            altered = deepcopy(root)
            altered.find(f'./components/comp[@ref="Q101"]/{tag}').text = value
            try:
                verify(altered, to92=True)
            except ValueError as exc:
                if error not in str(exc):
                    raise
            else:
                raise ValueError(f"undetected mutation: {error}")
        altered = deepcopy(root)
        a = altered.find('./nets/net/node[@ref="Q101"][@pin="1"]')
        b = altered.find('./nets/net/node[@ref="Q101"][@pin="2"]')
        a.set("pin", "2")
        b.set("pin", "1")
        try:
            verify(altered, to92=True)
        except ValueError as exc:
            if "GND wiring mismatch" not in str(exc):
                raise
        else:
            raise ValueError("undetected gate-source swap")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("netlist", type=Path)
    parser.add_argument("--to92", action="store_true")
    args = parser.parse_args()
    root = ET.parse(args.netlist).getroot()
    verify(root, to92=args.to92)
    negative_tests(root, to92=args.to92)
    if args.to92:
        print("PASS TN0702 TO92 interface eight row drivers exact pin contract six negatives; physical qualification BLOCKED")
        raise SystemExit(0)
    print("PASS 46 physical references, 8 gate and column paths, PH1/FRAME stages and PH3 reset release")
    print("PASS rejected swapped sample clocks, reversed MOSFET and swapped reset wiring")
