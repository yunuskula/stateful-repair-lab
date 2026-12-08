"""Verify published summaries against raw records and their pinned source inputs."""
import json
from report import summarize
from results_page import render
from experiment import report as model_report
from model_results import markdown as model_markdown, study
from staging import ROOT, git

def main():
    entries=sorted((ROOT/"evidence").rglob("*.summary.json"))
    if not entries:
        raise ValueError("missing calibration evidence")
    first_controls = None
    for path in entries:
        raw=path.with_name(path.name.replace(".summary.json",".jsonl"))
        rows=[json.loads(line) for line in raw.read_bytes().splitlines()]
        result=summarize(rows)
        if result!=json.loads(path.read_bytes()) or not result["gate_pass"]:
            raise ValueError("evidence mismatch: "+path.name)
        git("cat-file","-e",result["source"]+"^{commit}")
        controls = {(r["task"], r["control"], r["repetition"]):
                    (r["patch_sha256"], r["failure_class"], r["score"], r["cases"], r["first_failure"])
                    for r in rows}
        if first_controls is None:
            first_controls = controls
        elif controls != first_controls:
            raise ValueError("control behavior differs across published cohorts")
        print(path.name,"reproduced")
    if (ROOT/"evidence/RESULTS.md").read_text(encoding="utf-8") != render():
        raise ValueError("published tables differ from raw records")
    folder = ROOT/"evidence"
    attempts = folder/"sol-v1"
    if json.loads((folder/"model-status.json").read_bytes()) != model_report(attempts):
        raise ValueError("model evidence status differs from recorded attempts")
    stats, _ = study(attempts)
    if stats != json.loads((folder/"sol-v1-study.json").read_bytes()):
        raise ValueError("model study summary differs from raw records")
    if (folder/"MODEL_RESULTS.md").read_text(encoding="utf-8") != model_markdown(attempts):
        raise ValueError("model study tables differ from raw records")
    if stats["source"]:
        git("cat-file","-e",stats["source"]+"^{commit}")
    print("Model study tables reproduced")

if __name__=="__main__":
    main()
