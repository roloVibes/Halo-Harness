"""tests.test_whatsnew -- what a version changed, without the repo (Halo 3.3.16.2, "from a session's own review":
a `uv tool install` carries no CHANGELOG.md):

1. the package ships halo_harness/data/changelog.md, whose newest entry is CHANGELOG.md's newest dated one (a
   release refreshes it: scripts/release.py's set_changelog_date writes it), at most twelve, all dated;
2. `halo whatsnew`: the installed version's summary and each `###` heading with its first line; `<version>`,
   `--full`, `--since`, `--summary`; a version not shipped exits 1 and says which are;
3. `/whatsnew` is a slash command with the same text;
4. after `halo update` installs a newer version, its last lines are the new summary and "halo whatsnew for the
   rest" (nothing extra when the version did not move; a failed install exits 1).
No model call, no network. Run: python -m tests.test_whatsnew
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, new_registry, print_results, run_all  # noqa: E402

test, TESTS = new_registry()
REPO = Path(__file__).resolve().parent.parent
SAMPLE = """# Changelog

## [9.1.0] - unreleased

**Not out yet.** Nothing here ships.

## [9.0.1] - 2026-02-02

**The small fix.** One thing was wrong. Now it is right. A third sentence.

### Fixed

- **The thing** now works on every box,
  even the slow one.

### Docs

- One page.

## [9.0.0] - 2026-01-01

**The big one.** Everything changed.
"""


_CORRECTION = re.compile(r"^\s+Correction \(\d{4}-\d{2}-\d{2}, in \d+(?:\.\d+)+\): ")


def _as_shipped(body: str) -> str:
    """A released entry as its release shipped it: without the dated corrections added under it afterwards (an
    indented `Correction (<date>, in <version>): ...` line and its indented lines; docs/CORRECTIONS.md). Released
    notes are not rewritten, so a correction reaches the packaged copy with the next release's refresh."""
    out, inside = [], False
    for line in body.split("\n"):
        inside = bool(_CORRECTION.match(line)) or (inside and line.startswith(" ") and line.strip() != "")
        if not inside:
            out.append(line)
    return "\n".join(out)


@test
def test_the_packaged_copy_is_the_newest_dated_entries(ctx: Ctx):
    from halo_harness import whatsnew as W
    shipped = W.load()
    dated = [e for e in W.entries((REPO / "CHANGELOG.md").read_text(encoding="utf-8")) if e.dated]
    ctx.check(f"it ships, got {len(shipped)} entries", 0 < len(shipped) <= W.KEEP and all(e.dated for e in shipped))
    ctx.check(f"its newest entry is CHANGELOG.md's newest dated one, got {shipped[0].version if shipped else None} vs "
              f"{dated[0].version}", shipped and shipped[0].version == dated[0].version
              and _as_shipped(shipped[0].body).strip() == _as_shipped(dated[0].body).strip())
    sample = "- **A thing.** It did\n  this.\n  Correction (2026-11-29, in 3.6.0.33): it did\n  not.\n- Next.\n"
    ctx.check("only a dated correction and its own lines are left out of the comparison",
              _as_shipped(sample) == "- **A thing.** It did\n  this.\n- Next.\n")
    text = W.packaged(SAMPLE)
    ctx.check("an unreleased entry never ships", "9.1.0" not in text and "## [9.0.1] - 2026-02-02" in text)


@test
def test_the_command_says_what_changed(ctx: Ctx):
    from halo_harness import whatsnew as W
    from halo_harness.whatsnew_cli import MORE, text_for
    rows = W.entries(W.packaged(SAMPLE))
    code, text = text_for(rows=rows, installed="9.0.1")
    ctx.check(f"the installed version: two sentences, the headings and their first line, got {text!r}",
              code == 0 and "The small fix. One thing was wrong." in text and "A third" not in text
              and "Fixed:\n  The thing now works on every box," in text and "Docs:\n  One page." in text
              and text.rstrip().endswith(f"{MORE} (--full)"))
    code, text = text_for("9.0.1", full=True, rows=rows)
    ctx.check("--full: the whole entry", code == 0 and "even the slow one." in text)
    code, text = text_for(since="9.0.0", rows=rows)
    ctx.check(f"--since: every entry after it, got {text[:40]!r}", code == 0 and "9.0.1" in text and "The big one" not in text)
    code, text = text_for(only_summary=True, rows=rows, installed="9.0.0")
    ctx.check(f"--summary, got {text!r}", code == 0 and text == "The big one. Everything changed.")
    code, text = text_for("8.0.0", rows=rows)
    ctx.check(f"a version not shipped: exit 1 and which are, got {text!r}", code == 1 and "9.0.1, 9.0.0" in text)
    code, text = text_for(rows=rows, installed="9.1.0")
    ctx.check("an unreleased install: the newest shipped entry, said so", code == 0 and "no dated entry for 9.1.0" in text)
    code, text = text_for(rows=[])
    ctx.check("no data file: one line saying so", code == 1 and "no changelog ships with this install" in text)
    from halo_harness.whatsnew_cli import cmd_whatsnew
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = cmd_whatsnew(["--summary"])
    ctx.check(f"halo whatsnew --summary on the real data, got {rc} {out.getvalue()[:80]!r}", rc == 0 and out.getvalue().strip())


