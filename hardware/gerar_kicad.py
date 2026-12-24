"""Gera o esquema KiCad do PC 74xx a partir de projeto.py.

Saídas (em hardware/):
  kicad/pc74xx.kicad_sch  esquema único, com uma área por bloco do circuito
  kicad/pc74xx.kicad_pro, kicad/PC74xx.kicad_sym, kicad/sym-lib-table
  projeto.json            netlist esperado (referência para o verificador e o simulador)

O formato e as funções vêm do gerador da Rev. 9 (build_rev9_divider.py).
"""

import json
import math
import sys
from pathlib import Path
from uuid import UUID, uuid5

from pecas import PECAS, VCC, GND
from projeto import PLACAS, construir, redes_finais

RAIZ = Path(__file__).resolve().parent
PROJETO = "pc74xx"
LIB = "PC74xx"
NAMESPACE = UUID("c7c161d1-344f-4f61-a89e-373ff3c11aa4")
G = 2.54
LARGURA_COLUNA = 30 * G      # 76,2 mm por coluna de peças
ALTURA_AREA = 140 * G        # 355,6 mm por área de placa
FOOTPRINTS = {
    "DIP14": "Package_DIP:DIP-14_W7.62mm", "DIP16": "Package_DIP:DIP-16_W7.62mm",
    "DIP20": "Package_DIP:DIP-20_W7.62mm", "DIP28": "Package_DIP:DIP-28_W15.24mm",
}


def uid(nome):
    return uuid5(NAMESPACE, nome)


def esc(texto):
    return str(texto).replace("\\", "\\\\").replace('"', '\\"')


def prop(nome, valor, x, y, oculto=False):
    hide = " hide" if oculto else ""
    return f'(property "{nome}" "{esc(valor)}" (at {x:g} {y:g} 0) (effects (font (size 1.27 1.27)){hide}))'


def lados(peca):
    """Divide os pinos em esquerda/direita e devolve [(num, nome, tipo, lado, y)], meia altura."""
    pinos = list(peca.pinos)
    if len(pinos) <= 3 and peca.prefixo != "U":
        esq = [p for p in pinos if p[0] != 2] if len(pinos) == 3 else pinos[:1]
        dir_ = [p for p in pinos if p not in esq]
    elif peca.nome == "R_NET9":
        esq, dir_ = pinos[:1], pinos[1:]
    else:
        esq = [p for p in pinos if p[2] == "input"]
        dir_ = [p for p in pinos if p[2] != "input"]
        dir_.sort(key=lambda p: (p[2] == "power_in", p[0]))
    n = max(len(esq), len(dir_))
    meia = math.ceil((n + 1) / 2) * G
    out = []
    for lado, lista in (("left", esq), ("right", dir_)):
        for k, (num, nome, tipo) in enumerate(lista):
            out.append((num, nome, tipo, lado, round(meia - G * (k + 1), 2)))
    return out, meia


def simbolo(peca):
    pinos, meia = lados(peca)
    corpo = (f'(rectangle (start -10.16 {meia:g}) (end 10.16 {-meia:g}) '
             '(stroke (width 0.254) (type default)) (fill (type background)))')
    linhas = []
    for num, nome, tipo, lado, y in pinos:
        x, rot = (-12.7, 0) if lado == "left" else (12.7, 180)
        linhas.append(f'(pin {tipo} line (at {x:g} {y:g} {rot}) (length 2.54) '
                      f'(name "{esc(nome)}" (effects (font (size 1.016 1.016)))) '
                      f'(number "{num}" (effects (font (size 1.016 1.016)))))')
    nome = peca.nome
    return (f'(symbol "{LIB}:{nome}" (pin_names (offset 1.016)) (in_bom yes) (on_board yes) '
            + prop("Reference", peca.prefixo, 0, meia + 3.81) + prop("Value", nome, 0, meia + 1.27)
            + f'(symbol "{nome}_0_1" {corpo}) (symbol "{nome}_1_1" {" ".join(linhas)}))'), pinos, meia


