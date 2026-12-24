"""Esquema do gravador das EEPROMs: Arduino Nano, dois 74HC595 e a EEPROM (no lugar do ZIF1, direto na protoboard).

O Nano manda o endereço em série para os dois 74HC595 (D2 = dado, D3 = clock,
D4 = trava); a saída QH do segundo é o /OE da EEPROM. Os dados vão direto
pelos pinos D5 a D12, e o /WE sai do A0, com um resistor de 10 kΩ para o
+5 V: assim a EEPROM não grava nada enquanto o Nano reinicia (o D13 pisca
o LED na partida, por isso não é usado). O /CE fica sempre ligado.

Fica numa protoboard própria, separada do PC, ligada só pelo USB.
Mesmo formato de projeto.json, para o guia de montagem (montagem.py).
"""
from pecas import PECAS

G5, GG = "G_+5V", "G_GND"
PLACA = "GRAVADOR"

# Nano com o USB de um lado: pinos 1-15 na fila de baixo, da esquerda para a
# direita (D13 ... VIN); 16-30 na de cima, da direita para a esquerda (TX1 ... D12).
NANO = [(1, "D13"), (2, "3V3"), (3, "REF"), (4, "A0"), (5, "A1"), (6, "A2"), (7, "A3"),
        (8, "A4"), (9, "A5"), (10, "A6"), (11, "A7"), (12, "5V"), (13, "RST"), (14, "GND"),
        (15, "VIN"), (16, "TX1"), (17, "RX0"), (18, "RST"), (19, "GND")] + \
       [(20 + i, f"D{2 + i}") for i in range(11)]
HC595 = [(1, "QB"), (2, "QC"), (3, "QD"), (4, "QE"), (5, "QF"), (6, "QG"), (7, "QH"), (8, "GND"),
         (9, "QH'"), (10, "~SRCLR"), (11, "SRCLK"), (12, "RCLK"), (13, "~OE"), (14, "SER"),
         (15, "QA"), (16, "VCC")]
SAIDAS = ["QA", "QB", "QC", "QD", "QE", "QF", "QG", "QH"]


def projeto():
    x = PECAS["X28C256"]
    tipos = {
        "NANO": {"familia": "", "colunas": 15, "pinos": [[n, nm, "passive"] for n, nm in NANO]},
        "74HC595": {"familia": "HC", "colunas": 8, "pinos": [[n, nm, "passive"] for n, nm in HC595]},
        "ZIF28": {"familia": "", "colunas": 14, "pinos": [[n, nm, t] for n, nm, t in x.pinos]},
    }
    for t in ("C", "CP", "R"):
        p = PECAS[t]
        tipos[t] = {"familia": p.familia, "colunas": 0, "pinos": [[n, nm, tp] for n, nm, tp in p.pinos]}

    nano = {str(n): None for n, _ in NANO}
    nano.update({"4": "G_WE", "12": G5, "14": GG, "19": GG, "20": "G_SER", "21": "G_SRCLK", "22": "G_RCLK"})
    for i in range(8):
        nano[str(23 + i)] = f"G_D{i}"
    pin595 = {nm: n for n, nm in HC595}

    def hc595(entrada, saidas, cascata):
        r = {str(n): None for n, _ in HC595}
        r.update({"16": G5, "8": GG, "10": G5, "13": GG, "14": entrada, "11": "G_SRCLK", "12": "G_RCLK", "9": cascata})
        for nm, rede in zip(SAIDAS, saidas):
            r[str(pin595[nm])] = rede
        return r

    zif = {}
    for n, nm, _ in x.pinos:
        if nm.startswith("A"):
            zif[str(n)] = f"G_A{nm[1:]}"
        elif nm.startswith("IO"):
            zif[str(n)] = f"G_D{nm[2:]}"
    zif.update({"14": GG, "28": G5, "20": GG, "22": "G_OE", "27": "G_WE"})

    def p(ref, peca, valor, redes):
        return {"ref": ref, "peca": peca, "placa": PLACA, "valor": valor, "redes": redes}

    pecas = [
        p("A1", "NANO", "Arduino Nano", nano),
        p("U1", "74HC595", "74HC595", hc595("G_SER", [f"G_A{i}" for i in range(8)], "G_SER2")),
        p("U2", "74HC595", "74HC595", hc595("G_SER2", [f"G_A{i}" for i in range(8, 15)] + ["G_OE"], None)),
        p("ZIF1", "ZIF28", "EEPROM a gravar (direto na protoboard)", zif),
        p("C1", "C", "100nF", {"1": G5, "2": GG}),
        p("C2", "C", "100nF", {"1": G5, "2": GG}),
        p("C3", "C", "100nF", {"1": G5, "2": GG}),
        p("C4", "CP", "100uF", {"1": G5, "2": GG}),
        p("R1", "R", "10k", {"1": G5, "2": "G_WE"}),
    ]
    return {"placas": {PLACA: "Gravador das EEPROMs (Arduino)"}, "tipos": tipos, "pecas": pecas}
