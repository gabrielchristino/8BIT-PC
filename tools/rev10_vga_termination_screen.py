"""RGB222 output termination study; no hardware or protection qualification."""
import argparse
from copy import deepcopy
from itertools import product
from pathlib import Path
import xml.etree.ElementTree as E

MARKER = 'PASS 63 IC VGA termination screen 2048 DC evaluations six negatives; physical qualification BLOCKED'


def audit(root):
    parts = {c.get('ref'): c.findtext('value') for c in root.findall('./components/comp')}
    assert sum(k.startswith('U') for k in parts) == 63
    assert 'U306' not in parts
    assert parts['U301'] == parts['U302'] == 'SN74ACT08N'
    nets = {}
    for n in root.findall('./nets/net'):
        ends = {p.get('ref')+'.'+p.get('pin') for p in n.findall('node')}
        for end in ends:
            assert end not in nets
            nets[end] = ends
    for i, pin in enumerate(('U301.3','U301.6','U301.8','U301.11','U302.3','U302.6')):
        r = 'R'+str(301+i)
        assert parts[r] == ('680R' if i%2 else '1300R')
        assert nets[r+'.1'] == {r+'.1',pin}
        group = i//2
        a,b = 'R'+str(301+2*group),'R'+str(302+2*group)
        assert nets[r+'.2'] == {a+'.2',b+'.2','J301.'+str(3-group),'TP'+str(304-group)+'.1'}
    for r,pin,j in [('R313','U302.8','J301.13'),('R314','U302.11','J301.14')]:
        assert parts[r] == '68R'
        assert nets[r+'.1'] == {r+'.1',pin} and nets[r+'.2'] == {r+'.2',j}
    for p in (5,6,7,8,10,16):
        assert 'J1.2' in nets['J301.'+str(p)]
    for p in (4,9,11,12,15):
        assert nets['J301.'+str(p)] == {'J301.'+str(p)}


def point(w, shunt, rail, load, code):
    # Stiff linear sources plus independent series resistance. Zero VOL.
    # For an unconnected receiver use load=inf; no actual device I-V model.
    g = [1/x for x in w]
    gs = 0 if shunt is None else 1/shunt
    z = 1/(sum(g)+gs)
    v = rail*sum(g[k] for k in range(2) if code>>k&1)/(1/z+1/load)
    currents = tuple(((rail if code>>k&1 else 0)-v)*g[k] for k in range(2))
    return v,z,currents


def sweep(weights, shunt, rail_range):
    levels = [[] for _ in range(4)]; zs=[]; currents=[]
    for a,b,s,l,x,y,v in product((.99,1.01),(.99,1.01),(.99,1.01),
                                 (73.5,76.5),(0,26.7),(0,26.7),rail_range):
        w=(weights[0]*a+x,weights[1]*b+y)
        for code in range(4):
            level,z,i = point(w,None if shunt is None else shunt*s,v,l,code)
            levels[code].append(level); zs.append(z); currents.extend(i)
    white=min(levels[3]),max(levels[3])
    step=min(min(levels[k+1])-max(levels[k]) for k in range(3))
    return len(zs),white,step,(min(zs),max(zs)),(min(currents),max(currents))


def accepts(row):
    _,(lo,hi),step,(zl,zh),_=row
    return lo>=.665 and hi<=.770 and step>.1 and zl>=67.5 and zh<=82.5


def screen():
    # Compare existing DAC to the prior hypothetical 3-shunt option.
    total=0
    for name,w,s in [('actual',(1300,680),None),('hypothetical',(768,392),110)]:
        for rail in ((4.9,5.1),(4.5,5.5)):
            row=sweep(w,s,rail); total+=row[0]
            print(name,rail,'evaluations',row[0],'white V',row[1],'step V',row[2],
                  'Z ohm',row[3],'individual pin mA',tuple(1000*i for i in row[4]),'DC pass',accepts(row))
            assert accepts(row)==(name=='hypothetical' and rail==(4.9,5.1))
        v,z,i=point(w,s,5.,75.,3)
        open_v,_,_=point(w,s,5.,float('inf'),3)
        # Source reflection coefficient; not an estimate of actual ringing.
        print(name,'nominal white',v,'unloaded white',open_v,'source reflection', (z-75)/(z+75),
              'white output current per RGB channel mA',1000*sum(i))
    assert total==2048  # 4 configurations x 128 corners x four codes
    print('Total evaluations including repeated no-shunt rows:',total)
    print('OPEN: driver I-V/VOL, package current, cable transients, ESD, power-off isolation and sync fault protection.')
    print('Hypothetical shunt adds three resistors, not ICs; not implemented or approved.')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('netlist',type=Path); a=p.parse_args()
    root=E.parse(a.netlist).getroot(); audit(root)
    for ref,pin in [('R301','1'),('R302','2'),('J301','1'),('U302','8'),('J301','6'),('J301','9')]:
        mutant=deepcopy(root)
        for n in mutant.findall('./nets/net'):
            for node in n.findall('node'):
                if (node.get('ref'),node.get('pin'))==(ref,pin): n.remove(node)
        try: audit(mutant)
        except (AssertionError,KeyError): pass
        else: raise AssertionError('undetected mutation '+ref+'.'+pin)
    screen(); print(MARKER)


if __name__=='__main__':
    main()