def simbolo_pwr_flag():
    return (f'(symbol "{LIB}:PWR_FLAG" (power) (pin_numbers hide) (pin_names (offset 0) hide) '
            '(in_bom no) (on_board no) '
            + prop("Reference", "#FLG", 0, 2.54, True) + prop("Value", "PWR_FLAG", 0, 3.81)
            + '(symbol "PWR_FLAG_0_1" (polyline (pts (xy 0 0) (xy 0 1.905) (xy -0.762 2.413) '
            '(xy 0 2.921) (xy 0.762 2.413) (xy 0 1.905)) (stroke (width 0.254) (type default)) '
            '(fill (type none)))) (symbol "PWR_FLAG_1_1" (pin power_out line (at 0 0 90) '
            '(length 0) (name "pwr" (effects (font (size 1.27 1.27)))) '
            '(number "1" (effects (font (size 1.27 1.27)))))))')


def instancia(ref):
    return f'(instances (project "{PROJETO}" (path "/{uid(PROJETO)}" (reference "{ref}") (unit 1))))'


def componente(item, x, y, pinos, meia):
    peca = PECAS[item["peca"]]
    ref = item["ref"]
    fp = FOOTPRINTS.get(peca.encapsulamento, "")
    linhas = [f'(symbol (lib_id "{LIB}:{peca.nome}") (at {x:g} {y:g} 0) (unit 1) '
              f'(in_bom yes) (on_board yes) (uuid "{uid(ref)}") '
              + prop("Reference", ref, x, y - meia - 3.81) + prop("Value", item["valor"], x, y - meia - 1.27)
              + prop("Footprint", fp, x, y, True) + prop("Datasheet", "", x, y, True)
              + prop("Placa", item["placa"], x, y, True) + instancia(ref) + ")"]
    for num, _, _, lado, off in pinos:
        s = -1 if lado == "left" else 1
        px, py = round(x + s * 12.7, 2), round(y - off, 2)
        rede = item["redes"][num]
        if rede is None:
            linhas.append(f'(no_connect (at {px:g} {py:g}) (uuid "{uid(f"{ref}:{num}:nc")}"))')
            continue
        lx = round(px + s * 5.08, 2)
        linhas.append(f'(wire (pts (xy {px:g} {py:g}) (xy {lx:g} {py:g})) (stroke (width 0) (type default)) '
                      f'(uuid "{uid(f"{ref}:{num}:fio")}"))')
        just = "right" if s < 0 else "left"
        linhas.append(f'(label "{esc(rede)}" (at {lx:g} {py:g} 0) (effects (font (size 1.016 1.016)) '
                      f'(justify {just} bottom)) (uuid "{uid(f"{ref}:{num}:rede")}"))')
    return linhas


def pwr_flag(ref, rede, x, y):
    return [f'(symbol (lib_id "{LIB}:PWR_FLAG") (at {x:g} {y:g} 0) (unit 1) (in_bom no) (on_board no) '
            f'(uuid "{uid(ref)}") ' + prop("Reference", ref, x, y, True)
            + prop("Value", "PWR_FLAG", x, y - 3.81) + instancia(ref) + ")",
            f'(label "{esc(rede)}" (at {x:g} {y:g} 0) (effects (font (size 1.016 1.016)) '
            f'(justify left bottom)) (uuid "{uid(ref + ":rede")}"))']


