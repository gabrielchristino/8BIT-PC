#!/usr/bin/env python3
"""Audita conectividade, ISA e margens pré-layout da Rev. 9 integrada."""

from argparse import ArgumentParser
from dataclasses import dataclass
from pathlib import Path
from xml.etree.ElementTree import ParseError, parse

from build_rev9_integrated import (
    CLK_CAPTURE, CLK_SRAM, DRV_A, DRV_Y, MUX_D, MUX_S, MPN_DRIVER, MPN_FLASH, MPN_RAM, RAM_D, ROOT,
    build_bus_sheet, build_clock_sheet, build_program_sheet, build_sram_sheet,
)
from verify_design_9 import CAPTURE_NETLIST, verify_capture


DEFAULT_NETLIST = ROOT / "rev9_integrated.net"
RESERVE = 1.0  # ns total por comparação: diferença de chegada + trilhas.


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    root = parse(path).getroot()
    parts = {part.get("ref"): part.findtext("value") for part in root.findall("./components/comp")}
    pins = {}
    drivers = {}
    for net in root.findall("./nets/net"):
        signal = net.get("name").lstrip("/")
        for node in net.findall("node"):
            key = (node.get("ref"), int(node.get("pin")))
            require(key not in pins, f"Pino duplicado: {key}")
            pins[key] = signal
            if node.get("pintype") in ("output", "tri_state", "bidirectional"):
                drivers.setdefault(signal, set()).add(key)
    return parts, pins, drivers


