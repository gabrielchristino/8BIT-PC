"""Triagem de cortes sobre os manifestos #377. Executar sem -O, com Python 3."""
import csv
import json
from itertools import product
from pathlib import Path

DOC = Path(__file__).resolve().parents[1]
if not __debug__:
    raise RuntimeError("Ative as asserções para executar os controles")


def read(name):
    with (DOC / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


blocks = {r["ref"]: r["value"] for r in read("proto64/blocks.csv")}
pins = {(r["ref"], int(r["pin"])): r["net"] for r in read("proto64/terminals.csv")}
ics = {ref for ref in blocks if ref.startswith("U")}
assert (len(ics), len(blocks), len(pins)) == (64, 206, 1418)


def endpoints(net, mapping=pins):
    return {pin for pin, value in mapping.items() if value == net}


def screen_supply(mapping):
    removed = {"U57", "C61", "C67"}
    assert endpoints("+3V3", mapping) == {("U57", 3), ("C61", 1), ("C67", 1)}
    assert {p: v for p, v in mapping.items() if p[0] in removed} == {
        ("U57", 1): "+5V", ("U57", 2): "GND", ("U57", 3): "+3V3",
        ("C61", 1): "+3V3", ("C61", 2): "GND", ("C67", 1): "+3V3", ("C67", 2): "GND"}
    keep = {p: v for p, v in mapping.items() if p[0] not in removed}
    assert "+3V3" not in keep.values()
    assert set(mapping.values()) - set(keep.values()) == {"+3V3"}
    assert (len(ics - removed), len(blocks.keys() - removed), len(keep)) == (63, 203, 1411)
    assert keep["C60", 1] == keep["U59", 2] == "+5V"


screen_supply(pins)
for i in range(8):
    q, a, b = f"Q{101+i}", f"R{101+i}", f"R{111+i}"
    assert blocks[q] == "TN0702N3-G" and (blocks[a], blocks[b]) == ("330R", "100k")
    assert pins[q, 2] == pins[a, 2] == pins[b, 1]
    assert pins[q, 3] == pins["J101", 1+i]
    assert endpoints(pins[a, 1]) == {(a, 1), ("U101", (2, 5, 6, 9, 12, 15, 16, 19)[i])}
    assert pins["J101", 11+i] == pins[f"R{121+i}", 2]
assert pins["U105", 12] == "VGA_HSYNC_N" and pins["U105", 8] == "ATX_PG_BAD"
layout = list("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789") + [
    "Espaço", "Enter", "Backspace", "Shift", "Fn", "Esc", "Tab", "Ctrl", "←", "↑", "↓", "→"]
assert len(layout) == len(set(layout)) == 48
checks = 0
for rows in (8, 6, 5, 4):
    for key, mask in product(range(rows*8), range(256)):
        row, col = divmod(key, 8)
        # Uma tecla, seleção ativa em nível alto, leitura normal sem multiplexar VSYNC.
        selected = {pins[f"Q{101+i}", 3] for i in range(rows) if mask & (1 << i)}
        contact = pins["J101", 1+row]
        column = pins["J101", 11+col]
        readback = sum(1 << i for i in range(8)
                       if contact in selected and pins[f"R{121+i}", 2] == column)
        assert readback == (1 << col if mask & (1 << row) else 0)
        checks += 1
    print("Teclas, Q e R poupados, sem mudar os CIs:", rows*8, 8-rows, 2*(8-rows))

assert endpoints("VISIBLE_A") == {("U48", 11)} | {("U301", n) for n in (2, 5, 10, 13)}
assert endpoints("VISIBLE_B") == {("U49", 8), ("U302", 2), ("U302", 5)}
assert (pins["U48", 12], pins["U49", 11]) == ("VGA_VISIBLE",)*2
assert pins["U48", 13] == pins["U49", 9] == pins["U49", 10] == "+5V"
assert (pins["U302", 9], pins["U302", 12]) == ("VGA_HSYNC_N", "VGA_VSYNC_N")
for bit in range(6):
    gate = "U301" if bit < 4 else "U302"
    assert pins[gate, (1, 4, 9, 12)[bit % 4]] == f"OUT{bit}"
    assert pins[gate, (3, 6, 8, 11)[bit % 4]] == pins[f"R{301+bit}", 1]


def screen_vga(indices, flip_v=False):
    palette = set()
    for out, visible, hs, vs in product(range(256), range(2), range(2), range(2)):
        # U301 recebe quatro bits e o sinal de visibilidade direto.
        rgb = tuple(((out >> b) & 1) & visible for b in indices)
        sync = (hs & 1, (vs ^ flip_v) & 1 & 1)  # U48D, U49C
        baseline = out & 63 if visible else 0
        assert rgb == tuple((baseline >> b) & 1 for b in (1, 2, 3, 5))
        assert sync == (hs, vs)
        palette.add(rgb)
    assert len(palette) == 16


screen_vga((1, 2, 3, 5))
for test, args in [(screen_supply, (pins | {("J8", 2): "+3V3"},)),
                   (screen_vga, ((0, 2, 3, 5),)), (screen_vga, ((1, 2, 3, 5), True))]:
    try:
        test(*args)
    except AssertionError:
        continue
    raise RuntimeError("Mutação não detectada")

# Centavos e saldos observados em 18/12/2026, primeira oferta de cada grupo.
stock = {"74HC161": (120, 184), "74HC00": (250, 224), "74HC08": (320, 350),
         "74HC11": (350, 21), "74HC244": (650, 415), "74HCT153": (380, 89),
         "74HCT138": (450, 200), "74HCT273": (285, 1340), "74HCT157": (150, 405),
         "74HCT14": (525, 22), "74HCT74": (360, 323), "74HCT00": (250, 300),
         "74HCT08": (300, 45)}
groups = json.loads((DOC / "REV10_MULT_64_CART.json").read_text(encoding="utf-8"))["groups"]
used = set()
qty = base = cart = 0
assert set(stock) == {g["model"] for g in groups if g["state"] == "cart"}
for g in groups:
    if g["model"] not in stock:
        print("Fora do subtotal:", g["reference_mpn"], len(g["refs"]))
        continue
    price, available = stock[g["model"]]
    assert len(g["refs"]) <= g["quantity"] <= available
    assert not used.intersection(g["refs"])
    assert all(blocks[r] == g["reference_mpn"] for r in g["refs"])
    used.update(g["refs"])
    qty += g["quantity"]
    base += price * len(g["refs"])
    cart += price * g["quantity"]
assert (len(used), base, qty, cart, checks) == (47, 14730, 68, 21525, 47104)
print("Mult (unidades e centavos), instalada, cotada, diferença:", len(used), base, qty, cart, cart-base)
print("PASS | 3V3 63/203/1411 | teclado 47104 casos de uma tecla | RGB121 2048 | 3 negativos")
