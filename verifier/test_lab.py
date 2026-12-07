"""Fast deterministic verifier checks. Trusted controls only. No model calls."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from grade import check, grade
from inspector import inspect
from lab import EMPTY, blind_tree, material
from oracle import Journal
from reduce_trace import minimize
from runtime import Native, Outcome, bounded, exec_app
from staging import ROOT, TASKS, PolicyError, baseline, patch_bytes, snapshot, starter, write_tree
from corpus import cases, generated


class Contracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = baseline()

    def test_every_manifest_and_patch(self):
        for task in TASKS:
            tree = starter(task,self.base)
            self.assertEqual(patch_bytes(tree,material(task,"reference",self.base)),self.base)
            self.assertNotEqual(patch_bytes(tree,material(task,"alternative",self.base)),self.base)
            for kind in ("wrong-a","wrong-b","mutation"):
                self.assertNotEqual(patch_bytes(tree, material(task,kind,self.base)), self.base)

    def test_checkpoint_inspector(self):
        original = dict(format=1,text="芽",rev=8,undo=[""],redo=["a","ab"])
        self.assertEqual(Journal.recover(original).disk(),original)
        for field, value in (("rev",True),("format",True),("text","x"*257),("redo",[0]),
                             ("format",2),("undo",[""]*33),("rev",2)):
            with self.assertRaises(ValueError):
                inspect(json.dumps(dict(original, **{field:value})).encode())
        with self.assertRaises(ValueError):
            inspect(b'{"rev":1,"rev":2}')

    def test_reducer_replays_failure(self):
        with tempfile.TemporaryDirectory() as d:
            engine = Native(Path(d),starter("atomic",self.base))
            case = cases("atomic")[0]
            def fails(parts):
                from corpus import Case
                observed = check(engine,Case("reduced","smoke",parts))
                return observed is not None and observed["field"] == "text"
            reduced = minimize(case.segments,fails)
            self.assertEqual(reduced, [[case.segments[0][0]]])
            self.assertEqual(minimize(reduced,fails),reduced)

    def test_staging(self):
        tree = blind_tree("atomic",self.base)
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)/"blind"
            write_tree(tree,folder)
            self.assertEqual(snapshot(folder,tree),EMPTY)
            self.assertFalse((folder/".git").exists())
            for name in ("author","verifier","manifest.json"):
                self.assertFalse((folder/name).exists())
            alternative = patch_bytes(tree, material("atomic", "alternative", self.base))
            for name in ("src/history.rs", "src/codec.rs", "src/interface.rs"):
                (folder/name).write_bytes(alternative[name])
            returned = snapshot(folder, tree)
            self.assertEqual(patch_bytes(tree, returned), alternative)
            (folder/"Cargo.lock").write_bytes(b"x")
            with self.assertRaises(PolicyError):
                snapshot(folder,tree)
        for name in ("../outside", "Cargo.lock", ".git/config", "src/history.rs:extra", "/absolute", "src/../Cargo.toml"):
            with self.assertRaises(PolicyError):
                patch_bytes(tree,{"version":1,"edits":[dict(file=name,before="x",after="y")]})

    def test_distinct_outcomes(self):
        bad = {"version":1,"edits":[dict(file="src/main.rs",before="fn main()",after="fn invalid main()")]}
        self.assertEqual(grade("atomic",self.base,bad,"native")["failure_class"],"compile")
        with patch("grade.Isolated",side_effect=FileNotFoundError):
            row = grade("atomic",self.base,EMPTY,"docker")
            self.assertEqual((row["failure_class"],row["score"]),("infrastructure",None))
        for code, limits in (("print('x'*2048)",dict(stdout_cap=1024)), ("import time; time.sleep(1)",dict(timeout=0.1))):
            with self.assertRaises(Outcome) as caught:
                bounded([sys.executable,"-c",code],**limits)
            self.assertEqual(caught.exception.kind,"resource")

    def test_application_owns_only_its_response(self):
        with patch("runtime.admin", return_value=b"false"), patch("runtime.docker", side_effect=[
            (2, b"", b"Error response from daemon"), (0, b"oom_kill 0\n", b"")
        ]):
            rc, output = exec_app("test", ["folio"], expected_codes=(0, 2))
            self.assertEqual((rc, output), (2, b""))

    def test_framing_and_invalid_checkpoint(self):
        with tempfile.TemporaryDirectory() as d:
            e = Native(Path(d),self.base)
            for wire, expected in ((b'not-json\n', "COMMAND"), (b'["read"]', "OK"), (b'\xff\n', "COMMAND")):
                rc, out, _ = e.segment(wire,None)
                self.assertEqual((rc,json.loads(out)["status"]),(0,expected))
            for wire, count in ((b"x"*4097+b"\n",0),(b'["read"]\n'*65,64)):
                rc, out, _ = e.segment(wire,None)
                self.assertEqual((rc,len(out.splitlines())),(2,count))
            rc, out, _ = e.segment(b'["read"]\n',b"{}")
            self.assertEqual((rc,out),(2,b""))

    def test_baseline_and_public_exports(self):
        with tempfile.TemporaryDirectory() as d:
            engine = Native(Path(d),self.base)
            for task in TASKS:
                case = cases(task)[0]
                self.assertIsNone(check(engine,case))
                folder = Path(d)/task
                write_tree(blind_tree(task,self.base),folder)
                subprocess.run([sys.executable,str(folder/"smoke.py"),str(engine.exe)],check=True,
                               stdout=subprocess.DEVNULL)

    def test_generators_and_disk_coverage(self):
        for case in cases("replay"):
            for segment in case.segments:
                self.assertLessEqual(len(segment),64)
                self.assertLessEqual(segment.count(["checkpoint"]),1)
        self.assertEqual(generated(119),generated(119))
        self.assertNotEqual(generated(119),generated(727))

    def test_compressed_evidence_scan(self):
        import gzip
        import io
        import zipfile
        from audit import scan
        bag = io.BytesIO()
        with zipfile.ZipFile(bag, "w") as archive:
            archive.writestr("synthetic.txt.gz", gzip.compress(b"AK" + b"IA" + b"0"*16))
        findings = scan(bag.getvalue(), "fixture.zip")
        self.assertTrue(any(rule == "provider token" for _, rule in findings))

    def test_manual_report_denominators(self):
        from experiment import report
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            common = {"source": "test-only", "harness": "test-only", "model_id": "test-only", "reasoning": "test-only"}
            for slot, outcome, score in ((1, "pass", 1), (8, "infrastructure", None), (10, "compile", 0)):
                row = dict(common, slot=slot, task="atomic", failure_class=outcome, score=score)
                (directory/f"slot-{slot:02}.json").write_text(json.dumps(row))
            (directory/"slot-02.json").write_text(json.dumps(dict(slot=2,task="branch",status="skipped",reason="quota")))
            result = report(directory)
            self.assertEqual((result["attempted"], result["skipped"], result["pending"]), (3, 1, 8))
            atomic = result["by_task"]["atomic"]
            self.assertEqual((atomic["scored"], atomic["pass_fraction"], atomic["infrastructure"]), (2, .5, 1))
            self.assertIsNone(result["by_task"]["branch"]["pass_fraction"])

    def test_published_debug_witness(self):
        from corpus import Case
        sample = json.loads((ROOT/"evidence/reduced-atomic.json").read_bytes())
        case = next(c for c in cases("atomic") if c.name == sample["case"])
        patch = material("atomic", sample["patch"], self.base)
        with tempfile.TemporaryDirectory() as d:
            engine = Native(Path(d), patch_bytes(starter("atomic", self.base), patch))
            def leaks_text(segments):
                failure = check(engine, Case(case.name, case.suite, segments))
                return failure and failure["field"] == "text"
            reduced = minimize(case.segments, leaks_text)
            self.assertEqual(reduced, sample["trace"])
            frames = b"".join(json.dumps(cmd).encode() + b"\n" for cmd in reduced[0])
            rc, stdout, disk = engine.segment(frames, None)
            self.assertEqual((rc, disk), (0, None))
            model = Journal()
            for expected, cmd, line in zip(sample["observations"], reduced[0], stdout.splitlines(), strict=True):
                model, status = model.step(cmd)
                self.assertEqual(expected, {"request": cmd, "expected": model.response(status), "observed": json.loads(line)})


if __name__ == "__main__":
    unittest.main(verbosity=2)
