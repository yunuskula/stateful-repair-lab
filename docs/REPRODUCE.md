# Reproduce a grade

## Clean checkout

Clone the local release into a new directory, keeping all history. The pinned baseline object is read directly from Git. A source archive or shallow clone that omits that object is insufficient. These PowerShell commands start from the parent of the local repository.

```powershell
git clone --no-local Stateful-Repair-Lab Stateful-Repair-Lab-check
Set-Location Stateful-Repair-Lab-check
git rev-parse HEAD
python verifier/test_lab.py
python verifier/check_evidence.py
python verifier/audit.py
```

Use Python 3.12, Git and Rust/Cargo 1.85.1. If the Windows launcher manages Python, substitute `py -3.12` for `python`. On Windows GNU the matching rust-mingw linker is suitable. On Linux use the official 1.85.1 compiler. Rust dependencies are vendored and the lockfile is committed. No pip installation is required. Set `RUSTUP_TOOLCHAIN=1.85.1` if multiple Rust toolchains are installed.

## Author calibration and isolated grading

The native calibration is a quick secondary reproduction for the bundled, reviewed controls. It inherits host permissions and is unavailable through the supplied-patch grading CLI. Use the Docker backend for model submissions. It requires an amd64 Linux Docker engine with CPU, memory, PID and cgroup-v2 support, default seccomp, and a clean operator environment. Docker Desktop in Linux-container mode or a native Linux daemon can provide this interface. A Windows kernel alone cannot run the pinned image.

```sh
python verifier/lab.py calibrate --backend native --out runs/author.jsonl
python verifier/report.py runs/author.jsonl

# Once, during connected setup
docker pull --platform linux/amd64 rust@sha256:bf7d87666c4da6eace19e06d21bc4859c6e2a5c97a21ac273b0e082112753cf0
# Offline, from a trusted checkout
python verifier/test_isolation.py
python verifier/lab.py calibrate --out runs/isolated.jsonl
python verifier/report.py runs/isolated.jsonl
```

A fresh output filename protects completed trials. Each completed grade is flushed and synchronized to disk. An interrupted run leaves complete JSONL records for diagnosis. Start another named run for a complete replication. The report rejects duplicate or missing slots. The expensive evaluation is bounded by the fixed control matrix, case count and per-process limits. Application execution has no downloaded build dependencies.

## Reproduce a single failure

```sh
python verifier/lab.py grade atomic author/controls/atomic/wrong-a.json --out runs/partial-grade.json
python verifier/lab.py reduce atomic author/controls/atomic/wrong-a.json --case partial-batches --out runs/reduced.json
python verifier/inspector.py folio.json
```

The first command deliberately returns a nonzero exit with a contract record. The second repeatedly replays through Docker, which can take longer than a grade. For a manually supplied solution, collect it from a returned blind export and replace the patch argument. The patch format carries a schema version and a list of literal `file`, `before`, `after` strings. Every context must match once in the staged source. All edits are validated in memory before materialization. A full-source replacement is valid for a permitted file.

| Outcome | Interpretation | Operator action |
| --- | --- | --- |
| `pass` | Complete selected contract matched | Retain grade and provenance |
| `contract` | Wrong output, checkpoint, process exit or continuation | Inspect the first differing observable and minimize the trace |
| `compile` | Bounded offline build failed | Reproduce the build from the same starter |
| `resource` | Documented execution limit reached | Preserve the failing record and observed phase |
| `policy` | Patch failed admission | Review the submitted artifact and allowed paths |
| `infrastructure` | Grading environment failed | Keep the null score, correct the environment, label any rerun |

A preflight error before a grade record exists is a setup failure. Keep it in the run log and leave the corresponding slot unscored. Do not label it an application failure. Raw grade duration includes staging, compilation and all scheduled case replays, using a monotonic clock in milliseconds. It excludes image provisioning and model session time. The median is the ordinary sample median and p95 uses nearest rank. Hardware, filesystem and virtualization affect timing.

## Expected checks on main

The workflow `verify` runs the jobs `contracts` and `isolated-calibration` on pushes to main and manual dispatch. Both must succeed at the same release SHA. The fast job checks author contracts, stored measurements and the repository scan. The longer job provisions the pinned image and runs the control calibration. Actions use full commit IDs, the Python setup selects an exact version, and the subject image pins a Linux/amd64 manifest. GitHub's hosted runner, host kernel and Docker service are managed inputs whose patch versions can change. Local evidence does not establish a GitHub Actions conclusion.

Publication requires a separate owner decision. The proposed repository name is `stateful-repair-lab` under the owner's chosen GitHub account. Verify public visibility, default branch, release SHA and every job conclusion only after an authorized publication.
