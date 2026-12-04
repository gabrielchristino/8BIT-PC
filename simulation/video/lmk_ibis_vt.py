"""Characterize the vendor V/T fixtures; not a board or full IBIS simulation."""
import argparse
import json
import re
import math
import zipfile
from pathlib import Path
from lmk_ibis_iv import load, number

TARGET="cmos_out_3p3"

def blocks(raw):
    result=[]
    for line in raw.decode("ascii",errors="strict").splitlines():
        line=line.split("|",1)[0].strip()
        if not line:
            continue
        m=re.match(r"^\[([^]]+)\]\s*(.*)$",line)
        if m:
            result.append((m[1].lower().replace("_"," "),m[2],[]))
        elif result:
            result[-1][2].append(line)
    return result

def numeric(s):
    # Prefer the existing IBIS number parser: a bare f is femto, not farads.
    try:
        return number(s)
    except ValueError:
        stripped=re.sub(r"(?:[Oo]hms?|sec|[FHs])$","",s)
        if stripped==s:
            raise
        return number(stripped)

def parse_wave(rows):
    fixture={}
    points=[]
    started=False
    for row in rows:
        m=re.fullmatch(r"([A-Za-z_]+)\s*=?\s*(\S+)",row)
        if m and not started:
            key=m[1].lower()
            if key in fixture:
                raise ValueError("duplicate fixture parameter")
            fixture[key]=numeric(m[2])
            continue
        f=row.split()
        if len(f)!=4:
            raise ValueError("expected time and three voltage columns")
        started=True
        points.append((numeric(f[0]),*[None if x.upper()=="NA" else numeric(x) for x in f[1:]]))
    if "r_fixture" not in fixture or "v_fixture" not in fixture:
        raise ValueError("fixture R/V missing")
    if fixture["r_fixture"]<=0 or len(points)<2 or points[0][0]<0 or any(b[0]<=a[0] for a,b in zip(points,points[1:])):
        raise ValueError("invalid fixture or time axis")
    return fixture,points

def crossings(points,level):
    hits=[]
    for (ta,va),(tb,vb) in zip(points,points[1:]):
        # Half-open convention avoids duplicate crossings at a sample.
        if va<level<=vb or vb<level<=va:
            hits.append((ta+(tb-ta)*(level-va)/(vb-va),1 if vb>va else -1))
    return hits

def metrics(points,col,direction):
    p=[(r[0],r[col+1]) for r in points]
    if any(v is None for _,v in p):
        raise ValueError("missing V/T column")
    lo,hi=crossings(p,.8),crossings(p,2.)
    start,end=(.8,2.) if direction==1 else (2.,.8)
    a,b=(lo,hi) if direction==1 else (hi,lo)
    out={"start_v":round(p[0][1],5),"end_v":round(p[-1][1],5),
         "minimum_v":round(min(v for _,v in p),5),"maximum_v":round(max(v for _,v in p),5),
         "crossings_0p8":len(lo),"crossings_2p0":len(hi)}
    if len(a)!=1 or len(b)!=1 or a[0][1]!=direction or b[0][1]!=direction or b[0][0]<=a[0][0] or not (p[0][1]<start and p[-1][1]>end if direction==1 else p[0][1]>start and p[-1][1]<end):
        out["status"]="NO_CLEAN_TTL_TRAVERSAL"
    else:
        out.update(status="FIXTURE_TRAVERSAL",first_ns=round(a[0][0]*1e9,6),
                   last_ns=round(b[0][0]*1e9,6),transition_ns=round((b[0][0]-a[0][0])*1e9,6))
    return out

