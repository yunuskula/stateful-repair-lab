# A reopened session accepts an obsolete base

An editor undoes a change, saves, and closes. After reopen, a delayed write with an obsolete revision can succeed. Restore the durable optimistic clock for edits and history travel. Recovery must honor the checkpoint even when later unsaved changes existed.

Use the public example and PROTOCOL.md to reproduce the issue. Submit changes to existing Rust application sources. Preserve all other protocol behavior.
