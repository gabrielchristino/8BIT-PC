"""Circuito completo do PC 74xx mini, placa por placa.

Cada peça recebe referência, tipo, placa e a rede de cada pino. Todo pino
precisa ser declarado: uma rede, ou None para deixar desligado (marcado no
esquema com um X). Os pinos de alimentação vão sozinhos para +5V e GND.

Fases do relógio (contador Johnson de 2 flip-flops, QA e QB):
  S0 = 00  o passo muda; as EEPROMs de microcódigo estabilizam
  S1 = 10  pulsos do 74HCT138: E do LCD, E do LCD de RAM, /WE da EEPROM,
           relógio do L e teclado
  S2 = 11  borda de subida de QB = RCLK: A, flags, IR, banco e B gravam
  S3 = 01  borda de subida de /QA = PCLK: o PC muda
Um passo de microcódigo dura 4 pulsos do oscilador.

A RAM é o segundo LCD (LCD2): o contador de endereço dele é o ponteiro, RS e
RW vêm direto do microcódigo (RS2, RW2) e o E vem do 74HCT138. Ele só dirige o
barramento durante S1, então o que é lido dele vai para A, banco ou B na
borda RCLK; B (74HC299) guarda o byte para saltos e ponteiros.
"""

from pecas import PECAS, VCC, GND

PLACAS = {
    "RELOGIO": "Relógio, fases, pulsos, passo e instrução",
    "CONTROLE": "Microcódigo, banco e retorno",
    "PC_ROM": "Contador de programa, EEPROMs de programa, barramento e LCD",
    "RAM": "LCD de RAM, registrador B, saída de A e teclado",
    "ALU": "ALU, registrador A e flags",
    "PAINEL": "Teclado (38 teclas com diodos)",
}

# Bits das EEPROMs de microcódigo, na ordem de HW_BITS do emulador
MICROCODIGO = [
    ["RO_N", "AO_N", "LO_N", "BO_N", "AI_N", "II_N", "J_N", "BK_N"],
    ["BI", "CE", "SR_N", "P0", "P1", "P2", "RS2", "RW2"],
]
ENDERECO_MICROCODIGO = ["STEP0", "STEP1", "STEP2", "FLAG_C", "FLAG_Z"] + [f"IR{i}" for i in range(8)] + ["STEP3", GND]

