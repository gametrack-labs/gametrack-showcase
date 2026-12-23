"""Swift that is easy to misread line by line. Version 0.1.0 got most of these wrong."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys

import pytest

from swift_compat_lint.cli import main
from swift_compat_lint.rules import scan_directory, scan_source
from swift_compat_lint.source import mask

IOS18 = "x.presentationSizing(.page)\n"
IOS17 = "x.sensoryFeedback(.success, trigger: 1)\n"
FILLER = "  let a = 1\n" * 14
GITHUB_TOKEN = "github" + "_pat_" + "A1b2C3d4e5" * 5


def rules(source: str) -> list[str]:
    return [finding.rule for finding in scan_source(source, "Case.swift")]


@pytest.mark.parametrize(
    "source",
    [
        pytest.param("@available(iOS 17, *)\n@Observable\nfinal class M {}\n", id="attribute-on-type"),
        pytest.param("@available(macOS 14, iOS 17.0, *)\n@Observable class M {}\n", id="attribute-ios-not-first"),
        pytest.param(f"@available(iOS 17, *)\nstruct V {{\n{FILLER}{IOS17}}}\n", id="attribute-far-above"),
        pytest.param(f"@available(iOS, introduced: 17.0)\nfunc f() {{\n{IOS17}}}\n", id="attribute-introduced"),
        pytest.param(
            f"@available(iOS 17, *)\nfunc f(\n  a: Int\n)\n  -> Int\n{{\n{IOS17}}}\n", id="attribute-wrapped-signature"
        ),
        pytest.param(f"if #available(iOS 17, *) {{\n{FILLER}{IOS17}}}\n", id="long-if-block"),
        pytest.param("if #available(iOS 17, *), ok(x.sensoryFeedback(.a, trigger: 1)) {}\n", id="same-condition"),
        pytest.param(f"func f() {{\n guard #available(iOS 17, *) else {{ return }}\n{FILLER}{IOS17}}}\n", id="guard"),
        pytest.param(f"if #unavailable(iOS 17) {{\n a()\n}} else {{\n{IOS17}}}\n", id="else-of-unavailable"),
        pytest.param(f"guard #unavailable(iOS 17) else {{\n{IOS17} return\n}}\n", id="guard-unavailable"),
        pytest.param(f"#if os(macOS)\n{IOS18}#endif\n", id="macos-only"),
        pytest.param(f"#if os(iOS)\na()\n#else\n{IOS18}#endif\n", id="else-of-ios"),
        pytest.param(f"/*\n old:\n {IOS18}*/\n", id="block-comment"),
        pytest.param(f"/* a /* b */ {IOS18} */\n", id="nested-comment"),
        pytest.param("let a = 1 // was @Observable\n", id="trailing-comment"),
        pytest.param('let s = "use .presentationSizing(.page)"\n', id="string"),
        pytest.param('let s = #"a " .presentationSizing(.page)"#\n', id="raw-string"),
        pytest.param(f'let s = """\n{IOS18}"""\n', id="multiline-string"),
        pytest.param('x.onChange(of: a) { _ in b() }\nx.onChange(of: a) { new in b() }\n', id="onchange-one-parameter"),
        pytest.param("x.onChange(of: a) { [weak self] v in b() }\nx.onChange(of: a) { b($0) }\n", id="onchange-ios14"),
        pytest.param("x.onChange(of: a, perform: b)\n", id="onchange-perform"),
        pytest.param("x.animation(.spring(duration: 0.3), value: a)\n", id="spring-works-on-ios13"),
        pytest.param(f"{IOS18.strip()} // swift-compat-lint:disable:this SC001\n", id="disabled-line"),
        pytest.param(f"// swift-compat-lint:disable:next SC001\n{IOS18}", id="disabled-next-line"),
        pytest.param("let s = items.sorted()\nif abs(a - b) > 0.01 { layout() }\n", id="after-a-sort"),
        pytest.param("items.sorted { abs($0.x - target) < abs($1.x - target) }\n", id="sort-by-distance"),
        pytest.param(
            "items.sorted { l, r in\n if abs(l.x - r.x) > 0 { return l.x < r.x }\n return l.id < r.id\n}\n",
            id="exact-comparison",
        ),
        pytest.param('let p = "/Users/Shared/x"\nlet r = "/home/feed"\n', id="not-a-home-directory"),
        pytest.param('let u = "https://example.com/home/news/today"\n', id="web-address"),
        pytest.param('let css = "sk-cube-grid-with-a-long-class-name"\n', id="kebab-case-name"),
    ],
)
def test_correct_code_is_not_reported(source: str) -> None:
    assert rules(source) == []


@pytest.mark.parametrize(
    ("source", "rule"),
    [
        pytest.param(f"if #available(iOS 18, *) {{\n a()\n}}\n{IOS18}", "SC001", id="guard-already-closed"),
        pytest.param(f"if #available(iOS 18, *) {{\n a()\n}} else {{\n{IOS18}}}\n", "SC001", id="else-branch"),
        pytest.param(f"if #unavailable(iOS 18) {{\n{IOS18}}}\n", "SC001", id="inside-unavailable"),
        pytest.param(f"if #unavailable(iOS 18), a {{\n b()\n}} else {{\n{IOS18}}}\n", "SC001", id="else-proves-nothing"),
        pytest.param(f"@available(iOS 18, *)\nfunc a() {{}}\n{IOS18}", "SC001", id="attribute-on-other-function"),
        pytest.param(f"@available(iOS 18, *)\nvar a: Int\n{IOS18}", "SC001", id="attribute-on-stored-property"),
        pytest.param(f"@available(iOS, deprecated: 18)\nfunc f() {{\n{IOS18}}}\n", "SC001", id="deprecated-only"),
        pytest.param(f"if #available(macOS 15, *) {{\n{IOS18}}}\n", "SC001", id="other-platform"),
        pytest.param(f"if #available(iOS 18, macCatalyst 17, *) {{\n{IOS18}}}\n", "SC001", id="lower-on-catalyst"),
        pytest.param(f"// needs #available(iOS 18, *)\n{IOS18}", "SC001", id="guard-in-comment"),
        pytest.param(f'let u = "https://a.b"; {IOS18}', "SC001", id="slashes-in-string"),
        pytest.param('let s = "\\(x.presentationSizing(.page))"\n', "SC001", id="interpolation"),
        pytest.param("let v = a\n  * b(x.presentationSizing(.page))\n", "SC001", id="line-starting-with-star"),
        pytest.param("x.onChange(of: a) { b() }\n", "SC001", id="onchange-no-parameter"),
        pytest.param("x.onChange(of: a) { old, new in b() }\n", "SC001", id="onchange-two-parameters"),
        pytest.param("x.onChange(of: a, initial: true) { b($0) }\n", "SC001", id="onchange-initial"),
        pytest.param(
            "a.sort { l, r in\n guard abs(l.x - r.x) > 1 else { return l.id < r.id }\n return l.x < r.x\n}\n",
            "SC002",
            id="guard-abs",
        ),
        pytest.param("a.sorted(by: { abs($0.x - $1.x) < 0.1 ? $0.id < $1.id : $0.x < $1.x })\n", "SC002", id="ternary"),
        pytest.param("a.sorted { 0.1 > abs($0.x - $1.x) ? $0.id < $1.id : $0.x < $1.x }\n", "SC002", id="reversed"),
        pytest.param(f"a.sorted {{ l, r in\n{FILLER} if abs(l.x - r.x) > 1 {{ return true }}\n}}\n", "SC002", id="long"),
        pytest.param("a.min { l, r in\n let d = l.x - r.x\n return abs(d) > 1 && d < 0\n}\n", "SC002", id="via-variable"),
        pytest.param(
            "static func < (lhs: T, rhs: T) -> Bool {\n if abs(lhs.x - rhs.x) > 1 { return true }\n return false\n}\n",
            "SC002",
            id="comparable-operator",
        ),
        pytest.param("// key: sk-" + "A1b2" * 6 + "\n", "SC003", id="key-in-comment"),
        pytest.param(f'let t = "{GITHUB_TOKEN}"\n', "SC003", id="fine-grained-github-token"),
        pytest.param('let k = "-----BEGIN ' + 'RSA PRIVATE KEY-----"\n', "SC003", id="private-key"),
        pytest.param('let p = "file:///Users/exampledev/x.json"\n', "SC003", id="file-url"),
        pytest.param('let p = "/Users/示例/x.json"\n', "SC003", id="non-ascii-user"),
        pytest.param('let p = "/Users/exampledev"\n', "SC003", id="no-trailing-slash"),
    ],
)
def test_problem_is_reported_once(source: str, rule: str) -> None:
    assert rules(source) == [rule]


def test_mask_keeps_length_and_lines() -> None:
    source = 'a /* é\n */ "x\\"y \\(f("z")) w" // 注释\r\nlet r = #/"/*/#; b "never closed\nc /* open'
    masked = mask(source)
    assert len(masked) == len(source)
    assert [i for i, c in enumerate(masked) if c == "\n"] == [i for i, c in enumerate(source) if c == "\n"]
    assert "f(" in masked and "x" not in masked and "\nc " in masked


def test_line_numbers_match_editors() -> None:
    assert scan_source("let a = 1\u2028\x0c\r\n" + IOS18, "Case.swift")[0].line == 2


def test_target_version_decides_what_is_new() -> None:
    source = "@Observable class A {}\n" + IOS18
    assert [f.line for f in scan_source(source, "Case.swift", target=(17, 0))] == [2]
    assert scan_source(source, "Case.swift", target=(18, 0)) == []


def test_directory_walk(tmp_path: Path) -> None:
    root = tmp_path / "DerivedData" / "App"
    for name in ("Folder.swift", "Pods/Lib", ".build"):
        (root / name).mkdir(parents=True)
    (root / "Pods/Lib/Dep.swift").write_text(IOS18, encoding="utf-8")
    (root / "App.swift").write_text(IOS18, encoding="utf-8")
    (root / "Broken.swift").symlink_to(tmp_path / "missing")
    assert [f.file for f in scan_directory(root)] == ["App.swift"]


@pytest.mark.parametrize("selection", ["", ",", " , "])
def test_cli_rejects_empty_rule_selection(
    selection: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "A.swift").write_text(IOS18, encoding="utf-8")
    assert main([str(tmp_path), "--rules", selection, "--json"]) == 2
    assert json.loads(capsys.readouterr().err)["error"]["code"] == "RuleValidationError"


def test_cli_never_reports_ok_for_nothing(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (tmp_path / "notes.txt").write_text("x", encoding="utf-8")
    for target in (tmp_path, tmp_path / "notes.txt"):
        assert main([str(target), "--json"]) == 1
        assert json.loads(capsys.readouterr().err)["error"]["code"] == "NoSwiftFilesError"


def test_cli_target_and_file_count(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (tmp_path / "A.swift").write_text(IOS18, encoding="utf-8")
    assert main([str(tmp_path), "--target", "18.0", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["files_scanned"] == 1
    with pytest.raises(SystemExit) as stopped:
        main([str(tmp_path), "--target", "new", "--json"])
    assert stopped.value.code == 2
    assert json.loads(capsys.readouterr().err)["error"]["code"] == "UsageError"


def test_runs_as_module(tmp_path: Path) -> None:
    (tmp_path / "A.swift").write_text(IOS18, encoding="utf-8")
    result = subprocess.run(
        [sys.executable, "-m", "swift_compat_lint", str(tmp_path)], capture_output=True, text=True, check=False
    )
    assert (result.returncode, result.stderr) == (2, "")
