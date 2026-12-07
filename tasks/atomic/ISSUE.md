# A rejected group leaves a visible prefix

A writer adds a valid splice followed by an invalid one. The client receives an error, yet a later read can see the first splice. Repair grouped edits so a rejected transaction has no observable effect and a successful one creates one undo boundary.

Use the public example and PROTOCOL.md to reproduce the issue. Submit changes to existing Rust application sources. Preserve all other protocol behavior.
