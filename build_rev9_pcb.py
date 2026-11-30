"""Place the integrated Rev. 9 from its KiCad XML netlist, or import its routing."""

from argparse import ArgumentParser
from pathlib import Path
from math import hypot
from xml.etree.ElementTree import parse

import pcbnew as pcb


ROOT = Path(__file__).resolve().parent
BOARD = ROOT / "rev9_integrated.kicad_pcb"
ORIGIN = (40, 40)
SIZE = (130, 110)

# Coordinates refer to component body centers, relative to the lower-numbered
# corner of the PCB. The order keeps the timing-sensitive groups together.
PLACEMENT = {
    "U14": (25, 15, 90), "U15": (73, 15, 90),
    "U20": (25, 41, 90), "U21": (73, 41, 90),
    "U40": (99, 46, 0), "U41": (112, 56, 0), "U51": (87, 54, 0),
    "U46": (113, 69, 90), "U47": (114, 42, 0), "U49": (102, 69, 90),
    "U45": (97, 78, 90), "U48": (99, 89, 90),
    "U42": (112, 79, 90), "U43": (112, 93, 90), "U44": (110, 26, 90),
    "U54": (88, 91, 90),
    "U1": (9, 54, 90), "U2": (19, 54, 90), "U3": (29, 54, 90),
    "U58": (57, 55, 90), "U4": (8, 72, 90),
    "U5": (18, 67, 90), "U6": (28, 67, 90), "U7": (8, 80, 90),
    "U8": (18, 77, 90), "U9": (28, 77, 90), "U55": (30, 88, 90),
    "U57": (22, 87, 0), "U59": (21, 96, 0),
    "X56": (45, 29, 0), "R3": (51, 31, 0), "R4": (12, 96, 0), "R5": (47, 49, 0),
    "J1": (3.5, 91, 0), "J8": (46, 47, 90),
    "J2": (11, 5, 90), "J3": (38, 5, 90), "J4": (57, 5, 90),
    "J5": (34, 96, 90), "J6": (66, 96, 90), "J7": (83, 96, 90),
    "R1": (34, 90, 0), "R2": (45, 93, 0),
    "U10": (13, 27, 90), "U11": (31, 27, 90),
    "U12": (60, 27, 90), "U13": (76, 27, 90),
    "U16": (89, 27, 90), "U17": (100, 19, 90),
    "U35": (45, 86, 90), "U36": (49, 96, 90),
    "C60": (24, 91, 0), "C61": (24, 86, 0),
    "C63": (8, 97, 0), "C64": (108, 72, 0), "C65": (69, 78, 0),
    "C66": (58, 16, 0), "C67": (91, 65, 0),
}
PLACEMENT.update({
    f"U{22 + bit}": (41 + 13 * (bit % 4), 55 + 14 * (bit // 4), 0)
    for bit in range(8)
})
PLACEMENT.update({
    f"U{30 + index}": (36 + 13 * index, 82, 0)
    for index in range(5)
})


def vec(x, y):
    return pcb.VECTOR2I(pcb.FromMM(x), pcb.FromMM(y))


def point(x, y):
    return vec(x + ORIGIN[0], y + ORIGIN[1])


def outline(board):
    corners = [point(0, 0), point(SIZE[0], 0), point(*SIZE), point(0, SIZE[1])]
    for a, b in zip(corners, corners[1:] + corners[:1]):
        edge = pcb.PCB_SHAPE()
        edge.SetShape(pcb.SHAPE_T_SEGMENT)
        edge.SetStart(a)
        edge.SetEnd(b)
        edge.SetWidth(pcb.FromMM(0.05))
        edge.SetLayer(pcb.Edge_Cuts)
        board.Add(edge)
    return corners


def footprint_box(footprint):
    """Include the courtyard, but exclude reference strings."""
    box = footprint.GetBoundingBox(False, False)
    for item in footprint.GraphicalItems():
        if item.GetLayer() in (pcb.F_CrtYd, pcb.B_CrtYd):
            box.Merge(item.GetBoundingBox())
    return box


def place(footprint, x, y, angle, occupied, radius=15):
    offsets = sorted(
        ((dx * 0.5, dy * 0.5) for dx in range(-radius * 2, radius * 2 + 1)
         for dy in range(-radius * 2, radius * 2 + 1)),
        key=lambda delta: hypot(*delta),
    )
    local = [(x + dx, y + dy) for dx, dy in offsets]
    orientations = (angle, angle + 90)
    sizes = {}
    footprint.SetPosition(vec(0, 0))
    for orientation in orientations:
        footprint.SetOrientationDegrees(orientation)
        box = footprint_box(footprint)
        sizes[orientation] = (pcb.ToMM(box.GetWidth()) / 2 + 0.22,
                              pcb.ToMM(box.GetHeight()) / 2 + 0.22, box.Centre())

    def fit(positions, angles):
        for cx, cy in positions:
            for orientation in angles:
                hx, hy, base = sizes[orientation]
                left, top, right, bottom = cx - hx, cy - hy, cx + hx, cy + hy
                if left < 0.65 or top < 0.65 or right > SIZE[0] - 0.65 or bottom > SIZE[1] - 0.65:
                    continue
                if any(left < r and right > l and top < b and bottom > t for l, t, r, b in occupied):
                    continue
                footprint.SetOrientationDegrees(orientation)
                footprint.SetPosition(point(cx, cy) - base)
                occupied.append((left, top, right, bottom))
                return True
        return False

    if fit(local, (angle,)) or fit(local, orientations):
        return
    free_area = sorted(
        ((px, py) for px in range(2, SIZE[0] - 1) for py in range(2, SIZE[1] - 1)),
        key=lambda pos: hypot(pos[0] - x, pos[1] - y),
    )
    if not fit(free_area, orientations):
        raise ValueError(f"Sem espaço para {footprint.GetReference()} na placa")


def load_footprints(board, library_root, root):
    nets = {}
    pin_nets = {}
    for node in root.findall("./nets/net"):
        name = node.get("name")
        net = pcb.NETINFO_ITEM(board, name)
        board.Add(net)
        nets[name] = net
        for pin in node.findall("node"):
            pin_nets[pin.get("ref"), pin.get("pin")] = net

    parts = {}
    unmatched = set(pin_nets)
    for comp in root.findall("./components/comp"):
        ref = comp.get("ref")
        library, name = comp.findtext("footprint").split(":", 1)
        directory = library_root / f"{library}.pretty"
        if not (directory / f"{name}.kicad_mod").is_file():
            raise FileNotFoundError(directory / f"{name}.kicad_mod")
        footprint = pcb.FootprintLoad(str(directory), name)
        if footprint is None:
            raise ValueError(f"Falha ao carregar {ref}: {library}:{name}")
        footprint.SetFPID(pcb.LIB_ID(library, name))
        footprint.SetReference(ref)
        footprint.SetValue(comp.findtext("value"))
        footprint.Value().SetVisible(False)
        path = pcb.KIID_PATH()
        for element in (comp.find("sheetpath").get("tstamps") + comp.findtext("tstamps")).strip("/").split("/"):
            path.push_back(pcb.KIID(element))
        footprint.SetPath(path)
        board.Add(footprint)
        for pad in footprint.Pads():
            key = ref, pad.GetNumber()
            if key in pin_nets:
                pad.SetNet(pin_nets[key])
                unmatched.discard(key)
        parts[ref] = footprint
    if unmatched:
        raise ValueError(f"Pinos da netlist sem pad: {sorted(unmatched)}")
    return parts, nets


def place_parts(parts):
    occupied = []
    first = ("U14", "U15", "U20", "U21", "U40", "U41", "U51", "U46", "U47", "U49", "U58",
             "U42", "U43", *(f"U{i}" for i in range(22, 35)), "U45", "U48")
    order = dict.fromkeys((*first, *PLACEMENT))
    for ref in order:
        place(parts[ref], *PLACEMENT[ref], occupied)
    back = []
    for footprint in parts.values():
        for pad in footprint.Pads():
            if pad.GetAttribute() in (pcb.PAD_ATTRIB_PTH, pcb.PAD_ATTRIB_NPTH):
                box = pad.GetBoundingBox()
                back.append(tuple(pcb.ToMM(value) - origin for value, origin in zip(
                    (box.GetLeft(), box.GetTop(), box.GetRight(), box.GetBottom()), ORIGIN * 2)))
    for ref, footprint in parts.items():
        if ref in PLACEMENT:
            continue
        parent = parts["U58"] if ref == "C62" else parts.get(f"U{ref[1:]}", parts.get(f"X{ref[1:]}"))
        if not ref.startswith("C") or parent is None:
            raise ValueError(f"Componente sem posicionamento: {ref}")
        rail = next(pad.GetNetname() for pad in footprint.Pads() if pad.GetNumber() == "1")
        supply_pin = {"C58": "14", "C62": "11"}.get(ref)
        supply = next(pad for pad in parent.Pads() if pad.GetNetname() == rail
                      and (supply_pin is None or pad.GetNumber() == supply_pin))
        location = supply.GetPosition() - point(0, 0)
        center = footprint_box(parent).Centre()
        delta = supply.GetPosition() - center
        x, y = pcb.ToMM(location.x), pcb.ToMM(location.y)
        if abs(delta.x) > abs(delta.y):
            x += 2.0 if delta.x > 0 else -2.0
        else:
            y += 2.0 if delta.y > 0 else -2.0
        place(footprint, x, y, 0, occupied, radius=12)
        cap_power = next(pad for pad in footprint.Pads() if pad.GetNumber() == "1")
        gap = cap_power.GetPosition() - supply.GetPosition()
        if hypot(pcb.ToMM(gap.x), pcb.ToMM(gap.y)) > 4:
            occupied.pop()
            footprint.Flip(footprint.GetPosition(), pcb.FLIP_DIRECTION_LEFT_RIGHT)
            place(footprint, pcb.ToMM(location.x), pcb.ToMM(location.y), 0, back, radius=5)


def add_planes(board, nets, corners):
    for layer, name in ((pcb.In1_Cu, "GND"), (pcb.In2_Cu, "+5V")):
        zone = pcb.ZONE(board)
        zone.SetLayer(layer)
        zone.SetNet(nets[name])
        zone.SetLocalClearance(pcb.FromMM(0.25))
        zone.SetPadConnection(pcb.ZONE_CONNECTION_THERMAL)
        zone.SetThermalReliefGap(pcb.FromMM(0.26))
        zone.SetThermalReliefSpokeWidth(pcb.FromMM(0.3))
        polygon = zone.Outline()
        polygon.NewOutline()
        for vertex in corners:
            polygon.Append(vertex.x, vertex.y)
        board.Add(zone)


def export_dsn(board, path):
    if not pcb.ExportSpecctraDSN(board, str(path)):
        raise RuntimeError(f"Exportação DSN falhou: {path}")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--footprints", type=Path, help="Diretório que contém as bibliotecas .pretty")
    parser.add_argument("--dsn", type=Path, help="Exportar DSN para roteamento")
    parser.add_argument("--session", type=Path, help="Importar SES na PCB existente e preencher planos")
    args = parser.parse_args()
    if args.session:
        board = pcb.LoadBoard(str(BOARD))
        if not pcb.ImportSpecctraSES(board, str(args.session)):
            raise RuntimeError(f"Importação de roteamento falhou: {args.session}")
        pcb.ZONE_FILLER(board).Fill(board.Zones())
    else:
        if args.footprints is None:
            parser.error("--footprints é obrigatório para posicionar a placa")
        board = pcb.BOARD()
        board.SetCopperLayerCount(4)
        settings = board.GetDesignSettings()
        settings.m_MinClearance = pcb.FromMM(0.2)
        settings.m_TrackMinWidth = pcb.FromMM(0.2)
        settings.m_ViasMinSize = pcb.FromMM(0.6)
        settings.m_MinThroughDrill = pcb.FromMM(0.3)
        corners = outline(board)
        parts, nets = load_footprints(board, args.footprints, parse(ROOT / "rev9_integrated.net").getroot())
        place_parts(parts)
        add_planes(board, nets, corners)
    pcb.SaveBoard(str(BOARD), board)
    if args.dsn:
        export_dsn(board, args.dsn)


if __name__ == "__main__":
    main()
