"""Conservative STORE capture screen with ZERO minimum path delays.

TI SCAS537F p5 (ACT574): setup 2.5, hold 1, pulse 4, Q max 12ns.
TI SCAS517G p6 (ACT244): propagation max 10ns.
TI SCAS520J p6 (ACT74): clock-to-Q rise max 13, fall max 11.5ns.
These maxima are conditional on vendor reference conditions; not extracted.
All times relative to PH4-generating master edge at t=128.
No assumption that Flash, mux, counter or keyboard path has positive minimum.
Data-valid upper bound inherited from Rev9; must be qualified for Rev10.
"""
from itertools import product

LEGAL={0x14,0x15,0x17,0x34,0x35,0x37}

def decoded(op):
    # U44: dst5 = op[4]&op[2], A2 = op[3], A1:A0=source.
    return bool(op&16 and op&4 and not op&8 and (op&3)!=2)

def margins(op,rq,rb,rr,fq,fb,fr,pc_skew,in_skew,valid,q,pc_min,in_min):
    assert op in LEGAL
    capture=128+rq+rb+rr
    fall=160+fq+fb+fr
    # Opcode or immediate can begin changing after PC clock; IN may
    # additionally change at the FRAME capture. No positive min required.
    first=160-pc_skew+pc_min
    if op&3==3:
        first=min(first,160-in_skew+in_min)
    return {
      "setup":capture-valid-2.5-1,
      "hold":first-capture-1-1,
      "high_pulse":fall-capture-4-1,
      "low_pulse":288-fall-4-1,
      # Previous write ended by t=110 (Rev9 assumption + 1ns route).
      "previous_write_hold":capture-110-1,
      # Next write OE earliest 224-3=221; reserve 2ns STORE-Q route.
      "ready_before_enable":221-capture-q-2-1,
    }

def main():
    assert {op for op in range(64) if decoded(op)}==LEGAL
    assert not decoded(0x16) and not decoded(0x36)
    ranges=((0,13),(0,10),(0,2),(0,11.5),(0,10),(0,2),
            (0,3),(0,3),(100,116.4),(0,12),(0,4),(0,6.5))
    minimum={}
    n=0
    for op,p in product(sorted(LEGAL),product(*ranges)):
        for name,value in margins(op,*p).items():
            if name not in minimum or value<minimum[name][0]:
                minimum[name]=(value,op,p)
        n+=1
    assert n==24576
    expected={"setup":8.1,"hold":2,"high_pulse":2,"low_pulse":99.5,
              "previous_write_hold":17,"ready_before_enable":53}
    for name,(v,op,p) in minimum.items():
        assert abs(v-expected[name])<1e-8,(name,v,op,p)
        assert v>0
        print(name,round(v,3),"ns conditional",hex(op),p)
    print("PASS",n,"independent STORE capture corners; zero minimum paths included")
    # Deliberately test fast next data, late capture, short pulse and late data.
    for name,idx,val in (("hold",2,5),("hold",6,6),("high_pulse",2,5),
                         ("setup",8,126),("ready_before_enable",9,70),
                         ("previous_write_hold",0,-20)):
        _,op,p=minimum[name]
        p=list(p);p[idx]=val
        got=margins(op,*p)[name]
        assert got<0,(name,got)
        print("PASS STORE aperture negative",name,round(got,3))
    p=[13,10,2,0,0,0,0,6,116.4,12,0,0]
    assert margins(0x17,*p)["hold"]==-1
    assert margins(0x14,*p)["hold"]==5
    print("PASS independent early FRAME/IN negative, IMM unaffected")
    # Compare route/skew sensitivity, including old 5ns allocation.
    print("route_ns,master_skew_ns,zero_min_hold_ns,zero_min_high_pulse_ns")
    for route,skew in product(range(6),range(7)):
        p=[13,10,route,0,0,0,skew,skew,116.4,12,0,0]
        m=margins(0x17,*p)
        print(f"{route},{skew},{m['hold']},{m['high_pulse']}")
    # Direct reference has more timing margin, but PH4 proxy remains 58pF
    # even after moving J2.5. H/V buffered plans use existing outputs.
    direct=[13,0,2,0,0,0,3,3,116.4,12,0,0]
    assert margins(0x17,*direct)["hold"]==12
    print("OPEN: route <=2ns each edge, master skew <=3ns, source valid <=116.4ns, reference-load maxima; PCB and actual keyboard/reset integration unqualified")
if __name__=="__main__": main()
