import json
import os
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from ci_status import ALL, BRANCH, metadata, snapshot, update, render, safe_tip, inventory

SHA="a"*40
def meta(number=1,attempt=1):
    return dict(sha=SHA,branch=BRANCH,repository="test/repo",run_id=number+100,
                run_number=number,attempt=attempt)
def fixture(selected=None,number=1,attempt=1):
    selected=list(ALL) if selected is None else selected
    m=meta(number,attempt)
    needs={k:{"result":"success" if k in selected else "skipped"} for k in ALL}
    needs.update(plan={"result":"success"},consolidate={"result":"success"})
    report=dict(sha=SHA,run_id=str(m["run_id"]),attempt=str(attempt),
                selected=selected,results={k:needs[k]["result"] for k in ALL},
                evidence={"test.txt":{}},missing_required_evidence=[],
                fabrication_approved=False,success=True)
    return m,needs,selected,report

class Status(unittest.TestCase):
    def test_complete_then_partial_then_failure(self):
        a=update(None,snapshot(*fixture()))
        b=update(a,snapshot(*fixture(["video"],2)))
        m,n,s,r=fixture(["video"],3)
        n["video"]["result"]="failure"
        n["consolidate"]["result"]="failure"
        r["results"]["video"]="failure"
        r["success"]=False
        c=update(b,snapshot(m,n,s,r))
        self.assertEqual(c["latest"]["validation_status"],"failure")
        self.assertEqual(c["last_success"]["run_number"],2)
        self.assertEqual(c["last_full_success"]["run_number"],1)
        self.assertFalse(c["fabrication_approved"])
        self.assertIn("BLOCKED",render(c))
    def test_stale_and_rerun(self):
        a=update(None,snapshot(*fixture(number=3,attempt=2)))
        for number,attempt in [(2,10),(3,1),(3,2)]:
            self.assertIsNone(update(a,snapshot(*fixture(number=number,attempt=attempt))))
        self.assertIsNotNone(update(a,snapshot(*fixture(number=3,attempt=3))))
    def test_missing_wrong_sha_wrong_attempt(self):
        m,n,s,r=fixture()
        for report in (None,dict(r,sha="b"*40),dict(r,attempt="2"),
                       dict(r,run_id="999"),dict(r,results={}),
                       dict(r,fabrication_approved=True)):
            result=snapshot(m,n,s,report)
            self.assertEqual(result["validation_status"],"unavailable")
            self.assertIsNone(result["evidence_files"])
    def test_cancelled_and_no_modules(self):
        m,n,s,r=fixture(["video"])
        n["video"]["result"]="cancelled"
        self.assertEqual(snapshot(m,n,s,r)["validation_status"],"cancelled")
        self.assertEqual(snapshot(*fixture([]))["validation_status"],"no_modules")
    def test_missing_evidence_not_success(self):
        m,n,s,r=fixture()
        r["missing_required_evidence"]=["video"]
        self.assertEqual(snapshot(m,n,s,r)["validation_status"],"failure")
    def test_inventory_retained(self):
        m,n,s,r=fixture()
        r["netlist_counts"]={"candidate_70":{"ics":70,"types":25}}
        a=update(None,snapshot(m,n,s,r))
        b=update(a,snapshot(*fixture(["video"],2)))
        self.assertEqual(b["last_inventory"]["sha"],SHA)
        self.assertEqual(b["last_inventory"]["run_number"],1)
        self.assertNotIn("netlist_counts",b["latest"])
    def test_actual_xml(self):
        with TemporaryDirectory() as d:
            p=Path(d)/"rev10-inventory"
            p.mkdir()
            (p/"flags70-atx-sixmux-netlist.xml").write_text(
                '<export><components><comp ref="U1"><value>ACT74</value>'
                '<footprint>Package_SO:SOIC</footprint></comp></components></export>')
            (p/"raster67-netlist.xml").write_text(
                '<export><components><comp ref="U1"><value>ACT74</value>'
                '<footprint>Package_SO:SOIC</footprint></comp></components></export>')
            self.assertEqual(inventory(Path(d),{"inventory":"success"})["candidate_67"]["ics"],1)
            self.assertIsNone(inventory(Path(d),{"inventory":"skipped"}))
            self.assertEqual(inventory(Path(d),{"inventory":"success"})["candidate_70"]["ics"],1)
    def test_branch_and_metadata(self):
        e=dict(GITHUB_REF="refs/heads/main",GITHUB_SHA=SHA,
               GITHUB_REPOSITORY="test/repo",GITHUB_RUN_ID="1",GITHUB_RUN_NUMBER="1",
               GITHUB_RUN_ATTEMPT="1")
        with self.assertRaises(ValueError):
            metadata(e)
        e["GITHUB_REF"]="refs/heads/"+BRANCH
        self.assertEqual(metadata(e)["sha"],SHA)
    def test_git_guard_rejects_reverted_technical_changes(self):
        cwd=Path.cwd()
        with TemporaryDirectory() as d:
            try:
                os.chdir(d)
                def git(*args):
                    return subprocess.check_output(["git",*args],text=True,stderr=subprocess.DEVNULL).strip()
                git("init");git("config","user.name","test");git("config","user.email","test@example.com")
                Path("code.py").write_text("a")
                git("add",".");git("commit","-m","technical")
                tested=git("rev-parse","HEAD")
                Path("docs").mkdir();Path("docs/a.md").write_text("docs")
                git("add",".");git("commit","-m","docs")
                self.assertTrue(safe_tip(tested,git("rev-parse","HEAD")))
                Path("code.py").write_text("b");git("add",".");git("commit","-m","new technical")
                self.assertFalse(safe_tip(tested,git("rev-parse","HEAD")))
                Path("code.py").write_text("a");git("add",".");git("commit","-m","revert content")
                self.assertFalse(safe_tip(tested,git("rev-parse","HEAD")))
            finally:
                os.chdir(cwd)

if __name__=="__main__":
    unittest.main()
