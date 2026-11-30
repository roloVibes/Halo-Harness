"""tests.test_docs_links -- H14b brief: "README renders on GitHub (no
broken relative links -- add a link-check test)". Scans every Markdown
`[text](path)` link in README.md and docs/**/*.md; a relative (non-URL,
non-mailto, non-pure-anchor) link must resolve to a real file on disk
(a `#fragment` is stripped before checking -- this does not verify the
fragment names a real heading, only that the FILE exists). Pure text scan,
no network, no subprocess.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, new_registry, print_results, run_all

REPO_DIR = Path(__file__).resolve().parent.parent
test, TESTS = new_registry()

# `[text](target)` -- text may contain nested `[...]` (e.g. an inline-code
# span with brackets is rare in these docs, so a non-greedy match is fine);
# target is everything up to the first unescaped `)` or whitespace (a
# Markdown title suffix, `"..."`, is not used anywhere in this repo's own
# docs, so it isn't specially handled here).
_LINK_RE = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")


def _markdown_files() -> list:
    files = [REPO_DIR / "README.md"]
    files += sorted((REPO_DIR / "docs").rglob("*.md"))
    return [f for f in files if f.is_file() and "tui-snapshots" not in str(f)]


def _is_external_or_special(target: str) -> bool:
    if target.startswith("#"):
        return True  # a same-file anchor -- no separate file to check
    if target.startswith("mailto:"):
        return True
    scheme = urlparse(target).scheme
    return scheme in ("http", "https", "ftp", "mailto")


def _check_file_links(path: Path) -> "list[str]":
    text = path.read_text(encoding="utf-8", errors="replace")
    problems: list = []
    for m in _LINK_RE.finditer(text):
        target = m.group(1)
        if _is_external_or_special(target):
            continue
        # Strip a trailing #fragment (checked against the FILE existing,
        # not the fragment/heading -- see module docstring).
        file_part = target.split("#", 1)[0]
        if not file_part:
            continue  # "#fragment" already handled above; an empty
            # file_part here would only happen for a target that was
            # JUST "#..." (already caught) -- defensive, not reachable.
        resolved = (path.parent / file_part).resolve()
        # 3.6.0.34: Windows drops trailing dots and spaces from a path part ("docs/..." is "docs" there), so such a
        # target passed on Windows and was broken on Linux and macOS: it is called broken on every system.
        odd = any(p not in (".", "..") and p.rstrip(". ") != p for p in file_part.replace("\\", "/").split("/"))
        # A link to a directory (e.g. "[docs/](..)") is valid on GitHub too
        # -- it renders that directory's own file listing.
        if odd or (not resolved.is_file() and not resolved.is_dir()):
            line_no = text.count("\n", 0, m.start()) + 1
            problems.append(f"{_shown(path)}:{line_no}: broken relative link {target!r} "
                             f"-> {resolved} does not exist")
        elif not _spelled_as_listed(path.parent, file_part):
            line_no = text.count("\n", 0, m.start()) + 1
            problems.append(f"{_shown(path)}:{line_no}: broken relative link {target!r} "
                             f"-> a name in it is spelled in another letter case than the folder lists it")
    return problems


def _spelled_as_listed(start: Path, file_part: str) -> bool:
    """3.6.0.34: True when every name in the link is spelled, letter for letter, as its folder lists it. Windows and
    a Mac's default disk open `real.md` for a file named `Real.md`; Linux and GitHub do not. Only for a link that
    was found to exist; a rooted target is left to the check above."""
    import os
    import unicodedata
    if file_part.startswith(("/", "\\")) or Path(file_part).is_absolute():
        return True
    cur = start
    for part in file_part.replace("\\", "/").split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            cur = cur.parent
            continue
        try:
            names = {unicodedata.normalize("NFC", n) for n in os.listdir(cur)}
        except OSError:
            return True  # not a folder that can be listed: nothing to hold the name against
        if unicodedata.normalize("NFC", part) not in names:
            return False
        cur = cur / part
    return True


def _shown(path: Path) -> str:
    """The page as a message names it: from the repository's root, or whole for a page outside it (a test's own)."""
    try:
        return str(path.relative_to(REPO_DIR))
    except ValueError:
        return str(path)


@test
def test_no_broken_relative_links_in_readme_and_docs(ctx: Ctx):
    files = _markdown_files()
    ctx.check("at least one Markdown file was found to scan", files)
    all_problems: list = []
    for path in files:
        all_problems.extend(_check_file_links(path))
    ctx.check("no broken relative links found:\n  " + "\n  ".join(all_problems), not all_problems)


@test
def test_a_link_that_only_windows_resolves_is_broken_on_every_system(ctx: Ctx):
    """3.6.0.34: a quoted sentence in docs/CORRECTIONS.md held the link `[...](...)`. Windows drops trailing dots from
    a path, so `docs/...` resolved to `docs` itself and this check passed there, and on the PC's gate, while the Linux
    and macOS suites rightly went red in CI. A path part that ends in a dot or a space (other than `.` and `..`) is
    now called broken on every system; real links to a file, a folder and the parent folder still pass."""
    import tempfile
    # the pages of this test are made OUTSIDE the tree: a run that is killed leaves nothing under docs/, where the
    # check above would find its broken links on the next run (3.6.0.34, the review's note R34-N3)
    made = Path(tempfile.mkdtemp(prefix="docs-links-"))
    try:
        (made / "real.md").write_text("x\n", encoding="utf-8")
        page = made / "page.md"
        page.write_text("[a](...)\n[b](real.md)\n[c](..)\n[d](./real.md#part)\n[e](real.md.)\n[f](.../real.md)\n", encoding="utf-8")
        got = _check_file_links(page)
        bad = sorted(x.split("broken relative link ")[1].split(" ->")[0] for x in got)
        ctx.check(f"the three links that end a path part in a dot are broken, the three real ones pass, got {bad}",
                  bad == ["'...'", "'.../real.md'", "'real.md.'"])
    finally:
        import shutil
        shutil.rmtree(made, ignore_errors=True)


@test
def test_a_link_in_another_letter_case_is_broken_on_every_system(ctx: Ctx):
    """3.6.0.34 (the review's note R34-N2): the same kind of gap as the dots. Windows, and a Mac's default disk, open
    `real.md` for a file named `Real.md`; Linux and GitHub do not. A link is held against the names the folder
    lists, letter for letter, on every system. Red before: on Windows both wrong spellings passed."""
    import tempfile
    made = Path(tempfile.mkdtemp(prefix="docs-links-case-"))
    try:
        (made / "Sub").mkdir()
        (made / "Sub" / "Real.md").write_text("x\n", encoding="utf-8")
        page = made / "page.md"
        page.write_text("[a](Sub/Real.md)\n[b](Sub/real.md)\n[c](sub/Real.md#x)\n[d](./Sub/Real.md#part)\n[e](Sub)\n[f](SUB)\n",
                        encoding="utf-8")
        got = _check_file_links(page)
        bad = sorted(x.split("broken relative link ")[1].split(" ->")[0] for x in got)
        ctx.check(f"the three links spelled in another letter case are broken, the three true ones pass, got {bad}",
                  bad == ["'SUB'", "'Sub/real.md'", "'sub/Real.md#x'"])
    finally:
        import shutil
        shutil.rmtree(made, ignore_errors=True)


@test
def test_readme_and_harness_index_actually_contain_links(ctx: Ctx):
    """A cheap canary against this test silently checking nothing: the
    README's own Documentation table and the docs/harness/ index are both
    expected to contain real Markdown links, not just backtick mentions."""
    readme = (REPO_DIR / "README.md").read_text(encoding="utf-8")
    ctx.check("README.md contains at least 5 Markdown links", len(_LINK_RE.findall(readme)) >= 5)
    harness_index = (REPO_DIR / "docs" / "harness" / "README.md").read_text(encoding="utf-8")
    ctx.check("docs/harness/README.md contains at least 5 Markdown links",
              len(_LINK_RE.findall(harness_index)) >= 5)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
