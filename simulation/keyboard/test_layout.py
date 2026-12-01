"""ISA-1 keyboard reference behavior; not CPU firmware."""
import unittest

# Physical row order across four adjacent 4x4 modules.
ROWS = (
    ("1","2","3","4","5","6","7","8","9","0","-","=","ESC","TAB","CAPS","DEL"),
    ("Q","W","E","R","T","Y","U","I","O","P","[","]","SHIFT","CTRL","ALT","FN"),
    ("A","S","D","F","G","H","J","K","L",";","'","/","HOME","UP","END","BKSP"),
    ("Z","X","C","V","B","N","M",",","SPACE",".","?","\\","LEFT","DOWN","RIGHT","ENTER"),
)
KEYS = sum(ROWS, ())
# Explicit US-style symbol mapping; dedicated question mark stays unchanged.
SHIFTED = dict(zip("1234567890-=[];'/,.\\?", "!@#$%^&*()_+{}:\"?<>|?"))
MODS = {"SHIFT","CTRL","ALT","FN"}

class Keyboard:
    def __init__(self):
        self.caps=False
        self.mods=set()
        self.stable=None
        self.candidate=None
        self.count=0
    def scan(self, observed):
        # Conservative single-key policy: suppress all multi-key frames.
        observed=frozenset(observed)
        if observed!=self.candidate:
            self.candidate=observed
            self.count=1
        else:
            self.count+=1
        if self.count!=5 or observed==self.stable:
            return None
        self.stable=observed
        if len(observed)!=1:
            return None
        if getattr(self,"blocked",False):
            return None
        return self.key(KEYS[next(iter(observed))])
    def key(self,k):
        if k=="CAPS":
            self.caps=not self.caps
            return None
        if k in MODS:
            self.mods.symmetric_difference_update({k})
            return None
        if k=="ESC":
            self.mods.clear()
            return ("ESC",())
        mods=self.mods.copy()
        self.mods.clear()
        if "FN" in mods and k in "1234567890" and len(k)==1:
            k="F"+str(10 if k=="0" else int(k))
            mods.remove("FN")
        elif len(k)==1 and k.isalpha():
            k=k.upper() if self.caps ^ ("SHIFT" in mods) else k.lower()
            mods.discard("SHIFT")
        elif k in SHIFTED and "SHIFT" in mods:
            k=SHIFTED[k]
            mods.remove("SHIFT")
        elif k=="SPACE":
            k=" "
        return (k,tuple(sorted(mods)))
    def frame(self, observed):
        # Once overlap occurs, require a debounced full release before rearming.
        if len(observed)>1:
            self.blocked=True
        result=self.scan(observed)
        if not observed and self.count>=5:
            self.blocked=False
        return result

class Tests(unittest.TestCase):
    def test_layout(self):
        self.assertEqual(len(set(KEYS)),64)
        self.assertEqual("".join(ROWS[1][:10]),"QWERTYUIOP")
        self.assertEqual("".join(ROWS[2][:9]),"ASDFGHJKL")
        self.assertEqual("".join(ROWS[3][:7]),"ZXCVBNM")
        self.assertEqual(set(sum((r[12:] for r in ROWS),())),MODS|{"ESC","TAB","CAPS","DEL","HOME","UP","END","BKSP","LEFT","DOWN","RIGHT","ENTER"})
    def test_all_keys(self):
        for i,k in enumerate(KEYS):
            kb=Keyboard()
            events=[kb.frame({i}) for _ in range(10)]
            self.assertEqual(sum(e is not None for e in events),0 if k in MODS|{"CAPS"} else 1)
    def test_modifiers(self):
        kb=Keyboard()
        self.assertEqual(kb.key("A"),("a",()))
        kb.key("SHIFT")
        self.assertEqual(kb.key("A"),("A",()))
        self.assertEqual(kb.key("A"),("a",()))
        kb.key("CAPS")
        self.assertEqual(kb.key("B"),("B",()))
        kb.key("SHIFT")
        self.assertEqual(kb.key("B"),("b",()))
        kb.key("SHIFT")
        self.assertEqual(kb.key("1"),("!",()))
        kb.key("CTRL")
        self.assertEqual(kb.key("C"),("C",("CTRL",)))
        kb.key("ALT")
        self.assertEqual(kb.key("ENTER"),("ENTER",("ALT",)))
        kb.key("FN")
        self.assertEqual(kb.key("0"),("F10",()))
        kb.key("SHIFT")
        kb.key("ESC")
        kb.key("CAPS")
        self.assertEqual(kb.key("A"),("a",()))
    def test_overlap_and_bounce(self):
        kb=Keyboard()
        for frame in [{16},set(),{16},set(),{16,17}]+[{16,17}]*6+[{16}]*8:
            self.assertIsNone(kb.frame(frame))
        for _ in range(5): self.assertIsNone(kb.frame(set()))
        self.assertEqual([kb.frame({16}) for _ in range(5)][-1],("q",()))
    def test_shift_symbols(self):
        for k,v in {"1":"!","2":"@","0":")","-":"_","=":"+","[":"{","]":"}",";":":","'":'"',"/":"?",",":"<",".":">","\\":"|"}.items():
            kb=Keyboard()
            kb.key("SHIFT")
            self.assertEqual(kb.key(k),(v,()))

if __name__=="__main__":
    unittest.main(verbosity=2)
