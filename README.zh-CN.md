<p align="center">
  <img src="./assets/icon.png" width="76" height="76" alt="GameTrack 图标" />
</p>

<h1 align="center">GameTrack</h1>

<p align="center">
  <strong>从计划到复习，一个原生 Apple App —— 配有端到端加密同步协议、面向 Agent 的命令行工具与确定性验证体系。</strong>
</p>

<p align="center">
  <a href="./README.md">English</a> · <strong>简体中文</strong>
</p>

<p align="center">
  <a href="https://github.com/gametrack-labs/gametrack-showcase/actions/workflows/ci.yml"><img src="https://github.com/gametrack-labs/gametrack-showcase/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
  <a href="./LICENSE"><img src="https://img.shields.io/badge/license-MIT-111111?style=flat-square" alt="License: MIT" /></a>
  <a href="https://gametrack-labs.github.io/gametrack-showcase/"><img src="https://img.shields.io/badge/site-gametrack--labs.github.io-111111?style=flat-square" alt="Live Site" /></a>
  <img src="https://img.shields.io/badge/platform-iOS%2016.4%2B%20%7C%20iPadOS%20%7C%20Mac%20Catalyst-1F4FD8?style=flat-square" alt="Platform" />
  <img src="https://img.shields.io/badge/tests-80%20unit%20%7C%208%20UI%20%7C%20101%20CLI-0B7A4B?style=flat-square" alt="Tests" />
</p>

<p align="center">
  <a href="https://gametrack-labs.github.io/gametrack-showcase/">
    <img src="./assets/day.webp" width="90%" alt="GameTrack iPad 日程时间轴与项目面板" />
  </a>
</p>

> **源码说明：** App 主体源码目前保持私有（如需代码讲解可发邮件至 [humble@humblewang.top](mailto:humble@humblewang.top) 联系）。本仓库公开了零依赖、MIT 协议的 **`swift-compat-lint`** 静态不变量检查工具、双语交互展示网站、系统架构说明与验证契约。

---

## 界面预览

<table>
  <tr>
    <td align="center" width="25%"><img src="./assets/home.webp" alt="iPhone 首页" /><br /><sub><strong>每日专注</strong></sub></td>
    <td align="center" width="25%"><img src="./assets/cognitive.webp" alt="认知档案" /><br /><sub><strong>认知档案</strong></sub></td>
    <td align="center" width="25%"><img src="./assets/cache.webp" alt="交互式图解" /><br /><sub><strong>交互图解</strong></sub></td>
    <td align="center" width="25%"><img src="./assets/timer.webp" alt="专注计时" /><br /><sub><strong>专注计时</strong></sub></td>
  </tr>
</table>

<sub>截图取自实际运行的 App（示例数据）。完整双语交互页面请访问 <a href="https://gametrack-labs.github.io/gametrack-showcase/">gametrack-labs.github.io/gametrack-showcase</a>。</sub>

---

## 快速上手：`swift-compat-lint`（MIT，零运行时依赖）

`swift-compat-lint` 从 GameTrack 内部验证体系中抽取而来，面向任意以 `iOS 16.4+` / `Mac Catalyst` 为目标平台的 Swift 项目，提供 3 条确定性静态检查规则——零运行时依赖、支持机器可读 JSON 输出与固定退出码契约。

| 规则 | 分类 | 检查内容 |
| :---: | --- | --- |
| `SC001` | `ios-compat` | 检出缺少 `#available` 保护的 iOS 17+/18+ SwiftUI/Swift API |
| `SC002` | `strict-weak-order` | 检出 `sort`/`sorted` 闭包（含尾随闭包）内破坏严格弱序的 `if abs(a - b) > ...` 比较器 |
| `SC003` | `no-secrets-or-home-paths` | 检出硬编码开发者家目录路径与常见密钥前缀（`sk-`、`ghp_`、`AKIA...`），报错不泄露原始密钥 |

```bash
# 本地可编辑模式安装（含 pytest 开发依赖）
pip install -e ".[dev]"

# 运行单元测试与 CLI 契约测试
pytest -v

# 扫描任意 Swift 文件或目录
# 退出码：0 = 通过，2 = 发现违规或参数错误，1 = 运行时/IO/路径错误
swift-compat-lint path/to/Sources --json
swift-compat-lint path/to/Sources --rules SC001,SC002
```

JSON 输出示例：

