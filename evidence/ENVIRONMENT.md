# Measurement environment

The native records identify the actual source commit, platform, compiler, Python version, corpus, seeds, patch fingerprint and per-grade limits. They were collected serially on Windows x86-64 using the official Rust 1.85.1 GNU distribution, matching rust-mingw linker and the committed offline Cargo inputs. Each repetition receives a fresh source and target directory. The native path is reserved for reviewed author controls.

The isolated path pins the executable environment by the complete Linux/amd64 image manifest digest in each Docker grade. The local host used QEMU with WHPX, a one-vCPU Alpine guest, Docker and an offline, loopback-only provisioning mirror. The guest had no network adapter. Resource limits were checked against actual cgroup settings and process privileges. Selected host measurements and the kernel probe are preserved separately. [Environment and effective controls](isolation-probe.json)

Measurements count grades, including intentional failures. A reference flake is a within-task difference in failure class, first failure or per-case pass vector across fresh repetitions. Infrastructure rows have a null score. Missing model observations remain missing. [Raw native records](native-release.jsonl) · [Model study status](model-status.json)

The initial native and container pilots are retained with their own source revisions and timing observations. They established the case partition and exposed host provisioning requirements. A pilot VM and clean-clone checks briefly shared the Windows host. Timing distributions are descriptive and should not be used to rank implementations. [Native pilot](pilots/native-v1.jsonl) · [Linux pilot](pilots/linux-pilot.jsonl) · [Setup and review observations](provisioning.json)
