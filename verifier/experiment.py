"""Record human-operated attempts. This command never opens a model session."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
from lab import record
from grade import grade
from staging import ROOT, TASKS, PolicyError, baseline, digest, load_patch, trusted_checkout

PLAN = json.loads((ROOT/"experiment/plan.json").read_text())


def metadata(value):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ._+()/-]{0,79}", value) or "/" in value:
        raise argparse.ArgumentTypeError("use the product version only")
    return value


def report(folder):
    rows = [json.loads(p.read_bytes()) for p in sorted(folder.glob("slot-*.json"))]
    if len({r["slot"] for r in rows}) != len(rows):
        raise ValueError("duplicate session slot")
    for r in rows:
        if not 1 <= r["slot"] <= len(PLAN["task_order"]) or r["task"] != PLAN["task_order"][r["slot"]-1]:
            raise ValueError("slot assignment")
    result = {}
    for task in TASKS:
        selected = [r for r in rows if r["task"]==task]
        scored = [r for r in selected if r["score"] is not None]
        passes = sum(r["score"] for r in scored)
        result[task] = dict(attempted=len(selected),scored=len(scored),passed=passes,
                            pass_fraction=passes/len(scored) if scored else None,
                            infrastructure=len(selected)-len(scored),
                            classes=dict(Counter(r["failure_class"] for r in selected)))
    return dict(attempted=len(rows),pending=len(PLAN["task_order"])-len(rows),by_task=result)


def main():
    p=argparse.ArgumentParser()
    subs=p.add_subparsers(dest="op",required=True)
    for command in ("report","record"):
        s=subs.add_parser(command)
        s.add_argument("folder",type=Path)
    s.add_argument("--slot",type=int,required=True,choices=range(1,13))
    s.add_argument("--patch",type=Path,required=True)
    s.add_argument("--model-id",required=True)
    s.add_argument("--reasoning",required=True)
    s.add_argument("--codex-version",required=True,type=metadata)
    s.add_argument("--elapsed-s",required=True,type=int,choices=range(0,1201),metavar="0..1200")
    s.add_argument("--input-tokens",type=int)
    s.add_argument("--output-tokens",type=int)
    a=p.parse_args()
    if a.op=="report":
        print(json.dumps(report(a.folder),indent=2))
        return
    trusted_checkout()
    if (a.model_id,a.reasoning)!=(PLAN["configuration"]["model_id"],PLAN["configuration"]["reasoning"]):
        p.error("configuration differs from preregistration")
    if any(v is not None and v<0 for v in (a.input_tokens,a.output_tokens)):
        p.error("negative usage")
    task=PLAN["task_order"][a.slot-1]
    destination=a.folder/f"slot-{a.slot:02}.json"
    if destination.exists():
        p.error("slot already recorded")
    try:
        candidate=load_patch(a.patch)
    except PolicyError:
        candidate={}
    row=grade(task,baseline(),candidate,"docker")
    row.update(slot=a.slot,run_set=PLAN["corpus"],plan=PLAN["version"],model_id=a.model_id,
               reasoning=a.reasoning,harness=a.codex_version,session_limit_s=1200,
               session_elapsed_s=a.elapsed_s,tools=PLAN["configuration"]["tools"],
               prompt_sha256=digest((ROOT/"experiment/PROMPT.txt").read_bytes()),
               issue_sha256=digest((ROOT/"tasks"/task/"ISSUE.md").read_bytes()),
               input_tokens=a.input_tokens,output_tokens=a.output_tokens)
    record(destination,row)
    print(row["failure_class"])


if __name__=="__main__":
    main()
