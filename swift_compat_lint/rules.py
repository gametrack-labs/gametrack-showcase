"""Deterministic static invariant rules for iOS 16.4+ / Mac Catalyst Swift code."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
import re
from typing import Iterable, Sequence

ALL_RULES = ("SC001", "SC002", "SC003")


@dataclass(frozen=True)
class Finding:
    """Single lint violation detected in a Swift source file."""

    rule: str
    category: str
    file: str
    line: int
    message: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


_IOS_API_PATTERNS: tuple[tuple[re.Pattern[str], int, str], ...] = (
    (re.compile(r"@Observable\b"), 17, "@Observable requires iOS 17+; use ObservableObject or guard with #available"),
    (re.compile(r"\.presentationSizing\s*\("), 18, ".presentationSizing requires iOS 18+; guard with #available"),
    (re.compile(r"\.spring\s*\(\s*duration\s*:"), 17, "Animation.spring(duration:) requires iOS 17+; guard with #available"),
    (re.compile(r"\.phaseAnimator\s*\("), 17, "phaseAnimator requires iOS 17+; guard with #available"),
    (re.compile(r"\.onKeyPress\s*\("), 17, "onKeyPress requires iOS 17+; guard with #available"),
    (re.compile(r"\.sensoryFeedback\s*\("), 17, "sensoryFeedback requires iOS 17+; guard with #available"),
    (re.compile(r"\.sidebarAdaptable\b"), 18, ".sidebarAdaptable requires iOS 18+; guard with #available"),
    (re.compile(r"\.onScrollGeometryChange\s*\("), 18, "onScrollGeometryChange requires iOS 18+; guard with #available"),
    (re.compile(r"\.containerRelativeFrame\s*\("), 17, "containerRelativeFrame requires iOS 17+; guard with #available"),
)

_EPSILON_COMPARATOR_RE = re.compile(
    r"\bif\s+abs\s*\(\s*[A-Za-z_][A-Za-z0-9_.]*\s*-\s*[A-Za-z_][A-Za-z0-9_.]*\s*\)\s*>"
)

_HOME_PATH_RE = re.compile(r"""["'](?:/Users/[A-Za-z0-9._-]+/|/home/[A-Za-z0-9._-]+/)""")

_SECRET_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"), "Possible hardcoded API key (sk-...) detected"),
    (re.compile(r"\bghp_[A-Za-z0-9]{20,}\b"), "Possible hardcoded GitHub token (ghp_...) detected"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "Possible hardcoded AWS access key ID (AKIA...) detected"),
)

_AVAILABILITY_RE = re.compile(r"#available\s*\([^)]*\biOS\s+(\d+)")
_SORT_CONTEXT_RE = re.compile(r"\.(?:sorted|sort)\s*(?:\(|\{)")


def _is_comment_line(stripped: str) -> bool:
    return stripped.startswith("//") or stripped.startswith("/*") or stripped.startswith("*")


def _has_availability_guard(lines: Sequence[str], idx: int, required_major: int, window: int = 8) -> bool:
    start = max(0, idx - window)
    snippet = "\n".join(lines[start : idx + 1])
    for match in _AVAILABILITY_RE.finditer(snippet):
        if int(match.group(1)) >= required_major:
            return True
    return False


def _in_sort_context(lines: Sequence[str], idx: int, window: int = 12) -> bool:
    start = max(0, idx - window)
    snippet = "\n".join(lines[start : idx + 1])
    return bool(_SORT_CONTEXT_RE.search(snippet))


def scan_source(
    source: str,
    file_label: str,
    *,
    rules: Iterable[str] = ALL_RULES,
) -> list[Finding]:
    """Scan Swift source text and return deterministic findings."""

    enabled = {r.upper() for r in rules}
    lines = source.splitlines()
    findings: list[Finding] = []

    for idx, line in enumerate(lines):
        stripped = line.strip()
        if not stripped or _is_comment_line(stripped):
            continue

        line_no = idx + 1

        if "SC001" in enabled:
            for pattern, min_major, message in _IOS_API_PATTERNS:
                if pattern.search(line) and not _has_availability_guard(lines, idx, min_major):
                    findings.append(Finding("SC001", "ios-compat", file_label, line_no, message))

        if "SC002" in enabled:
            if _EPSILON_COMPARATOR_RE.search(line) and _in_sort_context(lines, idx):
                findings.append(
                    Finding(
                        "SC002",
                        "strict-weak-order",
                        file_label,
                        line_no,
                        "Epsilon-band comparator inside sort closure violates strict weak ordering",
                    )
                )

        if "SC003" in enabled:
            if _HOME_PATH_RE.search(line):
                findings.append(
                    Finding(
                        "SC003",
                        "no-secrets-or-home-paths",
                        file_label,
                        line_no,
                        "Hardcoded developer home directory path detected in source literal",
                    )
                )
            for pattern, message in _SECRET_PATTERNS:
                if pattern.search(line):
                    findings.append(
                        Finding(
                            "SC003",
                            "no-secrets-or-home-paths",
                            file_label,
                            line_no,
                            message,
                        )
                    )

    return findings


def scan_file(path: Path, *, base_dir: Path | None = None, rules: Iterable[str] = ALL_RULES) -> list[Finding]:
    """Scan a single Swift file from disk."""

    label = str(path.relative_to(base_dir)) if base_dir is not None else str(path)
    text = path.read_text(encoding="utf-8", errors="replace")
    return scan_source(text, label, rules=rules)


def scan_directory(root: Path, *, rules: Iterable[str] = ALL_RULES) -> list[Finding]:
    """Recursively scan all ``*.swift`` files under ``root`` in deterministic order."""

    findings: list[Finding] = []
    for path in sorted(root.rglob("*.swift")):
        if any(part in {".build", "DerivedData", ".git"} for part in path.parts):
            continue
        findings.extend(scan_file(path, base_dir=root, rules=rules))
    return findings
