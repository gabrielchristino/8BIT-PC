"""Audit actual flags70 clock and reset loading, not a physical signoff.

All uncharacterized input capacitances are explicit screening allowances.
Extract endpoints from KiCad XML; never silently drop an unknown load.
Compare the approved compact69 reference with flags70, not a synthetic circuit.
"""
import argparse
from pathlib import Path
from verify_rev9_integrated import read,require

NETS=("PH1","PH3","PH4","FRAME_CLK","POR_N","LOCAL_POR_N","H_CLK","V_CLK",
      "SCAN_CLK_A","SCAN_CLK_B","RELEASE_CLK","RST_A_N","RST_B_N","RST_C_N")
PCB_PF=10
REFERENCE_PF=50
# ACT161 and ACT273: 10pF reference maximum from existing timing audit.
# Other logic and passive probe connections: screening allowances, not limits.
def input_allowance(model):
    if "ACT161" in model or "ACT273" in model: return 10,"datasheet-reference"
    if any(f in model for f in ("ACT74","ACT244","ACT574","ACT00","ACT08","ACT11","ACT02","ACT04","ACT20","ACT32","ACT151","ACT138","HCT14")):
        return 8,"proxy"
    return 10,"unknown/probe proxy"

def branch(data,signal):
    parts,pins,drivers=data
    names={n for n in pins.values() if n.split("/")[-1]==signal}
    require(len(names)==1,f"ambiguous/missing clock/reset {signal}: {names}")
    name=next(iter(names))
    source=drivers.get(name,set())
    require(len(source)==1,f"clock/reset driver {signal}: {source}")
    sinks={k for k,n in pins.items() if n==name}-source
    require(sinks,f"no sinks {signal}")
    details=[(r,p,parts[r],*input_allowance(parts[r])) for r,p in sorted(sinks)]
    return source,sinks,PCB_PF+sum(d[3] for d in details),details

def audit(base,candidate,verbose=True):
    expected={
        "FRAME_CLK":({("U208",3)},set()),
        "H_CLK":(set(),{("U208",3)}),
        "RELEASE_CLK":({("U213",11)},set()),
        "RST_C_N":({("U213",1)},set()),
    }
    for sig in NETS:
        old,now=branch(base,sig),branch(candidate,sig)
        add,remove=expected.get(sig,(set(),set()))
        require(old[0]==now[0],f"driver changed {sig}")
        require(now[1]-old[1]==add and old[1]-now[1]==remove,f"sink delta {sig}")
        if verbose:
            print(f"{sig}: driver={sorted(now[0])}; {old[2]} -> {now[2]} pF proxy; "
                  f"{'ABOVE' if now[2]>REFERENCE_PF else 'within'} 50pF reference")
            for r,p,m,pf,kind in now[3]: print(f"  {r}.{p} {m}: {pf}pF ({kind})")
    # Exact local branch loads inferred from pin counts, not hand-copied totals.
    for sig,pf in {"H_CLK":30,"V_CLK":40,"RELEASE_CLK":36,
                   "RST_A_N":40,"RST_B_N":38,"RST_C_N":44}.items():
        require(branch(candidate,sig)[2]==pf,f"load budget changed {sig}")
    require(branch(candidate,"FRAME_CLK")[2]-branch(base,"FRAME_CLK")[2]==8,"FRAME load delta")
    if verbose: print("PASS real-netlist clock/reset ownership and sink deltas; overload/unknown proxies remain engineering gates")

def reset_budget(route_skew=2.5,phase_skew=21,reset_route=5):
    # Release2 Q -> ACT244 -> local /MR or /CLR.
    # Min bounds at reference loads only, not guaranteed on the actual PCB.
    ff_min,ff_max,buf_min,buf_max=3,13,1.5,10
    removal273=2
    recovery161=5.3
    reserve=1
    # U202B and U213 sample the SAME RELEASE_CLK branch; the latter's
    # reset deasserts after that edge. Do not mistake next-cycle recovery
    # for same-edge removal.
    removal=ff_min+buf_min-route_skew-removal273-reserve
    next_capture=160-ff_max-buf_max-reset_route-route_skew-removal273-reserve
    first_count=96-phase_skew-ff_max-buf_max-reset_route-recovery161-reserve
    init_frame=128-phase_skew-ff_max-buf_max-reset_route-reserve
    return removal,next_capture,first_count,init_frame

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("base",type=Path)
    p.add_argument("candidate",type=Path)
    a=p.parse_args()
    base,candidate=map(read,(a.base,a.candidate))
    require(sum(r.startswith("U") for r in base[0])==69,"reference count")
    require(sum(r.startswith("U") for r in candidate[0])==70,"candidate count")
    audit(base,candidate)
    parts,pins,drivers=candidate
    for key,net in ((("U208",3),"PH1"),(("U213",11),"PH4"),
                    (("U213",1),"POR_N"),(("U205",2),"PH3")):
        try: audit(base,(parts,pins|{key:net},drivers),False)
        except ValueError: pass
        else: raise ValueError(f"missed clock/reset mutation {key}")
    print("PASS four clock/reset endpoint mutations")
    removal,capture,count,init=reset_budget()
    for got,want in zip((removal,capture,count,init),(-1,126.5,40.7,78)):
        require(abs(got-want)<1e-8,"reset budget regression")
    require(reset_budget(route_skew=0)[0]>0,"removal sensitivity")
    require(reset_budget(phase_skew=65)[2]<0,"first count negative")
    print(f"Conditional ACT273 same-edge removal {removal:.1f}ns; next capture recovery {capture:.1f}ns")
    print(f"Conditional first ACT161 count recovery {count:.1f}ns; INIT next FRAME available {init:.1f}ns before unspecified FF recovery")
    print("BLOCKER: same-edge ACT273 reset removal not closed. Min delays at reference loads do not qualify actual load.")
    print("OPEN: FRAME/PH1/PH3/PH4/POR fanout, reset recovery of other FFs, pulse widths and actual extracted routing")
if __name__=="__main__": main()
