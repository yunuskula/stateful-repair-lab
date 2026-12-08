"""Verify model, patch and returned grade identities before preparing release evidence."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"verifier"))
from model_results import markdown, study
from experiment import report


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write(p,v):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_bytes((json.dumps(v,indent=2,sort_keys=True)+"\n").encode())


def verify_events(raw, model):
    messages=[json.loads(line) for line in raw.splitlines()]
    events=[(e["method"],e["params"]) for e in messages if "method" in e and "params" in e]
    starts=[p for m,p in events if m=="turn/started"]
    completed=[p for m,p in events if m=="turn/completed"]
    if not starts and model["session_status"]=="client_error" and model["score"] is None:
        return {"fresh_root_matches":False,"single_registered_prompt":False,"completed_item_types":[]}
    if len(starts)!=1 or sha(starts[0]["threadId"].encode())!=model["session_sha256"]:
        raise ValueError("expected one turn in the registered root session")
    root=starts[0]["threadId"]
    turn=starts[0]["turn"]["id"]
    items=[p["item"] for m,p in events if m=="item/completed" and p["threadId"]==root and p["turnId"]==turn]
    prompts=[x["content"] for x in items if x["type"]=="userMessage"]
    tool_types=sorted(set(i["type"] for i in items))
    internal={"userMessage","commandExecution","fileChange","agentMessage","reasoning","plan","contextCompaction"}
    if set(tool_types)-internal or len(prompts)!=1 or sha(prompts[0][0]["text"].encode())!=model["prompt_sha256"]:
        raise ValueError("unexpected tool or user prompt")
    if model["session_status"]=="completed" and (len(completed)!=1 or completed[0]["turn"]["id"]!=turn):
        raise ValueError("missing independent turn completion")
    tokens=[p["tokenUsage"]["total"] for m,p in events if m=="thread/tokenUsage/updated" and p["threadId"]==root and p["turnId"]==turn]
    if tokens and model["usage"] is not None and tokens[-1]!=model["usage"]:
        raise ValueError("published usage differs from client events")
    reroutes=[p["toModel"] for m,p in events if m=="model/rerouted" and p["threadId"]==root]
    if reroutes and model["observed_model"]!=reroutes[-1]:
        raise ValueError("published model differs from client reroute")
    return {"fresh_root_matches":True,"single_registered_prompt":True,"completed_item_types":tool_types}


def assemble(run, batch, recovery):
    out=ROOT/"evidence/sol-v1"
    for path in sorted((run/"records").glob("slot-*.json")):
        model=json.loads(path.read_bytes())
        workspace=run/path.stem
        started=json.loads((workspace/"started.json").read_bytes())
        for k in ("source", "task", "plan", "session_sha256", "model_id", "reasoning", "prompt_sha256"):
            if model[k]!=started[k]:
                raise ValueError(f"attempt identity differs: {path.stem}")
        raw=(workspace/"events.jsonl").read_bytes()
        if sha(raw)!=model["raw_events_sha256"]:
            raise ValueError(f"event stream digest differs: {path.stem}")
        model["event_checks"]=verify_events(raw,model)
        event_file = workspace/"events.jsonl"
        if event_file.resolve().is_relative_to(ROOT):
            model["private_event_stream"]=event_file.resolve().relative_to(ROOT).as_posix()
        grade_path = recovery.get(model["slot"]) or batch/(path.stem+".grade.json")
        if model["failure_class"]=="grading_pending" or grade_path.is_file():
            grade=json.loads(grade_path.read_bytes())
            patch=json.loads((workspace/"patch.json").read_bytes())
            expected=sha(json.dumps(patch,sort_keys=True).encode())
            if (grade["task"],grade["source"],grade["patch_sha256"],grade["backend"])!=(model["task"],model["source"],expected,"docker"):
                raise ValueError("grade output does not match candidate identity")
            model["changed_files"]=sorted(edit["file"] for edit in patch["edits"])
            if model["failure_class"]=="infrastructure":
                observations=out/"grade-recovery"
                write(observations/(path.stem+"-initial.json"),model)
                write(observations/(path.stem+"-replay.json"),grade)
                model["grading_recovered"]=True
            model={**model,**grade}
        write(out/path.name,model)
    stats,_=study(out)
    if (batch/"runtime.json").is_file():
        write(out/"grading-runtime.json",json.loads((batch/"runtime.json").read_bytes()))
    write(ROOT/"evidence/model-status.json",report(out))
    write(ROOT/"evidence/sol-v1-study.json",stats)
    (ROOT/"evidence/MODEL_RESULTS.md").write_bytes(markdown(out).encode())


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--run-dir",type=Path,required=True)
    parser.add_argument("--batch",type=Path,required=True)
    parser.add_argument("--recovery",action="append",nargs=2,default=[],metavar=("SLOT","GRADE_FILE"))
    args=parser.parse_args()
    assemble(args.run_dir,args.batch,{int(slot):Path(p) for slot,p in args.recovery})