@test
def test_the_slash_command(ctx: Ctx):
    from halo_harness.commands.registry import Registry
    reg = Registry.discover(Path(os.environ.get("BRIDGE_TEST_HOME") or tempfile.mkdtemp()))
    cmd = reg.resolve("whatsnew")
    ctx.check("/whatsnew is registered", cmd is not None)
    from halo_harness.whatsnew_cli import slash_text
    ctx.check("its text is the command's", slash_text("--summary") and "halo whatsnew" in slash_text("--bogus"))


@test
def test_after_update_the_last_lines_are_the_new_summary(ctx: Ctx):
    from halo_harness.whatsnew_cli import after_update
    calls = []

    packs = {"packs": [{"id": "fleet", "version": "1.0.0", "ships": "1.0.1"}, {"id": "coach", "version": "1.0.0", "ships": ""}]}

    def run_fn(cmd, **kw):
        calls.append(cmd)
        if cmd[1:3] == ["pack", "list"]:  # 3.4.1.0 R5 (defect 30): the new install's word on the packs
            return SimpleNamespace(returncode=0, stdout=json.dumps(packs))
        return SimpleNamespace(returncode=0, stdout="The small fix. One thing was wrong.\n")
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = after_update(0, {"version": "9.0.0"}, "halo 9.0.1 (abc1234, master)", run_fn=run_fn)
    lines = out.getvalue().strip().splitlines()
    ctx.check(f"the new install's summary, where the rest is, then a pack older than it ships, got {lines}", rc == 0 and calls == [
        ["halo", "whatsnew", "--summary"], ["halo", "pack", "list", "--json"]] and lines == [
        "halo update: what is new -- The small fix. One thing was wrong.", "halo update: halo whatsnew for the rest",
        "halo update: fleet 1.0.0 is older than the 1.0.1 this Halo ships: halo pack update fleet"])
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = after_update(0, {"version": "9.0.1"}, "halo 9.0.1 (def5678, master)", run_fn=run_fn)
    ctx.check("the same version: nothing more", rc == 0 and out.getvalue() == "")
    ctx.check("a failed install exits 1", after_update(2, {"version": "9.0.0"}, "", run_fn=run_fn) == 1)


@test
def test_a_release_refreshes_the_packaged_copy(ctx: Ctx):
    spec = importlib.util.spec_from_file_location("halo_release_for_whatsnew", REPO / "scripts" / "release.py")
    release = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(release)
    repo = Path(tempfile.mkdtemp(prefix="whatsnew-release-", dir=os.environ.get("BRIDGE_TEST_HOME") or None))
    (repo / "CHANGELOG.md").write_text(SAMPLE, encoding="utf-8")
    release.set_changelog_date("9.1.0", "2026-03-03", repo)
    data = (repo / "halo_harness" / "data" / "changelog.md").read_text(encoding="utf-8")
    ctx.check(f"dating the release writes the data file, its newest entry the new one, got {data[:160]!r}",
              "## [9.1.0] - 2026-03-03" in data and data.index("9.1.0") < data.index("9.0.1"))


@test
def test_the_notes_of_3_6_0_33_say_who_found_what_and_what_was_shown(ctx: Ctx):
    """3.6.0.33, the second review (R2-M1, R2-N4, R2-S9): the release's notes say no more than was shown. The real runs
    found two faults (the member on Auto, the stopped step); the Try it row was found by reading the code. The Agent
    panel's state says how the run ended, the whole end words on hover. The installer: on Linux the fault was seen and
    the patched script shown, in a home made from nothing with no terminal, to leave no startup file; the Windows
    script got the same switch by reading, not by a run; the documented one-line installer was not run from nothing.
    Lines of the section at most 118 characters. Red on 6dfbdb93: "found the three faults"."""
    text = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
    at = text.find("## [3.6.0.33]")
    sec = text[at:text.find("\n## [", at + 1)] if at >= 0 else ""
    flat = " ".join(sec.split())
    ctx.check("the section is found", bool(sec))
    ctx.check("its lines are at most 118 characters", all(len(x) <= 118 for x in sec.splitlines()))
    ctx.check("the real runs found two faults; the Try it row was found by reading the code",
              "they found two of the faults fixed just above (the member on Auto, the stopped step); the Try it row was "
              "found by reading the code while fixing them." in flat and "three faults" not in flat)
    ctx.check("the Agent panel's state says how the run ended, the whole end words on hover",
              "the Agent panel's state says how the run ended (the whole end words on hover)" in flat)
    ctx.check("the installer note says what was shown and what was not",
              "On Linux the fault was seen, and the patched script was shown, in a home made from nothing with no "
              "terminal, to leave no startup file." in flat
              and "The Windows script got the same switch by reading it; it was not run." in flat
              and "The documented one-line installer itself was not run from nothing for this release." in flat
              and "Found by running the documented line" not in flat)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
