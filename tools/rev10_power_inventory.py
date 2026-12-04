"""Power inventory of the actual cumulative KiCad candidate, not signoff."""
import argparse
from collections import Counter
from pathlib import Path
from verify_rev9_integrated import read

def classify(model):
    # Values are conditional datasheet maxima in mA, not estimates
    # of total system current. Outputs unloaded in these tests.
    if model.startswith("SST39SF010A-70"):
        return "flash", 25., 35., "70ns read / program-erase, unloaded"
    if model.startswith("CY7C199CN") and "-15" in model:
        return "sram", 80., 80., "15ns active, unloaded"
    if model in ("SN74ACT74D", "SN74ACT74DR"):
        return "act74", .020, .020, "static CMOS inputs, unloaded"
    return "uncharacterized", None, None, "no current bound assigned"

def inventory(parts, pins, expected=70):
    chips={r:m for r,m in parts.items() if r.startswith("U")}
    if len(chips)!=expected:
        raise ValueError("IC count mismatch")
    rows=[]
    for ref,model in sorted(chips.items()):
        kind,normal,program,condition=classify(model)
        supply_nets=sorted({net for (r,p),net in pins.items()
                            if r==ref and net and (net.startswith("+") or net=="GND")})
        rows.append((ref,model,kind,normal,program,condition,supply_nets))
    return rows

def partial(rows):
    # Do not return a fabricated total by treating uncharacterized as zero.
    known=[r for r in rows if r[3] is not None]
    return sum(r[3] for r in known),sum(r[4] for r in known),len(rows)-len(known)

def external_ma(cap_pf, volts, rising_mhz):
    if min(cap_pf,volts,rising_mhz)<0:
        raise ValueError("negative switching parameter")
    return cap_pf*volts*rising_mhz/1000.

def selftest():
    parts={"U1":"SST39SF010A-70-4C-PHE","U2":"CY7C199CN-15",
           "U3":"SN74ACT74D","U4":"UNKNOWN","C1":"100nF"}
    rows=inventory(parts,{("U1",32):"+5V"},4)
    a,b,missing=partial(rows)
    assert abs(a-105.02)<1e-9 and abs(b-115.02)<1e-9 and missing==1
    assert rows[0][-1]==["+5V"]
    assert classify("SST39SF010A-55")[3-1] is None
    assert abs(external_ma(50,5,31.25)-7.8125)<1e-9
    assert external_ma(50,5,0)==0
    for f in (lambda: inventory(parts,{},3),lambda: external_ma(-1,5,1)):
        try:
            f()
        except ValueError:
            pass
        else:
            raise AssertionError("negative fixture accepted")
    print("PASS power inventory fixtures: known/unknown, wrong speed grade, count, switching and negative load")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("netlist",type=Path)
    args=p.parse_args()
    selftest()
    parts,pins,_=read(args.netlist)
    rows=inventory(parts,pins)
    print("Actual candidate ICs:",len(rows),"distinct MPN values:",len({r[1] for r in rows}))
    for model,n in sorted(Counter(r[1] for r in rows).items()):
        print("POWER_BOM",n,model)
    for ref,model,kind,normal,program,condition,nets in rows:
        print("POWER_REF",ref,model,kind,normal,program,condition,"rail connections (not pin roles):",",".join(nets))
    a,b,missing=partial(rows)
    print("POWER_PARTIAL_mA read",a,"program_envelope",b,"uncharacterized_ICs",missing)
    assert any(r[2]=="flash" for r in rows)
    assert any(r[2]=="sram" for r in rows)
    # No claim of zero current for unmatched components or of total current.
    for c in (36,50,66):
        print("CLOCK_LOAD_PROXY_mA",c,external_ma(c,5.151,31.25))
    print("BLOCKED total current: internal switching CPD, TTL delta ICC, external loads,")
    print("other ICs, regulator loss, keyboard/DAC loads and transient measurements remain open")

if __name__=="__main__":
    main()
