import unittest
from ci_select import ALL, TIMING, KEYBOARD, select, manual, changed

class Selection(unittest.TestCase):
    def test_docs(self): self.assertEqual(select(["docs/CURRENT_STATE.md","AGENTS.md"]),[])
    def test_keyboard(self): self.assertEqual(select(["simulation/keyboard/test_layout.py"]),KEYBOARD)
    def test_keyboard_layout_also_rebuilds_schematic(self):
        for path in ("simulation/keyboard/mechanical_layout.csv", "simulation/keyboard/mechanical_layout.py"):
            self.assertEqual(select([path]), ["inventory"] + KEYBOARD)
    def test_keyboard_schematics_select_inventory(self):
        for path in ("hardware/rev10_keyboard_panel/fp-lib-table",
                     "hardware/rev10_keyboard_interface/rev10_keyboard_frontend.kicad_sch",
                     "hardware/rev10_mainboard/rev10_mainboard.kicad_sch",
                     "tools/build_rev10_keyboard_interface.py", "tools/build_rev10_mainboard.py",
                     "tools/isa1_kicad_project.py"):
            self.assertEqual(select([path]), ["inventory"])
    def test_independent_video(self): self.assertEqual(select(["simulation/video/vga_raster_199.v"]),["video"])
    def test_video_schematic_selects_inventory(self):
        for path in ("hardware/rev10_mainboard/rev10_video_raster.kicad_sch",
                     "tools/build_rev10_video_raster.py", "tools/verify_rev10_video_raster.py",
                     "hardware/rev10_mainboard/rev10_video_output.kicad_sch",
                     "tools/build_rev10_video_output.py", "tools/verify_rev10_video_output.py"):
            self.assertEqual(select([path]), ["inventory"])
    def test_shared(self): self.assertEqual(select(["simulation/cpu_core.v"]),TIMING+["keyboard-core","video"])
    def test_workflows(self):
        for m in ALL: self.assertEqual(select([f".github/workflows/rev10-{m}.yml"]),[m])
    def test_union(self): self.assertEqual(select(["simulation/keyboard/a.py",".github/workflows/rev10-inventory.yml"]),["inventory"]+KEYBOARD)
    def test_unknown(self):
        for p in ["rom_op.bin","rev9_integrated.kicad_sch","tools/ci_select.py",".github/workflows/isa1-validation.yml","unknown"]:
            self.assertEqual(select([p]),ALL)
    def test_manual(self):
        self.assertEqual(manual("keyboard-suite"),KEYBOARD)
        self.assertEqual(manual("inventory,keyboard"),["inventory","keyboard"])
        for raw in ["","keyboard,keyboard","unknown"]:
            with self.assertRaises(ValueError): manual(raw)
    def test_missing_base(self): self.assertIsNone(changed("0"*40,"abc"))
if __name__=="__main__": unittest.main(verbosity=2)
