"""Isolated 70-IC ATX candidate: six multiplexers replace eight ACT151.

MC74AC157/D and MC74AC153/D, Feb 2024 rev9, pp1,5,6.
Functional/pin audit and reference-condition timing screen only.
"""
import argparse
from itertools import product
from pathlib import Path
import build_rev9_integrated as cpu
import rev10_atx_ph2_candidate as prior
from verify_rev9_integrated import read, require
from rev10_spare_inventory import nc

V,G="+5V","GND"
M157="MC74ACT157DR2G"
M153="MC74ACT153DR2G"
OLD={f"U{i}" for i in range(22,30)}
REMOVED={"U28","U29","C28","C29"}
A157=(2,5,14,11)
B157=(3,6,13,10)
Y157=(4,7,12,9)
D153=((6,5,4,3),(10,11,12,13))
Y153=(7,9)

def devices():
    for k in range(2):
        n={1:"OP5",15:G,8:G,16:V}
        for ch in range(4):
            b=4*k+ch
            n.update({A157[ch]:f"ADD{b}",B157[ch]:f"NAND{b}",Y157[ch]:f"ALU_SEL{b}"})
        yield f"U{22+k}",M157,n
    for k in range(4):
        n={14:"OP0",2:"OP1",1:G,15:G,8:G,16:V}
        for ch in range(2):
            b=2*k+ch
            n.update(zip(D153[ch],(f"IMM{b}",f"ALU_SEL{b}",f"MEM_DATA{b}",f"IN{b}")))
            n[Y153[ch]]=f"BUS{b}"
        yield f"U{24+k}",M153,n

def generate(output):
    old=cpu.build_bus_sheet
    old_parts=cpu.PARTS.copy()
    def bus(*a,**kw):
        s=old(*a,**kw)
        require({r for r,m,_,_ in s.parts if r in OLD and m==cpu.MPN_MUX}==OLD,"reference mux drift")
        s.parts=[p for p in s.parts if p[0] not in OLD]
        for r,m,n in devices():
            s.add(r,m,n)
        return s
    try:
        cpu.PARTS[M157]=cpu.Part(cpu.symbol_pins(
            {1:"S",15:"E_N",**{p:f"I0_{i}" for i,p in enumerate(A157)},
             **{p:f"I1_{i}" for i,p in enumerate(B157)}},
            {p:f"Y{i}" for i,p in enumerate(Y157)},{8:G,16:V}),cpu.SO16)
        cpu.PARTS[M153]=cpu.Part(cpu.symbol_pins(
            {14:"S0",2:"S1",1:"EA_N",15:"EB_N",
             **{p:f"I{ch}_{i}" for ch,ps in enumerate(D153) for i,p in enumerate(ps)}},
            {7:"YA",9:"YB"},{8:G,16:V}),cpu.SO16)
        cpu.build_bus_sheet=bus
        prior.generate(output)
    finally:
        cpu.build_bus_sheet=old
        cpu.PARTS.clear()
        cpu.PARTS.update(old_parts)

def compare(base,cand,verbose=True):
    bp,bn,bd=base
    cp,cn,cd=cand
    require(sum(r.startswith("U") for r in bp)==72 and len(bp)==228,"reference count")
    require(all(bp[r]==cpu.MPN_MUX for r in OLD),"reference model")
    for b in range(8):
        r=f"U{22+b}"
        expected={**dict(zip(cpu.MUX_S,("OP0","OP1","OP5"))),
                  **dict(zip(cpu.MUX_D,(f"IMM{b}",f"ADD{b}",f"MEM_DATA{b}",f"IN{b}",
                                      f"IMM{b}",f"NAND{b}",f"MEM_DATA{b}",f"IN{b}"))),
                  5:f"BUS{b}",7:G,8:G,16:V}
        require(all(bn.get((r,p))==n for p,n in expected.items()) and nc(bn.get((r,6))),"reference pin drift "+r)
    new=list(devices())
    wantparts={r:v for r,v in bp.items() if r not in REMOVED}
    wantparts.update({r:m for r,m,n in new})
    require(cp==wantparts and len(cp)==224 and sum(r.startswith("U") for r in cp)==70
            and sum(r.startswith("C") for r in cp)==84,"component delta")
    want={k:v for k,v in bn.items() if k[0] not in OLD|REMOVED}
    want.update({(r,p):v for r,m,n in new for p,v in n.items()})
    for k in set(want)|set(cn):
        x,y=cn.get(k),want.get(k)
        require(x==y or (nc(x) and nc(y)),f"unexpected pin {k}: {x} != {y}")
    drivers={n:{k for k in ds if k[0] not in OLD} for n,ds in bd.items() if not nc(n)}
    drivers={n:ds for n,ds in drivers.items() if ds}
    for r,m,n in new:
        for p in Y157 if m==M157 else Y153:
            require(n[p] not in drivers,"multiple driver")
            drivers[n[p]]={(r,p)}
    require(drivers=={n:ds for n,ds in cd.items() if not nc(n)},"driver delta")
    for b in range(8):
        net=f"BUS{b}"
        before={k for k,v in bn.items() if v==net and k[0] not in OLD}
        after={k for k,v in cn.items() if v==net and k[0] not in OLD}
        require(before==after and len(after)==6,"BUS sink delta")
    if verbose:
        print("PASS 72 -> 70 ICs, 228 -> 224 refs, 86 -> 84 caps, exact pin and driver comparison")
        for net in ("OP0","OP1","OP5","IMM0","MEM_DATA0","IN0","ADD0","NAND0","BUS0"):
            print("MUX_ENDPOINTS",net,sum(v==net for v in bn.values()),sum(v==net for v in cn.values()))

