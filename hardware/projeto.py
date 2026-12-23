"""Circuito completo do PC 74xx, placa por placa.

Cada peça recebe referência, tipo, placa e a rede de cada pino. Todo pino
precisa ser declarado: uma rede, ou None para deixar desligado (marcado no
esquema com um X). Os pinos de alimentação vão sozinhos para +5V e GND.

Fases do relógio (contador Johnson de 2 flip-flops, QA e QB):
  S0 = 00  o passo muda; as EEPROMs de microcódigo estabilizam
  S1 = 10  pulso E dos LCDs e do registrador L (só nesta fase, sem glitches)
  S2 = 11  borda de subida de QB = RCLK: A, B, IR, banco pendente e flags gravam
  S3 = 01  borda de subida de /QA = PCLK: PC e banco mudam
Um passo de microcódigo dura 4 pulsos do oscilador.
"""

from pecas import PECAS, VCC, GND

PLACAS = {
    "RELOGIO": "Relógio, fases, passo e reset",
    "PC_ROM": "Contador de programa, ROM e retorno",
    "CONTROLE": "Registrador de instrução e microcódigo",
    "TECLADO": "Varredura e tradução do teclado",
    "REGISTRADORES": "Registradores A e B e banco",
    "ALU_BAIXA": "ALU, bits 0 a 3",
    "ALU_ALTA": "ALU, bits 4 a 7, e pulsos E dos LCDs",
    "SAIDA_FLAGS": "Saída da ALU e flags",
    "BARRAMENTO": "Barramento, LCDs, LEDs e alimentação",
    "PAINEL": "Teclas (fora das protoboards)",
}

# Bits das EEPROMs de microcódigo, na ordem de HW_BITS do emulador (None = livre)
MICROCODIGO = [
    ["CNT", "RO_N", "AO_N", "EO_N", "KO_N", "LO_N", "AI_N", "BI_N"],
    ["II_N", "J_N", "CE", "BKI_N", "FI_N", "WR", "SU", "CIN"],
    ["OP0", "OP1", "E1X", "E2X", "RS", "RW", "SR_N", "AO2"],
]
ENDERECO_MICROCODIGO = ["STEP0", "STEP1", "STEP2", "FLAG_C", "FLAG_Z", "KEY_READY"] + [f"IR{i}" for i in range(8)] + [GND]

# Posição física das teclas: linha elétrica, coluna elétrica (igual a KEYS do emulador)
TECLAS = [
    "qwertyuiop", "asdfghjkl\b", "zxcvbnm,.\r",
    [None, None, "Esc", "Espaço", None, None, "←", "↑", "↓", "→"],
]


class Projeto:
    def __init__(self):
        self.pecas = []      # dicts: ref, peca, placa, valor, redes {num: rede|None}
        self._refs = set()

    def add(self, ref, tipo, placa, valor=None, **pinos):
        assert ref not in self._refs, f"referência repetida: {ref}"
        assert placa in PLACAS, placa
        p = PECAS[tipo]
        redes = {}
        for nome, rede in pinos.items():
            nome = nome.replace("__", "~")
            assert nome in p.por_nome, f"{ref}: pino {nome} não existe em {tipo}"
            redes[p.por_nome[nome]] = rede
        for num, nome, t in p.pinos:
            if t == "power_in" and num not in redes:
                redes[num] = GND if nome in ("GND", "VSS") else VCC
        faltam = [p.nome_pino(n) for n, _, _ in p.pinos if n not in redes]
        assert not faltam, f"{ref} ({tipo}): pinos sem rede declarada: {faltam}"
        self._refs.add(ref)
        self.pecas.append(dict(ref=ref, peca=tipo, placa=placa, valor=valor or tipo, redes=redes))

    def pinos(self, ref, **pinos):
        """Completa pinos de uma peça já criada (usado pelas portas)."""
        item = next(x for x in self.pecas if x["ref"] == ref)
        p = PECAS[item["peca"]]
        for nome, rede in pinos.items():
            item["redes"][p.por_nome[nome]] = rede


