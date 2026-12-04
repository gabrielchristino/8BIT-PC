"""Read-only TI model archive inventory; never run or extract vendor files."""
import argparse
import hashlib
import io
import json
import re
import zipfile
from pathlib import Path, PurePosixPath

URL="https://www.ti.com/lit/zip/SLUM788"
LIMIT=8*1024*1024
MAX_FILES=128
TEXT_EXT={".lib",".cir",".sub",".mod",".net",".inc",".sp",".spi",".txt",".out"}
# Syntax markers are hints, not a parser or a compatibility verdict.
MARKERS={
    "protected":r"(?im)^\s*\.(?:protect|unprotect|encrypt|endcrypt)\b|\$CDNENCSTART|\$CDNENCFINISH",
    "pspice_abm":r"(?im)\b(?:VALUE|TABLE|LAPLACE|FREQ)\s*(?:=|\{)",
    "pspice_digital":r"(?im)^\s*U\S+\s+(?:AND|OR|INV|NAND|NOR|DFF|BUF|LOGICEXP|PINDLY)\b",
    "external_include":r"(?im)^\s*\.(?:include|inc|lib)\s+",
    "control_commands":r"(?im)^\s*\.(?:control|endc)\b",
}
def inspect(data):
    if len(data)>LIMIT:
        raise ValueError("archive too large")
    files=[]
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        entries=z.infolist()
        if len(entries)>MAX_FILES or sum(i.file_size for i in entries)>LIMIT:
            raise ValueError("archive expansion limit")
        seen=set()
        for i in entries:
            name=i.filename.replace(chr(92),"/")
            path=PurePosixPath(name)
            if path.is_absolute() or ".." in path.parts or ":" in name or name.casefold() in seen:
                raise ValueError("unsafe or duplicate archive entry")
            seen.add(name.casefold())
            if i.flag_bits&1:
                raise ValueError("encrypted ZIP entry")
            if i.is_dir():
                continue
            raw=z.read(i)
            row={"file":name,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
            if path.suffix.lower() in TEXT_EXT:
                source=raw.decode("utf-8",errors="replace")
                row["markers"]=[k for k,p in MARKERS.items() if re.search(p,source)]
                row["subcircuits"]=[{"name":m.group(1),"pins":len(m.group(2).split())}
                     for m in re.finditer(r"(?im)^\s*\.subckt\s+(\S+)\s*([^\r\n]*)",source)]
            files.append(row)
    model=[s for f in files for s in f.get("subcircuits",[])
           if "TPS543320" in s["name"].upper()]
    if not model:
        raise ValueError("readable TPS543320 subcircuit not found; encrypted/binary/other format possible")
    return {"status":"MODEL_METADATA_ONLY","source":URL,
            "sha256":hashlib.sha256(data).hexdigest(),"files":files,
            "candidate_subcircuits":model,"ngspice_compatibility":"NOT_TESTED",
            "electrical_qualification":"BLOCKED"}

def selftest():
    def archive(name,contents):
        b=io.BytesIO()
        with zipfile.ZipFile(b,"w",compression=zipfile.ZIP_DEFLATED) as z:
            z.writestr(name,contents)
        return b.getvalue()
    fixture=".SUBCKT TPS543320_TEST VIN SW GND\nE1 SW GND VALUE={V(VIN)}\n.ENDS\n"
    r=inspect(archive("test.lib",fixture))
    assert r["candidate_subcircuits"]==[{"name":"TPS543320_TEST","pins":3}]
    assert "pspice_abm" in r["files"][0]["markers"]
    assert r["ngspice_compatibility"]=="NOT_TESTED"
    assert r["electrical_qualification"]=="BLOCKED"
    for bad in (b"html",archive("x.lib",fixture.replace("TPS543320","OTHER")),
                archive("../x.lib",fixture),archive("x.lib","x"*(LIMIT+1))):
        try:
            inspect(bad)
        except (ValueError,zipfile.BadZipFile):
            pass
        else:
            raise AssertionError("negative archive accepted")
    print("PASS buck metadata fixture: positive and four negatives; no vendor simulation")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",type=Path)
    a=p.parse_args()
    if not a.archive:
        selftest()
    else:
        try:
            if a.archive.stat().st_size>LIMIT:
                raise ValueError("archive too large")
            print(json.dumps(inspect(a.archive.read_bytes()),indent=2))
        except (ValueError,OSError,RuntimeError,zipfile.BadZipFile,NotImplementedError) as exc:
            print(json.dumps({"status":"BLOCKED","source":URL,"reason":str(exc),
                              "ngspice_compatibility":"NOT_TESTED","electrical_qualification":"BLOCKED"}))
            raise SystemExit(1)
