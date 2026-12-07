"""Compute every calibration statistic from append-only per-grade observations."""
import argparse
from collections import Counter
import json
from math import ceil
from pathlib import Path
from statistics import median
from staging import ROOT, TASKS
from lab import KINDS
from corpus import cases


def summarize(rows):
    expected = {(t,c,i) for t in TASKS for c in KINDS for i in range(1,4 if c=="reference" else 2)}
    keys = [(r["task"],r["control"],r["repetition"]) for r in rows]
    if set(keys) != expected or len(keys) != len(expected):
        raise ValueError("incomplete or duplicated calibration")
    if any(len({r[k] for r in rows}) != 1 for k in ("source","backend","corpus","rust","python","platform")):
        raise ValueError("mixed calibration provenance")
    def counts(group):
        return dict(sorted(Counter(r["failure_class"] for r in group).items()))
    def durations(group):
        ms = sorted(r["elapsed_ms"] for r in group)
        return dict(n=len(ms),min=ms[0],median=median(ms),p95=ms[ceil(.95*len(ms))-1],max=ms[-1])
    reference = [r for r in rows if r["control"]=="reference"]
    wrong = [r for r in rows if r["control"].startswith("wrong")]
    flakes = []
    for t in TASKS:
        grades = [r for r in reference if r["task"]==t]
        signatures = {json.dumps([r["failure_class"],r["cases"],r["first_failure"]],sort_keys=True) for r in grades}
        if len(signatures)>1:
            flakes.append(t)
    def gate(r):
        c = r["control"]
        cls = "pass" if c in ("alternative","reference") else "policy" if c=="disallowed" else "contract"
        suites = {s:[x["pass"] for x in r["cases"] if x["suite"]==s] for s in ("smoke","p2p","challenge")}
        if r["failure_class"] != cls or r["score"] != int(cls=="pass"):
            return False
        if c != "disallowed":
            schedule = [(case.name, case.suite) for case in cases(r["task"])]
            if [(case["name"], case["suite"]) for case in r["cases"]] != schedule:
                return False
        if c in ("reference","alternative"):
            return all(suites.values()) and all(x["pass"] for x in r["cases"])
        if c=="starter":
            partition = json.loads((ROOT/"tasks"/r["task"]/"contracts.json").read_bytes())
            observed = {name: [case["name"] for case in r["cases"] if case["pass"] is passed]
                        for name, passed in (("fail_to_pass", False), ("pass_to_pass", True))}
            return observed == partition and suites["smoke"]==[False] and all(suites["p2p"]) and False in suites["challenge"]
        if c.startswith("wrong"):
            return suites["smoke"]==[True] and False in suites["challenge"]
        return True
    return dict(source=rows[0]["source"],backend=rows[0]["backend"],n=len(rows),classes=counts(rows),
                gate_pass=all(gate(r) and r["matches"] for r in rows) and not flakes,
                per_task={t:counts([r for r in rows if r["task"]==t]) for t in TASKS},
                per_control={c:counts([r for r in rows if r["control"]==c]) for c in KINDS},
                reference_repetitions=len(reference),reference_flake_tasks=flakes,
                wrong_smoke_passes=sum(any(x["suite"]=="smoke" and x["pass"] for x in r["cases"]) for r in wrong),
                failed_checks=[{"task":r["task"],"control":r["control"],"repetition":r["repetition"]}
                               for r in rows if not gate(r)],
                duration_ms={"all":durations(rows),"reference":durations(reference),
                             "by_class":{c:durations([r for r in rows if r["failure_class"]==c]) for c in counts(rows)}})


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("raw",type=Path)
    parser.add_argument("--check",type=Path)
    args=parser.parse_args()
    report=summarize([json.loads(line) for line in args.raw.read_text().splitlines()])
    print(json.dumps(report,indent=2,sort_keys=True))
    if args.check and report!=json.loads(args.check.read_text()):
        raise SystemExit("published summary differs")
    raise SystemExit(int(not report["gate_pass"]))
