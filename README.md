# GameTrack

Cross-platform Apple productivity and study system (`iOS 16.4+`, `iPadOS`, `Mac Catalyst`, Widget extensions) paired with a deterministic agent CLI (`gt-cli`) and an end-to-end encrypted multi-device sync protocol.

> Note: Core application source code is maintained in a private repository. This repository documents the system architecture, deterministic verification harness, and agent-safety contracts.

## Architecture Overview

- **Apple Native Client (`Swift` / `SwiftUI` / `Mac Catalyst`)**
  - Targets `iOS 16.4+`, `iPadOS`, and `Mac Catalyst` with shared extensions.
  - Custom handwriting and PDF annotation engine (`GTInkEngine`) with zoom homothety invariants.
  - Spaced-repetition scheduling (`FSRS-6`) and longitudinal cognitive error profiling (`GTCognitiveEngine`).
  - Dual-library separation isolating distinct study corpora and note/question links.

- **End-to-End Encrypted Sync Protocol**
  - Byte-level `AES-256-GCM` E2EE compatible across Swift and Python clients.
  - Plaintext `SHA-256` manifest integrity checks (`gametrack_manifest.json`).
  - Incremental `304` sync over WebDAV / iCloud.

- **Agent-Facing CLI (`gt-cli`)**
  - Strictly read-only multi-dimensional exploration commands (`--json`).
  - Safe write-back commands with `--dry-run`, atomic transactions, PDF anchor preservation, and timeline conflict detection.
  - Isolated execution via explicit workspace/config/cache overrides (`--workspace`, `--local-dir`, `--config`, `--cache-dir`).
  - Deterministic exit codes (`0` success, `1` runtime/IO/network/crypto, `2` validation/conflict/missing target, `3` handoff preflight conflict) and structured JSON errors on `stderr` with no tracebacks.

## Verification Harness

| Layer | Suite | Purpose |
| --- | --- | --- |
| Unit & Invariants | 80 Swift test suites (`GameTrackTests`) | Core scheduling (`FSRS-6`), E2EE wire parity, ink geometry, sync conflict policies, cognitive profiling |
| UI Regression | 8 UI test suites (`GameTrackUITests`) | Cross-screen layout, navigation, and interaction verification |
| Static Architecture Linter | `lint_gametrack_invariants.py` (14 rules) | iOS 16.4+ compatibility guards, dual-library isolation, strict weak ordering, backup completeness, ink zoom homothety, no hardcoded secrets/personal paths |
| Headless AI Harness | `check_study_ai.py` | Parallel no-simulator runner executing lint, prompt regression tests, persistence consistency tests, and token benchmarks |

## Contact

- Web: https://humblewang.top
- Email: `humble@humblewang.top`
