"""Verificador estático do PC 74xx.

Uso:
  python verificar.py                       confere hardware/projeto.json
  python verificar.py --netlist rede.xml    confere o netlist exportado pelo KiCad
      [--sinais sinais.json] [--saida reports/]

Com --netlist, primeiro compara o netlist do KiCad com projeto.json (o esquema
tem de ser exatamente o circuito descrito em projeto.py) e grava o netlist
normalizado em <saida>/netlist.json, que o simulador usa.
"""

import json
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
VCC, GND = "+5V", "GND"
COLUNAS_PROTOBOARD = 63
DRIVERS = {"output", "tri_state", "open_collector", "bidirectional"}

erros, avisos, notas = [], [], []


def arg(nome, padrao=None):
    return sys.argv[sys.argv.index(nome) + 1] if nome in sys.argv else padrao


def ler_kicad(caminho, tipos_ref):
    """Lê o netlist XML do KiCad no mesmo formato de projeto.json."""
    raiz = ET.parse(caminho).getroot()
    pecas = {}
    for comp in raiz.iter("comp"):
        ref = comp.get("ref")
        if ref.startswith("#"):
            continue
        campos = {f.get("name"): (f.text or "") for f in comp.iter("field")}
        lib = comp.find("libsource")
        pecas[ref] = {"ref": ref, "peca": lib.get("part") if lib is not None else "",
                      "valor": comp.findtext("value"), "placa": campos.get("Placa", ""), "redes": {}}
    for net in raiz.iter("net"):
        nome = net.get("name").lstrip("/")
        for node in net.iter("node"):
            ref, pino = node.get("ref"), node.get("pin")
            if ref.startswith("#") or ref not in pecas:
                continue
            pecas[ref]["redes"][pino] = None if nome.startswith("unconnected-") else nome
    for p in pecas.values():
        for num, _, _ in tipos_ref.get(p["peca"], {}).get("pinos", []):
            p["redes"].setdefault(str(num), None)
    return pecas


def comparar(esperado, kicad):
    esp = {p["ref"]: p for p in esperado["pecas"]}
    for ref in sorted(set(esp) - set(kicad)):
        erros.append(f"{ref} está no projeto mas não no esquema")
    for ref in sorted(set(kicad) - set(esp)):
        erros.append(f"{ref} está no esquema mas não no projeto")
    difs = 0
    for ref in sorted(set(esp) & set(kicad)):
        a, b = esp[ref], kicad[ref]
        for campo in ("peca", "valor", "placa"):
            if a[campo] != b[campo]:
                erros.append(f"{ref}: {campo} = {b[campo]!r} no esquema, {a[campo]!r} no projeto")
        for num in sorted(set(a["redes"]) | set(b["redes"]), key=int):
            if a["redes"].get(num) != b["redes"].get(num):
                difs += 1
                if difs <= 30:
                    erros.append(f"{ref} pino {num}: {b['redes'].get(num)!r} no esquema, "
                                 f"{a['redes'].get(num)!r} no projeto")
    if not erros:
        notas.append(f"esquema KiCad = projeto.py ({len(esp)} peças, todas as ligações iguais)")


