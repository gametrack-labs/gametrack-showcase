"""Just enough Swift structure to lint safely: comments, strings, blocks and availability.

This is not a parser. It blanks out comments and string contents, matches brackets,
and works out which iOS version is guaranteed at each position in a file.
"""

from __future__ import annotations

from bisect import bisect_right
from copy import copy
from dataclasses import dataclass
import re

Version = tuple[int, int]
ANY: Version = (0, 0)
NOT_IOS: Version = (10**6, 0)  # code that is never compiled for iOS

_CODE_TOKEN = re.compile(r'//|/\*|#*"""|#*"|#+/|[()\n]')
_COMMENT_EDGE = re.compile(r"/\*|\*/")
_OPEN, _CLOSE = "([{", ")]}"


def mask(source: str) -> str:
    """Blank comments and string contents. Length and line breaks stay the same.

    Code inside ``\\( … )`` interpolations is kept.
    """

    pieces: list[str] = []
    pos = 0
    # Each entry is an open string: [hash count, is multi-line, interpolation depth].
    # Depth 0 means "inside the text", above 0 "inside an interpolation".
    strings: list[list[int]] = []

    def keep(end: int) -> None:
        nonlocal pos
        pieces.append(source[pos:end])
        pos = end

    def blank(end: int) -> None:
        nonlocal pos
        pieces.append(re.sub(r"[^\n]", " ", source[pos:end]))
        pos = end

    while pos < len(source):
        if strings and strings[-1][2] == 0:
            hashes, multiline, _ = strings[-1]
            escape = r"\\" + "#" * hashes
            close = ('"""' if multiline else '"') + "#" * hashes
            stop = "" if multiline else r"|\n"
            match = re.compile(rf"{escape}\(|{escape}[^\n]|{close}{stop}").search(source, pos)
            if match is None:
                blank(len(source))
            elif match.group() == "\\" + "#" * hashes + "(":
                blank(match.start())
                keep(match.end())
                strings[-1][2] = 1
            elif match.group() in (close, "\n"):
                blank(match.start())
                keep(match.end())
                strings.pop()
            else:
                blank(match.end())
            continue

        match = _CODE_TOKEN.search(source, pos)
        if match is None:
            keep(len(source))
            break
        token = match.group()
        keep(match.start())
        if token == "//":
            end = source.find("\n", pos)
            blank(len(source) if end < 0 else end)
        elif token == "/*":
            end = _comment_end(source, pos)
            # An unterminated "/*" is more likely part of a regex literal than a comment.
            keep(match.end()) if end is None else blank(end)
        elif token.endswith('"'):
            keep(match.end())
            strings.append([token.count("#"), int(token.endswith('"""')), 0])
        elif token.endswith("/"):
            end = source.find("/" + "#" * token.count("#"), match.end())
            keep(match.end()) if end < 0 else blank(end)
        else:
            keep(match.end())
            if strings:
                if token == "(":
                    strings[-1][2] += 1
                elif token == ")":
                    strings[-1][2] -= 1
                elif not strings[-1][1]:
                    strings.pop()  # a single-line string cannot continue on the next line
    return "".join(pieces)


def _comment_end(source: str, start: int) -> int | None:
    depth = 0
    for edge in _COMMENT_EDGE.finditer(source, start):
        depth += 1 if edge.group() == "/*" else -1
        if depth == 0:
            return edge.end()
    return None


def match_brackets(code: str) -> dict[int, int]:
    """Map each opening bracket to its closing one in masked code."""

    pairs: dict[int, int] = {}
    stack: list[int] = []
    for match in re.finditer(r"[()\[\]{}]", code):
        char, at = match.group(), match.start()
        if char in _OPEN:
            stack.append(at)
            continue
        opener = _OPEN[_CLOSE.index(char)]
        if any(code[i] == opener for i in stack[-8:]):
            while code[stack[-1]] != opener:
                stack.pop()
            pairs[stack.pop()] = at
    return pairs


# --- Availability -----------------------------------------------------------

