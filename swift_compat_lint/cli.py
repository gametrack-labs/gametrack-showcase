"""Command-line interface with deterministic exit codes and JSON error output."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Sequence

from . import __version__
from .rules import ALL_RULES, Finding, scan_directory, scan_file


def _emit_error(code: str, exit_code: int, message: str, *, as_json: bool) -> int:
    if as_json:
        payload = {"ok": False, "error": {"code": code, "exit_code": exit_code, "message": message}}
        print(json.dumps(payload, ensure_ascii=False), file=sys.stderr)
    else:
        print(f"error [{code}]: {message}", file=sys.stderr)
    return exit_code


class _DeterministicParser(argparse.ArgumentParser):
    def __init__(self, *args: object, **kwargs: object) -> None:
        super().__init__(*args, **kwargs)
        self.json_requested = "--json" in sys.argv

    def error(self, message: str) -> None:  # type: ignore[override]
        _emit_error("UsageError", 2, message, as_json=self.json_requested)
        raise SystemExit(2)


def _parse_rules(raw: str | None) -> tuple[str, ...]:
    if not raw:
        return ALL_RULES
    selected = tuple(part.strip().upper() for part in raw.split(",") if part.strip())
    unknown = [r for r in selected if r not in ALL_RULES]
    if unknown:
        raise ValueError(f"Unknown rule(s): {', '.join(unknown)}. Valid rules: {', '.join(ALL_RULES)}")
    return selected


def _format_text(findings: Sequence[Finding]) -> str:
    if not findings:
        return "OK: 0 findings."
    lines = [f"[{f.rule}] {f.file}:{f.line}: {f.message}" for f in findings]
    lines.append(f"Found {len(findings)} finding(s).")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    args_list = list(sys.argv[1:] if argv is None else argv)
    as_json = "--json" in args_list

    parser = _DeterministicParser(
        prog="swift-compat-lint",
        description="Static invariant linter for iOS 16.4+ / Mac Catalyst Swift codebases.",
    )
    parser.json_requested = as_json
    parser.add_argument("path", help="Swift file or directory to scan.")
    parser.add_argument(
        "--rules",
        default=None,
        help=f"Comma-separated rule IDs to enable (default: {','.join(ALL_RULES)}).",
    )
    parser.add_argument("--json", action="store_true", help="Emit structured JSON output.")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")

    args = parser.parse_args(args_list)

    try:
        rules = _parse_rules(args.rules)
    except ValueError as exc:
        return _emit_error("RuleValidationError", 2, str(exc), as_json=args.json)

    target = Path(args.path)
    if not target.exists():
        return _emit_error("PathNotFoundError", 1, f"Target path does not exist: {target}", as_json=args.json)

    try:
        if target.is_file():
            findings = scan_file(target, base_dir=target.parent, rules=rules)
        else:
            findings = scan_directory(target, rules=rules)
    except OSError as exc:
        return _emit_error("IOError", 1, str(exc), as_json=args.json)

    if args.json:
        payload = {
            "ok": len(findings) == 0,
            "count": len(findings),
            "rules": list(rules),
            "findings": [f.to_dict() for f in findings],
        }
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(_format_text(findings))

    return 0 if not findings else 2


if __name__ == "__main__":
    sys.exit(main())
