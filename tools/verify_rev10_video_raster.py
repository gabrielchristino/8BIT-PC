"""Audit actual KiCad nets and evaluate the discrete VGA decoder state space."""

from verify_rev9_integrated import require


G = "GND"
P = "+5V"
SO14 = "Package_SO:SOIC-14_3.9x8.7mm_P1.27mm"
SO16 = "Package_SO:SOIC-16_3.9x9.9mm_P1.27mm"
SO20 = "Package_SO:SOIC-20W_7.5x12.8mm_P1.27mm"
QUAD_INPUT = ((1, 2, 3), (4, 5, 6), (9, 10, 8), (12, 13, 11))
GATES = {
    "CD74ACT20M96": (((1, 2, 4, 5, 6), (9, 10, 12, 13, 8)), lambda inputs: not all(inputs)),
    "SN74ACT04DR": (((1, 2), (3, 4), (5, 6), (9, 8), (11, 10), (13, 12)), lambda inputs: not inputs[0]),
    "SN74ACT00DR": (QUAD_INPUT, lambda inputs: not all(inputs)),
    "CD74ACT02M96": (((2, 3, 1), (5, 6, 4), (8, 9, 10), (11, 12, 13)), lambda inputs: not any(inputs)),
    "SN74ACT32DR": (QUAD_INPUT, any),
}
GATE_MODELS = ("CD74ACT20M96",) * 7 + ("SN74ACT04DR",) * 2 + ("SN74ACT00DR", "CD74ACT02M96", "SN74ACT32DR")
IC_MODELS = ("SN74ACT244DWR", "SN74ACT74DR", *("CD74ACT161M96",) * 5, *("SN74ACT74DR",) * 4, *GATE_MODELS)
EXPECTED = {
    **{f"U{index}": (model, {"SN74ACT244DWR": SO20, "CD74ACT161M96": SO16}.get(model, SO14))
       for index, model in enumerate(IC_MODELS, 201)},
    **{f"C{index}": ("100nF", "Capacitor_SMD:C_0805_2012Metric") for index in range(201, 224)},
    "C224": ("4.7uF", "Capacitor_SMD:C_1206_3216Metric"),
    **dict.fromkeys(("TP201", "TP202", "TP203"), ("TestPoint", "TestPoint:TestPoint_Pad_D1.5mm")),
}
NC = "<NC>"


def local_name(value):
    return value if value == NC else value.rsplit("/", 1)[-1]


def read_pins(root):
    pins = {}
    for net in root.findall("./nets/net"):
        name = local_name(net.get("name"))
        value = NC if name.startswith("unconnected-") else name
        for node in net.findall("node"):
            key = node.get("ref"), int(node.get("pin"))
            require(key not in pins, f"duplicated netlist terminal {key}")
            pins[key] = value
    return pins


