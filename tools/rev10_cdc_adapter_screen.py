"""Retained CDC328AD clock: conditional adapter budgets, no timing signoff."""
import argparse
from itertools import product
from pathlib import Path
import xml.etree.ElementTree as E

MARKER='PASS CDC328AD adapter screen 19 sinks 7 FF paths 4 load profiles 5 negatives; physical qualification BLOCKED'
ROOTS={'CLK_31M25':'16','CLK_CAPTURE':'3','CLK_SRAM':'6'}
POR={('U55','3'),('U55','11')}


def read(path):
    root=E.parse(path).getroot()
    parts={c.get('ref'):c.findtext('value') for c in root.findall('./components/comp')}
    pins={}
    for net in root.findall('./nets/net'):
        for n in net.findall('node'):
            key=n.get('ref'),n.get('pin')
            assert key not in pins,key
            pins[key]=(net.get('name'),n.get('pintype'))
    return parts,pins


def audit(parts,pins):
    assert sum(r.startswith('U') for r in parts)==63
    assert parts['U58']=='CDC328AD' and parts['X56']=='SG-8101CA 31.250000MHz TCHPB'
    assert parts['R3']=='22R' and parts['R5']=='47k'
    def endpoints(net):return {k for k,v in pins.items() if v[0]==net}
    assert endpoints('CLK_SOURCE')=={('J8','2'),('R5','1'),('U58','12')}
    assert endpoints('XO_OUT')=={('R3','1'),('X56','3')}
    assert endpoints('XO_DAMPED')=={('R3','2'),('J8','1')}
    assert endpoints('CLK_EXT')=={('J8','3'),('J1','3')}
    assert all(pins['X56',i][0]=='+3V3' for i in ('1','4'))
    assert pins['X56','2'][0]==pins['R5','2'][0]=='GND'
    assert all(pins['U58',str(i)][0]=='GND' for i in (1,4,7,9,10,13,15))
    assert all(pins['U58',str(i)][0]=='+5V' for i in (11,14))
    for i in ('2','5','8'):
        n,t=pins['U58',i];assert n.startswith('unconnected-') and t=='output+no_connect' and endpoints(n)=={('U58',i)}
    groups={}
    for name,pin in ROOTS.items():
        assert pins['U58',pin]==(name,'output')
        group=endpoints(name)-{('U58',pin)}
        assert all(pins[k][1]=='input' and parts[k[0]]=='SN74ACT74N' and k[1] in ('3','11') for k in group)
        groups[name]=group
    assert list(map(len,groups.values()))==[6,7,6]
    clocks=set().union(*groups.values());assert len(clocks)==19
    edges=set()
    for src,dst in product(clocks,repeat=2):
        for q in (('5','6') if src[1]=='3' else ('9','8')):
            n=pins[src[0],q][0];d='2' if dst[1]=='3' else '12'
            if n==pins[dst[0],d][0]:edges.add((src,dst,n))
    assert {e[2] for e in edges}=={'PH0','PH1','PH2','PH3','PH4','POR_STAGE'} and len(edges)==7
    assert (('U55','3'),('U55','11'),'POR_STAGE') in edges
    return groups,edges


