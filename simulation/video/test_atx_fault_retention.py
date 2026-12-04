"""Ideal edge model of ATX warning retention, not a hardware qualification.

U8A/B and U45/U46/U47 follow the existing zero-delay RTL. A separate
fault FF sees the conditioned falling edge of PWR_OK; POR clears it.
An independent admission gate prevents a fresh PENDING at FRAME, but
never gates an already admitted WE pulse. No asynchronous PC/WE gating.
Time is in half-ns ticks: master rising edges every 64 ticks. Coincident
external transitions and clock edges are deliberately outside this model.
"""
import argparse
from itertools import product
from pathlib import Path
import unittest
from xml.etree import ElementTree as ET

PERIOD = 64
FRAME = 5 * PERIOD
WIDTHS = (1, 5, 20, 80, 160, 1000)


class Model:
    def __init__(self, retain=True, guard=True):
        self.retain, self.guard = retain, guard
        self.t = 0
        self.next_edge = PERIOD
        self.pg = False
        self.manual = True
        self.por = False
        self.fault = False
        self.phase = 0
        self.req_sample = self.run = self.pending = self.we = False
        self.store = self.read = False
        self.starts, self.ends, self.admissions, self.stops = [], [], [], []

    @property
    def permit(self):
        return self.pg and not (self.retain and self.fault)

    @property
    def ce_n(self):
        return not self.por

    def _clear_run(self):
        self._set_we(False)
        self.pending = self.store = self.read = False

    def _set_we(self, value):
        if value != self.we:
            (self.starts if value else self.ends).append(self.t)
            self.we = value

    def set_por(self, value):
        self.por = value
        if not value:
            self.phase = 0
            self.fault = self.req_sample = self.run = False
            self._clear_run()

    def set_pg(self, value):
        if self.pg and not value and self.por:
            self.fault = True  # Ideal ACT74 with D=1, /CLR=POR, clock=!PG.
        self.pg = value

    def edge(self):
        if not self.por:
            return
        old_phase, old_run = self.phase, self.run
        # SRAM master-edge flops see OLD phase and PENDING. Opcode 0x15
        # continuously requests a valid write; sampled WRITE_REQ=1.
        if old_run:
            self._set_we(self.pending and old_phase == 1)
            self.store = self.pending and old_phase in (1, 2, 3)
            self.read = not self.pending and old_phase in (1, 2, 3)
        self.phase = (old_phase + 1) % 5
        if self.phase == 0:
            # Generated FRAME rising edge: old U8 outputs sampled together.
            self.pending = old_run and self.req_sample and (self.permit or not self.guard)
            if self.pending:
                self.admissions.append(self.t)
            self.run = self.req_sample
            self.req_sample = self.manual and self.permit
            if old_run and not self.run:
                self.stops.append(self.t)
            if not self.run:
                self._clear_run()

    def advance(self, target, clock=True):
        if target < self.t:
            raise ValueError("time reversed")
        while self.next_edge <= target:
            self.t = self.next_edge
            self.next_edge += PERIOD
            if clock:
                self.edge()
        self.t = target

    def ready(self):
        # Local POR may release before the ATX PWR_OK assertion.
        self.set_por(True)
        self.advance(4 * FRAME)
        assert not self.run and not self.starts and not self.pending
        self.set_pg(True)
        self.advance(7 * FRAME)
        assert self.run and self.pending and not self.we and self.phase == 0
        return self.t


