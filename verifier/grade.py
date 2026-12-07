import json
import platform
import sys
import tempfile
import time
from pathlib import Path
from inspector import inspect, strict
from oracle import Journal
from runtime import Isolated, Native, Outcome, app_exit
from staging import ROOT, IMAGE, PolicyError, digest, git, patch_bytes, starter

sys.path.insert(0, str(ROOT/"author"))
from corpus import cases

SEEDS = [119, 293, 727, 947]


def equal(a, b):
    return json.dumps(a, sort_keys=True, ensure_ascii=True, allow_nan=False) == json.dumps(b, sort_keys=True, ensure_ascii=True, allow_nan=False)


def check(engine, case):
    actual_disk = case.initial
    expected_disk = None if actual_disk is None else inspect(actual_disk)
    for s, segment in enumerate(case.segments):
        model = Journal.recover(expected_disk)
        frames = b"".join(json.dumps(cmd, ensure_ascii=True).encode() + b"\n" for cmd in segment)
        rc, stdout, actual_disk = engine.segment(frames, actual_disk)
        app_exit(rc)
        lines = stdout.split(b"\n")
        if not lines or lines.pop() != b"" or len(lines) != len(segment):
            return {"at": [s, 0], "field": "frame-count"}
        for p, (cmd, line) in enumerate(zip(segment, lines)):
            model, status = model.step(cmd)
            expected = model.response(status)
            try:
                observed = strict(line)
            except (ValueError, UnicodeError, RecursionError):
                return {"at": [s, p], "field": "response-json"}
            if len(line) + 1 > 2048 or not equal(observed, expected):
                field = next((k for k in expected if type(observed) == dict and not equal(observed.get(k), expected[k])), "schema")
                return {"at": [s, p], "field": field, "expected": expected.get(field)}
            if cmd == ["checkpoint"]:
                expected_disk = model.disk()
        try:
            disk = None if actual_disk is None else inspect(actual_disk)
        except (ValueError, UnicodeError, RecursionError):
            return {"at": [s, len(segment)], "field": "checkpoint-schema"}
        if not equal(disk, expected_disk):
            return {"at": [s, len(segment)], "field": "checkpoint-state"}
    return None


def grade(task, base, patch, backend, selection=None):
    start = time.monotonic()
    result = dict(task=task, task_version="1.0.0", backend=backend, source=git("rev-parse","HEAD").decode().strip(),
                  image=IMAGE if backend == "docker" else None, rust="1.85.1", python=platform.python_version(),
                  platform=platform.system()+"-"+platform.machine(), corpus="histories-v1", seeds=SEEDS,
                  limits={"build_s":120,"segment_s":5,"stdout_bytes":131072}, cases=[], first_failure=None)
    try:
        tree = patch_bytes(starter(task, base), patch)
        with tempfile.TemporaryDirectory(prefix="folio-") as d:
            engine = (Isolated if backend == "docker" else Native)(Path(d), tree)
            for case in cases(task):
                if selection and case.suite not in selection:
                    continue
                failure = check(engine, case)
                result["cases"].append({"name":case.name,"suite":case.suite,"pass":failure is None})
                if failure and result["first_failure"] is None:
                    result["first_failure"] = dict(case=case.name, **failure)
        kind = "contract" if result["first_failure"] else "pass"
    except PolicyError as exc:
        kind, result["first_failure"] = "policy", {"detail":str(exc)}
    except Outcome as exc:
        kind = exc.kind
        result["first_failure"] = {"detail":exc.detail, "case":case.name if "case" in locals() else "build"}
    except (OSError, RuntimeError, ValueError) as exc:
        kind, result["first_failure"] = "infrastructure", {"detail":type(exc).__name__}
    result.update(failure_class=kind, score=None if kind == "infrastructure" else int(kind == "pass"),
                  elapsed_ms=round(1000*(time.monotonic()-start)), patch_sha256=digest(json.dumps(patch,sort_keys=True).encode()))
    return result
