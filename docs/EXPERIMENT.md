# Manual model study

The owner authorized the registered study on 8 December 2026 using the existing Codex subscription. The signed-in Codex catalog, including hidden entries, omitted the registered model. The preflight made no inference request and all slots remain pending. A model change requires a separately approved protocol revision. [Model preflight](../evidence/model-preflight.json) · [Attempt counts](../evidence/model-status.json)

| Registered condition | Budget |
| --- | --- |
| OpenAI Codex model and reasoning | `gpt-5.3-codex`, high |
| Independent attempts | Three per task in the order frozen in the plan, twelve total |
| Session budget | Twenty minutes from initial prompt, one session at a time, four hours total |
| Human intervention | One fixed prompt, no hints, feedback or retries within a slot |
| Tools | Fresh local workspace, shell, editor, Git, pinned offline Rust, public smoke |
| Cost | Existing Codex subscription quota only. Paid API calls and additional credits are excluded. |

Confirm the actual model ID, reasoning setting, harness version and availability in the signed-in client before opening a slot. Freeze a single harness build and the same permissions on all slots. Record token counts only if the client reports them. Enforce the session wall limit even when client-side token caps are unavailable. [Frozen allocation](../experiment/plan.json) · [Codex model-list documentation](https://learn.chatgpt.com/docs/app-server#list-models-modellist)

## Blind workspace

1. The operator uses a trusted full checkout to export a starter. Transfer **only** the contents of the newly created folder into a fresh OS workspace. Give the solver a clean chat and a fresh Git history, if Git is desired. The solver must have no path to the author checkout, conversation history, unrelated repositories, network search, connector tools or previous answers. A subdirectory of the author repository visible from the same shell is insufficient.
2. Supply the exact prompt from `experiment/PROMPT.txt`. The folder contains only build inputs, application source, the issue, protocol and the public smoke runner with expected responses. The operator records elapsed time, model display and exact ID, reasoning, client version, and available usage. Stop at submission or time limit. At timeout, collect the final on-disk changes, including an empty patch when appropriate.
3. Return the changed folder to the trusted operator, collect the bounded patch, review it, then grade outside the solver environment. The solver never sees the grade. Keep each reviewed patch alongside its private slot metadata for audit. Publish sanitized records only. Unexpected harness failures retain a null score and their original row. Any later regrade is a separately identified observation.

```sh
python verifier/lab.py export atomic blind/slot-01
# In the separately provisioned solver workspace
cargo build --offline --locked
python smoke.py target/debug/folio
# In the trusted checkout after the session
python verifier/lab.py collect atomic returned/slot-01 runs/slot-01.patch.json
python verifier/experiment.py record runs/manual-v1 --slot 1 --patch runs/slot-01.patch.json --model-id gpt-5.3-codex --reasoning high --codex-version ACTUAL_VERSION --elapsed-s ACTUAL_SECONDS
python verifier/experiment.py report runs/manual-v1
```

On Windows the executable is `target/debug/folio.exe`. Use `--input-tokens` and `--output-tokens` only for reported values. Each record carries task and corpus versions, prompt and issue digests, configuration, patch digest, source revision, numeric limits, elapsed units, class and binary score. The record command reads the actual isolated grade.

On the Windows host with the prepared offline cache, append `--windows-cache ../.lab-tools` to the record command. It sends the reviewed patch to a fresh Linux VM and validates the returned grade's task, source and patch identity. Keep the trusted checkout on main when using the VM bundle path.

Report per-task passed/scored and attempted counts, infrastructure events and unfilled slots. With small samples, compare fractions descriptively. Report all-success or all-failure conditions as ceiling or floor observations. No pass@k estimate is specified. The control cohort supplies no estimate of model difficulty. A second configuration requires another approved matched plan.

After an authorized study starts, an allocated slot that cannot be opened may be recorded with `python verifier/experiment.py skip runs/manual-v1 --slot SLOT --reason quota`. The report counts a skipped slot separately from an attempted session with an infrastructure error. Unopened slots stay pending until the operator records a disposition. The first recorded attempt fixes the trusted checkout revision and Codex build for subsequent submissions.

## Release changes what “held out” means

The author checkout includes control answers and seeded histories for reproducibility. They are private to each blind export. Once this repository is public, v1 becomes an exposed suite. A fresh study after exposure needs a separately versioned private run set with independently composed histories, frozen digests, renewed controls and pre-run calibration. Fresh chats alone do not establish freedom from training or retrieval contamination. Do not reuse the same released set and label it unseen.
