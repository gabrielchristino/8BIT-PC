"""Two-fixture switching reconstruction and lumped-load screen; not IBIS signoff."""
import argparse
from bisect import bisect_right
import json
import math
import zipfile
from pathlib import Path
from lmk_ibis_iv import load, sections, triple, curve
from lmk_ibis_vt import blocks, numeric, parse_wave, crossings, TARGET

def solve(a,b,c,d,u,v):
    det=a*d-b*c
    norm=math.hypot(a,b)*math.hypot(c,d)
    if not norm or abs(det)<1e-6*norm:
        raise ValueError("ill-conditioned two-fixture extraction")
    return (u*d-b*v)/det,(a*v-u*c)/det,abs(det)/norm

def linear(points):
    xs,ys=zip(*points)
    def sample(x):
        if x<xs[0] or x>xs[-1]:
            raise ValueError("outside table domain")
        i=min(len(xs)-2,bisect_right(xs,x)-1)
        slope=(ys[i+1]-ys[i])/(xs[i+1]-xs[i])
        return ys[i]+slope*(x-xs[i]),slope
    return sample

def extract(fixtures,cap,drive):
    # Positive current enters the device. KCL includes die capacitance.
    start=max(p[0][0] for _,_,p in fixtures)
    stop=min(p[-1][0] for _,_,p in fixtures)
    ts=sorted({start,stop}|{t for _,_,p in fixtures for t,_ in p if start<t<stop})
    if stop<=start:
        raise ValueError("no shared waveform time interval")
    samples=[linear(p) for _,_,p in fixtures]
    result=[]
    for l,r in zip(ts,ts[1:]):
        rows=[]
        for (res,ref,_),s in zip(fixtures,samples):
            v,dv=s((l+r)/2)
            pu,pd,cl=drive(v)
            rows.append((pu,pd,-(cl+(v-ref)/res+cap*dv)))
        (a,b,u),(c,d,v)=rows
        ku,kd,cond=solve(a,b,c,d,u,v)
        if not all(math.isfinite(x) for x in (ku,kd)):
            raise ValueError("nonfinite switching coefficient")
        result.append((l,r,ku,kd,cond))
    return result

def run(coeff,cap,res,ref,v,drive,step):
    if cap<=0 or res<=0:
        raise ValueError("invalid load")
    points=[(coeff[0][0],v)]
    for l,r,ku,kd,_ in coeff:
        def f(x):
            pu,pd,cl=drive(x)
            return -(ku*pu+kd*pd+cl+(x-ref)/res)/cap
        n=max(1,math.ceil((r-l)/step))
        h=(r-l)/n
        for j in range(n):
            k1=f(v); k2=f(v+h*k1/2); k3=f(v+h*k2/2); k4=f(v+h*k3)
            v+=h*(k1+2*k2+2*k3+k4)/6
            if not math.isfinite(v):
                raise ValueError("unstable integration")
            points.append((l+(j+1)*h,v))
    return points

def cross_time(p,level,sign):
    hits=crossings(p,level)
    if len(hits)!=1 or hits[0][1]!=sign:
        raise ValueError("no unique threshold crossing")
    return hits[0][0]

def replay(coeff,cap,fixture,drive,sign):
    res,ref,original=fixture
    s=linear(original)
    initial=s(coeff[0][0])[0]
    coarse=run(coeff,cap,res,ref,initial,drive,2e-12)
    fine=run(coeff,cap,res,ref,initial,drive,1e-12)
    f=linear(fine)
    err=max(abs(v-s(t)[0]) for t,v in fine)
    convergence=max(abs(v-f(t)[0]) for t,v in coarse)
    ct=max(abs(cross_time(fine,x,sign)-cross_time(original,x,sign))*1e9 for x in (.8,2))
    return {"max_voltage_error_v":round(err,6),"step_error_v":round(convergence,6),
            "threshold_error_ns":round(ct,6),
            "within_screen":err<=.05 and convergence<=.01 and ct<=.05}


def extend(coeff,width,sign,policy):
    if abs(coeff[0][0])>1e-15 or coeff[-1][1]>=width:
        raise ValueError("fixture time origin or half-period incompatible")
    if policy=="last":
        ku,kd=coeff[-1][2:4]
    elif policy=="ideal":
        ku,kd=(1,0) if sign==1 else (0,1)
    else:
        raise ValueError("unknown terminal policy")
    return coeff+[(coeff[-1][1],width,ku,kd,1)]

def verify_tail(coeff,cap,fixture,drive,sign,policy):
    res,ref,p=fixture
    end=coeff[-1][1]
    v=linear(p)(end)[0]
    full=extend(coeff,end+2e-9,sign,policy)
    q=run(full[-1:],cap,res,ref,v,drive,2e-12)
    drift=max(abs(x-v) for _,x in q)
    return drift

