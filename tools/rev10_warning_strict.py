"""Original emergency-window contract, separate from weaker rail-floor screen."""
import argparse
from itertools import product
from pathlib import Path
import xml.etree.ElementTree as E
from rev10_warning_budget import audit, LEADS

# Historical allocations: simulation/video/test_atx_capture_contract.py.
# Not the actual U59 threshold; reserve illustrative, not a measured error.
EMERGENCY = 4.941077434887237
RESERVE = .010
WINDOW = 3.32
MARKER = 'PASS 63 IC original warning window 108 rail corners five leads six negatives; physical qualification BLOCKED'


def window(v, i, cap, r, lead, valid=True, clock=True):
    threshold = EMERGENCY + RESERVE
    # A lead cannot repair an initially out-of-contract supply, absent
    # warning, or stopped clock. Return None rather than count these as 0us.
    if not valid or not clock or v <= threshold:
        return None
    return lead + max(0., v-threshold-i*r)*cap/i


def qualifies(*args, **kwargs):
    w = window(*args, **kwargs)
    return w is not None and w >= WINDOW


def screen(cap):
    corners = [(v,i,cap*f,r) for v,i,f,r in product(
        (4.9,5.,5.1),(.25,.5,1.,1.5),(.5,.8,1.),(0,.05,.1))]
    assert len(corners)==108
    invalid=sum(window(*c,0) is None for c in corners)
    counts=[sum(qualifies(*c,lead) for c in corners) for lead in LEADS]
    print('Historical emergency threshold + reserve V:', EMERGENCY+RESERVE)
    print('Initial rail precondition failed:', invalid, '/108')
    print('Warning lead us:', LEADS, 'strict window passes:', counts)
    assert invalid==36 and counts==sorted(counts) and counts[-2:]==[72,72]
    missing=sum(qualifies(*c,10,valid=False) for c in corners)
    stopped=sum(qualifies(*c,10,clock=False) for c in corners)
    assert missing==stopped==0
    # Explicit failing cases, even with plentiful stored energy.
    negatives=[(4.9,.25,cap,0,10,True,True),
               (EMERGENCY+RESERVE,.25,cap,0,10,True,True),
               (5.1,.25,cap,0,10,False,True),
               (5.1,.25,cap,0,10,True,False),
               (5.,1.5,cap*.5,.1,0,True,True),
               (5.,1.5,cap*.5,.1,3,True,True)]
    assert all(not qualifies(*c) for c in negatives)
    assert qualifies(5.,1.5,cap*.5,.1,5)
    print('No-warning and stopped-clock cases:', missing, stopped, '/108')
    print('OPEN: historical target only; actual U59, source regulation/lead, clock, drain and DQ validity require qualification.')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('netlist',type=Path)
    a=p.parse_args()
    screen(audit(E.parse(a.netlist).getroot()))
    print(MARKER)


if __name__=='__main__':
    main()
