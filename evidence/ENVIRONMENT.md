# Measurement environment

The native records identify the actual source commit, platform, compiler, Python version, corpus, seeds, patch fingerprint and per-grade limits. They were collected serially on Windows x86-64 using the official Rust 1.85.1 GNU distribution, matching rust-mingw linker and the committed offline Cargo inputs. Each repetition receives a fresh source and target directory. The native path is reserved for reviewed author controls.

The planned isolated path pins the executable environment by the complete Linux/amd64 image manifest digest in each Docker grade. Resource limits are specified in the runtime, and the dedicated probe checks effective cgroup settings and process privileges. Building and running candidates uses no credentials or host mounts.

Measurements count grades, including intentional failures. A reference flake is a within-task difference in failure class, first failure or per-case pass vector across fresh repetitions. Infrastructure rows have a null score. No live model attempt has been collected. Missing model observations remain missing. [Raw native records](native-v1.jsonl) · [Native summary](native-v1.summary.json)