def pulse_metrics(p):
    if p[0][1]>=.8 or p[-1][1]>=.8:
        raise ValueError("cycle boundary not low")
    lo,hi=crossings(p,.8),crossings(p,2.)
    if [d for _,d in lo]!=[1,-1] or [d for _,d in hi]!=[1,-1]:
        raise ValueError("missing or multiple pulse crossings")
    if not lo[0][0]<hi[0][0]<hi[1][0]<lo[1][0]:
        raise ValueError("threshold order")
    period=p[-1][0]-p[0][0]
    high=(hi[1][0]-hi[0][0])*1e9
    low=(period+lo[0][0]-lo[1][0])*1e9
    return {"high_ns":high,"low_ns":low,"margin_ns":min(high,low)-7,
            "rise_to_2v_ns":hi[0][0]*1e9,
            "fall_to_0p8_ns":lo[1][0]*1e9}

def periodic(rise,fall,cap,drive,width,step,policy):
    a=extend(rise,width,1,policy)
    b=extend(fall,32e-9-width,-1,policy)
    v=0.
    prior=None
    for _ in range(3):
        start=v
        p=run(a,cap,1e12,0,v,drive,step)
        q=run(b,cap,1e12,0,p[-1][1],drive,step)
        v=q[-1][1]
        trace=p+[(t+width,x) for t,x in q[1:]]
        prior=abs(v-start)
    if prior>.01:
        raise ValueError("periodic state not settled within 10mV")
    return trace,prior

def periodic_screen(edges,cap,drive):
    rise,fall=edges["rising waveform"],edges["falling waveform"]
    results=[]
    for policy in ("last","ideal"):
        try:
            drift=max(verify_tail(c,cap,fx,drive,sign,policy)
                      for (c,fixtures),sign in ((rise,1),(fall,-1)) for fx in fixtures)
            if drift>.05:
                raise ValueError("terminal fixture drift exceeds 50mV")
        except (ValueError,OverflowError) as exc:
            results.append({"policy":policy,"status":"BLOCKED","reason":str(exc)})
            continue
        for load_pf in (18,26,34,50,60):
            for high_ns in (14.4,16.,17.6):
                item={"policy":policy,"load_pf":load_pf,"input_high_ns":high_ns,
                      "terminal_drift_mv":round(drift*1e3,4)}
                try:
                    args=(rise[0],fall[0],cap+load_pf*1e-12,drive,high_ns*1e-9)
                    p,closure1=periodic(*args,10e-12,policy)
                    q,closure2=periodic(*args,5e-12,policy)
                    a,b=pulse_metrics(p),pulse_metrics(q)
                    error=max(abs(a[k]-b[k]) for k in a)
                    if error>.05:
                        raise ValueError("periodic time-step convergence exceeds 50ps")
                    item.update({k:round(v,6) for k,v in b.items()})
                    item.update(step_error_ns=round(error,6),closure_mv=round(max(closure1,closure2)*1e3,4),
                                status="CONDITIONAL_MARGIN" if b["margin_ns"]>=0 else "NEGATIVE_MARGIN")
                except (ValueError,OverflowError) as exc:
                    item.update(status="BLOCKED",reason=str(exc))
                results.append(item)
    return results


def package_values(raw,corner):
    defaults={}
    pins={}
    wanted={"3","6","8","9","11","13","15","16"}
    for key,value,rows in blocks(raw):
        if key=="package":
            for row in rows:
                f=row.split()
                k=f[0].lower()
                if k in ("r_pkg","l_pkg","c_pkg"):
                    if len(f)!=4:
                        raise ValueError("invalid package triple")
                    defaults[k]=numeric(f[1+corner])
        elif key=="pin":
            for row in rows:
                f=row.split()
                if f[0] in wanted:
                    if len(f) not in (3,6):
                        raise ValueError("unsupported pin package format")
                    pins[f[0]]=f[3:]
    if set(defaults)!={"r_pkg","l_pkg","c_pkg"} or set(pins)!=wanted:
        raise ValueError("package or output pins missing")
    out={}
    for pin,fields in pins.items():
        vals=tuple(numeric(fields[i]) if fields and fields[i].upper()!="NA" else defaults[k]
                   for i,k in enumerate(("r_pkg","l_pkg","c_pkg")))
        if min(vals)<0 or vals[1]<=0:
            raise ValueError("invalid package parasitic")
        out[pin]=vals
    return out

def rlc_run(coeff,die_cap,load_cap,res,ind,state,drive,step):
    # Die C -> series package R/L + optional damping R -> receiver C.
    # Package C is included in load_cap (explicit lumped approximation).
    if min(die_cap,load_cap,ind,step)<=0 or res<0:
        raise ValueError("invalid RLC")
    points=[(coeff[0][0],state[2])]
    for l,r,ku,kd,_ in coeff:
        def f(s):
            v,i,w=s
            pu,pd,cl=drive(v)
            return (-(ku*pu+kd*pd+cl+i)/die_cap,(v-w-res*i)/ind,i/load_cap)
        n=max(1,math.ceil((r-l)/step))
        h=(r-l)/n
        for j in range(n):
            k1=f(state)
            k2=f(tuple(x+h*y/2 for x,y in zip(state,k1)))
            k3=f(tuple(x+h*y/2 for x,y in zip(state,k2)))
            k4=f(tuple(x+h*y for x,y in zip(state,k3)))
            state=tuple(x+h*(a+2*b+2*c+d)/6 for x,a,b,c,d in zip(state,k1,k2,k3,k4))
            if not all(math.isfinite(x) for x in state):
                raise ValueError("unstable RLC integration")
            points.append((r if j==n-1 else l+(j+1)*h,state[2]))
    return points,state

