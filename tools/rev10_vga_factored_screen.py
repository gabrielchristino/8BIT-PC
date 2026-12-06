"""Exploratory factored raster LUT, not a hardware candidate or timing signoff.

Uses arithmetic predicates independently of the ROM generator, retains
all 18 address bits and all eight outputs. Gate arities are abstract;
no assumption that every gate type is available in ACT/DIP.
"""
import argparse
from collections import Counter
from pathlib import Path
from math import ceil

def require(ok,msg):
    if not ok: raise ValueError(msg)

def network():
    gates=[]
    cache={}
    def gate(op,*args):
        key=(op,tuple(sorted(args)))
        if key not in cache:
            cache[key]=18+len(gates)
            gates.append(key)
        return cache[key]
    A=lambda *x:gate("AND",*x)
    O=lambda *x:gate("OR",*x)
    N=lambda *x:gate("NAND",*x)
    R=lambda *x:gate("NOR",*x)
    I=lambda x:gate("NOT",x)
    h=list(range(8))
    v=list(range(8,18))
    h4=A(*h[:4])
    v4=A(*v[:4])
    vupper=A(*v[4:8])
    h198=A(h[7],h[6],O(h[5],h[4],h[3],A(h[2],h[1])))
    h159=A(h[7],O(h[6],h[5],A(h[4],h4)))
    v524=A(v[9],O(O(v[8],v[7],v[6]),v[5],v[4],A(v[3],v[2])))
    v480=O(v[9],A(v[8],v[7],v[6],v[5]))
    h01=A(h[0],h[1])
    hs=A(A(h[7],I(h[6]),h[5]),O(h[4],h[3],h[2],h01),
         N(h[4],h[3],O(h[2],h01)))
    vs=A(A(v[8],v[7],v[6],v[5]),A(v[3],v[1],I(v[2])),R(v[9],v[4]))
    return gates,[h198,h4,N(h198,v524),v4,A(v4,vupper),hs,vs,R(h159,v480)]

def evaluate(gates,outputs,address):
    vals=[bool(address&(1<<i)) for i in range(18)]
    for op,args in gates:
        bits=[vals[i] for i in args]
        vals.append({"AND":all(bits),"OR":any(bits),"NAND":not all(bits),
                     "NOR":not any(bits),"NOT":not bits[0]}[op])
    return sum(int(vals[i])<<j for j,i in enumerate(outputs))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("rom",type=Path)
    a=p.parse_args()
    rom=a.rom.read_bytes()
    require(len(rom)==262144,"ROM size")
    gates,outputs=network()
    for addr,w in enumerate(rom):
        require(evaluate(gates,outputs,addr)==w,f"mismatch at {addr:05x}")
    counts=Counter((op,len(args)) for op,args in gates)
    # Illustrative single-function 74xx-style packing; 2/3/4 input
    # gates: 4/3/2 per package, inverter: 6. Not a qualified BOM.
    capacity={1:6,2:4,3:3,4:2}
    packages=sum(ceil(n/capacity[k[1]]) for k,n in counts.items())
    depth=[0]*18
    for _,args in gates:
        depth.append(1+max(depth[i] for i in args))
    require(len(gates)==29 and packages==14,"unexpected illustrative network")
    require(max(depth[i] for i in outputs)==5,"depth")
    for bit in range(8):
        wrong=list(outputs)
        wrong[bit]=outputs[(bit+1)%8]
        require(any(evaluate(gates,wrong,i)!=w for i,w in enumerate(rom)),
                f"undetected wrong output {bit}")
    print("GATES",sorted(counts.items()),"packages",packages,"total IC",67-1+packages)
    print("DEPTH",[depth[i] for i in outputs],"no reuse or timing credit")
    print("PASS raster67 factored VGA logic equivalence; exploratory only")

if __name__=="__main__": main()
