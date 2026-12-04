"""Inspect the manufacturer archive; never execute/extract/redistribute it.

This is a metadata probe, NOT an IBIS validator or electrical simulation.
"""
import argparse
import hashlib
import io
import json
import re
import zipfile
from pathlib import Path

LIMIT = 4*1024*1024
URL = "https://www.ti.com/lit/zip/SNAM243"

def inspect_archive(data):
    if len(data)>LIMIT:
        raise ValueError("archive too large")
    files=[]
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        if sum(x.file_size for x in z.infolist())>LIMIT:
            raise ValueError("expanded archive too large")
        for item in z.infolist():
            if not item.filename.lower().endswith(".ibs"):
                continue
            raw=z.read(item)
            lines=raw.decode("ascii",errors="replace").splitlines()
            components,models=[],[]
            model=version=None
            for line in lines:
                line=line.split("|",1)[0].strip()
                m=re.match(r"^\[([^]]+)\]\s*(.*)$",line)
                if m:
                    key,value=m.group(1).lower().replace("_"," "),m.group(2)
                    if key=="ibis ver":
                        version=value
                    elif key=="component":
                        components.append(value)
                    elif key=="model":
                        model={"name":value,"sections":[]}
                        models.append(model)
                    elif model is not None and key in ("pullup","pulldown","ramp","rising waveform","falling waveform","voltage range"):
                        model["sections"].append(key)
                elif model is not None and line.lower().startswith("model_type "):
                    model["type"]=line.split(None,1)[1]
            files.append({"file":item.filename,"sha256":hashlib.sha256(raw).hexdigest(),"version":version,"components":components,"models":models})
    if not any(f["version"] and any(re.search(r"LMK1C110[68X]",c,re.I) for c in f["components"]) and any({"pullup","pulldown"}<=set(m["sections"]) for m in f["models"]) for f in files):
        raise ValueError("expected LMK family component and output IV sections not found")
    return {"status":"MODEL_METADATA_ONLY","source":URL,"sha256":hashlib.sha256(data).hexdigest(),"files":files,"electrical_qualification":"BLOCKED"}

def self_test():
    def arc(s):
        b=io.BytesIO()
        with zipfile.ZipFile(b,"w",compression=zipfile.ZIP_DEFLATED) as z:
            z.writestr("model.ibs",s)
        return b.getvalue()
    s="[IBIS Ver] 5.0\n[Component] LMK1C1108\n[Model] out\nModel_type Output\n[Pullup]\n[Pulldown]\n[Ramp]\n"
    r=inspect_archive(arc(s))
    assert r["files"][0]["models"][0]["type"]=="Output"
    assert r["electrical_qualification"]=="BLOCKED"
    for data,exc in [(arc(s.replace("LMK1C1108","unrelated")),ValueError),(b"<html>",zipfile.BadZipFile),(arc("x"*(LIMIT+1)),ValueError)]:
        try:
            inspect_archive(data)
        except exc:
            pass
        else:
            raise AssertionError("negative missed")
    print("PASS synthetic metadata probe: one positive, three negatives; not vendor simulation")

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive",type=Path)
    args=parser.parse_args()
    if args.archive is None:
        self_test()
    else:
        try:
            if args.archive.stat().st_size>LIMIT:
                raise ValueError("archive too large")
            print(json.dumps(inspect_archive(args.archive.read_bytes()),indent=2))
        except (OSError,ValueError,RuntimeError,zipfile.BadZipFile) as exc:
            print(json.dumps({"status":"BLOCKED","source":URL,"reason":str(exc),"electrical_qualification":"BLOCKED"}))
            raise SystemExit(1)