def rlc_periodic(edges,die_cap,load_pf,pkg,damping,drive,width,step,policy="ideal"):
    r,l,c=pkg
    a=extend(edges["rising waveform"][0],width,1,policy)
    b=extend(edges["falling waveform"][0],32e-9-width,-1,policy)
    cap=load_pf*1e-12+c
    state=(0.,0.,0.)
    for _ in range(3):
        start=state
        p,state=rlc_run(a,die_cap,cap,r+damping,l,state,drive,step)
        q,state=rlc_run(b,die_cap,cap,r+damping,l,state,drive,step)
        trace=p+[(t+width,v) for t,v in q[1:]]
    closure=max(abs(state[0]-start[0]),abs(state[2]-start[2]))
    if closure>.01 or abs(state[1]-start[1])>1e-4:
        raise ValueError("RLC periodic state not settled")
    result=pulse_metrics(trace)
    result.update(min_v=min(v for _,v in trace),max_v=max(v for _,v in trace),
                  closure_mv=closure*1000)
    return result

def package_screen(raw,corner,edges,cap,drive,vdd):
    pins=package_values(raw,corner)
    # Use the componentwise maximum as a sensitivity envelope, not
    # a physically correlated pin or a proof that it is the worst case.
    envelope=tuple(max(p[i] for p in pins.values()) for i in range(3))
    rows=[]
    for load_pf in (34,50,60):
        for damping in (0,22):
            for width_ns in (14.4,17.6):
                item={"load_pf":load_pf,"series_ohm":damping,"input_high_ns":width_ns}
                try:
                    args=(edges,cap,load_pf,envelope,damping,drive,width_ns*1e-9)
                    a=rlc_periodic(*args,4e-12)
                    b=rlc_periodic(*args,2e-12)
                    terr=max(abs(a[k]-b[k]) for k in ("high_ns","low_ns","rise_to_2v_ns","fall_to_0p8_ns"))
                    verr=max(abs(a[k]-b[k]) for k in ("min_v","max_v"))
                    if terr>.05 or verr>.01:
                        raise ValueError("RLC step convergence failed")
                    item.update({k:round(v,6) for k,v in b.items()})
                    item.update(step_error_ns=round(terr,6),step_error_v=round(verr,6),
                                status="CONDITIONAL_MARGIN" if b["margin_ns"]>=0 and b["min_v"]>=-.3 and b["max_v"]<=vdd+.3 else "NEGATIVE_SCREEN")
                except (ValueError,OverflowError) as exc:
                    item.update(status="BLOCKED",reason=str(exc))
                rows.append(item)
    return {"pkg_r_ohm":envelope[0],"pkg_l_nh":envelope[1]*1e9,"pkg_c_pf":envelope[2]*1e12,
            "unique_package_tuples":len(set(pins.values())),"results":rows}


def line_parameters(pkg,load_pf,delay_ns,sections,damping):
    r,l,c=pkg
    if min(l,load_pf,delay_ns,sections)<=0 or min(r,c,damping)<0:
        raise ValueError("invalid line parameters")
    z=50.
    delay=delay_ns*1e-9
    # Lossless 50-ohm LC ladder with small illustrative series copper loss.
    # C_pkg at near node; total line C=delay/Z, L=delay*Z.
    lc=delay/z/sections
    caps=[c+lc/2]+[lc]*(sections-1)+[load_pf*1e-12+lc/2]
    inductors=[l]+[delay*z/sections]*sections
    resistors=[r+damping]+[.1/sections]*sections
    return caps,inductors,resistors

def line_run(coeff,die_cap,params,state,drive,step):
    caps,inds,res=params
    count=len(caps)
    if len(state)!=1+2*count or min(die_cap,step)<=0:
        raise ValueError("line state mismatch")
    result=[(coeff[0][0],state[-1])]
    near_min=near_max=state[2]
    for l,r,ku,kd,_ in coeff:
        def f(s):
            pu,pd,cl=drive(s[0])
            d=[-(ku*pu+kd*pd+cl+s[1])/die_cap]
            for i in range(count):
                j=2*i+1
                d.append((s[j-1]-s[j+1]-res[i]*s[j])/inds[i])
                outgoing=s[j+2] if i+1<count else 0.
                d.append((s[j]-outgoing)/caps[i])
            return d
        n=max(1,math.ceil((r-l)/step))
        h=(r-l)/n
        for j in range(n):
            k1=f(state)
            k2=f([x+h*y/2 for x,y in zip(state,k1)])
            k3=f([x+h*y/2 for x,y in zip(state,k2)])
            k4=f([x+h*y for x,y in zip(state,k3)])
            state=[x+h*(a+2*b+2*c+d)/6 for x,a,b,c,d in zip(state,k1,k2,k3,k4)]
            if not all(math.isfinite(x) for x in state):
                raise ValueError("unstable line integration")
            result.append((r if j==n-1 else l+(j+1)*h,state[-1]))
            near_min=min(near_min,state[2])
            near_max=max(near_max,state[2])
    return result,state,(near_min,near_max)

