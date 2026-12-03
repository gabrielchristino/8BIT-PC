"""Screen a shared keyboard/video input without an additional package.

Exploratory only: MAR_H7 mode changes IN7 semantics and is not selected.
No physical timing, pin allocation, or boot synchronization approval.
"""
import unittest

FRAME=199*525
VS_BEGIN=490*199
VS_END=492*199

def nand(a,b):
    return 1-(a&b)

def mux_input7(raw,vs_n,mode):
    # One inverter and three NAND2 sections, no new package assumed.
    return nand(nand(raw,1-mode),nand(vs_n,mode))

def input_byte(keys,vs_n,mode):
    return (keys&127)|(mux_input7(keys>>7,vs_n,mode)<<7)

def next_sample(edge,period,origin):
    return edge+(origin-edge)%period

class SyncInput(unittest.TestCase):
    def test_mux_exhaustive(self):
        for keys in range(256):
            for mask in range(256):
                # KSEL never changes meaning; mode is not encoded in a row mask.
                for vs in (0,1):
                    self.assertEqual(input_byte(keys,vs,0),keys)
                    self.assertEqual(input_byte(keys,vs,1),(keys&127)|(vs<<7))
        print("PASS 262144 input-mode comparisons, all key bytes and row masks")
        # An unconditional OR would mask a real key bit and must fail.
        self.assertNotEqual(0x00|0x80,input_byte(0,1,0))
    def test_polling_ambiguity(self):
        # LOAD ACC,IN then conditional jump takes two instructions.
        # Fixed capture latency is irrelevant to the two possible sample residues.
        delays={next_sample(VS_BEGIN,2,origin)-VS_BEGIN for origin in range(FRAME)}
        self.assertEqual(delays,{0,1})
        self.assertEqual(VS_END-VS_BEGIN,398)
        widths={next_sample(VS_END,2,origin)-next_sample(VS_BEGIN,2,origin)
                for origin in range(2)}
        self.assertEqual(widths,{398})
        print("BLOCKER: single VSYNC edge and even pulse width cannot distinguish both polling phases")
        # Odd frame cadence alternates the observed interval if the poll phase
        # is retained. This is a mathematical possibility, NOT a native routine.
        observed=[next_sample(VS_BEGIN+i*FRAME,2,0) for i in range(3)]
        intervals=[b-a for a,b in zip(observed,observed[1:])]
        self.assertEqual(set(intervals),{FRAME-1,FRAME+1})
        print("Two consecutive VSYNC intervals:",intervals,"cycles")
    def test_exact_phase_reference_requirement(self):
        # Candidate additional parity signal from the raster's actual H0.
        # On the first two VSYNC-low positions H=57 or 58.
        offsets={((57+d)&1):d for d in (0,1)}
        self.assertEqual(offsets,{1:0,0:1})
        # Sampled H0 must represent the same raster tick as VSYNC, not
        # a raw counter that is already one tick ahead.
        self.assertNotEqual((57+1)&1,57&1)
        print("OPTION: coherent registered H0 resolves 0/1-cycle ambiguity; additional routing/logic cost not yet qualified")
# Single-pulse phase recovery candidate. No new parity signal required.
# This is an instruction-level screen, not RTL or electrical qualification.
def sync_level(t, fall, width=VS_END-VS_BEGIN):
    return int((t-fall) % FRAME >= width)