```json
{
  "ok": false,
  "count": 1,
  "rules": ["SC001", "SC002", "SC003"],
  "findings": [
    {
      "rule": "SC001",
      "category": "ios-compat",
      "file": "Model.swift",
      "line": 3,
      "message": "@Observable requires iOS 17+; use ObservableObject or guard with #available"
    }
  ]
}
```

---

## 系统架构

```mermaid
flowchart LR
    subgraph Apple["Apple 原生客户端 (Swift / SwiftUI)"]
        UI["iOS 16.4+ / iPadOS / Mac Catalyst"]
        Ink["GTInkEngine (PDF 与墨迹几何)"]
        FSRS["FSRS-6 间隔重复调度"]
        Cog["GTCognitiveEngine (认知档案)"]
        Ext["Widget 与 Watch 扩展"]
    end

    subgraph Sync["端到端加密多端同步"]
        Crypto["AES-256-GCM 载荷加密"]
        Manifest["SHA-256 清单校验 (HTTP 304)"]
        Store["WebDAV / iCloud 存储"]
    end

    subgraph Agent["面向 Agent 的 CLI (gt-cli)"]
        R1["R1 只读多维探索 (--json)"]
        R2["R2 原子写回 (--dry-run)"]
        R3["R3 环境隔离与退出码契约"]
    end

    subgraph Verify["确定性验证体系"]
        Unit["80 个 Swift 单测文件"]
        UISuites["8 个 UI 测试文件"]
        CLI["101 项 CLI 测试"]
        Lint["14 条静态架构规则"]
    end

    Apple <--> Sync
    Sync <--> Agent
    Verify -. 门禁 .-> Apple
    Verify -. 门禁 .-> Agent
```

| 层级 | 技术栈 | 核心职责 |
| --- | --- | --- |
| **Apple 原生客户端** | Swift, SwiftUI, Mac Catalyst | 兼容 `iOS 16.4+` 的跨端界面、小组件扩展、严格 `#available` 门控与双库隔离 |
| **核心引擎** | Swift | `GTInkEngine`（手写平滑与 PDF 缩放等比不变性）、`FSRS-6` 间隔重复调度、`GTCognitiveEngine`（纵向错因诊断） |
| **E2EE 同步协议** | Swift & Python | 字节级 `AES-256-GCM` 加密、明文 `SHA-256` 清单校验（`gametrack_manifest.json`）、HTTP `304` 增量同步 |
| **Agent CLI（`gt-cli`）** | Python | 只读实体探索、保留 PDF/卡片锚点的事务写回、工作区隔离与结构化 JSON 错误契约 |

---

## 面向 Agent 的确定性契约（`gt-cli`）

`gt-cli` 将观测、写回与沙箱隔离拆分为清晰边界，让外部 Agent 能够安全读写工作区而不产生静默损坏：

- **R1 — 严格只读探索：** 多维查询命令（`explore`、`tasks list|show`、`plan show`）统一输出 `--json`，绝不改动本地或远端状态。
- **R2 — 安全事务写回：** 写操作内置参数校验、内联 PDF/卡片锚点保护、时间轴冲突拦截，以及落盘前的 `--dry-run` 预演。
- **R3 — 环境彻底隔离：** 顶层参数（`--workspace`、`--local-dir`、`--config`、`--cache-dir`、`--persona-path`）将测试与 Agent 运行隔离在生产配置之外。

### 退出码契约

| 退出码 | 含义 | 输出约定 |
| :---: | --- | --- |
| `0` | 执行成功（或 `--help` / `--version`） | 带 `--json` 时向 `stdout` 输出结构化 JSON |
| `1` | 运行时错误（网络、加解密、IO、路径缺失） | 向 `stderr` 输出结构化 JSON 错误对象，无 Traceback |
| `2` | 校验失败、冲突、锚点丢失或检出违规 | 向 `stderr` 输出 JSON 错误（Linter 违规输出至 `stdout`） |
| `3` | 预检交接冲突（只读预检完成） | 向 `stdout` 输出字段级冲突报告 |

---

## 验证体系

排序、PDF 锚点或字节格式的一处小改动，可能弄坏三层之外的功能。我们把架构约束前置为快而确定的自动化检查，而不是停留在文档提醒：