# Posição física das teclas: linha elétrica, coluna elétrica (igual a KEYS do emulador).
# Shift e Fn estão na matriz, nas posições físicas (3,0) e (3,1).
TECLAS = [
    "qwertyuiop", "asdfghjkl\b", "zxcvbnm,.\r",
    ["Shift", "Fn", "Esc", "Espaço", None, None, "←", "↑", "↓", "→"],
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

    def eeprom(ref, placa, enderecos, dados, ce=GND, oe=GND, we=VCC):
        pinos = {f"A{i}": r for i, r in enumerate(enderecos)}
        pinos.update({f"IO{i}": r for i, r in enumerate(dados)})
        chip(ref, "X28C256", placa, **pinos, **{"~CE": ce, "~OE": oe, "~WE": we})

    # ------------------------------------------------------------------
    # RELÓGIO: oscilador, passo, reset, fases, pulsos, passo e IR
    # ------------------------------------------------------------------
    pl = "RELOGIO"
    chip("U1", "74HC14", pl, **{
        "1A": "OSC_C", "1Y": "OSC",            # oscilador RC
        "2A": "STEP_RC", "2Y": "STEP",         # botão de passo, com RC
        "3A": "RST_RC", "3Y": "RESET_N",       # reset ao ligar e pelo botão
        "4A": "E_N", "4Y": "LCD_E",            # E do LCD é ativo em alto
        "5A": "BANK7", "5Y": "CE2_N",          # escolhe a EEPROM nova
        "6A": "E2_N", "6Y": "LCD2_E",          # E do LCD de RAM
    })
    d.add("R1", "R", pl, "3k3", **{"1": "OSC", "2": "OSC_R"})
    d.add("RV1", "R_POT", pl, "100k", **{"1": "OSC_R", "W": "OSC_C", "3": "OSC_C"})
    d.add("C_OSC", "C", pl, "10nF", **{"1": "OSC_C", "2": GND})
    d.add("R2", "R", pl, "100k", **{"1": VCC, "2": "STEP_RC"})
    d.add("SW_PASSO", "SW", pl, "passo", **{"1": "STEP_RC", "2": GND})
    d.add("C_PASSO", "C", pl, "100nF", **{"1": "STEP_RC", "2": GND})
    d.add("SW_RESET", "SW", pl, "reset", **{"1": VCC, "2": "RST_RC"})
    d.add("R3", "R", pl, "10k", **{"1": "RST_RC", "2": GND})
    d.add("C_RESET", "CP", pl, "10uF", **{"+": VCC, "-": "RST_RC"})
    # Chave de modo: o relógio vem do oscilador ou do botão de passo
    d.add("SW_MODO", "SW_SPDT", pl, "auto/passo", A="OSC", C="CLK", B="STEP")
    d.add("R4", "R", pl, "10k", **{"1": "CLK", "2": GND})
    chip("U2", "74HCT74", pl, **{
        "1D": "QB_N", "1CLK": "CLK", "1~PRE": VCC, "1~CLR": "RESET_N", "1Q": "QA", "1~Q": "QA_N",
        "2D": "QA", "2CLK": "CLK", "2~PRE": VCC, "2~CLR": "RESET_N", "2Q": "QB", "2~Q": "QB_N",
    })
    # Pulsos só na fase S1 (QA = 1, QB = 0): código P2 P1 P0 = 1 E, 2 E do LCD de RAM,
    # 3 /WE da EEPROM, 4 L, 5 teclado, 6 buzzer, 7 E da tela gráfica (opcional)
    chip("U3", "74HCT138", pl, **{
        "A": "P0", "B": "P1", "C": "P2", "G1": "QA", "~G2A": "QB", "~G2B": GND,
        "Y0": None, "Y1": "E_N", "Y2": "E2_N", "Y3": "RWE_N", "Y4": "LCLK", "Y5": "KO_N", "Y6": "BZ_N", "Y7": "E3_N",
    })
    # Disco piezo (buzzer passivo): cada BIP é um pulso no Y6 (um clique); num
    # laço vira um tom. O resistor limita a corrente de carga do piezo na saída do 138.
    d.add("BZ1", "BUZZER", pl, "disco piezo 20 mm", **{"+": VCC, "-": "BZ_R"})
    d.add("R7", "R", pl, "1k", **{"1": "BZ_R", "2": "BZ_N"})
    chip("U4", "74HC161", pl, **{
        "~CLR": "RESET_N", "CLK": "QB_N", "A": GND, "B": GND, "C": GND, "D": GND,
        "ENP": VCC, "ENT": VCC, "~LOAD": "SR_N",
        "QA": "STEP0", "QB": "STEP1", "QC": "STEP2", "QD": "STEP3", "RCO": None,
    })
    chip("U5", "74HCT377", pl, **{f"D{i}": f"BUS{i}" for i in range(8)},
         **{f"Q{i}": f"IR{i}" for i in range(8)}, **{"~E": "II_N", "CLK": "RCLK"})

    # ------------------------------------------------------------------
    # CONTROLE: 2 EEPROMs de microcódigo, banco e registrador de retorno
    # ------------------------------------------------------------------
    pl = "CONTROLE"
    for n in range(2):
        eeprom(f"U{6 + n}", pl, ENDERECO_MICROCODIGO, MICROCODIGO[n])
    chip("U8", "74HCT377", pl, **{f"D{i}": f"BUS{i}" for i in range(8)},
         **{f"Q{i}": f"BANK{i}" for i in range(8)}, **{"~E": "BK_N", "CLK": "RCLK"})
    chip("U9", "74HCT574", pl, **{f"D{i}": f"PC{i}" for i in range(8)},
         **{f"Q{i}": f"BUS{i}" for i in range(8)}, **{"~OE": "LO_N", "CLK": "LCLK"})
    # A EEPROM só garante 2,4 V no nível alto, e os chips HC pedem 3,5 V: os
    # pull-ups levam ao +5 V as linhas do microcódigo que vão a chips HC
    # (o 138, os 377 e o 574 são HCT e dispensam)
    d.add("RN2", "R_NET9", pl, "10k", COM=VCC, R0="SR_N", R1="CE", R2="J_N", R3="AO_N",
          R4="BI", R5="BO_N", R6=None, R7=None)

    # ------------------------------------------------------------------
    # PC, EEPROMs DE PROGRAMA, BARRAMENTO E LCD
    # ------------------------------------------------------------------
    pl = "PC_ROM"
    chip("U10", "74HC161", pl, **{
        "~CLR": "RESET_N", "CLK": "PCLK", "~LOAD": "J_N", "ENP": "CE", "ENT": VCC,
        "A": "BUS0", "B": "BUS1", "C": "BUS2", "D": "BUS3",
        "QA": "PC0", "QB": "PC1", "QC": "PC2", "QD": "PC3", "RCO": "PC_RCO",
    })
    chip("U11", "74HC161", pl, **{
        "~CLR": "RESET_N", "CLK": "PCLK", "~LOAD": "J_N", "ENP": "CE", "ENT": "PC_RCO",
        "A": "BUS4", "B": "BUS5", "C": "BUS6", "D": "BUS7",
        "QA": "PC4", "QB": "PC5", "QC": "PC6", "QD": "PC7", "RCO": None,
    })
    # Duas EEPROMs de programa: o bit 7 do banco escolhe o chip (0 = sistema, 1 = nova).
    end = [f"PC{i}" for i in range(8)] + [f"BANK{i}" for i in range(7)]
    bus = [f"BUS{i}" for i in range(8)]
    eeprom("U12", pl, end, bus, ce="BANK7", oe="RO_N", we="RWE_N")
    eeprom("U13", pl, end, bus, ce="CE2_N", oe="RO_N", we="RWE_N")
    d.add("RN1", "R_NET9", pl, "10k", COM=VCC, **{f"R{i}": f"BUS{i}" for i in range(8)})
    d.add("LCD1", "LCD2004", pl, "LCD 20x4", V0="V0", RS="IR0", RW="IR1", E="LCD_E",
          **{f"D{i}": f"BUS{i}" for i in range(8)}, **{"LED+": "BL", "LED-": GND})
    d.add("RV2", "R_POT", pl, "10k", **{"1": VCC, "W": "V0", "3": GND})
    d.add("R5", "R", pl, "47", **{"1": VCC, "2": "BL"})
    # Tela gráfica opcional (ST7920 128x64): mesmos RS, RW e dados da LCD principal; o E vem
    # do Y7 do 74HCT138 (ativo em baixo), invertido por um transistor (as 6 portas do 74HC14
    # estão em uso). Sem a tela no conector, nada muda.
    d.add("Q1", "Q_NPN", pl, "BC547", C="LCD3_E", B="Q1_B", E=GND)
    d.add("R8", "R", pl, "10k", **{"1": "E3_N", "2": "Q1_B"})
    d.add("R9", "R", pl, "10k", **{"1": VCC, "2": "LCD3_E"})
    d.add("LCD3", "LCD12864", pl, "LCD 128x64 ST7920 (opcional)", RS="IR0", RW="IR1", E="LCD3_E",
          **{f"D{i}": f"BUS{i}" for i in range(8)}, PSB=VCC, NC=None, V0=None, VOUT=None,
          **{"~RST": "RESET_N", "LED+": VCC, "LED-": GND})
    d.add("J1", "BORNE2", pl, "5V", **{"+": VCC, "-": GND})
    d.add("C_BULK", "CP", pl, "470uF", **{"+": VCC, "-": GND})

    # ------------------------------------------------------------------
    # LCD DE RAM, REGISTRADOR B, SAÍDA DE A E TECLADO
    # ------------------------------------------------------------------
    pl = "RAM"
    d.add("LCD2", "LCD2004", pl, "LCD 20x4 (RAM)", V0="V0_2", RS="RS2", RW="RW2", E="LCD2_E",
          **{f"D{i}": f"BUS{i}" for i in range(8)}, **{"LED+": "BL2", "LED-": GND})
    d.add("RV3", "R_POT", pl, "10k", **{"1": VCC, "W": "V0_2", "3": GND})
    d.add("R6", "R", pl, "47", **{"1": VCC, "2": "BL2"})
    # B: S1 = S0 = BI carrega o barramento na borda RCLK; BO_N põe B no barramento
    chip("U14", "74HC299", pl, **{f"IO{i}": f"BUS{i}" for i in range(8)},
         **{"S0": "BI", "S1": "BI", "~OE1": "BO_N", "~OE2": GND, "CP": "RCLK", "~MR": "RESET_N",
            "DS0": GND, "DS7": GND, "Q0": None, "Q7": None})
    chip("U15", "74HC541", pl, **{f"A{i}": f"RA{i}" for i in range(8)},
         **{f"Y{i}": f"BUS{i}" for i in range(8)}, **{"~OE1": "AO_N", "~OE2": GND})
    # Teclado: o pulso KO (só em S1) põe em nível baixo a linha escolhida por A0-A2; as colunas
    # vão ao barramento pelas teclas e diodos (os resistores do barramento
    # fazem o nível alto; com o diodo Schottky o nível baixo fica perto de 0,4 V)
    chip("U16", "74LS156", pl, **{
        "A": "RA0", "B": "RA1", "1C": "RA2", "2~C": "RA2", "1~G": "KO_N", "2~G": "KO_N",
        "2Y0": "ROW0", "2Y1": "ROW1", "2Y2": "ROW2", "2Y3": "ROW3",
        "1Y0": "ROW4", "1Y1": "ROW5", "1Y2": "ROW6", "1Y3": "ROW7",
    })

    # Painel de teclas
    pl = "PAINEL"
    for pr, linha in enumerate(TECLAS):
        for pc, tecla in enumerate(linha):
            if tecla is None:
                continue
            er, ec = pr * 2 + (1 if pc >= 5 else 0), pc % 5
            nome = {"\b": "apaga", "\r": "enter"}.get(tecla, tecla)
            # coluna (barramento) → tecla → diodo → linha: duas teclas da mesma
            # linha não ligam dois bits do barramento, e não há teclas fantasmas
            d.add(f"K{pr}{pc}", "SW", pl, nome, **{"1": f"KD{pr}{pc}", "2": f"BUS{ec}"})
            d.add(f"D{pr}{pc}", "DIODO", pl, "BAT43", K=f"ROW{er}", A=f"KD{pr}{pc}")

    # ------------------------------------------------------------------
    # ALU (2 EEPROMs), REGISTRADOR A E FLAGS
    # Baixa: A0-A3 = A[3:0], A4-A7 = barramento[3:0], A8 = C, A9-A12 = operação
    #        (IR0-IR3), A13 = A[4], A14 = Z; D0-D3 = Y[3:0], D4 = CL, D5 = ZL, D6 = XL
    # Alta:  A0-A3 = A[7:4], A4-A7 = barramento[7:4], A8 = CL, A9-A12 = operação,
    #        A13 = ZL, A14 = XL; D0-D3 = Y[7:4], D4 = C novo, D5 = Z novo
    # ------------------------------------------------------------------
    pl = "ALU"
    op = [f"IR{i}" for i in range(4)]
    eeprom("U17", pl, [f"RA{i}" for i in range(4)] + [f"BUS{i}" for i in range(4)] + ["FLAG_C"] + op + ["RA4", "FLAG_Z"],
           [f"Y{i}" for i in range(4)] + ["ALU_CL", "ALU_ZL", "ALU_XL", None])
    eeprom("U18", pl, [f"RA{i}" for i in range(4, 8)] + [f"BUS{i}" for i in range(4, 8)] + ["ALU_CL"] + op + ["ALU_ZL", "ALU_XL"],
           [f"Y{i}" for i in range(4, 8)] + ["ALU_C", "ALU_Z", None, None])
    chip("U19", "74HCT377", pl, **{f"D{i}": f"Y{i}" for i in range(8)},
         **{f"Q{i}": f"RA{i}" for i in range(8)}, **{"~E": "AI_N", "CLK": "RCLK"})
    chip("U20", "74HCT377", pl, D0="ALU_C", D1="ALU_Z", **{f"D{i}": GND for i in range(2, 8)},
         Q0="FLAG_C", Q1="FLAG_Z", **{f"Q{i}": None for i in range(2, 8)},
         **{"~E": "AI_N", "CLK": "RCLK"})

    for placa in (p for p in PLACAS if p != "PAINEL"):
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