def connect_check(path):
    parts, pins, drivers = read(path)
    verify_capture(CAPTURE_NETLIST)
    phase_parts, phase_pins, _ = read(CAPTURE_NETLIST)
    for ref, value in phase_parts.items():
        require(parts.get(ref) == value, f"Componente de fases/captura mudou: {ref}")
    for (ref, pin), signal in phase_pins.items():
        if (ref, pin) == ("U3", 6):
            want = "PH4_N"
        elif (ref, pin) == ("U1", 6):
            want = "PH0_N"
        elif (ref, pin) == ("U3", 9):
            want = "FRAME_CLK"
        elif (ref, pin) == ("U4", 4):
            want = "REQ_BLOCK"
        elif (ref, pin) == ("J1", 3):
            want = "CLK_EXT"
        elif ref in ("U5", "U6", "U7") and signal == "CLK_31M25":
            want = CLK_CAPTURE
        elif signal == "RESET_N":
            want = "RESET_REQ_N" if ref == "J1" else "POR_N" if ref in ("U1", "U2", "U3") else "RUN_N"
        else:
            want = signal
        got = pins.get((ref, pin), "")
        require(got == want or (got.startswith("unconnected-") and want.startswith("unconnected-")),
                f"Fases/captura: {ref}.{pin}: {got} != {want}")
    reset = {1: "POR_N", 2: "RESET_REQ_N", 3: "FRAME_CLK", 4: "+5V", 5: "REQ_SAMPLE_N", 6: "REQ_BLOCK", 7: "GND",
             9: "RUN_N", 10: "+5V", 11: "FRAME_CLK", 12: "REQ_SAMPLE_N", 13: "POR_N", 14: "+5V"}
    pc_clock = {1: "RUN_N", 2: "PC_STEP", 3: CLK_SRAM, 4: "+5V", 5: "PC_CLK", 7: "GND",
                10: "+5V", 11: "GND", 12: "GND", 13: "GND", 14: "+5V"}
    for ref, connections in (("U8", reset), ("U9", pc_clock)):
        require(parts.get(ref) == "SN74ACT74D", f"CI inesperado em {ref}")
        for pin, signal in connections.items():
            require(pins.get((ref, pin)) == signal, f"Reset/clock: {ref}.{pin} deve ser {signal}")

    for sheet in (build_program_sheet(), build_bus_sheet(), build_sram_sheet(), build_clock_sheet()):
        for ref, model, value, nets in sheet.parts:
            require(parts.get(ref) == value, f"Componente inesperado em {ref}: {parts.get(ref)}")
            for pin, signal in nets.items():
                require(pins.get((ref, pin)) == signal, f"{ref}.{pin}: esperado {signal}, obtido {pins.get((ref, pin))}")
            if ref.startswith(("U", "X")):
                cap = f"C{ref[1:]}"
                rail = "+3V3" if ref in ("X56", "U51") else "+5V"
                require(parts.get(cap) == "100nF" and (pins.get((cap, 1)), pins.get((cap, 2))) == (rail, "GND"),
                        f"Desacoplamento ausente em {ref}")

    # Teste da tabela a partir dos pinos A/B/C, D0..D7 e Y efetivamente exportados.
    for op in range(256):
        signals = {f"OP{bit}": (op >> bit) & 1 for bit in range(8)}
        signals.update({"GND": 0, "DST5_PRE": signals["OP4"] & signals["OP2"]})
        selected = sum(signals[pins["U44", pin]] << bit for bit, pin in enumerate(MUX_S))
        write_req = signals[pins["U44", MUX_D[selected]]]
        require(pins["U44", 5] == "WRITE_REQ" and write_req == int((op >> 2) & 7 == 5 and op & 3 != 2),
                f"Intertravamento ou código de escrita incorreto: OP={op:#04x}")
        for bit in range(8):
            ref = f"U{bit + 22}"
            selected = sum(signals[pins[ref, pin]] << bit for bit, pin in enumerate(MUX_S))
            source = ("IMM", "ADD" if not op & 32 else "NAND", "MEM_DATA", "IN")[op & 3]
            expected = "GND" if source == "IN" and bit >= 2 else f"{source}{bit}"
            require(pins[ref, MUX_D[selected]] == expected, f"Fonte de BUS{bit} incorreta para OP={op:#04x}")
    for bit in range(8):
        require(drivers[f"BUS{bit}"] == {(f"U{22 + bit}", 5)}, f"BUS{bit} tem mais de um driver")
        require(drivers[f"DQ{bit}"] == {("U40", RAM_D[bit]), ("U41", DRV_Y[bit])}, f"Drivers DQ{bit} incorretos")
        require(drivers[f"MEM_DATA{bit}"] == {("U51", DRV_Y[bit])}, f"Driver MEM_DATA{bit} incorreto")
        require({key for key, signal in pins.items() if signal == f"DQ{bit}"} ==
                {("U40", RAM_D[bit]), ("U41", DRV_Y[bit]), ("U51", DRV_A[bit])},
                f"Carga adicional não orçada em DQ{bit}")
    for net, output in (("CLK_31M25", 16), (CLK_CAPTURE, 3), (CLK_SRAM, 6)):
        require(drivers[net] == {("U58", output)} and sum(signal == net for signal in pins.values()) == 7,
                f"Ramo {net} deve ter um driver e seis cargas")
    require(pins.get(("J1", 5), "unconnected-").startswith("unconnected-"), "J1.5 deve ficar isolado do POR")
    require(parts["U41"] == MPN_DRIVER, "Buffer de escrita diferente do modelo cronometrado")
    require({signal: drivers.get(signal) for signal in ("STORE_OE_N", "RAM_OE_N", "RAM_WE_N")} ==
            {"STORE_OE_N": {("U46", 6)}, "RAM_OE_N": {("U46", 8)}, "RAM_WE_N": {("U47", 6)}},
            "OE/WE devem vir diretamente das saídas complementares dos flip-flops")
    registered_memory_cases(pins)
    for ref in ("U14", "U15", "U20", "U21"):
        require(parts[ref] == MPN_FLASH and pins[ref, 2] == "GND", f"Flash/banco incorreto em {ref}")
    require(parts["U40"] == MPN_RAM, "SRAM diferente do modelo cronometrado")


