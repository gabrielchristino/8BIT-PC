"""Static/dynamic design envelope for U59; not a replacement qualification."""
import argparse
from itertools import product
from pathlib import Path
import xml.etree.ElementTree as E
from rev10_power_hold_screen import audit

MARKER = 'PASS 63 IC supervisor envelope 144 design corners six negatives; physical qualification BLOCKED'
FLOOR, CEILING, RESERVE = 4.75, 5.25, .010
# Prior U59 study, simulation/video/test_atx_supervisor_window.py:
# MIC2790 with 112k/10k, 0.1% dividers, threshold and bias limits.
# Not a pin-compatible drop-in; dynamic reference test at 3.3 V only.
MCP = (4.50, 4.75, 4.75)  # best-case assumed release bound for screen only
MIC = (4.820660141538462, 4.9395403386586585, 5.0629868051251234)


def margins(low, high, release, rail_min, rail_max, slope, delay):
    if not FLOOR <= rail_min <= rail_max <= CEILING:
        raise ValueError('rail outside rated window')
    if not 0 < low <= high <= release or slope <= 0 or delay < 0:
        raise ValueError('invalid envelope')
    # Local linear fall AFTER crossing worst-case trip; complete delay
    # includes detector, logic and SRAM deselection. Not data integrity.
    return rail_min-release-RESERVE, low-FLOOR-RESERVE-slope*delay


def screen():
    for name, limits in [('MCP100 optimistic release proxy', MCP), ('MIC2790 historical static proxy', MIC)]:
        for rail in (4.9, 5., 5.1):
            startup, remaining = margins(*limits, rail, 5.25, .05, 0.)
            print(name, 'rail min', rail, 'startup margin V', round(startup,6),
                  'total reaction budget us at .05V/us', round(max(0., remaining/.05),6))
        # No guaranteed positive dynamic bound for either actual part.
    # Hypothetical supervisor target, NOT a named device: threshold center,
    # absolute tolerance, hysteresis, supply minimum, fall rate, total delay.
    results = {}
    for center, tol, hyst, rail, slope, delay in product(
            (4.85,4.90),(.01,.025),(.02,.05),(4.9,5.,5.1),(.01,.05,.1),(.5,2.)):
        m = margins(center-tol,center+tol,center+tol+hyst,rail,5.25,slope,delay)
        row = results.setdefault(rail,[0,0,0,0])
        row[0]+=1; row[1]+=m[0]>0; row[2]+=m[1]>0; row[3]+=min(m)>0
    assert sum(r[0] for r in results.values()) == 144
    for rail,row in results.items():
        print('Hypothetical supervisor, local rail minimum V:',rail,'total/startup/dynamic/both:',row)
    # Six deliberately invalid or insufficient combinations.
    assert margins(*MCP,5.,5.25,.01,0.)[1] < 0
    assert margins(*MIC,5.,5.25,.01,0.)[0] < 0
    assert margins(4.89,4.91,4.93,5.,5.25,.1,2.)[1] < 0
    assert margins(4.89,4.91,4.96,4.9,5.25,.01,.5)[0] < 0
    for args in [(4.89,4.91,4.93,4.7,5.25,.01,.5), (4.89,4.91,4.93,5.,5.26,.01,.5)]:
        try: margins(*args)
        except ValueError: pass
        else: raise AssertionError('out-of-range rail accepted')
    assert min(margins(4.89,4.91,4.93,5.,5.25,.05,.5)) > 0
    print('OPEN: actual candidate, thresholds, response at real ramp, source regulation, reset release, DQ and physical PDN; no hardware change.')


def tps3840_screen():
    # TI SNVSB03E (May 2026), pp. 4, 6, 7. SOT23-5 PL output
    # pins 1/2/3 match function, not footprint; MR/CT additional.
    # PL48DBVR is listed active; PL49 is a family option, not verified
    # orderable. No claim that 30 us applies at small overdrive.
    for nominal in (4.8, 4.9):
        low, high = nominal*.985, nominal*1.015
        release = high+.225
        # The max delay test ends at 10% below the falling threshold.
        # That endpoint is outside the CDC's recommended window.
        test_end = low*.9
        startup = 4.979-release-.010  # prior 5.10 V / 15 mohm case
        budget = max(0., (low-4.75-.010)/.05)
        print(f'TPS3840PL {nominal:.1f}V: trip {low:.4f}..{high:.4f} V, '
              f'release max {release:.4f} V, startup margin {startup:.4f} V, '
              f'reaction budget {budget:.3f} us, delay-test endpoint {test_end:.4f} V')
        assert startup < 0 and test_end < 4.75
        assert budget < 30  # even ignoring the incompatible test condition
        if nominal == 4.8:
            assert low < 4.75
        else:
            assert low > 4.76 and release+.010 > 5.10
    # ATX interface contract: spec-level PWR_OK is not a board-level
    # timing guarantee. R60 47k to GND, independent of HCT leakage.
    assert 2.4/47000 < .0002
    print('OPEN: actual PWR_OK lead to local emergency threshold; '
          'no TPS3840 replacement approved; preserve independent cut.')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('netlist',type=Path)
    a=p.parse_args()
    audit(E.parse(a.netlist).getroot())
    screen()
    tps3840_screen()
    print(MARKER)


if __name__=='__main__':
    main()
