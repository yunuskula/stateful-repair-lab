# Sources and licenses

The Rust subject, verifier, synthetic texts, repairs and documentation were written for this project. Original files use the root MIT license. The parser under `subject/vendor/json/src` is the unmodified source of Maciej Hirsz's json-rust 0.12.4. This distribution uses the upstream Apache-2.0 licensing option. Its license is adjacent to the source. The minimal Cargo manifest omits upstream packaging metadata. The registry archive SHA-256 is `078e285eafdfb6c4b434e0d31e8cfcb5115b651496faca5749b88fafd4f23bfd`. [Crate release](https://crates.io/crates/json/0.12.4) · [Source](https://github.com/maciejhirsz/json-rust)

The project brief credits Chipontix stateful-agent-bench for cross-module histories and intermediate-state checks and Seatclaim Bench for single-module control calibration. These are design influences supplied by the owner. No upstream fixtures, patches, scores or model traces were imported. The performance of those projects is outside this evaluation. [Chipontix stateful-agent-bench](https://github.com/chipontix/stateful-agent-bench)

Build inputs use the official Rust toolchain and Docker Official Image. The verifier uses the Python standard library, Git and the Docker CLI. [Rust release](https://github.com/rust-lang/rust/releases/tag/1.85.1) · [Rust image](https://hub.docker.com/_/rust)
