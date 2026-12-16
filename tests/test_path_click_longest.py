"""tests.test_path_click_longest -- 3.6.0.39, X8: a full path with a space, in Studio (no window, no server).

The owner: "I want to click on files in the chat of halo harness and then it open a browser to where that file is. So
tired of copying locations. It should work for Linux Kali, macOS, and windows"; later: "I do not want the file to just
open, the folder that holds it should open up and the file should be highlighted".

Studio's page draws an unquoted full path up to its first space or tab and sends the rest of its line (`more`).
halo_harness/reveal.py `longest(path, more)` finds the longest full path that is there among `path` and the words of
`more` (the terminal's rule: at most 8 pieces, the sentence's marks off the end), with at most 16 looks, every look
through `reveal.target` as the text stands (never a network path; nothing climbs out of the root `path` names), and
`looks_full` says what is no short name. Nothing here starts a program: `longest` only looks.
"""
from __future__ import annotations

TIER = "fast"

import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, new_registry, print_results, run_all  # noqa: E402

test, TESTS = new_registry()


class _Target:
    """reveal.target wrapped: records every text it is given, then asks the real one."""

    def __init__(self, reveal):
        self.reveal = reveal
        self.real = reveal.target
        self.seen: list = []

    def __enter__(self):
        def target(path):
            self.seen.append(path)
            return self.real(path)
        self.reveal.target = target
        return self

    def __exit__(self, *exc):
        self.reveal.target = self.real
        return False


class _DiskCalls:
    """Every os.stat / os.lstat / Path.exists / Path.is_dir call, recorded (then made as asked)."""

    def __enter__(self):
        self.seen: list = []
        self._saved = [(os, "stat", os.stat), (os, "lstat", os.lstat), (Path, "exists", Path.exists),
                       (Path, "is_dir", Path.is_dir)]
        for owner, name, real in self._saved:
            setattr(owner, name, self._wrap(name, real))
        return self

    def _wrap(self, name, real):
        def rec(*a, **kw):
            self.seen.append((name, str(a[0]) if a else ""))
            return real(*a, **kw)
        return rec

    def __exit__(self, *exc):
        for owner, name, real in self._saved:
            setattr(owner, name, real)
        return False


def _tree():
    root = Path(tempfile.mkdtemp(prefix="zq-longest-")).resolve()
    (root / "a folder").mkdir()
    (root / "a folder" / "note one.txt").write_text("1\n", encoding="utf-8")
    (root / "two  spaces x.md").write_text("2\n", encoding="utf-8")
    return root


@test
def test_the_longest_path_that_is_there_is_found_from_the_words_after_it(ctx: Ctx):
    """A folder with a space; a file with two spaces in a row; the sentence's full stop after the path; nothing
    there; the answer counts the characters of `more` it took."""
    from halo_harness import reveal
    root = _tree()
    note = root / "a folder" / "note one.txt"
    head = str(root / "a")
    rest = str(note)[len(head):]  # " folder/note one.txt" (with this system's separator)
    got = reveal.longest(head, rest + ". Then more words")
    ctx.check(f"a folder with a space: the whole path, {len(rest)} characters taken, got {got}",
              got == (str(note), len(rest)))
    got = reveal.longest(head, rest)
    ctx.check(f"the path ends the line: the same, got {got}", got == (str(note), len(rest)))
    got = reveal.longest(head, rest + "\t(see)")
    ctx.check(f"a tab after it: the same, got {got}", got == (str(note), len(rest)))
    two = str(root / "two")
    got = reveal.longest(two, "  spaces x.md, done")
    ctx.check(f"a file with two spaces in a row: taken whole, the comma left, got {got}",
              got == (str(root / "two  spaces x.md"), len("  spaces x.md")))
    got = reveal.longest(head, " nothing/here.md then")
    ctx.check(f"nothing longer there: the path itself and 0, got {got}", got == (head, 0))
    got = reveal.longest(str(root / "a folder"), " is where it is")
    ctx.check(f"the path itself is there and nothing longer: 0, got {got}", got == (str(root / "a folder"), 0))
    got = reveal.longest(str(root / "gone"), " and away")
    ctx.check(f"nothing at all there: the path itself and 0, got {got}", got == (str(root / "gone"), 0))


