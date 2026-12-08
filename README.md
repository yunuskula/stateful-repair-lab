# Stateful Repair Lab

Stateful Repair Lab evaluates whether a coding agent can repair a small Rust editor without changing the behavior of unrelated histories. A failed edit can leave the current text looking right and still destroy the next redo. The grader therefore compares each response, opens the actual checkpoint independently, then continues in a fresh process.

| Issue | Reproduction crosses | What a smoke-only repair can miss |
| --- | --- | --- |
| [Rejected group leaks text](tasks/atomic/ISSUE.md) | Splice validation → transaction commit → undo | A later UTF-8 error or a group with multiple successful splices |
| [Redo survives a fork](tasks/branch/ISSUE.md) | History travel → new revision → divergent edit | A deeper redo branch or a rejected replacement |
| [An obsolete base works after reopen](tasks/reopen/ISSUE.md) | Checkpoint decode → revision guard → history travel | Equal stack depths reached at different revisions |
| [Saved redo cannot replay](tasks/replay/ISSUE.md) | Checkpoint order → restore → repeated redo | Correct depth with the next two documents interchanged |

**Evidence.** Calibration distinguishes known-good references, a structurally different implementation, plausible wrong fixes, planted mutations and rejected file edits. The approved GPT‑6.2 Sol High study records independent Codex subscription sessions and isolated scores. The report gives per-task fractions, the raw records behind the tables and the limits of the small sample. [Calibration results](evidence/RESULTS.md) · [Model results](evidence/MODEL_RESULTS.md) · [Study protocol](docs/EXPERIMENT.md)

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
| `experiment/` | Proposed session assignments and fixed operator prompt |
| `evidence/` | Sanitized grade records and reproducible summaries |

Original work is MIT-licensed. The vendored parser retains its own license. [Local release record](docs/RELEASE.md) · [Sources and notices](THIRD_PARTY.md) · [Portfolio context](docs/PORTFOLIO.md)
