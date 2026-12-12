"""Lossless line step sensitivity for RGB222; not an actual cable qualification."""
import argparse
from itertools import product
from pathlib import Path
import xml.etree.ElementTree as E
from rev10_vga_termination_screen import audit, point

MARKER = 'PASS 63 IC VGA reflection screen 1296 transitions six controls; physical qualification BLOCKED'


def response(delta, zs, z0, load, delay, t):
    # Ideal lossless line, constant linear source impedance, resistive load.
    # A single instantaneous Thevenin voltage step, initially settled.
    # No driver skew, receiver capacitance, attenuation or real I-V model.
    assert min(zs,z0,load,delay)>0 and t>=0
    if t<delay:
        return 0.
    gs=(zs-z0)/(zs+z0)
    gl=(load-z0)/(load+z0)
    first=delta*z0/(zs+z0)*(1+gl)
    n=int((t-delay)//(2*delay))+1
    q=gs*gl
    return first*(1-q**n)/(1-q)


def screen():
    # 160ns logical pixel interval, late check at 128ns follows prior
    # docs/examples/local_vga_screen.py. 5m is exploratory only.
    total=0
    for name,w,shunt in [('actual',(1300,680),None),('hypothetical',(768,392),110)]:
        for length in (.3,1.5,5.):
            first_errors=[]; late_errors=[]
            for z0,load,rout,old,new in product((65.,75.,85.),(73.5,75.,76.5),(0.,26.7),range(4),range(4)):
                if old==new: continue
                weights=tuple(x+rout for x in w)
                before,zs,_=point(weights,shunt,5.,load,old)
                after,_,_=point(weights,shunt,5.,load,new)
                a,_,_=point(weights,shunt,5.,float('inf'),old)
                b,_,_=point(weights,shunt,5.,float('inf'),new)
                delay=5*length # assumed 5ns/m one-way
                delta=b-a
                final=after-before
                first_errors.append(abs(response(delta,zs,z0,load,delay,delay)-final)*1000)
                late_errors.append(abs(response(delta,zs,z0,load,delay,128.)-final)*1000)
                assert abs(response(delta,zs,z0,load,delay,10000.)-final)<1e-12
            assert len(first_errors)==216
            total+=len(first_errors)
            print(name,'length m',length,'transitions',len(first_errors),
                  'max first arrival error mV',round(max(first_errors),6),
                  'max 128ns error mV',round(max(late_errors),6))
    assert total==1296
    # Six analytic controls: no premature arrival, exact matched load,
    # matched source, reflection witness, falling-step symmetry, invalid input.
    assert response(1,400,75,85,7.5,7.49)==0
    assert abs(response(1,400,75,75,7.5,7.5)-75/475)<1e-12
    assert abs(response(1,75,75,85,7.5,7.5)-85/160)<1e-12
    assert abs(response(1,400,75,85,7.5,7.5)-85/485)>.001
    assert response(-1,400,75,85,7.5,22.5)==-response(1,400,75,85,7.5,22.5)
    try: response(1,400,75,0,7.5,7.5)
    except AssertionError: pass
    else: raise AssertionError('invalid load accepted')
    print('OPEN actual driver skew, edge rate, cable/receiver capacitance, overshoot, package current, ESD and power-off isolation.')
    print('No schematic changes; no monitor connection or fabrication approval.')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('netlist',type=Path); a=p.parse_args()
    audit(E.parse(a.netlist).getroot()); screen(); print(MARKER)


if __name__=='__main__':
    main()
