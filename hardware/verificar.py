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
        if p["peca"] in ("X28C256", "62256") and p["redes"]["22"] == GND:   # /OE no GND: saída sempre ligada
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
            so_teclas = all(m[5] in ("SW", "DIODO") or m[3] == "open_collector" for m in ms)
            if not so_teclas:
                erros.append(f"rede {rede}: coletor aberto sem resistor de pull-up")
        if tem_driver and not saidas and entradas and not sobe and not pull(rede, GND):
            if not all(m[3] == "open_collector" for m in ms if m[3] in DRIVERS):
                avisos.append(f"rede {rede}: só saídas 3-state, flutua quando ninguém dirige")
        # Saídas com nível alto TTL: LS (2,7 V) e EEPROM, RAM e LCD (2,4 V garantidos).
        # Uma entrada HC pede 3,5 V; sem pull-up, só HCT (2,0 V) é garantido.
        ttl = [m for m in ms if m[3] in ("output", "tri_state", "bidirectional")
               and (m[4] == "LS" or m[5] in ("X28C256", "62256", "LCD2004"))]
        hc = [m for m in entradas + [m for m in ms if m[3] == "bidirectional"] if m[4] == "HC"]
        if ttl and hc and not sobe:
            erros.append(f"rede {rede}: saída de nível TTL ({ttl[0][0]}) em entrada HC ({', '.join(sorted({m[0] for m in hc}))}) "
                         "sem pull-up: o nível alto pode ficar abaixo de 3,5 V (ponha um pull-up ou use a versão HCT)")
        elif ttl and hc:
            notas.append(f"rede {rede}: saída de nível TTL em entrada HC, com pull-up")

    # Barramento: quem dirige e com qual habilitação
    enable = {"X28C256": "~OE", "62256": "~OE", "74HCT574": "~OE", "74HC541": "~OE1", "74HC299": "~OE1", "74HCT541": "~OE1", "74HCT299": "~OE1", "LCD2004": "E"}
    for i in range(8):
        drivers = [m for m in membros[f"BUS{i}"] if m[3] in ("tri_state", "bidirectional")]
        if i == 0:
            for ref, num, nm, tp, fam, tipo in drivers:
                p = next(x for x in pecas if x["ref"] == ref)
                por_nome = {nm2: str(n) for n, nm2, _ in tipos[tipo]["pinos"]}
                if tipo == "SW":
                    continue
                en = p["redes"][por_nome[enable[tipo]]]
                notas.append(f"BUS0 dirigido por {ref} ({tipo}) quando {en} ativo")
        if not pull(f"BUS{i}", VCC):
            erros.append(f"BUS{i} sem pull-up")

    # Microcódigo: os pinos das EEPROMs batem com o emulador
    if sinais:
        for n, ref in enumerate(("U6", "U7")):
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
        notas.append("pinos das 2 EEPROMs de microcódigo conferidos com o emulador")

    # Oscilador RC do 74HC14: no pior caso (histerese mínima) o período é
    # 0,49 R C. Um passo são 4 pulsos, e o LCD só acompanha até 20 mil passos/s.
    def valor(v):
        v = v.replace("u", "e-6").replace("n", "e-9")
        m = {"k": 1e3, "M": 1e6}
        for k, mult in m.items():
            if k in v:
                a, _, b = v.partition(k)
                return float(a or 0) * mult + (float(b) * mult / 10 ** len(b) if b else 0)
        return float(v.rstrip("F"))
    por_ref = {p["ref"]: p for p in pecas}
    if all(r in por_ref for r in ("R1", "C_OSC")):
        r, c = valor(por_ref["R1"]["valor"]), valor(por_ref["C_OSC"]["valor"].rstrip("F"))
        passos = 1 / (0.49 * r * c) / 4
        tipico = 1 / (0.9 * r * c) / 4
        linha = (f"oscilador: no máximo {tipico / 1000:.1f} mil passos/s (típico) e {passos / 1000:.1f} mil "
                 f"no pior caso do 74HC14 (R1 {por_ref['R1']['valor']}, C {por_ref['C_OSC']['valor']})")
        if passos > 20000:
            erros.append(linha + ": passa de 20 mil e o LCD não acompanha")
        else:
            notas.append(linha)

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

    caso("sem os pull-ups do barramento",
         lambda d: d["pecas"].remove(ref(d, "RN1")), "BUS3 sem pull-up")
    caso("sem os pull-ups do microcódigo",
         lambda d: d["pecas"].remove(ref(d, "RN2")), "rede BO_N")
    caso("sem um capacitor de desacoplamento",
         lambda d: d["pecas"].remove(ref(d, "C1")), "capacitores de desacoplamento")
    caso("bits P1 e P2 trocados na EEPROM",
         lambda d: ref(d, "U7")["redes"].update({"16": "P2", "17": "P1"}), "U7 IO4")
    caso("rede com nome digitado errado",
         lambda d: ref(d, "U19")["redes"].update({"11": "RCLX"}), "RCLX")
    caso("duas saídas comuns na mesma rede",
         lambda d: ref(d, "U1")["redes"].update({"8": "RESET_N"}), "saídas em conflito")
    caso("EEPROM comandando um chip HC (74HC138 no lugar do HCT)",
         lambda d: (d["tipos"].__setitem__("74HC138", {**d["tipos"]["74HCT138"], "familia": "HC"}),
                    ref(d, "U3").update({"peca": "74HC138"})), "saída de nível TTL")
    caso("oscilador rápido demais (R1 de 1k)",
         lambda d: ref(d, "R1").update({"valor": "1k"}), "LCD não acompanha")
    caso("entrada desligada",
         lambda d: ref(d, "U5")["redes"].update({"11": None}), "entrada desligada")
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
    texto = ["# Verificação do PC 74xx mini", ""]
    texto += [f"ERRO   {e}" for e in erros] + [f"AVISO  {a}" for a in avisos] + [f"ok     {n}" for n in notas]
    texto += ["", f"{len(erros)} erro(s), {len(avisos)} aviso(s)"]
    (saida / "verificacao.txt").write_text("\n".join(texto) + "\n", encoding="utf-8")
    print("\n".join(texto))
    sys.exit(1 if erros else 0)


if __name__ == "__main__":
    main()
