"""Pinagem DIP das peças do PC 74xx.

Cada peça lista seus pinos como (número, nome, tipo). Os tipos seguem o KiCad:
input, output, tri_state, open_collector, bidirectional, power_in, passive.
`familia` diz o nível lógico das entradas e saídas:
  LS  = TTL (saída alta pode ser só 2,7 V)
  HC  = CMOS (entrada alta precisa de 3,5 V)
  HCT = CMOS com entradas TTL (2,0 V bastam)
  TTL_IN = entradas compatíveis com TTL (EEPROM, LCD)
"""

from dataclasses import dataclass, field

VCC = "+5V"
GND = "GND"


@dataclass
class Peca:
    nome: str
    pinos: tuple
    familia: str = ""
    prefixo: str = "U"
    encapsulamento: str = ""
    colunas: int = 0          # pinos por lado (0: não é chip)
    descricao: str = ""
    por_nome: dict = field(default_factory=dict)

    def __post_init__(self):
        self.por_nome = {nome: num for num, nome, _ in self.pinos}
        if not self.colunas and self.encapsulamento.startswith("DIP"):
            self.colunas = int(self.encapsulamento[3:]) // 2

    def tipo(self, num):
        return next(t for n, _, t in self.pinos if n == num)

    def nome_pino(self, num):
        return next(nm for n, nm, _ in self.pinos if n == num)


def _p(*lista):
    return tuple(lista)


I, O, T, OC, B, PW, PA = ("input", "output", "tri_state", "open_collector",
                          "bidirectional", "power_in", "passive")

PECAS = {}


def peca(*args, **kw):
    p = Peca(*args, **kw)
    PECAS[p.nome] = p
    return p


def quad_2in(nome, familia, saida, layout, descricao):
    # layout: lista (A, B, Y) de pinos para as 4 portas
    pinos = []
    for g, (a, b, y) in enumerate(layout, 1):
        pinos += [(a, f"{g}A", I), (b, f"{g}B", I), (y, f"{g}Y", saida)]
    pinos += [(7, "GND", PW), (14, "VCC", PW)]
    return peca(nome, tuple(sorted(pinos)), familia, "U", "DIP14", descricao=descricao)


quad_2in("74HC132", "HC", O, [(1, 2, 3), (4, 5, 6), (9, 10, 8), (12, 13, 11)],
         "4 NAND Schmitt-trigger")
# O '386 tem a pinagem espelhada em relação ao '86
quad_2in("74HC386", "HC", O, [(1, 2, 3), (5, 6, 4), (8, 9, 10), (12, 13, 11)], "4 XOR")

peca("74HCT05", _p(
    (1, "1A", I), (2, "1Y", OC), (3, "2A", I), (4, "2Y", OC), (5, "3A", I), (6, "3Y", OC),
    (7, "GND", PW), (8, "4Y", OC), (9, "4A", I), (10, "5Y", OC), (11, "5A", I),
    (12, "6Y", OC), (13, "6A", I), (14, "VCC", PW)), "HCT", "U", "DIP14",
    descricao="6 inversores de coletor aberto")

peca("74HC393", _p(
    (1, "1CLK", I), (2, "1CLR", I), (3, "1QA", O), (4, "1QB", O), (5, "1QC", O), (6, "1QD", O),
    (7, "GND", PW), (8, "2QD", O), (9, "2QC", O), (10, "2QB", O), (11, "2QA", O),
    (12, "2CLR", I), (13, "2CLK", I), (14, "VCC", PW)), "HC", "U", "DIP14",
    descricao="2 contadores binários de 4 bits (contam na descida)")

peca("74LS139", _p(
    (1, "1~G", I), (2, "1A", I), (3, "1B", I), (4, "1Y0", O), (5, "1Y1", O), (6, "1Y2", O),
    (7, "1Y3", O), (8, "GND", PW), (9, "2Y3", O), (10, "2Y2", O), (11, "2Y1", O),
    (12, "2Y0", O), (13, "2B", I), (14, "2A", I), (15, "2~G", I), (16, "VCC", PW)),
    "LS", "U", "DIP16", descricao="2 decodificadores 2→4")