def registered_memory_cases(pins):
    """Exercita as equações nos pinos e as bordas que registram OE e WE."""
    gates = (("U49", (1, 2, 13), 12), ("U49", (3, 4, 5), 6), ("U48", (4, 5), 6))
    d_inputs = (("U46", 2), ("U46", 12), ("U47", 2))
    for tags in ((0, 1), (1, 0), (0, 0), (1, 1)):
        for run in (0, 1):
            for pending in tags:
                states = []
                for phase in (4, 0, 1, 2, 3):
                    signals = {"PH0_N": phase != 0, "PH4_N": phase != 4,
                               "PH1": phase == 1, "PENDING": pending, "PENDING_N": not pending}
                    for ref, inputs, output in gates:
                        signals[pins[ref, output]] = all(signals[pins[ref, pin]] for pin in inputs)
                    store, read, write = (bool(run and signals[pins[key]]) for key in d_inputs)
                    require(not (store and read) and (not write or store), "Arbitragem registrada violada")
                    states.append((store, read, write))
                inactive = (False, False, False)
                active = (bool(pending), not pending, False)
                expected = [inactive, inactive, (*active[:2], bool(pending)), active, active]
                require(states == (expected if run else [inactive] * 5), f"Janelas de memória inválidas: {states}")


def deferred_write_cases():
    """Confere a equivalência de DQ encaminhado enquanto a escrita é pendente."""
    for operations in (("W", "R", "W", "R"), ("R", "W", "R"), ("W", "W", "R")):
        physical = {0x123: 0x5A, 0x124: 0xA5}
        architectural = physical.copy()
        address = 0x123
        pending = None
        for index, operation in enumerate(operations):
            forwarded = pending
            if pending:
                require(pending[0] == address, "MAR mudou antes da escrita postergada")
                physical[pending[0]] = pending[1]
            pending = None
            if operation == "W":
                data = 0x40 + index
                architectural[address] = data
                pending = address, data
            else:
                data = forwarded[1] if forwarded else physical[address]
                require(data == architectural[address], "Leitura consecutiva divergiu da ISA")
                # Uma leitura que grava MAR altera o endereço após ler DQ.
                if index == 1:
                    address = 0x124
        if pending:
            physical[pending[0]] = pending[1]
        require(physical == architectural, "Commit postergado perdeu uma escrita")


def reset_cases():
    """Confere captura, tag e PC na fronteira dos ciclos de drain e retomada."""
    for store_accepted in (False, True):
        request_sample, run = True, True
        committed, captures, pc_edges = [], [], []
        accepted_writes = int(store_accepted)
        # Estado anterior à fronteira 0: instr. acabou e seu tag está pronto.
        tag = store_accepted
        for index, request_n in enumerate((False, False, False, True, True, True)):
            exec_allow = request_sample and run
            pc_step = exec_allow
            pending = tag and exec_allow
            request_sample, run = request_n, request_sample
            if not run:
                pending = False
            if pending:
                committed.append(index)
            pc_edges.append(pc_step)
            captures.append(request_sample and run)
            tag = False  # O único STORE do caso foi o anterior ao drain.
        require(len(committed) == accepted_writes, "Reset perdeu a escrita já aceita")
        require(captures == [False, False, False, False, True, True], "Captura durante drain/reset")
        require(pc_edges == [True, False, False, False, False, True], "PC avançou durante reset ou pulou PC=0 na retomada")


@dataclass(frozen=True)
class Margin:
    name: str
    pins: str
    interval: str
    requirement: str
    raw: float