def sweep(retain=True, guard=True):
    stats = dict(cases=0, active=0, completed=0, stopped=0, retained=0,
                 new_admissions=0, worst_drain_ns=0.0)
    for width, offset in product(WIDTHS, range(160)):
        m = Model(retain, guard)
        anchor = m.ready() + PERIOD  # FRAME falling (PH1), as existing TB.
        fault_at = anchor + 2 * offset + 1
        m.advance(fault_at)
        assert m.we == (32 <= offset < 64)
        stats['active'] += m.we
        starts, ends, admissions = len(m.starts), len(m.ends), len(m.admissions)
        was_active, was_pending = m.we, m.pending
        m.set_pg(False)
        m.advance(fault_at + 2 * width)
        m.set_pg(True)
        m.advance(fault_at + 2 * width + 5 * FRAME)
        stats['cases'] += 1
        stats['new_admissions'] += len(m.admissions) - admissions
        stats['stopped'] += bool(m.stops)
        stats['retained'] += not m.run and not m.pending and not m.we
        if m.stops:
            stats['worst_drain_ns'] = max(stats['worst_drain_ns'], (m.stops[0] - fault_at) / 2)
        if retain and guard:
            assert not m.run and not m.pending and not m.we and not m.store and not m.read
            assert not m.ce_n and m.fault  # warning is not emergency POR
            assert len(m.admissions) == admissions, 'new admission after warning'
            assert len(m.starts) - starts <= int(was_pending and not was_active)
            assert len(m.ends) - ends == len(m.starts) - starts + int(was_active)
            assert all(b - a == PERIOD for a, b in zip(m.starts, m.ends))
            stats['completed'] += len(m.ends) - ends
            assert 0 < m.stops[0] - fault_at <= 2 * FRAME
    return stats


class AtxFaultRetention(unittest.TestCase):
    def test_retained_sweep(self):
        s = sweep()
        print('ATX_LATCH_POSITIVE', s)
        self.assertEqual(s['cases'], 960)
        self.assertEqual(s['active'], 192)
        self.assertEqual(s['retained'], 960)
        self.assertEqual(s['new_admissions'], 0)
        self.assertGreater(s['completed'], s['active'])
        self.assertLessEqual(s['worst_drain_ns'], 320)

    def test_negative_controls(self):
        no_latch = sweep(retain=False)
        no_guard = sweep(guard=False)
        print('ATX_LATCH_NEGATIVE_NO_RETENTION', no_latch)
        print('ATX_LATCH_NEGATIVE_NO_ADMISSION_GUARD', no_guard)
        self.assertEqual(no_latch['retained'], 0)
        self.assertLess(no_latch['stopped'], no_latch['cases'])
        self.assertEqual(no_guard['retained'], no_guard['cases'])
        self.assertGreater(no_guard['new_admissions'], 0)

    def test_manual_reset_and_explicit_por_rearm(self):
        m = Model()
        m.ready()
        m.manual = False
        m.advance(m.t + 3 * FRAME)
        self.assertFalse(m.run or m.ce_n or m.fault)
        m.manual = True
        m.advance(m.t + 3 * FRAME)
        self.assertTrue(m.run)
        m.advance(m.t + 1)
        m.set_pg(False)
        m.advance(m.t + 2)
        m.set_pg(True)
        m.advance(m.t + 3 * FRAME)
        self.assertTrue(m.fault)
        for v in (False, True):
            m.manual = v
            m.advance(m.t + 3 * FRAME)
            self.assertFalse(m.run or m.we)
        m.set_por(False)
        self.assertTrue(m.ce_n)
        self.assertFalse(m.fault or m.we)
        m.set_por(True)
        m.advance(m.t + 3 * FRAME)
        self.assertTrue(m.run and not m.ce_n)

    def test_local_fault_and_stopped_clock(self):
        for warning in (False, True):
            m = Model()
            m.ready()
            m.advance(m.t + 2 * PERIOD + 1)
            self.assertTrue(m.we)
            if warning:
                m.set_pg(False)
                m.advance(m.t + 2, clock=False)
                m.set_pg(True)
                m.advance(m.t + 3 * FRAME, clock=False)
                self.assertTrue(m.fault and m.run and m.we)
            self.assertTrue(m.pg)
            m.set_por(False)  # independently asserted local emergency
            self.assertTrue(m.ce_n)
            self.assertFalse(m.we or m.pending or m.run)
            self.assertFalse(m.fault)
            # A cut may truncate WE. Do not assert data integrity here.
            m.advance(m.t + FRAME, clock=False)
            self.assertTrue(m.ce_n and not m.we)


