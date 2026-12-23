<p align="center">
  <img src="./assets/icon.png" width="76" height="76" alt="GameTrack icon" />
</p>

<h1 align="center">GameTrack</h1>

<p align="center">
  <strong>The whole study day, in one native Apple app — backed by an E2EE sync protocol, an agent-facing CLI, and deterministic verification.</strong>
</p>

<p align="center">
  <strong>English</strong> · <a href="./README.zh-CN.md">简体中文</a>
</p>

<p align="center">
  <a href="https://github.com/gametrack-labs/gametrack-showcase/actions/workflows/ci.yml"><img src="https://github.com/gametrack-labs/gametrack-showcase/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
  <a href="./LICENSE"><img src="https://img.shields.io/badge/license-MIT-111111?style=flat-square" alt="License: MIT" /></a>
  <a href="https://gametrack-labs.github.io/gametrack-showcase/"><img src="https://img.shields.io/badge/site-gametrack--labs.github.io-111111?style=flat-square" alt="Live Site" /></a>
  <img src="https://img.shields.io/badge/platform-iOS%2016.4%2B%20%7C%20iPadOS%20%7C%20Mac%20Catalyst-1F4FD8?style=flat-square" alt="Platform" />
  <img src="https://img.shields.io/badge/tests-80%20unit%20%7C%208%20UI%20%7C%20103%20CLI-0B7A4B?style=flat-square" alt="Tests" />
</p>

<p align="center">
  <a href="https://gametrack-labs.github.io/gametrack-showcase/">
    <img src="./assets/day.webp" width="90%" alt="GameTrack day timeline beside a project panel on iPad" />
  </a>
</p>

> **Source Availability:** The main Apple application source code is maintained privately (walkthroughs available on request at [humble@humblewang.top](mailto:humble@humblewang.top)). This repository publishes the open-source, zero-dependency **`swift-compat-lint`** static invariant linter (MIT), the interactive product showcase website, system architecture docs, and verification contracts.

---

## Product Preview

<table>
  <tr>
    <td align="center" width="25%"><img src="./assets/home.webp" alt="iPhone home screen" /><br /><sub><strong>Daily Focus</strong></sub></td>
    <td align="center" width="25%"><img src="./assets/cognitive.webp" alt="Cognitive profile" /><br /><sub><strong>Cognitive Profile</strong></sub></td>
    <td align="center" width="25%"><img src="./assets/cache.webp" alt="Interactive diagram" /><br /><sub><strong>Interactive Diagrams</strong></sub></td>
    <td align="center" width="25%"><img src="./assets/timer.webp" alt="Focus timer" /><br /><sub><strong>Focus Timer</strong></sub></td>
  </tr>
</table>

<sub>Screenshots are captured from the running app using sample data. Explore the full bilingual tour at <a href="https://gametrack-labs.github.io/gametrack-showcase/">gametrack-labs.github.io/gametrack-showcase</a>.</sub>

---

## Quickstart: `swift-compat-lint` (MIT, Zero Dependencies)

`swift-compat-lint` grew out of three checks in GameTrack's private linter. It needs only Python 3.10+, so it runs on Linux CI and in coding agents that have no Xcode.

| Rule | Category | What It Checks |
| :---: | --- | --- |
| `SC001` | `ios-compat` | 27 SwiftUI/Swift APIs from iOS 17, 18 and 26 used without an `#available`, `#unavailable` or `@available` guard, including the newer `onChange(of:)` closures |
| `SC002` | `strict-weak-order` | Tolerance checks such as `abs(a.x - b.x) > 0.5` inside `sort`, `sorted`, `min`, `max` or `<`, which make the order inconsistent |
| `SC003` | `no-secrets-or-home-paths` | Home directory paths and common keys (`sk-`, GitHub, AWS, Google, Slack, private keys), in code and comments. Findings never print the value |

```bash
# Install
pip install git+https://github.com/gametrack-labs/gametrack-showcase

# Scan a file or a directory
swift-compat-lint path/to/Sources
swift-compat-lint path/to/Sources --target 17.0 --rules SC001,SC002 --json
```

`--target` is the lowest iOS version you support (default `16.4`). `Pods`, `Carthage`, `DerivedData`, `.build` and similar folders are skipped.

