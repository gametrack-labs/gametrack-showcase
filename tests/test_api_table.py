"""Check every SC001 entry against Apple's SDK by asking the Swift compiler.

Version 0.1.0 claimed `.spring(duration:)` needs iOS 17. It does not. This test keeps
versions from being written down from memory. It needs macOS with Xcode.
"""

from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import re
import shutil
import subprocess

import pytest

from swift_compat_lint.rules import API_TABLE, ON_CHANGE, scan_source

VIEW = "struct Sample: View {{ var body: some View {{ {} }} }}"
SAMPLES = {
    "@Observable": "@Observable class Sample {}",
    "@Bindable": "struct Sample<T: AnyObject & Observation.Observable> { @Bindable var model: T }",
    "ContentUnavailableView": VIEW.format('ContentUnavailableView("a", systemImage: "b")'),
    "containerRelativeFrame": VIEW.format('Text("a").containerRelativeFrame(.horizontal)'),
    "contentMargins": VIEW.format('Text("a").contentMargins(8)'),
    "defaultScrollAnchor": VIEW.format("ScrollView {}.defaultScrollAnchor(.bottom)"),
    "focusEffectDisabled": VIEW.format('Text("a").focusEffectDisabled()'),
    "inspector(isPresented:)": VIEW.format('Text("a").inspector(isPresented: .constant(true)) {}'),
    "keyframeAnimator": VIEW.format(
        'Text("a").keyframeAnimator(initialValue: 0.0, trigger: 1) { view, _ in view }'
        " keyframes: { _ in LinearKeyframe(1, duration: 1) }"
    ),
    "listSectionSpacing": VIEW.format("List {}.listSectionSpacing(3)"),
    "onKeyPress": VIEW.format('Text("a").onKeyPress(.space) { .handled }'),
    "phaseAnimator": VIEW.format('Text("a").phaseAnimator([1, 2]) { view, _ in view }'),
    "scrollClipDisabled": VIEW.format("ScrollView {}.scrollClipDisabled()"),
    "scrollPosition(id:)": VIEW.format("ScrollView {}.scrollPosition(id: .constant(1 as Int?))"),
    "scrollTargetBehavior": VIEW.format("ScrollView {}.scrollTargetBehavior(.paging)"),
    "scrollTransition": VIEW.format('Text("a").scrollTransition { view, _ in view }'),
    "sensoryFeedback": VIEW.format('Text("a").sensoryFeedback(.success, trigger: 1)'),
    "symbolEffect": VIEW.format('Text("a").symbolEffect(.bounce, value: 1)'),
    "toolbarTitleDisplayMode": VIEW.format('Text("a").toolbarTitleDisplayMode(.inline)'),
    "matchedTransitionSource": "struct Sample: View { @Namespace var space; var body: some View "
    '{ Text("a").matchedTransitionSource(id: 1, in: space) } }',
    "navigationTransition": VIEW.format('Text("a").navigationTransition(.automatic)'),
    "onScrollGeometryChange": VIEW.format(
        "ScrollView {}.onScrollGeometryChange(for: CGFloat.self) { $0.contentOffset.y } action: { _, _ in }"
    ),
    "onScrollPhaseChange": VIEW.format("ScrollView {}.onScrollPhaseChange { _, _ in }"),
    "presentationSizing": VIEW.format('Text("a").presentationSizing(.page)'),
    "sidebarAdaptable": VIEW.format('TabView { Text("a") }.tabViewStyle(.sidebarAdaptable)'),
    "glassEffect": VIEW.format('Text("a").glassEffect()'),
    ON_CHANGE: VIEW.format('Text("a").onChange(of: 1) {}'),
}
VERSIONS = {**{name: version for name, _, version in API_TABLE}, ON_CHANGE: (17, 0)}


def _errors(source: Path, target: tuple[int, int]) -> str:
    sdk = ["xcrun", "--sdk", "iphonesimulator"]
    triple = "arm64-apple-ios{}.{}-simulator".format(*target)
    command = [*sdk, "swiftc", "-typecheck", "-target", triple, str(source)]
    result = subprocess.run(command, capture_output=True, text=True, check=False, timeout=300)
    return "\n".join(line for line in result.stderr.splitlines() if re.match(r"\S.*error:", line))


def test_every_entry_has_a_sample_that_the_linter_reports() -> None:
    assert SAMPLES.keys() == VERSIONS.keys()
    for name, sample in SAMPLES.items():
        messages = [f.message for f in scan_source(sample, "Sample.swift")]
        assert any(message.startswith(f"{name} requires iOS {VERSIONS[name][0]}+") for message in messages), name
        assert scan_source(sample, "Sample.swift", target=VERSIONS[name]) == [], name


@pytest.mark.skipif(shutil.which("xcrun") is None, reason="needs Xcode")
def test_versions_match_the_sdk(tmp_path: Path) -> None:
    def check(name: str) -> str | None:
        source = tmp_path / f"{abs(hash(name))}.swift"
        source.write_text(f"import SwiftUI\nimport Observation\n{SAMPLES[name]}\n", encoding="utf-8")
        version = VERSIONS[name]
        at_version = _errors(source, version)
        if "has no member" in at_version and version[0] >= 26:
            return None  # the installed SDK predates this API
        if at_version:
            return f"{name}: does not compile for iOS {version}:\n{at_version}"
        before = _errors(source, (version[0] - 1 if version[0] != 26 else 18, 4))
        if f"only available in iOS {version[0]}.{version[1]} or newer" not in before:
            return f"{name}: already available before iOS {version}"
        return None

    with ThreadPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
        problems = [problem for problem in pool.map(check, SAMPLES) if problem]
    assert not problems, "\n".join(problems)
