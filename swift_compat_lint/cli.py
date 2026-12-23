"""Command-line interface with fixed exit codes and JSON output for scripts and agents."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys
from typing import NoReturn, Sequence

from . import __version__
from .rules import ALL_RULES, DEFAULT_TARGET, Finding, scan_file, swift_files
from .source import Version

_EXIT_CODES = "exit codes: 0 = no findings, 1 = nothing could be scanned (path or read error), 2 = findings or wrong usage"


def _emit_error(code: str, exit_code: int, message: str, *, as_json: bool) -> int:
    if as_json:
        payload = {"ok": False, "error": {"code": code, "exit_code": exit_code, "message": message}}
        print(json.dumps(payload, ensure_ascii=False), file=sys.stderr)
    else:
        print(f"error [{code}]: {message}", file=sys.stderr)
    return exit_code


class _Parser(argparse.ArgumentParser):
    json_requested = False

    def error(self, message: str) -> NoReturn:
        raise SystemExit(_emit_error("UsageError", 2, message, as_json=self.json_requested))


def _parse_rules(raw: str | None) -> tuple[str, ...]:
    if raw is None:
        return ALL_RULES
    selected = {part.strip().upper() for part in raw.split(",")} - {""}
    unknown = sorted(selected.difference(ALL_RULES))
    if unknown or not selected:
        problem = f"Unknown rule(s): {', '.join(unknown)}" if unknown else "No rule selected"
        raise ValueError(f"{problem}. Valid rules: {', '.join(ALL_RULES)}")
    return tuple(rule for rule in ALL_RULES if rule in selected)


def _version(raw: str) -> Version:
    match = re.fullmatch(r"(\d+)(?:\.(\d+))?(?:\.\d+)?", raw, re.ASCII)
    if match is None:
        raise argparse.ArgumentTypeError(f"not an iOS version: {raw!r}")
    return int(match[1]), int(match[2] or 0)


def _format_text(findings: Sequence[Finding], scanned: int) -> str:
    files = f"{scanned} Swift file{'' if scanned == 1 else 's'}"
    if not findings:
        return f"OK: 0 findings in {files}."
    lines = [f"[{f.rule}] {f.file}:{f.line}: {f.message}" for f in findings]
    return "\n".join([*lines, f"Found {len(findings)} finding(s) in {files}."])


def main(argv: Sequence[str] | None = None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)

    parser = _Parser(
        prog="swift-compat-lint",
        description="Static checks for Swift code that supports older iOS versions. No Xcode needed.",
        epilog=_EXIT_CODES,
        allow_abbrev=False,
    )
    parser.json_requested = "--json" in arguments
    parser.add_argument("path", type=Path, help="Swift file or directory to scan")
    parser.add_argument("--rules", help=f"comma-separated rule IDs (default: {','.join(ALL_RULES)})")
    parser.add_argument(
        "--target",
        type=_version,
        default=DEFAULT_TARGET,
        metavar="VERSION",
        help="lowest iOS version the code supports (default: {}.{})".format(*DEFAULT_TARGET),
    )
    parser.add_argument("--json", action="store_true", help="print JSON")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = parser.parse_args(arguments)

    try:
        rules = _parse_rules(args.rules)
    except ValueError as exc:
        return _emit_error("RuleValidationError", 2, str(exc), as_json=args.json)

    root: Path = args.path
    if not root.exists():
        return _emit_error("PathNotFoundError", 1, f"Target path does not exist: {root}", as_json=args.json)

    try:
        if root.is_dir():
            files, base = swift_files(root), root
        else:
            files, base = [root] if root.suffix == ".swift" else [], root.parent
        if not files:
            # "OK" would be misleading: a wrong path in CI would then pass forever.
            return _emit_error("NoSwiftFilesError", 1, f"No Swift files to scan in: {root}", as_json=args.json)
        findings = [f for path in files for f in scan_file(path, base_dir=base, rules=rules, target=args.target)]
    except OSError as exc:
        return _emit_error("IOError", 1, str(exc), as_json=args.json)

    if args.json:
        payload = {
            "ok": not findings,
            "count": len(findings),
            "files_scanned": len(files),
            "rules": list(rules),
            "findings": [f.to_dict() for f in findings],
        }
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(_format_text(findings, len(files)))
    return 2 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
