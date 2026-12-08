# GPT-6.2 Sol High · sol-v1

The table describes independent Codex subscription attempts under the approved blind protocol. The verifier compares intermediate responses, normalized checkpoints and restart continuations.

| Task | Attempted | Passed / scored | Pass fraction | Infrastructure |
| --- | ---: | ---: | ---: | ---: |
| atomic | 3 | 3 / 3 | 100.0% | 0 |
| branch | 3 | 3 / 3 | 100.0% | 0 |
| reopen | 3 | 3 / 3 | 100.0% | 0 |
| replay | 3 | 3 / 3 | 100.0% | 0 |

12 of 12 scored attempts passed. The study recorded 12 distinct model sessions, 0 skipped slots and 0 pending slots. [Raw attempt records](sol-v1/) · [Computed summary](sol-v1-study.json)

| Slot | Task | Session (s) | Input tokens | Output tokens | Score | Outcome |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| [01](sol-v1/slot-01.json) | atomic | 64.813 | 156040 | 1246 | 1 | pass |
| [02](sol-v1/slot-02.json) | branch | 62.860 | 102789 | 924 | 1 | pass |
| [03](sol-v1/slot-03.json) | reopen | 74.422 | 137625 | 1237 | 1 | pass |
| [04](sol-v1/slot-04.json) | replay | 61.453 | 117723 | 1172 | 1 | pass |
| [05](sol-v1/slot-05.json) | replay | 96.172 | 179636 | 1508 | 1 | pass |
| [06](sol-v1/slot-06.json) | reopen | 51.141 | 116122 | 940 | 1 | pass |
| [07](sol-v1/slot-07.json) | branch | 47.672 | 118616 | 1042 | 1 | pass |
| [08](sol-v1/slot-08.json) | atomic | 45.437 | 135434 | 951 | 1 | pass |
| [09](sol-v1/slot-09.json) | branch | 43.047 | 109077 | 977 | 1 | pass |
| [10](sol-v1/slot-10.json) | atomic | 56.218 | 117318 | 1143 | 1 | pass |
| [11](sol-v1/slot-11.json) | replay | 49.188 | 119137 | 951 | 1 | pass |
| [12](sol-v1/slot-12.json) | reopen | 48.766 | 97838 | 1076 | 1 | pass |

Model session duration had a median of 53.680 seconds. Timings exclude candidate grading. Reported input tokens include cached tokens where the service reports them. [Raw records](sol-v1/) · [Computed summary](sol-v1-study.json)

Codex CLI `0.174.0-alpha.17` ran the sessions with a 1200-second wall limit. The isolated grader used source `f436dfd63f9f190aec69b3784c50d27334c22ed4`. [Computed summary](sol-v1-study.json)

| Task | Files changed in collected patches | Attempts |
| --- | --- | ---: |
| atomic | `src/history.rs` | 3 |
| branch | `src/history.rs` | 3 |
| reopen | `src/codec.rs` | 3 |
| replay | `src/codec.rs` | 3 |

File counts describe patch scope. The test traces cross module boundaries, while the number of files changed cannot measure which modules the solver understood. [Raw attempt records](sol-v1/)

1 model submission was graded after an initial transport failure. The identical saved patch was replayed without opening another model session. [Original and recovery observations](sol-v1/grade-recovery/)

## Interpretation

Fractions use scored attempts as their denominator. Infrastructure outcomes remain visible and are excluded from that denominator. The samples are small and describe this configuration and corpus. The study used one model and reasoning setting.
The observed scores reached the ceiling on atomic, branch, reopen, replay. Those tasks provide limited discrimination among solvers that routinely satisfy the contract.
The results carry no cross-model ranking or pass-at-k estimate. After public exposure, a new blind study requires a separately frozen private test set. [Protocol](../docs/EXPERIMENT.md)
