"""Instruction-level scan screening; no video scheduling or gate timing."""
import unittest
from test_interface import read_matrix
# Actual Rev9 encoding: source 0 IMM, 1 ALU, 2 RAM, 3 IN.
# Destination 0 OPB, 1 ACC, 2 OUT, 3 MAR_L, 4 MAR_H, 5 STORE.
def program():
    p=[(16,0)] # MAR_H = 0
    for k in range(64):
        p.extend([(12,k),(7,0),(12,128+k),(21,0)]) # corrected below: store via ALU
    # ADD with OPB=0 copies ACC into scratch SRAM.
    p.insert(0,(0,0))
    return p

def execute(p,pressed,ram):
    acc=opb=ml=mh=0
    for op,imm in p:
        src=op&3
        data=(imm,(acc+opb)&255,ram.get((mh<<8)|ml,0),read_matrix(pressed,ml))[src]
        dst=(op>>2)&7
        if dst==0: opb=data
        elif dst==1: acc=data
        elif dst==3: ml=data
        elif dst==4: mh=data
        elif dst==5 and src!=2: ram[(mh<<8)|ml]=data
        else: raise AssertionError(op)
    return ml,mh

class Native(unittest.TestCase):
    def test_scan(self):
        p=program()
        self.assertEqual(len(p),258)
        for pressed in [set(),*({k} for k in range(64)),{0,4,16}]:
            ram={a:0xA5 for a in range(256)}
            execute(p,pressed,ram)
            self.assertEqual({k for k in range(64) if ram[128+k]==0}, {k for k in range(64) if read_matrix(pressed,k)==0})
            self.assertTrue(all(ram[a]==0xA5 for a in range(256) if not 128<=a<192))
        print("SCAN instructions=258; scratch=64 bytes; ideal time at 6.25MHz=41.28us")
    def test_budget(self):
        # Add explicit settling slots using OPB=0 (no MAR/OUT changes).
        for slots in (0,8,32,64,128):
            cycles=258+64*slots
            print("settling_slots",slots,"cycles",cycles,"fraction_of_2ms",cycles/12500)
        self.assertLess(258+64*128,12500)

def optimized_program(slots=0):
    p=[(0,0),(16,0)]
    for k in range(64):
        p.append((12,128+k))
        p.extend([(0,0)]*slots)
        p.extend([(7,0),(21,0)])
    return p

class Optimized(unittest.TestCase):
    def test_alias_scan(self):
        for pressed in [set(),*({k} for k in range(64)),*map(set,__import__("itertools").combinations(range(64),2)),{0,4,16},set(range(64))]:
            original={a:0xA5 for a in range(256)}
            candidate=original.copy()
            execute(program(),pressed,original)
            execute(optimized_program(),pressed,candidate)
            self.assertEqual(original,candidate)
        self.assertEqual(len(optimized_program()),194)
        self.assertEqual(sum(op==12 for op,_ in optimized_program()),64)
    def test_wait_budget(self):
        import math
        # Conservative extra wait slots, plus two cycles for hypothetical
        # synchronizer latency. No video or actual gate timing qualification.
        for pull,recovery in ((10000,49.83),(15000,77.13),(22000,118.42)):
            slots=math.ceil(recovery/.16)+2
            cycles=len(optimized_program(slots))
            for rate in (125,250,500):
                fraction=cycles*rate/6250000
                print(f"R={pull} rate={rate} slots={slots} cycles={cycles} CPU={fraction:.4f}")
        self.assertGreater(len(optimized_program(math.ceil(77.13/.16)+2))*250,6250000)
        self.assertLess(len(optimized_program(math.ceil(77.13/.16)+2))*125,6250000)


# Standalone row kernel, using the candidate core's actual opcode encoding.
# Addresses are provisional test scratch, not an allocated system memory map.
RAW,STABLE=0x90,0x91
PLANES=list(range(0x92,0x98))
EVENT,DIFF,CARRY,OLD,NEXT,HIT,INV=range(0x98,0x9f)
T0,T1,T2=0x9f,0xa0,0xa1

