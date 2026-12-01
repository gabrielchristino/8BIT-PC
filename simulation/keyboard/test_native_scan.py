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

if __name__=="__main__":
    unittest.main(verbosity=2)
