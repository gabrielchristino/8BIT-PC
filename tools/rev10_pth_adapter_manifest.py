"""Audit assembly exceptions and export a pin map from real KiCad XML."""
import argparse
import csv
from collections import Counter
from pathlib import Path
import xml.etree.ElementTree as ET

FLASH = {"U14", "U15", "U20", "U21", "U212"}
CLOCK = {"U58", "X56", "R3", "C56", "C58", "C62"}
TVS = {f"D{i}" for i in range(301, 306)}
SMD = CLOCK | TVS
MARKER = "PASS PTH assembly manifest 63 ICs 212 board refs 129 panel refs 11 SMD 5 PLCC six negatives; physical qualification BLOCKED"


def read(path):
    root = ET.parse(path).getroot()
    parts = {c.get("ref"): (c.findtext("value"), c.findtext("footprint"))
             for c in root.findall("./components/comp")}
    assert len(parts) == len(root.findall("./components/comp"))
    pins = {}
    for net in root.findall("./nets/net"):
        for n in net.findall("node"):
            key = n.get("ref"), n.get("pin")
            assert key not in pins
            pins[key] = n.get("pinfunction"), net.get("name")
    return parts, pins


def audit(board, panel):
    p, n = board
    k, kn = panel
    assert len(p) == 212 and len(k) == 129
    assert sum(r.startswith("U") for r in p) == 63
    assert sum(r.startswith("U") and f.startswith("Package_DIP:") for r, (v, f) in p.items()) == 55
    assert {r for r, (v, f) in p.items() if "_SMD" in f or f.startswith("Package_SO:")} == SMD
    assert {r for r, (v, f) in p.items() if f == "Package_LCC:PLCC-32_THT-Socket"} == FLASH
    assert all(p[r][0] == "SST39SF020A-55-4I-NHE" for r in FLASH)
    assert p["U58"] == ("CDC328AD", "Package_SO:SOIC-16_3.9x9.9mm_P1.27mm")
    assert p["X56"][0] == "SG-8101CA 31.250000MHz TCHPB"
    assert all(p[r] == ("TPD1E05U06DYAR", "Diode_SMD:D_SOD-523") for r in TVS)
    assert all(p[f"Q{i}"] == ("TN0702N3-G", "Package_TO_SOT_THT:TO-92_Inline") for i in range(101, 109))
    assert all(k[f"D{i}"] == ("BAT85S", "Diode_THT:D_DO-35_SOD27_P7.62mm_Horizontal") for i in range(1, 65))
    assert all(k[f"SW{i}"][0] == "MX2A-L1NW" for i in range(1, 65))
    assert {r for r, (v, f) in k.items() if "_SMD" in f or f.startswith("Package_SO:")} == set()
    for r in FLASH | CLOCK | TVS:
        count = 32 if r in FLASH else 16 if r == "U58" else 4 if r == "X56" else 2
        assert {pin for ref, pin in n if ref == r} == {str(i) for i in range(1, count+1)}
    for r in TVS:
        assert n[r, "1"][0] == "IO" and n[r, "2"] == ("GND", "GND")
    assert n["X56", "2"] == ("GND", "GND") and n["X56", "4"] == ("VDD", "+3V3")
    for r in FLASH:
        assert n[r, "16"] == ("VSS", "GND") and n[r, "32"] == ("VDD", "+5V")
    assert n["U58", "11"] == n["U58", "14"] == ("VCC", "+5V")


def selftest(board, panel):
    p, n = board
    k, kn = panel
    for b, a in (((p|{"U58": (p["U58"][0], "Package_DIP:DIP-16_W7.62mm")}, n), panel),
                 ((p|{"D301": ("wrong", p["D301"][1])}, n), panel),
                 ((p, n|{("D301", "2"): ("GND", "+5V")}), panel),
                 ((p, n|{("U14", "32"): ("VDD", "GND")}), panel),
                 (board, (k|{"D1": ("BAT54", "Package_TO_SOT_SMD:SOT-23_Handsoldering")}, kn)),
                 ((p|{"Q101": ("AO3400A", "Package_TO_SOT_SMD:SOT-23_Handsoldering")}, n), panel)):
        try:
            audit(b, a)
        except AssertionError:
            pass
        else:
            raise AssertionError("negative accepted")


def export(board, output):
    p, n = board
    with output.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["group", "reference", "value", "footprint", "device_pin", "pin_function", "net"])
        for r in sorted(SMD | FLASH):
            group = "PLCC socket adapter" if r in FLASH else "compact clock module" if r in CLOCK else "local VGA protection"
            for ref, pin in sorted(n, key=lambda key: (key[0], int(key[1]))):
                if ref == r:
                    w.writerow([group, r, *p[r], pin, *n[ref, pin]])
    print("Board footprint libraries:", dict(sorted(Counter(f.split(":")[0] for v, f in p.values()).items())))
    print("Device pins only: no adapter header mapping or physical approval implied.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("board", type=Path)
    parser.add_argument("panel", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    board, panel = read(args.board), read(args.panel)
    audit(board, panel)
    selftest(board, panel)
    export(board, args.output)
    print(MARKER)


if __name__ == "__main__":
    main()