_TOKEN = re.compile(
    r"^[ \t]*\#(?P<directive>if|elseif|else|endif)\b(?P<condition>[^\n]*)"
    r"|\#(?P<check>available|unavailable)\s*\((?P<versions>[^)]*)\)"
    r"|@available\s*\((?P<attribute>(?:[^()]|\([^()]*\))*)\)"
    r"|(?<![\w.`#$])(?P<word>if|while|guard|else)\b(?!\s*:)"
    r"|(?P<bracket>[()\[\]{}])",
    re.M,
)
_PLATFORM = re.compile(r"\b(iOS|macCatalyst)\s+(\d+)(?:\.(\d+))?")
_INTRODUCED = re.compile(r"^\s*iOS\s*,.*\bintroduced\s*:\s*(\d+)(?:\.(\d+))?", re.S)
_ONLY_UNAVAILABLE = re.compile(r"\w+\s+#unavailable\s*\([^)]*\)\s*(?:else\s*)?")
_DECLARATION = re.compile(
    r"\b(?:class|struct|enum|actor|protocol|extension|func|var|let|init|subscript|typealias|case|import|macro)\b"
)
_CONTINUES_AFTER = re.compile(r"[,:=(\[&|<]$|->$")
_CONTINUES_BEFORE = re.compile(r"\s*(?:[{.:=,)&|?]|->|(?:where|async|throws|rethrows)\b)")


def _guaranteed(versions: str) -> Version:
    """The iOS version promised by ``iOS 17, macCatalyst 16.4, *``.

    Catalyst uses iOS version numbers, so the lower of the two is what holds everywhere.
    """

    found = [(int(m[2]), int(m[3] or 0)) for m in _PLATFORM.finditer(versions)]
    return min(found) if re.search(r"\biOS\s", versions) and found else ANY


def _builds_for_ios(condition: str) -> bool | None:
    """Evaluate a ``#if`` condition for iOS; ``None`` when it cannot be told."""

    if "&&" in condition:
        parts = [_builds_for_ios(part) for part in condition.split("&&")]
        return False if False in parts else (None if None in parts else True)
    if "||" in condition:
        parts = [_builds_for_ios(part) for part in condition.split("||")]
        return True if True in parts else (None if None in parts else False)
    match = re.fullmatch(r"\s*(!?)\s*os\(\s*(\w+)\s*\)\s*", condition)
    return None if match is None else (match[2] == "iOS") != bool(match[1])


@dataclass
class _Condition:
    """An ``if``/``while``/``guard``/``else`` whose block has not opened yet."""

    word: str
    start: int
    base: Version  # known before any of its own checks
    floor: Version  # known once its checks have passed
    unavailable: Version = ANY
    saw_else: bool = False


@dataclass
class _Block:
    bracket: str
    floor: Version
    pending: _Condition | None = None
    otherwise: Version = ANY  # holds in the ``else`` of this block
    after: Version = ANY  # holds after this block closes (guard … else)
    last_otherwise: Version = ANY  # ``otherwise`` of the child that just closed


