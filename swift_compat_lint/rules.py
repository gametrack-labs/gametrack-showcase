"""The three lint rules: iOS availability, sort comparators, and secrets or home paths."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import os
from pathlib import Path
import re
from typing import Iterable, Iterator

from .source import Availability, Version, mask, match_brackets

ALL_RULES = ("SC001", "SC002", "SC003")
DEFAULT_TARGET: Version = (16, 4)
SKIPPED_DIRECTORIES = frozenset(
    {".build", ".git", ".swiftpm", "Carthage", "DerivedData", "Pods", "SourcePackages", "node_modules"}
)

_CATEGORIES = {"SC001": "ios-compat", "SC002": "strict-weak-order", "SC003": "no-secrets-or-home-paths"}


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


# --- SC001: APIs newer than the deployment target ---------------------------
# Versions are checked against the real SDK by tests/test_api_table.py; add a sample there
# for every new entry.

API_TABLE: tuple[tuple[str, str, Version], ...] = (
    ("@Observable", r"@Observable\b", (17, 0)),
    ("@Bindable", r"@Bindable\b", (17, 0)),
    ("ContentUnavailableView", r"\bContentUnavailableView\s*[({]", (17, 0)),
    ("containerRelativeFrame", r"\.containerRelativeFrame\s*\(", (17, 0)),
    ("contentMargins", r"\.contentMargins\s*\(", (17, 0)),
    ("defaultScrollAnchor", r"\.defaultScrollAnchor\s*\(", (17, 0)),
    ("focusEffectDisabled", r"\.focusEffectDisabled\s*\(", (17, 0)),
    ("inspector(isPresented:)", r"\.inspector\s*\(\s*isPresented\s*:", (17, 0)),
    ("keyframeAnimator", r"\.keyframeAnimator\s*\(", (17, 0)),
    ("listSectionSpacing", r"\.listSectionSpacing\s*\(", (17, 0)),
    ("onKeyPress", r"\.onKeyPress\s*[({]", (17, 0)),
    ("phaseAnimator", r"\.phaseAnimator\s*\(", (17, 0)),
    ("scrollClipDisabled", r"\.scrollClipDisabled\s*\(", (17, 0)),
    ("scrollPosition(id:)", r"\.scrollPosition\s*\(\s*id\s*:", (17, 0)),
    ("scrollTargetBehavior", r"\.scrollTargetBehavior\s*\(", (17, 0)),
    ("scrollTransition", r"\.scrollTransition\s*[({]", (17, 0)),
    ("sensoryFeedback", r"\.sensoryFeedback\s*\(", (17, 0)),
    ("symbolEffect", r"\.symbolEffect\s*\(", (17, 0)),
    ("toolbarTitleDisplayMode", r"\.toolbarTitleDisplayMode\s*\(", (17, 0)),
    ("matchedTransitionSource", r"\.matchedTransitionSource\s*\(", (18, 0)),
    ("navigationTransition", r"\.navigationTransition\s*\(", (18, 0)),
    ("onScrollGeometryChange", r"\.onScrollGeometryChange\s*\(", (18, 0)),
    ("onScrollPhaseChange", r"\.onScrollPhaseChange\s*[({]", (18, 0)),
    ("presentationSizing", r"\.presentationSizing\s*\(", (18, 0)),
    ("sidebarAdaptable", r"\.sidebarAdaptable\b", (18, 0)),
    ("glassEffect", r"\.glassEffect\s*\(", (26, 0)),
)
# The same name exists since iOS 14; only the zero- and two-parameter closures are new.
ON_CHANGE = "onChange(of:) with a zero- or two-parameter closure"
_API_PATTERNS = tuple((name, re.compile(pattern), version) for name, pattern, version in API_TABLE)
_ON_CHANGE = re.compile(r"\.onChange\s*(?=\()")
_API_HINT = re.compile("|".join(["onChange", *(re.sub(r"^@|\(.*", "", name) for name, _, _ in API_TABLE)]))
_CLOSURE_HEAD = re.compile(
    r"\s*(?:\[[^\]]*\]\s*)?(?:\(([^()]*)\)|([\w\s,]*?))\s*(?:async\s*)?(?:throws\s*)?(?:->\s*[\w.<>?\[\]]+\s*)?\bin\b"
)


def _closure_parameters(code: str, start: int, end: int) -> list[str]:
    """Parameter names of the closure whose body spans ``start``..``end``."""

    head = _CLOSURE_HEAD.match(code, start, end)
    if head:
        listed = head[1] if head[1] is not None else head[2]
        return [part.split(":")[0].split()[-1] for part in listed.split(",") if part.split(":")[0].strip()]
    used = [int(n) for n in re.findall(r"\$(\d)", code[start:end])]
    return [f"${n}" for n in range(max(used) + 1)] if used else []


def _new_on_change(code: str, brackets: dict[int, int]) -> Iterator[int]:
    for match in _ON_CHANGE.finditer(code):
        close = brackets.get(match.end())
        if close is None or not re.match(r"\(\s*of\s*:", code[match.end() : close]):
            continue
        opener = re.compile(r"\s*\{").match(code, close + 1)
        if re.search(r"\binitial\s*:", code[match.end() : close]):
            yield match.start()
        elif opener and (body_end := brackets.get(opener.end() - 1)) is not None:
            if len(_closure_parameters(code, opener.end(), body_end)) != 1:
                yield match.start()


def _check_availability(
    code: str, brackets: dict[int, int], target: Version
) -> Iterator[tuple[int, str]]:
    uses = [(m.start(), name, version) for name, pattern, version in _API_PATTERNS for m in pattern.finditer(code)]
    uses += [(at, ON_CHANGE, (17, 0)) for at in _new_on_change(code, brackets)]
    uses = [use for use in uses if use[2] > target]
    if not uses:
        return
    availability = Availability(code, brackets)
    for at, name, version in uses:
        if availability.at(at) < version:
            required = ".".join(str(part) for part in version if part)
            yield at, f"{name} requires iOS {required}+; guard it with #available or @available"


# --- SC002: tolerance checks inside a sort order ----------------------------

_SORT_CALL = re.compile(r"\.(?:sort|sorted)\s*(?=[({])|\.(?:min|max)\s*(?=\{|\(\s*by\s*:)")
_LESS_THAN = re.compile(r"\bfunc\s*<\s*(?=\()")
_ABS = re.compile(r"(?<![\w.])(?:Swift\s*\.\s*)?abs\s*(?=\()")
_COMPARED = re.compile(r"\s*[<>](?:=|(?!=))(?!\s*0+(?:\.0*)?(?![\w.]))")  # "> 0" is an exact comparison
_COMPARED_BEFORE = re.compile(r"(?<![\w.])(?!0+(?:\.0*)?\s*[<>])[\w.$)\]]+\s*[<>]=?\s*$")
_BINDING = re.compile(r"\b(?:let|var)\s+([^\n;{]+)")


def _comparator_bodies(code: str, brackets: dict[int, int]) -> Iterator[tuple[int, int, list[str]]]:
    """Yield (start, end, parameter names) for every ordering closure or ``<`` operator."""

    for match in _SORT_CALL.finditer(code):
        opener = match.end()
        if code[opener] == "(":
            inner = re.compile(r"\(\s*(?:by\s*:\s*)?\{").match(code, opener)
            if inner is None:
                continue
            opener = inner.end() - 1
        if opener in brackets:
            end = brackets[opener]
            yield opener + 1, end, _closure_parameters(code, opener + 1, end)
    for match in _LESS_THAN.finditer(code):
        close = brackets.get(match.end())
        body = code.find("{", close) if close is not None else -1
        if close is not None and body in brackets:
            listed = code[match.end() + 1 : close].split(",")
            yield body + 1, brackets[body], [p.split(":")[0].split()[-1] for p in listed if p.split(":")[0].strip()]


def _split_top_level(text: str) -> list[str]:
    parts, depth, current = [], 0, ""
    for char in text:
        depth += (char in "([") - (char in ")]")
        if char == "," and depth == 0:
            parts.append(current)
            current = ""
        else:
            current += char
    return [*parts, current]


def _check_sort_order(code: str, brackets: dict[int, int]) -> Iterator[tuple[int, str]]:
    reported: set[int] = set()
    for start, end, parameters in _comparator_bodies(code, brackets):
        if len(parameters) != 2:
            continue
        # Which of the two elements each name depends on, following simple local bindings.
        sources = {name: {name} for name in parameters}

        def depends_on(expression: str) -> set[str]:
            names = re.findall(r"(?<![\w.$])\$?\w+", expression)
            return set().union(*(sources.get(name, set()) for name in names))

        for binding in _BINDING.finditer(code, start, end):
            for part in _split_top_level(binding[1]):
                name, equals, value = part.partition("=")
                if equals and name.strip():
                    sources.setdefault(name.split(":")[0].split()[-1], depends_on(value))

        for call in _ABS.finditer(code, start, end):
            close = brackets.get(call.end())
            if close is None or call.start() in reported:
                continue
            if len(depends_on(code[call.end() + 1 : close])) < 2:
                continue  # e.g. ordering by distance to a fixed value, which is fine
            line_start = code.rfind("\n", 0, call.start()) + 1
            if _COMPARED.match(code, close + 1) or _COMPARED_BEFORE.search(code[line_start : call.start()]):
                reported.add(call.start())
                yield call.start(), (
                    "Tolerance check inside a sort order is not transitive (a≈b and b≈c do not give a≈c); "
                    "compare exact or rounded keys instead"
                )


# --- SC003: secrets and developer home paths --------------------------------
# These run on the raw text: a key in a comment is just as public as one in code.

_HOME_PATH = re.compile(
    r"""/(?<![\w.~}*-]/)(?:Users/(?!Shared\b)[^/\s"'`\\<>(){}\[\]$*:;,|]+(?=[/\s"'`),;]|$)"""
    r"""|home/[^/\s"'`\\<>(){}\[\]$*:;,|]+/)""",
    re.M,
)
_SECRETS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("API key (sk-...)", re.compile(r"sk-(?<![\w-]sk-)(?=[\w-]*\d)(?=[\w-]*[A-Za-z])[\w-]{20,}", re.A)),
    ("GitHub token", re.compile(r"gh(?<!\wgh)(?:[pousr]_[A-Za-z0-9]{20,})|github_pat_(?<!\wgithub_pat_)\w{20,}", re.A)),
    ("AWS access key ID", re.compile(r"(?<!\w)A(?:KI|SI)A(?![0-9A-Z]*EXAMPLE)[0-9A-Z]{16}(?!\w)", re.A)),
    ("Google API key", re.compile(r"AIza(?<!\wAIza)[\w-]{35}(?![\w-])", re.A)),
    ("Slack token", re.compile(r"xox(?<!\wxox)[abeoprs]-[A-Za-z0-9-]{10,}", re.A)),
    ("private key", re.compile(r"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY-----")),
)


