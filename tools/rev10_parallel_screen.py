"""Isolated pipeline/VRAM architecture screen; no circuit or firmware promotion."""
from itertools import product
from pathlib import Path
from sys import argv
from xml.etree import ElementTree as ET

MARKER = 'PASS parallel architecture screen real diagnostic trace and SRAM pin audit; hardware unchanged'


def inspect(path):
    root = ET.parse(path).getroot()
    parts = {c.get('ref'): c.findtext('value') for c in root.findall('./components/comp')}
    pins = {(a.get('ref'), a.get('pinfunction')): n.get('name') for n in root.findall('./nets/net') for a in n.findall('node')}
    assert sum(r.startswith('U') for r in parts) == 63
    assert parts['U40'] == 'AS7C256C-15PCN'
    assert parts['U32'] == parts['U33'] == parts['U34'] == parts['U42'] == 'SN74HC574N'
    assert all(parts[r] == 'SST39SF020A-55-4I-NHE' for r in ('U14','U15','U20','U21','U212'))
    for r in ('U20','U21'):
        assert pins[r,'A16'] == pins[r,'A17'] == 'GND'
        assert all(pins[r,f'A{i}'] == (f'ACC{i}' if i < 8 else f'OPB{i-8}') for i in range(16))
    for i in range(15):
        assert pins['U40',f'A{i}'] == (f'MAR_L{i}' if i < 8 else f'MAR_H{i-8}')
    for i in range(8):
        assert pins['U40',f'DQ{i}'] == pins['U42',f'Q{i}'] == f'DQ{i}'
        assert pins['U32',f'Q{i}'] == f'OUT{i}'
    assert pins['U40','WE#'] == 'RAM_WE_N' and pins['U40','OE#'] == 'RAM_OE_N'
    assert pins['U42','OE#'] == 'STORE_OE_N'
    assert pins['U34','OE#'] == pins['U33','OE#'] == 'GND'
    assert pins['U34','Q0'] == pins['U12','A'] == 'MAR_H0'
    assert pins['U34','Q7'] == pins['U13','D'] == 'MAR_H7'
    print('Actual U40: 15 CPU address lines, eight shared DQ lines, one port; MAR_H also feeds PC jump')


def bank():
    # Proposed capacity only: 17 address bits hold both functions.
    add = bytes((a+b)&255 for b,a in product(range(256),repeat=2))
    nand = bytes(~(a&b)&255 for b,a in product(range(256),repeat=2))
    data = add+nand+b'\xff'*131072
    assert len(data) == 262144
    for sel,b,a in product(range(2),range(256),range(256)):
        expected = ((a+b)&255) if sel == 0 else (~(a&b)&255)
        assert data[(sel<<16)|(b<<8)|a] == expected
    assert data[0] != data[65536]
    print('131072 formula-derived ALU entries fit one Flash55; old unpipelined OP5 path grows by 26 ns')


def trace(op,imm,count,overlap,flush=True):
    # Diagnostic application ONLY. It contains OUT immediate, OPB immediate,
    # and unconditional jump; no general CPU/reset/interrupt model.
    entry=0x830c; fetch=entry; ir=None; retired=[]; cycles=0
    while len(retired)<count:
        cycles+=1
        assert cycles<=count*2+2
        nxt=(fetch,op[fetch],imm[fetch]); fetch=(fetch+1)&65535
        if overlap: current,ir=ir,nxt
        else: current=nxt
        if current is None: continue
        pc,o,v=current
        assert o in (0,8,24), (pc,o)
        retired.append(current)
        if o==24:
            fetch=0x8300|v
            if overlap and flush: ir=None
    return retired,cycles


def pipeline(op,imm):
    assert len(op)==len(imm)==131072
    baseline,t0=trace(op,imm,3*127,False)
    proposed,t1=trace(op,imm,3*127,True)
    assert baseline==proposed and (t0,t1)==(381,384)
    assert trace(op,imm,127,False)[0][-1]==(0x838a,24,12)
    # Without invalidation the wrong-path instruction retires (or fails opcode check).
    try: bad=trace(op,imm,3*127,True,False)[0]
    except AssertionError: pass
    else: assert bad!=baseline
    print('381 actual diagnostic instructions match; 384 cycles with initial fill and two taken-jump bubbles; existing raster requires retiming')
    # A conventional pipeline would need two octal registers and validity/flush logic.
    # Count arithmetic only: no claim these can be wired with existing control.
    assert 63-3+2==62 and 63-3+4+1==65 and 63-3+2+4+1==67
    print('Illustrative package budget: banked ALU -3, pipeline +2 (62 before control); 4 address muxes +1 pixel latch (65 without pipeline, 67 with both, before arbitration/control)')


def arbitration():
    # Conditional necessary lower bounds, NOT a physical memory schedule.
    # 29 ns address select (HCT157 room25), 15 ns SRAM access,
    # 34 ns CPU data mux, 20 ns destination setup, 15 ns pixel setup
    # (HCT273 wide profile). 8 ns hypothetical skew/routing allowance.
    # CPU bound omits U51 propagation and all write/control constraints.
    cpu=29+15+34+20+8; video=29+15+15+8
    assert (cpu,video)==(106,67)
    for freq,guard in product((4,5,6.25),(10,20,25)):
        period=1000/freq
        slack=period-cpu-video-2*guard
        print(f'{freq:g} MHz with two {guard} ns hypothetical guards: remaining {slack:+g} ns BEFORE U51, write and arbitration')
    assert 250-cpu-video-50==27 and 160-cpu-video-20==-33
    # Ideal owner contract: exactly one owner, write only for CPU, no overlap.
    def valid(cpu,video,we): return not(cpu and video) and (not we or cpu)
    assert sum(valid(*bits) for bits in product(range(2),repeat=3))==4
    assert not valid(1,1,0) and not valid(0,1,1)
    print('Physical break-before-make, CPU read/write, write retention and pixel hold remain OPEN')


def main(netlist,op,imm):
    inspect(netlist); bank(); pipeline(op.read_bytes(),imm.read_bytes()); arbitration(); print(MARKER)


if __name__ == '__main__': main(*(Path(s) for s in argv[1:]))
