"""Compare the actual #376 HC ALU variants against the existing Flash55 proxy.

Sources: TI SCLS181H (HC00), SCHS176E (HC283), 4.5 V/50 pF:
HC00 A/B->Y max 18 ns (25 C), 23 ns (-40..85 C).
HC283 A/B->COUT max 39/49 ns, CIN->S3 46/58 ns; A/B->Sn 42/53 ns.
Use the existing rev10_hc_flash55.py timing() 250 ns feedback and OP5
proxies, not a new timing closure claim. No measured board load or minimum
delay, no new clock, no new opcode, no hardware promotion.
"""
import argparse
from pathlib import Path
from collections import Counter
import rev10_discrete_alu as hw

MARKER = "PASS discrete HC ALU comparative timing and topology screen; electrical qualification BLOCKED"
FLASH = "SST39SF020A-55-4I-NHE"
SKEWS = (3, 10, 21)
# Wide is -40..85 C; room25 is a single data sheet condition, not a range.
DELAY = {"room25": (55, 18, 39+46), "wide": (55, 23, 49+58)}
SINKS = {"U30", "U31", "U32", "U33", "U34", "U42"}

def endpoints(n, net, direction):
    return {r for (r, pin), v in n.items() if v[0] == net and v[2] == direction}

def inspect(c):
    p,n=c
    for r in SINKS:
        assert p[r][0]=="SN74HC574N"
    assert n["U30",11][0]=="CLK_OPB" and n["U31",11][0]=="CLK_ACC"
    assert p["U14"][0]==FLASH
    assert endpoints(n,"OP5","output")=={"U14"}
    assert endpoints(n,"OP5","input")=={"U22","U23"}
    counts=Counter()
    for i in range(8):
        m157=f"U{22+i//4}"; m153=f"U{24+i//2}"
        assert p[m157][0]=="CD74HCT157E" and p[m153][0]=="CD74HCT153E"
        for src, r in (("ACC","U31"),("OPB","U30")):
            assert endpoints(n,src+str(i),"output")=={r}
        for op in ("ADD","NAND"):
            assert len(endpoints(n,op+str(i),"output"))==1
            assert endpoints(n,op+str(i),"input")=={m157}
        assert endpoints(n,f"ALU_SEL{i}","output")=={m157}
        assert endpoints(n,f"ALU_SEL{i}","input")=={m153}
        assert endpoints(n,f"BUS{i}","output")=={m153}
        assert endpoints(n,f"BUS{i}","input")==SINKS
        for rr in ("ACC","OPB"):
            pin_count=sum(v[0]==rr+str(i) and v[2]=="input" for v in n.values())
            counts[pin_count]+=1
    # Count pins, not packages: ACC7 has two extra U16 inputs.
    assert counts=={2:15,4:1}
    # Six HC574 inputs at 10 pF maximum each alone can exceed the
    # 50 pF switching fixture; do not assert that setup margins hold.
    print("operand input-pin inventory",dict(counts),"BUS sinks 6 x 10 pF max plus wiring")

def feedback(delay, skew):
    # Preserve the prior 250 ns wide feedback proxy and all shared terms.
    return 250-35-45-delay-31-43-25-skew-5

def op5(skew):
    # Shared unchanged 200 ns room25 proxy from rev10_hc_flash55.timing.
    return 200-28-39-55-29-34-20-skew-5

def selftest(base,nand,both):
    hw.audit(base,nand,"nand"); hw.audit(base,both,"both")
    for c in (base,nand,both): inspect(c)
    for profile,(flash,gate,carry) in DELAY.items():
        print(profile,"ALU cell maximum ns",flash,gate,carry,"NAND delta",flash-gate,"ADD penalty",carry-flash)
    f,g,a=DELAY["wide"]
    for skew in SKEWS:
        print("wide feedback proxy skew",skew,"base ADD/NAND",feedback(f,skew),
              "64 ADD",feedback(f,skew),"64 NAND",feedback(g,skew),
              "65 ADD",feedback(a,skew),"65 NAND",feedback(g,skew),
              "OP5 room25 all",op5(skew))
    assert [feedback(f,s) for s in SKEWS]==[8,1,-10]
    assert [feedback(g,s) for s in SKEWS]==[40,33,22]
    assert [feedback(a,s) for s in SKEWS]==[-44,-51,-62]
    assert [op5(s) for s in SKEWS]==[-13,-20,-31]
    # Reject invalid path assumptions on actual parsed data.
    p,n=base
    bad=[(p|{"U22":("SN74ACT157N",p["U22"][1])},n),
         (p,n|{("U31",11):("CLK_OPB",*n["U31",11][1:])}),
         (p,n|{("U42",2):("WRONG",*n["U42",2][1:])}),
         (p,n|{("U23",1):("WRONG",*n["U23",1][1:])})]
    for c in bad:
        try: inspect(c)
        except AssertionError: pass
        else: raise AssertionError("invalid path accepted")
    # Broken high-nibble carry must not pass the exact package audit.
    p,n=both
    try: hw.audit(base,(p,n|{("U28",hw.CIN):("GND",*n["U28",hw.CIN][1:])}),"both")
    except AssertionError: pass
    else: raise AssertionError("broken carry accepted")
    print("five negative controls rejected")
    print("64 NAND is preferred for further physical qualification only; 63 reference retained; 65 ADD deferred")
    print("OPEN OP5, hold/contamination, actual load/slew, physical PVT, clock phase and other system gates")
    print(MARKER)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("base","nand","both"): p.add_argument(name,type=Path)
    a=p.parse_args()
    selftest(hw.read(a.base),hw.read(a.nand),hw.read(a.both))
