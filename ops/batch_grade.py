"""Grade completed, reviewed submissions serially in one networkless guest."""
import argparse
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import tarfile
import tempfile

import windows_replay as replay


def relay(line, destination):
    if not line.startswith(b"FOLIO_SLOT "):
        replay.relay(line,destination)
        return
    _,slot,data = line.rstrip(b"\r").split(b" ",2)
    label = f"{int(slot):02}"
    row = json.loads(data)
    with (destination/f"slot-{label}.checkpoint.json").open("xb") as out:
        out.write(data+b"\n")
        out.flush()
        os.fsync(out.fileno())
    print(f"Slot {label} grade {row['failure_class']}",flush=True)


def batch(a, temp):
    setup = (replay.OPS/"guest.sh").read_bytes().split(b'if test "$(cat /tmp/mode)" = full; then',1)[0]
    script = [
        'git checkout --quiet --detach "$(cat /tmp/grade-source)"',
        'cat /tmp/job-list | while read -r slot task; do',
        '  output=/tmp/results/slot-$slot.grade.json',
        '  python3 verifier/lab.py grade "$task" "/tmp/patches/$slot.json" --out "$output" || test -s "$output"',
        '  printf "FOLIO_SLOT %s " "$slot"',
        '  cat "$output"',
        'done',
    ]
    files = {"guest.sh":setup + ("\n".join(script)+"\n").encode()}
    jobs = []
    sources = set()
    for slot in a.slots:
        label=f"{slot:02}"
        row = json.loads((a.run_dir/"records"/f"slot-{label}.json").read_bytes())
        if row["failure_class"]!="grading_pending" or row["task"] not in {"atomic","branch","reopen","replay"}:
            raise ValueError("slot is already graded or ineligible")
        patch = a.run_dir/f"slot-{label}"/"patch.json"
        info = patch.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or getattr(info,"st_file_attributes",0)&1024:
            raise ValueError("candidate patch must be a private regular file")
        if info.st_size>1048576:
            raise ValueError("candidate patch exceeds grading bounds")
        files[f"patches/{label}.json"] = patch.read_bytes()
        jobs.append(label+" "+row["task"]+"\n")
        sources.add(row["source"])
    if len(sources)!=1:
        raise ValueError("mixed grading revisions")
    source=sources.pop()
    if not re.fullmatch("[0-9a-f]{40}",source):
        raise ValueError("invalid grading revision")
    subprocess.run(["git","merge-base","--is-ancestor",source,"main"],cwd=replay.ROOT,check=True)
    files["grade-source"] = source.encode()
    files["job-list"] = "".join(jobs).encode()
    replay.prepare(a.cache,temp,"probe",extra_files=files)
    ok = replay.launch(a.cache,temp,a.out,on_line=relay)
    with tarfile.open(temp/"output.raw","r:") as tar:
        valid = {f"slot-{slot:02}.grade.json" for slot in a.slots} | {"runtime.json"}
        for entry in tar:
            name=entry.name.removeprefix("./")
            if name in valid and entry.isfile() and entry.size<=1048576:
                with (a.out/name).open("xb") as f:
                    f.write(tar.extractfile(entry).read())
                if name.endswith(".grade.json") and (a.out/name).read_bytes() != (a.out/name.replace(".grade.",".checkpoint.")).read_bytes():
                    raise ValueError("checkpoint and block-device grade differ")
    if not ok or any(not (a.out/f"slot-{slot:02}.grade.json").is_file() for slot in a.slots):
        raise SystemExit("batch incomplete; any exported grade remains available")


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--cache",type=Path,required=True)
    parser.add_argument("--run-dir",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("slots",type=int,nargs="+",choices=range(1,13))
    args=parser.parse_args()
    args.cache=args.cache.resolve()
    if len(set(args.slots))!=len(args.slots):
        parser.error("duplicate grading slot")
    args.out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="folio-batch-") as tmp:
        batch(args,Path(tmp))


if __name__=="__main__":
    main()
