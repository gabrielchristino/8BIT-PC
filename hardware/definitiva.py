#!/usr/bin/env python3
"""Montagem definitiva numa placa padrão ilhada de 20 × 30 cm, gerada de projeto.json.

A placa tem furos a cada 2,54 mm e ilhas isoladas: nada liga sozinho. Cada
fileira de chips tem dois trilhos de fio nu por cima, GND e +5 V, e os
capacitores de desacoplamento ficam em pé entre os dois, no vão antes de cada
chip. Todo o resto é fio rígido (o cabo de rede) de pino a pino, soldado por
baixo. Os chips vão em soquetes; os LCDs e o teclado entram por barras de pinos.

    python definitiva.py            gera ../montagem/definitiva.js e confere
    python definitiva.py --conferir só confere (CI)

Coordenadas: coluna 1 a 118 da esquerda para a direita, linha 1 a 78 de cima
para baixo, com a placa deitada (30 cm na horizontal) e os LCDs atrás (em cima).
Os chips ficam com o chanfro à esquerda: pino 1 embaixo à esquerda.
"""
import json
import math
import random
import sys
from pathlib import Path

from montagem import cor

AQUI = Path(__file__).resolve().parent
LARG, ALT = 118, 78
PASSO_CM = 0.254
ORDEM = ["RELOGIO", "CONTROLE", "PC_ROM", "RAM", "ALU"]   # só para o ponto de partida
VCC, GND = "+5V", "GND"
X_TRILHO = (3, 114)          # trilhos de cada fileira, da coluna 3 à 114
X_LIGA = {GND: 3, VCC: 5}    # onde os trilhos de fileiras vizinhas se ligam
LARGO = {"X28C256"}          # DIP de 600 mil (6 furos entre as fileiras de pinos)
NFIL, Y0, ALT_FIL = 3, 6, 13  # fileiras de chips: quantas, onde começa a primeira e a altura de cada
X0_CHIPS = 9                 # coluna do primeiro capacitor de cada fileira
# Teclado: chaves tácteis de 12 × 12 mm a cada 8 furos (20,3 mm), 4 fileiras de 10,
# na parte de baixo da placa. Fileiras deslocadas como num teclado de verdade.
TEC_Y = (47, 55, 63, 71)     # linha das pernas de cima de cada fileira de teclas
TEC_X0, TEC_PASSO = 21, 8
TEC_DESLOCA = (0, 2, 4, 0)
# LCD 20x4: placa de 98 × 60 mm, com o pino 1 da barra a cerca de 10 mm da borda esquerda
# e 2,5 mm da de cima (confira no seu). A tela fica por cima, bem em cima da sua barra de
# pinos na placa, sobre apoios impressos em 3D: nada é furado.
LCD_LARG, LCD_ALT = 98 / 2.54, 60 / 2.54
LCD_PINO1 = (10 / 2.54, 2.5 / 2.54)
# Etapas de montagem: cada uma é soldada e testada antes da seguinte. Os fios de
# cada rede são escolhidos de modo que as peças já soldadas fiquem ligadas entre
# si, sem depender de uma peça de etapa futura.
ETAPAS = [
    ("Alimentação", ["J1", "C_BULK"],
     "Sem nenhum chip. Ligue a fonte e meça 5 V em cada soquete: o pino de cima à esquerda é o +5 V e o "
     "de baixo à direita é o GND. Com a fonte desligada, não pode haver continuidade entre +5 V e GND."),
    ("Relógio", ["U1", "U2", "R1", "RV1", "C_OSC", "R2", "SW_PASSO", "C_PASSO", "SW_RESET", "R3", "C_RESET",
                 "SW_MODO", "R4"],
     "Encaixe só U1 e U2. Chave em \"passo\": aperte reset e as fases QA e QB (U2 pinos 5 e 9) ficam "
     "apagadas na sonda. Cada aperto do botão de passo avança QA QB em 00 → 10 → 11 → 01 → 00. Em \"auto\", "
     "com o potenciômetro no máximo, a sonda em QA pisca ou fica meio acesa."),
    ("Controle", ["U3", "U4", "U5", "U6", "U7", "U8", "U9", "RN1", "RN2"],
     "Encaixe U3 a U9 (as EEPROMs já gravadas). Sem as EEPROMs de programa, o barramento fica em 0xFF pelos "
     "pull-ups da RN1: toda instrução lida é 0xFF, que só passa adiante. Em \"passo\", o contador de passo "
     "(U4 pinos 14 e 13) vai a 1 e volta a 0. Com 8 LEDs no barramento, todos ficam acesos."),
    ("Programa e LCD principal", ["U10", "U11", "U12", "U13", "J_LCD1", "RV2", "R5"],
     "Encaixe U10 a U13 e ligue o LCD principal. Em \"passo\", com reset, o contador de programa (U10/U11 "
     "pinos 14 a 11) começa em 0 e segue os mesmos valores do emulador (cada Pulso do emulador são 4 "
     "apertos). Ajuste o contraste até ver os quadradinhos."),
    ("RAM, registradores e ALU", ["J_LCD2", "RV3", "R6", "U14", "U15", "U16", "U17", "U18", "U19", "U20"],
     "Encaixe o resto dos chips e ligue o LCD de RAM. Em \"auto\", aperte reset: aparece o menu e, no LCD "
     "de RAM, os 8 caracteres das variáveis do sistema no fim da linha 4."),
    ("Teclado", [],
     "Solde as chaves e os diodos. No menu, as setas movem a seleção. Rode o Teste da RAM e a Calculadora."),
]
PESO_RUA = 3                 # quanto pesa dividir uma rua com outro fio (em furos de fio)
CUSTO_PASSAGEM = 2           # quanto pesa um fio por cima (as duas pontes de solda)
PESO_FILEIRA = 150           # custo de usar mais uma fileira (em furos de fio)
SOQUETE = {14: "MAC14", 16: "MAC16", 20: "MAC20", 28: "CPT28 largo"}
# Peças de dois ou mais terminais em linha: distância entre pinos (em furos)
PASSO = {"R": 4, "C": 2, "CP": 1, "R_POT": 1, "R_NET9": 1, "SW": 3, "SW_SPDT": 1, "BORNE2": 2}
ORDEM_PINOS = {"R": ["1", "2"], "C": ["1", "2"], "CP": ["+", "-"], "R_POT": ["1", "W", "3"],
               "R_NET9": ["COM"] + [f"R{i}" for i in range(8)], "SW": ["1", "2"],
               "SW_SPDT": ["A", "C", "B"], "BORNE2": ["+", "-"]}


