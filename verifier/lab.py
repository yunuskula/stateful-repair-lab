"""Trusted command-line entry point. See docs/REPRODUCE.md."""
import argparse
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
from grade import grade, check
from oracle import Journal
from runtime import Isolated, Native, Outcome
from staging import (ALLOW, IMAGE, ROOT, TASKS, PolicyError, baseline, control, digest, git,
                     load_patch, patch_bytes, snapshot, starter, trusted_checkout, write_tree)
from corpus import Case, cases
from reduce_trace import minimize

KINDS = ("starter", "reference", "alternative", "wrong-a", "wrong-b", "mutation", "disallowed")
EMPTY = {"version": 1, "edits": []}


def material(task, kind, base):
    if kind == "starter":
        return EMPTY
    if kind == "disallowed":
        return {"version":1,"edits":[{"file":"Cargo.toml","before":"folio","after":"candidate"}]}
    if kind == "alternative":
        tree = starter(task, base)
        return {"version":1,"edits":[{"file":"src/"+p.name,"before":tree["src/"+p.name].decode(),"after":p.read_text()}
                                   for p in sorted((ROOT/"author"/"alternative").glob("*.rs"))]}
    return load_patch(control(task, kind))


def blind_tree(task, base):
    tree = starter(task, base)
    tree["ISSUE.md"] = (ROOT/"tasks"/task/"ISSUE.md").read_bytes()
    tree["smoke.py"] = (ROOT/"verifier"/"public_smoke.py").read_bytes()
    tree["LICENSE"] = (ROOT/"LICENSE").read_bytes()
    rows = []
    disk = None
    for segment in cases(task)[0].segments:
        model = Journal.recover(disk)
        part = []
        for cmd in segment:
            model, status = model.step(cmd)
            part.append([cmd, model.response(status)])
            if cmd == ["checkpoint"]:
                disk = model.disk()
        rows.append(part)
    tree["public.json"] = (json.dumps(rows, indent=2) + "\n").encode()
    return tree


def record(path, obj, append=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a" if append else "x", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(obj, ensure_ascii=True, sort_keys=True) + "\n")
        f.flush()
        os.fsync(f.fileno())


def validate_runtime(backend):
    if backend == "native":
        version = subprocess.check_output(["rustc", "-V"]).decode().strip()
        if version != "rustc 1.85.1 (4eb161250 2025-03-15)":
            raise RuntimeError("compiler mismatch")
    else:
        subprocess.run(["docker","image","inspect",IMAGE], stdout=subprocess.DEVNULL, check=True)


def calibrate(args, base):
    validate_runtime(args.backend)
    if args.out.exists():
        raise ValueError("use a fresh calibration output filename")
    ok = True
    for task in TASKS:
        for kind in KINDS:
            for rep in range(1, (3 if kind == "reference" else 1) + 1):
                patch = material(task, kind, base)
                row = grade(task, base, patch, args.backend)
                expected = "pass" if kind in ("reference", "alternative") else "policy" if kind == "disallowed" else "contract"
                suites = {suite:[r["pass"] for r in row["cases"] if r["suite"] == suite]
                          for suite in ("smoke", "challenge", "p2p")}
                matches = row["failure_class"] == expected
                if kind == "starter":
                    matches &= bool(suites["p2p"]) and all(suites["p2p"]) and False in suites["challenge"] and suites["smoke"] == [False]
                if kind.startswith("wrong"):
                    matches &= suites["smoke"] == [True] and False in suites["challenge"]
                row.update(control=kind, repetition=rep, expected=expected, matches=matches)
                record(args.out, row, append=True)
                print(task, kind, rep, row["failure_class"], row["first_failure"] or "-", flush=True)
                ok &= matches
    return int(not ok)


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="op", required=True)
    cal = commands.add_parser("calibrate")
    cal.add_argument("--backend", choices=["native","docker"], default="docker")
    cal.add_argument("--out", required=True, type=Path)
    for op in ("export","collect","grade","reduce"):
        p = commands.add_parser(op)
        p.add_argument("task", choices=TASKS)
        if op in ("export","collect"):
            p.add_argument("folder",type=Path)
        if op != "export":
            p.add_argument("patch",type=Path)
        if op in ("grade","reduce"):
            p.add_argument("--out",required=True,type=Path)
        if op == "reduce":
            p.add_argument("--case",required=True)
    args = parser.parse_args()
    trusted_checkout()
    base = baseline()
    if args.op == "calibrate":
        return calibrate(args, base)
    if args.op == "export":
        write_tree(blind_tree(args.task, base),args.folder)
    elif args.op == "collect":
        record(args.patch, snapshot(args.folder.resolve(), blind_tree(args.task, base)))
    elif args.op == "grade":
        try:
            patch = load_patch(args.patch)
        except PolicyError:
            # Produce a policy outcome for malformed supplied files without running candidate code.
            patch = {}
        row = grade(args.task, base, patch, "docker")
        record(args.out,row)
        print(row["failure_class"], row["first_failure"])
        return int(row["failure_class"] != "pass")
    else:
        validate_runtime("docker")
        case = next(c for c in cases(args.task) if c.name == args.case)
        tree = patch_bytes(starter(args.task, base), load_patch(args.patch))
        with tempfile.TemporaryDirectory() as d:
            engine = Isolated(Path(d), tree)
            initial = check(engine, case)
            if not initial:
                raise ValueError("case passed")
            def fails(segments):
                fail = check(engine, Case(case.name,case.suite,segments,case.initial))
                return fail is not None and fail["field"] == initial["field"]
            record(args.out, {"case":case.name,"field":initial["field"],"segments":minimize(case.segments,fails)})
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, RuntimeError, Outcome, subprocess.SubprocessError) as exc:
        print(type(exc).__name__, str(exc), file=sys.stderr)
        sys.exit(2)