| Exit code | Meaning |
| :---: | --- |
| `0` | Swift files were scanned and nothing was found |
| `1` | Nothing could be scanned: wrong path, no Swift files, or a read error |
| `2` | Findings, or wrong usage |

To accept a single finding, name the rule in a comment:

```swift
// swift-compat-lint:disable:next SC002
```

Example JSON output:

```json
{
  "ok": false,
  "count": 1,
  "files_scanned": 12,
  "rules": ["SC001", "SC002", "SC003"],
  "findings": [
    {
      "rule": "SC001",
      "category": "ios-compat",
      "file": "Model.swift",
      "line": 3,
      "message": "@Observable requires iOS 17+; guard it with #available or @available"
    }
  ]
}
```

**Limits.** This is a fast text-based check, not a compiler. If you can build with Xcode, the compiler remains the authority on availability; `SC001` covers only the APIs in its table. Every version in that table is tested against Apple's SDK. `SC002` does not follow calls into other functions, and `SC003` does not replace a dedicated secret scanner.

To work on the tool itself, see [CONTRIBUTING.md](./CONTRIBUTING.md).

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
        Unit["80 Swift Unit-Test Files"]
        UISuites["8 UI-Test Files"]
        CLI["103 CLI Tests"]
        Lint["14 Static Invariant Rules"]
    end

    Apple <--> Sync
    Sync <--> Agent
    Verify -. gates .-> Apple
    Verify -. gates .-> Agent
```

| Layer | Technology | Key Responsibilities |
| --- | --- | --- |
| **Apple Native Client** | Swift, SwiftUI, Mac Catalyst | Cross-platform UI targeting `iOS 16.4+`, Widget extensions, strict `#available` gating, and dual-library isolation |
| **Custom Engines** | Swift | `GTInkEngine` (handwriting & PDF zoom homothety), `FSRS-6` spaced repetition, and `GTCognitiveEngine` (longitudinal error profiling) |
| **E2EE Sync Protocol** | Swift & Python | Optional `AES-256-GCM` encryption, on once a sync password is set; plaintext `SHA-256` manifest verification (`gametrack_manifest.json`), and incremental HTTP `304` sync |
| **Agent CLI (`gt-cli`)** | Python | Read-only entity exploration, transactional write-backs with PDF anchor preservation, workspace isolation, and structured JSON error contracts |

---

## Deterministic Agent Contract (`gt-cli`)

`gt-cli` separates observation, mutation, and sandboxing so autonomous agents can operate safely against live workspaces without silent data corruption:

- **R1 — Strictly Read-Only Exploration:** Multi-entity queries (`explore`, `tasks list|show`, `plan show`) emit structured `--json` and never mutate local or remote state.
- **R2 — Safe Transactional Write-Back:** Mutations validate inputs, preserve inline PDF/card anchors, check timeline conflicts, and support `--dry-run` previews before atomic commits.
- **R3 — Environment Isolation:** Explicit overrides (`--workspace`, `--local-dir`, `--config`, `--cache-dir`, `--persona-path`) isolate automated tests and agent runs from production profiles.

### Exit Code Contract

| Code | Meaning | Output Contract |
| :---: | --- | --- |
| `0` | Success (or `--help` / `--version`) | Structured JSON on `stdout` when `--json` is passed |
| `1` | Runtime error (network, crypto, IO, missing path) | Structured JSON error object on `stderr`, zero tracebacks |
| `2` | Validation, conflict, anchor-loss, or lint violation | Structured JSON error object on `stderr` (or `findings` on `stdout` for linter) |
| `3` | Preflight handoff conflict (read-only check completed) | Field-level conflict report on `stdout` |

---

## Verification Harness

A small edit to sorting, a PDF anchor, or a byte layout can break something three layers away. Rather than relying on prose checklists, architectural invariants are shifted left into deterministic checks:

