"""Independent averaged current-loop sensitivity screen, NOT a TPS543320 model.

Time in us, capacitance in uF, inductance in uH. No vendor code.
PI gains are chosen separately for each hypothetical bank, not a prediction
of the fixed internal compensation. No switching ripple, switching losses,
PVT, discontinuous mode, peak current limit, soft-start or fault model.
"""
from collections import deque
from itertools import product
from math import pi, isfinite

VREF=5.135

def simulate(c=752., esr=.004, vin=6.5, step=1.5, delay=2.,
             bw=20., dt=.05, initial=.5, limit=3.5):
    if min(c,vin,bw,dt,limit)<=0 or min(esr,step,delay,initial)<0:
        raise ValueError("invalid model input")
    if initial>limit or vin<=VREF:
        raise ValueError("initial equilibrium not supported")
    l,r,tau=5.64,.08,1.5  # allocations: uH, ohm, us
    w=2*pi*bw/1000  # PI natural frequency, not measured bandwidth
    kp,ki=2*.8*w*c,w*w*c
    v,i,z=VREF,initial,initial
    lo=hi=v
    max_i=i
    q=0.
    n_delay=round(delay/dt)
    history=deque([v]*(n_delay+1))
    for j in range(round(400/dt)):
        t=j*dt
        load=initial+(step if 20<=t<200 else 0)
        out=v+esr*(i-load)
        lo=min(lo,out)
        hi=max(hi,out)
        history.append(out)
        error=VREF-history.popleft()
        raw=z+kp*error
        cmd=max(0.,min(limit,raw))
        if (raw<=limit or error<0) and (raw>=0 or error>0):
            z+=ki*error*dt
        slope=(cmd-i)/tau
        upper=max(0.,(vin-out-r*i)/l)
        lower=(-out-r*i)/l
        di=max(lower,min(upper,slope))
        q+=(i-load)*dt
        v+=(i-load)*dt/c
        i+=di*dt
        max_i=max(max_i,i)
        if not all(map(isfinite,(v,i,z))):
            raise ValueError("non-finite trajectory")
    return {"lo":lo,"hi":hi,"dev":max(VREF-lo,hi-VREF),
            "end":v-VREF,"qerr":abs(c*(v-VREF)-q),"max_i":max_i}

def selftest():
    zero=simulate(step=0.)
    assert zero["dev"]==0 and zero["qerr"]==0
    ref=simulate()
    assert abs(ref["dev"]-.01196255669390478)<1e-9
    assert ref["qerr"]<1e-7
    assert abs(ref["end"])<.001
    fine=simulate(dt=.025)
    coarse=simulate(dt=.1)
    assert abs(ref["dev"]-fine["dev"])<.0002
    assert abs(ref["dev"]-fine["dev"])<abs(coarse["dev"]-ref["dev"])
    assert simulate(c=160.)["dev"]>.025
    assert simulate(limit=1.)["dev"]>.1
    for args in ({"c":0},{"vin":5.},{"initial":4.},{"delay":-1}):
        try:
            simulate(**args)
        except ValueError:
            pass
        else:
            raise AssertionError("invalid model accepted")
    print("PASS average model fixtures: equilibrium, charge, convergence, insufficient C/current and invalid inputs")

def main():
    selftest()
    rows=[]
    for c,vin,bw,delay,step in product((160.,376.,752.),(6.5,12.6),
                                      (10.,20.,40.),(1.,3.),(.5,1.5,2.5)):
        result=simulate(c=c,vin=vin,bw=bw,delay=delay,step=step)
        assert result["qerr"]<1e-7
        rows.append((c,result["dev"]))
        print("AVG_CASE",c,vin,bw,delay,step,result)
    for c,expected in ((160.,8),(376.,19),(752.,33)):
        devs=[d for cap,d in rows if cap==c]
        count=sum(d<=.025 for d in devs)
        assert len(devs)==36 and count==expected
        print("AVG_SCREEN",c,"within_25mV",count,"of",len(devs),
              "min_mV",min(devs)*1000,"max_mV",max(devs)*1000)
    # Illustrate sensitivity to the unqualified average current ceiling.
    for limit in (3.,3.5):
        print("AVG_LIMIT",limit,simulate(step=2.5,limit=limit))
    print("BLOCKED: hypothetical PI retuned per bank; no claim of TPS543320 loop")
    print("or stability, switching ripple, PVT, startup or electrical qualification")

if __name__=="__main__":
    main()
