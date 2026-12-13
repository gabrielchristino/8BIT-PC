"""Audit the exported KiCad panel against the electrical contract."""

import argparse
from copy import deepcopy
from pathlib import Path
import re
import xml.etree.ElementTree as ET

from simulation.keyboard.mechanical_layout import load_layout


def audit_export(root, footprints, axial=False):
    anode, cathode = (2, 1) if axial else (1, 3)
    keys = load_layout()
    components = {comp.get("ref"): comp for comp in root.findall("./components/comp")}
    expected = {"J1"}
    expected.update(f"SW{key.scan + 1}" for key in keys)
    expected.update(f"D{key.scan + 1}" for key in keys)
    if set(components) != expected or len(root.findall("./components/comp")) != len(expected):
        raise ValueError("component inventory mismatch")

    nets = {}
    terminal_nets = {}
    for net in root.findall("./nets/net"):
        name = net.attrib["name"].lstrip("/")
        if name in nets:
            raise ValueError(f"duplicate net {name}")
        nodes = set()
        for node in net.findall("./node"):
            terminal = node.attrib["ref"], int(node.attrib["pin"])
            if terminal in terminal_nets:
                raise ValueError(f"terminal assigned twice: {terminal}")
            terminal_nets[terminal] = name
            nodes.add(terminal)
        nets[name] = nodes

    expected_nets = {f"ROW{row}": {("J1", 1 + row)} for row in range(8)}
    expected_nets.update({f"COL{col}": {("J1", 11 + col)} for col in range(8)})
    expected_nets["PANEL_GND"] = {("J1", pin) for pin in (9, 10, 19, 20)}
    expected_parts = {"J1": ("61202021621", "Connector_IDC:IDC-Header_2x10_P2.54mm_Vertical", 20)}
    for key in keys:
        index = key.scan + 1
        switch, diode = f"SW{index}", f"D{index}"
        expected_nets[f"COL{key.matrix_col}"].add((switch, 1))
        expected_nets[f"ROW{key.matrix_row}"].add((diode, cathode))
        expected_nets[f"K{key.scan:02d}_SW"] = {(switch, 2), (diode, anode)}
        if not axial:
            nc_net = terminal_nets.get((diode, 2), "")
            if not nc_net.startswith("unconnected-") or nets.get(nc_net) != {(diode, 2)}:
                raise ValueError(f"{diode} pin 2 is not isolated")
            expected_nets[nc_net] = {(diode, 2)}
        body = key.width_quarter_u / 4
        expected_parts[switch] = ("MX2A-L1NW", f"Button_Switch_Keyboard:SW_Cherry_MX_{body:.2f}u_PCB", 2)
        expected_parts[diode] = (("BAT85S", "Diode_THT:D_DO-35_SOD27_P7.62mm_Horizontal", 2)
                                 if axial else ("BAT54", "Package_TO_SOT_SMD:SOT-23_Handsoldering", 3))
    for name, terminal_set in expected_nets.items():
        if nets.get(name) != terminal_set:
            raise ValueError(f"{name} connectivity mismatch")
    if set(nets) != set(expected_nets):
        raise ValueError("unexpected panel nets")

    checked_footprints = set()
    for reference, (part, footprint, pad_count) in expected_parts.items():
        symbol = components[reference]
        if symbol.findtext("value") != part or symbol.findtext("footprint") != footprint:
            raise ValueError(f"{reference} part or footprint mismatch")
        if footprint in checked_footprints:
            continue
        library, name = footprint.split(":")
        text = (footprints / f"{library}.pretty" / f"{name}.kicad_mod").read_text(encoding="utf-8")
        pads = re.findall(r'^\s*\(pad "(\d+)"\s', text, flags=re.MULTILINE)
        if sorted(map(int, pads)) != list(range(1, pad_count + 1)):
            raise ValueError(f"{footprint} numbered pads mismatch")
        checked_footprints.add(footprint)
    return len(checked_footprints)


def negative_tests(root, footprints, axial=False):
    anode_pin, cathode_pin = (2, 1) if axial else (1, 3)
    def verify_rejection(changed, expected_error):
        try:
            audit_export(changed, footprints, axial)
        except ValueError as exc:
            if expected_error in str(exc):
                return
            raise
        raise ValueError(f"mutated panel unexpectedly passed: {expected_error}")

    swapped_diode = deepcopy(root)
    anode = swapped_diode.find(f'./nets/net/node[@ref="D1"][@pin="{anode_pin}"]')
    cathode = swapped_diode.find(f'./nets/net/node[@ref="D1"][@pin="{cathode_pin}"]')
    anode.set("pin", str(cathode_pin))
    cathode.set("pin", str(anode_pin))
    verify_rejection(swapped_diode, "ROW0 connectivity mismatch")

    swapped_connector = deepcopy(root)
    first = swapped_connector.find('./nets/net/node[@ref="J1"][@pin="1"]')
    second = swapped_connector.find('./nets/net/node[@ref="J1"][@pin="11"]')
    first.set("pin", "11")
    second.set("pin", "1")
    verify_rejection(swapped_connector, "ROW0 connectivity mismatch")

    if axial:
        extra_pad = deepcopy(root)
        ET.SubElement(extra_pad.find('./nets/net[@name="/ROW0"]'), 'node', ref='D1', pin='3')
        verify_rejection(extra_pad, 'ROW0 connectivity mismatch')
        wrong_part = deepcopy(root)
        wrong_part.find('./components/comp[@ref="D1"]/value').text = 'BAT54'
        verify_rejection(wrong_part, 'D1 part or footprint mismatch')
        return

    bridged_nc = deepcopy(root)
    nc = bridged_nc.find('./nets/net[@name="unconnected-(D1-NC-Pad2)"]')
    bridged_nc.find("./nets").remove(nc)
    bridged_nc.find('./nets/net[@name="/ROW0"]').append(nc.find("node"))
    verify_rejection(bridged_nc, "D1 pin 2 is not isolated")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("netlist", type=Path)
    parser.add_argument("footprints", type=Path)
    parser.add_argument("--axial", action="store_true")
    args = parser.parse_args()
    root = ET.parse(args.netlist).getroot()
    footprint_count = audit_export(root, args.footprints, args.axial)
    negative_tests(root, args.footprints, args.axial)
    if args.axial:
        print('PASS axial BAT85S panel 64 paths 20 connector pins four negatives; physical qualification BLOCKED')
        raise SystemExit(0)
    print(f"PASS 64 COL-switch-anode-cathode-ROW paths, 64 isolated NC pads, 20 connector pins, "
          f"{footprint_count} referenced footprints")
    print("PASS rejected reversed diode, crossed connector and bridged NC")