def first_level(t, stride, level, fall, width):
    if sync_level(t, fall, width) == level:
        return t
    phase=(t-fall)%FRAME
    edge=t+(width-phase if level else FRAME-phase)
    return t+((edge-t+stride-1)//stride)*stride

def recovery_oracle(initial, latency=0, width=398, probe=397):
    fall=(VS_BEGIN-initial+latency)%FRAME
    # Enter first loop only after mode warm-up. Qualify low, then high,
    # then a fresh falling edge, so boot inside a pulse is safe.
    low=first_level(6,2,0,fall,width)
    high=first_level(low+3,3,1,fall,width)
    low=first_level(high+3,2,0,fall,width)
    edge=low-(low-fall)%FRAME
    sample=sync_level(low+probe,fall,width)
    return low+probe+4+(not sample),edge,low-edge

def build_sync_program(probe=397, skip_padding=True):
    # PC target is MAR_H:IMM, NOT MAR_H:MAR_L (cpu_core_ksel_candidate.v).
    # Physical candidate mode is MAR_H7, so polling runs in the upper bank.
    p={0:(0x10,0x80),5:(0x18,0x00)}
    p.update({i:(0x00,0) for i in range(1,5)})
    p.update({0x8000:(0x07,0),0x8001:(0x1c,0),
              0x8002:(0x00,0xff),0x8003:(0x07,0),
              0x8004:(0x25,0),0x8005:(0x1c,3),
              0x8006:(0x07,0),0x8007:(0x1c,6)})
    q=0x8006+probe
    assert 0x8100<=q<0x81fc
    p.update({i:(0x00,0) for i in range(0x8008,q-1)})
    p[q-1]=(0x10,0x81)
    p[q]=(0x07,0)
    p[q+1]=(0x1c,(q+3 if skip_padding else q+2)&255)
    p[q+2]=(0x00,0)
    p[q+3]=(0x10,0x01)
    p[q+4]=(0x18,0)
    return p

def execute_sync_program(p, initial, latency=0, width=398):
    # One instruction per CPU cycle, fixed input observation latency.
    # Use changing lower IN bits to ensure branch depends only on IN7.
    pc=mh=acc=opb=0
    fall=(VS_BEGIN-initial+latency)%FRAME
    fresh=None
    for t in range(2*FRAME+1000):
        if pc==0x0100:
            assert mh==1 and fresh is not None
            return t,fresh
        op,imm=p[pc]
        nxt=(pc+1)&0xffff
        if op==0x10:
            mh=imm
        elif op==0x00:
            opb=imm
        elif op==0x07:
            assert mh&128
            acc=(t&127)|(sync_level(t,fall,width)<<7)
            if pc==0x8006 and not acc&128:
                fresh=t
        elif op==0x25:
            acc=~(acc&opb)&255
        elif op==0x18 or (op==0x1c and acc&128):
            nxt=(mh<<8)|imm
        elif op!=0x1c:
            raise AssertionError(f"unexpected opcode {op:02x}")
        pc=nxt
    raise AssertionError("sync acquisition timeout")

class SinglePulseRecovery(unittest.TestCase):
    def test_all_boot_phases(self):
        maximum=0
        offsets=set()
        for latency in range(3):
            for initial in range(FRAME):
                marker,edge,offset=recovery_oracle(initial,latency)
                self.assertEqual(marker-edge,402)
                self.assertEqual((initial+marker-latency-VS_BEGIN)%FRAME,402)
                offsets.add(offset)
                maximum=max(maximum,marker)
        self.assertEqual(offsets,{0,1})
        self.assertLess(maximum,2*FRAME+1000)
        print(f"PASS {3*FRAME} boot phase/latency combinations, marker edge+402, worst boot {maximum} cycles")

    def test_native_opcode_paths(self):
        p=build_sync_program()
        starts={0,1,FRAME-1}
        for boundary in (VS_BEGIN,VS_END):
            starts.update((boundary+d)%FRAME for d in (-7,-1,0,1,7))
        for latency in (0,2):
            for initial in sorted(starts):
                marker,edge,offset=recovery_oracle(initial,latency)
                self.assertEqual(execute_sync_program(p,initial,latency),(marker,edge+offset))
        print(f"PASS {2*len(starts)} native instruction-model boots, return to lower bank and keyboard mode")

    def test_negative_controls(self):
        for probe in (396,398):
            deltas={m-e for initial in (0,1) for m,e,_ in (recovery_oracle(initial,probe=probe),)}
            self.assertNotEqual(deltas,{402})
        for width in (397,399):
            deltas={m-e for initial in range(FRAME) for m,e,_ in (recovery_oracle(initial,width=width),)}
            self.assertNotEqual(deltas,{402})
        p=build_sync_program(skip_padding=False)
        results=[]
        for initial in (0,1):
            _,edge,_=recovery_oracle(initial)
            marker,_=execute_sync_program(p,initial)
            results.append(marker-edge)
        self.assertEqual(set(results),{402,403})
        print("PASS negatives: even probe, changed pulse width, missing branch equalization")

if __name__=="__main__":
    unittest.main(verbosity=2)
