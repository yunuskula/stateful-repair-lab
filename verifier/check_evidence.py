"""Verify published summaries against raw records and their pinned source inputs."""
import json
from report import summarize
from results_page import render
from experiment import report as model_report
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
    if json.loads((ROOT/"evidence/model-status.json").read_bytes()) != model_report(ROOT/"evidence"/"manual-v1"):
        raise ValueError("model evidence status differs from recorded attempts")

if __name__=="__main__":
    main()