def line_periodic(edges,die_cap,params,drive,width,step):
    a=extend(edges["rising waveform"][0],width,1,"ideal")
    b=extend(edges["falling waveform"][0],32e-9-width,-1,"ideal")
    state=[0.]*(1+2*len(params[0]))
    for _ in range(3):
        start=state[:]
        p,state,n1=line_run(a,die_cap,params,state,drive,step)
        q,state,n2=line_run(b,die_cap,params,state,drive,step)
        trace=p+[(t+width,v) for t,v in q[1:]]
    closure=max(abs(state[i]-start[i]) for i in range(0,len(state),2))
    current_closure=max(abs(state[i]-start[i]) for i in range(1,len(state),2))
    if closure>.01 or current_closure>1e-4:
        raise ValueError("line periodic state not settled")
    result=pulse_metrics(trace)
    result.update(rise_to_0p8_ns=crossings(trace,.8)[0][0]*1e9,
                  min_v=min(v for _,v in trace),max_v=max(v for _,v in trace),
                  near_min_v=min(n1[0],n2[0]),near_max_v=max(n1[1],n2[1]),
                  closure_mv=closure*1000)
    return result

def line_screen(raw,corner,edges,cap,drive,vdd):
    pins=package_values(raw,corner)
    pkg=tuple(max(p[i] for p in pins.values()) for i in range(3))
    drift=max(verify_tail(c,cap,fx,drive,sign,"ideal")
              for (c,fixtures),sign in ((edges["rising waveform"],1),(edges["falling waveform"],-1))
              for fx in fixtures)
    if drift>.05:
        raise ValueError("terminal fixture drift exceeds 50mV")
    rows=[]
    for load_pf in (8,50):
        for delay_ns in (.25,.5):
            for damping in (0,22):
                item={"receiver_pf":load_pf,"trace_delay_ns":delay_ns,"series_ohm":damping,
                      "total_external_pf":load_pf+delay_ns*20}
                try:
                    coarse=line_parameters(pkg,load_pf,delay_ns,4,damping)
                    fine=line_parameters(pkg,load_pf,delay_ns,8,damping)
                    a=line_periodic(edges,cap,coarse,drive,17.6e-9,4e-12)
                    b=line_periodic(edges,cap,fine,drive,17.6e-9,2e-12)
                    terr=max(abs(a[k]-b[k]) for k in ("high_ns","low_ns","rise_to_0p8_ns","rise_to_2v_ns","fall_to_0p8_ns"))
                    verr=max(abs(a[k]-b[k]) for k in ("min_v","max_v","near_min_v","near_max_v"))
                    item.update({k:round(v,6) for k,v in b.items()})
                    item.update(discretization_error_ns=round(terr,6),discretization_error_v=round(verr,6))
                    if terr>.1 or verr>.1:
                        item.update(status="BLOCKED",reason="line discretization sensitivity exceeds exploratory tolerance")
                    else:
                        item["status"]="CONDITIONAL_MARGIN" if b["margin_ns"]>=0 and min(b["min_v"],b["near_min_v"])>=-.3 and max(b["max_v"],b["near_max_v"])<=vdd+.3 else "NEGATIVE_SCREEN"
                except (ValueError,OverflowError) as exc:
                    item.update(status="BLOCKED",reason=str(exc))
                rows.append(item)
    # Comparing two differently loaded outputs is not a guaranteed skew spec.
    # Same corner, same model origin and damping; independent line delays.
    pairs=[]
    for damping in (0,22):
        for light in rows:
            if light["receiver_pf"]!=8 or light["series_ohm"]!=damping or light["status"]!="CONDITIONAL_MARGIN":
                continue
            for heavy in rows:
                if heavy["receiver_pf"]!=50 or heavy["series_ohm"]!=damping or heavy["status"]!="CONDITIONAL_MARGIN":
                    continue
                delta=abs(heavy["rise_to_2v_ns"]-light["rise_to_2v_ns"])
                envelope=max(abs(heavy["rise_to_2v_ns"]-light["rise_to_0p8_ns"]),
                             abs(light["rise_to_2v_ns"]-heavy["rise_to_0p8_ns"]))
                # Reference 55ps intrinsic skew + 0.5ns local + 2ns guard.
                pairs.append({"series_ohm":damping,"light_trace_ns":light["trace_delay_ns"],
                              "heavy_trace_ns":heavy["trace_delay_ns"],
                              "same_2v_delta_ns":round(delta,6),
                              "independent_threshold_envelope_ns":round(envelope,6),
                              "conditional_hold_qmin3_ns":round(3-.5-.055-2-envelope,6),
                              "conditional_hold_qmin0_ns":round(0-.5-.055-2-envelope,6)})
    return {"results":rows,"branch_pairs":pairs,"electrical_qualification":"BLOCKED"}