def verify_wiring(pins):
    expected = {
        "H_CLK": {("U201", 18), ("U203", 2), ("U204", 2)},
        "V_CLK": {("U201", 16), ("U205", 2), ("U206", 2), ("U207", 2)},
        "SCAN_CLK_A": {("U201", 14), ("U208", 3), ("U208", 11), ("U209", 3), ("U209", 11)},
        "SCAN_CLK_B": {("U201", 12), ("U210", 3), ("U210", 11), ("U211", 3), ("U211", 11)},
        "RELEASE_CLK": {("U201", 9), ("U202", 3), ("U202", 11)},
        "RST_A_N": {("U201", 7), ("U203", 1), ("U205", 1), ("U206", 1), ("U208", 4)},
        "RST_B_N": {("U201", 5), ("U204", 1), ("U207", 1), ("U208", 10), ("U209", 1)},
        "RST_C_N": {("U201", 3), ("U209", 13), ("U210", 1), ("U210", 13), ("U211", 1), ("U211", 10)},
        "H_LOAD_N": {("U208", 5), ("U203", 9), ("U204", 9)},
        "LINE_ENABLE": {("U208", 6), ("U205", 7), ("U206", 7), ("U207", 7)},
        "V_LOAD_N": {("U208", 9), ("U205", 9), ("U206", 9), ("U207", 9)},
        "H_UPPER_ENABLE": {("U209", 5), ("U204", 10)},
        "V_MIDDLE_ENABLE": {("U209", 9), ("U206", 10)},
        "V_UPPER_ENABLE": {("U210", 5), ("U207", 10)},
        "LOCAL_POR_N": {("U202", 9), ("U201", 13), ("U201", 15), ("U201", 17)},
        "POR_STAGE1_N": {("U202", 5), ("U202", 12)},
    }
    for signal, want in expected.items():
        require({key for key, value in pins.items() if value == signal} == want, f"{signal} branch mismatch")
    source_taps = {
        "FRAME_CLK": {("U201", 2), ("U201", 4)}, "PH3": {("U201", 6), ("U201", 8)},
        "PH1": {("U201", 11)}, "POR_N": {("U202", 1), ("U202", 13)},
        "VGA_HSYNC_N": {("U210", 8), ("TP201", 1)},
        "VGA_VSYNC_N": {("U211", 6), ("TP202", 1)},
        "VGA_VISIBLE": {("U211", 8), ("TP203", 1)},
    }
    for signal, want in source_taps.items():
        require({key for key, value in pins.items() if value == signal and key[0] in EXPECTED} == want,
                f"{signal} video taps mismatch")

    video_nets = {signal for (ref, _), signal in pins.items() if ref in EXPECTED}
    other_nets = {signal for (ref, _), signal in pins.items() if ref not in EXPECTED}
    external = (video_nets & other_nets) - {NC}
    require(external == {"FRAME_CLK", "PH3", "PH1", "POR_N", G, P,
                         "VGA_HSYNC_N", "VGA_VSYNC_N", "VGA_VISIBLE"}, "unexpected raster interface")

    for ref in ("U202", "U208", "U209", "U210", "U211"):
        require(pins[ref, 7] == G and pins[ref, 14] == P, f"{ref} power mismatch")
    gate_contacts = {
        "U201": {1: G, 10: G, 19: G, 20: P},
        "U202": {2: P, 4: P, 10: P, 6: NC, 8: NC},
        "U208": {1: P, 2: "H_LAST_N", 12: "V_FRAME_LOAD_N", 13: P, 8: NC},
        "U209": {2: "H_RCO", 4: P, 6: NC, 8: NC, 10: P, 12: "V_RCO"},
        "U210": {2: "V_UPPER_CARRY", 4: P, 6: NC, 9: NC, 10: P, 12: "HSYNC"},
        "U211": {2: "VSYNC", 4: P, 5: NC, 9: NC, 12: "BLANK", 13: P},
    }
    for ref, pairs in gate_contacts.items():
        for pin, signal in pairs.items():
            require(pins.get((ref, pin)) == signal, f"{ref}.{pin} must connect to {signal}")
    for idx in range(201, 225):
        ref = f"C{idx}"
        require((pins[ref, 1], pins[ref, 2]) == (P, G), f"{ref} decoupling mismatch")
    for idx in range(203, 208):
        ref = f"U{idx}"
        require(all(pins[ref, pin] == G for pin in (3, 4, 5, 6, 8)) and pins[ref, 16] == P,
                f"{ref} count preset or power mismatch")
    for idx in range(212, 224):
        ref = f"U{idx}"
        require(pins[ref, 7] == G and pins[ref, 14] == P, f"{ref} gate power mismatch")
    for idx, (enp, ent, carry) in enumerate(((P, P, "H_RCO"), (P, "H_UPPER_ENABLE", NC),
                                             ("LINE_ENABLE", P, "V_RCO"),
                                             ("LINE_ENABLE", "V_MIDDLE_ENABLE", NC),
                                             ("LINE_ENABLE", "V_UPPER_ENABLE", NC)), 203):
        actual = tuple(pins[f"U{idx}", pin] for pin in (7, 10, 15))
        require(actual == (enp, ent, carry), f"U{idx} enable or carry mismatch")