def gerar(saida):
    d = construir()
    pecas = redes_finais(d)
    simbolos, geom = {}, {}
    for nome in sorted({p["peca"] for p in pecas}):
        simbolos[nome], pinos, meia = simbolo(PECAS[nome])
        geom[nome] = (pinos, meia)

    # Áreas: uma por placa, colunas de peças empilhadas
    corpo, x0, y0, largura_total = [], 2 * LARGURA_COLUNA / 3, 30 * G, 0
    por_linha, area_x, area_y = 4, x0, y0
    for k, (placa, titulo) in enumerate(PLACAS.items()):
        itens = [p for p in pecas if p["placa"] == placa]
        itens.sort(key=lambda p: (PECAS[p["peca"]].prefixo != "U", p["peca"] in ("C", "CP"), p["ref"]))
        col, y = 0, area_y + 12 * G
        maior_y = y
        for item in itens:
            pinos, meia = geom[item["peca"]]
            altura = 2 * meia + 4 * G
            if y + altura > area_y + ALTURA_AREA and y > area_y + 12 * G:
                col += 1
                y = area_y + 12 * G
            x = round((area_x + LARGURA_COLUNA / 2 + col * LARGURA_COLUNA) / G) * G
            cy = round((y + meia + 2 * G) / G) * G
            corpo += componente(item, x, cy, pinos, meia)
            y += altura
            maior_y = max(maior_y, y)
        largura = (col + 1) * LARGURA_COLUNA
        corpo.append(f'(text "{esc(placa)} — {esc(titulo)}" (at {area_x + G:g} {area_y + 6 * G:g} 0) '
                     f'(effects (font (size 5 5) bold) (justify left bottom)) (uuid "{uid("area:" + placa)}"))')
        corpo.append(f'(rectangle (start {area_x:g} {area_y:g}) (end {area_x + largura:g} {area_y + ALTURA_AREA:g}) '
                     f'(stroke (width 0.5) (type dash)) (fill (type none)) (uuid "{uid("caixa:" + placa)}"))')
        largura_total = max(largura_total, area_x + largura)
        area_x += largura + 4 * G
        if (k + 1) % por_linha == 0:
            area_x = x0
            area_y += ALTURA_AREA + 8 * G
    corpo += pwr_flag("#FLG01", VCC, x0 + G * 4, 10 * G)
    corpo += pwr_flag("#FLG02", GND, x0 + G * 24, 10 * G)
    papel_l = math.ceil((largura_total + 20 * G) / 10) * 10
    papel_a = math.ceil((area_y + ALTURA_AREA + 20 * G) / 10) * 10

    linhas = [f'(kicad_sch (version 20230121) (generator eeschema) (uuid "{uid(PROJETO)}") '
              f'(paper "User" {papel_l} {papel_a})',
              '(title_block (title "PC 74xx - computador de 8 bits com CIs 74xx") '
              '(comment 1 "Gerado por hardware/gerar_kicad.py a partir de hardware/projeto.py; não edite à mão"))',
              '(lib_symbols', *simbolos.values(), simbolo_pwr_flag(), ')', *corpo,
              f'(sheet_instances (path "/" (page "1")))', ')']
    kicad = saida / "kicad"
    kicad.mkdir(parents=True, exist_ok=True)
    (kicad / f"{PROJETO}.kicad_sch").write_text("\n".join(linhas) + "\n", encoding="utf-8")
    (kicad / f"{PROJETO}.kicad_pro").write_text(json.dumps(
        {"meta": {"filename": f"{PROJETO}.kicad_pro", "version": 1}}, indent=2) + "\n", encoding="utf-8")
    lib = [s.replace(f'"{LIB}:', '"', 1) for s in [*simbolos.values(), simbolo_pwr_flag()]]
    (kicad / f"{LIB}.kicad_sym").write_text(
        "\n".join(["(kicad_symbol_lib (version 20220914) (generator kicad_symbol_editor)", *lib, ")", ""]),
        encoding="utf-8")
    (kicad / "sym-lib-table").write_text(
        f'(sym_lib_table\n  (version 7)\n  (lib (name "{LIB}")(type "KiCad")'
        f'(uri "${{KIPRJMOD}}/{LIB}.kicad_sym")(options "")(descr "Peças do PC 74xx"))\n)\n', encoding="utf-8")

    tipos = {nome: {"familia": PECAS[nome].familia, "colunas": PECAS[nome].colunas,
                    "pinos": [list(p) for p in PECAS[nome].pinos]} for nome in sorted(geom)}
    esperado = {"placas": PLACAS, "tipos": tipos,
                "pecas": [{"ref": p["ref"], "peca": p["peca"], "placa": p["placa"], "valor": p["valor"],
                           "redes": {str(n): r for n, r in sorted(p["redes"].items())}} for p in pecas]}
    (saida / "projeto.json").write_text(json.dumps(esperado, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return len(pecas)


if __name__ == "__main__":
    destino = Path(sys.argv[sys.argv.index("--saida") + 1]) if "--saida" in sys.argv else RAIZ
    n = gerar(destino)
    print(f"{n} peças → {destino}")