def audit_pins(parts, pins):
    """Actual cumulative XML, not the obsolete 84-IC spare inventory."""
    def expect(key, value):
        if pins.get(key) != value:
            raise ValueError(f'{key}: expected {value}, got {pins.get(key)}')

    def nc(key):
        v = pins.get(key)
        return v is None or v.startswith('unconnected-')

    if len(parts) != 222 or sum(r.startswith('U') for r in parts) != 70:
        raise ValueError('wrong cumulative reference')
    if parts.get('U105') != 'SN74HCT14DR' or parts.get('U54') != 'SN74ACT08D':
        raise ValueError('unexpected logic family')
    for p, v in ((5, 'MAR_H7'), (6, 'SYNC_MODE_N'), (7, 'GND'), (14, '+5V')):
        expect(('U105', p), v)
    for p, q in ((9, 8), (11, 10), (13, 12)):
        expect(('U105', p), 'GND')
        if not nc(('U105', q)):
            raise ValueError('HCT14 spare output occupied')
    for p in (12, 13):
        expect(('U54', p), 'GND')
    if not nc(('U54', 11)):
        raise ValueError('U54D occupied')
    for p, v in ((1, 'POR_N'), (2, 'RESET_REQ_N'), (3, 'FRAME_CLK'), (5, 'REQ_SAMPLE_N'),
                 (6, 'REQ_BLOCK'), (9, 'RUN_N'), (11, 'FRAME_CLK'), (12, 'REQ_SAMPLE_N'), (13, 'POR_N')):
        expect(('U8', p), v)
    for key, value in ((('U54', 8), 'TAG_PENDING'), (('U45', 12), 'TAG_PENDING'),
                       (('U55', 8), 'RAM_CE_N'), (('U40', 20), 'RAM_CE_N'),
                       (('U40', 27), 'RAM_WE_N'), (('U47', 9), 'FLAGS_MR_N'),
                       (('U7', 9), 'KBD_INPUT_RUN_N')):
        expect(key, value)
    ff_free = []
    for ref, mpn in parts.items():
        if 'ACT74' in mpn:
            for unit, group in enumerate(((1, 2, 3, 4, 5, 6), (13, 12, 11, 10, 9, 8)), 1):
                if all(nc((ref, p)) for p in group[4:]) and tuple(pins.get((ref, p)) for p in group[:4]) == ('GND', 'GND', 'GND', '+5V'):
                    ff_free.append((ref, unit))
    if ff_free:
        raise ValueError(f'FF inventory changed: {ff_free}')


def audit_xml(path):
    root = ET.parse(path).getroot()
    parts = {p.get('ref'): p.findtext('value') for p in root.findall('./components/comp')}
    pins = {(n.get('ref'), int(n.get('pin'))): net.get('name').lstrip('/')
            for net in root.findall('./nets/net') for n in net.findall('node')}
    audit_pins(parts, pins)
    for key, value in ((('U105', 8), 'OCCUPIED'), (('U105', 9), 'LIVE'),
                       (('U54', 11), 'OCCUPIED'), (('U8', 2), 'GND'),
                       (('U40', 20), 'GND'), (('U47', 9), 'GND')):
        try:
            audit_pins(parts, pins | {key: value})
        except ValueError:
            pass
        else:
            raise AssertionError(f'missed netlist mutation {key}')
    print('PASS actual 70-IC XML: U105D/E/F, U54D free; no parked ACT74 unit; six mutations rejected')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--netlist', type=Path)
    args = parser.parse_args()
    if args.netlist:
        audit_xml(args.netlist)
    else:
        unittest.main(argv=[__file__], verbosity=2)
