"""Rev10: inventário verificável da netlist Rev9; não homologa componentes."""
import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET

def main():
    root = ET.parse(sys.argv[1]).getroot()
    out = Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    parts = defaultdict(list)
    pins = {}
    for comp in root.findall("./components/comp"):
        ref = comp.attrib["ref"]
        parts[(comp.findtext("value", ""), comp.findtext("footprint", ""))].append(ref)
    for net in root.findall("./nets/net"):
        for node in net.findall("node"):
            key = (node.attrib["ref"], node.attrib["pin"])
            if key in pins:
                raise ValueError(f"Duplicate pin: {key}")
            pins[key] = net.attrib["name"]
    with (out / "bom-grouped.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["value", "footprint", "quantity", "references"])
        for (value, footprint), refs in sorted(parts.items()):
            w.writerow([value, footprint, len(refs), " ".join(sorted(refs))])
    with (out / "memory-io-pins.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["reference", "pin", "net"])
        for (ref, pin), net in sorted(pins.items()):
            if ref in {"U14","U15","U20","U21","U40","U35","U36","J5","J6","J7"}:
                w.writerow([ref,pin,net])
    print(f"Inventário: {sum(map(len,parts.values()))} componentes, {len(pins)} pinos em redes.")
    print("Inventário não implica aprovação de pinagem, encapsulamento ou temporização.")

if __name__ == "__main__":
    main()