def verificar(dados, sinais):
    tipos, pecas = dados["tipos"], dados["pecas"]
    membros = defaultdict(list)       # rede -> [(ref, num, nome, tipo, familia, peca)]
    for p in pecas:
        t = tipos[p["peca"]]
        info = {str(n): (nm, tp) for n, nm, tp in t["pinos"]}
        if p["peca"] == "X28C256" and p["redes"]["22"] == GND:   # /OE no GND: saída sempre ligada
            info = {n: (nm, "output" if tp == "tri_state" else tp) for n, (nm, tp) in info.items()}
        for num, rede in p["redes"].items():
            if rede is None:
                if info[num][1] == "input":
                    erros.append(f"{p['ref']} pino {num} ({info[num][0]}): entrada desligada")
                continue
            membros[rede].append((p["ref"], num, info[num][0], info[num][1], t["familia"], p["peca"]))

    def pull(rede, alvo):
        for p in pecas:
            r = p["redes"]
            if p["peca"] == "R" and {r["1"], r["2"]} == {rede, alvo}:
                return True
            if p["peca"] == "R_NET9" and r["1"] == alvo and rede in [r[str(i)] for i in range(2, 10)]:
                return True
        return False

    # Alimentação
    for p in pecas:
        for n, nm, tp in tipos[p["peca"]]["pinos"]:
            if tp == "power_in":
                alvo = GND if nm in ("GND", "VSS") else VCC
                if p["redes"][str(n)] != alvo:
                    erros.append(f"{p['ref']} pino {n} ({nm}) devia estar em {alvo}")

    # Redes
    for rede, ms in sorted(membros.items()):
        if rede in (VCC, GND):
            continue
        tiposr = [m[3] for m in ms]
        if len(ms) == 1:
            erros.append(f"rede {rede} só tem um pino ({ms[0][0]}.{ms[0][2]}): nome errado?")
            continue
        saidas = [m for m in ms if m[3] == "output"]
        outros = [m for m in ms if m[3] in ("tri_state", "open_collector", "bidirectional")]
        if len(saidas) > 1 or (saidas and outros):
            erros.append(f"rede {rede}: saídas em conflito: " + ", ".join(f"{m[0]}.{m[2]}" for m in saidas + outros))
        entradas = [m for m in ms if m[3] == "input"]
        tem_driver = any(t in DRIVERS for t in tiposr)
        passivos = [m for m in ms if m[3] == "passive"]
        if entradas and not tem_driver and not passivos:
            erros.append(f"rede {rede}: entradas sem ninguém dirigindo")
        sobe = pull(rede, VCC)
        if any(m[3] == "open_collector" for m in ms) and not sobe:
            so_teclas = all(m[5] in ("SW",) or m[3] == "open_collector" for m in ms)
            if not so_teclas:
                erros.append(f"rede {rede}: coletor aberto sem resistor de pull-up")
        if tem_driver and not saidas and entradas and not sobe and not pull(rede, GND):
            if not all(m[3] == "open_collector" for m in ms if m[3] in DRIVERS):
                avisos.append(f"rede {rede}: só saídas 3-state, flutua quando ninguém dirige")
        ls = [m for m in ms if m[4] == "LS" and m[3] in ("output", "tri_state")]
        hc = [m for m in entradas if m[4] == "HC"]
        if ls and hc and not sobe:
            erros.append(f"rede {rede}: saída LS ({ls[0][0]}) em entrada HC ({', '.join(m[0] for m in hc)}) "
                         "sem pull-up: o nível alto do LS pode ficar abaixo de 3,5 V")
        elif ls and hc:
            notas.append(f"rede {rede}: saída LS em entrada HC, com pull-up")

    # Barramento: quem dirige e com qual habilitação
    enable = {"X28C256": "~OE", "74HCT574": "~OE", "74HC253": None, "74LS241": None, "LCD2004": "E"}
    for i in range(8):
        drivers = [m for m in membros[f"BUS{i}"] if m[3] in ("tri_state", "bidirectional")]
        if i == 0:
            for ref, num, nm, tp, fam, tipo in drivers:
                p = next(x for x in pecas if x["ref"] == ref)
                por_nome = {nm2: str(n) for n, nm2, _ in tipos[tipo]["pinos"]}
                if tipo == "74HC253":
                    en = p["redes"][por_nome[nm[0] + "~OE"]]
                elif tipo == "74LS241":
                    en = p["redes"][por_nome["1~G" if nm.startswith("1") else "2G"]]
                else:
                    en = p["redes"][por_nome[enable[tipo]]]
                notas.append(f"BUS0 dirigido por {ref} ({tipo}) quando {en} ativo")
        if not pull(f"BUS{i}", VCC):
            erros.append(f"BUS{i} sem pull-up")

    # Microcódigo: os pinos das EEPROMs batem com o emulador
    if sinais:
        for n, ref in enumerate(("U12", "U13", "U14")):
            p = next(x for x in pecas if x["ref"] == ref)
            por_nome = {nm: str(k) for k, nm, _ in tipos["X28C256"]["pinos"]}
            for b in range(8):
                esperado = sinais["bits"][8 * n + b]
                real = p["redes"][por_nome[f"IO{b}"]]
                if real != esperado:
                    erros.append(f"{ref} IO{b}: rede {real!r}, mas o emulador grava {esperado!r} nesse bit")
            for a, rede in enumerate(sinais["endereco"]):
                real = p["redes"][por_nome[f"A{a}"]]
                if real != rede:
                    erros.append(f"{ref} A{a}: rede {real!r}, o microcódigo espera {rede!r}")
        notas.append("pinos das 3 EEPROMs de microcódigo conferidos com o emulador")

    # Protoboards: colunas, desacoplamento e capacitor de reserva
    por_placa = defaultdict(list)
    for p in pecas:
        por_placa[p["placa"]].append(p)
    for placa, ps in por_placa.items():
        if placa == "PAINEL":
            continue
        chips = [p for p in ps if tipos[p["peca"]]["colunas"]]
        col = sum(tipos[p["peca"]]["colunas"] + 1 for p in chips) - (1 if chips else 0)
        desac = sum(1 for p in ps if p["peca"] == "C" and p["valor"] == "100nF"
                    and {p["redes"]["1"], p["redes"]["2"]} == {VCC, GND})
        bulk = sum(1 for p in ps if p["peca"] == "CP" and {p["redes"]["1"], p["redes"]["2"]} == {VCC, GND})
        linha = f"{placa}: {len(chips)} CIs, {col} de {COLUNAS_PROTOBOARD} colunas, {desac} capacitores de 100 nF"
        if col > COLUNAS_PROTOBOARD:
            erros.append(linha + " — não cabe")
        else:
            notas.append(linha)
        if desac < len(chips):
            erros.append(f"{placa}: {len(chips)} CIs e só {desac} capacitores de desacoplamento")
        if not bulk:
            erros.append(f"{placa}: sem capacitor eletrolítico na alimentação")