def debounce_row_program():
    code=[(16,0)]
    def nand(a,b,d):
        code.extend([(12,a),(6,0),(12,b),(2,0),(12,d),(0x35,0)])
    def invert(a,d):
        nand(a,a,d)
    def both(a,b,d):
        nand(a,b,T0)
        invert(T0,d)
    def xor(a,b,d):
        nand(a,b,T0)
        nand(a,T0,T1)
        nand(b,T0,T2)
        nand(T1,T2,d)
    def copy(a,d):
        code.extend([(12,a),(6,0),(0,0),(12,d),(21,0)])
    xor(RAW,STABLE,DIFF)
    copy(DIFF,CARRY)
    for plane in PLANES:
        both(plane,DIFF,OLD)
        both(OLD,CARRY,NEXT)
        xor(OLD,CARRY,plane)
        copy(NEXT,CARRY)
    copy(DIFF,HIT)
    for i,plane in enumerate(PLANES):
        if 54&(1<<i):
            both(HIT,plane,HIT)
        else:
            invert(plane,INV)
            both(HIT,INV,HIT)
    copy(HIT,EVENT)
    xor(STABLE,HIT,STABLE)
    invert(HIT,INV)
    for plane in PLANES:
        both(plane,INV,plane)
    assert all(op in (0,2,6,12,16,21,0x35) for op,_ in code)
    return code

def execute_debounce_kernel(code,ram):
    # Separate instruction-level emulator of the actual candidate datapath.
    # No PC branches, KSEL or OUT instructions are needed in this kernel.
    acc=opb=ml=mh=0
    writes=[]
    for op,imm in code:
        src=op&3
        dst=(op>>2)&7
        addr=((mh&127)<<8)|ml
        if src==0:
            data=imm
        elif src==1:
            data=(~(acc&opb) if op&32 else acc+opb)&255
        elif src==2:
            data=ram[addr]
        else:
            raise AssertionError("unexpected IN")
        if dst==0:
            assert op!=0x20
            opb=data
        elif dst==1: acc=data
        elif dst==3: ml=data
        elif dst==4: mh=data
        elif dst==5:
            assert src!=2
            ram[addr]=data
            writes.append(addr)
        else:
            raise AssertionError(op)
    return writes

class NativeDebounce(unittest.TestCase):
    def test_native_row_equivalence(self):
        import random
        from test_mechanical_candidate import BitplaneDebounce
        rng=random.Random(0x15a1)
        code=debounce_row_program()
        ref=BitplaneDebounce()
        ram=bytearray([0xa5])*32768
        ram[STABLE]=0
        for a in PLANES:
            ram[a]=0
        raw=0
        for frame in range(450):
            if frame%110==0:
                raw=255 if frame%220==0 else 0
            elif frame%17==0:
                raw^=1<<rng.randrange(8)
            ram[RAW]=raw
            events=ref.frame(raw,frame*600)
            writes=execute_debounce_kernel(code,ram)
            self.assertEqual(ram[STABLE],ref.stable[0])
            self.assertEqual([ram[a] for a in PLANES],ref.planes[0])
            self.assertEqual(ram[EVENT],sum(1<<k for k,_ in events))
            self.assertTrue(all(STABLE<=a<=T2 for a in writes))
        self.assertTrue(all(v==0xa5 for a,v in enumerate(ram)
                            if not RAW<=a<=T2))
        print("PASS 450 native row kernel frames, reference equivalence, SRAM guard")

    def test_native_row_budget(self):
        code=debounce_row_program()
        cycles=len(code)
        full=8*cycles
        print(f"native row instructions={cycles} full_8row_instructions={full} "
              f"fraction_of_600_cycles={full/600:.6f} "
              f"row_workspace_bytes={T2-RAW+1}")
        # Explicitly reject the assumption that a full update fits every
        # 600-cycle scan. No weakening of debounce time or VGA schedule.
        self.assertGreater(full+43,600)
        self.assertTrue(all(op not in (8,9,10,11,0x20,0x16) for op,_ in code))
        # Negative: flip one opcode from NAND to ADD, reference must differ.
        # Zero raw/stable inputs make the final XOR NAND operands 255,255.
        # Observe the actual persisted counter/event state, not scratch.
        ram=bytearray(32768)
        expected=ram[:]
        execute_debounce_kernel(code,expected)
        # The original first-NAND mutation can be masked by later XOR
        # stages even with differing intermediate values. Mutate the
        # final NAND of the first XOR instead: it writes DIFF directly.
        self.assertEqual(code[24],(0x35,0))
        self.assertEqual(code[23],(12,DIFF))
        bad=code[:]
        bad[24]=(21,0)
        execute_debounce_kernel(bad,ram)
        self.assertEqual([expected[a] for a in PLANES],[0]*6)
        self.assertEqual(ram[PLANES[0]],254)
        self.assertNotEqual(tuple(ram[a] for a in [STABLE,*PLANES,EVENT]),
                            tuple(expected[a] for a in [STABLE,*PLANES,EVENT]))
        print("PASS budget rejection and mutated-opcode negative test")



