"""Generate a manual front panel from the tested integrated Digital circuit."""
import argparse
from copy import deepcopy
from pathlib import Path
import xml.etree.ElementTree as E


def kind(e):
    return e.findtext('elementName')


def label(e):
    return e.findtext('./elementAttributes/entry/string[2]')


def pos(e, x, y):
    e.set('x', str(x))
    e.set('y', str(y))


def element(k, key, value, x, y):
    e = E.Element('visualElement')
    E.SubElement(e, 'elementName').text = k
    a = E.SubElement(E.SubElement(e, 'elementAttributes'), 'entry')
    E.SubElement(a, 'string').text = key
    E.SubElement(a, 'string').text = value
    pos(E.SubElement(e, 'pos'), x, y)
    return e


def panel(root):
    es, ws = root.find('visualElements'), root.find('wires')
    inputs = {label(e): e for e in es if kind(e) == 'In'}
    outputs = {label(e): e for e in es if kind(e) == 'Out'}
    controls = 'ZERO ONE ATX_PG_RAW RESET_REQ_N POWER_GOOD_N CLK_SRAM CLK_CAPTURE CLK_31M25'.split()
    keys = [f'KEY_{r}_{c}' for r in range(8) for c in range(8)]
    assert set(inputs) == set(controls + keys)
    assert len(outputs) == 203
    assert not any((label(e) or '').startswith('PANEL_') for e in es if kind(e) == 'Tunnel')
    # Leave every existing wire and logic element intact, translated below the panel.
    for p in [e.find('pos') for e in es] + [p for w in ws for p in w]:
        pos(p, int(p.get('x')), int(p.get('y')) + 2600)
    def text(s, x, y):
        es.append(element('Text', 'Description', s, x, y))
    def move(e, x, y, index):
        k = kind(e)
        old = e.find('pos')
        name = f'PANEL_{index}'
        es.append(element('Tunnel', 'NetName', name, int(old.get('x')), int(old.get('y'))))
        pos(old, x, y)
        tx = x + 80 if k == 'In' else x - 80
        es.append(element('Tunnel', 'NetName', name, tx, y))
        w = E.SubElement(ws, 'wire')
        pos(E.SubElement(w, 'p1'), min(x, tx), y)
        pos(E.SubElement(w, 'p2'), max(x, tx), y)
    text('ISA-1 | FRONT PANEL | manual ideal clocks / diagnostic ROM', 80, 20)
    text('Boot: ZERO=0, ONE=1; ATX_PG_RAW=1, RESET_REQ_N=1, POWER_GOOD_N=1. Pulse SRAM, CAPTURE, MASTER separately in this order.', 80, 60)
    text('Controls (click inputs)', 80, 120)
    for i, n in enumerate(controls):
        move(inputs[n], 220, 180 + i * 60, i)
    text('Keyboard matrix: row / column (ideal contacts)', 620, 120)
    for i, n in enumerate(keys):
        r, c = divmod(i, 8)
        move(inputs[n], 700 + c * 240, 180 + r * 60, i + 8)
    priority = ['RUN_N', 'POR_N', 'ATX_FAULT_N', 'RAM_WE_N', 'WRITE_ACTIVE', 'READ_ACTIVE', 'H', 'V', 'VGA_HSYNC_N', 'VGA_VSYNC_N']
    priority += [f'{p}{i}' for p, count in [('PC', 16), ('OP', 8), ('IMM', 8), ('ACC', 8), ('OPB', 8), ('OUT', 8), ('BUS', 8), ('MAR_L', 8), ('MAR_H', 8), ('RGB_BIT', 6), ('IN', 8), ('KSEL_Q', 8)] for i in range(count)]
    assert len(priority) == len(set(priority)) and set(priority) <= set(outputs)
    order = priority + [n for n in outputs if n not in priority]
    text('Diagnostics (status, PC, registers, bus, video, keyboard; remaining internal signals)', 80, 720)
    for i, n in enumerate(order):
        c, r = divmod(i, 20)
        move(outputs[n], 240 + c * 280, 800 + r * 60, 72 + i)
    text('Original logic below. Use zoom to inspect. Green-check toolbar runs the unchanged regression.', 80, 2100)
    return root


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--system', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    root = panel(E.parse(a.system).getroot())
    a.output.parent.mkdir(parents=True, exist_ok=True)
    E.indent(root)
    E.ElementTree(root).write(a.output, encoding='utf-8', xml_declaration=True)


if __name__ == '__main__':
    main()
