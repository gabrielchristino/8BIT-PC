"""Candidate logic ALUs, actual six-mux netlist contract, no ISA promotion.
Select extension E is ABSTRACT: OP6/7 already control destination/KSEL.
Each HCT153 lane selects F and G from four shared truth-table rails.
Two cascaded 4-bit adders implement F+G+C0; all results modulo 256.
"""
from itertools import product
from pathlib import Path
from sys import argv
from xml.etree import ElementTree as ET

MARKER = 'PASS logic ALU three candidates exhaustive vectors four negatives; hardware unchanged'


def inspect(path):
    root = ET.parse(path).getroot()
    parts = {c.get('ref'):c.findtext('value') for c in root.findall('./components/comp')}
    nets = {n.get('name'):{(a.get('ref'),a.get('pin'),a.get('pintype')) for a in n.findall('node')} for n in root.findall('./nets/net')}
    assert sum(r.startswith('U') for r in parts)==63
    assert all(parts[r]=='SST39SF020A-55-4I-NHE' for r in ('U20','U21'))
    assert all(parts[r]=='CD74HCT157E' for r in ('U22','U23'))
    assert all(parts[r]=='CD74HCT153E' for r in ('U24','U25','U26','U27'))
    assert nets['OP5']=={('U14','19','output'),('U22','1','input'),('U23','1','input')}
    assert nets['OP6']=={('U14','20','output'),('U4','5','input'),('U107','1','input')}
    assert nets['OP7']=={('U14','21','output'),('U107','2','input')}
    for i in range(8):
        for name,r in (('ADD','U20'),('NAND','U21')):
            assert {a for a,p,t in nets[f'{name}{i}'] if t=='output'}=={r}
            assert {a for a,p,t in nets[f'{name}{i}'] if t=='input'}=={f'U{22+i//4}'}
        assert {a for a,p,t in nets[f'ALU_SEL{i}'] if t=='input'}=={f'U{24+i//2}'}
    print('Actual 63 CI topology; OP6/OP7 are occupied, no spare instruction bit assumed')


def add283(a,b,carry=0,broken=False):
    low=(a&15)+(b&15)+carry
    high=(a>>4)+(b>>4)+(0 if broken else low>>4)
    return ((high&15)<<4)|(low&15)


def direct(a,b,s,e=0,three=False,mutant=None):
    # Two 283, two HC00; two HC86 for optional XOR. Existing 157
    # select ADD/NAND (two op). Four 153 select four ALU sources
    # for three op; fourth code deliberately invalid (not mapped in ISA).
    if e:
        assert three and not s
        return a^b
    if s: return ~(a&b)&255 if mutant!='nand' else a&b
    return add283(a,b,broken=mutant=='carry')


def configurable(a,b,s,e,mutant=None):
    # Select per lane A+2B. Codes E:S 00 ADD, 01 NAND, 10 SUB, 11 XOR.
    # Shared control: NOT E, NOT S (2 HC04 gates); ADD, SUB, NAND
    # (3 HC08 gates). All other rails are fixed or S/NOT S.
    add=int(not e and not s); sub=int(e and not s); nand=int(not e and s)
    f=(nand,1,s,1-s); g=(sub,sub,add,add)
    if mutant=='rail': f=(nand,0,s,1-s)
    x=y=0
    for i in range(8):
        k=((a>>i)&1)|(((b>>i)&1)<<1)
        x|=f[k]<<i; y|=g[k]<<i
    return add283(x,y,0 if mutant=='borrow' else sub)


def expected(a,b,s,e):
    return ((a+b)&255,~(a&b)&255,(a-b)&255,a^b)[2*e+s]


def test():
    n=[0,0,0]
    for a,b in product(range(256),repeat=2):
        for s in (0,1):
            assert direct(a,b,s)==expected(a,b,s,0); n[0]+=1
            assert direct(a,b,s,three=True)==expected(a,b,s,0); n[1]+=1
        assert direct(a,b,0,1,True)==a^b; n[1]+=1
        for e,s in product(range(2),repeat=2):
            assert configurable(a,b,s,e)==expected(a,b,s,e); n[2]+=1
    assert n==[131072,196608,262144]
    assert direct(15,1,0,mutant='carry')!=16
    assert direct(0,0,1,mutant='nand')!=255
    assert configurable(1,0,0,0,'rail')!=1
    assert configurable(5,3,0,1,'borrow')!=2
    print('Functional vectors by candidate:',n,'total',sum(n),'four mutants rejected')
    # All counts include existing four source HCT153. No ISA decode,
    # control buffer, validity, SRAM or VGA extras counted for expansion.
    counts={'dual flash':2+2+4,'two op direct':2+2+2+4,
            'three op direct':2+2+2+4+4,'four op configurable':8+2+1+1+4}
    assert counts=={'dual flash':8,'two op direct':10,'three op direct':14,'four op configurable':16}
    for name,count in counts.items():
        print(name,'ALU+source packages',count,'whole computer subtotal',63-8+count)
    print('E:S=00 ADD,01 NAND,10 SUB,11 XOR; E needs real decode and instruction compatibility')
    print('Timing, rail fanout, carry, setup/hold, power and procurement remain OPEN')


if __name__=='__main__':
    inspect(Path(argv[1])); test(); print(MARKER)