# Alternative fixed-cadence window: 7 observations at 5400 CPU cycles
# (864us) span 32400 cycles = 5.184ms. One row per invocation.
# History is initially invalid; caller must collect seven observations
# after reset or a missing interval before permitting a state update.
HISTORY=list(range(0xb0,0xb7))
HSTABLE=0xb7
ALL1,ALL0,NOTRAW,TMP,NOTSTABLE,KEEP,NEW,HEVENT=range(0xb8,0xc0)

def history_row_program(order):
    """Native straight-line reduction; ring position selected by caller."""
    assert 3<=len(order)<=7 and sorted(order)==HISTORY[:len(order)]
    code=[(16,0)]
    def nand(a,b,d):
        code.extend([(12,a),(6,0),(12,b),(2,0),(12,d),(0x35,0)])
    def inv(a,d):
        nand(a,a,d)
    def both(a,b,d):
        nand(a,b,TMP)
        inv(TMP,d)
    def either(a,b,d):
        inv(a,NOTRAW)
        inv(b,NOTSTABLE)
        nand(NOTRAW,NOTSTABLE,d)
    def copy(a,d):
        code.extend([(12,a),(6,0),(0,0),(12,d),(21,0)])
    copy(order[0],ALL1)
    inv(order[0],ALL0)
    for a in order[1:]:
        both(ALL1,a,ALL1)
        inv(a,NOTRAW)
        both(ALL0,NOTRAW,ALL0)
    # Confirm presses on unanimous ones; releases on unanimous zeros.
    # Stable' = (stable & ~all0) | all1.
    inv(ALL0,NOTRAW)
    both(HSTABLE,NOTRAW,KEEP)
    either(KEEP,ALL1,NEW)
    # XOR old/new using NAND; event bitmap is independent per key.
    nand(HSTABLE,NEW,TMP)
    nand(HSTABLE,TMP,NOTRAW)
    nand(NEW,TMP,NOTSTABLE)
    nand(NOTRAW,NOTSTABLE,HEVENT)
    copy(NEW,HSTABLE)
    return code