| 验证层 | 规模 | 覆盖范围 |
| --- | :---: | --- |
| 静态架构检查器（`lint_gametrack_invariants.py`） | **14 条规则** | 兼容门控、双库隔离、墨迹几何、备份完整性、密钥扫描 |
| Swift 单元与不变量测试（`GameTrackTests`） | **80 个文件** | `FSRS-6` 数学、E2EE 线格式一致性、同步冲突策略、墨迹与认知档案 |
| UI 回归测试（`GameTrackUITests`） | **8 个文件** | 跨端导航、布局与交互回归 |
| 命令行契约测试（`tools/gt-cli/tests`） | **101 项测试** | 只读不变量、预演/原子事务、退出码与加密往返 |

```bash
# 静态架构与兼容性检查（14 条规则）
python3 scripts/lint_gametrack_invariants.py

# 并行无模拟器 AI 与提示词回归测试
python3 scripts/check_study_ai.py
```

`check_study_ai.py` 在不调用外部 AI 接口、不启动模拟器的前提下并行执行 5 项检查：

1. `scripts/lint_gametrack_invariants.py` — 静态架构与兼容性检查
2. `scripts/tests/test_ai_memory_rag_prompts.py` — 提示词构建与 RAG 回归
3. `scripts/tests/test_pdf_night_socratic_and_persistence.py` — 会话连续性与持久化不变量
4. `scripts/tests/test_pdf_cards_panel_consistency.py` — 界面与状态面板一致性
5. `scripts/tests/benchmark_ai_tokens.py` — 上下文与提示词 Token 预算基准

### 14 条静态不变量规则

| # | 规则名 | 是否开源 | 防护目标 |
| :---: | --- | :---: | --- |
| 1 | `ios164_api_compatibility` | `SC001` | 防止未加 `#available` 保护的 iOS 17+/18+ API 破坏 iOS 16.4+ / Catalyst 构建 |
| 2 | `two_library_separation` | 私有 | 防止隔离双库之间出现跨库耦合 |
| 3 | `navigation_and_tab_contract` | 私有 | 防止紧凑端与桌面端导航/标签约定破坏 |
| 4 | `pdf_reader_paper_backdrop` | 私有 | 防止阅读器纸面背景回归 |
| 5 | `no_secrets_or_personal_paths` | `SC003` | 防止硬编码密钥、Token 或个人家目录路径 |
| 6 | `runtime_prompt_bundle` | 私有 | 防止运行时提示词资源缺失或漂移 |
| 7 | `backup_component_completeness` | 私有 | 防止新增存储漏加进 E2EE 备份/恢复清单 |
| 8 | `ink_zoom_homothety` | 私有 | 防止 PDF 缩放时墨迹笔触比例失真 |
| 9 | `pdf_document_picker_contract` | 私有 | 防止 PDF 导入选择器契约回归 |
| 10 | `strict_weak_order_sorters` | `SC002` | 防止比较器违反严格弱序导致 `sort` 崩溃或不稳定 |
| 11 | `shared_notebook_chrome` | 私有 | 防止共享笔记本工具栏外观与行为分叉 |
| 12 | `study_material_source` | 私有 | 防止学习材料来源缺失或无效引用 |
| 13 | `planning_board_placement` | 私有 | 防止规划白板坐标/槽位落位异常 |
| 14 | `pdf_library_ownership` | 私有 | 防止 PDF 书架归属歧义或悬空引用 |

---

## 仓库结构

```text
gametrack-showcase/
├── swift_compat_lint/           # MIT 零依赖 Swift 静态检查器
│   ├── __init__.py
│   ├── cli.py                   # 确定性 CLI 与 JSON 错误契约
│   └── rules.py                 # SC001 / SC002 / SC003 规则实现
├── tests/
│   └── test_swift_compat_lint.py
├── .github/workflows/ci.yml     # Python 3.11 & 3.12 自动测试与冒烟 CI
├── assets/                      # 示例数据截图与 App 图标
├── index.html                   # 中英双语交互展示官网
├── pyproject.toml
├── LICENSE                      # MIT 许可证
├── README.md                    # 英文文档
└── README.zh-CN.md              # 简体中文文档
```

## 许可与联系

- **本仓库开源工具与展示页面：** [MIT 许可证](./LICENSE)（© 2026 gametrack-labs）
- **在线官网：** https://gametrack-labs.github.io/gametrack-showcase/
- **GitHub 组织：** https://github.com/gametrack-labs
- **联系邮箱：** [humble@humblewang.top](mailto:humble@humblewang.top)