def timing_margins():
    # Timings referidos à subida no ramo de fase. A reserva de 1 ns inclui
    # skew entre os ramos, interconexão e tolerância de período.
    # ACT74 Q# sobe em 4..13 ns e desce em 3..11,5 ns.
    # ACT11 máx. 10,5 ns. ACT244 habilita em 1..10,5 ns sob 50 pF.
    pc_op_valid = 13 + 15 + 70
    cap_early, cap_late = 128 + 4, 128 + 13
    bus_valid = pc_op_valid + 18.4
    cap_deadline = cap_early - 2.5
    req_valid = max(pc_op_valid + 18.4, pc_op_valid + 10 + 14.1)
    we_on_max = 64 + 11.5
    we_off_min, we_off_max = 96 + 4, 96 + 13
    dq_write_max = 64 + 11.5 + 10.5
    dq_read_max = 64 + 11.5 + 7
    receiver_max = 5  # LVTH244A, 3,0–3,6 V e 50 pF, arredondado para cima.
    old_read_off_max = 13 + 7
    new_writer_on_min = 64 + 3 + 1
    old_writer_off_max = 13 + 10.5
    new_read_on_min = 64 + 3
    address_change_min = cap_early + 1.5
    dq_release_min = 160 + 4 + 1.5
    return (
        Margin("Fase: setup", "U1–U3 CLK→Q→D", "3–13", "D estável 3,5 ns antes de t=32", 32 - 13 - 3.5),
        Margin("Seleção de destino", "U14.DQ→U4.A/B/C, U2.Q→U4.G1→U5–U7.D", "101–119", "setup D de 3,5 ns em t=128", 128 - 3.5 - 119),
        Margin("Hold do decodificador", "U2.Q(PH3)↓→U4.Y→U5–U7.D", "≥133,8", "hold ≥0 em t=128", 5.8),
        Margin("IMM→todos os D", "U15.DQ/U14.DQ→U22–U29.Y→U30–U34.D", "≤116,4", "D válido até t=129,5", cap_deadline - max(bus_valid, pc_op_valid + 14.1)),
        Margin("ULA→todos os D (inclusive ACC e OPB)", "U20/U21.DQ e U14.DQ→U22–U29.Y→U30–U34.D", "≤116,4", "D válido até t=129,5", cap_deadline - max(bus_valid, cap_late + 12 + 70 - 160 + 14.1)),
        Margin("SRAM→todos os D, seletor", "U14.DQ→U22–U29.S/Y→U30–U34.D", "≤116,4", "D válido até t=129,5", cap_deadline - bus_valid),
        Margin("IN→todos os D", "U35/U36.Q sincronizado→U22–U29.Y→U30–U34.D", "≤116,4", "condicional a sincronizador resolvido", cap_deadline - max(bus_valid, 13 + 13 + 14.1)),
        Margin("Hold ULA→ACC/OPB", "U30/U31.CLK→Q→U20/U21.A/DQ→U22–U29.Y→D", "+5,5 após captura", "hold do 574 ≥1 ns; tOH Flash=0", 1.5 + 4 - 1),
        Margin("Hold SRAM→MAR", "U33/U34.CLK→Q→U40.A/DQ→U51→U22–U29.Y→D", "+9,6 após captura", "hold do 574 ≥1 ns", 1.5 + 3 + 1.1 + 4 - 1),
        Margin("Hold por troca de opcode", "PC_CLK↑→U10.Q→U14→U22–U29.Y", "≥173,4", "D válido até captura tardia +1 ns", 160 + 4 + 4.2 + 5.2 - cap_late - 1),
        Margin("Banco de escrita: estágio seguinte", "PH4→U42.Q→U43.D, FRAME_CLK→U43.CLK", "≤153", "setup de 2,5 ns antes de t=164", 164 - 2.5 - (cap_late + 12)),
        Margin("WRITE_REQ estável no tag", "U14.DQ→U48.3/U44.Y→U45.2", f"≤{req_valid:g}", "setup D de 3,5 ns em t=128", 128 - 3.5 - req_valid),
        Margin("PENDING → autorização registrada", "U3.9→U45.11→U45.8/.9→U49/U48→U46/U47.D",
               "D ≤36,5; autorização em t=64", "setup D ≥3,5 ns", 64 - 26 - 10.5 - 3.5),
        Margin("Fase → janelas registradas", "PH0_N/PH4_N→U49→U46.D; PH1→U48→U47.D",
               "D ≤23,5 após CLK", "setup D ≥3,5 ns no próximo tick", 32 - 13 - 10.5 - 3.5),
        Margin("Largura de ~WE", "U47.6→U40.27", f"{we_on_max:g}–{we_off_min:g}", "tPWE ≥9 ns", we_off_min - we_on_max - 9),
        Margin("Setup DQ de escrita", "U46.6→U41.1/.19→U41.Y→U40.DQ", f"DQ ≤{dq_write_max:g}; WE↑≥{we_off_min:g}",
               "tSD ≥9 ns", we_off_min - dq_write_max - 9),
        Margin("Hold DQ de escrita", "U46.6→U41→U40.DQ (inclui troca de U43 na virada)", f"WE↑≤{we_off_max:g}; DQ liberável ≥{dq_release_min:g}",
               "tHD ≥0 ns", dq_release_min - we_off_max),
        Margin("Setup de endereço antes de WE↓", "U33/U34.Q→U40.A; U47.6→U40.27", "A ≤−7; WE↓≥67", "tSA ≥0 ns", 74),
        Margin("Setup de endereço antes de WE↑", "U33/U34.Q→U40.A; MAR anterior", "A ≤−7; WE↑≥100", "tAW ≥10 ns", 97),
        Margin("Hold de endereço", "U33/U34.Q→U40.A", f"WE↑≤{we_off_max:g}; A muda ≥{address_change_min:g}",
               "tHA ≥0 ns", address_change_min - we_off_max),
        Margin("Leitura→escrita consecutiva (5 pF)", "U46.8→U40.22/DQ; U46.6→U41.1/.19/Y",
               f"Hi-Z ≤{old_read_off_max:g}; escrita ≥{new_writer_on_min:g}", "sem sobreposição em DQ", new_writer_on_min - old_read_off_max),
        Margin("Escrita→leitura física consecutiva", "U46.6→U41.Y; U46.8→U40.DQ",
               f"Hi-Z ≤{old_writer_off_max:g}; leitura ≥{new_read_on_min:g}", "sem sobreposição em DQ", new_read_on_min - old_writer_off_max),
        Margin("Leitura física até D (30 pF)", "U46.8→U40.22/DQ→U51→U22–U29.Y→D", f"D ≤{dq_read_max + receiver_max + 14.1:g}",
               "D válido até t=129,5", cap_deadline - dq_read_max - receiver_max - 14.1),
        Margin("Leitura lógica encaminhada", "U43.Q→U41.Y→U51→U22–U29.Y→D", f"D ≤{dq_write_max + receiver_max + 14.1:g}",
               "D válido até t=129,5", cap_deadline - dq_write_max - receiver_max - 14.1),
        Margin("Setup de PC_LOAD", "U14.DQ→U16/U17→U10–U13.LOAD#", "≤117,5", "setup ≥5,3 ns antes de PC_CLK≥164", 164 - 5.3 - 117.5),
        Margin("Tag pendente no limite do ciclo", "U45.5→U54.8→U45.12; FRAME_CLK", "D ≤151; CLK≥164", "setup ≥3,5 ns", 164 - 3.5 - 151),
        Margin("PC_STEP registrado", "PH4→U54.6→U9.2", "D ≤151; CLK em t=160", "setup ≥3,5 ns", 160 - 3.5 - 151),
        Margin("Inibição de captura no ciclo de drain", "FRAME_CLK→U8.6→U4.4→U5–U7.D", "REQ_BLOCK ≤26; Y inativo ≤36", "setup ≥3,5 ns em t=128", 128 - 3.5 - 36),
        Margin("Reset funcional após escrita em voo", "U47.6→U40.27; FRAME_CLK→U8.9",
               f"WE↑≤{we_off_max:g}; RUN↓≥167", "terminar escrita antes de limpar RUN", 167 - we_off_max),
    )