peca("74LS279", _p(
    (1, "1~R", I), (2, "1~S1", I), (3, "1~S2", I), (4, "1Q", O), (5, "2~R", I), (6, "2~S", I),
    (7, "2Q", O), (8, "GND", PW), (9, "3Q", O), (10, "3~S1", I), (11, "3~S2", I),
    (12, "3~R", I), (13, "4Q", O), (14, "4~S", I), (15, "4~R", I), (16, "VCC", PW)),
    "LS", "U", "DIP16", descricao="4 travas S-R")

peca("74HCT74", _p(
    (1, "1~CLR", I), (2, "1D", I), (3, "1CLK", I), (4, "1~PRE", I), (5, "1Q", O), (6, "1~Q", O),
    (7, "GND", PW), (8, "2~Q", O), (9, "2Q", O), (10, "2~PRE", I), (11, "2CLK", I),
    (12, "2D", I), (13, "2~CLR", I), (14, "VCC", PW)), "HCT", "U", "DIP14",
    descricao="2 flip-flops D")

peca("74HC161", _p(
    (1, "~CLR", I), (2, "CLK", I), (3, "A", I), (4, "B", I), (5, "C", I), (6, "D", I),
    (7, "ENP", I), (8, "GND", PW), (9, "~LOAD", I), (10, "ENT", I), (11, "QD", O),
    (12, "QC", O), (13, "QB", O), (14, "QA", O), (15, "RCO", O), (16, "VCC", PW)),
    "HC", "U", "DIP16", descricao="contador síncrono de 4 bits")

peca("74HCT377", _p(
    (1, "~E", I), (2, "Q0", O), (3, "D0", I), (4, "D1", I), (5, "Q1", O), (6, "Q2", O),
    (7, "D2", I), (8, "D3", I), (9, "Q3", O), (10, "GND", PW), (11, "CLK", I),
    (12, "Q4", O), (13, "D4", I), (14, "D5", I), (15, "Q5", O), (16, "Q6", O),
    (17, "D6", I), (18, "D7", I), (19, "Q7", O), (20, "VCC", PW)),
    "HCT", "U", "DIP20", descricao="registrador de 8 bits com habilitação")

peca("74HCT574", _p(
    (1, "~OE", I), *((2 + i, f"D{i}", I) for i in range(8)), (10, "GND", PW), (11, "CLK", I),
    *((19 - i, f"Q{i}", T) for i in range(8)), (20, "VCC", PW)),
    "HCT", "U", "DIP20", descricao="registrador de 8 bits com saída 3-state")

peca("74LS241", _p(
    (1, "1~G", I), (2, "1A1", I), (3, "2Y4", T), (4, "1A2", I), (5, "2Y3", T), (6, "1A3", I),
    (7, "2Y2", T), (8, "1A4", I), (9, "2Y1", T), (10, "GND", PW), (11, "2A1", I),
    (12, "1Y4", T), (13, "2A2", I), (14, "1Y3", T), (15, "2A3", I), (16, "1Y2", T),
    (17, "2A4", I), (18, "1Y1", T), (19, "2G", I), (20, "VCC", PW)),
    "LS", "U", "DIP20", descricao="8 buffers 3-state (metade com G alto)")

peca("74HC253", _p(
    (1, "1~OE", I), (2, "S1", I), (3, "1I3", I), (4, "1I2", I), (5, "1I1", I), (6, "1I0", I),
    (7, "1Y", T), (8, "GND", PW), (9, "2Y", T), (10, "2I0", I), (11, "2I1", I),
    (12, "2I2", I), (13, "2I3", I), (14, "S0", I), (15, "2~OE", I), (16, "VCC", PW)),
    "HC", "U", "DIP16", descricao="2 seletores 4→1 com saída 3-state")

