# Folio protocol v1

Start `folio` in a private session directory. With no `folio.json` the document is empty at revision zero. A process reads one UTF-8 JSON array per line. Each response is one JSON object with exactly `status`, `text`, `rev`, `undo` and `redo`. The last two fields are stack depths. Read every response, including the state returned with an error.

| Request | Effect |
| --- | --- |
| `["read"]` | Return current state. |
| `["edit",base,[[start,end,insert],…]]` | Commit one group and advance once. Each splice replaces a half-open UTF-8 byte range in the preceding intermediate document. |
| `["undo",base]` | Move to the previous group boundary and advance once. |
| `["redo",base]` | Reapply the next undone group and advance once. |
| `["checkpoint"]` | Replace the session checkpoint and retain the current revision. |

An edit with identical resulting text still commits. A successful edit discards the whole redo branch. Errors leave the document, both history stacks, revision and last checkpoint intact. A checkpoint includes the whole reachable branch. Reopening starts a new process in the same session and discards changes since the last successful checkpoint.

## Validation order

1. Check the entire request shape. An unknown operation, malformed JSON, wrong arity or type, or a group outside 1–8 splices returns `COMMAND`. The v1 numeric wire domain uses unsigned decimal integer tokens through 4294967295. Inputs with duplicate JSON keys, noncanonical numeric spellings, or unpaired surrogates are outside the interoperability domain.
2. For a mutation, reject a mismatched base with `STALE`, then revision 65535 with `LIMIT`.
3. For each splice, reject inverted or out-of-bounds indices with `RANGE`, then interior UTF-8 boundaries with `BOUNDARY`, then an intermediate document longer than 256 bytes with `SIZE`. Reject a valid group at undo depth 32 with `LIMIT`. Discard every intermediate change on failure.
4. Travel with an empty source returns `NO_UNDO` or `NO_REDO`. Successful operations return `OK`. Checkpoint write failure returns `IO`.

## Disk contract

The complete JSON object has five keys. For example, after inserting a letter, undoing it and saving, the object is `{"format":1,"text":"","rev":2,"undo":[],"redo":["a"]}`. Undo lists snapshots oldest first. Redo lists them in future playback order, next first. Preserve duplicate snapshots. Whitespace, key order and equivalent JSON string escapes are immaterial. The checkpoint must be UTF-8, at most 65536 bytes, contain valid field types and document sizes, and satisfy `undo.length + redo.length <= min(rev,32)`. A missing file is a new session. Invalid checkpoints terminate startup with exit 2 before any response. Saving uses same-directory replacement. Concurrent writers and power-loss durability are outside v1.

## Transport bounds

A session accepts at most 64 requests of at most 4096 bytes each, excluding LF. EOF terminates the last line. Oversized frames and a 65th request terminate with exit 2 after preceding complete responses. Valid session EOF exits 0. Each response fits 2048 bytes including LF. The replay harness also bounds process output, CPU, memory and wall time. Only functional equivalence earns credit.