class HistoryDebounce(unittest.TestCase):
    def test_history_native(self):
        from test_mechanical_candidate import TimedDebounce
        import random
        rng=random.Random(0x15a1)
        period=5400
        ref=TimedDebounce(dwell=31250,max_gap=period)
        ram=bytearray([0xa5])*32768
        ram[HSTABLE]=0
        for a in HISTORY:
            ram[a]=0
        code=history_row_program(HISTORY)
        raw=0
        count=0
        t=0
        for frame in range(900):
            if frame%80==0:
                raw=255 if frame%160==0 else 0
            elif frame%3==0:
                raw^=1<<rng.randrange(8)
            if frame%97==0:
                t+=2*period
                count=0
            ram[HISTORY[count%7]]=raw
            count+=1
            expected=ref.frame(raw,t)
            if count>=7:
                execute_debounce_kernel(code,ram)
                self.assertEqual(ram[HEVENT],sum(1<<k for k,_ in expected))
            else:
                self.assertEqual(expected,[])
            self.assertEqual(ram[HSTABLE],ref.stable&255)
            t+=period
        self.assertTrue(all(v==0xa5 for a,v in enumerate(ram)
                            if not HISTORY[0]<=a<=HEVENT))
        print("PASS history row native equivalence 900 frames including gaps, SRAM guard")

    def test_history_budget_and_boundary(self):
        code=history_row_program(HISTORY)
        cycles=len(code)
        self.assertLess(cycles,544)
        self.assertLess(8*cycles,5400)
        print(f"history row instructions={cycles} full={8*cycles} "
              f"kernel_fraction={8*cycles/5400:.6f} "
              "period_cycles=5400 dwell_cycles=32400")
        for value in (0,255,0xa5):
            ram=bytearray(32768)
            ram[HSTABLE]=value^255
            for a in HISTORY:
                ram[a]=value
            execute_debounce_kernel(code,ram)
            self.assertEqual(ram[HSTABLE],value)
            self.assertEqual(ram[HEVENT],255)
            # Any single disagreeing observation must block every change.
            for a in HISTORY:
                ram[HSTABLE]=value^255
                ram[a]=value^255
                execute_debounce_kernel(code,ram)
                self.assertEqual(ram[HSTABLE],value^255)
                self.assertEqual(ram[HEVENT],0)
                ram[a]=value
        print("PASS unanimous history and single-disagreement rejection")



class HistoryCadenceTradeoff(unittest.TestCase):
    def test_reduced_cadence(self):
        from test_mechanical_candidate import TimedDebounce
        import random
        # Exact multiples of the existing 600-cycle VGA chunk.
        # Same 32400-cycle observed dwell; fewer observations are a
        # deliberate tradeoff, not equivalent to the 864us input bandwidth.
        for n,period in ((7,5400),(4,10800),(3,16200)):
            self.assertEqual((n-1)*period,32400)
            history=HISTORY[:n]
            code=history_row_program(history)
            ref=TimedDebounce(dwell=31250,max_gap=period)
            rng=random.Random(0x15a1)
            ram=bytearray([0xa5])*32768
            ram[HSTABLE]=0
            raw=count=t=0
            for frame in range(900):
                if frame%80==0:
                    raw=255 if frame%160==0 else 0
                elif frame%3==0:
                    raw^=1<<rng.randrange(8)
                if frame%97==0:
                    t+=2*period
                    count=0
                ram[history[count%n]]=raw
                count+=1
                expected=ref.frame(raw,t)
                if count>=n:
                    execute_debounce_kernel(code,ram)
                    self.assertEqual(ram[HEVENT],sum(1<<k for k,_ in expected))
                else:
                    self.assertEqual(expected,[])
                self.assertEqual(ram[HSTABLE],ref.stable&255)
                t+=period
            allowed=set(history)|set(range(HSTABLE,HEVENT+1))
            self.assertTrue(all(v==0xa5 for a,v in enumerate(ram) if a not in allowed))
            for value in (0,255,0xa5):
                for bad in history:
                    ram[HSTABLE]=value^255
                    for a in history:
                        ram[a]=value
                    ram[bad]=value^255
                    execute_debounce_kernel(code,ram)
                    self.assertEqual(ram[HSTABLE],value^255)
                    self.assertEqual(ram[HEVENT],0)
                    ram[bad]=value
                    execute_debounce_kernel(code,ram)
                    self.assertEqual(ram[HSTABLE],value)
                    self.assertEqual(ram[HEVENT],255)
            cycles=len(code)
            self.assertEqual(cycles,77+30*(n-1))
            # Upper bound from first observed stable sample to confirmation
            # is 5.184ms; arbitrary arrival adds up to one sample interval.
            print(f"history cadence n={n} period={period} row={cycles} "
                  f"kernel_fraction={8*cycles/period:.6f} "
                  f"worst_sample_latency_cycles={n*period} "
                  f"persistent_bytes={8*(n+1)}")
        with self.assertRaises(AssertionError):
            history_row_program(HISTORY[:2])
        with self.assertRaises(AssertionError):
            history_row_program([HISTORY[0]]*3)
        print("PASS cadence tradeoff 2700 frames, gaps, disagreement, SRAM guards")


if __name__=="__main__":
    unittest.main(verbosity=2)