def _check_secrets(source: str) -> Iterator[tuple[int, str]]:
    for match in _HOME_PATH.finditer(source):
        yield match.start(), "Developer home directory path in source"
    for label, pattern in _SECRETS:
        for match in pattern.finditer(source):
            yield match.start(), f"Possible {label} in source"


# --- Entry points -----------------------------------------------------------

_DISABLE = re.compile(r"//.*?swift-compat-lint:disable:(this|next)\s+([\w ,]+)")


def _suppressed(source: str) -> set[tuple[int, str]]:
    found: set[tuple[int, str]] = set()
    if "swift-compat-lint:disable" in source:
        for number, line in enumerate(source.split("\n"), 1):
            for match in _DISABLE.finditer(line):
                at = number + (match[1] == "next")
                found.update((at, rule) for rule in re.findall(r"SC\d{3}", match[2].upper()))
    return found


def scan_source(
    source: str,
    file_label: str,
    *,
    rules: Iterable[str] = ALL_RULES,
    target: Version = DEFAULT_TARGET,
) -> list[Finding]:
    """Scan Swift source text and return findings ordered by position."""

    enabled = {rule.upper() for rule in rules}
    unknown = enabled.difference(ALL_RULES)
    if unknown or not enabled:
        raise ValueError(f"Unknown or empty rule selection: {', '.join(sorted(unknown)) or '(none)'}")

    hits: list[tuple[int, str, str]] = []
    check_api = "SC001" in enabled and _API_HINT.search(source)
    check_order = "SC002" in enabled and "abs" in source
    if check_api or check_order:
        code = mask(source)
        brackets = match_brackets(code)
        if check_api:
            hits += [(at, "SC001", message) for at, message in _check_availability(code, brackets, target)]
        if check_order:
            hits += [(at, "SC002", message) for at, message in _check_sort_order(code, brackets)]
    if "SC003" in enabled:
        hits += [(at, "SC003", message) for at, message in _check_secrets(source)]

    suppressed = _suppressed(source) if hits else set()
    findings = []
    for at, rule, message in sorted(hits):
        line = source.count("\n", 0, at) + 1
        if (line, rule) not in suppressed:
            findings.append(Finding(rule, _CATEGORIES[rule], file_label, line, message))
    return findings


