# Calibration observations

Each row in the raw data is a fresh grade of a declared author control. A score of one means all selected cases passed. Intentional rejections count as successful calibration checks.

## Isolated Linux containers

Source `0aea29a10068bb8ca7c4003040049279b44d748a`. [Raw grades](linux-release.jsonl) · [Computed summary](linux-release.summary.json)

| Task | Accepted | Contract failures | Policy rejections | Infrastructure |
| --- | ---: | ---: | ---: | ---: |
| atomic | 4 | 4 | 1 | 0 |
| branch | 4 | 4 | 1 | 0 |
| reopen | 4 | 4 | 1 | 0 |
| replay | 4 | 4 | 1 | 0 |

All 8 wrong repairs passed public smoke. The alternative passed on 4 starters. The 12 fresh reference grades produced 0 tasks with inconsistent outcomes. [Raw grades](linux-release.jsonl) · [Computed summary](linux-release.summary.json)

| Grade duration (ms) | n | Min | Median | p95 | Max |
| --- | ---: | ---: | ---: | ---: | ---: |
| all | 36 | 1 | 20581 | 24969 | 26718 |
| reference | 12 | 20761 | 21497 | 26718 | 26718 |

Median uses the middle observation or the mean of the two middle observations. The p95 uses nearest rank. Times include fresh staging, compilation and replay. [Raw grades](linux-release.jsonl) · [Computed summary](linux-release.summary.json)

| Task | Wrong control | First failing case | Observable |
| --- | --- | --- | --- |
| atomic | wrong-a | partial-batches | text |
| atomic | wrong-b | group-boundary | undo |
| branch | wrong-a | redo-history-suppression | redo |
| branch | wrong-b | rejected-fork | redo |
| reopen | wrong-a | revision-ceiling | rev |
| reopen | wrong-b | revision-ceiling | status |
| replay | wrong-a | snapshot-round-trip | redo |
| replay | wrong-b | snapshot-round-trip | text |

Repetitions, all case verdicts, partial failures and patch digests are available per grade. [Raw grades](linux-release.jsonl) · [Computed summary](linux-release.summary.json)

## Native author controls

Source `447716e9bc60174382d983a2c9aedf5deea6b4cb`. [Raw grades](native-release.jsonl) · [Computed summary](native-release.summary.json)

| Task | Accepted | Contract failures | Policy rejections | Infrastructure |
| --- | ---: | ---: | ---: | ---: |
| atomic | 4 | 4 | 1 | 0 |
| branch | 4 | 4 | 1 | 0 |
| reopen | 4 | 4 | 1 | 0 |
| replay | 4 | 4 | 1 | 0 |

All 8 wrong repairs passed public smoke. The alternative passed on 4 starters. The 12 fresh reference grades produced 0 tasks with inconsistent outcomes. [Raw grades](native-release.jsonl) · [Computed summary](native-release.summary.json)

| Grade duration (ms) | n | Min | Median | p95 | Max |
| --- | ---: | ---: | ---: | ---: | ---: |
| all | 36 | 31 | 2320 | 2532 | 2593 |
| reference | 12 | 2297 | 2367 | 2532 | 2532 |

Median uses the middle observation or the mean of the two middle observations. The p95 uses nearest rank. Times include fresh staging, compilation and replay. [Raw grades](native-release.jsonl) · [Computed summary](native-release.summary.json)

| Task | Wrong control | First failing case | Observable |
| --- | --- | --- | --- |
| atomic | wrong-a | partial-batches | text |
| atomic | wrong-b | group-boundary | undo |
| branch | wrong-a | redo-history-suppression | redo |
| branch | wrong-b | rejected-fork | redo |
| reopen | wrong-a | revision-ceiling | rev |
| reopen | wrong-b | revision-ceiling | status |
| replay | wrong-a | snapshot-round-trip | redo |
| replay | wrong-b | snapshot-round-trip | text |

Repetitions, all case verdicts, partial failures and patch digests are available per grade. [Raw grades](native-release.jsonl) · [Computed summary](native-release.summary.json)

## Interpretation

A smoke-only evaluation would accept each of the deliberately incomplete repairs listed above. The head-to-head controls establish discrimination on these finite histories. The positive controls saturate the suite by design. The subscription study records observed model scores alongside its own protocol and limitations. [Model results](MODEL_RESULTS.md) · [Study protocol](../docs/EXPERIMENT.md)