# Endpoints from rev10_master_clock_reuse.py (flags70 XML audit).
RING=("U1.3","U1.11","U2.3","U2.11","U3.3")
FRAME=("U3.11",)
CAPTURE=("U5.3","U5.11","U6.3","U6.11","U7.3")
KSEL=("U9.11",)
SRAM=("U45.3","U46.3","U46.11","U47.3","U9.3")
POR_A=("U55.3",)
POR_B=("U55.11",)
ALL_SINKS=set(RING+FRAME+CAPTURE+KSEL+SRAM+POR_A+POR_B)
GROUPINGS={
    "six_reference":(RING,CAPTURE,SRAM,FRAME+POR_B,KSEL,POR_A),
    "five_por_pair":(RING,CAPTURE+KSEL,SRAM,FRAME,POR_A+POR_B),
    "four_frame_pair":(RING+FRAME,CAPTURE+KSEL,SRAM,POR_A+POR_B),
}
# Directed subset of same-master-edge dependencies, not a complete STA graph.
# Ring feedback, PH4 -> FRAME, PH3 -> destination decode/KSEL,
# PH0/PH4 -> OE, PH1 -> WE, PH4 -> PC_STEP, POR_STAGE -> POR_N.
DEPENDENCIES=tuple(zip(RING,RING[1:]+RING[:1]))+(
    ("U3.3","U3.11"),
    *(("U2.11",dst) for dst in CAPTURE+KSEL),
    *(("U1.3",dst) for dst in ("U46.3","U46.11")),
    *(("U3.3",dst) for dst in ("U46.3","U46.11","U9.3")),
    ("U1.11","U47.3"),("U55.3","U55.11"),
)

def group_map(groups):
    flat=[x for group in groups for x in group]
    if len(flat)!=19 or set(flat)!=ALL_SINKS or len(set(flat))!=19:
        raise ValueError("master endpoint loss or duplication")
    m={x:i for i,group in enumerate(groups) for x in group}
    if len({m[x] for x in RING})!=1:
        raise ValueError("ring feedback split")
    return m

def path_budget(launch,capture,same,qmin):
    # Use directed arrival windows, not unsigned skew. Include threshold
    # uncertainty even on a shared branch; local allowance is additional.
    skew=.5+(0 if same else .055)
    earliest_launch,latest_launch=launch
    earliest_capture,latest_capture=capture
    hold=qmin+earliest_launch-latest_capture-skew-2
    setup=32+earliest_capture-latest_launch-skew-13-5-3.5-1
    return hold,setup

def group_case(edges,cap,pkg,drive,vdd,load,damping):
    a=line_periodic(edges,cap,line_parameters(pkg,load,.5,4,damping),drive,17.6e-9,4e-12)
    b=line_periodic(edges,cap,line_parameters(pkg,load,.5,8,damping),drive,17.6e-9,2e-12)
    terr=max(abs(a[k]-b[k]) for k in ("high_ns","low_ns","rise_to_0p8_ns","rise_to_2v_ns","fall_to_0p8_ns"))
    verr=max(abs(a[k]-b[k]) for k in ("min_v","max_v","near_min_v","near_max_v"))
    if terr>.1 or verr>.1:
        raise ValueError("line discretization sensitivity exceeds exploratory tolerance")
    if b["margin_ns"]<0 or min(b["min_v"],b["near_min_v"])<-.3 or max(b["max_v"],b["near_max_v"])>vdd+.3:
        raise ValueError("pulse or overshoot screen")
    return b