def report(path=DEFAULT_NETLIST, *, regression_only=False):
    connect_check(path)
    deferred_write_cases()
    reset_cases()
    print("[PASS] Netlist: 4 fontes, 5 destinos, reset, 256 opcodes, WRITE_REQ independente e bloqueio de 0x16.")
    print("[PASS] BUS tem um mux/bit; U41 é unidirecional; OE/WE registrados conferidos para R→W, W→R, R→R, W→W e reset.")
    print("[PASS] Reset funcional: drain inclusive com STORE em voo, ausência de PC/captura em reset e primeira execução no endereço zero.")
    print("Pré-layout: 5 V regulados (CDC328A 4,75–5,25 V), 0–70 °C; ACT conforme carga de ensaio, até 50 pF.")
    print("Flash -70 conforme a tabela AC, Cypress 30 pF para dado e 5 pF para Hi-Z. Reserva de skew/roteamento: 1 ns por comparação.")
    print("XO local 31,25 MHz por padrão, J8 em 1–2. J1.3 opcional com J8 em 2–3. Autorizações referidas a subidas.")
    print("Os três ramos têm seis entradas ACT74. Reserva de 1 ns inclui 0,5 ns do CDC328A em mesma polaridade.")
    print("Imagens sem alteração: U14=rom_op.bin; U15=rom_imm.bin; U20=alu_add.bin; U21=alu_nand.bin (A16=0).")
    print("| Caminho | Pinos | Janela ns | Requisito | Margem líquida ns |")
    print("| --- | --- | --- | --- | ---: |")
    margins = timing_margins()
    for item in margins:
        print(f"| {item.name} | {item.pins} | {item.interval} | {item.requirement} | {item.raw - RESERVE:+.1f} |")
    qualification_pending = (
        "Cypress caracteriza Hi-Z a 5 pF e dado a 30 pF. Falta validar carga, polarização e temporização de DQ no layout.",
        "Faltam extração do clock, DRC final e qualificação de PS/2.",
    )
    for pending in qualification_pending:
        print(f"[PENDENTE] {pending}")
    print("Limites na carga real: SRAM tHZOE ≤54,0 ns (68 − 13 − 1) e tOE ≤33,9 ns (128,5 − 75,5 − 5 − 14,1), com endereço estável.")
    print("Limite de desligamento do ACT244: 53,0 ns (67 − 13 − 1). OE fecha em t=160 e só reabre em t=64 do ciclo seguinte.")
    print("O supervisor local mantém POR na partida; U55 sincroniza a liberação. J1.5 fica isolado; J1.4 é o reset funcional.")
    print("Queda de alimentação pode truncar SRAM volátil. Use J1.4 para reset funcional em serviço.")
    print("Reset funcional mantido: RUN_N=0, anel/FRAME_CLK em operação, PC_CLK e clocks de destino baixos, WE alto.")
    print("Liberação: U8 sincroniza em dois limites de ciclo. A primeira volta lê PC=0 antes do primeiro incremento; ROM atual começa com OUT de IMM.")
    print("\nFontes primárias (limites aplicados às referências da tabela):")
    print("U14/U15/U20/U21 SST39SF010A-70-4C-PHE, Tabela 7-1: https://ww1.microchip.com/downloads/aemDocuments/documents/MPD/ProductDocuments/DataSheets/SST39SF010A-SST39SF020A-SST39SF040-Data-Sheet-DS20005022.pdf")
    print("U40 CY7C199CN-15PXC, p. 6/8: https://www.mouser.com/datasheet/2/100/CYPR_S_A0000248026_1-2540441.pdf")
    print("U41 SN74ACT244DWR, §§5.5–5.6: https://www.ti.com/lit/gpn/SN74ACT244")
    print("U51 SN74LVTH244ADW, Ci, bus-hold e tabela de comutação: https://www.ti.com/lit/gpn/SN74LVTH244A")
    print("U22–U29/U44 CD74ACT151M96, §4.6: https://www.ti.com/lit/gpn/CD74ACT151")
    print("U30–U34/U42/U43 SN74ACT574DWR, §4.6/4.7: https://www.ti.com/lit/gpn/SN74ACT574")
    print("U10–U13 CD74ACT161M96, timing/switching: https://www.ti.com/lit/gpn/CD74ACT161")
    print("U4 CD74ACT138M96, §4.6: https://www.ti.com/lit/gpn/CD74ACT138")
    print("SN74ACT74D, §4.5/4.6: https://www.ti.com/lit/gpn/SN74ACT74")
    print("Lógica e distribuição, tabelas switching characteristics:")
    for model in ("SN74ACT00", "SN74ACT08", "SN74ACT11", "CDC328A"):
        print(f"https://www.ti.com/lit/gpn/{model}")
    return int(any(item.raw <= RESERVE for item in margins) or (bool(qualification_pending) and not regression_only))


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("netlist", type=Path, nargs="?", default=DEFAULT_NETLIST)
    parser.add_argument('--regression-only', action='store_true', help='Testa regressões e margens; não libera fabricação.')
    args = parser.parse_args()
    try:
        return report(args.netlist, regression_only=args.regression_only)
    except (OSError, ParseError, KeyError, ValueError) as error:
        parser.exit(1, f"[FAIL] {error}\n")


if __name__ == '__main__':
    raise SystemExit(main())
