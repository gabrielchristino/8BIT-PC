"""POR fanout candidates, exact historical XML endpoints, conditional timing.
No qualified drive, PVT, recovery/removal or physical reset guarantee.
"""
import argparse
from itertools import product
import unittest
from xml.etree import ElementTree as ET

ROOT=('U55','9')
RING=frozenset((('U1','4'),('U1','13'),('U2','1'),('U2','13'),('U3','1'),('U3','13')))
VIDEO=frozenset((('U202','1'),('U202','13')))
CPU=frozenset((('U8','1'),('U8','13')))
OLD=RING|VIDEO|CPU
# Logical aliases only, not assigned physical designators.
LATCH=('ATX_FF','1')
QUAL=('ATX_FF','13')
ALL=OLD|{LATCH,QUAL}
A=frozenset((('U1','4'),('U1','13'),('U2','1'),('U2','13')))
B=(RING-A)|CPU|{QUAL}


def screen_groups(groups, buffers, cap=8, route=10):
    flat=[pin for group in groups for pin in group]
    if len(flat)!=len(ALL) or set(flat)!=ALL or len(groups)!=buffers+1:
        raise ValueError('lost/duplicate POR endpoint')
    return tuple(route+cap*(len(group)+(buffers if i==0 else 0))
                 for i,group in enumerate(groups))


DIRECT=(ALL,)
REUSE=(VIDEO|{LATCH},A,B)
DEDICATED=(frozenset(),A,RING-A,CPU|VIDEO,{LATCH,QUAL})


def audit_xml(root):
    nets={n.get('name'):{(p.get('ref'),p.get('pin')) for p in n.findall('node')}
          for n in root.findall('./nets/net')}
    if nets.get('POR_N')!=OLD|{ROOT}:
        raise ValueError('POR baseline endpoint drift')
    if nets.get('RAM_CE_N')!={('U55','8'),('U40','20')}:
        raise ValueError('CE independence drift')
    if nets.get('POWER_GOOD_N')!={('U59','1'),('U55','1'),('U55','13')}:
        raise ValueError('local supervisor drift')
    if nets.get('PH2')!={('U2','5'),('U2','12'),('J2','3')}:
        raise ValueError('PH2 baseline endpoint drift')
    print('PASS historical XML POR/CE/local supervisor/PH2 exact endpoints')


def classify(arrivals):
    # Existing design engineering guard: 2ns after launch, 1ns before
    # next 32ns edge. This is a screen, not a silicon recovery spec.
    return min(arrivals)>=2 and max(arrivals)<=31


def ring_profiles(qmin,bmin,route):
    total=passed=0
    # Relative clock skew +/-3ns. Both groups on one buffer stage.
    for q,ba,bb in product((qmin,13),(bmin,10),(bmin,10)):
        for routes in product((0,route),repeat=6):
            for skew in product((-3,3),repeat=6):
                a=tuple(q+(ba if i<4 else bb)+routes[i]-skew[i] for i in range(6))
                total+=1
                passed+=classify(a)
    return total,passed


class Distribution(unittest.TestCase):
    def test_loads(self):
        for cap in (8,10):
            for name,groups,buffers in (('direct',DIRECT,0),('reuse',REUSE,2),('dedicated',DEDICATED,4)):
                print('ATX_POR_LOAD',cap,name,screen_groups(groups,buffers,cap))
        self.assertEqual(screen_groups(DIRECT,0),(106,))
        self.assertEqual(screen_groups(REUSE,2),(50,42,50))
        self.assertEqual(screen_groups(DEDICATED,4),(42,42,26,42,26))
        self.assertEqual(max(screen_groups(REUSE,2,10)),60)
        self.assertEqual(max(screen_groups(DEDICATED,4,10)),50)
        self.assertTrue(CPU<=B and RING-A<=B)
        self.assertTrue(VIDEO<=REUSE[0])

    def test_partition_negatives(self):
        for bad in ((REUSE[0],A-{('U1','4')},B),
                    (REUSE[0]|{QUAL},A,B),
                    (REUSE[0],A,B-{QUAL}|{('U40','20')})):
            with self.assertRaisesRegex(ValueError,'lost/duplicate'):
                screen_groups(bad,2)

    def test_release_screen(self):
        # Min 1.5ns is an illustrative borrowed buffer assumption, not
        # guaranteed ACT08 min. Zero minimum remains the bounding screen.
        optimistic=ring_profiles(4,1.5,3)
        zero_min=ring_profiles(0,0,3)
        self.assertEqual(optimistic,(32768,32768))
        self.assertEqual(zero_min,(32768,21824))
        self.assertFalse(classify((33,20,20,20,20,20)))
        self.assertFalse(classify((-1,20,20,20,20,20)))
        print('ATX_POR_RELEASE optimistic/zero_min',optimistic,zero_min)
        print('BLOCKED load proxy, zero-min release, physical clock skew and emergency assertion')

    def test_vendor_reference_and_layout_contract(self):
        # TI SCAS535E p5 ACT08 1..10ns, SCAS520J p6 ACT74
        # rising Q 4..13ns: only under the reference test conditions.
        # Do not replace the zero-min counterexample with these numbers.
        self.assertEqual(ring_profiles(4,1,3),(32768,32768))
        def margin(skew,route,qmin=4,bmin=1):
            return qmin+bmin-skew-2,31-(13+10+route+skew)
        self.assertEqual(margin(3,3),(0,2))
        self.assertEqual(margin(3,5),(0,0))
        self.assertEqual(margin(2,5),(1,1))
        self.assertLess(min(margin(2,5,0,0)),0)
        self.assertLess(min(margin(4,3)),0)
        self.assertLess(min(margin(2,7)),0)
        # Separate conditional feedback hold with engineering guard2ns.
        self.assertEqual(3-1-2,0)
        self.assertEqual(3-.5-2,.5)
        self.assertLess(0-.5-2,0)
        print('ATX_POR_REFERENCE_MARGIN_NS',margin(3,3),margin(2,5))
        print('BLOCKED actual min/max, capacitance, skew, feedback hold and non-ring reset')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--netlist')
    a=p.parse_args()
    if a.netlist:
        audit_xml(ET.parse(a.netlist).getroot())
    unittest.main(argv=['por-distribution'],verbosity=2)
