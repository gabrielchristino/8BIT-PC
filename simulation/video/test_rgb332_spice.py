"""Electrical simulation of one RGB ladder with lumped and distributed fixtures."""

import re
import subprocess
import tempfile
import unittest
from pathlib import Path

from rgb332_ladder import LOAD, RED_GREEN, RG_SHUNT, SWITCH_RESISTANCE, voltage


STEPS = ((200, 4), (360, 7), (520, 0))
RON = SWITCH_RESISTANCE[1]
REFERENCE = 3.3


def switch_control(bit, on_reference, *, initial=3, steps=STEPS, slow_bit=2):
    # Delay the selected highest bit by 6 ns relative to the others.
    high = bool(initial & (1 << bit)) == on_reference
    points = [('0', int(high))]
    for instant, code in steps:
        next_high = bool(code & (1 << bit)) == on_reference
        if high != next_high:
            edge = instant + (6 if bit == slow_bit else 0) + (2 if next_high else 0)
            points.extend(((f'{edge}n', int(high)), (f'{edge + 1}n', int(next_high))))
            high = next_high
    return ' '.join(f'{when} {value}' for when, value in points)


def measure(load_pf, *, cable, length_m=5.0, weights=RED_GREEN, shunt=RG_SHUNT,
            initial=3, steps=STEPS):
    if cable and length_m <= 0:
        raise ValueError('Cable length must be positive')
    scale = length_m / 5.0
    lines = [
        'Rev10 switched resistor channel',
        f'VREF ref 0 {REFERENCE}',
        f'R_SHUNT driver 0 {shunt}',
        '.options method=gear reltol=1e-6',
        'C_SOURCE driver 0 24p',
        f'R_RECEIVER output 0 {LOAD}',
        f'C_RECEIVER output 0 {load_pf}p',
    ]
    if not cable:
        lines.append('V_LINK driver output 0')
    # 5 m example, 75 ohms by sqrt(L/C), 25 ns by sqrt(L*C).
    # Retain connector delay and reflections with a distributed RLC ladder.
    sections = 64
    for section in range(sections if cable else 0):
        start = 'driver' if section == 0 else f'cable{section}'
        end = 'output' if section == sections - 1 else f'cable{section + 1}'
        lines.extend((f'R_LINE{section} {start} series{section} {.5 * scale / sections}',
                      f'L_LINE{section} series{section} {end} {1875e-9 * scale / sections}',
                      f'C_LINE{section} {end} 0 {333.333e-12 * scale / sections}'))
    for bit, weight in enumerate(weights):
        lines.extend((f'R_WEIGHT{bit} bit{bit} driver {weight}',
                      f'C_SWITCH{bit} bit{bit} 0 20p'))
        for suffix, source in (('h', 'ref'), ('l', '0')):
            control = switch_control(bit, suffix == 'h', initial=initial, steps=steps,
                                     slow_bit=len(weights)-1)
            lines.extend((f'V{bit}{suffix} control{bit}{suffix} 0 PWL({control})',
                          f'B{bit}{suffix} {source} bit{bit} '
                          f'I=V({source},bit{bit})*(1e-9+V(control{bit}{suffix})/{RON})'))
    lines.extend(('.tran 0.1n 800n 0 0.1n', '.meas tran initial FIND v(output) AT=150n'))
    for name, (instant, _) in zip(('carry', 'white', 'blank'), steps, strict=True):
        for metric in ('min', 'max'):
            lines.append(f'.meas tran {name}_{metric} {metric} v(output) FROM={instant + 128}n TO={instant + 159}n')
    lines.append('.end')
    with tempfile.TemporaryDirectory() as tmp:
        circuit = Path(tmp) / 'rgb332.cir'
        circuit.write_text('\n'.join(lines) + '\n', encoding='ascii')
        process = subprocess.run(['ngspice', '-b', str(circuit)], check=True,
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=10)
    matches = re.findall(r'(?m)^(initial|(?:carry|white|blank)_(?:min|max))\s*=\s*([-+\d.eE]+)', process.stdout)
    if len(matches) != 7:
        raise ValueError(process.stdout)
    return {label: float(value) for label, value in matches}


class Rgb332Spice(unittest.TestCase):
    def test_lumped_load(self):
        results = measure(400, cable=False)
        weights = tuple(weight + RON for weight in RED_GREEN)
        def steady_voltage(code):
            return voltage(code, weights, RG_SHUNT, LOAD, REFERENCE)

        self.assertAlmostEqual(results['initial'], steady_voltage(3), delta=.001)
        for name, code in (('carry', 4), ('white', 7), ('blank', 0)):
            for edge in ('min', 'max'):
                with self.subTest(transition=name, edge=edge):
                    self.assertAlmostEqual(results[f'{name}_{edge}'], steady_voltage(code), delta=.007)
        print(f"75-ohm lumped receiver with 400pF at 128..159ns: {results}")

    def test_reference_1p5m_cable(self):
        results = measure(30, cable=True, length_m=1.5)
        weights = tuple(weight + RON for weight in RED_GREEN)
        resistance = .5 * 1.5 / 5
        errors = {}
        for name, code in (('carry', 4), ('white', 7), ('blank', 0)):
            settled = voltage(code, weights, RG_SHUNT, LOAD + resistance, REFERENCE) * LOAD / (LOAD + resistance)
            errors[name] = max(abs(results[f'{name}_{edge}'] - settled) for edge in ('min', 'max'))
        print(f'1.5m cable, 30pF receiver, errors at 128..159ns: {errors}', flush=True)
        for name, error in errors.items():
            with self.subTest(transition=name):
                self.assertLessEqual(error, .007)

    def test_reference_cable_exposes_unclosed_margin(self):
        results = measure(30, cable=True)
        weights = tuple(weight + RON for weight in RED_GREEN)
        # Account for cable conductor resistance in the DC reference.
        settled_carry = voltage(4, weights, RG_SHUNT, LOAD + .5, REFERENCE) * LOAD / (LOAD + .5)
        worst_carry_error = max(abs(results[f'carry_{edge}'] - settled_carry) for edge in ('min', 'max'))
        self.assertGreater(worst_carry_error, .007)
        print(f"5m cable, 30pF receiver exploratory negative: carry error={worst_carry_error:.6f}V")

    def test_excessive_load_capacitance(self):
        results = measure(2000, cable=True)
        self.assertGreater(results['blank_min'], .007)
        print(f"5m cable, 2nF receiver negative: {results['blank_min']:.6f}V minimum at 128..159ns")


if __name__ == '__main__':
    unittest.main(verbosity=2)
