"""Project raster10 clock/reset allocation over the exported six-mux XML.

Only a proposed endpoint overlay, not an exported 67-package netlist.
Preserve diagnostic PH1/3/4, STORE clock, ATX qualification and ring roots.
Input allowances and 50pF reference are screening proxies, not signoff.
"""
import argparse
from pathlib import Path
from rev10_flags_clock_reset_audit import branch,input_allowance,PCB_PF
from verify_rev9_integrated import read,require

# Physical pin pairs of SN74ACT244. Distinct outputs, both enables low.
CHANNELS={
    2:(18,"PH4","H_CLK"),
    4:(16,"PH4","V_CLK"),
    6:(14,"PH3","PH3_AUX"),
    8:(12,"PH2","SAMPLE_CLK"),
    11:(9,"PH1","PH1_PROBE"),
    13:(7,"PH0","RELEASE_CLK"),
    15:(5,"LOCAL_POR_N","RST_A_N"),
    17:(3,"LOCAL_POR_N","RST_B_N"),
}
REMOVED={"U208","U209","U221","U222"}
ROOTS=("PH0","PH1","PH2","PH3","PH4","LOCAL_POR_N")
SINKS={
    "H_CLK":{("U203",2),("U204",2),("J2",5)},
    "V_CLK":{("U205",2),("U206",2),("U207",2),("U42",11)},
    "PH3_AUX":{("J2",4),("U7",11)},
    "SAMPLE_CLK":{("U213",11)},
    "PH1_PROBE":{("J2",2)},
    "RELEASE_CLK":{("U202",3),("U202",11)},
    "RST_A_N":{("U203",1),("U205",1),("U206",1)},
    "RST_B_N":{("U204",1),("U207",1),("U213",1)},
}

def projected_roots(data,channels):
    # Keep every external root load from the real baseline except the
    # removed raster INIT FF. Reallocate only the eight U201 input pins.
    roots={}
    for sig in ROOTS:
        _,old,_,_=branch(data,sig)
        roots[sig]={k for k in old if k[0] not in REMOVED|{"U201"}}
    for p,(_,sig,_) in channels.items():
        roots[sig].add(("U201",p))
    return roots

def check(data,channels,sinks,verbose=True):
    parts,pins,drivers=data
    require(sum(r.startswith("U") for r in parts)==70 and len(parts)==224,"sixmux reference count")
    require(pins["U201",1]==pins["U201",19]=="GND","ACT244 OE")
    require(pins["U230",11]=="PH2","ATX qualifier")
    require(pins["U54",4]=="PH4","PC STEP")
    require(branch(data,"H_CLK")[:2]==({("U201",18)},SINKS["H_CLK"]),"H baseline")
    require(branch(data,"V_CLK")[:2]==({("U201",16)},SINKS["V_CLK"]),"V baseline")
    require(branch(data,"PH3_AUX")[:2]==({("U201",14)},SINKS["PH3_AUX"]),"PH3 baseline")
    require(branch(data,"RELEASE_CLK")[:2]==({("U201",9)},{("U202",3),("U202",11),("U213",11),("J2",2)}),"release baseline")
    require(branch(data,"PH0")[1]=={("J2",1),("U1",12),("U208",3)},"PH0 baseline")
    require(branch(data,"PH2")[1]=={("U2",12),("J2",3),("U230",11)},"PH2 baseline")
    require(channels==CHANNELS,"channel allocation")
    require(sinks==SINKS,"branch sink allocation")
    require(len({v[0] for v in channels.values()})==8,"output overlap")
    require(len({v[2] for v in channels.values()})==8,"output net overlap")
    roots=projected_roots(data,channels)
    groups={**roots,**sinks}
    flat=[k for s in groups.values() for k in s]
    require(len(flat)==len(set(flat)),"overlapping endpoints")
    require(all(r in parts and r not in REMOVED for r,p in flat),"missing endpoint")
    loads={s:PCB_PF+sum(input_allowance(parts[r])[0] for r,p in ps) for s,ps in groups.items()}
    require({s:loads[s] for s in SINKS}=={
        "H_CLK":40,"V_CLK":48,"PH3_AUX":28,"SAMPLE_CLK":20,
        "PH1_PROBE":20,"RELEASE_CLK":26,"RST_A_N":40,"RST_B_N":40},"branch load")
    require(loads["PH0"]==36 and loads["PH1"]==44 and loads["PH2"]==44 and loads["PH3"]==42 and loads["PH4"]==50,"root load")
    require(loads["LOCAL_POR_N"]==26,"local reset root")
    require(max(loads.values())<=50,"proxy exceeds reference")
    if verbose:
        for sig in ROOTS:
            print(sig,branch(data,sig)[2],"->",loads[sig],"pF proxy",sorted(roots[sig]))
        for p,(q,src,dst) in channels.items():
            print(f"U201.{p}->{q} {src}->{dst}: {loads[dst]}pF proxy",sorted(sinks[dst]))
        print("PASS projected eight channels, independent outputs, diagnostic phase and STORE/ATX preserved")
    return loads

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("netlist",type=Path)
    a=p.parse_args()
    data=read(a.netlist)
    check(data,CHANNELS,SINKS)
    for ch,ss in (
        (CHANNELS|{13:(7,"PH1","RELEASE_CLK")},SINKS),
        (CHANNELS|{8:(12,"PH3","SAMPLE_CLK")},SINKS),
        (CHANNELS|{17:(5,"LOCAL_POR_N","RST_B_N")},SINKS),
        (CHANNELS,SINKS|{"PH1_PROBE":{("J2",1)}}),
        (CHANNELS,SINKS|{"V_CLK":SINKS["V_CLK"]-{("U42",11)}}),
        (CHANNELS,SINKS|{"RST_B_N":SINKS["RST_B_N"]-{("U213",1)}}),
    ):
        try: check(data,ch,ss,False)
        except ValueError as exc: print("PASS negative",str(exc))
        else: raise ValueError("missed allocation mutation")
    print("PASS six negative controls; projected fanout only, no 67-IC netlist, skew or physical signoff")
if __name__=="__main__": main()
