"""DC source and wiring budget for actual 63-IC candidate; not PSU approval."""
import argparse
from itertools import product
from pathlib import Path
import xml.etree.ElementTree as E

MARKER = 'PASS 63 IC DC source budget 324 design corners six negatives; physical qualification BLOCKED'
FLOOR, CEILING = 4.75, 5.25
# Previous warning and supervisor studies, not a selected replacement.
WARNING = 4.941077434887237 + .010
MIC_START = 5.0629868051251234 + .010


def audit(root):
    parts = {c.get('ref'): c.findtext('value') for c in root.findall('./components/comp')}
    assert sum(k.startswith('U') for k in parts) == 63
    assert parts['U58'] == 'CDC328AD' and parts['U59'] == 'MCP100-475DI/TO'
    pins = {(p.get('ref'), p.get('pin')): n.get('name')
            for n in root.findall('./nets/net') for p in n.findall('node')}
    for k, net in {('J1','1'):'+5V', ('J1','2'):'GND', ('U58','11'):'+5V',
                   ('U58','14'):'+5V', ('U59','2'):'+5V', ('U59','3'):'GND',
                   ('J60','1'):'ATX_PG_RAW', ('J60','2'):'GND',
                   ('U59','1'):'POWER_GOOD_N'}.items():
        assert pins[k] == net, k


def limits(nominal, tolerance, ripple, current, resistance):
    if nominal <= 0 or not 0 <= tolerance < 1 or min(ripple,current,resistance) < 0:
        raise ValueError('invalid DC parameters')
    # Accuracy excludes ripple; aggregate resistance covers supply and
    # return path. Conservative upper limit at no load. No dynamics/ESL.
    return nominal*(1-tolerance)-ripple-current*resistance, nominal*(1+tolerance)+ripple


def meets(lo, hi, threshold):
    return lo > threshold and hi <= CEILING


def screen():
    rows = {}
    for nominal,tol,ripple,i,r in product((5.,5.1,5.15),(.01,.02,.05),
            (0,.025,.05),(.5,1.35,2.54,3.),(.005,.015,.025)):
        lo,hi = limits(nominal,tol,ripple,i,r)
        counts = rows.setdefault(nominal,[0,0,0,0])
        counts[0] += 1
        for j,threshold in enumerate((FLOOR,WARNING,MIC_START),1):
            counts[j] += meets(lo,hi,threshold)
    assert sum(row[0] for row in rows.values()) == 324
    for nominal,row in rows.items():
        print('DC SOURCE nominal V',nominal,'total/rated/strict warning/MIC startup',row)
    # Practical source target example, NOT actual regulator specification.
    for nominal in (5.,5.1,5.15):
        lo,hi=limits(nominal,.01,.025,3.,.025)
        print('1pct +25mV ripple; 3A/25mohm:',nominal,round(lo,6),round(hi,6))
    rmax=(5.1*.99-.025-WARNING)/3
    print('5.10V +/-1%, +/-25mV ripple, 3A, strict warning: R must be below',round(rmax*1000,3),'mohm')
    # Six negatives: three invalid parameters, three inadequate envelopes.
    for args in [(5.,-.01,0,1.,.01),(5.,.01,-.025,1.,.01),(5.,.01,0,1.,-.01)]:
        try: limits(*args)
        except ValueError: pass
        else: raise AssertionError('invalid parameter accepted')
    assert not meets(*limits(5.,.01,.025,3.,.025),WARNING)
    assert not meets(*limits(5.1,.01,.025,3.,.025),WARNING)
    assert not meets(*limits(5.15,.05,0,0,0),FLOOR)
    assert meets(*limits(5.1,.01,.025,3.,.015),WARNING)
    print('OPEN actual PSU accuracy/ripple, path resistance, transient/thermal, early warning and supervisor delay. No selected source or hardware change.')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('netlist',type=Path)
    a=p.parse_args()
    audit(E.parse(a.netlist).getroot())
    screen()
    print(MARKER)


if __name__=='__main__':
    main()