@test
def test_eight_pieces_and_400_characters_and_no_more(ctx: Ctx):
    """At most 7 words of `more` (8 pieces with the path), at most 400 characters in all, at most 16 looks; every
    look is `reveal.target` with the text as it stands."""
    from halo_harness import reveal
    root = Path(tempfile.mkdtemp(prefix="zq-longest-")).resolve()
    eight = root / "p1 p2 p3 p4 p5 p6 p7 p8"
    eight.write_text("8\n", encoding="utf-8")
    nine = root / "q1 q2 q3 q4 q5 q6 q7 q8 q9"
    nine.write_text("9\n", encoding="utf-8")
    with _Target(reveal) as t:
        got = reveal.longest(str(root / "p1"), " p2 p3 p4 p5 p6 p7 p8")
        ctx.check(f"8 pieces: found, got {got}", got == (str(eight), len(" p2 p3 p4 p5 p6 p7 p8")))
        t.seen.clear()
        got = reveal.longest(str(root / "q1"), " q2 q3 q4 q5 q6 q7 q8 q9")
        ctx.check(f"9 pieces: not taken, got {got}", got == (str(root / "q1"), 0))
        ctx.check(f"9 pieces: 7 looks, the longest of 8 pieces first, got {len(t.seen)}",
                  len(t.seen) == 7 and t.seen[0] == str(root / "q1 q2 q3 q4 q5 q6 q7 q8"))
        ctx.check("each look is the path and the words as they stand",
                  all(s.startswith(str(root / "q1")) and s in str(nine) for s in t.seen))
        t.seen.clear()
        reveal.longest(str(root / "z"), " a. b, c; d: e! f? g) h")
        ctx.check(f"the sentence's marks: each word with and without them, at most 16 looks, got {len(t.seen)}",
                  0 < len(t.seen) <= 16 and str(root / "z a. b, c; d: e! f? g)") in t.seen
                  and str(root / "z a. b, c; d: e! f? g") in t.seen)
        head = str(root / "x")
        word = "n" * (400 - len(head) - 1)  # head + " " + word: 400 characters
        t.seen.clear()
        reveal.longest(head, " " + word)
        ctx.check(f"400 characters in all: looked at, got {[len(s) for s in t.seen]}",
                  t.seen == [head + " " + word])
        t.seen.clear()
        got = reveal.longest(head, " " + word + "n")
        ctx.check(f"401 characters in all: never looked at, got {got[1]} {[len(s) for s in t.seen]}",
                  got == (head, 0) and t.seen == [])


