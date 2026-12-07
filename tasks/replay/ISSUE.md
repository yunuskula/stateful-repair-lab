# Checkpoint playback loses pending redo

A reopened editor cannot reapply an undone group even though redo worked before closing. Preserve pending history across the codec boundary, including its playback order, duplicate text states and subsequent branching.

Use the public example and PROTOCOL.md to reproduce the issue. Submit changes to existing Rust application sources. Preserve all other protocol behavior.
