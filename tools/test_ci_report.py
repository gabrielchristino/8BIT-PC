import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from ci_report import build

class Report(unittest.TestCase):
    def test_evidence_and_gate(self):
        with TemporaryDirectory() as d:
            root=Path(d)
            needs={"plan":{"result":"success"},"keyboard":{"result":"success"},"digital":{"result":"skipped"}}
            self.assertFalse(build(needs,["keyboard"],root)["success"])
            (root/"keyboard-matrix").mkdir()
            (root/"keyboard-matrix/test.txt").write_text("expected negative case")
            self.assertTrue(build(needs,["keyboard"],root)["success"])
            self.assertFalse(build(needs,["keyboard","unknown"],root)["success"])
            needs["keyboard"]["result"]="failure"
            self.assertFalse(build(needs,["keyboard"],root)["success"])

if __name__=="__main__": unittest.main()
