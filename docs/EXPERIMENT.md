# Model study

The owner authorized GPT‑6.2 Sol High after the signed-in Codex catalog omitted the original GPT‑5.3‑Codex condition. The revised registration preserves the task assignment, corpus, budgets and public prompt. The original preflight produced no model attempts. [Approved registration](../experiment/sol-v1.json) · [Original registration](../experiment/plan.json) · [Original preflight](../evidence/model-preflight.json)

| Registered condition | Budget |
| --- | --- |
| OpenAI Codex model and reasoning | `gpt-6.2-sol`, high |
| Independent attempts | Three per task in the order frozen in the plan, twelve total |
| Session budget | Twenty minutes from initial prompt, one session at a time, four hours total |
| Human intervention | One fixed prompt, no hints, feedback or retries within a slot |
| Tools | Fresh local workspace, shell, editor, Git, pinned offline Rust, public smoke |
| Cost | Existing Codex subscription quota only. Paid API calls and additional credits are excluded. |

Confirm the actual model ID, reasoning setting, harness version and availability in the signed-in client before opening a slot. Freeze a single harness build and the same permissions on all slots. Record token counts only if the client reports them. Enforce the session wall limit even when client-side token caps are unavailable. [Codex model-list documentation](https://learn.chatgpt.com/docs/app-server#list-models-modellist)

## Windows subscription runner

Each slot initializes its own local Codex App Server process and starts one ephemeral root thread with the explicit model and reasoning setting. The operator uses a newly exported starter with local Git initialized and no prior commits. The server must confirm ChatGPT authentication, ordinary included usage and the absence of extra credits before model generation. The runner verifies the effective thread settings and requires MCP entries to be disabled.

Before the prompt is sent, a standalone command uses the same named Windows MXC profile to demonstrate editable starter files, offline build, the expected failing public smoke, and denied access to the author controls, corpus, verifier, Codex history and a prior record. The profile denies access outside the starter and explicitly grants reads to the toolchain and shell runtime. The command also probes outbound connectivity. Connectors, browser tools, memories, hooks and host skill discovery are disabled. The runner rejects escalations and other server requests. The operator keeps the author tree and each returned workspace outside all subsequent solver roots.

```powershell
python verifier/codex_study.py --cache ../.lab-tools --run-dir runs/sol-v1 --first 1 --last 1
# After checking the first slot's preflight, actual events and grade
python verifier/codex_study.py --cache ../.lab-tools --run-dir runs/sol-v1 --first 2 --last 12 --defer-grade
python ops/batch_grade.py --cache ../.lab-tools --run-dir runs/sol-v1 --out runs/sol-v1/isolated-batch 2 3 4 5 6 7 8 9 10 11 12
python ops/assemble_study.py --run-dir runs/sol-v1 --batch runs/sol-v1/isolated-batch
python verifier/check_evidence.py
```

The operator keeps full event streams and returned patches under the ignored run folder. Session identities are hashed in release records. The records contain the starter task version, prompt and issue digests, harness version, observed model and reasoning, elapsed time, score, outcome and any reported token counts. An interrupted grading environment remains visible as an infrastructure outcome with a null score. A replay of the identical patch is a separate grading observation for the same model attempt. Pass its grade file to the assembler with `--recovery SLOT GRADE_FILE`. The timeout freezes the available submission and the verifier grades what the model saved before its deadline.

The batch guest amortizes image provisioning across submitted patches. Each invocation of the frozen grader still stages from the pinned starter and creates fresh build and run containers. The Windows bootstrap waits for short, acknowledged serial commands before launching the guest script. The host checkpoints each grade and compares the checkpoint to the returned result disk. [Observed results](../evidence/MODEL_RESULTS.md) · [Batch runtime probe](../evidence/sol-v1/grading-runtime.json)

## Scoring comparability and raw evidence

Every scored submission, including the replay of the first saved patch, used verifier source `f436dfd63f9f190aec69b3784c50d27334c22ed4`, the same Rust image digest and the same task case schedule. The study's task manifests, starter sources, corpus, oracle, checkpoint inspector, grading rules and container runtime match the isolated release calibration. Between that calibration and the study, the grader entry point lost unused imports and the staging guard gained a check for uncommitted changes under `ops/`. Neither change alters application observations, accepted patches or scores.

During the study, recovery changed the Windows guest bootstrap from a long serial command to short acknowledged commands. The batch runner subsequently shared image provisioning across the remaining patches. Each patch still entered the frozen verifier through a separate grade invocation with fresh build and run containers. The first transport failure remains a grading observation. Its successful replay used the identical saved patch, and no model session was repeated. Transport timestamps and provisioning time are outside the model session measurements. [Original failure and recovered grade](../evidence/sol-v1/grade-recovery/) · [Frozen calibration source and model records](../evidence/sol-v1-study.json)

Publication review compared the local event stream, frozen prompt, startup and isolation receipts, patch digests and returned grades for every attempt. Complete event streams contain host-local paths and stay in the operator's ignored run directory. The repository contains sanitized records with hashed session identifiers and event-stream digests. [Sanitized attempt records](../evidence/sol-v1/)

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
python verifier/experiment.py record runs/manual-sol --slot 1 --patch runs/slot-01.patch.json --model-id gpt-6.2-sol --reasoning high --codex-version ACTUAL_VERSION --elapsed-s ACTUAL_SECONDS
python verifier/experiment.py report runs/manual-sol
```

On Windows the executable is `target/debug/folio.exe`. Use `--input-tokens` and `--output-tokens` only for reported values. Each record carries task and corpus versions, prompt and issue digests, configuration, patch digest, source revision, numeric limits, elapsed units, class and binary score. The record command reads the actual isolated grade.

On the Windows host with the prepared offline cache, append `--windows-cache ../.lab-tools` to the record command. It sends the reviewed patch to a fresh Linux VM and validates the returned grade's task, source and patch identity. Keep the trusted checkout on main when using the VM bundle path.

Report per-task passed/scored and attempted counts, infrastructure events and unfilled slots. With small samples, compare fractions descriptively. Report all-success or all-failure conditions as ceiling or floor observations. No pass@k estimate is specified. The control cohort supplies no estimate of model difficulty. A second configuration requires another approved matched plan.

After an authorized study starts, an allocated slot that cannot be opened may be recorded with `python verifier/experiment.py skip runs/manual-sol --slot SLOT --reason quota`. The report counts a skipped slot separately from an attempted session with an infrastructure error. Unopened slots stay pending until the operator records a disposition. The first recorded attempt fixes the trusted checkout revision and Codex build for subsequent submissions.

## Release changes what “held out” means

The author checkout includes control answers and seeded histories for reproducibility. They are private to each blind export. Once this repository is public, v1 becomes an exposed suite. A fresh study after exposure needs a separately versioned private run set with independently composed histories, frozen digests, renewed controls and pre-run calibration. Fresh chats alone do not establish freedom from training or retrieval contamination. Do not reuse the same released set and label it unseen.
