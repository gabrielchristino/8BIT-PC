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

    def test_video_artifact_is_required(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            needs = {"plan": {"result": "success"}, "video": {"result": "success"}}
            self.assertEqual(build(needs, ["video"], root)["missing_required_evidence"], ["video"])
            (root / "rev10-video").mkdir()
            (root / "rev10-video" / "video-raster.txt").write_text("raster evidence")
            self.assertTrue(build(needs, ["video"], root)["success"])

if __name__=="__main__": unittest.main()