class Availability:
    """Answers "which iOS version is guaranteed here?" for positions in masked code."""

    def __init__(self, code: str, brackets: dict[int, int]) -> None:
        self._positions = [0]
        self._floors = [ANY]
        self._declarations: list[tuple[int, int, Version]] = []
        self._walk(code, brackets)

    def at(self, position: int) -> Version:
        floor = self._floors[bisect_right(self._positions, position) - 1]
        return max([floor] + [v for start, end, v in self._declarations if start <= position < end])

    def _walk(self, code: str, brackets: dict[int, int]) -> None:
        stack = [_Block("", ANY)]
        # Per open #if: saved blocks, "some branch already covers iOS", "this branch is not iOS".
        directives: list[tuple[list[_Block], bool, bool]] = []

        for token in _TOKEN.finditer(code):
            block = stack[-1]
            pending = block.pending
            if token["directive"]:
                stack = self._directive(token, stack, directives)
            elif token["check"]:
                version = _guaranteed(token["versions"])
                if pending and token["check"] == "available":
                    pending.floor = max(pending.floor, version)
                elif pending:
                    pending.unavailable = version
            elif token["attribute"] is not None:
                introduced = _INTRODUCED.search(token["attribute"])
                version = (
                    (int(introduced[1]), int(introduced[2] or 0)) if introduced else _guaranteed(token["attribute"])
                )
                if version > ANY:
                    end = _declaration_end(code, token.end(), brackets)
                    self._declarations.append((token.start(), end, version))
            elif token["word"]:
                self._word(token["word"], token.start(), block)
            elif token["bracket"] in _OPEN:
                self._open(token["bracket"], token.start(), code, stack)
            else:
                self._close(_OPEN[_CLOSE.index(token["bracket"])], stack)

            top = stack[-1]
            floor = max(top.floor, top.pending.floor) if top.pending else top.floor
            self._positions.append(token.end())
            self._floors.append(NOT_IOS if any(skip for _, _, skip in directives) else floor)

    @staticmethod
    def _directive(
        token: re.Match[str], stack: list[_Block], directives: list[tuple[list[_Block], bool, bool]]
    ) -> list[_Block]:
        kind = token["directive"]
        if kind == "if":
            ios = _builds_for_ios(token["condition"])
            directives.append(([copy(b) for b in stack], ios is True, ios is False))
        elif directives and kind == "endif":
            directives.pop()
        elif directives:
            saved, covered, _ = directives.pop()
            ios = _builds_for_ios(token["condition"]) if kind == "elseif" else None
            directives.append((saved, covered or ios is True, covered or ios is False))
            return [copy(b) for b in saved]
        return stack

    @staticmethod
    def _word(word: str, start: int, block: _Block) -> None:
        pending = block.pending
        if word == "else" and pending and pending.word == "guard":
            pending.saw_else = True
            return
        if word == "else":
            base = max(block.floor, block.last_otherwise)
        else:
            base = pending.base if pending and pending.word == "else" else block.floor
        block.pending = _Condition(word, start, base, base)

    @staticmethod
    def _open(bracket: str, at: int, code: str, stack: list[_Block]) -> None:
        block = stack[-1]
        pending = block.pending
        if pending is None:
            stack.append(_Block(bracket, block.floor))
        elif bracket != "{" or (pending.word == "guard" and not pending.saw_else):
            stack.append(_Block(bracket, pending.floor))
        else:
            block.pending = None
            only_unavailable = _ONLY_UNAVAILABLE.fullmatch(code, pending.start, at)
            failed = max(pending.base, pending.unavailable) if only_unavailable else pending.base
            if pending.word == "guard":
                stack.append(_Block(bracket, failed, after=pending.floor))
            else:
                stack.append(_Block(bracket, pending.floor, otherwise=failed))

    @staticmethod
    def _close(opener: str, stack: list[_Block]) -> None:
        if not any(b.bracket == opener for b in stack[1:]):
            return
        while stack[-1].bracket != opener:
            stack.pop()
        closed = stack.pop()
        stack[-1].last_otherwise = closed.otherwise
        stack[-1].floor = max(stack[-1].floor, closed.after)


def _declaration_end(code: str, start: int, brackets: dict[int, int]) -> int:
    """End of the declaration that an attribute ending at ``start`` is attached to."""

    keyword = _DECLARATION.search(code, start)
    if keyword is None:
        return len(code)
    pos = keyword.end()
    while pos < len(code):
        match = re.compile(r"[(\[{\n]|[)\]}]").search(code, pos)
        if match is None:
            return len(code)
        at = match.start()
        if code[at] in _OPEN:
            if at not in brackets:
                return len(code)
            pos = brackets[at] + 1
        elif code[at] in _CLOSE:
            return at
        elif _CONTINUES_AFTER.search(code[pos - 1 : at].rstrip()) or _CONTINUES_BEFORE.match(code, at):
            pos = at + 1
        else:
            return at
    return len(code)