def grouping_screen(raw,corner,edges,cap,drive,vdd,existing):
    pins=package_values(raw,corner)
    pkg=tuple(max(p[i] for p in pins.values()) for i in range(3))
    drift=max(verify_tail(c,cap,fx,drive,sign,"ideal")
              for (c,fixtures),sign in ((edges["rising waveform"],1),(edges["falling waveform"],-1))
              for fx in fixtures)
    if drift>.05:
        raise ValueError("terminal fixture drift exceeds 50mV")
    cache={}
    for row in existing["results"]:
        if row["trace_delay_ns"]==.5:
            key=row["receiver_pf"],row["series_ohm"]
            cache[key]=row if row["status"]=="CONDITIONAL_MARGIN" else None
    for load in (8,10,16,20,40,48,50,60):
        for damping in (0,22):
            key=load,damping
            if key not in cache:
                try:
                    cache[key]=group_case(edges,cap,pkg,drive,vdd,load,damping)
                except (ValueError,OverflowError):
                    cache[key]=None
    results=[]
    from itertools import product
    for name,groups in GROUPINGS.items():
        mapping=group_map(groups)
        for input_pf in (8,10):
            choices=[[(d,cache[len(g)*input_pf,d]) for d in (0,22)
                      if cache[len(g)*input_pf,d] is not None] for g in groups]
            item={"grouping":name,"groups":[len(g) for g in groups],"input_pf_proxy":input_pf,
                  "max_external_pf":max(len(g)*input_pf+10 for g in groups),
                  "dependencies":len(DEPENDENCIES)}
            if any(not c for c in choices):
                item.update(status="BLOCKED",reason="branch lacks valid line profile")
                results.append(item)
                continue
            candidates=[]
            for choice in product(*choices):
                windows=[(r["rise_to_0p8_ns"],r["rise_to_2v_ns"]) for d,r in choice]
                paths=[]
                for src,dst in DEPENDENCIES:
                    a,b=mapping[src],mapping[dst]
                    h,s=path_budget(windows[a],windows[b],a==b,3)
                    paths.append((h,s,src,dst))
                worst=min(paths)
                setup=min(p[1] for p in paths)
                candidates.append({"resistors_ohm":[d for d,r in choice],
                                   "hold_qmin3_ns":round(worst[0],6),
                                   "hold_qmin0_ns":round(worst[0]-3,6),
                                   "setup_ns":round(setup,6),
                                   "worst_path":list(worst[2:]),
                                   "pulse_margin_ns":round(min(r["margin_ns"] for d,r in choice),6)})
            # Maximize weakest hold; then setup and pulse margin; then simplicity.
            best=max(candidates,key=lambda x:(x["hold_qmin3_ns"],x["setup_ns"],x["pulse_margin_ns"],-sum(d!=0 for d in x["resistors_ohm"])))
            item.update(best=best,choices_evaluated=len(candidates),
                        conditional_qmin3_feasible=sum(x["hold_qmin3_ns"]>=0 and x["setup_ns"]>=0 for x in candidates),
                        conditional_qmin0_feasible=sum(x["hold_qmin0_ns"]>=0 and x["setup_ns"]>=0 for x in candidates),
                        status="EXPLORATORY_GROUPING_ONLY")
            results.append(item)
    return {"profiles":len(cache),"blocked_profiles":sum(r is None for r in cache.values()),"results":results,
            "electrical_qualification":"BLOCKED"}