def porta(nome_gate, a, b, y):
    return {f"{nome_gate}A": a, f"{nome_gate}B": b, f"{nome_gate}Y": y}


def quatro_portas(lista):
    """lista de 4 tuplas (a, b, y) ou None (porta sem uso: entradas no GND)."""
    pinos = {}
    for g, item in enumerate(lista, 1):
        a, b, y = item if item else (GND, GND, None)
        pinos.update(porta(str(g), a, b, y))
    return pinos


def construir():
    d = Projeto()
    cap = [0]

    def desacoplar(placa, n=1):
        for _ in range(n):
            cap[0] += 1
            d.add(f"C{cap[0]}", "C", placa, "100nF", **{"1": VCC, "2": GND})

    def chip(ref, tipo, placa, **pinos):
        d.add(ref, tipo, placa, **pinos)
        desacoplar(placa)

    # ------------------------------------------------------------------
    # RELÓGIO
    # ------------------------------------------------------------------
    pl = "RELOGIO"
    chip("U1", "74HC132", pl, **quatro_portas([
        ("AUTO", "OSC_C", "OSC"),            # oscilador RC (só roda no automático)
        ("MANUAL", "STEP_RC", "STEP_N"),     # botão de passo, com RC
        ("OSC", "STEP_N", "CLK"),            # junta os dois
        ("RST_RC", "RST_RC", "RESET_N"),     # reset ao ligar e pelo botão
    ]))
    d.add("R1", "R", pl, "2k2", **{"1": "OSC", "2": "OSC_R"})
    d.add("RV1", "R_POT", pl, "100k", **{"1": "OSC_R", "W": "OSC_C", "3": "OSC_C"})
    d.add("C_OSC", "C", pl, "10nF", **{"1": "OSC_C", "2": GND})
    d.add("SW_PASSO", "SW", pl, "passo", **{"1": VCC, "2": "STEP_RC"})
    d.add("R2", "R", pl, "100k", **{"1": "STEP_RC", "2": GND})
    d.add("C_PASSO", "C", pl, "100nF", **{"1": "STEP_RC", "2": GND})
    d.add("SW_RESET", "SW", pl, "reset", **{"1": VCC, "2": "RST_RC"})
    d.add("R3", "R", pl, "10k", **{"1": "RST_RC", "2": GND})
    d.add("C_RESET", "CP", pl, "10uF", **{"+": VCC, "-": "RST_RC"})
    d.add("SW_MODO", "SW_SPDT", pl, "auto/manual", A="AUTO_SEL_N", C=GND, B="MAN_SEL_N")
    d.add("R4", "R", pl, "10k", **{"1": VCC, "2": "AUTO_SEL_N"})
    d.add("R5", "R", pl, "10k", **{"1": VCC, "2": "MAN_SEL_N"})
    chip("U2", "74LS279", pl, **{
        "1~R": VCC, "1~S1": VCC, "1~S2": VCC, "1Q": None,
        "2~S": "AUTO_SEL_N", "2~R": "MAN_SEL_N", "2Q": "AUTO",
        "3~R": VCC, "3~S1": VCC, "3~S2": VCC, "3Q": None,
        "4~S": "MAN_SEL_N", "4~R": "AUTO_SEL_N", "4Q": "MANUAL",
    })
    d.add("R6", "R", pl, "10k", **{"1": VCC, "2": "AUTO"})     # LS → HC
    d.add("R7", "R", pl, "10k", **{"1": VCC, "2": "MANUAL"})
    chip("U3", "74HCT74", pl, **{
        "1D": "QB_N", "1CLK": "CLK", "1~PRE": VCC, "1~CLR": "RESET_N", "1Q": "QA", "1~Q": "QA_N",
        "2D": "QA", "2CLK": "CLK", "2~PRE": VCC, "2~CLR": "RESET_N", "2Q": "QB", "2~Q": "QB_N",
    })
    chip("U4", "74LS139", pl, **{
        "2~G": GND, "2A": "QA", "2B": "QB", "2Y0": None, "2Y1": "S1_N", "2Y2": None, "2Y3": None,
        "1~G": "S1_N", "1A": "E1X", "1B": "E2X", "1Y0": None, "1Y1": "E1_N", "1Y2": "E2_N", "1Y3": "LCLK",
    })
    chip("U5", "74HC161", pl, **{
        "~CLR": "RESET_N", "CLK": "QB_N", "A": GND, "B": GND, "C": GND, "D": GND,
        "ENP": "CNT", "ENT": VCC, "~LOAD": "SR_N",
        "QA": "STEP0", "QB": "STEP1", "QC": "STEP2", "QD": None, "RCO": None,
    })
    chip("U6", "74HC393", pl, **{
        "1CLK": "QB", "1CLR": GND, "1QA": None, "1QB": "PSC", "1QC": None, "1QD": None,
        "2CLK": GND, "2CLR": VCC, "2QA": None, "2QB": None, "2QC": None, "2QD": None,
    })

    # ------------------------------------------------------------------
    # PC, ROM DE PROGRAMA E REGISTRADOR DE RETORNO
    # ------------------------------------------------------------------
    pl = "PC_ROM"
    chip("U7", "74HC161", pl, **{
        "~CLR": "RESET_N", "CLK": "PCLK", "~LOAD": "J_N", "ENP": "CE", "ENT": VCC,
        "A": "BUS0", "B": "BUS1", "C": "BUS2", "D": "BUS3",
        "QA": "PC0", "QB": "PC1", "QC": "PC2", "QD": "PC3", "RCO": "PC_RCO",
    })
    chip("U8", "74HC161", pl, **{
        "~CLR": "RESET_N", "CLK": "PCLK", "~LOAD": "J_N", "ENP": "CE", "ENT": "PC_RCO",
        "A": "BUS4", "B": "BUS5", "C": "BUS6", "D": "BUS7",
        "QA": "PC4", "QB": "PC5", "QC": "PC6", "QD": "PC7", "RCO": None,
    })
    rom = {f"A{i}": f"PC{i}" for i in range(8)}
    rom.update({f"A{8 + i}": f"BANK{i}" for i in range(7)})
    rom.update({f"IO{i}": f"BUS{i}" for i in range(8)})
    # Duas EEPROMs de programa: o bit 7 do banco escolhe o chip (0 = sistema, 1 = nova).
    # A do sistema (menu e IDE) é só leitura: /WE no +5 V. Só a nova grava.
    chip("U9", "X28C256", pl, **rom, **{"~CE": "BANK7", "~OE": "RO_N", "~WE": VCC})
    chip("U45", "X28C256", pl, **rom, **{"~CE": "CE2_N", "~OE": "RO_N", "~WE": "WE_N"})
    chip("U10", "74HCT574", pl, **{f"D{i}": f"PC{i}" for i in range(8)},
         **{f"Q{i}": f"BUS{i}" for i in range(8)}, **{"~OE": "LO_N", "CLK": "LCLK"})

    # PCLK = /QA sobe no começo de S3
    # (a rede é a mesma do flip-flop; só ganha outro nome aqui para ficar claro)

    # ------------------------------------------------------------------
    # CONTROLE: IR e 3 EEPROMs de microcódigo
    # ------------------------------------------------------------------
    pl = "CONTROLE"
    chip("U11", "74HCT377", pl, **{f"D{i}": f"BUS{i}" for i in range(8)},
         **{f"Q{i}": f"IR{i}" for i in range(8)}, **{"~E": "II_N", "CLK": "RCLK"})
    for n in range(3):
        pinos = {f"A{i}": ENDERECO_MICROCODIGO[i] for i in range(15)}
        pinos.update({f"IO{i}": MICROCODIGO[n][i] for i in range(8)})
        chip(f"U{12 + n}", "X28C256", pl, **pinos, **{"~CE": GND, "~OE": GND, "~WE": VCC})

    # ------------------------------------------------------------------
    # TECLADO
    # ------------------------------------------------------------------
    pl = "TECLADO"
    chip("U15", "74HC393", pl, **{
        "1CLK": "KCLK", "1CLR": GND, "1QA": "KA0", "1QB": "KA1", "1QC": "KA2", "1QD": "KA3",
        "2CLK": "KA3", "2CLR": GND, "2QA": "KA4", "2QB": "KA5", "2QC": None, "2QD": None,
    })
    chip("U16", "74LS156", pl, **{
        "A": "KA3", "B": "KA4", "1C": "KA5", "2~C": "KA5", "1~G": GND, "2~G": GND,
        "2Y0": "ROW0", "2Y1": "ROW1", "2Y2": "ROW2", "2Y3": "ROW3",
        "1Y0": "ROW4", "1Y1": "ROW5", "1Y2": "ROW6", "1Y3": "ROW7",
    })
    chip("U17", "74LS251", pl, **{
        "A": "KA0", "B": "KA1", "C": "KA2", "~G": GND,
        **{f"D{i}": f"COL{i}" for i in range(5)}, "D5": VCC, "D6": VCC, "D7": VCC,
        "Y": "HIT_N", "W": None,
    })
    chip("U18", "74HC132", pl, **quatro_portas([
        ("HIT_N", "READY_N", "K_D"),        # tecla achada, ou ainda não lida
        ("PSC", "K_S_N", "KCLK"),           # para a varredura enquanto há tecla
        ("PSC", "PSC", "PSC_N"),
        ("WR", "QA", "WE_N"),               # /WE das EEPROMs de programa: fases S1 e S2
    ]))
    chip("U19", "74HCT74", pl, **{
        "1D": "K_D", "1CLK": "PSC_N", "1~PRE": VCC, "1~CLR": VCC, "1Q": "K_S", "1~Q": "K_S_N",
        "2D": VCC, "2CLK": "K_S", "2~PRE": VCC, "2~CLR": "KO_N", "2Q": "KEY_READY", "2~Q": "READY_N",
    })
    kr = {f"A{i}": f"KA{i}" for i in range(6)}
    kr.update({"A6": "SHIFT_N", "A7": "FN_N"})
    kr.update({f"A{i}": GND for i in range(8, 15)})
    kr.update({f"IO{i}": f"BUS{i}" for i in range(8)})
    chip("U20", "X28C256", pl, **kr, **{"~CE": GND, "~OE": "KO_N", "~WE": VCC})
    d.add("RN1", "R_NET9", pl, "10k", COM=VCC, **{f"R{i}": f"COL{i}" for i in range(5)},
          R5="SHIFT_N", R6="FN_N", R7="HIT_N")

    # Painel de teclas
    pl = "PAINEL"
    for pr, linha in enumerate(TECLAS):
        for pc, tecla in enumerate(linha):
            if tecla is None:
                continue
            er, ec = pr * 2 + (1 if pc >= 5 else 0), pc % 5
            nome = {"\b": "apaga", "\r": "enter"}.get(tecla, tecla)
            d.add(f"K{pr}{pc}", "SW", pl, nome, **{"1": f"ROW{er}", "2": f"COL{ec}"})
    d.add("K_SHIFT", "SW", pl, "Shift", **{"1": "SHIFT_N", "2": GND})
    d.add("K_FN", "SW", pl, "Fn", **{"1": "FN_N", "2": GND})

    # ------------------------------------------------------------------
    # REGISTRADORES A, B E BANCO
    # ------------------------------------------------------------------
    pl = "REGISTRADORES"
    chip("U21", "74HCT377", pl, **{f"D{i}": f"BUS{i}" for i in range(8)},
         **{f"Q{i}": f"RA{i}" for i in range(8)}, **{"~E": "AI_N", "CLK": "RCLK"})
    chip("U22", "74LS241", pl, **{"1~G": "AO_N", "2G": "AO2",
         **{f"1A{i + 1}": f"RA{i}" for i in range(4)}, **{f"1Y{i + 1}": f"BUS{i}" for i in range(4)},
         **{f"2A{i + 1}": f"RA{4 + i}" for i in range(4)}, **{f"2Y{i + 1}": f"BUS{4 + i}" for i in range(4)}})
    chip("U23", "74HCT377", pl, **{f"D{i}": f"BUS{i}" for i in range(8)},
         **{f"Q{i}": f"RB{i}" for i in range(8)}, **{"~E": "BI_N", "CLK": "RCLK"})
    chip("U24", "74HCT377", pl, **{f"D{i}": f"BUS{i}" for i in range(8)},
         **{f"Q{i}": f"BKN{i}" for i in range(8)}, **{"~E": "BKI_N", "CLK": "RCLK"})
    chip("U25", "74HCT377", pl, **{f"D{i}": f"BKN{i}" for i in range(8)},
         **{f"Q{i}": f"BANK{i}" for i in range(8)}, **{"~E": "J_N", "CLK": "PCLK"})

    # ------------------------------------------------------------------
    # ALU: por bit, B' = B xor SU; X = A xor B'; soma = X xor Cin;
    # NA = nand(A, B'); NC = nand(Cin, X); Cout = nand(NA, NC)
    # ------------------------------------------------------------------
    for metade, pl in ((0, "ALU_BAIXA"), (1, "ALU_ALTA")):
        bits = range(4 * metade, 4 * metade + 4)
        base = 26 + 7 * metade
        chip(f"U{base}", "74HC386", pl, **quatro_portas([(f"RB{i}", "SU", f"BP{i}") for i in bits]))
        chip(f"U{base + 1}", "74HC386", pl, **quatro_portas([(f"RA{i}", f"BP{i}", f"AX{i}") for i in bits]))
        chip(f"U{base + 2}", "74HC386", pl, **quatro_portas([(f"AX{i}", f"CY{i}", f"SUM{i}") for i in bits]))
        chip(f"U{base + 3}", "74HC132", pl, **quatro_portas([(f"RA{i}", f"BP{i}", f"NA{i}") for i in bits]))
        chip(f"U{base + 4}", "74HC132", pl, **quatro_portas([(f"CY{i}", f"AX{i}", f"NC{i}") for i in bits]))
        chip(f"U{base + 5}", "74HC132", pl, **quatro_portas([(f"NA{i}", f"NC{i}", f"CY{i + 1}") for i in bits]))
        inv = {}
        for k, i in enumerate(bits, 1):        # detector de zero: inversores de coletor aberto juntos
            inv[f"{k}A"] = f"BUS{i}"
            inv[f"{k}Y"] = "ZERO"
        if metade == 0:
            inv.update({"5A": "BANK7", "5Y": "CE2_N", "6A": GND, "6Y": None})   # seleciona a EEPROM nova
        else:                                  # os dois que sobram formam E1 e E2 (ativos em alto)
            inv.update({"5A": "E1_N", "5Y": "LCD1_E", "6A": "E2_N", "6Y": "LCD2_E"})
        chip(f"U{base + 6}", "74HCT05", pl, **inv)
    d.add("R8", "R", "ALU_ALTA", "1k", **{"1": VCC, "2": "LCD1_E"})
    d.add("R9", "R", "ALU_ALTA", "1k", **{"1": VCC, "2": "LCD2_E"})
    d.add("R10", "R", "ALU_BAIXA", "1k", **{"1": VCC, "2": "ZERO"})
    d.add("R13", "R", "ALU_BAIXA", "1k", **{"1": VCC, "2": "CE2_N"})

    # ------------------------------------------------------------------
    # SAÍDA DA ALU (4 x 74HC253) E FLAGS
    # ------------------------------------------------------------------
    pl = "SAIDA_FLAGS"
    for k in range(4):
        pinos = {"S0": "OP0", "S1": "OP1", "1~OE": "EO_N", "2~OE": "EO_N"}
        for sec, i in ((1, 2 * k), (2, 2 * k + 1)):
            pinos.update({f"{sec}I0": f"SUM{i}", f"{sec}I1": f"AX{i}", f"{sec}I2": f"NA{i}",
                          f"{sec}I3": f"BP{i}", f"{sec}Y": f"BUS{i}"})
        chip(f"U{40 + k}", "74HC253", pl, **pinos)
    chip("U44", "74HCT377", pl, D0="CY8", D1="ZERO", **{f"D{i}": GND for i in range(2, 8)},
         Q0="FLAG_C", Q1="FLAG_Z", **{f"Q{i}": None for i in range(2, 8)},
         **{"~E": "FI_N", "CLK": "RCLK"})

    # ------------------------------------------------------------------
    # BARRAMENTO, LCDs, LEDs E ALIMENTAÇÃO
    # ------------------------------------------------------------------
    pl = "BARRAMENTO"
    d.add("RN2", "R_NET9", pl, "10k", COM=VCC, **{f"R{i}": f"BUS{i}" for i in range(8)})
    for n, e in ((1, "LCD1_E"), (2, "LCD2_E")):
        d.add(f"LCD{n}", "LCD2004", pl, "LCD 20x4" + (" principal" if n == 1 else " RAM"),
              V0=f"V0_{n}", RS="RS", RW="RW", E=e, **{f"D{i}": f"BUS{i}" for i in range(8)},
              **{"LED+": f"BL{n}", "LED-": GND})
        d.add(f"RV{1 + n}", "R_POT", pl, "10k", **{"1": VCC, "W": f"V0_{n}", "3": GND})
        d.add(f"R{10 + n}", "R", pl, "47", **{"1": VCC, "2": f"BL{n}"})
    # LEDs: anodo no sinal, catodo no resistor da rede (comum no GND)
    grupos = [
        ("REGISTRADORES", [f"RA{i}" for i in range(8)]),
        ("REGISTRADORES", [f"RB{i}" for i in range(8)]),
        ("PC_ROM", [f"PC{i}" for i in range(8)]),
        ("CONTROLE", [f"IR{i}" for i in range(8)]),
        ("RELOGIO", ["STEP0", "STEP1", "STEP2", "QA", "QB", "FLAG_C", "FLAG_Z", "KEY_READY"]),
    ]
    for g, (placa, sinais) in enumerate(grupos, 3):
        rede = {}
        for k, s in enumerate(sinais):
            d.add(f"D_{s}", "LED", placa, s, A=s, K=f"LEDK_{s}")
            rede[f"R{k}"] = f"LEDK_{s}"
        d.add(f"RN{g}", "R_NET9", placa, "1k", COM=GND, **rede)
    d.add("J1", "BORNE2", pl, "5V", **{"+": VCC, "-": GND})
    d.add("C_BULK", "CP", pl, "470uF", **{"+": VCC, "-": GND})
    for k, placa in enumerate(p for p in PLACAS if p != "PAINEL"):
        d.add(f"C_{placa}", "CP", placa, "100uF", **{"+": VCC, "-": GND})

    return d


# PCLK e RCLK são apelidos das saídas do contador Johnson; o carry do bit 0 é o CIN
APELIDOS = {"PCLK": "QA_N", "RCLK": "QB", "CY0": "CIN"}


def redes_finais(d):
    """Aplica os apelidos e devolve a lista de peças com as redes resolvidas."""
    out = []
    for item in d.pecas:
        redes = {n: (APELIDOS.get(r, r) if r else None) for n, r in item["redes"].items()}
        out.append({**item, "redes": redes})
    return out


if __name__ == "__main__":
    d = construir()
    print(len(d.pecas), "peças")
