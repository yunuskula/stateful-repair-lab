"""Render the portable calibration tables directly from raw grade records."""
import json
from report import summarize
from staging import ROOT

def render():
    lines=["# Calibration observations","",
           "Each row in the raw data is a fresh grade of a declared author control. "
           "A score of one means all selected cases passed. Intentional rejections count as successful calibration checks.",""]
    for path in sorted((ROOT/"evidence").glob("*.summary.json")):
        raw=path.with_name(path.name.replace(".summary.json",".jsonl"))
        rows=[json.loads(line) for line in raw.read_bytes().splitlines()]
        summary=summarize(rows)
        link=f"[Raw grades]({raw.name}) · [Computed summary]({path.name})"
        title="Isolated Linux containers" if summary["backend"]=="docker" else "Native author controls"
        lines.extend([f"## {title}","",f"Source `{summary['source']}`. {link}","",
                      "| Task | Accepted | Contract failures | Policy rejections | Infrastructure |",
                      "| --- | ---: | ---: | ---: | ---: |"])
        for task,counts in summary["per_task"].items():
            lines.append(f"| {task} | {counts.get('pass',0)} | {counts.get('contract',0)} | {counts.get('policy',0)} | {counts.get('infrastructure',0)} |")
        lines.extend(["",f"All {summary['wrong_smoke_passes']} wrong repairs passed public smoke. "
                      f"The alternative passed on {summary['per_control']['alternative'].get('pass',0)} starters. "
                      f"The {summary['reference_repetitions']} fresh reference grades produced "
                      f"{len(summary['reference_flake_tasks'])} tasks with inconsistent outcomes. {link}","",
                      "| Grade duration (ms) | n | Min | Median | p95 | Max |",
                      "| --- | ---: | ---: | ---: | ---: | ---: |"])
        for label in ("all","reference"):
            t=summary["duration_ms"][label]
            lines.append(f"| {label} | {t['n']} | {t['min']} | {t['median']:g} | {t['p95']} | {t['max']} |")
        lines.extend(["","Median uses the middle observation or the mean of the two middle observations. "
                      f"The p95 uses nearest rank. Times include fresh staging, compilation and replay. {link}","",
                      "| Task | Wrong control | First failing case | Observable |",
                      "| --- | --- | --- | --- |"])
        for r in rows:
            if r["control"].startswith("wrong"):
                f=r["first_failure"]
                lines.append(f"| {r['task']} | {r['control']} | {f['case']} | {f['field']} |")
        lines.extend(["",f"Repetitions, all case verdicts, partial failures and patch digests are available per grade. {link}",""])
    lines += ["## Interpretation","","A smoke-only evaluation would accept each of the deliberately incomplete repairs listed above. "
              "The head-to-head controls establish discrimination on these finite histories. The positive controls saturate the suite by design. "
              "The subscription study records observed model scores alongside its own protocol and limitations. "
              "[Model results](MODEL_RESULTS.md) · [Study protocol](../docs/EXPERIMENT.md)",""]
    return "\n".join(lines)

if __name__=="__main__":
    print(render(),end="")