def controles(esperado, sinais):
    """Controles negativos: cada defeito plantado tem de gerar erro."""
    import copy
    casos = []

    def caso(nome, mexer, trecho):
        d = copy.deepcopy(esperado)
        mexer(d)
        erros.clear(); avisos.clear(); notas.clear()
        verificar(d, sinais)
        casos.append((nome, any(trecho in e for e in erros)))

    def ref(d, r):
        return next(p for p in d["pecas"] if p["ref"] == r)

    caso("sem o pull-up de AUTO (LS279 → HC132)",
         lambda d: d["pecas"].remove(ref(d, "R6")), "AUTO")
    caso("sem um capacitor de desacoplamento",
         lambda d: d["pecas"].remove(ref(d, "C1")), "capacitores de desacoplamento")
    caso("bits SU e CIN trocados na EEPROM",
         lambda d: ref(d, "U13")["redes"].update({"18": "CIN", "19": "SU"}), "U13 IO6")
    caso("rede com nome digitado errado",
         lambda d: ref(d, "U21")["redes"].update({"11": "RCLX"}), "RCLX")
    caso("duas saídas comuns na mesma rede",
         lambda d: ref(d, "U1")["redes"].update({"6": "CLK"}), "saídas em conflito")
    caso("entrada desligada",
         lambda d: ref(d, "U5")["redes"].update({"7": None}), "entrada desligada")
    erros.clear(); avisos.clear(); notas.clear()
    for nome, ok in casos:
        (notas if ok else erros).append(f"controle negativo — {nome}: " + ("detectado" if ok else "NÃO detectado"))


def main():
    saida = Path(arg("--saida", RAIZ / "relatorio"))
    saida.mkdir(parents=True, exist_ok=True)
    esperado = json.loads((RAIZ / "projeto.json").read_text(encoding="utf-8"))
    sinais = json.loads(Path(arg("--sinais")).read_text(encoding="utf-8")) if arg("--sinais") else None
    # Os controles negativos rodam primeiro: eles limpam as listas a cada caso
    guardados = ([], [])
    if sinais:
        controles(esperado, sinais)
        guardados = (list(erros), list(notas))
        erros.clear(); notas.clear()
    dados = esperado
    if arg("--netlist"):
        kicad = ler_kicad(arg("--netlist"), esperado["tipos"])
        comparar(esperado, kicad)
        dados = {**esperado, "pecas": [kicad[r] for r in sorted(kicad)]}
        for p in dados["pecas"]:
            p["redes"] = {k: p["redes"][k] for k in sorted(p["redes"], key=int)}
    verificar(dados, sinais)
    erros.extend(guardados[0]); notas.extend(guardados[1])
    (saida / "netlist.json").write_text(json.dumps(dados, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    texto = ["# Verificação do PC 74xx", ""]
    texto += [f"ERRO   {e}" for e in erros] + [f"AVISO  {a}" for a in avisos] + [f"ok     {n}" for n in notas]
    texto += ["", f"{len(erros)} erro(s), {len(avisos)} aviso(s)"]
    (saida / "verificacao.txt").write_text("\n".join(texto) + "\n", encoding="utf-8")
    print("\n".join(texto))
    sys.exit(1 if erros else 0)


if __name__ == "__main__":
    main()