peca("74LS156", _p(
    (1, "1C", I), (2, "1~G", I), (3, "B", I), (4, "1Y3", OC), (5, "1Y2", OC), (6, "1Y1", OC),
    (7, "1Y0", OC), (8, "GND", PW), (9, "2Y0", OC), (10, "2Y1", OC), (11, "2Y2", OC),
    (12, "2Y3", OC), (13, "A", I), (14, "2~G", I), (15, "2~C", I), (16, "VCC", PW)),
    "LS", "U", "DIP16", descricao="decodificador 3→8 de coletor aberto")

peca("74LS251", _p(
    (1, "D3", I), (2, "D2", I), (3, "D1", I), (4, "D0", I), (5, "Y", T), (6, "W", T),
    (7, "~G", I), (8, "GND", PW), (9, "C", I), (10, "B", I), (11, "A", I),
    (12, "D7", I), (13, "D6", I), (14, "D5", I), (15, "D4", I), (16, "VCC", PW)),
    "LS", "U", "DIP16", descricao="seletor 8→1")

_A = {10: 0, 9: 1, 8: 2, 7: 3, 6: 4, 5: 5, 4: 6, 3: 7, 25: 8, 24: 9, 21: 10, 23: 11, 2: 12, 26: 13, 1: 14}
_D = {11: 0, 12: 1, 13: 2, 15: 3, 16: 4, 17: 5, 18: 6, 19: 7}
peca("X28C256", tuple(sorted(
    [(n, f"A{b}", I) for n, b in _A.items()] + [(n, f"IO{b}", T) for n, b in _D.items()]
    + [(14, "GND", PW), (20, "~CE", I), (22, "~OE", I), (27, "~WE", I), (28, "VCC", PW)])),
    "TTL_IN", "U", "DIP28", descricao="EEPROM 32K x 8")

peca("LCD2004", _p(
    (1, "VSS", PW), (2, "VDD", PW), (3, "V0", PA), (4, "RS", I), (5, "RW", I), (6, "E", I),
    *((7 + i, f"D{i}", B) for i in range(8)), (15, "LED+", PA), (16, "LED-", PA)),
    "TTL_IN", "LCD", "", colunas=0, descricao="módulo LCD 20x4 HD44780")

# Tela gráfica opcional: módulo 12864B com ST7920, em paralelo de 8 bits (PSB em 1).
# V0, NC e VOUT ficam soltos: o módulo traz o próprio trimpot de contraste.
peca("LCD12864", _p(
    (1, "VSS", PW), (2, "VDD", PW), (3, "V0", PA), (4, "RS", I), (5, "RW", I), (6, "E", I),
    *((7 + i, f"D{i}", B) for i in range(8)), (15, "PSB", I), (16, "NC", PA), (17, "~RST", I),
    (18, "VOUT", PA), (19, "LED+", PA), (20, "LED-", PA)),
    "TTL_IN", "LCD", "", colunas=0, descricao="módulo LCD gráfico 128x64 ST7920")
# Transistor NPN em TO-92 (BC547: pernas C, B, E com a face lisa para você)
peca("Q_NPN", _p((1, "C", OC), (2, "B", PA), (3, "E", PA)), "", "Q", "", colunas=0, descricao="transistor NPN (BC547)")

peca("R", _p((1, "1", PA), (2, "2", PA)), "", "R", "", colunas=0)
peca("R_POT", _p((1, "1", PA), (2, "W", PA), (3, "3", PA)), "", "RV", "", colunas=0)
peca("R_NET9", _p((1, "COM", PA), *((i, f"R{i - 2}", PA) for i in range(2, 10))), "", "RN", "", colunas=0)
peca("C", _p((1, "1", PA), (2, "2", PA)), "", "C", "", colunas=0)
peca("CP", _p((1, "+", PA), (2, "-", PA)), "", "C", "", colunas=0)
peca("LED", _p((1, "K", PA), (2, "A", PA)), "", "D", "", colunas=0)
peca("SW", _p((1, "1", PA), (2, "2", PA)), "", "SW", "", colunas=0)
peca("SW_SPDT", _p((1, "A", PA), (2, "C", PA), (3, "B", PA)), "", "SW", "", colunas=0)
peca("BORNE2", _p((1, "+", PA), (2, "-", PA)), "", "J", "", colunas=0)
peca("BUZZER", _p((1, "+", PA), (2, "-", PA)), "", "BZ", "", colunas=0, descricao="disco piezo (buzzer passivo)")

