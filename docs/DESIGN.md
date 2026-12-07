# Engineering notes

## The observable transition

A request first passes shape checks, then a base-revision check. For an edit, Rust applies the splices to a draft string in order. Only the final commit pushes the old string, clears redo and increments the clock. Travel transfers the previous document to the opposite stack and increments the same clock. A rejected command reports the unchanged state. The command loop never interprets a checkpoint as another edit.

```mermaid
flowchart LR
  frame[JSONL request] --> interface[Shape and revision checks]
  interface --> history[History transition]
  history --> splice[UTF-8 byte splice]
  interface --> codec[Checkpoint codec]
  codec <--> file[(folio.json)]
  codec <--> history
  history --> reply[Observable response]
```

The subject stores full UTF-8 document snapshots. For document bound D, history depth H and group length G, a grouped edit costs O(GD) time and O(D) transient storage. Clearing a branch drops up to H owned snapshots. Moving one snapshot during undo or redo costs amortized O(1) before response serialization. A full checkpoint costs O(HD) time and space. The small bounds make the state inspectable and keep these choices viable.

## Independent reconstruction

The Python oracle splices byte strings, validates boundaries by decoding byte prefixes and records history as immutable edges with old and new endpoints. It reconstructs its own expected state at segment boundaries. The candidate receives the **actual bytes it wrote** on the next launch. The inspector independently checks exact keys, types, bounds and chronological content of those bytes. JSON whitespace, object ordering and string escaping may differ. Every response must match, including returned text and both depths after errors. All challenge segments have at most one save. A check at segment end therefore covers each saved generation, including saves followed by unsaved mutations. Ordinary continuations also exercise multiple operations in the same process.

The shared alternative changes the application to one chronological array with a movable cursor. A fork truncates its suffix and checkpoint serialization takes two slices. Its patch spans the codec, response construction and history implementation. Every task stages this independent design against its own starter and grades it through the same executable protocol.

| Control | Intended distinction |
| --- | --- |
| Atomic A / B | Rollback only on a range error / publish an undo boundary per splice |
| Branch A / B | Pop only one redo / discard redo before validating a new edit |
| Reopen A / B | Infer revision from current history depth / accept stale travel and bypass the revision ceiling |
| Replay A / B | Retain only the next redo / keep wire order in a last-in-first-out stack |
| Mutation | Reintroduce a separate boundary, clock, request-shape or persistence regression after a correct repair |
| Policy | Attempt an edit to protected Cargo metadata |

The task-specific fail-to-pass set includes the public symptom and independently authored challenge histories. Pass-to-pass cases exercise legal round-trip, ordinary travel, malformed requests, stale edits and loss of unsaved text. Each starter must fail its public case and at least one private challenge and pass all preservation cases. Each wrong repair must compile, pass its public case and fail a challenge. Repeated references must agree on every case.

Each task's `contracts.json` freezes the exact fail-to-pass and pass-to-pass partition observed in the native starter pilot. It includes generated cases whose outcomes vary by planted defect. The report checks every starter case against that partition and the complete scheduled case list. The raw `smoke`, `p2p` and `challenge` labels describe how histories were authored. Freezing the observed partition changed no stimulus or expected response.

## Generation and reduction

Fixed-seed histories choose indices from current Unicode boundaries, revisions from the current clock and transitions from edits, grouped edits, travel, stale writes and partially invalid groups. The named cases add size and history ceilings, duplicate documents, multi-entry replay and deliberately unsaved suffixes. Seeds and release version live in each task manifest. The baseline Git object and canonical starter digest bind the task identity. Each planted patch has one causal change. There were no post-pilot task substitutions.

The reducer deletes whole restart segments and individual requests in deterministic order, replaying the candidate each time. It preserves the first differing observable field. The result is deletion-minimal under that predicate and order. It does not claim shortest possible input or automatically repair revision literals after deletion. [Actual-binary reducer test](../verifier/test_lab.py)

In the reduced partial-batch witness, the client first inserts `é`. Its next group appends `t` and then tries to splice at byte offset one, inside the original character. The wrong repair returns the expected `BOUNDARY` status, revision and history depths. Its response text is `ét`; the committed document should still be `é`. Checking the error code alone misses the leak. The fast suite reproduces the minimized requests and every published expected and observed field. [Recorded witness](../evidence/reduced-atomic.json)

## Grading boundary

A trusted operator controls the verifier checkout, its Git object database, Docker daemon and image cache. The grader reconstructs regular files from the pinned baseline commit, applies the task's plant in memory, verifies the starter digest and applies bounded exact-context edits to allowed Rust files. Staging starts afresh for every grade. Candidate paths never direct filesystem writes. The export collector rejects missing, extra, linked or modified protected inputs and ignores the local Git database and build products. Only reviewed content from allowed app files crosses the grading boundary.

Close the solver session and copy the return into an operator-owned directory before review. Admission assumes the submitted file cannot change between review and staging. The CLI checks that protected source and verifier paths in the trusted checkout match HEAD.

Build and runtime use separate nonprivileged containers. The host streams a tar archive of selected files into a size-limited tmpfs. The build returns only a bounded executable. A run receives that executable, current process input and, where appropriate, the previously observed checkpoint. Each segment has its own container. The host reads program stdout and the regular checkpoint file separately. There are no host mounts or Docker socket, no network interface beyond loopback, a read-only image root, dropped capabilities, default seccomp, no-new-privileges and process/CPU/memory limits. The verifier and corpus stay outside. The trusted daemon should use a clean CLI configuration without proxy credentials. Candidate scores originate in the host process.

| Limit | Build | Run segment |
| --- | --- | --- |
| CPU quota and process count | 1 core, 64 PIDs | 1 core, 64 PIDs |
| Memory and writable tmpfs | 768 MiB, 256 MiB | 96 MiB, 24 MiB |
| CPU seconds per process, wall seconds per exec | 100 soft, 101 hard, 120 wall | 3 soft, 4 hard, 5 wall |
| Captured streams | 256 KiB build diagnostics, 8 MiB executable | 128 KiB stdout, 16 KiB stderr, 64 KiB checkpoint |

Limits and the cgroup inspection test are executable specifications. [Runtime](../verifier/runtime.py) · [Runtime probes](../verifier/test_isolation.py)

The score is binary. Equivalent designs must match every required response, persisted state and restart continuation within the resource bounds. Elapsed time is descriptive. Contract failures, compilation errors, resource exhaustion and policy rejection are scored failures. An unavailable or failed grading environment yields a null score and an infrastructure classification. The first diagnostic locates a zero-based segment and command, or the boundary after its last command. Subsequent cases still run after ordinary state mismatches.

Finite traces cannot establish full equivalence or resist a submission written with knowledge of the corpus. This is a benchmark for reviewed application repairs. Docker shares the trusted host kernel. Filesystem crash consistency, concurrent writers, hostile runtime research and unbounded documents are outside the measured contract. Raw transport limits and invalid startup are additionally checked in the fast baseline suite. Coverage of those baseline checks is broader than the scored histories.
