"""Sequential ISA-1 modifiers and logical key translation."""


SHIFTED = dict(zip("1234567890-=[];'/,.\\?", "!@#$%^&*()_+{}:\"?<>|?"))
MODS = {"SHIFT", "CTRL", "ALT", "FN"}


class KeyTranslation:
    def __init__(self):
        self.caps = False
        self.mods = set()

    def key(self, key):
        if key == "CAPS":
            self.caps = not self.caps
            return None
        if key in MODS:
            self.mods.symmetric_difference_update({key})
            return None
        if key == "ESC":
            self.mods.clear()
            return ("ESC", ())

        mods = self.mods.copy()
        self.mods.clear()
        if "FN" in mods and len(key) == 1 and key in "1234567890":
            key = "F" + str(10 if key == "0" else int(key))
            mods.remove("FN")
        elif len(key) == 1 and key.isalpha():
            key = key.upper() if self.caps ^ ("SHIFT" in mods) else key.lower()
            mods.discard("SHIFT")
        elif key in SHIFTED and "SHIFT" in mods:
            key = SHIFTED[key]
            mods.remove("SHIFT")
        elif key == "SPACE":
            key = " "
        return key, tuple(sorted(mods))