# Peças do PC 74xx mini
peca("74HC14", _p(
    (1, "1A", I), (2, "1Y", O), (3, "2A", I), (4, "2Y", O), (5, "3A", I), (6, "3Y", O),
    (7, "GND", PW), (8, "4Y", O), (9, "4A", I), (10, "5Y", O), (11, "5A", I),
    (12, "6Y", O), (13, "6A", I), (14, "VCC", PW)), "HC", "U", "DIP14",
    descricao="6 inversores Schmitt-trigger")

peca("74HC138", _p(
    (1, "A", I), (2, "B", I), (3, "C", I), (4, "~G2A", I), (5, "~G2B", I), (6, "G1", I),
    (7, "Y7", O), (8, "GND", PW), (9, "Y6", O), (10, "Y5", O), (11, "Y4", O), (12, "Y3", O),
    (13, "Y2", O), (14, "Y1", O), (15, "Y0", O), (16, "VCC", PW)),
    "HC", "U", "DIP16", descricao="decodificador 3→8")

peca("74HC541", _p(
    (1, "~OE1", I), *((2 + i, f"A{i}", I) for i in range(8)), (10, "GND", PW),
    *((18 - i, f"Y{i}", T) for i in range(8)), (19, "~OE2", I), (20, "VCC", PW)),
    "HC", "U", "DIP20", descricao="8 buffers 3-state")

# Registrador universal de 8 bits: S1 S0 = 11 carrega os I/O na subida de CP
# (com as saídas desligadas), 00 guarda; ~OE1 e ~OE2 em 0 põem o valor nos I/O.
peca("74HC299", _p(
    (1, "S0", I), (2, "~OE1", I), (3, "~OE2", I), (4, "IO6", B), (5, "IO4", B), (6, "IO2", B),
    (7, "IO0", B), (8, "Q0", O), (9, "~MR", I), (10, "GND", PW), (11, "DS0", I), (12, "CP", I),
    (13, "IO1", B), (14, "IO3", B), (15, "IO5", B), (16, "IO7", B), (17, "Q7", O), (18, "DS7", I),
    (19, "S1", I), (20, "VCC", PW)),
    "HC", "U", "DIP20", descricao="registrador universal de 8 bits com I/O 3-state")

# A 62256 tem a mesma pinagem da X28C256 (o pino 1 é A14 nas duas)
peca("62256", tuple(sorted(
    [(n, f"A{b}", I) for n, b in _A.items()] + [(n, f"IO{b}", T) for n, b in _D.items()]
    + [(14, "GND", PW), (20, "~CE", I), (22, "~OE", I), (27, "~WE", I), (28, "VCC", PW)])),
    "TTL_IN", "U", "DIP28", descricao="RAM estática 32K x 8")
peca("DIODO", _p((1, "K", PA), (2, "A", PA)), "", "D", "", colunas=0, descricao="diodo Schottky")

# Versões HCT (mesma pinagem, entradas TTL): vão onde quem dirige é uma EEPROM,
# cuja saída alta só é garantida acima de 2,4 V (a entrada HC pede 3,5 V).
for _nome in ("74HC138", "74HC161", "74HC541", "74HC299"):
    _b = PECAS[_nome]
    peca(_nome.replace("HC", "HCT", 1), _b.pinos, "HCT", _b.prefixo, _b.encapsulamento,
         descricao=_b.descricao + " (entradas TTL)")
