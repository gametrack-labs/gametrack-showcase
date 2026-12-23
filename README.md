# GameTrack

[![CI](https://github.com/gametrack-labs/gametrack-showcase/actions/workflows/ci.yml/badge.svg)](https://github.com/gametrack-labs/gametrack-showcase/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-111111?style=flat-square)](./LICENSE)
[![Live Site](https://img.shields.io/badge/site-gametrack--labs.github.io-111111?style=flat-square)](https://gametrack-labs.github.io/gametrack-showcase/)
[![Platform](https://img.shields.io/badge/platform-iOS%2016.4%2B%20%7C%20iPadOS%20%7C%20Mac%20Catalyst-1F4FD8?style=flat-square)](#architecture)
[![Verification](https://img.shields.io/badge/tests-80%20unit%20%7C%208%20UI%20%7C%2014%20lint%20rules-E2231A?style=flat-square)](#verification-harness)
[![Contact](https://img.shields.io/badge/contact-humble%40humblewang.top-FFE500?style=flat-square&labelColor=111111)](mailto:humble@humblewang.top)

Cross-platform Apple productivity and study system (`iOS 16.4+`, `iPadOS`, `Mac Catalyst`, Widget extensions) paired with a deterministic agent CLI (`gt-cli`), an end-to-end encrypted multi-device sync protocol, and a headless verification harness designed for long-horizon engineering.

> **Source Availability:** Core application source code is maintained in a private repository. This repository publishes the open-source, zero-dependency **`swift-compat-lint`** static invariant linter (MIT), along with the system architecture, invariant catalog, and agent safety contracts.

---

## Quickstart: `swift-compat-lint` (MIT, Zero Dependencies)

Extracted from GameTrack's internal verification harness, `swift-compat-lint` enforces three deterministic rules on any Swift codebase targeting `iOS 16.4+` / `Mac Catalyst`:

| Rule | Category | What It Checks |
| :---: | --- | --- |
| `SC001` | `ios-compat` | Flags unguarded iOS 17+/18+ SwiftUI/Swift APIs missing an `#available` guard |
| `SC002` | `strict-weak-order` | Flags epsilon-band comparators (`if abs(a - b) > ...`) inside `sort`/`sorted` closures |
| `SC003` | `no-secrets-or-home-paths` | Flags hardcoded developer home paths and common secret token prefixes (without leaking values) |

```bash
# Install locally in editable mode with pytest
pip install -e ".[dev]"

# Run unit & CLI contract tests
pytest -v

# Scan any Swift file or directory (exit 0 = clean, 2 = violations, 1 = runtime error)
swift-compat-lint path/to/Sources --json
swift-compat-lint path/to/Sources --rules SC001,SC002
```

---

## Architecture

```mermaid
flowchart LR
    subgraph Apple["Apple Native Client (Swift / SwiftUI)"]
        UI["iOS 16.4+ / iPadOS / Mac Catalyst"]
        Ink["GTInkEngine (PDF & Ink Geometry)"]
        FSRS["FSRS-6 Scheduler"]
        Cog["GTCognitiveEngine"]
        Ext["Widget & Watch Extensions"]
    end

    subgraph Sync["E2EE Multi-Device Sync"]
        Crypto["AES-256-GCM Payload Encryption"]
        Manifest["SHA-256 Manifest (HTTP 304)"]
        Store["WebDAV / iCloud Storage"]
    end

    subgraph Agent["Agent-Facing CLI (gt-cli)"]
        R1["R1 Read-Only Explore (--json)"]
        R2["R2 Atomic Write-Back (--dry-run)"]
        R3["R3 Isolated Sandbox & Exit Codes"]
    end

    subgraph Verify["Deterministic Verification Harness"]
        Unit["80 Swift Unit / Invariant Suites"]
        UISuites["8 UI Regression Suites"]
        Lint["14-Rule Static Invariant Linter"]
        AI["Parallel Headless AI & Token Harness"]
    end

    Apple <--> Sync
    Sync <--> Agent
    Verify -. gates .-> Apple
    Verify -. gates .-> Agent
```

### Core Components

| Layer | Technology | Key Responsibilities |
| --- | --- | --- |
| **Apple Native Client** | Swift, SwiftUI, Mac Catalyst | Cross-platform UI targeting `iOS 16.4+`, Widget extensions, strict availability gating, and dual-library isolation |
| **Custom Engines** | Swift | `GTInkEngine` (handwriting & PDF zoom homothety), `FSRS-6` spaced repetition, and `GTCognitiveEngine` (longitudinal error profiling) |
| **E2EE Sync Protocol** | Swift & Python | Byte-level `AES-256-GCM` encryption, plaintext `SHA-256` manifest verification (`gametrack_manifest.json`), and incremental HTTP `304` sync |
| **Agent CLI (`gt-cli`)** | Python | Read-only entity exploration, transactional write-backs with PDF anchor preservation, workspace isolation, and structured JSON error contracts |

---

## Deterministic Agent Contract (`gt-cli`)

`gt-cli` separates observation, mutation, and isolation into explicit layers so autonomous agents can operate safely against live workspaces without corrupting user data:

- **R1 — Strictly Read-Only Exploration:** Multi-entity graph queries (`explore`, `tasks list|show`, `plan show`) emit structured `--json` and never mutate local or remote state.
- **R2 — Safe Transactional Write-Back:** Mutations require explicit validation, preserve inline PDF/card anchors, check timeline conflicts, and support `--dry-run` preflight previews before atomic commits.
- **R3 — Environment Isolation:** Top-level overrides (`--workspace`, `--local-dir`, `--config`, `--cache-dir`, `--persona-path`) isolate automated test and agent runs from production profiles.

### Exit Code Contract

| Code | Meaning | Output Contract |
| :---: | --- | --- |
| `0` | Success (or `--help` / `--version`) | Structured JSON on `stdout` when `--json` is passed |
| `1` | Runtime error (network, crypto, IO, missing workspace) | Structured JSON error object on `stderr`, zero tracebacks |
| `2` | Validation, conflict, anchor-loss, or ambiguous target error | Structured JSON error object on `stderr`, zero tracebacks |
| `3` | Preflight handoff conflict (read-only check completed) | Field-level conflict report on `stdout` |

---

## Verification Harness

Rather than relying on prose checklists, architectural invariants are shifted left into fast, deterministic checks:

```bash
# Static architectural & compatibility invariants (14 rules)
python3 scripts/lint_gametrack_invariants.py

# Parallel headless AI & prompt regression runner (no simulator required)
python3 scripts/check_study_ai.py
```

`check_study_ai.py` executes five checks in parallel without calling live external APIs or booting simulators:

1. `scripts/lint_gametrack_invariants.py` — Static architectural & compatibility checks
2. `scripts/tests/test_ai_memory_rag_prompts.py` — Prompt construction & RAG regression checks
3. `scripts/tests/test_pdf_night_socratic_and_persistence.py` — Session continuity & persistence invariants
4. `scripts/tests/test_pdf_cards_panel_consistency.py` — UI/state panel consistency checks
5. `scripts/tests/benchmark_ai_tokens.py` — Deterministic prompt/context token budget benchmarks

### 14 Static Invariant Rules (`lint_gametrack_invariants.py`)

| # | Rule | What It Prevents |
| :---: | --- | --- |
| 1 | `ios164_api_compatibility` | Unguarded iOS 17+/18+ SwiftUI APIs breaking iOS 16.4+ / Catalyst builds |
| 2 | `two_library_separation` | Cross-library coupling between isolated note/question stores |
| 3 | `navigation_and_tab_contract` | Broken navigation/tab invariants across compact and desktop layouts |
| 4 | `pdf_reader_paper_backdrop` | Reader surface regressions violating paper-backdrop rules |
| 5 | `no_secrets_or_personal_paths` | Hardcoded credentials, tokens, or machine-specific filesystem paths |
| 6 | `runtime_prompt_bundle` | Missing or drifted runtime prompt assets |
| 7 | `backup_component_completeness` | New persistent stores omitted from E2EE backup/restore bundles |
| 8 | `ink_zoom_homothety` | Non-homothetic ink stroke scaling across PDF zoom transforms |
| 9 | `pdf_document_picker_contract` | Unsafe or inconsistent PDF document import/picker contracts |
| 10 | `strict_weak_order_sorters` | Comparator bugs violating strict weak ordering (`sort` crashes/instability) |
| 11 | `shared_notebook_chrome` | Divergent chrome/controls across shared notebook views |
| 12 | `study_material_source` | Unattributed or invalid material source references |
| 13 | `planning_board_placement` | Invalid coordinate/slot placement on the planning board |
| 14 | `pdf_library_ownership` | Ambiguous ownership or dangling references inside PDF libraries |

### Test Suite Coverage

- **`GameTrackTests` (80 suites):** `FSRS-6` math, Swift–Python E2EE wire parity, sync conflict policy, ink geometry, cognitive profiling, planning board placement, and architectural invariants.
- **`GameTrackUITests` (8 suites):** End-to-end navigation, layout, and interaction regressions.

---

## Research Focus

We are interested in evaluating long-horizon autonomous software engineering where agents must preserve **cross-layer invariants** across SwiftUI/Catalyst UI, PDF/ink geometry, `FSRS-6` state integrity, dual-library boundaries, and Swift–Python wire-format parity — verified automatically with deterministic pass/fail harnesses.

## Links & Contact

- **Showcase Website:** https://gametrack-labs.github.io/gametrack-showcase/
- **Organization:** https://github.com/gametrack-labs
- **Email:** [humble@humblewang.top](mailto:humble@humblewang.top)
