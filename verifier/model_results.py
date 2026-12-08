"""Render the approved cohort summary from sanitized attempt records."""
import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import median

from experiment import PLAN, read_slots, report


def study(folder):
    rows = read_slots(folder)
    attempts = [r for r in rows if r.get("status") != "skipped"]
    identities = [r["session_sha256"] for r in attempts]
    if len(set(identities)) != len(attempts):
        raise ValueError("session reuse")
    for row in attempts:
        if row["plan"] != PLAN["version"] or row["model_id"] != PLAN["configuration"]["model_id"]:
            raise ValueError("unexpected study condition")
        if not 0 <= row["session_elapsed_s"] <= row["session_limit_s"] == PLAN["configuration"]["session_minutes"]*60:
            raise ValueError("session limit")
        if row["failure_class"] == "grading_pending":
            raise ValueError("record still awaiting a real grade")
        if row["score"] is not None and row["observed_model"] != row["model_id"]:
            raise ValueError("rerouted model counted as a score")
    summary = report(folder)
    elapsed = [r["session_elapsed_s"] for r in attempts]
    summary.update(
        plan=PLAN["version"], model_id=PLAN["configuration"]["model_id"], reasoning=PLAN["configuration"]["reasoning"],
        source=attempts[0]["source"] if attempts else None,
        harness=attempts[0]["harness"] if attempts else None,
        session_limit_s=PLAN["configuration"]["session_minutes"]*60,
        distinct_sessions=len(set(identities)),
        elapsed_s={"n":len(elapsed),"median":median(elapsed),"min":min(elapsed),"max":max(elapsed)} if elapsed else None,
        scores=dict(Counter(r["failure_class"] for r in attempts)),
        passed=sum(r["passed"] for r in summary["by_task"].values()),
        scored=sum(r["scored"] for r in summary["by_task"].values()),
        reported_usage_attempts=sum(r["usage"] is not None for r in attempts),
        recovered_grades=sum(r.get("grading_recovered",False) for r in attempts),
        patch_scope={task:dict(Counter(", ".join(r["changed_files"]) or "(empty)"
                                      for r in attempts if r["task"]==task and "changed_files" in r))
                     for task in summary["by_task"]})
    return summary, rows


def markdown(folder):
    stats,rows=study(folder)
    info = [f"# GPT-6.2 Sol High · {stats['plan']}", "",
            "The table describes independent Codex subscription attempts under the approved blind protocol. "
            "The verifier compares intermediate responses, normalized checkpoints and restart continuations.",
            "", "| Task | Attempted | Passed / scored | Pass fraction | Infrastructure |",
            "| --- | ---: | ---: | ---: | ---: |"]
    for task, r in stats["by_task"].items():
        ratio = "—" if r["pass_fraction"] is None else f"{r['pass_fraction']:.1%}"
        info.append(f"| {task} | {r['attempted']} | {r['passed']} / {r['scored']} | {ratio} | {r['infrastructure']} |")
    info.extend(["", f"{stats['passed']} of {stats['scored']} scored attempts passed. "
                 f"The study recorded {stats['distinct_sessions']} distinct model sessions, "
                 f"{stats['skipped']} skipped slots and {stats['pending']} pending slots. "
                 "[Raw attempt records](sol-v1/) · [Computed summary](sol-v1-study.json)",
                 "", "| Slot | Task | Session (s) | Input tokens | Output tokens | Score | Outcome |",
                 "| --- | --- | ---: | ---: | ---: | ---: | --- |"])
    def shown(value):
        return "—" if value is None else str(value)
    for row in rows:
        if row.get("status") == "skipped":
            info.append(f"| {row['slot']} | {row['task']} | — | — | — | — | {row['reason']} |")
            continue
        entry=f"[{row['slot']:02}](sol-v1/slot-{row['slot']:02}.json)"
        info.append(f"| {entry} | {row['task']} | {row['session_elapsed_s']:.3f} | "
                    f"{shown(row['input_tokens'])} | {shown(row['output_tokens'])} | {shown(row['score'])} | {row['failure_class']} |")
    if stats["elapsed_s"]:
        info.extend(["",f"Model session duration had a median of {stats['elapsed_s']['median']:.3f} seconds. "
                     "Timings exclude candidate grading. Reported input tokens include cached tokens where the service reports them. "
                     "[Raw records](sol-v1/) · [Computed summary](sol-v1-study.json)"])
        info.extend(["",f"Codex CLI `{stats['harness']}` ran the sessions with a {stats['session_limit_s']}-second wall limit. "
                     f"The isolated grader used source `{stats['source']}`. [Computed summary](sol-v1-study.json)"])
    if any(stats["patch_scope"].values()):
        info.extend(["", "| Task | Files changed in collected patches | Attempts |",
                     "| --- | --- | ---: |"])
        for task, scopes in stats["patch_scope"].items():
            for names, count in sorted(scopes.items()):
                info.append(f"| {task} | `{names}` | {count} |")
        info.extend(["","File counts describe patch scope. The test traces cross module boundaries, while the number of files changed cannot measure which modules the solver understood. "
                     "[Raw attempt records](sol-v1/)"])
    if stats["recovered_grades"]:
        info.extend(["",f"{stats['recovered_grades']} model submission was graded after an initial transport failure. "
                     "The identical saved patch was replayed without opening another model session. "
                     "[Original and recovery observations](sol-v1/grade-recovery/)"])
    reached_ceiling=[task for task,r in stats["by_task"].items() if r["scored"] and r["passed"] == r["scored"]]
    reached_floor=[task for task,r in stats["by_task"].items() if r["scored"] and not r["passed"]]
    info.extend(["","## Interpretation","",
                 "Fractions use scored attempts as their denominator. Infrastructure outcomes remain visible and are excluded from that denominator. "
                 "The samples are small and describe this configuration and corpus. The study used one model and reasoning setting."])
    if reached_ceiling:
        info.append(f"The observed scores reached the ceiling on {', '.join(reached_ceiling)}. "
                    "Those tasks provide limited discrimination among solvers that routinely satisfy the contract.")
    if reached_floor:
        info.append(f"No scored attempt passed on {', '.join(reached_floor)}.")
    info += ["The results carry no cross-model ranking or pass-at-k estimate. "
             "After public exposure, a new blind study requires a separately frozen private test set. "
             "[Protocol](../docs/EXPERIMENT.md)",""]
    return "\n".join(info)


if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("folder",type=Path)
    p.add_argument("--markdown",action="store_true")
    a=p.parse_args()
    if a.markdown:
        print(markdown(a.folder),end="")
    else:
        print(json.dumps(study(a.folder)[0],sort_keys=True,indent=2))
