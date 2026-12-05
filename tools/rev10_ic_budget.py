"""Enforce the user's 72-IC ceiling for the active candidate XML.
Historical comparison designs are intentionally excluded. Counts follow the
existing U-reference convention; discrete MOSFETs and the oscillator are
reported separately. This does not qualify substitutions electrically.
"""
import argparse
from collections import Counter
from copy import deepcopy
from pathlib import Path
from xml.etree import ElementTree as ET

LIMIT = 72


def audit(root):
    components = root.findall('./components/comp')
    if not components:
        raise ValueError('empty component inventory')
    refs = set()
    chips = Counter()
    other = Counter()
    for c in components:
        ref = c.get('ref', '')
        if not ref or ref in refs:
            raise ValueError('missing or duplicate reference: ' + ref)
        refs.add(ref)
        value = c.findtext('value', '')
        footprint = c.findtext('footprint', '')
        if not value or not footprint:
            raise ValueError('missing value or footprint: ' + ref)
        family = footprint.split(':', 1)[0]
        if ref.startswith('U'):
            chips[value] += 1
        else:
            # Do not allow ICs hidden by renaming their references. Any
            # new non-U footprint class needs explicit engineering review.
            allowed = {'C': {'Capacitor_SMD'}, 'R': {'Resistor_SMD'},
                       'Q': {'Package_TO_SOT_SMD'}, 'X': {'Oscillator'},
                       'J': {'Connector_PinHeader_2.54mm', 'Connector_IDC', 'ISA1_Video'},
                       'T': {'TestPoint'}}
            if family not in allowed.get(ref[0], set()):
                raise ValueError('unclassified component: ' + ref)
            if ref.startswith('Q') and value != 'AO3400A':
                raise ValueError('unreviewed discrete transistor: ' + ref)
            other[ref[0]] += 1
    total = sum(chips.values())
    if total == 0 or total > LIMIT:
        raise ValueError(f'IC budget exceeded or empty: {total}/{LIMIT}')
    return chips, other


def negatives(root):
    first = next(c for c in root.findall('./components/comp') if c.get('ref').startswith('U'))
    extra = deepcopy(root)
    comps = extra.find('components')
    for i in range(LIMIT - sum(audit(root)[0].values()) + 1):
        c = deepcopy(first)
        c.set('ref', f'U_BUDGET_TEST_{i}')
        comps.append(c)
    duplicate = deepcopy(root)
    duplicate.find('components').append(deepcopy(first))
    renamed = deepcopy(root)
    next(c for c in renamed.findall('./components/comp') if c.get('ref') == first.get('ref')).set('ref', 'R_BUDGET_TEST')
    empty = ET.Element('export')
    for name, specimen, reason in (
            ('73 ICs', extra, 'IC budget'), ('duplicate', duplicate, 'duplicate'),
            ('renamed IC', renamed, 'unclassified'), ('empty XML', empty, 'empty')):
        try:
            audit(specimen)
        except ValueError as exc:
            if reason not in str(exc):
                raise
            print('PASS negative', name, str(exc))
        else:
            raise AssertionError('missed negative: ' + name)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('netlist', type=Path)
    args = p.parse_args()
    root = ET.parse(args.netlist).getroot()
    chips, other = audit(root)
    print('ACTIVE_IC_BUDGET', sum(chips.values()), LIMIT, 'types', len(chips))
    for model, count in sorted(chips.items()):
        print(model, count)
    print('OTHER_REFS', dict(sorted(other.items())))
    negatives(root)
    print('PASS active IC ceiling; no electrical or fabrication approval')


if __name__ == '__main__':
    main()
