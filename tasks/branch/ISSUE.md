# Redo survives a committed branch

After undoing a group and typing a replacement, redo can still reach an abandoned edit. Restore branching semantics, including grouped edits and failed writes. The optimistic revision must identify every successful transition along the new branch.

Use the public example and PROTOCOL.md to reproduce the issue. Submit changes to existing Rust application sources. Preserve all other protocol behavior.
