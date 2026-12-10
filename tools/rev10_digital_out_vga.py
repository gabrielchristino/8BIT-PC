"""Netlist-backed U32 -> U301/U302 functional integration; no analog model."""
import argparse
from pathlib import Path
import xml.etree.ElementTree as ET
import rev10_digital_out as out
import rev10_digital_vga as vga


def vectors():
    q = None
    for word in range(256):
        for step in range(8):
            clk = int(1 <= step <= 3)
            bus = word if step < 2 else word ^ 255
            if step == 1:
                q = word
            va, vb = step & 1, (step >> 1) & 1
            hs, vs = (word + step) & 1, ((word + step) >> 1) & 1
            rgb = ['X'] * 6 if q is None else [str(((q >> i) & 1) & (va if i < 4 else vb)) for i in range(6)]
            yield out.bits(bus) + [str(x) for x in (clk, va, vb, hs, vs, 1)] + out.bits(q) + rgb + [str(hs), str(vs)]


def render(pins, rows, mutant=False):
    root = ET.Element('circuit')
    ET.SubElement(root, 'version').text = '1'
    ET.SubElement(root, 'attributes')
    elements = ET.SubElement(root, 'visualElements')
    wires = ET.SubElement(root, 'wires')

    def el(kind, x, y, label=None):
        e = ET.SubElement(elements, 'visualElement')
        ET.SubElement(e, 'elementName').text = kind
        a = ET.SubElement(e, 'elementAttributes')
        if label is not None:
            en = ET.SubElement(a, 'entry')
            ET.SubElement(en, 'string').text = 'Label'
            ET.SubElement(en, 'string').text = label
        ET.SubElement(e, 'pos', x=str(x), y=str(y))
        return a

    def wire(x, y, xx, yy):
        w = ET.SubElement(wires, 'wire')
        ET.SubElement(w, 'p1', x=str(x), y=str(y))
        ET.SubElement(w, 'p2', x=str(xx), y=str(yy))

    last = {}
    for i, (a, b, dest) in enumerate(rows):
        y = 100 + i * 140
        inp = 1-i if mutant and i < 2 else i
        el('In', 360, y, pins[inp+2]); wire(360, y, 400, y)
        el('D_FF', 400, y); wire(460, y, 500, y)
        if i == 0:
            el('In', 160, y+20, pins[11]); wire(160, y+20, 280, y+20)
        else:
            wire(280, y-120, 280, y+20)
        wire(280, y+20, 400, y+20)
        el('Out', 560, y-40, pins[19-i]); wire(500, y, 500, y-40); wire(500, y-40, 560, y-40)
        if i < 6:
            out.require(a == pins[19-i], 'register-to-VGA mapping')
            wire(500, y, 800, y)
        else:
            el('In', 760, y, a); wire(760, y, 800, y)
        if b not in last:
            el('In', 600, y+40, 'VCC' if b == '+5V' else b); wire(600, y+40, 720, y+40)
        else:
            wire(720, last[b], 720, y+40)
        last[b] = y+40
        wire(720, y+40, 800, y+40)
        el('And', 800, y); el('Out', 940, y+20, dest); wire(860, y+20, 940, y+20)
    a = el('Testcase', 160, 1300, 'ISA1_OUT_VGA')
    e = ET.SubElement(a, 'entry'); ET.SubElement(e, 'string').text = 'Testdata'
    d = ET.SubElement(e, 'testData')
    header = [f'BUS{i}' for i in range(8)] + ['CLK_OUT'] + list(vga.INPUTS[6:]) + [f'OUT{i}' for i in range(8)] + list(vga.OUTPUTS)
    ET.SubElement(d, 'dataString').text = '\n'+' '.join(header)+'\n'+'\n'.join(' '.join(row) for row in vectors())+'\n'
    ET.SubElement(root, 'measurementOrdering'); ET.indent(root)
    return root


def selftest():
    table = list(vectors())
    out.require(len(table) == 2048 and all(len(r) == 30 for r in table), 'vector dimensions')
    q = None; clk = 0; errors = 0; captured = set(); colors = set()
    for row in table:
        bus = sum(int(row[i]) << i for i in range(8)); c, va, vb, hs, vs, vcc = map(int, row[8:14])
        if not clk and c:
            q = bus; captured.add(q)
        out.require(row[14:22] == out.bits(q), 'capture/hold oracle')
        if q is not None:
            expected = [str(((q >> i) & 1) & (va if i < 4 else vb)) for i in range(6)]
            out.require(row[22:28] == expected, 'RGB oracle')
            colors.add(tuple(expected)); errors += (q & 1) != ((q >> 1) & 1)
        out.require(row[28:] == [str(hs), str(vs)] and vcc == 1, 'sync oracle')
        clk = c
    out.require(len(captured) == 256 and len(colors) == 64 and errors == 1024, 'coverage')
    good = render(out.PINS, vga.EXPECTED)
    bad = render(out.PINS, vga.EXPECTED, True)
    out.require(ET.tostring(good) != ET.tostring(bad), 'mutation')
    print('PASS integration oracle: 2048 rows, 256 captures, 64 colors, 1024 predicted register mismatches')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--selftest', action='store_true'); p.add_argument('--netlist', type=Path); p.add_argument('--output', type=Path)
    args = p.parse_args()
    if args.selftest:
        selftest()
    else:
        root = ET.parse(args.netlist).getroot()
        pins, rows = out.extract(root), vga.extract(root)
        args.output.mkdir(parents=True, exist_ok=True)
        for name, mutant in [('isa1-out-vga.dig', False), ('isa1-out-vga-mutant.dig', True)]:
            ET.ElementTree(render(pins, rows, mutant)).write(args.output/name, encoding='utf-8', xml_declaration=True)