| Layer | Count | Coverage |
| --- | :---: | --- |
| Static Architecture Linter (`lint_gametrack_invariants.py`) | **14 rules** | Compatibility, isolation, geometry, backup completeness, secret scanning |
| Swift Unit & Invariant Suites (`GameTrackTests`) | **80 files** | `FSRS-6` math, E2EE wire parity, sync conflicts, ink geometry, cognitive profiling |
| UI Regression Suites (`GameTrackUITests`) | **8 files** | Navigation, layout, and interaction regressions |
| CLI Contract Tests (`tools/gt-cli/tests`) | **103 tests** | Read-only invariants, dry-run/atomic transactions, exit codes, E2EE round-trips |

```bash
# Static architectural & compatibility invariants (14 rules)
python3 scripts/lint_gametrack_invariants.py

# Parallel headless AI & prompt regression runner (no simulator required)
python3 scripts/check_study_ai.py
```

`check_study_ai.py` executes five checks in parallel without live external API calls or simulators:

1. `scripts/lint_gametrack_invariants.py` — Static architectural & compatibility checks
2. `scripts/tests/test_ai_memory_rag_prompts.py` — Prompt construction & RAG regression checks
3. `scripts/tests/test_pdf_night_socratic_and_persistence.py` — Session continuity & persistence invariants
4. `scripts/tests/test_pdf_cards_panel_consistency.py` — UI/state panel consistency checks
5. `scripts/tests/benchmark_ai_tokens.py` — Deterministic prompt/context token budget benchmarks

### 14 Static Invariant Rules

| # | Rule | Open-Sourced? | What It Prevents |
| :---: | --- | :---: | --- |
| 1 | `ios164_api_compatibility` | `SC001` | Unguarded iOS 17+/18+ SwiftUI APIs breaking iOS 16.4+ / Catalyst builds |
| 2 | `two_library_separation` | Private | Cross-library coupling between isolated note/question stores |
| 3 | `navigation_and_tab_contract` | Private | Broken navigation/tab invariants across compact and desktop layouts |
| 4 | `pdf_reader_paper_backdrop` | Private | Reader surface regressions violating paper-backdrop rules |
| 5 | `no_secrets_or_personal_paths` | `SC003` | Hardcoded API keys or developer home directory paths in Swift source |
| 6 | `runtime_prompt_bundle` | Private | Missing or drifted runtime prompt assets |
| 7 | `backup_component_completeness` | Private | New persistent stores omitted from E2EE backup/restore bundles |
| 8 | `ink_zoom_homothety` | Private | Non-homothetic ink stroke scaling across PDF zoom transforms |
| 9 | `pdf_document_picker_contract` | Private | Unsafe or inconsistent PDF document import/picker contracts |
| 10 | `strict_weak_order_sorters` | `SC002` | Tolerance checks in sort comparators, which make the order inconsistent |
| 11 | `shared_notebook_chrome` | Private | Divergent chrome/controls across shared notebook views |
| 12 | `study_material_source` | Private | Unattributed or invalid material source references |
| 13 | `planning_board_placement` | Private | Invalid coordinate/slot placement on the planning board |
| 14 | `pdf_library_ownership` | Private | Ambiguous ownership or dangling references inside PDF libraries |

---

## Repository Structure

```text
gametrack-showcase/
├── swift_compat_lint/           # MIT zero-dependency Swift static linter
│   ├── __init__.py
│   ├── cli.py                   # Deterministic CLI & JSON error contracts
│   ├── source.py                # Comments, strings, blocks and availability in Swift
│   └── rules.py                 # SC001, SC002, SC003 rule implementations
├── tests/                       # Includes a check of API versions against Apple's SDK
├── .github/workflows/ci.yml     # Python 3.10, 3.12, 3.14 and macOS SDK checks
├── CONTRIBUTING.md
├── assets/                      # Sample-data product screenshots & icon
├── index.html                   # Bilingual (中文 / EN) product showcase site
├── pyproject.toml
├── LICENSE                      # MIT License
├── README.md                    # English documentation
└── README.zh-CN.md              # Simplified Chinese documentation
```

## License & Contact

- **Open-source tool & site assets in this repo:** [MIT License](./LICENSE) (© 2026 gametrack-labs)
- **Live Showcase:** https://gametrack-labs.github.io/gametrack-showcase/
- **Organization:** https://github.com/gametrack-labs
- **Email:** [humble@humblewang.top](mailto:humble@humblewang.top)