@test
def test_a_network_path_is_refused_before_any_look(ctx: Ctx):
    """A network `path` (two leading slashes of either kind, mixed too), or one `more` would make (a quote cleaned off
    its front), or a line break: (path, 0) and not one look on the disk. A `..` as a piece of `more` is never looked
    at either (a review's finding: Windows folds it before it asks the disk, so the look would say whether any path
    of the drive is there)."""
    from halo_harness import reveal
    with _DiskCalls() as d, _Target(reveal) as t:
        cases = [("//gpu-box/share/x", " y.md"), ("\\\\gpu-box\\share\\x", " y.md"), ('"', " //gpu-box/share/x.md"),
                 ("'", " \\\\gpu-box\\share\\x.md"), ("/srv/a", " b\nc"), ("/srv/a", " b\x00c"), ("", " x"),
                 ("/srv/a", ""), ("/\\gpu-box\\share\\a", " b c"), ("\\/gpu-box/share/a", " b c"),
                 ("\\??\\UNC\\gpu-box\\share\\a", " b c"), ('"', " /\\gpu-box/share/x.md")]
        got = [reveal.longest(p, m) for p, m in cases]
        ctx.check(f"each answers the path and 0, got {got}", got == [(p, 0) for p, _ in cases])
        named = [c for c in d.seen if "gpu-box" in c[1]]
        ctx.check(f"nothing on the disk was asked about a network name, got {named}", named == [])
        ctx.check(f"target was never asked about a network text, got {t.seen}",
                  all("gpu-box" not in s for s in t.seen))
    root = _tree()
    there = root / "a folder" / "note one.txt"
    ctx.check(f"the file the climbs end at is there: {there}", there.is_file())
    climbs = [" folder/../a folder/note one.txt", " x/../a folder/note one.txt", " x\\..\\a folder\\note one.txt",
              " folder/ .. /a folder/note one.txt", " folder/..", " .."]
    for climb in climbs:
        with _DiskCalls() as d, _Target(reveal) as t:
            got = reveal.longest(str(root / "a"), climb)
        ctx.check(f"a `..` piece in more ({climb!r}): the path and 0, target never asked, the disk never asked, "
                  f"got {got[1]} {t.seen} {d.seen[:2]}", got == (str(root / "a"), 0) and t.seen == [] and d.seen == [])
    with _Target(reveal) as t:
        got = reveal.longest(str(root / "a"), " folder/note one.txt..")
    ctx.check(f"two dots that are no piece of their own (a sentence's end) are no step up: looked at, got {got[1]}",
              got == (str(root / "a") + " folder/note one.txt", len(" folder/note one.txt")))
    # 3.6.0.39, a review's finding: ONE candidate may fold away on Windows although `more` as a whole holds no `..`
    # piece. ` x\.. more`: the candidate that ends at ` x\..` is the folder of `path` itself. A lone ` .` adds only
    # what Windows drops from a name's end: the candidate would be `path`, and its look would say whether the CUT
    # path is there. Neither is ever looked at; the other candidates are looked at as they stand.
    for more in (" .", "  .", " ...", " . ", " .\t", " . ."):
        with _DiskCalls() as d, _Target(reveal) as t:
            got = reveal.longest(str(root / "a"), more)
        ctx.check(f"only dots and spaces after the path ({more!r}): the path and 0, not one look, got {got[1]} "
                  f"{t.seen} {d.seen[:2]}", got == (str(root / "a"), 0) and t.seen == [] and d.seen == [])
    for more, folded in ((" x\\.. more", " x\\.."), (" x/.. more", " x/.."), (" x/ .. more", " x/ .."),
                         (" x/... more", " x/...")):
        with _Target(reveal) as t:
            got = reveal.longest(str(root / "a"), more)
        ctx.check(f"{more!r}: the candidate that folds away is never looked at, the others are, got {t.seen}",
                  got == (str(root / "a"), 0) and str(root / "a") + folded not in t.seen
                  and str(root / "a") + more in t.seen)


@test
def test_what_looks_full_is_no_short_name(ctx: Ctx):
    """reveal.looks_full: empty, a network text, a leading `/`, `\\` or `~`, a drive; a short name is not; the old
    private name is the same function."""
    from halo_harness import reveal
    yes = ["", "  ", "/srv/a.md", "\\x\\y", "~/a.md", "~x", "C:\\a", "c:/a", "//gpu-box/s", "\\\\gpu-box\\s",
           '"/srv/a"']
    no = ["src/app.py", "README.md", "./run", ".\\run.ps1", "C:x", "a:b"]
    ctx.check(f"full-looking: {yes}", all(reveal.looks_full(x) for x in yes))
    ctx.check(f"short: {no}", not any(reveal.looks_full(x) for x in no))
    ctx.check("reveal._looks_full is looks_full", reveal._looks_full is reveal.looks_full)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