def model(raw):
    sec=sections(raw)
    vdd=triple(sec,"voltage range")
    refs={"pullup":triple(sec,"pullup reference",vdd),
          "pulldown":triple(sec,"pulldown reference",[0]*3),
          "power clamp":triple(sec,"power clamp reference",vdd),
          "gnd clamp":triple(sec,"gnd clamp reference",[0]*3)}
    active=False
    waves={"rising waveform":[],"falling waveform":[]}
    caps=None
    for key,value,rows in blocks(raw):
        if key=="model":
            active=value.lower()==TARGET
            if active:
                for row in rows:
                    fields=row.replace("="," ").split()
                    if fields[0].lower()=="c_comp":
                        if len(fields)!=4:
                            raise ValueError("invalid C_comp")
                        caps=[numeric(x) for x in fields[1:]]
        elif active and key in waves:
            fx,p=parse_wave(rows)
            if any(v!=0 for k,v in fx.items() if k not in ("r_fixture","v_fixture","v_fixture_min","v_fixture_max")):
                raise ValueError("non-resistive fixture needs de-embedding")
            waves[key].append((fx,p))
    if caps is None or min(caps)<=0 or any(len(w)!=2 for w in waves.values()):
        raise ValueError("missing C_comp or paired fixtures")
    results=[]
    periodic_results=[]
    package_results=[]
    line_results=[]
    grouping_results=[]
    for i,corner in enumerate(("typ","min","max")):
        edges={}
        for kind,ws in waves.items():
            entry={"corner":corner,"edge":kind,"die_cap_pf":caps[i]*1e12}
            try:
                iv={k:linear(curve(sec,k,i,refs[k][i],k in ("pullup","power clamp"))) for k in refs if k in sec}
                def drive(v):
                    return iv["pullup"](v)[0],iv["pulldown"](v)[0],sum(iv[k](v)[0] for k in ("power clamp","gnd clamp") if k in iv)
                fixtures=[]
                for fx,p in ws:
                    ref=fx.get("v_fixture_"+corner,fx["v_fixture"])
                    if any(r[i+1] is None for r in p):
                        raise ValueError("missing V/T corner")
                    fixtures.append((fx["r_fixture"],ref,[(r[0],r[i+1]) for r in p]))
                sign=1 if kind=="rising waveform" else -1
                coeff=extract(fixtures,caps[i],drive)
                entry.update(coeff_intervals=len(coeff),min_normalized_det=min(c[-1] for c in coeff),
                             ku_range=[min(c[2] for c in coeff),max(c[2] for c in coeff)],
                             kd_range=[min(c[3] for c in coeff),max(c[3] for c in coeff)])
                entry["replay"]=[replay(coeff,caps[i],fx,drive,sign) for fx in fixtures]
                if not all(r["within_screen"] for r in entry["replay"]):
                    raise ValueError("fixture replay outside exploratory tolerance")
                edges[kind]=(coeff,fixtures)
                entry["loads"]=[]
                for load_pf in (18,26,34,50,60):
                    # Lumped external C only; package/line excluded. No
                    # invented extension past the tabulated switching interval.
                    try:
                        init=0 if sign==1 else vdd[i]
                        cap=caps[i]+load_pf*1e-12
                        p=run(coeff,cap,1e12,0,init,drive,2e-12)
                        q=run(coeff,cap,1e12,0,init,drive,1e-12)
                        sample=linear(q)
                        delta=max(abs(v-sample(t)[0]) for t,v in p)
                        a,b=(.8,2.) if sign==1 else (2.,.8)
                        t1,t2=cross_time(q,a,sign),cross_time(q,b,sign)
                        if t2<=t1 or delta>.01:
                            raise ValueError("load edge or convergence failed")
                        entry["loads"].append({"load_pf":load_pf,"first_ns":round(t1*1e9,5),
                            "last_ns":round(t2*1e9,5),"transition_ns":round((t2-t1)*1e9,5),
                            "step_error_v":round(delta,6)})
                    except (ValueError,OverflowError) as exc:
                        entry["loads"].append({"load_pf":load_pf,"status":"BLOCKED","reason":str(exc)})
                entry["status"]="LUMPED_EDGE_SCREEN"
            except (ValueError,KeyError,TypeError,OverflowError) as exc:
                entry.update(status="BLOCKED",reason=str(exc))
            results.append(entry)
        if len(edges)==2:
            periodic_results.append({"corner":corner,"results":periodic_screen(edges,caps[i],drive)})
            try:
                package_results.append({"corner":corner,**package_screen(raw,i,edges,caps[i],drive,vdd[i])})
            except (ValueError,KeyError,OverflowError) as exc:
                package_results.append({"corner":corner,"status":"BLOCKED","reason":str(exc)})
            try:
                line_report=line_screen(raw,i,edges,caps[i],drive,vdd[i])
                line_results.append({"corner":corner,**line_report})
                try:
                    grouping_results.append({"corner":corner,**grouping_screen(raw,i,edges,caps[i],drive,vdd[i],line_report)})
                except (ValueError,KeyError,OverflowError) as exc:
                    grouping_results.append({"corner":corner,"status":"BLOCKED","reason":str(exc)})
            except (ValueError,KeyError,OverflowError) as exc:
                line_results.append({"corner":corner,"status":"BLOCKED","reason":str(exc)})
        else:
            periodic_results.append({"corner":corner,"status":"BLOCKED","reason":"paired replay not available"})
    return {"status":"TWO_FIXTURE_RECONSTRUCTION_SCREEN","results":results,
            "periodic_conditional":periodic_results,"package_conditional":package_results,
            "line_conditional":line_results,
            "grouping_conditional":grouping_results,
            "electrical_qualification":"BLOCKED"}

