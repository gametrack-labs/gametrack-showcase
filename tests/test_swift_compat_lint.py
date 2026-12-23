"""Unit and CLI contract tests for swift-compat-lint."""

from __future__ import annotations

import json
from pathlib import Path
import pytest

from swift_compat_lint.cli import main
from swift_compat_lint.rules import scan_directory, scan_source


def test_sc001_flags_unguarded_ios17_and_ios18_apis() -> None:
    src = """
    import SwiftUI
    @Observable
    final class Model {}
    struct V: View {
        var body: some View {
            Text("hi").presentationSizing(.page)
        }
    }
    """
    findings = scan_source(src, "Sample.swift")
    assert [f.rule for f in findings] == ["SC001", "SC001"]
    assert [f.line for f in findings] == [3, 7]


def test_sc001_allows_available_guard_and_comments() -> None:
    src = """
    // @Observable is only used on iOS 17+
    if #available(iOS 18, *) {
        Text("hi").presentationSizing(.page)
    }
    """
    assert scan_source(src, "Guarded.swift") == []


def test_sc001_rejects_insufficient_available_version() -> None:
    src = """
    if #available(iOS 17, *) {
        Text("hi").presentationSizing(.page)
    }
    """
    findings = scan_source(src, "UnderGuarded.swift")
    assert len(findings) == 1
    assert findings[0].rule == "SC001"


def test_sc002_flags_epsilon_comparator_inside_sorted() -> None:
    src = """
    let out = items.sorted { lhs, rhs in
        if abs(lhs.score - rhs.score) > 0.01 {
            return lhs.score > rhs.score
        }
        return lhs.id < rhs.id
    }
    """
    findings = scan_source(src, "Sorter.swift")
    assert len(findings) == 1
    assert findings[0].rule == "SC002"
    assert findings[0].category == "strict-weak-order"


def test_sc002_ignores_epsilon_check_outside_sort() -> None:
    src = """
    if abs(current - target) > 0.01 {
        updateLayout()
    }
    """
    assert scan_source(src, "Layout.swift") == []


def test_sc003_flags_home_path_and_synthetic_secret_without_leaking_value() -> None:
    fake_key = "sk-" + ("A1b2" * 6)
    src = f"""
    let cfg = "/Users/exampledev/config.json"
    let token = "{fake_key}"
    // Comments are published too: "/Users/commented/notes.txt"
    """
    findings = scan_source(src, "Config.swift")
    assert [(f.rule, f.line) for f in findings] == [("SC003", 2), ("SC003", 3), ("SC003", 4)]
    for finding in findings:
        assert fake_key not in finding.message
        assert "exampledev" not in finding.message


def test_cli_json_pass_and_violations_exit_codes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    clean_file = tmp_path / "Clean.swift"
    clean_file.write_text('let greeting = "hello"\n', encoding="utf-8")
    assert main([str(tmp_path), "--json"]) == 0
    ok_payload = json.loads(capsys.readouterr().out)
    assert ok_payload["ok"] is True
    assert ok_payload["count"] == 0

    bad_file = tmp_path / "Bad.swift"
    bad_file.write_text("@Observable class Foo {}\n", encoding="utf-8")
    assert main([str(tmp_path), "--json"]) == 2
    fail_payload = json.loads(capsys.readouterr().out)
    assert fail_payload["ok"] is False
    assert fail_payload["count"] == 1
    assert fail_payload["findings"][0]["rule"] == "SC001"


def test_cli_rule_filter_and_error_contracts(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    sample = tmp_path / "Mixed.swift"
    sample.write_text('@Observable class Foo {}\nlet p = "/Users/dev/a"\n', encoding="utf-8")
    assert main([str(sample), "--rules", "SC003", "--json"]) == 2
    filtered = json.loads(capsys.readouterr().out)
    assert [f["rule"] for f in filtered["findings"]] == ["SC003"]

    assert main([str(tmp_path / "missing"), "--json"]) == 1
    err_payload = json.loads(capsys.readouterr().err)
    assert err_payload["ok"] is False
    assert err_payload["error"]["code"] == "PathNotFoundError"

    assert main([str(sample), "--rules", "SC999", "--json"]) == 2
    bad_rule = json.loads(capsys.readouterr().err)
    assert bad_rule["error"]["code"] == "RuleValidationError"


def test_scan_directory_skips_build_artifacts(tmp_path: Path) -> None:
    build_dir = tmp_path / ".build"
    build_dir.mkdir()
    (build_dir / "Generated.swift").write_text("@Observable class Gen {}\n", encoding="utf-8")
    (tmp_path / "App.swift").write_text("struct App {}\n", encoding="utf-8")
    assert scan_directory(tmp_path) == []
