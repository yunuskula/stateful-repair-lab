# Local release record

The local tag `v1.0.0` identifies the delivery tree. The tag `subject-v1.0.0` pins the original working editor. The tag `harness-v1.0.0` pins the grading implementation used for the clean Windows replication. Each raw cohort also records the exact source commit that produced it. Later commits preserve evidence, improve the Windows transport and document the manual study. The seeded defects and wire contract are unchanged across the pilots.

| Gate | Local evidence |
| --- | --- |
| Untouched starters fail their assigned cases and preserve existing behavior | [Exact per-task partitions](../tasks/) and [release grades](../evidence/linux-release.jsonl) |
| References repeat consistently, different valid designs pass, plausible wrong repairs fail beyond smoke | [Recomputed tables](../evidence/RESULTS.md) and [isolated summary](../evidence/linux-release.summary.json) |
| Fresh staged app builds and runs with enforced limits, no network or host mounts | [Runtime probe](../evidence/isolation-probe.json) and [trusted boundary](DESIGN.md) |
| Returned source can be collected, reviewed and scored through the same isolated protocol | [Actual author alternative returned through the manual patch path](../evidence/returned-alternative.json) |
| Prefix comparison catches a bug even when the reported error and revision match | [Minimized actual trace](../evidence/reduced-atomic.json) |
| Fast checks, evidence recomputation, history scan, workflow lint and Git integrity | [Clean-clone outcomes](../evidence/clean-clone-checks.json) |
| Blind model sessions, outcomes, limits and operator instructions | [Study protocol](EXPERIMENT.md) and [model results](../evidence/MODEL_RESULTS.md) |

Inspect the commit, scope and remote configuration locally.

```sh
git rev-list -n 1 v1.0.0
git log --oneline --decorate subject-v1.0.0..v1.0.0
git diff --stat subject-v1.0.0..v1.0.0
git status --short --branch
git remote -v
```

The clean-clone checks used a new independent Git object database. The Windows release path also started a second clone inside a networkless Linux guest, verified the pinned image content and graded in fresh workspaces. Grade distributions cover the controls that reached grading. Setup failures and the interrupted console replication are documented separately. The release paths and commands are available in the [standard reproduction guide](REPRODUCE.md) and [Windows cache guide](WINDOWS.md).

## Review boundaries

The scanner checks the tracked index and worktree, every reachable commit and blob, and recognized nested archives. The recursive compressed-evidence test uses synthetic data. Pattern matching cannot establish the absence of every possible secret. The audit retains the project's reserved author-role identity and the exact upstream license containing its public copyright contact. No personal machine path or owner account identifier belongs in a released fixture or result. [Read-only audit implementation](../verifier/audit.py)

The corpus is finite and all public release assets become exposed to future solvers. Only a separately frozen unseen set supports a new blind claim after publication. Reference controls reach the ceiling by construction. The live study estimates observed fractions for a single configuration and small task samples. The evaluation does not cover concurrent writers or power-loss recovery. [Model results and limitations](../evidence/MODEL_RESULTS.md)

## Publication handoff

The proposed GitHub remote is `<owner>/stateful-repair-lab`. The local delivery has no configured remote. Publication requires separate owner approval. After publication, check public visibility, default branch `main`, its exact SHA and the `verify` workflow's `contracts` and `isolated-calibration` conclusions at that SHA. Report failed, skipped and cancelled jobs explicitly. At local handoff those remote jobs are unexecuted. [Workflow definition](../.github/workflows/verify.yml)