def evaluate(groups,edges):
    # SCAS327B pp3-5: 4.75..5.25 V, 50pF timing fixture, 0.5ns
    # same-phase output skew, 1ns pulse skew. Ci=3pF typical, not max.
    # SCAS520J pp5-7: ACT74 Ci=3pF typical; CLK-Q 3..13ns envelope,
    # setup 3.5ns, CLK pulse >=6ns. Retain prior 1ns hold guard + 1ns reserve.
    # 45% oscillator duty at 15pF from existing repo U58 screen.
    assert 4.75<=4.9<=5.1<=5.25 and not (4.75<=4.5 and 5.5<=5.25)
    alternatives={'current':groups,'POR together':{n:g-POR for n,g in groups.items()}|{'CLK_POR_STAGE':POR}}
    results={}
    for name,leaves in alternatives.items():
        assert set().union(*leaves.values())==set().union(*groups.values())
        assert sum(map(len,leaves.values()))==19
        cut=[e for e in edges if not any(e[0] in g and e[1] in g for g in leaves.values())]
        assert len(cut)==(1 if name=='current' else 0)
        for cap in (3,5,8,10):
            headroom={n:50-len(g)*cap for n,g in leaves.items()}
            print(name,'input proxy pF',cap,'route+adapter+probe headroom pF',headroom)
        for label,extra,skew in (('compact',5,.25),('short',10,.5),('adapter',15,1),('stress',25,2.5)):
            # Equal lumped overhead on each leaf, not extracted PCB or breadboard values.
            passes=sum(all(len(g)*cap+extra<=50 for g in leaves.values()) for cap in (3,5,8,10))
            hold=3-1-1-skew-(.5 if cut else 0)
            setup=32-13-5-3.5-1-skew-(.5 if cut else 0)
            print(name,label,'load corners',passes,'/4','direct hold/setup ns',hold,setup)
            results[name,label]=(passes,hold,setup)
    assert results['current','short']==(2,0,8.5)
    assert results['POR together','short']==(2,.5,9)
    assert results['POR together','adapter'][1]==0
    assert results['POR together','stress'][1]<0
    assert 32*.45-1>6
    # XO load budget with actual jumper, resistor and 47k pulldown topology:
    # 15pF reference, input capacitance typical only. No cap assigned to R5 itself.
    for ci in (3,5,8,10):print('XO input C proxy pF',ci,'remaining source route/jumper/probe budget pF',15-ci)
    print('OPEN unequal-load skew, voltage thresholds/slew, source jumper state, actual parasitics, cross-domain reset/WE and all other timing; no schematic change')


def joint_budget(groups, edges):
    from rev10_pdn_screen import droop_mv
    from rev10_dc_source_budget import limits
    # Reuse prior illustrative source and local pulse conditions; these
    # are allocations, not measured parasitics or a regulator selection.
    lo, hi = limits(5.1, .01, .025, 3., .015)
    floor, reserve = 4.75, .010
    assert hi <= 5.25
    cross = [e for e in edges if not any(e[0] in g and e[1] in g for g in groups.values())]
    assert len(cross) == 1
    rows = {}
    for name, extra, skew, loop in (('compact',5,.25,2),('short',10,.5,5),('adapter',15,1,10),('stress',25,2.5,20)):
        load = max(len(g)*5+extra for g in groups.values())
        xo = 5+extra  # same overhead proxy at source, not actual routing
        hold = 3-1-1-skew-.5
        drop = droop_mv(25,2,32,50,loop)
        rail = lo-drop/1000
        margin = rail-floor-reserve
        ok = load <= 50 and xo <= 15 and hold > 0 and margin > 0
        rows[name] = ok
        print(f'Joint clock/PDN {name}: leaf {load}pF, XO {xo}pF, hold {hold:.3f}ns, droop {drop:.2f}mV, rail {rail:.5f}V, guard {margin:.5f}V, conditional pass {ok}')
    assert rows == {'compact':True,'short':False,'adapter':False,'stress':False}
    # Stronger imposed pulse rejects even a 5nH loop at the same supply.
    assert lo-droop_mv(50,1,32,50,5)/1000 < floor+reserve
    assert lo-droop_mv(25,2,32,50,20)/1000 < floor+reserve
    # Upper DC limit is not an overshoot bound; VGA has a narrower envelope.
    assert hi > 5.1
    print('OPEN measured skew/load/PDN, rail overshoot, actual source, VGA rail and independent supervisor. Prefer compact clock module for physical trial; no signoff.')


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('netlist',type=Path);a=p.parse_args()
    parts,pins=read(a.netlist);groups,edges=audit(parts,pins)
    for k,n in ((('U58','15'),'+5V'),(('U58','2'),'CLK_CAPTURE'),(('U55','12'),'GND'),(('J8','1'),'CLK_SOURCE'),(('X56','4'),'+5V')):
        try:audit(parts,pins|{k:(n,pins[k][1])})
        except AssertionError:pass
        else:raise AssertionError('negative accepted '+str(k))
    print('PASS five topology negatives')
    evaluate(groups,edges)
    joint_budget(groups,edges)
    print(MARKER)

if __name__=='__main__':main()
