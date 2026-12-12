"""Distributed linear RGB222 cable model, not physical qualification."""
import argparse
from itertools import product
from pathlib import Path
import xml.etree.ElementTree as E
import numpy as np
from scipy.linalg import expm, solve
from rev10_vga_termination_screen import audit

MARKER = 'PASS 63 IC VGA RLC screen 2592 transitions convergence controls; physical qualification BLOCKED'


def ramp(weights, shunt, length, receiver_pf, rout, rise, *, n=64, dt=.1):
    # Same nominal cable parameters as docs/examples/local_vga_screen.py.
    # Nodes and branch currents; time in ns, drive is Norton current.
    assert min(length,receiver_pf,rise,dt,n)>0 and rout>=0
    g=1/(np.array(weights,dtype=float)+rout)
    m=2*n+1; a=np.zeros((m,m)); b=np.zeros(m)
    cap=np.full(n+1,333.333e-12*(length/5)/n)
    cap[0]=20e-12; cap[-1]+=receiver_pf*1e-12
    l=1875e-9*(length/5)/n; r=.5*(length/5)/n
    a[0,0]=-(sum(g)+(0 if shunt is None else 1/shunt))*1e-9/cap[0]
    b[0]=1e-9/cap[0]; a[n,n]=-1e-9/(75*cap[n])
    for i in range(n):
        k=n+1+i
        a[i,k]-=1e-9/cap[i]; a[i+1,k]+=1e-9/cap[i+1]
        a[k,i]=1e-9/l; a[k,i+1]=-1e-9/l; a[k,k]=-r*1e-9/l
    aug=np.zeros((m+2,m+2)); aug[:m,:m]=a; aug[:m,m]=b; aug[m,m+1]=1
    e=expm(aug*dt); p=e[:m,:m]; q=e[:m,m]; s=e[:m,m+1]
    t=np.arange(round(160/dt)+1)*dt; drive=np.minimum(t/rise,1.)
    x=np.zeros(m); y=np.zeros(len(t))
    for i in range(len(t)-1):
        x=p@x+q*drive[i]+s*(drive[i+1]-drive[i])/dt
        y[i+1]=x[n]
    dc=solve(a,-b)[n]
    # Check the linear system against the independent resistive DC result.
    expected=75/(1+(sum(g)+(0 if shunt is None else 1/shunt))*(75+n*r))
    assert abs(dc-expected)<1e-7, (dc,expected)
    return t,y,dc,g


def transitions(t,y,dc,g,skew):
    # Each of the 12 ordered distinct levels, initially settled. A negative
    # skew means the MSB starts first; neither edge precedes time zero.
    starts=(max(0,-skew),max(0,skew))
    shifted=[np.interp(t-delay,t,y,left=0) for delay in starts]
    late=(t>=128-1e-8)&(t<=159+1e-8)
    rows=[]
    for old,new in product(range(4),repeat=2):
        if old==new: continue
        prior=5*dc*sum(g[k] for k in range(2) if old>>k&1)
        final=5*dc*sum(g[k] for k in range(2) if new>>k&1)
        wave=prior+sum(5*g[k]*((new>>k&1)-(old>>k&1))*shifted[k] for k in range(2))
        rows.append((float(np.max(np.abs(wave[late]-final))*1000),
                     float(max(0.,-wave.min(),wave.max()-5*dc*sum(g))*1000)))
    assert len(rows)==12 and np.isfinite(rows).all()
    return rows


def screen():
    total=0
    for label,w,sh in [('actual',(1300,680),None),('hypothetical',(768,392),110)]:
        for length,cap in product((.3,1.5,5.),(30,100,400)):
            rows=[]
            for rout,rise in product((0.,26.7),(2.,8.)):
                t,y,dc,g=ramp(w,sh,length,cap,rout,rise)
                for skew in (-9.,0.,9.): rows.extend(transitions(t,y,dc,g,skew))
            assert len(rows)==144
            total+=len(rows)
            print(label,length,cap,'cases',len(rows),'late error mV',round(max(x[0] for x in rows),6),
                  'outside palette mV',round(max(x[1] for x in rows),6))
    assert total==2592
    # Convergence of late error metric, not full waveform convergence.
    for w,sh,length,cap in product(((1300,680),(768,392)),(None,), (1.5,5.),(30,400)):
        sh=110 if w==(768,392) else None
        coarse=ramp(w,sh,length,cap,26.7,2.)
        fine=ramp(w,sh,length,cap,26.7,2.,n=128,dt=.05)
        a=max(x[0] for x in transitions(*coarse,9.))
        b=max(x[0] for x in transitions(*fine,9.))
        print('convergence',w,length,cap,'late error delta mV',abs(a-b))
        if length<=1.5: assert abs(a-b)<1.0
        else: assert np.isfinite(a-b)  # exploratory, report nonconvergence
    # Invalid input and initial/late response sanity check.
    try: ramp((1300,680),None,0,30,0,2)
    except AssertionError: pass
    else: raise AssertionError('zero cable length accepted')
    t,y,dc,g=ramp((1300,680),None,1.5,30,0,2)
    assert y[0]==0 and dc>0 and abs(y[-1]-dc)<.01*dc
    print('OPEN actual nonlinear driver, receiver/cable tolerances, crosstalk, package current, ESD, power-off isolation and sync protection.')
    print('5m and 400pF exploratory; no schematic change or monitor connection approval.')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('netlist',type=Path); a=p.parse_args()
    audit(E.parse(a.netlist).getroot()); screen(); print(MARKER)


if __name__=='__main__':
    main()
