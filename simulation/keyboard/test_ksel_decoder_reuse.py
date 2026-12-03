"""Screen U4 Y5 reuse without weakening tagged KSEL safety.

Candidate only: physically encode KSEL as 0x16 and tag STORE with OP6.
This is intentionally NOT a replacement for the existing hardware contract.
"""
import unittest
from build_roms import ACTIVE_BANK_SIZE, ROM_SIZE, build_program
from gen_timed_debounce_vga import build_images
from ksel_rom import KSEL, encode_tagged_rom, ROW_MASKS

def write_req(op):
    return (op & 0x1c)==0x14 and (op&3)!=2

def pc_load_n(op, acc7):
    return not ((op>>2&7)==6 or ((op>>2&7)==7 and acc7))

def capture(op, phase, block, run, candidate=False):
    enabled=phase and not block and run
    dst=(op>>2)&7
    legacy=dst if enabled and not op&0x40 and dst<5 else None
    ksel=enabled and ((not op&0x40 and dst==5) if candidate else op>>6==1)
    return legacy,bool(ksel)

def encode(op):
    if op==0x60:
        return 0x16
    if write_req(op):
        return op|0x40
    if (op>>2&7)==5:
        # Other reserved destination-five encodings are not valid KSEL.
        return op|0x40
    return op

class ReuseDecoder(unittest.TestCase):
    def test_real_images(self):
        _,(plain,imm),_=build_images(events=True)
        tagged=encode_tagged_rom(plain,imm)
        count=0
        for i,op in enumerate(tagged[:ACTIVE_BANK_SIZE]):
            new=encode(op)
            if op==0x60:
                self.assertIn(imm[i],ROW_MASKS)
                count+=1
            self.assertEqual(write_req(op),write_req(new))
            for acc in (0,1):
                self.assertEqual(pc_load_n(op,acc),pc_load_n(new,acc))
            self.assertEqual(capture(op,1,0,1),capture(new,1,0,1,True))
            if op!=0x60:
                self.assertEqual(op&63,new&63)
        self.assertEqual(count,72)
        self.assertEqual(tagged[ACTIVE_BANK_SIZE:],b"\xff"*ACTIVE_BANK_SIZE)
        print("PASS valid VGA image: 65536 words, 72 KSEL, STORE/JCC/legacy capture equivalent")

    def test_raw_opcode_counterexamples(self):
        mismatch=[]
        for op in range(256):
            for phase in (0,1):
                for block in (0,1):
                    for run in (0,1):
                        old=capture(op,phase,block,run)
                        new=capture(op,phase,block,run,True)
                        if old!=new:
                            mismatch.append((op,phase,block,run))
                        if not phase or block or not run:
                            self.assertEqual(old,new)
        self.assertEqual(len(mismatch),72)
        self.assertIn((0x14,1,0,1),mismatch)
        self.assertIn((0x16,1,0,1),mismatch)
        self.assertEqual(capture(0xff,1,0,1,True),(None,False))
        self.assertTrue(write_req(0x14))
        self.assertFalse(write_req(0x16))
        print("PASS negative: 72 raw opcode capture mismatches; untagged STORE can trigger KSEL")

    def test_qualifier_timing(self):
        # Reference actual KSEL phase path reaches 119ns, deadline 123.5ns.
        # Additional gates must fit 4.5ns; WRITE_REQ arrives by 122.1ns.
        self.assertAlmostEqual(128-3.5-1-119,4.5)
        self.assertAlmostEqual(128-3.5-1-122.1,1.4)
        self.assertLess(4.5-9.5,0)
        self.assertLess(1.4-9.5,0)
        print("PASS negative: adding a 9.5ns qualifier fails both conditional budgets")

if __name__=="__main__":
    unittest.main(verbosity=2)
