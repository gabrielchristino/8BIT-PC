#!/usr/bin/env python3
"""Guia de montagem do gravador das EEPROMs na protoboard, gerado de gravador.py.

O PC vai direto para a placa definitiva (definitiva.py); só o gravador fica
numa protoboard. Diz em que furo vai cada perna de cada peça e cada fio, e
confere o resultado: refaz as ligações a partir do guia (furos da mesma meia
coluna, trilhos e fios) e compara com o esquema do gravador.

    python montagem.py            gera ../montagem/gravador.js e confere
    python montagem.py --conferir só confere (CI)

Protoboard de 830 pontos: colunas 1 a 63; em cada coluna, os furos a-e
(metade de cima) estão ligados entre si, e os f-j (metade de baixo)
também. Os chips atravessam o vão entre e e f, com o chanfro à esquerda:
pino 1 embaixo à esquerda (fila f), a numeração segue para a direita e
volta pela fila e. Cada lado tem dois trilhos, + e −.
"""
import json
import sys
from pathlib import Path

import gravador

AQUI = Path(__file__).resolve().parent
COLUNAS = 63
ORDEM = [gravador.PLACA]
ENERGIA = {"+5V": "+", "GND": "-", gravador.G5: "+", gravador.GG: "-"}
# Encapsulamentos de 0,6": pinos nas filas d e h (o corpo cobre e, f e g)
LARGOS = {"ZIF28", "NANO"}
FILAS = {"c": "edcba", "b": "fghij"}            # e e f ficam junto ao vão
LADO_TXT = {"c": "de cima", "b": "de baixo"}


def cor(rede):
    if rede.startswith("G_") and rede not in ENERGIA:
        rede = rede[2:]
        if rede.startswith("A") and rede[1:].isdigit():
            return "verde"
        if rede.startswith("D") and rede[1:].isdigit():
            return "amarelo"
        return "azul"
    if ENERGIA.get(rede) == "+":
        return "vermelho"
    if ENERGIA.get(rede) == "-":
        return "preto"
    if rede.startswith("BUS"):
        return "amarelo"
    if rede.startswith(("ROW", "KD")):
        return "laranja"
    if rede.startswith(("PC", "IR", "RA", "MAR", "BANK", "Y")) and rede[-1].isdigit():
        return "verde"
    return "azul"