def self_test():
    # Analytic 50-ohm pullup/pulldown and 1k fixtures.
    def drive(v):
        return (v-3.3)/50,v/50,0
    cap=1e-12
    ku,kd=.25,.75
    fixtures=[]
    for ref in (0,3.3):
        v=(ku*3.3/50+ref/1000)/((ku+kd)/50+1/1000)
        fixtures.append((1000,ref,[(0,v),(1e-9,v)]))
    c=extract(fixtures,cap,drive)
    assert abs(c[0][2]-ku)<1e-12 and abs(c[0][3]-kd)<1e-12
    for r,ref,p in fixtures:
        out=run(c,cap,r,ref,p[0][1],drive,2e-12)
        assert max(abs(v-p[0][1]) for _,v in out)<1e-10
    step=[(0,2e-9,1,0,1)]
    p=run(step,10e-12,1e12,0,0,drive,2e-12)
    assert abs(p[-1][1]-3.3*(1-math.exp(-4)))<1e-8
    for fn in (lambda:solve(1,2,2,4,1,2),lambda:linear([(0,0),(1,1)])(2),
               lambda:cross_time([(0,0),(1,1)],2,1),lambda:run(step,0,1e12,0,0,drive,2e-12)):
        try:
            fn()
        except ValueError:
            pass
        else:
            raise AssertionError("negative missed")
    print("PASS analytic coefficient, replay, RC step and four negatives")
    r=[(0,2e-9,1,0,1)]
    f=[(0,2e-9,0,1,1)]
    for policy in ("last","ideal"):
        p,closure=periodic(r,f,60e-12,drive,16e-9,10e-12,policy)
        result=pulse_metrics(p)
        assert closure<.01 and result["margin_ns"]>0
        # Periodic RC starts at the nonzero settled low voltage.
        a=math.exp(-16/3)
        v0=3.3*a/(1+a)
        expected=3*math.log((3.3-v0)/(3.3-2))
        assert abs(result["rise_to_2v_ns"]-expected)<.001
    for fn in (lambda:extend(r,1e-9,1,"last"),
               lambda:pulse_metrics([(0,0),(16e-9,1),(32e-9,0)]),
               lambda:pulse_metrics([(0,0),(8e-9,3),(12e-9,0),(20e-9,3),(32e-9,0)])):
        try:
            fn()
        except ValueError:
            pass
        else:
            raise AssertionError("periodic negative missed")
    print("PASS periodic analytic RC and three negatives")
    # DC equilibrium and passive energy sanity check, independent of clock fit.
    p,s=rlc_run([(0,1e-9,1,0,1)],2e-12,50e-12,22,2e-9,(3.3,0,3.3),drive,2e-12)
    assert max(abs(v-3.3) for _,v in p)<1e-10
    assert s==(3.3,0,3.3)
    off=lambda v:(0,0,0)
    p,s=rlc_run([(0,4e-9,0,0,1)],2e-12,50e-12,22,2e-9,(3.3,0,0),off,2e-12)
    assert abs(2e-12*s[0]+50e-12*s[2]-2e-12*3.3)<1e-20
    assert .5*(2e-12*s[0]**2+2e-9*s[1]**2+50e-12*s[2]**2)<.5*2e-12*3.3**2
    for bad in (0,-1e-9):
        try:
            rlc_run(step,2e-12,50e-12,22,bad,(0,0,0),drive,2e-12)
        except ValueError:
            pass
        else:
            raise AssertionError("bad inductance accepted")
    print("PASS RLC equilibrium, charge conservation, energy loss and two negatives")
    # Independent LC total values, DC equilibrium, passive charge conservation.
    params=line_parameters((.04,3e-9,.4e-12),50,.5,4,22)
    cs,ls,rs=params
    assert abs(sum(cs)-60.4e-12)<1e-22
    assert abs(sum(ls)-28e-9)<1e-20
    assert abs(sum(rs)-22.14)<1e-10
    state=[3.3]+[x for _ in cs for x in (0.,3.3)]
    p,s,_=line_run([(0,1e-9,1,0,1)],2e-12,params,state,drive,2e-12)
    assert max(abs(v-3.3) for _,v in p)<1e-10
    initial=[3.3]+[0.]*(2*len(cs))
    p,s,_=line_run([(0,4e-9,0,0,1)],2e-12,params,initial,off,2e-12)
    charge=2e-12*s[0]+sum(c*s[2*i+2] for i,c in enumerate(cs))
    assert abs(charge-2e-12*3.3)<1e-20
    energy=.5*(2e-12*s[0]**2+sum(c*s[2*i+2]**2 for i,c in enumerate(cs))+sum(l*s[2*i+1]**2 for i,l in enumerate(ls)))
    assert energy<.5*2e-12*3.3**2
    for bad in (lambda:line_parameters((.04,3e-9,.4e-12),50,0,4,22),
                lambda:line_run(step,2e-12,params,[0],drive,2e-12)):
        try:
            bad()
        except ValueError:
            pass
        else:
            raise AssertionError("line negative missed")
    print("PASS LC line totals, equilibrium, charge, energy and two negatives")
    for g in GROUPINGS.values():
        assert len(group_map(g))==19
    assert len(DEPENDENCIES)==19
    assert group_map(GROUPINGS["five_por_pair"])["U55.3"]==group_map(GROUPINGS["five_por_pair"])["U55.11"]
    assert group_map(GROUPINGS["four_frame_pair"])["U3.3"]==group_map(GROUPINGS["four_frame_pair"])["U3.11"]
    h1,s1=path_budget((4,5),(1,2),False,3)
    h2,s2=path_budget((1,2),(4,5),False,3)
    assert h1>h2 and s1<s2
    assert abs(h1-2.445)<1e-10 and abs(h2+3.555)<1e-10
    assert path_budget((1,1),(1,1),True,0)[0]==-2.5
    for bad in (GROUPINGS["six_reference"][:-1],
                (RING[:-1],(RING[-1],))+GROUPINGS["six_reference"][1:],
                GROUPINGS["six_reference"]+(RING,)):
        try:
            group_map(bad)
        except ValueError:
            pass
        else:
            raise AssertionError("grouping negative missed")
    print("PASS endpoint conservation, directed timing and three grouping negatives")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",type=Path)
    a=p.parse_args()
    if not a.archive:
        self_test()
    else:
        try:
            print(json.dumps(model(load(a.archive)),indent=2,allow_nan=False))
        except (OSError,ValueError,KeyError,RuntimeError,zipfile.BadZipFile) as e:
            print(json.dumps({"status":"BLOCKED","reason":str(e),"electrical_qualification":"BLOCKED"}))
            raise SystemExit(1)
