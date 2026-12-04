"""Static on-state I/V crossing screen, not a full IBIS simulator."""
import argparse
import hashlib
import io
import json
import math
import re
import zipfile
from pathlib import Path

ARCHIVE = "5339b4b66f5a32c2f8fd43a595835172e7c36e84cb5c823d3c4833561df16d5e"
MODEL = "91094393be22832eb861af1932b251532968ed2b71e8c750a27328ca533b35b9"
LIMIT = 4*1024*1024

def number(s):
    m = re.fullmatch(r"([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)([TGMkmunpf]?)(?:[VA])?", s)
    if not m:
        raise ValueError("unsupported numeric field")
    v = float(m[1])*{"":1,"T":1e12,"G":1e9,"M":1e6,"k":1e3,"m":1e-3,"u":1e-6,"n":1e-9,"p":1e-12,"f":1e-15}[m[2]]
    if not math.isfinite(v):
        raise ValueError("nonfinite value")
    return v

def sections(raw):
    active=False
    result={}
    key=None
    found=0
    for line in raw.decode("ascii",errors="strict").splitlines():
        line=line.split("|",1)[0].strip()
        if not line:
            continue
        m=re.match(r"^\[([^]]+)\]\s*(.*)$",line)
        if m:
            key=m[1].lower().replace("_"," ")
            if key=="model":
                active=m[2].lower()=="cmos_out_3p3"
                found+=active
            if active:
                result.setdefault(key,[])
                if m[2]:
                    result[key].append(m[2])
        elif active and key:
            result[key].append(line)
    if found!=1:
        raise ValueError("expected exactly one 3.3V output model")
    if not any(re.fullmatch(r"model_type\s+Output",s,re.I) for s in result["model"]):
        raise ValueError("not an Output model")
    return result

def triple(sec,key,default=None):
    if key not in sec:
        if default is None:
            raise ValueError("missing "+key)
        return default
    fields=" ".join(sec[key]).split()
    if len(fields)!=3:
        raise ValueError("expected three reference columns")
    return [None if x.upper()=="NA" else number(x) for x in fields]

def curve(sec,key,col,ref,relative):
    points=[]
    for row in sec[key]:
        f=row.split()
        if len(f)!=4:
            raise ValueError("malformed I/V row")
        x=number(f[0])
        if f[col+1].upper()=="NA":
            # Fail rather than silently substitute a typical corner.
            raise ValueError("missing I/V column")
        y=number(f[col+1])
        points.append((ref-x if relative else x+ref,y))
    points.sort()
    if len(points)<2 or any(a[0]>=b[0] for a,b in zip(points,points[1:])):
        raise ValueError("invalid I/V abscissa")
    return points

def interp(points,x):
    for (a,ia),(b,ib) in zip(points,points[1:]):
        if a<=x<=b:
            return ia+(ib-ia)*(x-a)/(b-a)
    raise ValueError("extrapolation forbidden")

def crossing(curves,sign,cap_pf):
    # Integrate C dV/I for a fully enabled output, ignoring switching dynamics.
    knots=sorted({.8,2.0}|{x for p in curves for x,_ in p if .8<x<2.0})
    currents=[sign*sum(interp(p,x) for p in curves) for x in knots]
    if min(currents)<=0:
        raise ValueError("nonpositive drive current")
    t=0
    for a,b,ia,ib in zip(knots,knots[1:],currents,currents[1:]):
        ratio=(ib-ia)/ia
        t+=(b-a)/ia if abs(ratio)<1e-12 else (b-a)*math.log1p(ratio)/(ib-ia)
    return t*cap_pf*.001, cap_pf*.001/min(currents)

def analyze(raw):
    sec=sections(raw)
    vdd=triple(sec,"voltage range")
    if vdd[0] is None or not 3.0<=vdd[0]<=3.6:
        raise ValueError("not a nominal 3.3V model")
    refs={
        "pullup":triple(sec,"pullup reference",vdd),
        "pulldown":triple(sec,"pulldown reference",[0]*3),
        "power clamp":triple(sec,"power clamp reference",vdd),
        "gnd clamp":triple(sec,"gnd clamp reference",[0]*3)}
    results=[]
    for col,label in enumerate(("typ","min","max")):
        try:
            curves={}
            for key in refs:
                if key in sec:
                    if refs[key][col] is None:
                        raise ValueError("missing reference voltage")
                    curves[key]=curve(sec,key,col,refs[key][col],key in ("pullup","power clamp"))
            clamps=[curves[k] for k in ("power clamp","gnd clamp") if k in curves]
            for cap in (18,26,34,50,60):
                rise,rs=crossing([curves["pullup"]]+clamps,-1,cap)
                fall,fs=crossing([curves["pulldown"]]+clamps,1,cap)
                results.append({"corner":label,"load_pf":cap,"rise_ns":round(rise,4),"fall_ns":round(fall,4),
                                "max_on_state_ns_per_v":round(max(rs,fs),4)})
        except (ValueError,KeyError) as e:
            results.append({"corner":label,"status":"BLOCKED","reason":str(e)})
    return {"status":"ON_STATE_IV_SCREEN_ONLY","model":"cmos_out_3p3","results":results,
            "electrical_qualification":"BLOCKED"}

def self_test():
    # 50-ohm ideal linear driver, no clamps, no package.
    raw=b"""[Model] cmos_out_3p3
Model_type Output
[Voltage Range] 3.3 3.3 3.3
[Pullup]
0 0 0 0
3.3 -.066 -.066 -.066
[Pulldown]
0 0 0 0
3.3 .066 .066 .066
[End]
"""
    report=analyze(raw)
    assert len(report["results"])==15
    a=report["results"][3]
    assert abs(a["rise_ns"]-2.5*math.log(2.5/1.3))<.0001
    assert abs(a["fall_ns"]-2.5*math.log(2/.8))<.0001
    assert abs(a["max_on_state_ns_per_v"]-3.125)<.0001
    for changed in (raw.replace(b"-.066",b".066"),raw.replace(b"3.3 .066",b".5 .066"),raw.replace(b"-.066",b"NA")):
        assert all(x.get("status")=="BLOCKED" for x in analyze(changed)["results"])
    try:
        analyze(raw.replace(b"cmos_out_3p3",b"other"))
    except ValueError:
        pass
    else:
        raise AssertionError("wrong model accepted")
    print("PASS synthetic linear analytic fixture and four negatives")

def load(path):
    if path.stat().st_size>LIMIT:
        raise ValueError("archive too large")
    data=path.read_bytes()
    if hashlib.sha256(data).hexdigest()!=ARCHIVE:
        raise ValueError("archive hash mismatch")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        if sum(x.file_size for x in z.infolist())>LIMIT:
            raise ValueError("expanded archive too large")
        raw=z.read("lmk1c1108.ibs")
    if hashlib.sha256(raw).hexdigest()!=MODEL:
        raise ValueError("model hash mismatch")
    return raw

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",type=Path)
    a=p.parse_args()
    if not a.archive:
        self_test()
    else:
        try:
            report=analyze(load(a.archive))
            print(json.dumps(report,indent=2))
            if not any("rise_ns" in x for x in report["results"]):
                raise SystemExit(1)
        except (OSError,ValueError,KeyError,RuntimeError,zipfile.BadZipFile) as e:
            print(json.dumps({"status":"BLOCKED","reason":str(e),"electrical_qualification":"BLOCKED"}))
            raise SystemExit(1)
