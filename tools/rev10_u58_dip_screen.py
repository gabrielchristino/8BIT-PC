"""U58 DIP feasibility: actual direct FF crossings, conditional clock envelopes.
No replacement is qualified. Input C and route load sweeps are sensitivity
proxies, not guaranteed maximum capacitance or physical timing evidence.
"""
import argparse
from itertools import product
from pathlib import Path
import xml.etree.ElementTree as ET

ROOTS={'CLK_31M25':'16','CLK_CAPTURE':'3','CLK_SRAM':'6'}
RING={('U1','3'),('U1','11'),('U2','3'),('U2','11'),('U3','3')}
FRAME={('U3','11')}
POR={('U55','3'),('U55','11')}
CAP={('U5','3'),('U5','11'),('U6','3'),('U6','11'),('U7','3'),('U9','11'),('U55','11')}
RAM={('U45','3'),('U46','3'),('U46','11'),('U47','3'),('U9','3'),('U55','3')}
MARKER='PASS U58 DIP feasibility 19 clock sinks 7 direct FF paths four negatives; replacement BLOCKED'


def read(path):
    root=ET.parse(path).getroot()
    parts={e.get('ref'):e.findtext('value') for e in root.findall('./components/comp')}
    pins={}
    for net in root.findall('./nets/net'):
        for n in net.findall('node'):
            k=(n.get('ref'),n.get('pin'))
            assert k not in pins,k
            pins[k]=(net.get('name'),n.get('pintype'))
    return parts,pins


def audit(parts,pins):
    assert sum(r.startswith('U') for r in parts)==63
    assert parts['U58']=='CDC328AD' and parts['U201']=='CD74ACT244E'
    assert parts['X56']=='SG-8101CA 31.250000MHz TCHPB'
    assert parts['R3']=='22R' and parts['R5']=='47k'
    assert pins['U58','12']==('CLK_SOURCE','input')
    assert pins['X56','3']==('XO_OUT','output') and pins['R3','1'][0]=='XO_OUT'
    assert all(pins['U58',str(i)][0]=='GND' for i in (1,4,7,9,10,13,15))
    assert all(pins['U58',str(i)][0]=='+5V' for i in (11,14))
    groups=[]
    for net,pin in ROOTS.items():
        group={k for k,v in pins.items() if v==(net,'input')}
        assert {k for k,v in pins.items() if v[0]==net}==group|{('U58',pin)}
        assert pins['U58',pin]==(net,'output')
        assert all(parts[k[0]]=='SN74ACT74N' for k in group)
        groups.append(group)
    assert groups==[RING|FRAME,CAP,RAM]
    # Reconstruct all direct Q / inverted-Q to D paths among master FFs.
    clocks=set().union(*groups)
    edges=set()
    for src,dst in product(clocks,repeat=2):
        q=('5','6') if src[1]=='3' else ('9','8')
        d='2' if dst[1]=='3' else '12'
        for qp in q:
            if pins[src[0],qp][0]==pins[dst[0],d][0]:
                edges.add((src,dst,pins[src[0],qp][0]))
    expected={(('U1','3'),('U1','11'),'PH0'),(('U1','11'),('U2','3'),'PH1'),
              (('U2','3'),('U2','11'),'PH2'),(('U2','11'),('U3','3'),'PH3'),
              (('U3','3'),('U1','3'),'PH4'),(('U3','3'),('U3','11'),'PH4'),
              (('U55','3'),('U55','11'),'POR_STAGE')}
    assert edges==expected,edges
    return groups,edges


def screen(groups,edges):
    regroup=[RING|FRAME,CAP-POR,RAM-POR,POR]
    original=set().union(*groups)
    # Both ring feedback and FRAME, and both POR stages, stay on one leaf.
    for leaves in (groups,regroup):
        assert len(set().union(*leaves))==sum(map(len,leaves))==19
        assert set().union(*leaves)==original
    profiles=[('ACT direct',groups,1,10,15,6.2),
              ('ACT staged regroup',regroup,2,10,15,6.2),
              ('ABT direct',groups,1,3.5,15,3.6),
              ('ABT staged regroup',regroup,2,3.5,15,3.6),
              ('ABT direct regroup, hypothetical 50pF XO',regroup,1,3.5,50,3.6)]
    result={}
    for name,leaves,stages,typ,xolim,spread in profiles:
        # Ci=3.5 pF is typical only for ABT, not a guaranteed maximum.
        # 50 pF is the datasheet timing load, not absolute drive limit.
        # Use 2/5/10/15 pF route/probe proxy at each output and 3/5/8/10pF per FF.
        counts=tuple(map(len,leaves));cuts=[e for e in edges if not any(e[0] in g and e[1] in g for g in leaves)]
        passes=0
        for cin,wire in product((3,5,8,10),(2,5,10,15)):
            src=typ*(len(leaves) if stages==1 else 1)+wire
            root=typ*len(leaves)+wire if stages==2 else 0
            passes+=int(src<=xolim and root<=50 and max(counts)*cin+wire<=50)
        # Duty-cycle reference 45%, independent edge delays. Threshold/load
        # mismatch, slew, and board skew NOT included in this pulse proxy.
        pulse=32*.45-stages*spread
        # SCAS520J CLK->Q min 3ns at reference test load; use prior 1ns
        # hold guard, 1ns extra reserve, and 0.5ns board skew assumption.
        direct_hold=3-1-1-.5-(spread if cuts else 0)
        cross_proxy=3-1-1-.5-spread
        print(name,counts,'load',passes,'/16; pulse ns',round(pulse,2),
              'direct FF cuts',len(cuts),'direct hold ns',round(direct_hold,2),
              'other crossing proxy ns',round(cross_proxy,2))
        result[name]=(passes,round(pulse,2),len(cuts),round(direct_hold,2),round(cross_proxy,2))
    assert result['ACT direct'][0]==0
    assert result['ACT staged regroup'][1]<6
    assert result['ABT staged regroup'][1]>6 and result['ABT staged regroup'][2]==0
    assert result['ABT staged regroup'][3]==.5 and result['ABT staged regroup'][4]<0
    # Sensitivity of the selected ABT staged root to unknown ABT input C.
    for ci in (3.5,5,8,10):
        passes=sum(ci+wire<=15 and 4*ci+wire<=50 and 6*cin+wire<=50
                   for cin,wire in product((3,5,8,10),(2,5,10,15)))
        print("ABT staged root Ci proxy pF",ci,"load corners",passes,"/16")
    # Even the unsplit six-FF group exceeds reference load at 10pF per input.
    assert max(map(len,regroup))*10+2>50
    print('OPEN ABT Ci maximum, actual clock slew and skew, phase decoder/CPU/SRAM crossings, POR/WE sequencing, SSO and power; no schematic change')


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('netlist',type=Path);a=p.parse_args()
    parts,pins=read(a.netlist);groups,edges=audit(parts,pins)
    for k,net in ((('U58','15'),'+5V'),(('U1','3'),'CLK_CAPTURE'),
                  (('U55','12'),'GND'),(('U3','12'),'PH2')):
        bad=pins|{k:(net,pins[k][1])}
        try:audit(parts,bad)
        except AssertionError:pass
        else:raise AssertionError('missed mutation '+str(k))
    print('PASS four topology negative controls')
    screen(groups,edges)
    print(MARKER)

if __name__=='__main__':main()