def analyze(raw):
    active=False
    found=0
    waves=[]
    model_header=[]
    package=[]
    pin_rows=[]
    selectors=set()
    for key,value,rows in blocks(raw):
        if key=="package":
            package.extend(rows)
        elif key=="pin":
            pin_rows.extend(rows)
        elif key=="model selector":
            if any(r.split()[0].lower()==TARGET for r in rows):
                selectors.add(value)
        elif key=="model":
            active=value.lower()==TARGET
            found+=active
            if active:
                model_header=rows
        elif key in ("rising waveform","falling waveform") and active:
            fixture,points=parse_wave(rows)
            results=[]
            for i,corner in enumerate(("typ","min","max")):
                try:
                    results.append({"corner":corner,**metrics(points,i,1 if key=="rising waveform" else -1)})
                except ValueError as e:
                    results.append({"corner":corner,"status":"BLOCKED","reason":str(e)})
            waves.append({"direction":key,"fixture":fixture,"samples":len(points),"results":results})
    if found!=1 or sum(w["direction"]=="rising waveform" for w in waves)!=2 or sum(w["direction"]=="falling waveform" for w in waves)!=2:
        raise ValueError("expected one model with two rising and two falling fixtures")
    mapped=[]
    for r in pin_rows:
        fields=r.split()
        if len(fields)>=3 and (fields[2].lower()==TARGET or fields[2] in selectors):
            mapped.append(fields[0])
    return {"status":"VENDOR_FIXTURE_VT_ONLY","model":TARGET,"mapped_pins":mapped,
            "package_parameters_present":sorted({r.split()[0] for r in package}),
            "c_comp_present":any(re.match(r"c_comp\b",r,re.I) for r in model_header),
            "waveforms":waves,"electrical_qualification":"BLOCKED"}

def self_test():
    assert numeric('1f')==1e-15 and numeric('1pF')==1e-12
    assert numeric('50Ohm')==50 and numeric('1ns')==1e-9
    def wave(kind,ref,body):
        return f"[{kind} Waveform]\nR_fixture = 50\nV_fixture = {ref}\n"+body
    rise="0 0 0 0\n1n 1 1 1\n3n 3 3 3\n"
    fall="0 3 3 3\n1n 2 2 2\n3n 0 0 0\n"
    raw=("[Model] "+TARGET+"\nModel_type Output\n"+wave("Rising",0,rise)+wave("Rising",3,rise)+wave("Falling",0,fall)+wave("Falling",3,fall)+"[End]\n").encode()
    report=analyze(raw)
    assert len(report["waveforms"])==4
    assert all(r["transition_ns"]==1.2 for w in report["waveforms"] for r in w["results"])
    bad=raw.replace(b"3n 3 3 3",b"3n 1 1 1")
    assert all(r["status"]=="NO_CLEAN_TTL_TRAVERSAL" for r in analyze(bad)["waveforms"][0]["results"])
    bad=raw.replace(b"1n 1 1 1",b"1n 1 NA 1")
    assert analyze(bad)["waveforms"][0]["results"][1]["status"]=="BLOCKED"
    for bad in (raw.replace(b"R_fixture = 50\n",b""),raw.replace(b"3n 3 3 3",b"0n 3 3 3"),raw.replace(TARGET.encode(),b"wrong")):
        try:
            analyze(bad)
        except ValueError:
            pass
        else:
            raise AssertionError("negative missed")
    # A non-monotonic edge that crosses twice is not accepted.
    assert metrics([(0,0,0,0),(1e-9,2.5,2.5,2.5),(2e-9,.5,.5,.5),(3e-9,3.3,3.3,3.3)],0,1)["status"]=="NO_CLEAN_TTL_TRAVERSAL"
    print("PASS V/T synthetic fixtures and six negative controls")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",type=Path)
    a=p.parse_args()
    if not a.archive:
        self_test()
    else:
        try:
            print(json.dumps(analyze(load(a.archive)),indent=2))
        except (OSError,ValueError,KeyError,RuntimeError,zipfile.BadZipFile) as e:
            print(json.dumps({"status":"BLOCKED","reason":str(e),"electrical_qualification":"BLOCKED"}))
            raise SystemExit(1)
