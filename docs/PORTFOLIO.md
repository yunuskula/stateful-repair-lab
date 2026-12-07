# Portfolio context

An AfterQuery Software Engineering Expert evaluator can review a complete chain from a bug report to a reproducible decision. The project uses a synthetic editor written for this purpose. Its size makes the repair and the grading assumptions practical to review asynchronously. [Role description](https://experts.afterquery.com/apply/silver-software-engineer)

| Work sample | Evidence to inspect | Question it answers |
| --- | --- | --- |
| Implementation | [History](../subject/src/history.rs), [codec](../subject/src/codec.rs), [public contract](../subject/PROTOCOL.md) | Does the implementation preserve atomicity and stable semantics across process lifetimes? |
| Debugging and test design | [Histories](../author/corpus.py), [reducer](../verifier/reduce_trace.py), [raw observations](../evidence/) | Can a short trace distinguish a plausible fix from a complete one? |
| Review | [Alternative representation](../author/alternative/), [wrong repairs](../author/controls/), [allowlist](../verifier/staging.py) | Does the reviewer recognize equivalent implementations and catch unrelated regressions? |
| Asynchronous technical reporting | [Reproduction guide](REPRODUCE.md), [experiment plan](EXPERIMENT.md), [results](../evidence/RESULTS.md) | Can another person reproduce the decision and identify what has actually been evaluated? |

The owner supplied the benchmark requirements, publication boundary and portfolio objective. Codex authored the original Rust and Python code, fixtures, controls, scripts and documentation in this local session, ran the recorded checks and prepared the Git history. The role identity used in local commits identifies that tool contribution. This independent project provides work samples. It makes no claim of employment at AfterQuery, private-repository work experience, a hiring outcome or prior individual performance on this benchmark.
