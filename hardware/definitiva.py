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
NFIL, Y0, ALT_FIL = 5, 6, 13  # fileiras de chips: quantas, onde começa a primeira e a altura de cada
X0_CHIPS = 9                 # coluna do primeiro capacitor de cada fileira
X_TEC = 52                   # coluna do pino 1 da barra do teclado
PESO_FILEIRA = 150           # custo de usar mais uma fileira (em furos de fio)
SOQUETE = {14: "MAC14", 16: "MAC16", 20: "MAC20", 28: "CPT28 largo"}
# Peças de dois ou mais terminais em linha: distância entre pinos (em furos)
PASSO = {"R": 4, "C": 2, "CP": 1, "R_POT": 1, "R_NET9": 1, "SW": 3, "SW_SPDT": 1, "BORNE2": 2}
ORDEM_PINOS = {"R": ["1", "2"], "C": ["1", "2"], "CP": ["+", "-"], "R_POT": ["1", "W", "3"],
               "R_NET9": ["COM"] + [f"R{i}" for i in range(8)], "SW": ["1", "2"],
               "SW_SPDT": ["A", "C", "B"], "BORNE2": ["+", "-"]}
TECLADO = [f"ROW{i}" for i in range(8)] + [f"BUS{i}" for i in range(5)]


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
    def poe(self, ref, pino, x, y, rede):
        assert 0 <= x < LARG and 0 <= y < ALT, (ref, pino, x, y)
        k = (x, y)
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
        for i, r in enumerate(TECLADO):        # a barra do teclado fica logo abaixo da 3ª fileira
            fixos.setdefault(r, []).append((X_TEC + i, Y0 + ALT_FIL * 3 + 1))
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
        self.teclado(self.fileiras[-1]["y0"] + ALT_FIL + 1)
        self.coloca_outras(outras)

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
        i = 0
        for pl in ORDEM:
            for c in [c for c in chips if c["placa"] == pl]:
                while not self.cabe(filas[i] + [c]):
                    i += 1
                filas[i].append(c)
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

    def teclado(self, y):
        x0 = X_TEC
        pinos = {r: self.poe("J_TEC", r, x0 + i, y, r) for i, r in enumerate(TECLADO)}
        self.pecas.append({"ref": "J_TEC", "tipo": "barra", "valor": "barra de pinos 1×13", "fileira": None,
                           "forma": "barra", "caixa": [x0, y, 12, 0], "pinos": pinos,
                           "nomes": {r: r for r in TECLADO}, "liga": "teclado"})

    # ---------- fios ----------
    def ligar(self):
        pontos = {}
        for p in self.pecas:
            for pino, xy in p["pinos"].items():
                rede = self.redes.get(tuple(xy))
                if rede:
                    pontos.setdefault(rede, []).append((tuple(xy), p["ref"], pino))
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
        pts = sorted(set(pts))
        if len(pts) < 2:
            return
        dentro = [pts[0]]
        fora = pts[1:]
        while fora:
            a, b = min(((a, b) for a in dentro for b in fora), key=lambda ab: self.dist(ab[0][0], ab[1][0]))
            self.fio(a[0], b[0], rede, "sinal")
            dentro.append(b)
            fora.remove(b)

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
        # todo pino do esquema (menos o teclado) está na placa, com a mesma rede
        na_placa = {(p["ref"], pino): self.redes.get(tuple(xy)) for p in self.pecas for pino, xy in p["pinos"].items()}
        for p in self.d["pecas"]:
            if p["placa"] == "PAINEL":
                continue
            ref = "J_" + p["ref"] if p["peca"] == "LCD2004" else p["ref"]
            for pino, rede in p["redes"].items():
                if na_placa.get((ref, pino)) != rede:
                    erros.append(f"{p['ref']}:{pino} deveria estar em {rede}")
        # o teclado chega pela barra J_TEC: as redes dele precisam estar lá
        tec = {r for p in self.d["pecas"] if p["placa"] == "PAINEL" for r in p["redes"].values()
               if not r.startswith("KD")}
        if tec != set(TECLADO):
            erros.append(f"o teclado usa {sorted(tec)}, e a barra tem {TECLADO}")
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
        if p["forma"] == "desac":
            return f"{ref} (perna do {'+5 V' if self.redes.get(tuple(xy)) == VCC else 'GND'})"
        return f"{ref} perna {pino}"

    def dados(self):
        fios = []
        for i, f in enumerate(sorted(self.fios, key=lambda f: (self.fileira_de(f), f["porque"] != "alimentação",
                                                              min(f["de"][0], f["para"][0]))), 1):
            dx, dy = f["de"][0] - f["para"][0], f["de"][1] - f["para"][1]
            comp = round(math.hypot(dx, dy) * PASSO_CM + 2)
            fios.append(dict(f, id=i, comp=comp, fileira=self.fileira_de(f),
                             txt=[self.texto(f["de"]), self.texto(f["para"])]))
        return {"larg": LARG, "alt": ALT, "fileiras": self.fileiras, "pecas": self.pecas, "fios": fios,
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
    erros = p.conferir()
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