def decoder(pins):
    rows = []
    for idx, model in enumerate(GATE_MODELS, 212):
        ref = f"U{idx}"
        sections, operation = GATES[model]
        for *inputs, output in sections:
            inputs = tuple(pins[ref, pin] for pin in inputs)
            sink = pins[ref, output]
            if sink == NC:
                require(all(net == G for net in inputs), f"{ref} unused gate inputs must be grounded")
            else:
                rows.append((sink, inputs, operation))
        if model == "CD74ACT20M96":
            require(all(pins.get((ref, pin), NC) == NC for pin in (3, 11)), f"{ref} attached reserved pin")

    # Drive actual counter output pins. NC is permitted only on V0, V10 and V11.
    count_outputs = []
    for idx, axis, base in ((203, "H", 0), (204, "H", 4), (205, "V", 0), (206, "V", 4), (207, "V", 8)):
        for bit, pin in enumerate((14, 13, 12, 11), base):
            net = pins[f"U{idx}", pin]
            if axis == "V" and bit in (0, 10, 11):
                require(net == NC, f"U{idx}.{pin} is an unused counter output")
            else:
                require(net != NC, f"U{idx}.{pin} must drive the raster")
                count_outputs.append((net, axis, bit))

    available = {P, G, "H_RCO", "V_RCO", *(net for net, _, _ in count_outputs)}
    require(len(available) == 21, "duplicate counter/Q inputs")
    ordered = []
    while rows:
        ready = [row for row in rows if set(row[1]) <= available]
        require(ready, "unresolved combinational circuit")
        for row in ready:
            require(row[0] not in available, f"duplicate raster drive for {row[0]}")
            available.add(row[0])
            rows.remove(row)
            ordered.append(row)

    outputs = tuple(pins[ref, pin] for ref, pin in (("U210", 12), ("U211", 2), ("U211", 12),
                                                    ("U208", 2), ("U208", 12), ("U210", 2)))
    require(set(outputs) <= available, "undriven raster control")

    # Use the expected intervals as an independent reference for the actual gate outputs.
    for y in range(525):
        vertical = {net: (y >> bit) & 1 for net, axis, bit in count_outputs if axis == "V"}
        for x in range(199):
            state = {**vertical, P: 1, G: 0, "H_RCO": x % 16 == 15, "V_RCO": y % 16 == 15}
            state.update({net: (x >> bit) & 1 for net, axis, bit in count_outputs if axis == "H"})
            for sink, inputs, operation in ordered:
                state[sink] = operation(tuple(state[net] for net in inputs))
            got = tuple(map(state.__getitem__, outputs))
            want = (163 <= x < 187, 490 <= y < 492, x >= 159 or y >= 480, x != 198,
                    (x, y) != (198, 524), y % 256 == 255)
            require(got == want, f"raster logic mismatch at {x},{y}: {got} != {want}")


def verify_video(root):
    components = {part.get("ref"): (part.findtext("value"), part.findtext("footprint"))
                  for part in root.findall("./components/comp") if part.get("ref") in EXPECTED}
    require(components == EXPECTED, "wrong raster component inventory or footprint")
    pins = read_pins(root)
    verify_wiring(pins)
    decoder(pins)
    for changes, check, error in (
        ({("U202", 1): "RUN_N"}, verify_wiring, "POR_N video taps mismatch"),
        ({("U208", 11): "PH1"}, verify_wiring, "SCAN_CLK_A branch mismatch"),
        ({("U212", 1): G}, decoder, "raster logic mismatch"),
    ):
        try:
            check(pins | changes)
        except ValueError as exc:
            require(error in str(exc), f"unexpected raster failure: {exc}")
        else:
            raise ValueError(f"undetected raster mutation: {changes}")
    print("PASS VGA KiCad wiring, 8 buffered branches, 104475 reachable raster states")
    print("PASS rejected RUN reset, wrong sample phase and missing line-end bit")
    return set(components)