def truth(pins):
    # Interpret physical inputs and outputs separately from generator.
    # Each byte pattern sweeps every bit position and all 256 opcodes.
    for op,pat in product(range(256),range(32)):
        env={G:0,V:1,"OP0":op&1,"OP1":(op>>1)&1,"OP5":(op>>5)&1}
        for b in range(8):
            for i,s in enumerate(("IMM","ADD","NAND","MEM_DATA","IN")):
                env[f"{s}{b}"]=((pat>>i)&1)^(b&1)
        def get(r,p): return env[pins[r,p]]
        for r in ("U22","U23"):
            for p,a,b in ((4,2,3),(7,5,6),(12,14,13),(9,11,10)):
                env[pins[r,p]]=0 if get(r,15) else get(r,b if get(r,1) else a)
        for r in ("U24","U25","U26","U27"):
            for e,p,ds in ((1,7,(6,5,4,3)),(15,9,(10,11,12,13))):
                idx=2*get(r,2)+get(r,14)
                env[pins[r,p]]=0 if get(r,e) else get(r,ds[idx])
        src=("IMM",("NAND" if op&32 else "ADD"),"MEM_DATA","IN")[op&3]
        for b in range(8):
            require(env[f"BUS{b}"]==env[f"{src}{b}"],f"mux truth {op:#04x}/{pat}/{b}")
    print("PASS 8192 opcode/pattern cases, 65536 bit comparisons from exported pins")

def timing():
    # Historical timing reference (Rev9): not a qualification of Rev10.
    # All inputs ready <=101ns, D deadline129.5ns, reserve1ns. Use the
    # full 4.5..5.5V / -40..85C / 50pF onsemi reference maxima.
    # Independent input and select arcs must each meet deadline.
    arcs={"direct_select":101+13.5,"direct_data":101+11,
          "alu_select":101+10.5+11,"alu_data":101+8.5+11}
    margins={n:round(129.5-t-1,3) for n,t in arcs.items()}
    require(margins=={"direct_select":14.0,"direct_data":16.5,"alu_select":6.0,"alu_data":8.0},"margin arithmetic")
    require(min(margins.values())-2==4,"extra route budget")
    require(min(margins.values())-7<0,"late route negative")
    require(129.5-(101+13.2+16.4)-1<0,"old TI comparison")
    # 50pF is a test condition. BUS has six register inputs:
    # 4.5pF typical ->37pF, 8pF proxy ->58pF. Not proof of actual load.
    require(10+6*4.5==37 and 10+6*8==58,"load sensitivity")
    print("MUX_SETUP_REFERENCE_NS",margins)
    print("BLOCKED actual BUS load, min/hold, skew, STORE capture, source arrival, integrated RTL and fabrication")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--generate",type=Path)
    p.add_argument("--compare",nargs=2,type=Path)
    a=p.parse_args()
    if a.generate: generate(a.generate)
    if a.compare:
        b,c=map(read,a.compare)
        compare(b,c)
        truth(c[1])
        timing()
        parts,pins,drivers=c
        for key,net in ((("U22",1),"OP0"),(("U22",3),"ADD0"),
                        (("U24",14),"OP1"),(("U24",1),V),
                        (("U24",5),"ADD0"),(("U25",10),"IMM0"),
                        (("U42",2),"BUS1")):
            try: compare(b,(parts,pins|{key:net},drivers),False)
            except ValueError as exc: print("PASS negative",key,str(exc))
            else: raise ValueError(f"missed mutation {key}")
        print("PASS seven pin mutations")
if __name__=="__main__": main()