class Placa:
    def __init__(self, d):
        self.d = d
        self.tipos = d["tipos"]
        self.pecas = []      # {ref, tipo, valor, fileira, pinos: {pino: [x, y]}, caixa, ...}
        self.fios = []
        self.fileiras = []
        self.ocupado = {}    # (x, y) → "REF:pino"
        self.redes = {}      # (x, y) → rede de quem está no furo

    # ---------- posições ----------
    def poe(self, ref, pino, x, y, rede, junto=False):
        assert 0 <= x < LARG and 0 <= y < ALT, (ref, pino, x, y)
        k = (x, y)
        if junto:      # soldado direto num pino que já está ali (o diodo no pino do switch)
            assert self.redes.get(k) == rede, (ref, pino, k)
            return [x, y]
        if k in self.ocupado and not self.no_trilho(k):
            raise SystemExit(f"furo ({x + 1}, {y + 1}) ocupado por {self.ocupado[k]} e {ref}:{pino}")
        self.ocupado.setdefault(k, f"{ref}:{pino}")
        if rede:
            self.redes[k] = rede
        return [x, y]

    def no_trilho(self, k):
        x, y = k
        return any(t["y"] == y and X_TRILHO[0] <= x <= X_TRILHO[1] for f in self.fileiras for t in f["trilhos"])

    def dip(self, p, x, y, fil):
        t = self.tipos[p["peca"]]
        n = len(t["pinos"])
        w = 6 if p["peca"] in LARGO else 3
        pinos = {}
        for num in range(1, n + 1):
            if num <= n // 2:
                px, py = x + num - 1, y + w
            else:
                px, py = x + n - num, y
            pinos[str(num)] = self.poe(p["ref"], num, px, py, p["redes"].get(str(num)))
        nomes = {str(a): b for a, b, _ in t["pinos"]}
        self.pecas.append({"ref": p["ref"], "tipo": p["peca"], "valor": p["valor"], "fileira": fil, "forma": "dip",
                           "caixa": [x, y, n // 2 - 1, w], "pinos": pinos, "nomes": nomes,
                           "soquete": SOQUETE[n]})
        return n // 2

    def linha(self, p, x, y, fil, pinos_ordem=None, forma=None):
        tipo = p["peca"]
        ordem = pinos_ordem or ORDEM_PINOS[tipo]
        passo = PASSO.get(tipo, 1)
        num = {nm: str(n) for n, nm, _ in self.tipos[tipo]["pinos"]}
        pinos = {}
        for i, nome in enumerate(ordem):
            k = num[nome]
            pinos[k] = self.poe(p["ref"], k, x + i * passo, y, p["redes"].get(k))
        self.pecas.append({"ref": p["ref"], "tipo": tipo, "valor": p["valor"], "fileira": fil, "forma": forma or tipo,
                           "caixa": [x, y, (len(ordem) - 1) * passo, 0], "pinos": pinos,
                           "nomes": {num[nm]: nm for nm in ordem}})
        return (len(ordem) - 1) * passo + 1

    def em_pe(self, p, x, y0, fil):
        """Capacitor em pé entre os trilhos: perna no GND (y0) e no +5 V (y0 + 2)."""
        r = p["redes"]
        pos = {"GND": y0, "+5V": y0 + 2}
        pinos = {k: self.poe(p["ref"], k, x, pos[v], v) for k, v in r.items()}
        self.pecas.append({"ref": p["ref"], "tipo": p["peca"], "valor": p["valor"], "fileira": fil, "forma": "desac",
                           "caixa": [x, y0, 0, 2], "pinos": pinos, "nomes": {k: k for k in r}})

    # ---------- arranjo ----------
    def montar(self):
        self.teclado()
        pecas = [p for p in self.d["pecas"] if p["placa"] != "PAINEL"]
        desac = [p for p in pecas if p["peca"] in ("C", "CP") and set(p["redes"].values()) == {VCC, GND}]
        chips = [p for p in pecas if p["peca"] in self.dips()]
        outras = [p for p in pecas if p not in desac and p not in chips and p["peca"] != "LCD2004"]
        self.conectores()
        fixos = {}
        for q in self.pecas:
            for xy in q["pinos"].values():
                r = self.redes.get(tuple(xy))
                if r and r not in (VCC, GND):
                    fixos.setdefault(r, []).append(tuple(xy))
        filas = self.otimiza(chips, fixos)
        grandes = [c for c in desac if c["peca"] == "CP"]
        pequenos = [c for c in desac if c["peca"] == "C"]
        for i, fila in enumerate(filas):
            if not fila:
                continue
            y0 = Y0 + ALT_FIL * i
            fid = f"F{len(self.fileiras) + 1}"
            self.fileiras.append({"id": fid, "nome": ", ".join(c["ref"] for c in fila), "y0": y0,
                                  "trilhos": [{"rede": GND, "y": y0}, {"rede": VCC, "y": y0 + 2}], "altura": ALT_FIL})
            # capacitores eletrolíticos no começo das fileiras, divididos por igual
            resta = sum(1 for f in filas[i:] if f)
            for k in range(-(-len(grandes) // resta)):
                self.em_pe(grandes.pop(0), 6 + k, y0, fid)
            for c, x in zip(fila, self.xs(fila)):
                self.em_pe(pequenos.pop(0), x - 2, y0, fid)
                self.dip(c, x, y0 + 4, fid)
        if grandes or pequenos:
            raise SystemExit("sobraram capacitores: " + str([c["ref"] for c in grandes + pequenos]))
        self.coloca_outras(outras)
        self.telas()

    def telas(self):
        """Contorno de cada LCD, com a barra de pinos dele bem em cima da barra da placa,
        e as peças que ficam embaixo (para a altura dos apoios)."""
        self.lcds = []
        for lcd in ("LCD1", "LCD2"):
            j = next(q for q in self.pecas if q["ref"] == "J_" + lcd)
            x, y = j["caixa"][0] - LCD_PINO1[0], j["caixa"][1] - LCD_PINO1[1]
            embaixo = [q["ref"] for q in self.pecas if q["forma"] in ("dip", "desac", "linha")
                       and x < q["caixa"][0] + q["caixa"][2] and q["caixa"][0] < x + LCD_LARG
                       and y < q["caixa"][1] + q["caixa"][3] and q["caixa"][1] < y + LCD_ALT]
            self.lcds.append({"ref": lcd, "caixa": [round(x, 2), round(y, 2), round(LCD_LARG, 2), round(LCD_ALT, 2)],
                              "embaixo": embaixo, "apoios": self.apoios(x, y)})

    def apoios(self, x, y):
        """Para cada canto da tela, o ponto livre mais perto (dentro do contorno) onde o pé de
        um apoio pode encostar na placa: longe de pinos, de trilhos e do corpo das peças."""
        trilhos = [t["y"] for f in self.fileiras for t in f["trilhos"]]
        caixas = [(q["caixa"][0] - 0.6, q["caixa"][1] - 0.6, q["caixa"][0] + q["caixa"][2] + 0.6,
                   q["caixa"][1] + q["caixa"][3] + 0.6) for q in self.pecas if q["forma"] in ("dip", "linha", "desac")]
        furos = list(self.ocupado)

        def livre(px, py):
            return (all(abs(py - t) >= 1 for t in trilhos)
                    and not any(a <= px <= c and b <= py <= d for a, b, c, d in caixas)
                    and all((fx - px) ** 2 + (fy - py) ** 2 >= 1.2 ** 2 for fx, fy in furos))

        pts = []
        m = 2.5 / 2.54
        for cx, cy in ((x + m, y + m), (x + LCD_LARG - m, y + m), (x + m, y + LCD_ALT - m), (x + LCD_LARG - m, y + LCD_ALT - m)):
            cand = [(abs(px - cx) + abs(py - cy), px, py)
                    for px in [x + 0.5 + i / 2 for i in range(int(2 * LCD_LARG) - 1)]
                    for py in [y + 0.5 + k / 2 for k in range(int(2 * LCD_ALT) - 1)]
                    if livre(px, py)]
            _, px, py = min(cand)
            pts.append([round(px, 2), round(py, 2)])
        return pts

    def larg(self, c):
        return len(self.tipos[c["peca"]]["pinos"]) // 2

    def xs(self, fila):
        """Coluna de cada chip da fileira: espalhados por igual, com o capacitor antes de cada um."""
        if not fila:
            return []
        total = sum(self.larg(c) + 2 for c in fila)
        folga = max(3, min(10, (X_TRILHO[1] - 1 - X0_CHIPS - total) // len(fila)))
        out, x = [], X0_CHIPS
        for c in fila:
            out.append(x + 2)
            x += 2 + self.larg(c) + folga
        return out

    def cabe(self, fila):
        return X0_CHIPS + sum(self.larg(c) + 5 for c in fila) - 3 <= X_TRILHO[1] - 1

    def otimiza(self, chips, fixos):
        """Recozimento simulado: troca chips de lugar até os fios ficarem curtos.

        O custo é, para cada rede de sinal, a soma da largura e da altura da
        caixa que contém os seus pinos (uma boa estimativa do fio que ela
        pede). A semente é fixa: o resultado é sempre o mesmo.
        """
        pinos = {}
        for c in chips:
            n = len(self.tipos[c["peca"]]["pinos"])
            w = 6 if c["peca"] in LARGO else 3
            lst = []
            for num in range(1, n + 1):
                r = c["redes"].get(str(num))
                if r and r not in (VCC, GND):
                    lst.append(((num - 1, w) if num <= n // 2 else (n - num, 0), r))
            pinos[c["ref"]] = lst

        def custo(filas):
            pts = {r: list(v) for r, v in fixos.items()}
            for i, fila in enumerate(filas):
                yt = Y0 + ALT_FIL * i + 4
                for c, x in zip(fila, self.xs(fila)):
                    for (ox, oy), r in pinos[c["ref"]]:
                        pts.setdefault(r, []).append((x + ox, yt + oy))
            t = PESO_FILEIRA * sum(1 for f in filas if f)   # cada fileira a mais pede trilhos e soldas
            for v in pts.values():
                if len(v) > 1:
                    xs = [a for a, _ in v]
                    ys = [b for _, b in v]
                    t += max(xs) - min(xs) + max(ys) - min(ys)
            return t

        # começo: a ordem das protoboards
        filas = [[] for _ in range(NFIL)]
        for c in sorted(chips, key=lambda c: (-self.larg(c), ORDEM.index(c["placa"]), c["ref"])):
            fila = min(filas, key=lambda f: sum(self.larg(q) + 5 for q in f))
            if not self.cabe(fila + [c]):
                raise SystemExit(f"{c['ref']} não cabe em {NFIL} fileiras")
            fila.append(c)
        self.custo_inicial = custo(filas)
        inicio = [list(f) for f in filas]
        resultados = [self.recoze(inicio, custo, semente) for semente in (74, 1, 2, 3)]
        self.custo_final, guarda = min(resultados, key=lambda r: r[0])
        return guarda

    def recoze(self, filas, custo, semente):
        rnd = random.Random(semente)
        atual = melhor = custo(filas)
        guarda = [list(f) for f in filas]
        passos = 24000
        for k in range(passos):
            temp = 40 * (0.01 ** (k / passos))
            nova = [list(f) for f in filas]
            if rnd.random() < 0.5:
                a, b = rnd.randrange(NFIL), rnd.randrange(NFIL)
                if not nova[a] or not nova[b]:
                    continue
                ia, ib = rnd.randrange(len(nova[a])), rnd.randrange(len(nova[b]))
                nova[a][ia], nova[b][ib] = nova[b][ib], nova[a][ia]
            else:
                a = rnd.randrange(NFIL)
                if not nova[a]:
                    continue
                c = nova[a].pop(rnd.randrange(len(nova[a])))
                b = rnd.randrange(NFIL)
                nova[b].insert(rnd.randrange(len(nova[b]) + 1), c)
            if not all(self.cabe(f) for f in nova):
                continue
            c2 = custo(nova)
            if c2 <= atual or rnd.random() < math.exp((atual - c2) / temp):
                filas, atual = nova, c2
                if c2 < melhor:
                    melhor, guarda = c2, [list(f) for f in nova]
        return melhor, guarda

    def coloca_outras(self, outras):
        """Resistores, trimpots, chaves e redes resistivas na linha livre de baixo de
        cada fileira, o mais perto possível dos pinos que eles ligam."""
        livres = {}
        for i, f in enumerate(self.fileiras):
            livres[f["y0"] + ALT_FIL - 2] = [X_TRILHO[0] + 1, X_TRILHO[1] - 1]
        usados = {y: [] for y in livres}
        for p in sorted(outras, key=lambda p: -len(ORDEM_PINOS[p["peca"]])):
            alvo = []
            for q in self.pecas:
                for xy in q["pinos"].values():
                    r = self.redes.get(tuple(xy))
                    if r and r not in (VCC, GND) and r in p["redes"].values():
                        alvo.append(xy)
            tx = sum(a for a, _ in alvo) / len(alvo) if alvo else 60
            ty = sum(b for _, b in alvo) / len(alvo) if alvo else 40
            larg = (len(ORDEM_PINOS[p["peca"]]) - 1) * PASSO.get(p["peca"], 1) + 1
            opcoes = []
            for y, (x0, x1) in livres.items():
                for x in range(x0, x1 - larg + 2):
                    if all(x + larg + 1 <= a or b + 1 <= x for a, b in usados[y]):
                        opcoes.append((abs(x + larg / 2 - tx) + 1.5 * abs(y - ty), x, y))
            if not opcoes:
                raise SystemExit(f"{p['ref']} não coube na placa")
            _, x, y = min(opcoes)
            usados[y].append((x, x + larg - 1))
            fid = next(f["id"] for f in self.fileiras if f["y0"] <= y < f["y0"] + ALT_FIL)
            self.linha(p, x, y, fid)

    def dips(self):
        return {k for k, t in self.tipos.items() if any(n == 1 for n, *_ in t["pinos"]) and t.get("colunas", 0) > 0}

    def conectores(self):
        """Barras de pinos dos dois LCDs, atrás (em cima)."""
        for lcd, x in (("LCD1", 20), ("LCD2", 74)):
            p = next(q for q in self.d["pecas"] if q["ref"] == lcd)
            ordem = [str(n) for n, *_ in self.tipos["LCD2004"]["pinos"]]
            nomes = {str(n): nm for n, nm, _ in self.tipos["LCD2004"]["pinos"]}
            pinos = {k: self.poe("J_" + lcd, k, x + i, 2, p["redes"].get(k)) for i, k in enumerate(ordem)}
            self.pecas.append({"ref": "J_" + lcd, "tipo": "barra", "valor": "barra de pinos 1×16", "fileira": None,
                               "forma": "barra", "caixa": [x, 2, 15, 0], "pinos": pinos, "nomes": nomes, "liga": lcd})

    def teclado(self):
        """38 chaves tácteis de 12 × 12 mm, montadas como um teclado feito à mão.

        A chave tem 4 pernas, a 12,5 × 5 mm: cai na furação como 5 × 2 furos. As
        duas pernas de cima são ligadas por dentro (coluna, BUS) e as duas de
        baixo também (lado do diodo). O diodo fica por baixo da placa: o anodo é
        soldado direto na perna de baixo à esquerda da chave, e a perna do
        catodo, dobrada na horizontal, emenda na do diodo vizinho e forma a barra
        da linha. Cada fileira tem duas barras (as 5 teclas da esquerda e as 5 da
        direita são linhas diferentes). As colunas são fios encapados.
        """
        por_ref = {p["ref"]: p for p in self.d["pecas"]}
        self.barras = []
        for lin, y in enumerate(TEC_Y):
            metades = {}
            for col in range(10):
                ref = f"K{lin}{col}"
                if ref not in por_ref:
                    continue
                k, dd = por_ref[ref], por_ref["D" + ref[1:]]
                c = 4 if k["valor"] == "Espaço" else col
                x = TEC_X0 + TEC_DESLOCA[lin] + TEC_PASSO * c
                pinos = {"2": self.poe(ref, "2", x + 5, y, k["redes"]["2"]),
                         "1": self.poe(ref, "1", x, y + 2, k["redes"]["1"])}
                self.poe(ref, "2b", x, y, None)          # as outras duas pernas (ligadas por dentro)
                self.poe(ref, "1b", x + 5, y + 2, None)
                self.pecas.append({"ref": ref, "tipo": "SW", "valor": k["valor"], "fileira": "TEC", "forma": "tecla",
                                   "caixa": [x, y, 5, 2], "centro": [x + 2.5, y + 1], "pinos": pinos,
                                   "pernas": [[x, y], [x + 5, y], [x, y + 2], [x + 5, y + 2]],
                                   "nomes": {"1": "diodo", "2": "coluna"}})
                pd = {"2": self.poe(dd["ref"], "2", x, y + 2, dd["redes"]["2"], junto=True),
                      "1": self.poe(dd["ref"], "1", x, y + 4, dd["redes"]["1"])}
                self.pecas.append({"ref": dd["ref"], "tipo": "DIODO", "valor": dd["valor"], "fileira": "TEC",
                                   "forma": "diodo", "caixa": [x, y + 2, 0, 2], "pinos": pd,
                                   "nomes": {"1": "catodo", "2": "anodo"}, "tecla": k["valor"]})
                metades.setdefault(dd["redes"]["1"], []).append((x, y + 4))
            for rede, pts in metades.items():
                self.barras.append({"rede": rede, "pontos": sorted(pts)})

    # ---------- fios ----------
    def ligar(self):
        pontos = {}
        for p in self.pecas:
            for pino, xy in p["pinos"].items():
                rede = self.redes.get(tuple(xy))
                if rede:
                    pontos.setdefault(rede, []).append((tuple(xy), p["ref"], pino))
        self.grupo = {}
        for br in getattr(self, "barras", []):
            pts = br["pontos"]
            for p, q in zip(pts, pts[1:]):
                self.fio(p, q, br["rede"], "barra")
            for p in pts:
                self.grupo[p] = pts
        for rede in sorted(pontos, key=lambda r: (r in (VCC, GND), r)):
            if rede in (VCC, GND):
                self.ligar_energia(rede, pontos[rede])
            else:
                self.arvore(rede, pontos[rede])
        # trilhos de fileiras vizinhas
        for a, b in zip(self.fileiras, self.fileiras[1:]):
            for t in a["trilhos"]:
                yb = next(u["y"] for u in b["trilhos"] if u["rede"] == t["rede"])
                x = X_LIGA[t["rede"]]
                self.fio((x, t["y"]), (x, yb), t["rede"], "trilhos")

    def arvore(self, rede, pts):
        """Árvore geradora mínima (distância em furos, em L): um fio por aresta."""
        vistos = {}
        for p in sorted(pts):
            vistos.setdefault(p[0], p)
        pts = list(vistos.values())
        if len(pts) < 2:
            return
        # Prim por etapa: primeiro liga entre si as peças da etapa mais cedo, depois
        # cada etapa só acrescenta fios até o que já está soldado.
        pts.sort(key=lambda p: (self.etapa(p[1]), p))
        dentro = [pts[0]]
        fora = pts[1:]
        for c in [c for c in fora if c[0] in self.grupo.get(pts[0][0], ())]:
            dentro.append(c)
            fora.remove(c)
        while fora:
            e = min(self.etapa(p[1]) for p in fora)
            cand = [b for b in fora if self.etapa(b[1]) == e]
            a, b = min(((a, b) for a in dentro for b in cand), key=lambda ab: self.dist(ab[0][0], ab[1][0]))
            self.fio(a[0], b[0], rede, "sinal")
            # uma barra de diodos já liga todos os seus pontos: entram juntos, sem fio
            for c in [c for c in fora if c[0] in self.grupo.get(b[0], ())] or [b]:
                dentro.append(c)
                fora.remove(c)

    def ligar_energia(self, rede, pts):
        trilhos = [(f, t) for f in self.fileiras for t in f["trilhos"] if t["rede"] == rede]
        for xy, ref, pino in pts:
            if self.no_trilho(xy):
                continue
            # trilho mais perto: mesma coluna, se der
            f, t = min(trilhos, key=lambda ft: abs(ft[1]["y"] - xy[1]))
            x = min(max(xy[0], X_TRILHO[0]), X_TRILHO[1])
            alvo = (x, t["y"])
            if alvo in self.ocupado and self.ocupado[alvo].split(":")[0] != "trilho":
                # perna de capacitor no caminho: o furo vizinho do trilho serve
                alvo = next((x + d, t["y"]) for d in (1, -1, 2, -2) if (x + d, t["y"]) not in self.ocupado)
            self.fio(xy, alvo, rede, "alimentação")

    # ---------- etapas ----------
    def etapa(self, ref):
        if ref.startswith("trilho"):
            return 1
        if ref[0] in "KD" and ref[1:].isdigit():
            return len(ETAPAS)
        for i, (_, refs, _) in enumerate(ETAPAS, 1):
            if ref in refs:
                return i
        p = next((p for p in self.pecas if p["ref"] == ref), None)
        if p and p["forma"] == "desac":
            return 1
        raise SystemExit(f"{ref} não está em nenhuma etapa")

    def etapa_ponto(self, xy):
        q = self.ocupado.get(tuple(xy))
        return self.etapa(q.split(":")[0]) if q else 1

    # ---------- caminho dos fios ----------
    def rotear(self):
        """Dá a cada fio um caminho só de trechos horizontais e verticais, por cima ou
        por baixo da placa ("duas camadas").

        Os trechos correm pelas "ruas" entre os furos (meio furo ao lado), para
        nunca passar por cima de outro pino; fios que dividem a mesma rua ganham
        faixas lado a lado. Por baixo, o fio vai de pino a pino. Por cima, ele
        não pode passar sobre soquetes, peças ou chaves: entra num furo livre ao
        lado de cada pino e, por baixo, é soldado no pino vizinho (uma ponte de
        solda). Cada fio de sinal fica na camada em que sai mais curto e menos
        embolado; os de alimentação, as barras do teclado e as colunas dele
        ficam por baixo.
        """
        ruas = {"baixo": {}, "cima": {}}
        FAIXAS = (0, 0.14, -0.14, 0.28, -0.28, 0.4, -0.4)
        usados = set(self.ocupado)          # furos com peça ou já usados como passagem
        trilhos = {t["y"] for f in self.fileiras for t in f["trilhos"]}
        barras = {(x, p[1]) for br in getattr(self, "barras", []) for p, q in zip(br["pontos"], br["pontos"][1:])
                  for x in range(int(p[0]), int(q[0]) + 1)}
        corpos = []
        for q in self.pecas:
            x, y, w, h = q["caixa"]
            if q["forma"] == "dip":
                corpos.append((x - 0.6, y - 0.6, x + w + 0.6, y + h + 0.6))
            elif q["forma"] in ("linha", "barra"):
                corpos.append((x - 0.6, y - 0.6, x + w + 0.6, y + 0.6))
            elif q["forma"] == "desac":
                corpos.append((x - 0.6, y - 0.3, x + 0.6, y + h + 0.3))
            elif q["forma"] == "tecla":
                cx, cy = q["centro"]
                corpos.append((cx - 2.5, cy - 2.5, cx + 2.5, cy + 2.5))
        for l in getattr(self, "lcds", []):
            for ax, ay in l["apoios"]:
                corpos.append((ax - 0.8, ay - 0.8, ax + 0.8, ay + 0.8))

        def conflitos(cam, chave, lo, hi):
            return sum(1 for a, b, _ in ruas[cam].get(chave, ()) if a < hi + 0.3 and lo < b + 0.3)

        def faixa(cam, chave, lo, hi):
            usadas = {f for a, b, f in ruas[cam].get(chave, ()) if a < hi + 0.3 and lo < b + 0.3}
            f = next((f for f in FAIXAS if f not in usadas), 0)
            ruas[cam].setdefault(chave, []).append((lo, hi, f))
            return f

        def bate(p, q):
            """Quantos corpos de peça (por cima) o trecho reto p–q atravessa."""
            x0, x1 = sorted((p[0], q[0]))
            y0, y1 = sorted((p[1], q[1]))
            return sum(1 for a, b, c, d in corpos if x0 < c and a < x1 and y0 < d and b < y1
                       or (x0 == x1 and a < x0 < c and y0 < d and b < y1) or (y0 == y1 and b < y0 < d and x0 < c and a < x1))

        def livre(a, b):
            (ax, ay), (bx, by) = a, b
            if ax == bx:
                return all((ax, y) not in usados for y in range(int(min(ay, by)) + 1, int(max(ay, by))))
            if ay == by:
                return all((x, ay) not in usados for x in range(int(min(ax, bx)) + 1, int(max(ax, bx))))
            return False

        def lados(x):
            return [math.floor(x) + 0.5, math.ceil(x) - 0.5] if x != int(x) else [x + 0.5, x - 0.5]

        def melhor_caminho(cam, a, b):
            melhor = None
            for xa in lados(a[0]):
                for xb in ([xa] if b[0] == a[0] else lados(b[0])):
                    lo_x, hi_x = sorted((xa, xb))
                    for k in range(math.floor(min(a[1], b[1])) - 6, math.ceil(max(a[1], b[1])) + 6):
                        y = k + 0.5
                        if not 0 <= y < ALT - 1:
                            continue
                        custo = (abs(y - a[1]) + abs(y - b[1]) + abs(xa - xb)
                                 + PESO_RUA * (3 * conflitos(cam, ("h", y), lo_x, hi_x)
                                              + conflitos(cam, ("v", xa), *sorted((a[1], y)))
                                              + conflitos(cam, ("v", xb), *sorted((b[1], y)))))
                        if cam == "cima":
                            trechos = [(a, (xa, a[1])), ((xa, a[1]), (xa, y)), ((xa, y), (xb, y)),
                                       ((xb, y), (xb, b[1])), ((xb, b[1]), b)]
                            custo += 500 * sum(bate(p, q) for p, q in trechos)
                        if melhor is None or custo < melhor[0]:
                            melhor = (custo, y, xa, xb)
            return melhor

        def passagem(pino, outro):
            """Furo livre vizinho do pino, por onde o fio de cima desce."""
            px, py = pino
            cand = []
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    v = (px + dx, py + dy)
                    if (dx or dy) and v not in usados and v not in barras and 0 < v[0] < LARG - 1 and 0 < v[1] < ALT - 1 \
                            and not (v[1] in trilhos and X_TRILHO[0] <= v[0] <= X_TRILHO[1]) \
                            and not any(a < v[0] < c and b < v[1] < d for a, b, c, d in corpos):
                        cand.append((abs(dx) + abs(dy), self.dist(v, outro), v))
            return min(cand)[2] if cand else None

        def grava(cam, a, b, y, xa, xb):
            lo_x, hi_x = sorted((xa, xb))
            oy = faixa(cam, ("h", y), lo_x, hi_x)
            ox1 = faixa(cam, ("v", xa), *sorted((a[1], y)))
            ox2 = ox1 if xb == xa else faixa(cam, ("v", xb), *sorted((b[1], y)))
            pts = [a, (xa + ox1, a[1]), (xa + ox1, y + oy), (xb + ox2, y + oy), (xb + ox2, b[1]), b]
            limpo = [list(pts[0])]
            for q in pts[1:]:
                if tuple(limpo[-1]) != q:
                    limpo.append([round(q[0], 2), round(q[1], 2)])
            return limpo

        def ordem(f):
            (ax, ay), (bx, by) = f["de"], f["para"]
            return (f["porque"] == "sinal", -abs(ax - bx) - abs(ay - by))

        for f in sorted(self.fios, key=ordem):
            a, b = tuple(f["de"]), tuple(f["para"])
            f["camada"] = "baixo"
            if livre(a, b) and (a[0] == b[0] or a[1] == b[1]):
                eixo = ("v", a[0]) if a[0] == b[0] else ("h", a[1])
                lo, hi = sorted((a[1], b[1]) if a[0] == b[0] else (a[0], b[0]))
                ruas["baixo"].setdefault(eixo, []).append((lo, hi, 0))
                f["caminho"] = [list(a), list(b)]
                continue
            mb = melhor_caminho("baixo", a, b)
            mc = None
            teclado = max(self.etapa_ponto(a), self.etapa_ponto(b)) == len(ETAPAS)
            if f["porque"] == "sinal" and not teclado:
                va, vb = passagem(a, b), passagem(b, a)
                if va and vb and va != vb:
                    mc = melhor_caminho("cima", va, vb)
                    if mc and (mc[0] >= 500 or mc[0] + CUSTO_PASSAGEM >= mb[0]):
                        mc = None
            if mc:
                _, y, xa, xb = mc
                usados.update((va, vb))
                f["camada"], f["passagens"] = "cima", [list(va), list(vb)]
                f["caminho"] = grava("cima", va, vb, y, xa, xb)
            else:
                _, y, xa, xb = mb
                f["caminho"] = grava("baixo", a, b, y, xa, xb)

    @staticmethod
    def dist(a, b):
        return abs(a[0] - b[0]) + abs(a[1] - b[1])

    def fio(self, a, b, rede, porque):
        self.fios.append({"de": list(a), "para": list(b), "rede": rede, "cor": cor(rede), "porque": porque})

    # ---------- conferência ----------
    def conferir(self):
        pai = {}

        def ach(k):
            pai.setdefault(k, k)
            while pai[k] != k:
                pai[k] = pai[pai[k]]
                k = pai[k]
            return k

        def une(a, b):
            pai[ach(a)] = ach(b)

        for f in self.fileiras:
            for t in f["trilhos"]:
                for x in range(X_TRILHO[0], X_TRILHO[1]):
                    une((x, t["y"]), (x + 1, t["y"]))
        for w in self.fios:
            une(tuple(w["de"]), tuple(w["para"]))
        erros = []
        grupo_rede = {}
        rede_grupo = {}
        for p in self.pecas:
            for pino, xy in p["pinos"].items():
                rede = self.redes.get(tuple(xy))
                if not rede:
                    continue
                g = ach(tuple(xy))
                if grupo_rede.setdefault(g, rede) != rede:
                    erros.append(f"{p['ref']}:{pino} junta {rede} com {grupo_rede[g]}")
                rede_grupo.setdefault(rede, set()).add(g)
        for rede, gs in rede_grupo.items():
            if len(gs) > 1:
                erros.append(f"rede {rede} partida em {len(gs)} pedaços")
        # todo pino do esquema está na placa, com a mesma rede
        na_placa = {(p["ref"], pino): self.redes.get(tuple(xy)) for p in self.pecas for pino, xy in p["pinos"].items()}
        for p in self.d["pecas"]:
            ref = "J_" + p["ref"] if p["peca"] == "LCD2004" else p["ref"]
            for pino, rede in p["redes"].items():
                if na_placa.get((ref, pino)) != rede:
                    erros.append(f"{p['ref']}:{pino} deveria estar em {rede}")
        return erros

    def conferir_etapas(self):
        """Em cada etapa, as peças já soldadas ficam ligadas só com os fios daquela
        etapa e das anteriores: dá para testar sem as peças que ainda faltam."""
        erros = []
        for s in range(1, len(ETAPAS) + 1):
            pai = {}

            def ach(k):
                pai.setdefault(k, k)
                while pai[k] != k:
                    pai[k] = pai[pai[k]]
                    k = pai[k]
                return k

            for f in self.fileiras:
                for t in f["trilhos"]:
                    for x in range(X_TRILHO[0], X_TRILHO[1]):
                        pai[ach((x, t["y"]))] = ach((x + 1, t["y"]))
            for w in self.fios:
                e = 1 if w["porque"] in ("alimentação", "trilhos") else max(self.etapa_ponto(w["de"]), self.etapa_ponto(w["para"]))
                if e <= s:
                    pai[ach(tuple(w["de"]))] = ach(tuple(w["para"]))
            grupos = {}
            for p in self.pecas:
                if self.etapa(p["ref"]) > s:
                    continue
                for xy in p["pinos"].values():
                    r = self.redes.get(tuple(xy))
                    if r:
                        grupos.setdefault(r, set()).add(ach(tuple(xy)))
            for r, g in grupos.items():
                if len(g) > 1:
                    erros.append(f"etapa {s} ({ETAPAS[s - 1][0]}): a rede {r} fica partida até a etapa seguinte")
        return erros

    # ---------- saída ----------
    def texto(self, xy):
        q = self.ocupado.get(tuple(xy))
        if not q:
            for f in self.fileiras:
                for t in f["trilhos"]:
                    if t["y"] == xy[1]:
                        return f"trilho {'+5 V' if t['rede'] == VCC else 'GND'} da fileira {self.fileiras.index(f) + 1}"
            return "furo livre"
        ref, pino = q.split(":")
        p = next((p for p in self.pecas if p["ref"] == ref), None)
        if not p:
            return q
        if p["forma"] == "dip":
            nome = p["nomes"].get(pino, "")
            return f"{ref} pino {pino}" + (f" ({nome})" if nome and nome not in ("VCC", "GND") else "")
        if p["forma"] == "barra":
            return f"{ref} pino {pino}" + (f" ({p['nomes'][pino]})" if p["nomes"][pino] != pino else "")
        if p["forma"] == "tecla":
            return f"tecla {p['valor']} ({ref}), perna " + ("de cima à direita (coluna)" if pino == "2" else "de baixo à esquerda")
        if p["forma"] == "diodo":
            return f"diodo da tecla {p['tecla']} ({ref}), " + ("catodo (lado da faixa)" if pino == "1" else "anodo")
        if p["forma"] == "desac":
            return f"{ref} (perna do {'+5 V' if self.redes.get(tuple(xy)) == VCC else 'GND'})"
        return f"{ref} perna {pino}"

    def dados(self):
        fios = []
        for i, f in enumerate(sorted(self.fios, key=lambda f: (self.fileira_de(f), f["porque"] != "alimentação",
                                                              min(f["de"][0], f["para"][0]))), 1):
            cam = f.get("caminho") or [f["de"], f["para"]]
            furos = sum(abs(p[0] - q[0]) + abs(p[1] - q[1]) for p, q in zip(cam, cam[1:]))
            comp = round(furos * PASSO_CM + 2)
            etapa = 1 if f["porque"] in ("alimentação", "trilhos") else max(self.etapa_ponto(f["de"]), self.etapa_ponto(f["para"]))
            fios.append(dict(f, id=i, comp=comp, fileira=self.fileira_de(f), etapa=etapa,
                             txt=[self.texto(f["de"]), self.texto(f["para"])]))
        for p in self.pecas:
            p["etapa"] = self.etapa(p["ref"])
        etapas = [{"nome": n, "teste": t} for n, _, t in ETAPAS]
        return {"larg": LARG, "alt": ALT, "fileiras": self.fileiras, "pecas": self.pecas, "fios": fios, "etapas": etapas, "lcds": self.lcds,
                "trilho_x": list(X_TRILHO)}

    def fileira_de(self, f):
        y = min(f["de"][1], f["para"][1])
        for i, fil in enumerate(self.fileiras):
            if fil["y0"] <= y < fil["y0"] + fil["altura"]:
                return i + 1
        return 0 if y < self.fileiras[0]["y0"] else len(self.fileiras) + 1


def main():
    d = json.loads((AQUI / "projeto.json").read_text(encoding="utf-8"))
    p = Placa(d)
    p.montar()
    p.ligar()
    p.rotear()
    erros = p.conferir() + p.conferir_etapas()
    sinais = [f for f in p.fios if f["porque"] == "sinal"]
    chips = [q for q in p.pecas if q["forma"] == "dip"]
    print(f"placa 20 × 30: {len(chips)} chips, {len(p.fios)} fios ({len(sinais)} de sinal)")
    for e in erros:
        print("ERRO:", e)
    if erros:
        sys.exit(1)
    print("a placa definitiva liga exatamente as redes do esquema")
    if "--conferir" not in sys.argv:
        saida = AQUI.parent / "montagem" / "definitiva.js"
        saida.write_text("// Gerado por hardware/definitiva.py a partir de projeto.json. Não edite.\nself.DEFINITIVA = "
                         + json.dumps(p.dados(), ensure_ascii=False) + ";\n", encoding="utf-8")
        print("→", saida)


if __name__ == "__main__":
    main()