def swift_files(root: Path) -> list[Path]:
    """Swift files below ``root`` in a stable order, without build output or dependencies.

    Only directories *below* ``root`` are skipped, so a checkout that itself lives in a
    folder called ``DerivedData`` is still scanned.
    """

    found: list[Path] = []

    def fail(error: OSError) -> None:
        raise error

    for folder, directories, names in os.walk(root, onerror=fail):
        directories[:] = [name for name in directories if name not in SKIPPED_DIRECTORIES]
        candidates = (Path(folder, name) for name in names if name.endswith(".swift"))
        found.extend(path for path in candidates if path.is_file())
    return sorted(found)


def scan_file(
    path: Path,
    *,
    base_dir: Path | None = None,
    rules: Iterable[str] = ALL_RULES,
    target: Version = DEFAULT_TARGET,
) -> list[Finding]:
    """Scan a single Swift file from disk."""

    label = path.relative_to(base_dir).as_posix() if base_dir is not None else str(path)
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    return scan_source(text, label, rules=rules, target=target)


def scan_directory(
    root: Path, *, rules: Iterable[str] = ALL_RULES, target: Version = DEFAULT_TARGET
) -> list[Finding]:
    """Recursively scan all ``*.swift`` files under ``root`` in deterministic order."""

    rules = tuple(rules)
    return [
        finding for path in swift_files(root) for finding in scan_file(path, base_dir=root, rules=rules, target=target)
    ]
