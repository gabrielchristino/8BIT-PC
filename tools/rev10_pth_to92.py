"""Separate integrated TO92 candidate on the validated radial PTH variant."""
import argparse
import math
from pathlib import Path
import re
import shutil

from rev10_pth_bulk import read

OLD = "AO3400A"
NEW = "TN0702N3-G"
OLD_FP = "Package_TO_SOT_SMD:SOT-23_Handsoldering"
NEW_FP = "Package_TO_SOT_THT:TO-92_Inline"
REFS = {f"Q{101+i}" for i in range(8)}
MARKER = "PASS integrated PTH TO92 trial eight MOSFETs exact logical connectivity six negatives; physical qualification BLOCKED"


def expected(base):
    parts, pins = base
    assert len(parts) == 212 and sum(r.startswith("U") for r in parts) == 63
    assert {r for r,(v,f) in parts.items() if v == OLD} == REFS
    assert {r for r,(v,f) in parts.items() if r.startswith(("R","C")) and "_SMD:" in f} == {"C56","C58","C62","R3"}
    out, mapped = parts.copy(), pins.copy()
    for i in range(8):
        r = f"Q{101+i}"
        assert parts[r] == (OLD, OLD_FP)
        assert pins[r,"1"][:2] == (f"/Interface ativa do teclado/ROW_GATE{i}", "G")
        assert pins[r,"2"][:2] == ("GND", "S")
        assert pins[r,"3"][:2] == (f"/Interface ativa do teclado/ROW{i}", "D")
        out[r] = (NEW, NEW_FP)
        mapped[r,"1"], mapped[r,"2"] = pins[r,"2"], pins[r,"1"]
    return out, mapped


def audit(base, candidate):
    assert candidate == expected(base), "unexpected component or pin delta"


def selftest(base):
    p,n = expected(base)
    audit(base,(p,n))
    for bad in ((p|{"Q101":(OLD,NEW_FP)},n),
                (p|{"Q101":(NEW,OLD_FP)},n),
                (p,n|{("Q101","1"):n["Q101","2"],("Q101","2"):n["Q101","1"]}),
                (p,n|{("Q108","3"):("/Interface ativa do teclado/ROW0",*n["Q108","3"][1:])}),
                (p|{"R101":("100R",p["R101"][1])},n),
                ({r:v for r,v in p.items() if r!="U59"},n)):
        try:
            audit(base,bad)
        except AssertionError:
            pass
        else:
            raise AssertionError("negative accepted")
    # Conditional single-column RC envelope, initial 0V, 8us acquisition,
    # includes illustrative 125pF extra C. NOT actual coupled or thermal proof.
    resistance=6800*1.05
    factor=-math.expm1(-8e-6/(resistance*1.125e-9))
    budget=(4.5-2.3/factor)/resistance
    assert 119e-6 < budget < 120e-6
    assert (4.5-100e-6*resistance)*factor > 2.3
    assert (4.5-200e-6*resistance)*factor < 2.3
    print(f"Conditional column sink budget {budget*1e6:.3f}uA; bench leakage, VOL, capacitance and transition timing OPEN")


def change_symbol(line):
    assert line.count(OLD) == 4
    assert line.count('(number "1"') == line.count('(number "2"') == 1
    assert '(name "G"' in line and '(name "S"' in line
    return (line.replace(OLD,NEW).replace('(number "1"','(number "TEMP"')
            .replace('(number "2"','(number "1"').replace('(number "TEMP"','(number "2"'))


def generate(base, source, dest):
    expected(base)
    assert not dest.exists()
    shutil.copytree(source,dest)
    sheet = dest/"rev10_keyboard_frontend.kicad_sch"
    lib = dest/"Keyboard_Interface.kicad_sym"
    seen=set()
    symbols=0
    lines=sheet.read_text(encoding="utf-8").splitlines(keepends=True)
    for i,line in enumerate(lines):
        if line.startswith('(symbol "Keyboard_Interface:AO3400A"'):
            lines[i]=change_symbol(line)
            symbols+=1
        elif line.startswith('(symbol (lib_id "Keyboard_Interface:AO3400A")'):
            match=re.search(r'\(property "Reference" "(Q\d+)"',line)
            assert match and match[1] in REFS and match[1] not in seen
            assert line.count(OLD)==2 and line.count(OLD_FP)==1
            lines[i]=line.replace(OLD,NEW).replace(OLD_FP,NEW_FP)
            seen.add(match[1])
    assert symbols==1 and seen==REFS
    sheet.write_text("".join(lines),encoding="utf-8")
    lines=lib.read_text(encoding="utf-8").splitlines(keepends=True)
    indexes=[i for i,line in enumerate(lines) if line.startswith('(symbol "AO3400A"')]
    assert len(indexes)==1
    lines[indexes[0]]=change_symbol(lines[indexes[0]])
    lib.write_text("".join(lines),encoding="utf-8")
    print("Generated separate integrated TO92 trial; all existing wires preserved")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base",type=Path)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--generate",nargs=2,type=Path)
    group.add_argument("--compare",type=Path)
    args=parser.parse_args()
    base=read(args.base)
    selftest(base)
    if args.generate:
        generate(base,*args.generate)
    else:
        audit(base,read(args.compare))
        print(MARKER)


if __name__=="__main__":
    main()
