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


# Exact MPN inventory from run 47392276904, not a final BOM.
EXPECTED = {
    "AP2112K-3.3TRG1":1, "CD74ACT138M96":2, "CD74ACT151M96":9,
    "CD74ACT161M96":9, "CD74ACT273M96":4, "CDC328AD":1,
    "CY7C199CN-15PXC":1, "LP5907MFX-3.3/NOPB":1, "MCP100-475DI/TO":1,
    "SN74ACT00D":1, "SN74ACT00DR":1, "SN74ACT08D":3, "SN74ACT08DR":2,
    "SN74ACT11D":1, "SN74ACT244DWR":1, "SN74ACT574DWR":6,
    "SN74ACT74D":12, "SN74ACT74DR":3, "SN74HCT14DR":2,
    "SN74LVTH244ADW":1, "SST39SF010A-70-4C-PHE":5,
    "TMUX1134PWR":2, "TPD7S019-15DBQR":1,
}
# Cpd typical pF, allocation units per package. ACT273/244 explicitly
# per FF/driver. For ambiguous SN tables use per-channel as a screening
# allocation, NOT a datasheet guarantee. HCT14 also screened per gate.
CPD = {
    "CD74ACT138M96":(110,1), "CD74ACT151M96":(120,1),
    "CD74ACT161M96":(66,1), "CD74ACT273M96":(45,8),
    "SN74ACT00D":(40,4), "SN74ACT00DR":(40,4),
    "SN74ACT08D":(20,4), "SN74ACT08DR":(20,4),
    "SN74ACT11D":(20,3), "SN74ACT244DWR":(45,8),
    "SN74ACT574DWR":(40,8), "SN74HCT14DR":(10,6),
}
FAST_CLOCKS = {"CLK_31M25","CLK_CAPTURE","CLK_SRAM"}
FF = {"SN74ACT74D","SN74ACT74DR"}
# Name, equivalent activity MHz for other logic, Cpd multiplier,
# non-master external equivalent pF, TTL allowance, 3V3 digital
# branch incl. AP2112 loss current, analog branch incl. LP5907 loss
# current, other/margin (MCP/TPD/oscillator/passives/CDC switching).
PROFILES = (
    ("low",3.125,1.,1500,20,40,50,15,False),
    ("design",6.25,1.25,3000,60,80,75,30,False),
    ("stress",12.5,1.5,6000,150,120,100,60,True),
)

def profile_budget(counts, fast_ff, profile):
    if counts != EXPECTED or not 0<=fast_ff<=30:
        raise ValueError("power model inventory or FF count mismatch")
    name,f,k,cl,ttl,lv,dac,misc,program=profile
    if min(f,k,cl,ttl,lv,dac,misc)<0:
        raise ValueError("negative budget allocation")
    volts=5.151
    cp=sum(counts[m]*c*u for m,(c,u) in CPD.items())
    ff_count=sum(counts[m]*2 for m in FF)
    logic_count=sum(counts[m] for m in CPD)+ff_count//2
    memory=counts["SST39SF010A-70-4C-PHE"]*(35 if program else 25)+80
    static=memory+logic_count*.16+40  # .16/package allowance; CDC all-low max
    dynamic=volts*k*(cp*f+45*(fast_ff*31.25+(ff_count-fast_ff)*f))/1000
    external=external_ma(cl,volts,f)+external_ma(182,volts,31.25)
    total=static+dynamic+external+ttl+lv+dac+misc
    return static,dynamic,external,total

def reserve_for_profile(current_a, start=8.860095112567436, cutoff=6.5,
                        esr=.05, latency_us=500.):
    power=5.151*current_a/.8+start*.02
    floor=cutoff+power/cutoff*esr
    if start<=floor:
        return None
    return 2*power*(latency_us+1.32)/(start**2-floor**2)

def budget_selftest():
    assert sum(EXPECTED.values())==70 and len(EXPECTED)==23
    assert sum(EXPECTED[m] for m in CPD)+sum(EXPECTED[m] for m in FF)==56
    expected=(682.852903125,1078.93040625,2032.961715625)
    totals=[profile_budget(EXPECTED,19,p)[-1] for p in PROFILES]
    for got,want in zip(totals,expected):
        assert abs(got-want)<1e-8
    assert totals[0]<totals[1]<totals[2]
    assert totals[1]*1.25<1500<totals[2]*1.25<3000
    assert reserve_for_profile(totals[2]*1.25/1000)>reserve_for_profile(.25)
    assert reserve_for_profile(3,esr=1.) is None
    for counts,fast in ((EXPECTED|{"SN74ACT00D":2},19),(EXPECTED,31)):
        try:
            profile_budget(counts,fast,PROFILES[0])
        except ValueError:
            pass
        else:
            raise AssertionError("unexpected inventory accepted")
    print("PASS power scenario fixtures, inventory mismatch and inadequate reserve")

def report_budget(rows,pins):
    counts=Counter(r[1] for r in rows)
    fast=sum(pins.get((r[0],p)) in FAST_CLOCKS
             for r in rows if r[1] in FF for p in (3,11))
    if fast!=19:
        raise ValueError("master FF assignment changed; review power model")
    budget_selftest()
    for profile in PROFILES:
        static,dynamic,external,total=profile_budget(counts,fast,profile)
        print("POWER_SCENARIO",profile[0],"static_mA",static,
              "dynamic_mA",dynamic,"external_mA",external,"total_mA",total,
              "with_25pct_mA",total*1.25,
              "12V_slow_effective_uF",reserve_for_profile(total*1.25/1000))
    print("POWER_TARGET illustrative 3A output regulator; no guaranteed bound")
    print("BLOCKED PVT/actual trace activity, TTL levels, output loads, thermal,")
    print("LDO currents, regulator accuracy, input protection and bench validation")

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
    report_budget(rows,pins)
    for c in (36,50,66):
        print("CLOCK_LOAD_PROXY_mA",c,external_ma(c,5.151,31.25))
    print("BLOCKED total current: internal switching CPD, TTL delta ICC, external loads,")
    print("other ICs, regulator loss, keyboard/DAC loads and transient measurements remain open")

if __name__=="__main__":
    main()
