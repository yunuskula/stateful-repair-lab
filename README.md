# Stateful Repair Lab

Stateful Repair Lab is a coding-agent benchmark built around a small offline Rust editor. It tests whether a repair preserves grouped edits, undo and redo, revision checks, and checkpoint recovery across several operations. A failed edit can leave the text intact and still destroy the next redo, so the verifier checks the full observable state at every step.

## Repair tasks

| Issue | Reproduction crosses | What a smoke-only repair can miss |
| --- | --- | --- |
| [Rejected group leaks text](tasks/atomic/ISSUE.md) | Splice validation → transaction commit → undo | A later UTF-8 error or a group with multiple successful splices |
| [Redo survives a fork](tasks/branch/ISSUE.md) | History travel → new revision → divergent edit | A deeper redo branch or a rejected replacement |
| [An obsolete base works after reopen](tasks/reopen/ISSUE.md) | Checkpoint decode → revision guard → history travel | Equal stack depths reached at different revisions |
| [Saved redo cannot replay](tasks/replay/ISSUE.md) | Checkpoint order → restore → repeated redo | Correct depth with the next two documents interchanged |

Each task starts from one planted defect in a pinned starter and includes an issue brief and public smoke test. The private-to-solver histories test the reported defect and preserve unrelated behavior. [Wire contract](subject/PROTOCOL.md) · [Task manifests and case partitions](tasks/)

## Independent verifier

```mermaid
flowchart LR
  S[Pinned starter and reviewed patch] --> B[Offline build container]
  B --> R[Fresh run container for each segment]
  R --> O[Response and saved checkpoint]
  O --> C[Trusted comparison]
  T[Independent Python transition model and checkpoint inspector] --> C
  O -->|Saved bytes| N[Next segment after reopen]
  N --> C
```

The Rust editor stores document snapshots and exposes a JSONL protocol. The Python oracle models history as edges between byte strings and predicts each response and checkpoint independently. The trusted grader inspects the candidate's saved bytes and supplies those bytes to the next process. Candidate build and run containers have no network, verifier files or corpus mounts. [Architecture and scoring boundary](docs/DESIGN.md) · [Effective container limits](evidence/isolation-probe.json)

## Observed results

| Calibration control | Observed result |
| --- | --- |
| References | 12 of 12 fresh grades passed, with consistent verdicts across repeats |
| Structurally different alternative | Passed on all four starters |
| Incomplete repairs | All eight passed public smoke and failed the separate challenge corpus |
| Untouched defects and planted mutations | All eight failed the application contract |
| Disallowed file modifications | All four were rejected before compilation |

The same control verdicts were observed on Windows and in isolated Linux runs. [Linux calibration records](evidence/linux-release.jsonl) · [Windows calibration records](evidence/native-release.jsonl) · [Recomputed calibration tables](evidence/RESULTS.md)

GPT‑6.2 Sol High passed all 12 independent blind sessions, three per task. All four tasks reached the observed ceiling. The small sample describes this model configuration on this corpus. It offers limited discrimination among models that consistently solve these tasks. [Raw attempt records](evidence/sol-v1/) · [Model results and limitations](evidence/MODEL_RESULTS.md) · [Study protocol and comparability](docs/EXPERIMENT.md)

## Run locally

From a full clone with Python 3.12 and Rust 1.85.1 on PATH, run the fast contracts and verify the published measurements.

```sh
python verifier/test_lab.py
python verifier/check_evidence.py
python verifier/audit.py
```

Recompute the model study summary and tables directly from the recorded attempts.

```sh
python verifier/model_results.py evidence/sol-v1
python verifier/model_results.py evidence/sol-v1 --markdown
```

The experiment-grade path uses a local Linux/amd64 Docker daemon with cgroup v2. Fetch the pinned image once during setup. The subsequent calibration is offline.

```sh
docker pull --platform linux/amd64 rust@sha256:bf7d87666c4da6eace19e06d21bc4859c6e2a5c97a21ac273b0e082112753cf0
python verifier/test_isolation.py
python verifier/lab.py calibrate --out runs/calibration.jsonl
python verifier/report.py runs/calibration.jsonl
```

See [reproduction and failure handling](docs/REPRODUCE.md) for clean-clone commands, [offline Windows replay](docs/WINDOWS.md) for machines without Docker Desktop, [the engineering notes](docs/DESIGN.md) for the evaluation boundary, and [the wire contract](subject/PROTOCOL.md) for a runnable example.

## Repository map

| Path | Purpose |
| --- | --- |
| `subject/` | Known-good engine, locked build and vendored JSON parser |
| `tasks/` | Versioned manifests, issue briefs and public smoke commands |
| `author/` | Private-to-the-solver generator, defect seeds, reference repairs and alternative source |
| `verifier/` | Trusted staging, independent transition model, inspector, reducer and reporting |
| `experiment/` | Versioned session assignments and fixed operator prompt |
| `evidence/` | Sanitized grade records and reproducible summaries |

Original work is MIT-licensed. The vendored parser retains its own license. [Local release record](docs/RELEASE.md) · [Sources and notices](THIRD_PARTY.md) · [Portfolio context](docs/PORTFOLIO.md)