class Montagem:
    def __init__(self, d):
        self.d = d
        self.T = d["tipos"]
        self.num = {p: i + 1 for i, p in enumerate(ORDEM)}
        self.nos = {}          # (placa, col, lado) -> {"rede", "furos": [texto], "ext"}
        self.ext = {}          # nó -> nó de extensão (quando os furos acabam)
        self.livre = {p: {(c, l) for c in range(1, COLUNAS + 1) for l in "cb"} for p in ORDEM}
        self.chips = {p: [] for p in ORDEM}
        self.partes = {p: [] for p in ORDEM}
        self.fios = []
        self.trilho_usado = set()               # (placa, trilho, coluna): um furo, uma perna
        self.notas = []
        self.pinos = {}        # (ref, pino) -> ponto onde a perna entra
        self.redes = {}        # (ref, pino) -> rede

    # ---------- furos ----------
    def no(self, placa, col, lado, rede, ext=False, filas=None):
        k = (placa, col, lado)
        assert k not in self.nos, k
        self.nos[k] = {"rede": rede, "furos": [], "ext": ext, "filas": filas or FILAS[lado]}
        self.livre[placa].discard((col, lado))
        return k

    def furo(self, k, quem):
        """Ocupa o próximo furo livre do nó k e devolve o ponto."""
        while len(self.nos[k]["furos"]) >= len(self.nos[k]["filas"]):
            if k in self.ext:
                k = self.ext[k]
                continue
            # cheio: o último fio que chega aqui passa para uma meia coluna nova,
            # e o furo dele recebe o fio que liga as duas
            n = self.nos[k]
            placa, col, lado = k
            i = max(i for i, q in enumerate(n["furos"]) if q == "fio")
            alvo = {"placa": placa, "col": col, "fila": n["filas"][i]}
            fio = next(f for f in self.fios if f["de"] == alvo or f["para"] == alvo)
            pos = self.aloca(placa, col, lado)
            assert pos, (placa, "sem meia coluna livre para extensão")
            e = self.no(placa, pos[0], pos[1], n["rede"], ext=True)
            novo = self.furo(e, "fio")
            if fio["de"] == alvo:
                fio["de"] = novo
            else:
                fio["para"] = novo
            n["furos"][i] = "extensão"
            self.fio(alvo, self.furo(e, "extensão"), n["rede"], "extensão")
            self.ext[k] = e
            k = e
        n = self.nos[k]
        fila = n["filas"][len(n["furos"])]
        n["furos"].append(quem)
        return {"placa": k[0], "col": k[1], "fila": fila}

    @staticmethod
    def vizinhas(col):
        """Colunas a partir de col, da mais perto para a mais longe, pulando os vãos
        do trilho (a cada 6 colunas uma não tem furo)."""
        for d in range(COLUNAS):
            for c in ((col,) if d == 0 else (col - d, col + d)):
                if 1 <= c <= COLUNAS and (c - 1) % 6 != 5:
                    yield c

    def trilho(self, placa, lado, pol, col):
        """Furo livre do trilho mais perto de col; cada furo recebe uma perna só."""
        c = next(c for c in self.vizinhas(col) if (placa, lado + pol, c) not in self.trilho_usado)
        self.trilho_usado.add((placa, lado + pol, c))
        return {"placa": placa, "col": c, "trilho": lado + pol}

    def trilho_par(self, placa, lado, col):
        """Coluna com os furos + e − livres, para um capacitor atravessar os dois trilhos."""
        return next(c for c in self.vizinhas(col)
                    if (placa, lado + "+", c) not in self.trilho_usado and (placa, lado + "-", c) not in self.trilho_usado)

    def aloca(self, placa, perto, lado=None, n=1, ambos=False):
        """Meia coluna livre (ou n seguidas) mais perto da coluna 'perto'."""
        livre = self.livre[placa]
        melhor = None
        for l in ("cb" if lado is None else lado + ("b" if lado == "c" else "c")):
            for k in range(1, COLUNAS - n + 2):
                cols = range(k, k + n)
                if all((c, l) in livre and (not ambos or (c, "b" if l == "c" else "c") in livre) for c in cols):
                    dist = (abs(k + n // 2 - perto), l != (lado or l))
                    if melhor is None or dist < melhor[0]:
                        melhor = (dist, k, l)
        if melhor is None:
            return None
        return melhor[1], melhor[2]

    def fio(self, a, b, rede, porque=""):
        self.fios.append({"de": a, "para": b, "rede": rede, "cor": cor(rede), "porque": porque})

    # ---------- textos ----------
    def txt_pino(self, ref, pino):
        p = self.por_ref[ref]
        t = self.T[p["peca"]]
        nome = next((n for num, n, _ in t["pinos"] if str(num) == str(pino)), str(pino)).replace("~", "/")
        if t["colunas"]:
            return f"{ref} pino {pino} ({nome})"
        return f"{ref} {p['valor']}, perna {pino}"

    # ---------- montagem ----------
    def montar(self):
        pecas = self.d["pecas"]
        self.por_ref = {p["ref"]: p for p in pecas}
        for p in pecas:
            for pino, rede in p["redes"].items():
                self.redes[(p["ref"], pino)] = rede
        for placa in ORDEM:
            self.coloca_chips(placa, [p for p in pecas if p["placa"] == placa and self.T[p["peca"]]["colunas"]])
        resto = [p for p in pecas if not self.T[p["peca"]]["colunas"]]
        for placa in ORDEM:
            daqui = [p for p in resto if p["placa"] == placa]
            self.desacopla(placa, [p for p in daqui if self.so_energia(p)])
        for p in resto:
            if p["peca"] in ("R", "C", "CP") and not self.so_energia(p):
                self.duas_pernas(p)
        self.ligar()
        self.energia()

    def so_energia(self, p):
        return p["peca"] in ("C", "CP") and all(r in ENERGIA for r in p["redes"].values())

    def coloca_chips(self, placa, chips):
        col = 1
        for p in chips:
            t = self.T[p["peca"]]
            n = len(t["pinos"])
            meia = n // 2
            largo = p["peca"] in LARGOS
            obs = {
                "NANO": f"Sem chanfro: encaixe com o D12 no furo {col}d e o D13 no {col}h (confira as legendas "
                        f"impressas no Nano); o USB fica para fora, do lado da coluna {col}.",
                "ZIF28": "Aqui vai a EEPROM, num soquete torneado de 28 pinos fixo na protoboard: chanfro (pino 1) à esquerda, embaixo. "
                         "Tire e ponha com cuidado, puxando por igual dos dois lados (ou com uma chave de fenda "
                         "por baixo), para não entortar as pernas; desligue o USB antes.",
            }.get(p["peca"], "")
            self.chips[placa].append({"ref": p["ref"], "tipo": p["peca"], "col": col, "n": n, "valor": p["valor"],
                                      "largo": largo, "obs": obs})
            for num, nome, _ in t["pinos"]:
                if num <= meia:
                    c, lado = col + num - 1, "b"
                else:
                    c, lado = col + n - num, "c"
                rede = p["redes"].get(str(num))
                k = self.no(placa, c, lado, rede, filas=(("dcba" if lado == "c" else "hij") if largo else None))
                pt = self.furo(k, self.txt_pino(p["ref"], num))
                self.pinos[(p["ref"], str(num))] = pt
                if rede in ENERGIA:
                    self.fio(self.furo(k, "fio"), self.trilho(placa, lado, ENERGIA[rede], c), rede, "alimentação")
            col += meia + 1
            assert col - 2 <= COLUNAS, (placa, "não cabe")

    def desacopla(self, placa, caps):
        chips = [c for c in self.chips[placa] if c["tipo"] != "NANO"]
        i = 0
        for p in caps:
            if p["peca"] == "C" and i < len(chips):
                ch = chips[i]
                i += 1
                col = ch["col"] + 1
                onde = f"entre os trilhos + e − de cima, sobre o {ch['ref']}"
            else:
                col = 1 if p["peca"] == "CP" else COLUNAS
                onde = "entre os trilhos + e − de cima" + (" (perna maior no +)" if p["peca"] == "CP" else "")
            col = self.trilho_par(placa, "c", col)
            pernas = {}
            for pino, rede in p["redes"].items():
                pt = self.trilho(placa, "c", ENERGIA[rede], col)
                self.pinos[(p["ref"], pino)] = pt
                pernas[pino] = pt
            self.partes[placa].append({"ref": p["ref"], "peca": p["peca"], "valor": p["valor"], "onde": onde, "pernas": pernas})

    def perto_de(self, placa, redes):
        for (pl, col, lado), n in self.nos.items():
            if pl == placa and n["rede"] in redes:
                return col, lado
        ch = self.chips[placa]
        return (ch[-1]["col"] + ch[-1]["n"] // 2 + 2 if ch else 1), "c"

    def no_da_rede(self, placa, rede, perto=None):
        """Nó com furo livre da rede nesta protoboard (o mais perto de 'perto')."""
        cands = [k for k, n in self.nos.items() if k[0] == placa and n["rede"] == rede and not n["ext"]]
        if not cands:
            return None
        if perto:
            cands.sort(key=lambda k: (abs(k[1] - perto[0]), k[2] != perto[1]))
        return cands[0]

    def duas_pernas(self, p):
        placa = p["placa"]
        redes = p["redes"]
        sinais = [(pino, r) for pino, r in redes.items() if r not in ENERGIA]
        pernas = {}
        perto = None
        if len(sinais) == 2:
            # começa pela rede cujo nó fica mais perto de um nó da outra
            def nos_de(r):
                return [k for k, n in self.nos.items() if k[0] == placa and n["rede"] == r and not n["ext"]]
            pares = [(abs(a[1] - b[1]), i) for i in (0, 1) for a in nos_de(sinais[i][1]) for b in nos_de(sinais[1 - i][1])]
            if pares and min(pares)[1] == 1:
                sinais.reverse()
        for pino, rede in sinais:
            k = self.no_da_rede(placa, rede, perto)
            if k is not None and perto and abs(k[1] - perto[0]) > 4:
                k = None                     # longe demais para a perna: coluna nova e um fio
            if k is None:
                ref_col = perto or self.perto_de(placa, [r for _, r in sinais])
                pos = self.aloca(placa, ref_col[0], ref_col[1])
                k = self.no(placa, pos[0], pos[1], rede)
            pt = self.furo(k, self.txt_pino(p["ref"], pino))
            pernas[pino] = pt
            self.pinos[(p["ref"], pino)] = pt
            perto = (k[1], k[2])
        for pino, rede in redes.items():
            if rede in ENERGIA:
                pt = self.trilho(placa, perto[1], ENERGIA[rede], perto[0])
                pernas[pino] = pt
                self.pinos[(p["ref"], pino)] = pt
        onde = ""
        if p["peca"] == "CP":
            pt = pernas["1"]
            onde = "perna maior (+) em " + (f"{pt['col']}{pt['fila']}" if "fila" in pt else "trilho " + ("+" if pt["trilho"][1] == "+" else "−") + " " + LADO_TXT[pt["trilho"][0]])
        self.partes[placa].append({"ref": p["ref"], "peca": p["peca"], "valor": p["valor"], "onde": onde, "pernas": pernas})

    # ---------- fios de sinal ----------
    def ligar(self):
        redes = {}
        for (ref, pino), rede in self.redes.items():
            if rede:
                redes.setdefault(rede, []).append((ref, pino))
        for rede, pinos in sorted(redes.items()):
            if rede in ENERGIA:
                continue
            nos = sorted({k for k, n in self.nos.items() if n["rede"] == rede and not n["ext"]},
                         key=lambda k: (self.num[k[0]], k[1], k[2]))
            for a, b in zip(nos, nos[1:]):
                self.fio(self.furo(a, "fio"), self.furo(b, "fio"), rede)

    def energia(self):
        for placa in ORDEM:                     # trilhos de cima e de baixo
            for pol in "+-":
                rede = gravador.G5 if pol == "+" else gravador.GG
                self.fio(self.trilho(placa, "c", pol, COLUNAS), self.trilho(placa, "b", pol, COLUNAS), rede, "trilhos")

    def comprimento(self, f):
        a, b = f["de"], f["para"]

        def xy(pt):
            if "trilho" in pt:
                y = {"c+": 0.3, "c-": 0.55, "b-": 4.8, "b+": 5.05}[pt["trilho"]]
            else:
                y = (1.25 if pt["fila"] in "abcde" else 3.03) + "abcdefghij".index(pt["fila"]) % 5 * 0.254
            return 0.8 + (pt["col"] - 1) * 0.254, y
        (x1, y1), (x2, y2) = xy(a), xy(b)
        return max(1, round(abs(x1 - x2) + abs(y1 - y2) + 1))

    # ---------- conferência ----------
    def conferir(self):
        pai = {}

        def ach(x):
            pai.setdefault(x, x)
            while pai[x] != x:
                pai[x] = pai[pai[x]]
                x = pai[x]
            return x

        def chave(pt):
            if "trilho" in pt:
                return ("trilho", pt["placa"], pt["trilho"])
            lado = "c" if pt["fila"] in "abcde" else "b"
            return ("furo", pt["placa"], pt["col"], lado)

        usados = {}
        erros = []

        def ocupa(pt, quem):
            if "fila" in pt:
                f = (pt["placa"], pt["col"], pt["fila"])
                if f in usados:
                    erros.append(f"furo {f} usado por {usados[f]} e {quem}")
                usados[f] = quem

        for (ref, pino), pt in self.pinos.items():
            ocupa(pt, f"{ref}.{pino}")
        for f in self.fios:
            ocupa(f["de"], "fio")
            ocupa(f["para"], "fio")
            pai[ach(chave(f["de"]))] = ach(chave(f["para"]))
        grupo_rede = {}
        rede_grupo = {}
        for (ref, pino), rede in self.redes.items():
            if (ref, pino) not in self.pinos:
                if rede:
                    erros.append(f"{ref}.{pino} ({rede}) sem lugar")
                continue
            g = ach(chave(self.pinos[(ref, pino)]))
            if rede is None:
                continue
            if g in grupo_rede and grupo_rede[g] != rede:
                erros.append(f"{rede} e {grupo_rede[g]} ligados ({ref}.{pino})")
            grupo_rede[g] = rede
            rede_grupo.setdefault(rede, set()).add(g)
        for rede, gs in rede_grupo.items():
            if len(gs) > 1:
                erros.append(f"{rede} ficou em {len(gs)} pedaços")
        # pinos sem ligação não podem cair numa meia coluna com rede
        for (ref, pino), rede in self.redes.items():
            if rede is None and (ref, pino) in self.pinos:
                g = ach(chave(self.pinos[(ref, pino)]))
                if g in grupo_rede:
                    erros.append(f"{ref}.{pino} (livre) ligado a {grupo_rede[g]}")
        return erros

    def dados(self):
        placas = []
        for p in ORDEM:
            placas.append({"id": p, "num": self.num[p], "nome": self.d["placas"][p],
                           "chips": self.chips[p], "partes": self.partes[p]})
        fios = []
        for i, f in enumerate(self.fios, 1):
            fios.append(dict(f, id=i, comp=self.comprimento(f)))
        return {"placas": placas, "fios": fios, "notas": self.notas, "textos": self.textos()}

    def textos(self):
        """Quem está em cada furo (para descrever as pontas dos fios)."""
        t = {}
        for (placa, col, lado), n in self.nos.items():
            quem = [q for q in n["furos"] if q not in ("fio", "extensão")]
            t[f"{self.num[placa]}:{col}{lado}"] = {"rede": n["rede"], "quem": quem}
        return t


def main():
    m = Montagem(gravador.projeto())
    m.montar()
    erros = m.conferir()
    sinais = [f for f in m.fios if f["porque"] not in ("alimentação", "trilhos")]
    print(f"gravador: {len(m.fios)} fios ({len(sinais)} de sinal), {sum(len(c) for c in m.chips.values())} chips")
    for n in m.notas:
        print("nota:", n)
    for e in erros:
        print("ERRO:", e)
    if erros:
        sys.exit(1)
    print("o guia do gravador liga exatamente as redes do esquema")
    if "--conferir" not in sys.argv:
        dados = m.dados()
        for f in dados["fios"]:
            for k in ("de", "para"):
                f[k]["placa"] = m.num[f[k]["placa"]]
        for pl in dados["placas"]:
            for parte in pl["partes"]:
                for pt in parte["pernas"].values():
                    pt["placa"] = m.num[pt["placa"]]
        saida = AQUI.parent / "montagem" / "gravador.js"
        saida.write_text("// Gerado por hardware/montagem.py a partir de gravador.py. Não edite.\nself.GRAVADOR = "
                         + json.dumps(dados, ensure_ascii=False) + ";\n", encoding="utf-8")
        print("→", saida)


if __name__ == "__main__":
    main()
