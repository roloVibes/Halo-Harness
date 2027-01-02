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


# 3.6.0.34 W (gate line M1 on v3.6.0.33): each sentence corrected, as (file, words that stood in v3.6.0.33, words
# now, the place its entry in docs/CORRECTIONS.md names). Released lines are never among them.
_W_LINK = ("What these rules decide, and what they do not: [ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md"
           "#what-these-rules-decide-and-what-they-do-not)")
_W_CORRECTED = (
    ("docs/COMMANDS.md", "you put several machines' GPUs together for one model",
     "you want the commands for a pool (several machines' GPUs for one model; not run for real for this release)",
     "`docs/COMMANDS.md:66`"),
    ("docs/GUEST.md", "(Claude Code, or any program that speaks MCP)",
     "another harness (Claude Code, or another program that speaks MCP) is the orchestrator", "`docs/GUEST.md:6-7`"),
    ("docs/GLOSSARY.md", "whose GPU memory serves one model together",
     "whose GPU memory is built to serve one model together, for a model too big for any one card; it is tested on "
     "stand-ins", "`docs/GLOSSARY.md:288`"),
    ("halo_harness/templates/glossary/GLOSSARY.md", "whose GPU memory serves one model together",
     "whose GPU memory is built to serve one model together, for a model too big for any one card; it is tested on "
     "stand-ins", "`halo_harness/templates/glossary/GLOSSARY.md:288`"),
    ("docs/GUEST.md", "and of any other client", "and of a client of `halo mcp serve`", "`docs/GUEST.md:3`"),
    ("docs/README.md", "and of any other client", "and of a client of `halo mcp serve`", "`docs/README.md:143`"),
    ("docs/STUDIO-local-pool.md", "(the pool serves one model across its members, it fills no lineup role)",
     "(a pool is for one model too big for any one card; it fills no lineup role)", "`docs/STUDIO-local-pool.md:81`"),
    ("halo_harness/models_library/presets_save.py", "the pool serves one model across its members",
     "a pool is for one model too big for any one card", "`halo_harness/models_library/presets_save.py:43`"),
    ("docs/MODELS-engines.md", "the pool, which spreads one model across several machines instead",
     "the pool, built to spread one model across several machines instead (tested on stand-ins", "`docs/MODELS-engines.md:5`"),
    ("halo_harness/templates/packs/coach/README.md", "verified outcomes", "replanning and outcomes as the agents report "
     "them stay", "`halo_harness/templates/packs/coach/README.md:37`"),
    ("docs/PACKS.md", "verified outcomes", "replanning and outcomes as the agents report them stay", "`docs/PACKS.md:650`"),
    ("docs/ARCHITECTURE-modules.md", "verified outcomes", "outcomes as the agents report them, and routing by measured "
     "success (tested on stand-ins)", "`docs/ARCHITECTURE-modules.md:227`"),
    ("docs/EXTENSION_API.md", "verified outcomes", "the coach reads the outcomes the agents report through",
     "`docs/EXTENSION_API.md:1276`"),
    # 3.6.0.41: KNOWN-LIMITS.md:129-131 now names the real runs from Studio on four releases; its old words stay gone
    ("docs/KNOWN-LIMITS.md", "seen in browser tests with a stand-in model only", "each time five runs with pictures of "
     "the page at each run's end", "`docs/KNOWN-LIMITS.md:74-75`"),
    # 3.6.0.40: KNOWN-LIMITS.md:82-85 now names the real run of this case on 3.6.0.39; its old words stay gone
    ("docs/KNOWN-LIMITS.md", "asks for a command was not exercised",
     "a named agent beside an unnamed one that asks for a command: every command of the unnamed one refused while "
     "the named one's ran", "`docs/KNOWN-LIMITS.md:43-45`"),
    ("docs/KNOWN-LIMITS.md", "is there for this one release only", "is deprecated and still there; when it goes is not "
     "decided", "`docs/KNOWN-LIMITS.md:109`"),
    ("docs/KNOWN-LIMITS.md", "\x00", "a running Studio refusing a request made with an old launch token (one from an "
     "earlier start)", "`docs/KNOWN-LIMITS.md:8-21`"),
    ("docs/STUDIO-security.md", "A request without it is a 401.", "is a 401 (by design; tested on stand-ins)",
     "`docs/STUDIO-security.md:26-27`"),
    ("docs/STUDIO-security.md", "token is a 403, and", "token is a 403 (by design; tested on stand-ins), and",
     "`docs/STUDIO-security.md:32-35`"),
    ("docs/STUDIO-security.md", "The token never leaves the machine", "The page sends the token only to this server",
     "`docs/STUDIO-security.md:32-35`"),
    ("docs/DATABRICKS.md", "ever leaves the box", "no search for them was made in a real run for this release",
     "`docs/DATABRICKS.md:54-59`"),
    ("docs/HANDBOOK.md", "ever leaves the box", "no search for them was made in a real run for this release",
     "`docs/HANDBOOK.md:255-258`"),
    ("docs/CONFIG.md", "Databricks token is never written into", "A tool's own output can still carry one into a "
     "transcript", "`docs/CONFIG.md:660-665`"),
    ("docs/ISOLATION.md", "never a file, never a transcript, never a frame", "not into a file, a transcript or a frame "
     "of its own (by design; tested on stand-ins", "`docs/ISOLATION.md:169-170`"),
    ("docs/COMMANDS-sessions.md", "never survives into the report", "in the tests a planted fake key was found in the "
     "report from none of these sources", "`docs/COMMANDS-sessions.md:322-323`"),
    ("docs/PROVIDERS-copilot.md", "never a log line, never the transcript", "Halo does not write it to a log line or "
     "the transcript (by design; tested on stand-ins)", "`docs/PROVIDERS-copilot.md:68-69`"),
    ("docs/STUDIO-setup.md", "never sends it back: no answer, line or state carries it", "does not send it back: "
     "Setup's answers, lines and state carry only", "`docs/STUDIO-setup.md:115-116`"),
    ("docs/SUPERVISE.md", "\x00", "A narrowed tool list (`tools.capabilities`) is a tool-level restriction, not "
     "isolation", "`docs/SUPERVISE.md:258-263`"),
    # 3.6.0.49 corrected this sentence again (it names the commands Halo reads as readers or writers): the words
    # "the command's own text" that 3.6.0.34 gave it stand before the path now
    ("docs/STUDIO-workflows.md", "a command reaching a path a Read or Edit rule denies, a command your own",
     "in the command's own text, as a reader or writer of a path a Read or Edit rule denies, a command your own",
     "`docs/STUDIO-workflows.md:189`"),
    ("docs/STUDIO-workflows.md", "\x00", "an agent's Write refused under consent", "`docs/STUDIO-workflows.md:199-201`"),
    ("docs/ARCHITECTURE.md", "\x00", "| What these rules decide, and what they do not · Permissions:", "`docs/ARCHITECTURE.md:53`"),
) + tuple((f, "\x00", _W_LINK, place) for f, place in (
    ("docs/HANDBOOK.md", "`docs/HANDBOOK.md:381-409`"), ("docs/COMMANDS-main.md", "`docs/COMMANDS-main.md:132-135`"),
    ("docs/SLASH-COMMANDS-session.md", "`docs/SLASH-COMMANDS-session.md:280-282`"),
    ("docs/CONFIG.md", "`docs/CONFIG.md:62-75`"), ("docs/CONFIG.md", "`docs/CONFIG.md:516-534`"),
    ("docs/COMMANDS-main-io.md", "`docs/COMMANDS-main-io.md:97-114`"), ("docs/PACKS.md", "`docs/PACKS.md:587-604`"),
    ("docs/COMMANDS-packs.md", "`docs/COMMANDS-packs.md:315-330`")))


@test
def test_the_sentences_corrected_in_3_6_0_34_stand_no_more_and_each_has_its_entry(ctx: Ctx):
    """3.6.0.34 W (gate line M1 found them on v3.6.0.33; rule R5 a to e): every sentence corrected no longer stands
    in the tree, says what is true now, and has its entry in docs/CORRECTIONS.md's 3.6.0.34 section. The two rows the
    review found supported get an entry too; the PLANNER.md:204 entry quotes its earlier sentence word for word. The
    notes: a 3.6.0.34 section, unreleased, above 3.6.0.33; under 3.6.0.32's `--old-tools` paragraph a dated
    correction. Red on v3.6.0.33: no 3.6.0.34 section, and 27 of the old sentences stood (COMMANDS.md:66 among
    them); none of the new ones was there."""
    def norm(s: str) -> str:
        return " ".join(s.split())
    corr = norm((REPO / "docs" / "CORRECTIONS.md").read_text(encoding="utf-8"))
    new = corr[corr.find("## Corrected in 3.6.0.34 (2026-11-30)"):corr.find("## Corrected in 3.6.0.33")]
    ctx.check("docs/CORRECTIONS.md has a 3.6.0.34 section, newest first", "Corrected in 3.6.0.34 (2026-11-30)" in new)
    for rel, was, now, place in _W_CORRECTED:
        text = norm((REPO / rel).read_text(encoding="utf-8"))
        ctx.check(f"{rel}: {was!r} no longer stands", was == "\x00" or norm(was) not in text)
        ctx.check(f"{rel}: it says {now!r}", norm(now) in text)
        ctx.check(f"{place} has its entry in the 3.6.0.34 section", f"**{place}" in new)
    ctx.check("the link sentence stands twice on CONFIG.md",
              norm((REPO / "docs" / "CONFIG.md").read_text(encoding="utf-8")).count(norm(_W_LINK)) == 2)
    for place in ("`docs/PLANNER.md:170-173`", "`halo_harness/guest/capabilities.py:35-43`"):
        at = new.find(f"**{place}")
        ctx.check(f"{place}: the review found it supported, and it has its entry",
                  at >= 0 and "Now: the same (the review found it supported)" in new[at:at + 1500])
    ctx.check("the PLANNER.md:204 entry quotes the earlier sentence word for word, its first form kept",
              "Was: \"A finished plan can be read by two readers before it says **ready**: an architect" in corr
              and "the first form of this entry" in corr and "Was: the two readers named with no word on what they are." in corr)
    notes = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
    # The heading reads "- unreleased" until the release script dates it in the version commit: both forms are the
    # section. (The first form of this check asked for "unreleased" alone, so it failed on the version commit of
    # 3.6.0.34 itself, on every system, and the release run tagged nothing: a test must hold after its own release.)
    head = re.search(r"^## \[3\.6\.0\.34\] - (unreleased|\d{4}-\d{2}-\d{2})$", notes, re.MULTILINE)
    at, older = (head.start() if head else -1), notes.find("## [3.6.0.33] - 2026-11-30")
    sec = notes[at:older] if 0 <= at < older else ""
    ctx.check("CHANGELOG.md: a 3.6.0.34 section (unreleased, or dated by its release) above 3.6.0.33", bool(sec))
    ctx.check("its lines are at most 118 characters", all(len(x) <= 118 for x in sec.splitlines()))
    for head in ("### Fixed", "### Corrected in the README, the docs and the earlier notes", "### Not verified in the making"):
        ctx.check(f"it has {head!r}", f"\n{head}\n" in sec)
    s32 = notes[notes.find("## [3.6.0.32]"):notes.find("## [3.6.0.31]")]
    ctx.check("under 3.6.0.32's --old-tools paragraph: a dated correction that it is still there",
              "FOR THIS RELEASE ONLY" in s32 and "Correction (2026-11-30, in 3.6.0.34): `halo mcp serve --old-tools` is "
              "still there" in s32)


def _section_3634(notes: str) -> str:
    head = re.search(r"^## \[3\.6\.0\.34\] - (unreleased|\d{4}-\d{2}-\d{2})$", notes, re.MULTILINE)
    at, older = (head.start() if head else -1), notes.find("## [3.6.0.33] - 2026-11-30")
    return notes[at:older] if 0 <= at < older else ""


@test
def test_what_the_review_of_3_6_0_34_found_is_set_right(ctx: Ctx):
    """3.6.0.34: one independent review of its own commits (gate line M6), and a check of the commit that answered
    it. R34-M2, then R2-M1: a sentence this release had added to the permissions page, about a path behind a
    variable, said more than Halo does, in its first form (such a path "is not seen, so no path rule holds": a
    reader Halo knows IS refused under a Read path deny rule) and in its second (a command that reads such a path
    "is refused": not when the program is one Halo does not know as a reader, nor a relative name after `cd $X`).
    The clause is taken out: the sentence stands as it stood in 3.6.0.33, and the page says nothing of a variable.
    The corrections list keeps both forms word for word. R34-M1: three more places named "the next release" for
    `--old-tools` (tests/test_mcp_serve.py checks the words); each has its entry. R34-S1, R34-N4, R34-N5: the notes
    say eight places got the link, not each; two quotes of the corrections list are word for word; two more things
    are named as not verified. Red on 4be6a42e, and on 643cc6b2 (the second form)."""
    def norm(s: str) -> str:
        return " ".join(s.split())
    page = norm((REPO / "docs" / "ARCHITECTURE-permissions.md").read_text(encoding="utf-8"))
    ctx.check("the permissions page's sentence stands as it stood in 3.6.0.33",
              "the network. A path inside a script the command runs, behind an interpreter's `-c` or `-e` (`python -c "
              "\"...\"`), or used by a program the command starts is not seen, so no path rule holds for it. A refused "
              "Edit therefore does not mean the file stayed as it was while commands may run" in page)
    ctx.check("the page says nothing of a path behind a variable (neither form that said more than Halo does)",
              "behind a variable" not in page and "Halo cannot work out" not in page and "$X" not in page)

    corr = norm((REPO / "docs" / "CORRECTIONS.md").read_text(encoding="utf-8"))
    new = corr[corr.find("## Corrected in 3.6.0.34 (2026-11-30)"):corr.find("## Corrected in 3.6.0.33")]
    for place in ("`halo_harness/mcp_cli.py:953`", "`halo_harness/mcp/serve.py:89-90`", "`docs/COMMANDS-mcp.md:130-131`"):
        ctx.check(f"{place} has its entry in the 3.6.0.34 section", f"**{place}" in new)
    at = new.find("**`docs/ARCHITECTURE-permissions.md:20-21`")
    entry = new[at:at + 3200] if at >= 0 else ""
    ctx.check("the permissions page's entry says the sentence stands as in 3.6.0.33",
              "not changed in the end: it stands as in 3.6.0.33" in entry)
    ctx.check("it keeps the first form word for word, with the evidence that form gave",
              "\"A path inside a script the command runs, behind a variable, made only when the command runs, behind "
              "an interpreter's `-c` or `-e` (`python -c \"...\"`), or used by a program the command starts is not "
              "seen, so no path rule holds for it.\"" in entry
              and "\"Halo reads the paths in a command's own text; a variable's value and a path made while the "
              "command runs are not in that text.\"" in entry)
    ctx.check("it keeps the second form word for word",
              "\"Nor does an Edit rule hold for a path the command writes that stands behind a variable or is made "
              "only when the command runs (`> $OUT/notes.txt`, `> $(...)`): Halo does not see it. (A reader is the "
              "other way round: with a Read path deny rule set, a command that reads a path Halo cannot work out, "
              "`cat $X/notes.txt`, is refused. `~`, `$HOME` and `$PWD` are filled in and checked.)\"" in entry)
    ctx.check("the quote of the Agent tool's line is word for word ({wt_path})",
              "isolated worktree at {wt_path} was kept" in corr and "worktree at {path} was kept" not in corr)
    ctx.check("the 3.6.0.33 entry for GUEST.md:6-8 quotes its first form word for word",
              "\"Now: the same, and after the paragraph's last sentence:" in corr)

    sec = norm(_section_3634((REPO / "CHANGELOG.md").read_text(encoding="utf-8")))
    ctx.check("the notes name the four places that no longer say `--old-tools` goes with the next release",
              "The line it prints on every start, the option's `--help` text, the line `python -m "
              "halo_harness.mcp.serve` prints and `docs/COMMANDS-mcp.md` now say" in sec)
    ctx.check("the notes say eight places got the link, not each place",
              "Eight places that describe a rule, a mode or a pack's policy now link" in sec
              and "Each place that describes a rule" not in sec)
    ctx.check("the notes claim nothing about a path behind a variable but that the added sentence is taken out",
              "among those no path rule holds for" not in sec and "is refused when a Read path deny rule is set" not in sec
              and "a sentence this release had added about a path behind a variable said more than Halo does and is "
              "taken out" in sec)
    ctx.check("not verified: the line `--worktree` prints was not run, and no model read the Agent tool's new words",
              "was not run: only the function that words it is tested" in sec
              and "No model was run with the Agent tool's new words" in sec)


@test
def test_the_notes_of_3_6_0_35_say_the_fix_and_the_limits_page_says_the_other_order(ctx: Ctx):
    """3.6.0.35: one fix (a project's own path rule is read against the project folder; tests/test_settings.py holds
    the behaviour) and one sentence on the limits page (a check's test command refused FIRST, another command run
    afterwards: a yes reads `met` and a success, a no reads `not met`). The section's heading is unreleased until
    its release dates it: both forms are the section, and it stays the section when a newer one stands above it."""
    notes = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
    head = re.search(r"^## \[3\.6\.0\.35\] - (unreleased|\d{4}-\d{2}-\d{2})$", notes, re.MULTILINE)
    older = re.search(r"^## \[3\.6\.0\.34\] - \d{4}-\d{2}-\d{2}$", notes, re.MULTILINE)
    sec = notes[head.start():older.start()] if head and older and head.start() < older.start() else ""
    flat = " ".join(sec.split())
    ctx.check("CHANGELOG.md: a 3.6.0.35 section (unreleased, or dated by its release) above 3.6.0.34", bool(sec))
    ctx.check("its lines are at most 118 characters", all(len(x) <= 118 for x in sec.splitlines()))
    ctx.check("it says what was wrong and what is so now",
              "was read against `<project>/.claude`, not against the project folder" in flat
              and "Such a rule is now read against the project folder." in flat)
    ctx.check("it says what was not looked at", "Rules in your own user settings" in flat and "not looked at" in flat)
    limits = " ".join((REPO / "docs" / "KNOWN-LIMITS.md").read_text(encoding="utf-8").split())
    ctx.check("the limits page says the other order, and that it was seen with a no in a real run",
              "In the other order (the test command refused first, another command of that agent run afterwards) the "
              "refusal reads as recovered" in limits and "its yes reads `met` and the run a success (exit 0), and its no "
              "reads `not met`: seen with a no in one real run on 3.6.0.34" in limits)


@test
def test_the_notes_of_3_6_0_40_and_the_pages_name_what_real_runs_showed(ctx: Ctx):
    """3.6.0.40: three limits and one paragraph of Studio's workflows page said less than the real runs made to validate
    3.6.0.39 showed. Of what command consent never lifts they named one case run for real, where those runs showed
    five; of the exit codes of `halo workflows run`, that no real run had recorded them, where ten recorded 0, 1 and 2
    (and one run each on 3.6.0.33 and 3.6.0.34 a 3); of Studio's launch token, that no real failed page open had been
    checked, where one was. Each place has its entry in docs/CORRECTIONS.md's 3.6.0.40 section, the released notes
    stay as released, and what the real runs did not show stays named as tested on stand-ins. Studio's pages say how a
    run's end is marked. The notes: a 3.6.0.40 section, unreleased until its release dates it (both forms are the
    section), with Fixed (among them a second Ctrl+C that ended a run by the signal, 130 in a shell), Docs and Known
    limits, every line at most 118 characters. Red on v3.6.0.39: no 3.6.0.40 section anywhere, and the old sentences
    stood."""
    def norm(s: str) -> str:
        return " ".join(s.split())
    notes = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
    head = re.search(r"^## \[3\.6\.0\.40\] - (unreleased|\d{4}-\d{2}-\d{2})$", notes, re.MULTILINE)
    older = re.search(r"^## \[3\.6\.0\.39\] - \d{4}-\d{2}-\d{2}$", notes, re.MULTILINE)
    sec = notes[head.start():older.start()] if head and older and head.start() < older.start() else ""
    flat = norm(sec)
    ctx.check("CHANGELOG.md: a 3.6.0.40 section (unreleased, or dated by its release) above 3.6.0.39", bool(sec))
    ctx.check("its lines are at most 118 characters", all(len(x) <= 118 for x in sec.splitlines()))
    for name in ("### Fixed", "### Docs", "### Known limits"):
        ctx.check(f"it has {name!r}", f"\n{name}\n" in sec)
    ctx.check("its notes say the three corrections", "pages now name what real runs showed" in flat
              and "3 was not recorded there" in flat and "One was, on 3.6.0.39" in flat)
    fixed = norm(sec[sec.find("\n### Fixed\n"):sec.find("\n### Docs\n")]) if "\n### Docs\n" in sec else ""
    ctx.check("its Fixed list: a second Ctrl+C at the very end of a run ends it with 1, no longer by the signal (130)",
              "A second Ctrl+C at the very end of `halo workflows run` ends it with 1." in fixed
              and "which a shell reads as 130" in fixed
              and "It now ends with 1, as `docs/COMMANDS-workflows.md` says." in fixed)
    released = norm(notes)
    ctx.check("the released lines stay as released",
              "a named agent beside an unnamed one is tested on stand-ins." in released
              and "The list of what command consent never lifts says which item was run for real (one)" in released)

    limits = norm((REPO / "docs" / "KNOWN-LIMITS.md").read_text(encoding="utf-8"))
    for gone in ("one case was seen in a real run", "No real run has recorded them yet",
                 "no real failed page open on this release has been checked"):
        ctx.check(f"docs/KNOWN-LIMITS.md no longer says {gone!r}", gone not in limits)
    # 3.6.0.42: the launch token's limit names the failed page open of each of four releases, 3.6.0.39's among them
    for now in ("five cases were seen in real runs", "3 was not recorded there",
                "in one real failed page open on each of 3.6.0.33, 3.6.0.34, 3.6.0.39 and 3.6.0.40"):
        ctx.check(f"docs/KNOWN-LIMITS.md says {now!r}", now in limits)
    flows = norm((REPO / "docs" / "STUDIO-workflows.md").read_text(encoding="utf-8"))
    ctx.check("docs/STUDIO-workflows.md no longer says one item has been run for real",
              "one item has been run for real" not in flows)
    for now in ("five items have been run for real", "since 3.6.0.40 none marks it so"):
        ctx.check(f"docs/STUDIO-workflows.md says {now!r}", now in flows)
    # What the real runs did not show stays named as tested on stand-ins; the ask rule's case says only what its record
    # shows: its refusal named the mode's ask, so the record does not show the rule refusing it.
    a = limits.find("five cases were seen in real runs")
    bullet = limits[a:limits.find(" - **", a)] if a >= 0 else ""
    rest = bullet[bullet.find("A call that an ask rule names"):] if "A call that an ask rule names" in bullet else ""
    # 3.6.0.48: "plan mode" reads "plan's ban" there (plan asks about one kind of command since then; its ban is what
    # consent never lifts)
    ctx.check("the limits page names the rest as tested on stand-ins", "tested on stand-ins" in rest and all(
        item in rest for item in ("a hook", "a pack's policy", "restricted mode", "plan's ban",
                                  "a tool the agent does not have", "an agent's Write", "a helper and main")))
    b = flows.find("five items have been run for real")
    para = flows[b:flows.find("**A command can change files.**", b)] if b >= 0 else ""
    rest = para[para.find("Every other item is tested on stand-ins only today"):] if "Every other item" in para else ""
    ctx.check("Studio's workflows page names the rest as tested on stand-ins", all(
        item in rest for item in ("a call an ask rule of yours names", "your own PreToolUse hook", "a pack's policy",
                                  "plan's ban", "`--restricted`", "a tool the agent does not have", "a helper and main")))
    # 3.6.0.43: an agent's Write refused under consent was seen in a real run on 3.6.0.42's tag; it is no longer among
    # the items tested on stand-ins only
    ran = para[:para.find("Every other item is tested on stand-ins only today")] if rest else ""
    ctx.check("Studio's workflows page names the Write refused under consent among what real runs showed",
              "an agent's Write refused under consent was seen in a real run on 3.6.0.42's tag" in ran
              and "an agent's Write" not in rest)
    ctx.check("on both pages the ask rule's case says its refusal named the mode's ask, not the rule",
              all("its refusal named the mode's ask, not the rule" in p for p in (bullet, para)))
    sections = norm((REPO / "docs" / "STUDIO-sections.md").read_text(encoding="utf-8"))
    ctx.check("docs/STUDIO-sections.md names the faint □ of a run that ran to its end without a success",
              "a faint □" in sections)
    groups = norm((REPO / "docs" / "STUDIO-groups.md").read_text(encoding="utf-8"))
    ctx.check("docs/STUDIO-groups.md says a run's member is edged by how its run ended",
              "A workflow run's member is edged by how its run ended" in groups)

    corr = norm((REPO / "docs" / "CORRECTIONS.md").read_text(encoding="utf-8"))
    new = re.search(r"## Corrected in 3\.6\.0\.40 \(\d{4}-\d{2}-\d{2}\)", corr)
    at, nxt = (new.start() if new else -1), corr.find("## Corrected in 3.6.0.39 (2026-12-15)")
    entries = corr[at:nxt] if 0 <= at < nxt else ""
    ctx.check("docs/CORRECTIONS.md has a 3.6.0.40 section, newest first", bool(entries))
    ctx.check("its lead says these sentences said less than the record of real runs",
              "said less than the record of real runs" in entries)
    for place in ("`docs/KNOWN-LIMITS.md:82-85`", "`docs/KNOWN-LIMITS.md:104`", "`docs/KNOWN-LIMITS.md:305-306`",
                  "`docs/STUDIO-workflows.md:199-206`"):
        ctx.check(f"{place} has its entry in the 3.6.0.40 section", f"**{place}**" in entries)


# 3.6.0.42 (gate line M1 on v3.6.0.41): the places corrected, as (file, words that stood in v3.6.0.41, words now).
_LINK_3642 = "(ARCHITECTURE-permissions.md#what-these-rules-decide-and-what-they-do-not)"
_X_CORRECTED = (
    # 3.6.0.43: the line counts the run on 3.6.0.42's tag too (6 of its 20 pairs used different tools); 7 to 13 stays gone
    # 3.6.0.44: and the run on 3.6.0.43's tag (5 of its 20 pairs)
    ("docs/KNOWN-LIMITS.md", "7 to 13 of the 20 pairs did not", "5 to 14 of the 20 pairs did not"),
    ("docs/KNOWN-LIMITS.md", "\x00", "of 3.6.0.34's changes: the line `--worktree` prints when Halo cannot make the "
     "worktree (only the function that words it is tested), and a model given the Agent tool's words for a kept "
     "worktree (\"own worktree\"): whether a model reads them differently is not known;"),
    # 3.6.0.45: the item names the three later runs stopped from the page too; the red ✕ stays on 3.6.0.40 alone
    ("docs/KNOWN-LIMITS.md", "a failed run's red ✕ drawn in a real run", "the stopped ■ on the Feed in one of the two "
     "stopped runs on 3.6.0.40 and in each of the three later ones; and the red ✕ on the Feed in one run on 3.6.0.40 "
     "that failed at its first step);"),
    ("docs/KNOWN-LIMITS.md", "\x00", "a hand-out worker's numbers in Session's Timeline and Cost, and the line of numbers "
     "on every other Halo agent's lane there (\"N calls · X in · Y out\") (both driven in a headless Chrome on "
     "stand-ins);"),
    ("docs/KNOWN-LIMITS.md", "**A stop in the instant after a cost cap cut a call is reported as the cap.**",
     "A stop on the run's own row (Studio's Stop for the run, or Studio closing) is not: such a run ends `stopped by "
     "you` (read in the code, not run)."),
    ("docs/KNOWN-LIMITS.md", "five cases were seen in real runs** on 3.6.0.39 (on Windows",
     "five cases were seen in real runs** on 3.6.0.39 and again on 3.6.0.40 (on Windows"),
    ("docs/KNOWN-LIMITS.md", "\x00", "Each but the ask rule's case was seen on 3.6.0.33 and 3.6.0.34 too, and that one "
     "on 3.6.0.35."),
    ("docs/KNOWN-LIMITS.md", "real runs on 3.6.0.39 recorded 0, 1 and 2** (ten runs", "on 3.6.0.40 eleven runs, 0 "
     "twice, 1 once (a run stopped with Ctrl+C), 2 eight times); 3 was not recorded there."),
    ("docs/KNOWN-LIMITS.md", "The real runs from Studio were started through its own routes by a script",
     "By a press of Run it in the page, in Halo's own headless browser: one run on 3.6.0.40, which failed at its "
     "first step."),
    ("docs/KNOWN-LIMITS.md", "12.1 GB where Ollama had it loaded in 7.2 GB", "12.1 GiB where Ollama had it loaded in "
     "7.2 GiB at a window twice as large, and for one Qwen 4 model 30.9 GiB where Ollama had it loaded in 20.1 GiB."),
    ("docs/KNOWN-LIMITS.md", "in one real failed page open on 3.6.0.39 and one on 3.6.0.40",
     "in one real failed page open on each of 3.6.0.33, 3.6.0.34, 3.6.0.39 and 3.6.0.40 (each on Windows"),
    ("docs/KNOWN-LIMITS.md", "Nothing but the permission mode and your own permission rules and hooks stands",
     "Nothing but the permission mode, your own permission rules and hooks, and an enabled pack's policy stands "
     "between a model's own tools and `~/.halo/config.json`: where no rule, hook or pack's policy decides it,"),
    ("docs/STUDIO-workflows.md", "a failed run's ✕ has not been seen drawn in a real run",
     "in one more, which failed at its first step, the Feed drew the red ✕"),
    ("docs/STUDIO-workflows.md", "(3.6.0.32, and again on 3.6.0.39), and on 3.6.0.39 (on Windows, on one cloud model) a "
     "deny rule", "Each of the five was seen on 3.6.0.39 and again on 3.6.0.40 (on Windows, on one cloud model), and "
     "each but the ask rule's on 3.6.0.33 and 3.6.0.34 too (that one on 3.6.0.35)."),
    ("docs/STUDIO-session.md", "The file carries no provider key", "The redactor is best-effort:"),
    ("docs/STUDIO-session.md", "\x00", "A key of another shape, kept under a name that does not look like a key, can "
     "pass: read the file before you share it. In the tests a planted fake key was masked (tested on stand-ins; no "
     "real export was searched for this release)."),
)
_X_PLACES = tuple(f"`docs/KNOWN-LIMITS.md:{n}`" for n in (
    "24-27", "27-28", "43-47", "48-49", "88-89", "101-108", "130-133", "162-166", "302-304", "379-383", "386-389",
    "428-433")) + ("`docs/STUDIO-workflows.md:122-125`", "`docs/STUDIO-workflows.md:211-216`",
                   "`docs/STUDIO-session.md:142-143`", "`CHANGELOG.md:18-20`", "`CHANGELOG.md:73-77`",
                   "`CHANGELOG.md:733-735`") + tuple(f"`docs/CORRECTIONS.md:{n}`" for n in (
    "59-61", "134-139", "255-256", "469-470", "522-524", "527`, `:555`, `:564`, `:577` and `:595", "672-674",
    "996-1000", "1199-1201"))


@test
def test_the_corrections_of_3_6_0_42_say_what_the_record_shows(ctx: Ctx):
    """3.6.0.42 (gate line M1 on v3.6.0.41): the pages said less than the record of real runs in places (the cases of
    what consent never lifts and the exit codes on 3.6.0.40, the failed page opens on 3.6.0.33 and 3.6.0.34, the run
    from Studio started in the page and the red ✕ its Feed drew), and more in others (7 to 13 pairs where the record
    has 14; every stop "reported as the cap"; a session export that "carries no provider key"; GB for GiB). The
    not-run list left out 3.6.0.34's two items and 3.6.0.41's line on every other agent's lane; a limit named what
    decides a call without an enabled pack's policy, and two had no link to what these rules decide. Each place is
    corrected, with its entry in docs/CORRECTIONS.md's 3.6.0.42 section (newest first); three released lines keep
    their words with a dated correction under them, in CHANGELOG.md and in the packaged copy while their version is
    among the 12 newest; the list's own wrong entries are set right in place, their earlier words kept in that
    section. Red on v3.6.0.41: the old words stood, and there was no 3.6.0.42 section."""
    def norm(s: str) -> str:
        return " ".join(s.split())
    for rel, was, now in _X_CORRECTED:
        text = norm((REPO / rel).read_text(encoding="utf-8"))
        ctx.check(f"{rel}: {was!r} no longer stands", was == "\x00" or norm(was) not in text)
        ctx.check(f"{rel}: it says {now!r}", norm(now) in text)
    limits = (REPO / "docs" / "KNOWN-LIMITS.md").read_text(encoding="utf-8")
    for gone in ("12.1 GB", "7.2 GB", "30.9 GB", "20.1 GB"):
        ctx.check(f"docs/KNOWN-LIMITS.md gives no figure in GB: {gone!r}", gone not in norm(limits))
    for head in ("## The terminal", "## The ready-made hooks"):
        at = limits.find(head)
        sec = limits[at:limits.find("\n## ", at + 1)] if at >= 0 else ""
        ctx.check(f"docs/KNOWN-LIMITS.md, {head!r}: links what these rules decide", _LINK_3642 in sec)

    notes = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
    s41 = notes[notes.find("## [3.6.0.41] - 2026-12-24"):notes.find("## [3.6.0.40] - 2026-12-23")]
    s38 = notes[notes.find("## [3.6.0.38]"):notes.find("## [3.6.0.37]")]
    fixed = r"\s+Correction \(\d{4}-\d{2}-\d{2}, in 3\.6\.0\.42\): "
    for sec, line, corr_words in (
            (s41, "dated correction line under them (Docs, below).", "not each place."),
            (s41, "`halo whatsnew` prints: 3.6.0.40's", "not all six in the packaged copy."),
            (s38, "20.1 GB. Such a row says \"does not fit the card\"", "those figures are GiB, not GB,")):
        flat = norm(sec)
        hit = re.search(fixed + re.escape(corr_words), sec)
        ctx.check(f"CHANGELOG.md: {line!r} stays, released", norm(line) in flat)
        ctx.check(f"CHANGELOG.md: a dated correction of 3.6.0.42 under it: {corr_words!r}",
                  bool(hit) and sec.find(line) < hit.start())
    for line in s41.splitlines() + s38.splitlines():
        if "in 3.6.0.42)" in line:
            ctx.check(f"a correction line is at most 118 characters: {line[:60]!r}", len(line) <= 118)
    data = (REPO / "halo_harness" / "data" / "changelog.md").read_text(encoding="utf-8")
    for version, corr_words in (("3.6.0.41", "not each place."), ("3.6.0.41", "not all six in the packaged copy."),
                                ("3.6.0.38", "those figures are GiB, not GB,")):
        if f"## [{version}]" in data:  # the copy keeps the 12 newest versions: an older one is not in it
            ctx.check(f"the packaged copy has {version}'s correction {corr_words!r}", corr_words in data)

    corr = norm((REPO / "docs" / "CORRECTIONS.md").read_text(encoding="utf-8"))
    head = re.search(r"## Corrected in 3\.6\.0\.42 \(\d{4}-\d{2}-\d{2}\)", corr)
    older = corr.find("## Corrected in 3.6.0.41 (2026-12-24)")
    new = corr[head.start():older] if head and 0 <= head.start() < older else ""
    rest = corr[older:] if older >= 0 else ""
    ctx.check("docs/CORRECTIONS.md has a 3.6.0.42 section, newest first", bool(new))
    for sub in ("### The pages", "### The released notes", "### This list itself"):
        ctx.check(f"it has {sub!r}", sub in new)
    for place in _X_PLACES:
        ctx.check(f"{place} has its entry in the 3.6.0.42 section", f"**{place}**" in new)
    # at least these entries: the release may add its own to the section
    ctx.check(f"each of its {len(_X_PLACES)} entries ends with its date and 3.6.0.42",
              len(re.findall(r"Corrected \d{4}-\d{2}-\d{2}, in 3\.6\.0\.42\.", new)) >= len(_X_PLACES))
    for was, now in (
            ("13, 9, 8 and 7 of 20", "14, 9, 8 and 7 of 20"),
            ("A success, exit 0, in `demo3_3632`", "in `demo3_3632` started through Studio's Run it route (HTTP 202)"),
            ("a deny or ask rule of yours, and your own PreToolUse hook, decide such a call before the mode does",
             "your own PreToolUse hook answers after the engine"),
            ("unchanged in [CHANGELOG.md](../CHANGELOG.md) and in the packaged copy Halo prints",
             "and in the packaged copy while its version is among the 12 newest"),
            ("which `halo whatsnew 3.6.0.29` prints", "this line of 3.6.0.29 had none."),
            ("2026-12-17, in 3.6.0.40", "## Corrected in 3.6.0.40 (2026-12-23)"),
            ("of a turn of this run the conversation too", "of a turn of this run (or Studio's \"Rewind to here\" on a "
             "prompt's row) the conversation too"),
            ("its \"Now\" in the page has none because bios are gone", "its \"Now\" left out the link that the page keeps"),
            ("In 3.6 bios are gone; routing by measured success", "In 3.6 bios are gone ([AGENTS.md](AGENTS.md)); routing "
             "by measured success")):
        ctx.check(f"in the list below that section, {was!r} is set right in place", was not in rest and now in rest)
    ctx.check("the four entries of 3.6.0.40 carry its date", rest.count("Corrected 2026-12-23, in 3.6.0.40.") == 4)


_ON_38_BARE = re.compile(r"3\.6\.0\.38's code(?! before its tag)")


@test
def test_no_page_puts_the_runs_before_the_tag_of_3_6_0_38_on_its_code(ctx: Ctx):
    """3.6.0.43 (gate line M1 on v3.6.0.42, NF42-A1): the real runs of `halo mcp serve` and of two hand-outs that six
    places of docs/ put "on 3.6.0.38's code" ran from exports of 7f8f5037 and 6de6c287, 8 and 6 commits before the tag
    of 3.6.0.38 (8a07ef35), and halo_harness/guest/server.py changed after them. A page of docs/ says
    "on 3.6.0.38's code before its tag". CHANGELOG.md is not a page, and docs/CORRECTIONS.md quotes the earlier words
    as they stood. The text is read with its line breaks as spaces, so a phrase over two lines counts. Red on v3.6.0.42:
    the six places (GUEST.md twice, KNOWN-LIMITS.md twice, ARCHITECTURE-modules.md, COMMANDS-mcp.md)."""
    pages = sorted(p for p in (REPO / "docs").rglob("*.md") if p.name != "CORRECTIONS.md")
    ctx.check("docs/ has pages to read", len(pages) > 10)
    bare = []
    for page in pages:
        flat = " ".join(page.read_text(encoding="utf-8").split())
        bare += [f"{page.relative_to(REPO).as_posix()}: ...{flat[max(0, m.start() - 40):m.end() + 20]}..."
                 for m in _ON_38_BARE.finditer(flat)]
    ctx.check("no page of docs/ (but CORRECTIONS.md) says \"3.6.0.38's code\" without \"before its tag\":\n  "
              + "\n  ".join(bare), not bare)
    sample = "a run on 3.6.0.38's\n  code (x) and one on 3.6.0.38's code before its tag"
    ctx.check("the check finds a phrase over two lines and lets the true one pass",
              len(_ON_38_BARE.findall(" ".join(sample.split()))) == 1)
    guest = " ".join((REPO / "docs" / "GUEST.md").read_text(encoding="utf-8").split())
    ctx.check("GUEST.md still names those runs, on the code before the tag",
              "among them, on 3.6.0.38's code before its tag, `halo mcp serve`" in guest)


# 3.6.0.44 (gate line M1 on v3.6.0.43): every place of its section of the corrections list, as (file, lines at the tag).
_Y_PLACES = (
    ("docs/ARCHITECTURE-permissions.md", ("13-16", "26", "223-224", "224-225", "225")),
    ("docs/ARCHITECTURE-runtime.md", ("151-154",)),
    ("docs/COMMANDS-local.md", ("241",)),
    ("docs/COMMANDS-workflows.md", ("31-32",)),
    ("docs/CONFIG.md", ("702-704",)),
    ("docs/GUEST.md", ("310-312", "371-373")),
    ("docs/HANDBOOK.md", ("81-84", "84-87", "425")),
    ("docs/KNOWN-LIMITS.md", ("14-15", "19-21", "22-23", "25-27", "28", "30", "51-52", "53", "56-57", "62", "72-76",
     "79-81", "115-119", "120-121", "127", "134-136", "142-143", "145-148", "149-150", "151-154", "155-160", "163-167",
     "171-175", "187-188", "213-215", "218-220", "247-250", "253", "255", "256-259", "345-347", "349-351", "358-359",
     "362-364", "399", "416-420", "422-424", "460-462", "469-472", "481-484")),
    ("docs/MODELS-cards.md", ("76",)),
    ("docs/PLANNER.md", ("132-133", "183-186")),
    ("docs/ROLES.md", ("37-39",)),
    ("docs/STUDIO-sections.md", ("54",)),
    ("docs/STUDIO-workflows.md", ("115-116", "141-144", "166", "180", "186-189", "191-192", "215-221", "231-238",
     "240-241", "246-247", "265-268")),
    ("CHANGELOG.md", ("18-22", "48", "59", "70-71", "75-76", "157-162", "175-177", "221-224", "290-294", "381-383",
     "1605-1606", "1626-1627")),
    ("docs/CORRECTIONS.md", ("571-573",)),
)
# (file, words that stood in v3.6.0.43 ("\x00": none, the words are an added limit or sentence), words now)
_Y_CORRECTED = (
    ("docs/KNOWN-LIMITS.md", "from nothing on Linux and once on Windows", "from nothing on Linux and on Windows**: on "
     "Linux on the"),
    ("docs/KNOWN-LIMITS.md", "\x00", "**A deny or ask rule on a program's name refuses the commands in which Halo can "
     "read that name, not the work.**"),
    ("docs/KNOWN-LIMITS.md", "\x00", "**The fit meter's level is that arithmetic's answer, not a measurement**"),
    ("docs/KNOWN-LIMITS.md", "\x00", "When you choose You decide, the recommended option fills it, and neither the "
     "plan's \"For:\" nor `plan.md` marks it as assumed"),
    ("docs/GUEST.md", "Its environment carries no secret at all", "Its environment carries no variable named as a "
     "secret"),
    ("docs/GUEST.md", "`halo ps` names a running worker (\"hand-out worker\")", "`halo ps` lists a running worker with "
     "the kind `guest-worker`"),
    ("docs/CONFIG.md", "scrub that from what they export", "replace the key shapes the redactor knows in what they "
     "export, a best-effort step"),
    ("docs/ROLES.md", "(a `:free` variant, or OpenRouter's free router `or:openrouter/free`)", "or an OpenRouter row "
     "whose price is stated as zero"),
    ("docs/HANDBOOK.md", "auto mode allows everything except a rule *you* wrote yourself", "blocked by a hook of "
     "yours, or refused or asked about by a pack policy you armed"),
    ("docs/ARCHITECTURE-runtime.md", "it stops nothing, and nothing is recorded;", "no refusal is recorded in "
     "`permission_denials`"),
    ("docs/STUDIO-workflows.md", "(its check could not run: 4 commands refused) · not a success`", "`ran to its end · "
     "task: not known · verified: none (a check could not run) · not a success`"),
    ("docs/STUDIO-workflows.md", "These words are tested on stand-ins; no real run has printed them yet.",
     "**Nothing is called recovered in a run that did not do its task** (3.6.0.44)."),
    ("docs/STUDIO-workflows.md", "\x00", "**In Studio that line stands with the run's end words** (3.6.0.44)."),
    ("docs/COMMANDS-workflows.md", "(its check could not run: 4 commands refused) · not a success · exit 2`",
     "verified: none (a check could not run) · not a success · exit 2`"),
    ("docs/STUDIO-sections.md", "\x00", "carries the moment that list gives for it and stands at that moment in the "
     "column (3.6.0.44"),
    ("docs/COMMANDS-local.md", "\x00", "Without `--again`, a model that already has a finished sweep for this digest "
     "and server is not loaded"),
    # the sixth change (a TaskStop that names a background shell of its session), and one limit of the notes' own
    ("docs/KNOWN-LIMITS.md", "**A TaskStop that names a shell or helper of its session is still refused where nobody "
     "can answer**", "**A TaskStop that names a helper of its session is still refused where nobody can answer**"),
    ("docs/KNOWN-LIMITS.md", "a run from a terminal asks no hook", "in print mode (`halo workflows run`, or the "
     "Workflow tool in `halo -p`) no hook is asked"),
    ("docs/KNOWN-LIMITS.md", "\x00", "**A line the Feed writes from the list of agents with no moment of its own is "
     "stamped as it is written and goes last**"),
    ("docs/STUDIO-workflows.md", "One that names a shell or helper of the session, running or ended, is asked about as "
     "before", "So was one that names a background shell of the session until 3.6.0.44: since then it is not asked "
     "about where one that names nothing running is not"),
    ("docs/ARCHITECTURE-permissions.md", "Everything else is decided as before: a TaskStop that names a shell or helper",
     "### A TaskStop that names a background shell (3.6.0.44)"),
)


@test
def test_the_corrections_of_3_6_0_44_have_their_entries(ctx: Ctx):
    """3.6.0.44 (gate line M1 on v3.6.0.43): a reading of 3.6.0.43's tag found the pages saying less than the record
    in places (real runs on 3.6.0.42's tag and on 3.6.0.43's tag that the limits page did not name; 3.6.0.43's three
    changes called tested on stand-ins only), more in others ("once on Windows"; a worker's environment with "no
    secret at all"; a call "refused" where a `PermissionRequest` hook is asked first), and without one limit of
    3.6.0.43's own notes; and six code changes of 3.6.0.44 change what the pages say of a run's end words, of the
    Feed, of "recovered", of a rule on a program's name and of a TaskStop that names a background shell. Each place has
    its entry in docs/CORRECTIONS.md's
    3.6.0.44 section (newest first); thirteen dated correction lines stand under twelve places of released notes,
    whose own lines a diff against the tag shows unchanged. Red on v3.6.0.43: no 3.6.0.44 section, and the old words
    stood."""
    def norm(s: str) -> str:
        return " ".join(s.split())
    log = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
    at, older = log.find("## [3.6.0.44]"), log.find("## [3.6.0.43]")
    sec = log[at:older] if 0 <= at < older else ""
    ctx.check("CHANGELOG.md: a 3.6.0.44 section (unreleased, or dated by its release) above 3.6.0.43", bool(sec))
    ctx.check("its lines are at most 118 characters", all(len(x) <= 118 for x in sec.splitlines()))
    for head in ("### Fixed", "### Docs", "### Known limits"):
        ctx.check(f"it has {head!r}", head in sec)
    ctx.check("it says how to go back, and the keys it adds",
              "Going back: `halo update --to v3.6.0.43` goes back from this version." in norm(sec)
              and "`assessment`" in sec and "`receipt`" in sec)
    added = [x for x in log[older:].splitlines() if "Correction (2026-12-25, in 3.6.0.44):" in x]
    ctx.check(f"thirteen correction lines of 3.6.0.44 stand under released notes, got {len(added)}", len(added) == 13)
    for line in added:
        ctx.check(f"a correction line starts its own line, at most 118 characters: {line[:50]!r}",
                  line.startswith("  Correction (") and len(line) <= 118)
    for rel, was, now in _Y_CORRECTED:
        page = norm((REPO / rel).read_text(encoding="utf-8"))
        ctx.check(f"{rel}: {was[:40]!r} stands no more, and it says {now[:50]!r}", was not in page and now in page)

    corr = norm((REPO / "docs" / "CORRECTIONS.md").read_text(encoding="utf-8"))
    head = re.search(r"## Corrected in 3\.6\.0\.44 \(\d{4}-\d{2}-\d{2}\)", corr)
    below = corr.find("## Corrected in 3.6.0.43 (2026-12-25)")
    new = corr[head.start():below] if head and 0 <= head.start() < below else ""
    ctx.check("docs/CORRECTIONS.md has a 3.6.0.44 section, newest first", bool(new))
    for sub in ("### The pages", "### The released notes", "### This list itself"):
        ctx.check(f"it has {sub!r}", sub in new)
    places = [f"`{rel}:{line}`" for rel, lines in _Y_PLACES for line in lines]
    ctx.check(f"the table names its places, got {len(places)}", len(places) >= 70)
    for place in places:
        ctx.check(f"{place} has its entry in the 3.6.0.44 section", f"**{place}**" in new)
    # at least these entries: two entries can share one place (a sentence corrected and a paragraph added after it)
    ctx.check("each entry ends with its date and 3.6.0.44",
              len(re.findall(r"Corrected \d{4}-\d{2}-\d{2}, in 3\.6\.0\.44\.", new)) >= len(places))
    ctx.check("the entry of 3.6.0.43 whose \"Now\" is corrected again says so under it, and keeps its words",
              "Corrected again 2026-12-25, in 3.6.0.44:" in corr[below:]
              and "it stops nothing, and nothing is recorded;" in corr[below:])


# 3.6.0.45 (gate line M1 on v3.6.0.44): every place of its section of the corrections list, as (file, lines at the tag).
_Z_PLACES = (
    ("README.md", ("139-142",)),
    ("docs/AGENTS.md", ("25-26",)),
    ("docs/ARCHITECTURE-modules.md", ("366-368",)),
    ("docs/ARCHITECTURE-permissions.md", ("15-16", "261")),
    ("docs/ARCHITECTURE-runtime.md", ("151-156",)),
    ("docs/COMMANDS-main-misc.md", ("189-194",)),
    ("docs/COMMANDS-mcp.md", ("111-116",)),
    ("docs/CONFIG.md", ("381",)),
    ("docs/GUEST.md", ("3", "9-10", "190-194", "230-232", "373-375", "388-389")),
    ("docs/INSTALL.md", ("104-106",)),
    ("docs/KNOWN-LIMITS.md", ("14-16", "20-22", "23-24", "26-29", "30-32", "57-61", "63-66", "69-72", "73-77",
     "78-91", "91", "101-108", "150-154", "167", "192", "201-204", "217-222", "226-228", "230-233", "242-245",
     "254-255", "258-260", "267-268", "273-279", "298-299", "315", "327-328", "361-368", "371", "377", "379-386",
     "390-391", "398", "403", "465-466", "477-479", "481-486", "486", "488", "490", "492", "493-494", "498-505",
     "509", "541-544", "561-563", "567-569", "569", "605-608", "628-632")),
    ("docs/PLANNER.md", ("132-135",)),
    ("docs/README.md", ("143",)),
    ("docs/STUDIO-sections.md", ("67",)),
    ("docs/STUDIO-workflows.md", ("125-128", "133-134", "152-155", "177-180", "191-194", "207", "221-222", "224-228",
     "230-233", "268-269", "281", "303-305", "311-313", "322-323")),
    ("docs/TROUBLESHOOTING.md", ("307-312",)),
    ("CHANGELOG.md", ("29-32",)),
    ("docs/CORRECTIONS.md", ("716-719", "870", "968-977", "998")),
)
# (file, words that stood in v3.6.0.44 ("\x00": none, the words are an added limit or sentence), words now)
_Z_CORRECTED = (
    # 3.6.0.48 changed the line again (it runs the saved file only when its download succeeded): the words of
    # 3.6.0.45 to 3.6.0.47 after `-OutFile ...;` stand no more
    ("README.md", "-c \"irm https://raw.githubusercontent.com", "-OutFile $env:TEMP\\install-halo.ps1; if ($?) { "
     "powershell -ExecutionPolicy ByPass -File $env:TEMP\\install-halo.ps1 }"),
    ("docs/INSTALL.md", "-c \"irm https://raw.githubusercontent.com", "-OutFile $env:TEMP\\install-halo.ps1; "
     "if ($?) { powershell -ExecutionPolicy ByPass -File $env:TEMP\\install-halo.ps1 }"),
    ("docs/INSTALL.md", "\x00", "Up to 3.6.0.44 this page gave another line, which piped the installer into `iex`"),
    # 3.6.0.47 corrected this sentence again (two more tags on record), and 3.6.0.48 and 3.6.0.49 once more each
    # (one more): its words of 3.6.0.45 stand no more either
    ("docs/KNOWN-LIMITS.md", "on Linux on the six releases above", "on Linux on the eleven releases above"),
    ("docs/KNOWN-LIMITS.md", "\x00", "**On Windows, Microsoft Defender can stop the install line the pages gave up to "
     "3.6.0.44**"),
    ("docs/KNOWN-LIMITS.md", "\x00", "of 3.6.0.45's changes: both on this release's tag."),
    ("docs/STUDIO-workflows.md", "\x00", "Since 3.6.0.45 the record marks each of them too: the result line of such a "
     "command in its agent's session log"),
    ("docs/STUDIO-workflows.md", "its step lines count the commands that ran under it).", "and since 3.6.0.45 the "
     "result line of each such command in its agent's session log carries the mark)."),
    ("docs/KNOWN-LIMITS.md", "a script pressed it in two real runs on 3.6.0.40, and each ended",
     "a script pressed it in the page in five real runs"),
    ("docs/COMMANDS-main-misc.md", "one exception since 3.6.0.43",
     "with two exceptions: the mode table's ask of a TaskStop that names nothing running"),
    ("docs/TROUBLESHOOTING.md", "One exception since 3.6.0.43",
     "Two exceptions: the mode table's ask of a TaskStop that names nothing running"),
    ("docs/ARCHITECTURE-permissions.md", "On the tag itself it is not yet run.",
     "It ran in one real run on 3.6.0.44's tag (`rc3644/D`"),
    ("docs/ARCHITECTURE-permissions.md", "in Studio runs on 3.6.0.43's tag such reads",
     "and in one on 3.6.0.44's tag (`rc3644/SD`, its first run), such reads"),
    ("docs/AGENTS.md", "\u0000",
     "Halo's record names for each agent the model that the `needs` of its file picked"),
    ("docs/KNOWN-LIMITS.md", "\u0000",
     "**In every hand-out whose record keeps the worker's calls, the server took a load time for both "
     "of them**"),
    ("docs/KNOWN-LIMITS.md", "\u0000",
     "**The mark on a command that ran under consent is kept in its agent's session log only**"),
    ("docs/KNOWN-LIMITS.md", "\u0000", "**The status line can draw a higher cost than the run's receipt.**"),
)


@test
def test_the_corrections_of_3_6_0_45_have_their_entries(ctx: Ctx):
    """3.6.0.45 (gate line M1 on v3.6.0.44): the gate's runs on 3.6.0.44's tag found the documented Windows install
    line stopped by Microsoft Defender and no single command marked as run under consent; a reading of 3.6.0.44's tag
    found the pages saying less than the record in places (the page's Stop and the marks of runs from Studio named on
    3.6.0.40 only; one TaskStop exception named where there are two), and the runs made on that tag and before
    3.6.0.45's are now named where a page names real runs. Each place has its entry in docs/CORRECTIONS.md's 3.6.0.45
    section (newest first); the dated correction lines stand under released notes, whose own lines a diff against the
    tag shows unchanged. Red on v3.6.0.44: no 3.6.0.45 section, and the old words stood."""
    def norm(s: str) -> str:
        return " ".join(s.split())
    log = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
    at, older = log.find("## [3.6.0.45]"), log.find("## [3.6.0.44]")
    sec = log[at:older] if 0 <= at < older else ""
    ctx.check("CHANGELOG.md: a 3.6.0.45 section (unreleased, or dated by its release) above 3.6.0.44", bool(sec))
    ctx.check("its lines are at most 118 characters", all(len(x) <= 118 for x in sec.splitlines()))
    for head in ("### Fixed", "### Changed", "### Docs", "### Known limits"):
        ctx.check(f"it has {head!r}", head in sec)
    ctx.check("it says how to go back, and the key it adds",
              "Going back: `halo update --to v3.6.0.44` goes back from this version." in norm(sec)
              and "`allowed_by`" in sec)
    ctx.check("it names the line that was stopped, the line now, and that the installer is not changed",
              "| iex" in norm(sec) and "-OutFile $env:TEMP\\install-halo.ps1" in norm(sec)
              and "Microsoft Defender" in sec and "The installer's file is not changed." in norm(sec))
    added = [x for x in log[older:].splitlines() if "Correction (2026-12-26, in 3.6.0.45):" in x]
    ctx.check(f"one correction line(s) of 3.6.0.45 stand under released notes, got {len(added)}",
              len(added) == 1)
    for line in added:
        ctx.check(f"a correction line starts its own line, at most 118 characters: {line[:50]!r}",
                  line.startswith("  Correction (") and len(line) <= 118)
    for rel, was, now in _Z_CORRECTED:
        page = norm((REPO / rel).read_text(encoding="utf-8"))
        ctx.check(f"{rel}: {was[:40]!r} stands no more, and it says {now[:50]!r}", was not in page and now in page)

    corr = norm((REPO / "docs" / "CORRECTIONS.md").read_text(encoding="utf-8"))
    head = re.search(r"## Corrected in 3\.6\.0\.45 \(\d{4}-\d{2}-\d{2}\)", corr)
    below = corr.find("## Corrected in 3.6.0.44 (2026-12-25)")
    new = corr[head.start():below] if head and 0 <= head.start() < below else ""
    ctx.check("docs/CORRECTIONS.md has a 3.6.0.45 section, newest first", bool(new))
    for sub in ("### The pages", "### The released notes", "### This list itself"):
        ctx.check(f"it has {sub!r}", sub in new)
    places = [f"`{rel}:{line}`" for rel, lines in _Z_PLACES for line in lines]
    ctx.check(f"the table names its places, got {len(places)}", len(places) >= 89)
    for place in places:
        ctx.check(f"{place} has its entry in the 3.6.0.45 section", f"**{place}**" in new)
    # at least these entries: two entries can share one place (a sentence corrected and a paragraph added after it)
    ctx.check("each entry ends with its date and 3.6.0.45",
              len(re.findall(r"Corrected \d{4}-\d{2}-\d{2}, in 3\.6\.0\.45\.", new)) >= len(places))
    again = [x for x in corr[below:].split(" - ") if x.startswith("Corrected again 2026-12-26, in 3.6.0.45:")]
    ctx.check(f"four entries of 3.6.0.44's section have a dated line of 3.6.0.45 under them, "
              f"got {len(again)}", len(again) == 4)


# 3.6.0.46 (a security review of v3.6.0.45): every place of its section of the corrections list, as (file, lines at
# the tag).
_S_PLACES = (
    ("SECURITY.md", ("7-10", "15-17", "25", "26-27", "30", "44-45", "46", "70-71", "84-85", "112", "126")),
    ("docs/ARCHITECTURE-permissions.md", ("20-22", "22", "99-100", "128-135")),
    ("docs/ARCHITECTURE.md", ("53",)),
    ("docs/COMMANDS-health.md", ("291-293",)),
    ("docs/COMMANDS-local-servers.md", ("54-55",)),
    ("docs/COMMANDS-main-io.md", ("164-166", "172")),
    ("docs/COMMANDS-main-misc.md", ("259",)),
    ("docs/COMMANDS-mcp.md", ("68-69", "107-108", "158-159")),
    ("docs/COMMANDS-studio.md", ("17-18",)),
    ("docs/CONFIG.md", ("62-63", "191-193", "195-197", "199-200", "204-205")),
    ("docs/EXTENSION_API.md", ("154", "285-286", "1074")),
    ("docs/GUEST.md", ("304-306",)),
    ("docs/HANDBOOK.md", ("435-437",)),
    ("docs/INSTALL.md", ("108-110", "213-214")),
    ("docs/KNOWN-LIMITS.md", ("105-107", "191-192", "207-210", "238-241", "245-248", "755-756", "824-825")),
    ("docs/MODELS-engines.md", ("64-65",)),
    ("docs/ORCHESTRA.md", ("1055-1056",)),
    ("docs/PACKS.md", ("339-340", "722-725", "728-729", "734-735")),
    ("docs/POOL.md", ("195-196",)),
    ("docs/README.md", ("179",)),
    ("docs/REVIEW.md", ("37",)),
    ("docs/SLASH-COMMANDS-tui.md", ("295-300", "306-309")),
    ("docs/STUDIO-builder.md", ("34",)),
    ("docs/STUDIO-local-pool.md", ("86-87",)),
    ("docs/STUDIO-local-routes.md", ("18-19",)),
    ("docs/STUDIO-local-voice.md", ("69-71",)),
    ("docs/STUDIO-security.md", ("27-28", "52-54", "84-85")),
    ("docs/STUDIO-session.md", ("158-160",)),
    ("docs/STUDIO-setup.md", ("189", "228")),
    ("docs/STUDIO-workflows.md", ("51", "261-264", "292", "323-325")),
    ("docs/STUDIO.md", ("25",)),
    ("docs/TROUBLESHOOTING.md", ("62-63", "218-221", "253-254")),
    ("docs/harness/INSTALL.md", ("270-271",)),
    ("docs/harness/SECURITY-REVIEW-2.0.10.md", ("176-177", "179", "401")),
    ("CHANGELOG.md", ("779-781", "900-910", "965-967", "1091-1098", "5847-5848", "6480-6484", "11629", "11685",
     "11773-11776", "13452-13462")),
    ("docs/CORRECTIONS.md", ("4753-4757",)),
)
# (file, words that stood in v3.6.0.45 ("\x00": none, the words are added), words now)
_S_CORRECTED = (
    ("docs/harness/SECURITY-REVIEW-2.0.10.md", "(`halo update` already checks release checksums)",
     "it compares the file with nothing for an install from git"),
    ("docs/INSTALL.md", "(its checksums are read first,", "without comparing that file with what it installs"),
    ("docs/COMMANDS-health.md", "fails open with a warning",
     "nothing is installed). The file itself is compared with nothing for an install from git"),
    ("docs/KNOWN-LIMITS.md", "gets the checksums read and",
     "gets the check that its release has a `checksums.txt` file"),
    ("SECURITY.md", "Three things listen on the network", "Four things listen on the network"),
    # 3.6.0.48 moved the sentence on (it names the security sections and 3.6.0.47's notes now) and 3.6.0.49 again (it
    # names that version and its section too); 3.6.0.46's part of it is what stands here
    ("SECURITY.md", "Versions before 3.4.1.2 have known security problems",
     "have known security problems that are fixed in 3.6.0.46, 3.6.0.47, 3.6.0.48 and 3.6.0.49 (\"3.6.0.46: the "
     "security pass\""),
    ("SECURITY.md", "\x00", "## 3.6.0.46: the security pass"),
    ("SECURITY.md", "\x00",
     "A review of v3.6.0.45 (2026-12-28), with GitHub's code scanning switched on that day, found 7 high and 8 "
     "medium faults and 21 low ones."),
    # the Security part's first sentence, as 3.6.0.48 words it (limits of three versions stand there now)
    ("docs/KNOWN-LIMITS.md", "\x00",
     "What the security reviews found and Halo does not close, and what the fixes changed that you can run into."),
    ("docs/STUDIO-security.md", "tested on stand-ins). A request without it",
     "**The page itself is served without the token.**"),
    ("docs/STUDIO.md", "reuses that instance (prints its URL", "reuses what answers on that port (prints its URL"),
    ("docs/ARCHITECTURE-permissions.md", "never need an explicit rule",
     "need no explicit rule, except, since 3.6.0.46, in the cases"),
    ("docs/ARCHITECTURE-permissions.md", "\x00", "**How Halo reads a shell line (3.6.0.46).**"),
    # since 3.6.0.48 llama-server gets a key; mlx and the speech servers still get none
    ("docs/MODELS-engines.md", "Halo's provider keys left out, its own key added.",
     "mlx and the speech servers get no key"),
    ("docs/ORCHESTRA.md", "token guard as every Studio route.", "token guard as the rest of `/api/`."),
    ("docs/CONFIG.md", "\x00",
     "Since 3.6.0.46 the two settings keys approve nothing in a folder you have not trusted"),
    ("docs/SLASH-COMMANDS-tui.md", "escaped inside the command's own", "is not put into a span"),
    ("docs/GUEST.md", "\x00", "Since 3.6.0.46 Grep's built-in search skips a file whose real place"),
    ("docs/TROUBLESHOOTING.md", "A `-p` run auto-approves a `.mcp.json` server",
     "A `-p` run in a trusted folder auto-approves a `.mcp.json` server"),
)


@test
def test_the_security_pass_of_3_6_0_46_has_its_notes_and_its_entries(ctx: Ctx):
    """3.6.0.46: a security review of v3.6.0.45 (2026-12-28) found faults in the code and sentences of the pages
    that said more than the code does, and a second review found ways round the first fixes. The notes say what was
    fixed and what changed for ordinary use; SECURITY.md lists what the release closes and the limits page, under
    Security, what stays open; a new part page says how Halo reads a shell line. Each place has its entry in
    docs/CORRECTIONS.md's 3.6.0.46 section (newest first); dated correction lines stand under released notes whose
    words said more than their version's code did, and one entry of the list has a dated line under it. Red on
    v3.6.0.45: no 3.6.0.46 section, and the old words stood."""
    def norm(s: str) -> str:
        return " ".join(s.split())
    log = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
    at, older = log.find("## [3.6.0.46]"), log.find("## [3.6.0.45]")
    sec = log[at:older] if 0 <= at < older else ""
    ctx.check("CHANGELOG.md: a 3.6.0.46 section (unreleased, or dated by its release) above 3.6.0.45", bool(sec))
    ctx.check("its lines are at most 118 characters", all(len(x) <= 118 for x in sec.splitlines()))
    for head in ("### Fixed", "### Changed", "### Docs", "### Known limits"):
        ctx.check(f"it has {head!r}", head in sec)
    ctx.check("it says how to go back, and what this version leaves that 3.6.0.45 does not use",
              "Going back: `halo update --to v3.6.0.45` goes back from this version." in norm(sec)
              and "`setup-check`" in sec and "`~/.halo/run/git-empty`" in sec)
    ctx.check("it says what the review found", "7 high and 8 medium" in norm(sec))
    added = [x for x in log[older:].splitlines() if "Correction (2026-12-29, in 3.6.0.46):" in x]
    ctx.check(f"10 correction line(s) of 3.6.0.46 stand under released notes, got {len(added)}",
              len(added) == 10)
    for line in added:
        ctx.check(f"a correction line starts its own line, at most 118 characters: {line[:50]!r}",
                  line.startswith("  Correction (") and len(line) <= 118)
    for rel, was, now in _S_CORRECTED:
        page = norm((REPO / rel).read_text(encoding="utf-8"))
        ctx.check(f"{rel}: {was[:40]!r} stands no more, and it says {now[:50]!r}", was not in page and now in page)
    shell = (REPO / "docs" / "ARCHITECTURE-shell.md").read_text(encoding="utf-8")
    for head in ("## The commands of a Bash line", "## Paths in a Bash command",
                 "## A PowerShell command's name", "## The git and gh commands that only read"):
        ctx.check(f"docs/ARCHITECTURE-shell.md has {head!r}", f"\n{head}\n" in shell)

    corr = norm((REPO / "docs" / "CORRECTIONS.md").read_text(encoding="utf-8"))
    head = re.search(r"## Corrected in 3\.6\.0\.46 \(\d{4}-\d{2}-\d{2}\)", corr)
    below = corr.find("## Corrected in 3.6.0.45 (2026-12-26)")
    new = corr[head.start():below] if head and 0 <= head.start() < below else ""
    ctx.check("docs/CORRECTIONS.md has a 3.6.0.46 section, newest first", bool(new))
    for sub in ("### The pages", "### The released notes", "### This list itself"):
        ctx.check(f"it has {sub!r}", sub in new)
    places = [f"`{rel}:{line}`" for rel, lines in _S_PLACES for line in lines]
    ctx.check(f"the table names its places, got {len(places)}", len(places) >= 83)
    for place in places:
        ctx.check(f"{place} has its entry in the 3.6.0.46 section", f"**{place}**" in new)
    # at least these entries: several entries can share one place (lines added after one line of a page)
    ctx.check("each entry ends with its date and 3.6.0.46",
              len(re.findall(r"Corrected \d{4}-\d{2}-\d{2}, in 3\.6\.0\.46\.", new)) >= len(places))
    again = [x for x in corr[below:].split(" - ") if x.startswith("Corrected again 2026-12-29, in 3.6.0.46:")]
    ctx.check(f"1 entry of an earlier section has a dated line of 3.6.0.46 under it, got {len(again)}",
              len(again) == 1)


_T_PLACES = (
    ("docs/CONFIG.md", ("302",)),
    ("docs/KNOWN-LIMITS.md", ("6", "20-25", "110-115", "115", "405-406", "469-474", "611-615", "630-633", "638-641",
                              "669-672", "727-728", "732-736", "746-748", "836-837", "847", "1102")),
    ("docs/PLANNER.md", ("136",)),
    ("docs/REMOTE.md", ("60-62",)),
    ("docs/TROUBLESHOOTING.md", ("244-245", "257-259")),
    ("CHANGELOG.md", ("2531-2532", "6507-6509", "12903-12904", "14915-14916")),
)
# (file, words that stood in v3.6.0.46 ("\x00": none, the words are added), words now)
_T_CORRECTED = (
    ("docs/TROUBLESHOOTING.md", "(never a raw secret value -- env/header values are always masked)",
     "A secret in another shape (a bare key, for one) is printed as it stands."),
    ("docs/TROUBLESHOOTING.md", "All captured stdout/stderr is included (masked)",
     "up to five of the last lines of its own log are included"),
    ("docs/KNOWN-LIMITS.md", "\x00",
     "A sentence of this page that names or counts real runs counts up to the release it names, and no further."),
    ("docs/KNOWN-LIMITS.md", "typed in such a scratch home before this release's tag, installed 3.6.0.44",
     "installed 3.6.0.44 before 3.6.0.45's tag and 3.6.0.45, 3.6.0.46 and 3.6.0.47 each on its tag"),
    ("docs/KNOWN-LIMITS.md", "was typed once, in a scratch home on the PC the releases are checked on",
     "was typed four times on record, each in a scratch home on the PC the releases are checked on"),
    ("docs/KNOWN-LIMITS.md", "was seen in one real run of this release's code, `pre3645/B`",
     "was seen first in one real run of 3.6.0.45's code before its tag, `pre3645/B`"),
    ("docs/KNOWN-LIMITS.md", "\x00", "of 3.6.0.47's changes: each of the four fixes."),
    ("docs/KNOWN-LIMITS.md", "the real run that showed the token unhidden was made on 3.6.0.46's tag",
     "The three real runs on record that showed the token unhidden were made on the tags of 3.6.0.43, 3.6.0.45 and "
     "3.6.0.46"),
    ("docs/KNOWN-LIMITS.md", "You decide's case is tested on stand-ins, not yet in a real run.",
     "You decide's case is tested on stand-ins, and was not seen in those runs."),
    ("docs/KNOWN-LIMITS.md", "in each of the nine real runs on record", "in each of the thirteen real runs on record"),
    ("docs/KNOWN-LIMITS.md", "in six real hand-outs", "in eight real hand-outs"),
    ("docs/KNOWN-LIMITS.md", "in each of the six sweeps on record", "in each of the eight sweeps on record"),
    ("docs/KNOWN-LIMITS.md", "in the six hand-out sittings on record", "in the eight hand-out sittings on record"),
    ("docs/KNOWN-LIMITS.md", "in each of the six hand-out sittings on record",
     "in each of the eight hand-out sittings on record"),
    # 3.6.0.48 made it ten releases and 3.6.0.49 eleven (each counts the checks on the tag before it)
    ("docs/KNOWN-LIMITS.md", "on Linux on the seven releases above", "on Linux on the eleven releases above"),
    ("docs/KNOWN-LIMITS.md", "Typed on that PC in Windows PowerShell 5.1 before this release's tag",
     "in Windows PowerShell 5.1, the line of 3.6.0.45 to 3.6.0.47 installed from nothing four times"),
    ("docs/KNOWN-LIMITS.md", "a file git ignores, and every change made outside a git repo.",
     "a file under a filter that the folder's own git config names"),
    ("docs/KNOWN-LIMITS.md", "**Halo hides its own secrets in a tool's output by their exact text",
     "**Halo hides the secret values of a list of its own files in a tool's text output, by their exact text.**"),
    ("docs/KNOWN-LIMITS.md", "\x00", "A file that is not on the list is shown as it stands"),
    ("docs/KNOWN-LIMITS.md", "\x00", "**The mask on an MCP error text goes by shape and by the values Halo knows.**"),
    ("docs/KNOWN-LIMITS.md", "\x00",
     "What a stdio server itself writes to its error output is kept in that server's log"),
    ("docs/PLANNER.md", "A You decide answer that fills it has not been seen in a real run.",
     "A You decide answer that fills it was not seen in the seven."),
    ("docs/CONFIG.md", "the host steward's key -- still read", "since 3.6.0.47, the live-session list"),
    ("docs/CONFIG.md", "still read, with their secret values shown as `[hidden]` in the output of",
     "each of their secret values of 8 characters or more that the output holds as it stands reads `[hidden]`"),
    ("docs/REMOTE.md", "The token is never logged or printed by `halo remote sessions`",
     "a command that prints that file prints the token"),
    ("docs/REMOTE.md", "a 0600 file in your own state directory", "that mode does not limit who can read a file"),
    ("docs/KNOWN-LIMITS.md", "\x00", "What Halo takes for a secret value:"),
    # 3.6.0.48 closed these two limits; the page says what stood up to 3.6.0.47
    ("docs/KNOWN-LIMITS.md", "\x00", "Up to 3.6.0.47 only `http`, `https`, `ws` and `wss` addresses were cut"),
    ("docs/KNOWN-LIMITS.md", "\x00",
     "the `tools/list` error of `halo mcp test` and of a server that connects was kept as it came"),
)


@test
def test_the_corrections_of_3_6_0_47_have_their_entries(ctx: Ctx):
    """3.6.0.47 (gate line M1 on v3.6.0.46): a reading of 3.6.0.46's tag found sentences of the limits page that
    count real runs and stopped before the checks made on 3.6.0.45's and 3.6.0.46's tags, or said "this release" of
    an older one, and the troubleshooting page saying more than the code of what the MCP deep dive masks; three real
    runs, the last on that tag, showed the live-session list's control token unhidden in a command's output. A reading
    of this version's own pages before its release found more: sentences that named one of those three runs, a remote
    page and three released notes that said more than the record, and limits the notes gave and the limits page did
    not. A second reading, of what was changed after the first, found the remote page calling the live-session list a
    0600 file, and limits no page gave: what Halo takes for a secret value in a file, where the cut of an address in
    an MCP error text stops, and two error texts that pass through neither the cut nor the mask where they are made.
    The notes say the four fixes; each corrected place has its entry in docs/CORRECTIONS.md's 3.6.0.47 section
    (newest first), and a dated correction line stands under each of four released notes. Red on v3.6.0.46: no
    3.6.0.47 section, and the old words stood."""
    def norm(s: str) -> str:
        return " ".join(s.split())
    log = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
    at, older = log.find("## [3.6.0.47]"), log.find("## [3.6.0.46]")
    sec = log[at:older] if 0 <= at < older else ""
    ctx.check("CHANGELOG.md: a 3.6.0.47 section (unreleased, or dated by its release) above 3.6.0.46", bool(sec))
    ctx.check("its lines are at most 118 characters", all(len(x) <= 118 for x in sec.splitlines()))
    for head in ("### Fixed", "### Docs", "### Known limits"):
        ctx.check(f"it has {head!r}", head in sec)
    ctx.check("it says how to go back, and that it writes nothing new",
              "Going back: `halo update --to v3.6.0.46` goes back from this version." in norm(sec)
              and "This version writes no new file or record kind." in norm(sec))
    ctx.check("it names the fixes, and that none is run for real",
              "`~/.halo/run/sessions.json`" in sec and "`Authorization: Bearer <credential>`" in norm(sec)
              and "nested too deep to be read as JSON" in norm(sec) and "a port that is not a number" in norm(sec)
              and "None of this version's fixes is run for real" in norm(sec))
    ctx.check("it gives the limits of the cut of an address, and the two error texts that pass through neither",
              "Only an `http`, `https`, `ws` or `wss` address is cut." in norm(sec)
              and "Two error texts do not pass through the cut and the mask where they are made" in norm(sec))
    ctx.check("it names the three real runs that showed the token, and none of them alone",
              all(run in sec for run in ("`rc3643/SD`", "`rc3645/SB_attempt2`", "`rc3646/SD`"))
              and "In a real run on 3.6.0.46's tag" not in norm(sec))
    added = [x for x in log[older:].splitlines() if "Correction (2026-12-30, in 3.6.0.47):" in x]
    ctx.check(f"four correction lines of 3.6.0.47 stand under released notes, got {len(added)}", len(added) == 4)
    for line in added:
        ctx.check(f"a correction line starts its own line, at most 118 characters: {line[:50]!r}",
                  line.startswith("  Correction (") and len(line) <= 118)
    for rel, was, now in _T_CORRECTED:
        page = norm((REPO / rel).read_text(encoding="utf-8"))
        ctx.check(f"{rel}: {was[:40]!r} stands no more, and it says {now[:50]!r}", was not in page and now in page)

    corr = norm((REPO / "docs" / "CORRECTIONS.md").read_text(encoding="utf-8"))
    head = re.search(r"## Corrected in 3\.6\.0\.47 \(\d{4}-\d{2}-\d{2}\)", corr)
    below = corr.find("## Corrected in 3.6.0.46 (2026-12-28)")
    new = corr[head.start():below] if head and 0 <= head.start() < below else ""
    ctx.check("docs/CORRECTIONS.md has a 3.6.0.47 section, newest first", bool(new))
    for sub in ("### The pages", "### The released notes"):
        ctx.check(f"it has {sub!r}", sub in new)
    places = [f"`{rel}:{line}`" for rel, lines in _T_PLACES for line in lines]
    ctx.check(f"the table names its places, got {len(places)}", len(places) == 25)
    for place in places:
        ctx.check(f"{place} has its entry in the 3.6.0.47 section", f"**{place}**" in new)
    ctx.check("each entry ends with its date and 3.6.0.47",
              len(re.findall(r"Corrected \d{4}-\d{2}-\d{2}, in 3\.6\.0\.47\.", new)) == len(places))


# 3.6.0.48 (the open security items): every place of its section of the corrections list, as (file, lines at
# tag v3.6.0.47). One place holds thirteen entries: the limits added at the end of the limits page's Security
# part.
_U_PLACES = (
    ("README.md", ("142",)),
    ("SECURITY.md", ("15-17", "34", "48-51", "56-59", "78-79", "80-83", "135-139", "164", "167", "242-245",
                     "248-250", "326-328", "329-331", "346-347")),
    ("docs/ARCHITECTURE-modules.md", ("55-57",)),
    ("docs/ARCHITECTURE-permissions.md", ("13-16", "70", "77", "114-115", "130-135", "165-168", "172", "304-307")),
    ("docs/ARCHITECTURE-shell.md", ("95-96", "103-104", "104", "106-107", "116-117", "124-125", "147-148",
                                    "161-167", "171", "197-198")),
    ("docs/COMMANDS-health.md", ("271-280",)),
    ("docs/COMMANDS-local.md", ("172",)),
    ("docs/COMMANDS-main-io.md", ("169-174",)),
    ("docs/COMMANDS-mcp.md", ("70-81", "177-180", "248")),
    ("docs/COMMANDS-packs.md", ("116-118",)),
    ("docs/COMMANDS-sessions.md", ("241-259",)),
    ("docs/COMMANDS-studio.md", ("19-21",)),
    ("docs/CONFIG.md", ("203-209", "235-237", "302", "381", "749-750")),
    ("docs/CREW-FORMATS.md", ("44",)),
    ("docs/EXTENSION_API.md", ("273", "314-315", "586-587")),
    ("docs/GUEST.md", ("257-258", "266-268")),
    ("docs/HANDBOOK.md", ("435-439", "448-452")),
    ("docs/INSTALL.md", ("105", "108-113")),
    ("docs/KNOWN-LIMITS.md", ("8-11", "25-30", "115-119", "125-131", "237-245", "262-263", "266-268", "277-278",
                              "281-282", "574-577", "616-618", "754-756", "760-764", "773-777", "832-833",
                              "834-839", "872", "874-880", "882-888", "889-891", "902-906", "916-920", "921-923",
                              "924-928", "929-936", "937-942", "947-950", "951-954", "955-959", "964-965",
                              "966-968", "976-977", "988-993", "997-999", "1012-1015", "1019-1025", "1026-1029",
                              "1030-1033", "1042-1049", "1054-1057", "1078-1080", "1081-1085", "1086-1095",
                              "1130-1131", "1136-1158", "1159-1181")),
    ("docs/LOCAL-MODELS.md", ("438-439", "450-451")),
    ("docs/MODELS-engines.md", ("65-68",)),
    ("docs/MODELS-huggingface.md", ("236-237",)),
    ("docs/PACKS.md", ("513-514", "537-539", "748-749")),
    ("docs/PLANNER.md", ("188-191",)),
    ("docs/PRIVACY.md", ("89-90",)),
    ("docs/REMOTE.md", ("66-68",)),
    ("docs/SLASH-COMMANDS-keys.md", ("141-143",)),
    ("docs/SLASH-COMMANDS-session.md", ("297-301",)),
    ("docs/SLASH-COMMANDS-tui.md", ("329-332",)),
    ("docs/STUDIO-local.md", ("298-300",)),
    ("docs/STUDIO-packs.md", ("89-93", "105-107")),
    ("docs/STUDIO-security.md", ("31-34",)),
    ("docs/STUDIO-session.md", ("159-160",)),
    ("docs/STUDIO-workflows.md", ("187-196", "262-271", "280-288", "296", "298-300", "308-309", "324", "341-344")),
    ("docs/STUDIO.md", ("25",)),
    ("docs/TROUBLESHOOTING.md", ("221-223", "266-269")),
    ("docs/harness/INSTALL.md", ("169-171", "272-274")),
    ("CHANGELOG.md", ("47-48", "228", "255-256", "288-290", "291-292", "350-351", "372-374", "393-396", "426-427",
                      "430-431", "651", "656", "2334-2335", "2631-2632", "2693-2694", "3056-3057", "6529-6530",
                      "6673-6675", "12390", "12391", "12393", "12417", "12452", "12965-12968", "12984",
                      "13012-13013", "13024-13026", "15110")),
)
_U_ENTRIES = 175  # 147 for the pages, 28 for released notes
# (file, words that stood in v3.6.0.47 ("\x00": none, the words are added), words now)
_U_CORRECTED = (
    # 3.6.0.49 moved these two sentences on (its own version and section in the first, its one line in the second);
    # 3.6.0.48's part of each is what stands here
    ("SECURITY.md", "Versions before 3.6.0.46 have known security problems",
     "\"3.6.0.48: the open security items\" and"),
    ("docs/KNOWN-LIMITS.md", "The last two lines are 3.6.0.47's",
     "The thirteen lines before the last one are 3.6.0.48's"),
    ("docs/KNOWN-LIMITS.md", "in the run on 3.6.0.46's tag two values of the Studio info file came back hidden",
     "in each of the three runs two values of the Studio info file, which the same agent printed, came "
     "back hidden"),
    ("docs/KNOWN-LIMITS.md", "\x00",
     "Since 3.6.0.48 such a command that reads outside the working folders is asked about in `default`, "
     "`acceptEdits` and `plan` (`plan` refuses, as before, one fed by `xargs`, wrapped in another command "
     "or inside `$( )`) and refused in `dontAsk`"),
    ("docs/KNOWN-LIMITS.md", "\x00",
     "In a session at `plan`, Studio's Run it form offers no consent"),
    ("docs/PACKS.md", "`halo pack grant <id> <name> [--off]` at once",
     "is first shown in a dialog and given on its Grant button"),
    ("docs/STUDIO-workflows.md", "the run), plan mode, `--restricted`",
     "the run), plan's ban, `--restricted`"),
    ("docs/INSTALL.md", "the part after `;` still runs an `install-halo.ps1`",
     "Since 3.6.0.48 the line runs nothing when the download fails"),
    ("docs/ARCHITECTURE-permissions.md", "\x00",
     "Since 3.6.0.48 the rules meet more of Bash's readers and writers"),
)


@test
def test_the_open_security_items_of_3_6_0_48_have_their_notes_and_their_entries(ctx: Ctx):
    """3.6.0.48: every security item still open on record after 3.6.0.47 was read against that version's code and
    closed where a bounded change closes one; a second pass tried to get past the fixes and one review read the
    joined result. The notes say what was fixed, what changed for ordinary use (a Bash command that only reads is
    asked about when it names a path outside the working folders) and what stays open; SECURITY.md has a section for
    what the release closes; each changed place of the pages has its entry in docs/CORRECTIONS.md's 3.6.0.48 section
    (newest first), and a dated correction line stands under each place of released notes that the section names.
    Red on v3.6.0.47: no 3.6.0.48 section, and the old words stood."""
    def norm(s: str) -> str:
        return " ".join(s.split())
    log = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
    at, older = log.find("## [3.6.0.48]"), log.find("## [3.6.0.47]")
    sec = log[at:older] if 0 <= at < older else ""
    ctx.check("CHANGELOG.md: a 3.6.0.48 section (unreleased, or dated by its release) above 3.6.0.47", bool(sec))
    ctx.check("its lines are at most 118 characters", all(len(x) <= 118 for x in sec.splitlines()))
    for head in ("### Fixed", "### Changed", "### Docs", "### Known limits"):
        ctx.check(f"it has {head!r}", head in sec)
    ctx.check("it says how to go back, and what this version writes that 3.6.0.47 does not use",
              "Going back: `halo update --to v3.6.0.47` goes back from this version." in norm(sec)
              and "This version writes one new kind of file and one new field in a record" in norm(sec)
              and "`~/.halo/local/servers/llama-<port>.key`" in sec and "`key_file`" in sec)
    ctx.check("it gives the counts on record: the items read, the attempts to get past the fixes, the review",
              "(266 items; a check of that list found eight more)" in norm(sec)
              and "874 attempts, 64 findings, 51 of them material" in norm(sec)
              and "19 findings to fix before a release" in norm(sec)
              and "The fixes made after that review were not reviewed again" in norm(sec))
    ctx.check("it says what changes most in ordinary use, and that consent lifts that ask by Halo's own choice",
              "is asked about in `default`, `acceptEdits` and `plan` and refused in `dontAsk`" in norm(sec)
              and "a workflow run's command consent lifts the ask for the agents it names" in norm(sec)
              and "that is Halo's own choice" in norm(sec))
    ctx.check("it says that nothing is run on the tag yet, and what was not run for real at all",
              "Nothing here is yet run on this release's tag" in norm(sec)
              and "no llama-server or FreeToken binary was started with its key" in norm(sec))
    added = [x for x in log[older:].splitlines() if re.search(r"Correction \(\d{4}-\d{2}-\d{2}, in 3\.6\.0\.48\):", x)]
    ctx.check(f"twenty-eight correction lines of 3.6.0.48 stand under released notes, got {len(added)}",
              len(added) == 28)
    for line in added:
        ctx.check(f"a correction line starts its own line, at most 118 characters: {line[:50]!r}",
                  line.startswith("  Correction (") and len(line) <= 118)
    for rel, was, now in _U_CORRECTED:
        page = norm((REPO / rel).read_text(encoding="utf-8"))
        ctx.check(f"{rel}: {was[:40]!r} stands no more, and it says {now[:50]!r}", was not in page and now in page)
    security = (REPO / "SECURITY.md").read_text(encoding="utf-8")
    here = security.find("\n## 3.6.0.48: the open security items\n")
    before = security.find("\n## 3.6.0.46: the security pass\n")
    ctx.check("SECURITY.md has the section for what 3.6.0.48 closes, after 3.6.0.46's", 0 <= before < here)
    for area in ("**Reads outside the working folders.**", "**MCP servers, keys and settings.**"):
        ctx.check(f"that section has {area!r}", area in security[here:])

    corr = norm((REPO / "docs" / "CORRECTIONS.md").read_text(encoding="utf-8"))
    head = re.search(r"## Corrected in 3\.6\.0\.48 \(\d{4}-\d{2}-\d{2}\)", corr)
    below = corr.find("## Corrected in 3.6.0.47 (2026-12-30)")
    new = corr[head.start():below] if head and 0 <= head.start() < below else ""
    ctx.check("docs/CORRECTIONS.md has a 3.6.0.48 section, newest first", bool(new))
    for sub in ("### The pages", "### The released notes"):
        ctx.check(f"it has {sub!r}", sub in new)
    places = [f"`{rel}:{line}`" for rel, lines in _U_PLACES for line in lines]
    ctx.check(f"the table names its places, got {len(places)}", len(places) == 163)
    for place in places:
        ctx.check(f"{place} has its entry in the 3.6.0.48 section", f"**{place}**" in new)
    ctx.check("the thirteen added limits stand under the one place of the Security heading",
              new.count("**`docs/KNOWN-LIMITS.md:872`**") == 13)
    ctx.check("each entry ends with its date and 3.6.0.48",
              len(re.findall(r"Corrected \d{4}-\d{2}-\d{2}, in 3\.6\.0\.48\.", new)) == _U_ENTRIES)


# 3.6.0.49 (the corrections of 3.6.0.48's notes and pages, and one fix): every place of its section of the corrections
# list, as (file, lines at tag v3.6.0.48): the pages, the released notes, and the list's own earlier entries.
_V_PLACES = (
    ("SECURITY.md", ("14-19", "71-77", "254-257", "268-272", "447-448", "498-501", "505-507", "516-518", "524-527",
                     "531-533", "539-541", "551-558", "581-584", "587-589", "590-591", "604-606", "609-611",
                     "658-659")),
    ("docs/ARCHITECTURE-shell.md", ("168-170", "305-306")),
    ("docs/COMMANDS-main-io.md", ("168-173",)),
    ("docs/COMMANDS-mcp.md", ("95-97",)),
    ("docs/HANDBOOK.md", ("452-458",)),
    ("docs/KNOWN-LIMITS.md", ("8-12", "26-33", "136-140", "256-258", "798-800", "804-811", "824-827", "931",
                              "938-940", "1050-1051", "1077-1084", "1097-1099", "1129-1134", "1172-1174",
                              "1389-1390", "1416-1418", "1451-1453", "1502-1504")),
    ("docs/SLASH-COMMANDS-session.md", ("297-301",)),
    ("docs/STUDIO-workflows.md", ("270-275", "290-300")),
    ("CHANGELOG.md", ("37-38", "48-49", "75-76", "204", "211", "225-228", "242-244", "273-274", "310-311",
                      "376-378", "389-390", "400-401", "440", "479", "620-621", "624-625", "632-633", "645-646",
                      "712-713", "720", "755-756", "817-818", "830-831", "854-855", "857", "861-862", "878-879",
                      "927-928", "931-932", "1216-1217", "1352", "1406-1407", "1425-1426", "1657-1658",
                      "4113-4114", "10369", "10883", "13502-13503", "14093")),
    ("docs/CORRECTIONS.md", ("35-36", "46", "108-109", "117-118", "128-129", "233-235", "289-291", "387-388",
                             "491-492", "620", "707-708", "751-752", "995-996", "1063", "1161-1162", "1184-1185",
                             "1286-1287", "1386", "1402-1403", "1459-1460", "1580-1581", "1727-1729", "1889",
                             "1945-1947", "1970-1971", "1976", "1996-1997", "2014-2016", "2022-2023", "2061-2062",
                             "2065-2066", "2407-2408", "2435", "2509", "2584-2585", "2652-2653", "2694-2696",
                             "2952", "2986-2987", "3116-3117", "3208", "3257-3258", "4036-4037", "4048",
                             "4295-4297", "4856-4858")),
)
_V_ENTRIES = 129  # 44 for the pages, 39 for released notes, 46 for the list itself
# (file, words that stood in v3.6.0.48 ("\x00": none, the words are added), words now)
_V_CORRECTED = (
    ("SECURITY.md", "Versions before 3.6.0.48 have known security problems",
     "Versions before 3.6.0.49 have known security problems"),
    ("SECURITY.md", "is one Halo cannot place: any Read deny rule refuses it and a Read ask rule asks about it",
     "3.6.0.48 did not hold a rule for the whole Read tool (a bare `Read`, or a tool-name pattern such as `Re*`)"),
    ("SECURITY.md", "by any Read deny rule and asked about under a Read ask rule",
     "since 3.6.0.49 the same holds under a rule for the whole Read tool"),
    ("SECURITY.md", "(`tests/test_security_round8b2.py`; run in Windows PowerShell 5.1 only)",
     "its real-run test runs a stand-in hook in the first of `pwsh` and `powershell` it finds"),
    ("SECURITY.md", "and one nested deeper than three shells meets the first PowerShell deny or ask rule",
     "a fourth text that is another shell's, such as `bash -c`, is not held so"),
    ("SECURITY.md", "real git-lfs on Windows; they skip where it is not installed",
     "real git-lfs where it is installed; they skip where it is not"),
    ("SECURITY.md", "\x00",
     "is not held against them when the quote after that `#` is closed by one that stands after the command"),
    ("SECURITY.md", "\x00", "the `launch-*.json` files, engine and pool keys"),
    ("docs/KNOWN-LIMITS.md", "The last thirteen lines are 3.6.0.48's",
     "The thirteen lines before the last one are 3.6.0.48's"),
    ("docs/KNOWN-LIMITS.md", "\x00", "**A Read rule is not held against a command that lists a folder.**"),
    ("docs/KNOWN-LIMITS.md", "gh was not run and PowerShell 7 was not run",
     "one test runs a plugin's PowerShell hook, under a folder whose name holds PowerShell code, in the "
     "PowerShell it finds, `pwsh` first"),
    ("docs/KNOWN-LIMITS.md", "a Read deny rule on the outside folder still refuses it.",
     "a Read deny rule on the outside folder still refuses `grep -R` where the link is one to a file or a Windows "
     "junction"),
    ("docs/KNOWN-LIMITS.md", "stand-in browser. Not run on macOS.",
     "which passed on GitHub's Linux, macOS and Windows machines before 3.6.0.48's tag"),
    ("docs/KNOWN-LIMITS.md", "any Read deny rule refuses such an address, whatever its path",
     "and since 3.6.0.49 a rule for the whole Read tool too"),
    ("docs/KNOWN-LIMITS.md", "bracket of its run is kept, masked by shape only",
     "is masked as the rest of the text is, an address in it cut too"),
    ("docs/KNOWN-LIMITS.md", "were run in Windows PowerShell 5.1 only, not in PowerShell 7 and not on macOS",
     "were run by a test with a stand-in hook, in the first of `pwsh` and `powershell` it finds"),
    ("docs/KNOWN-LIMITS.md", "starting with `++` or `,` (`++$a#'`) gets the mode's answer.",
     "the quote after that `#` is closed by one that stands after the command, none left open after it"),
    ("docs/KNOWN-LIMITS.md", "(`rc3645`, `rc3646`, `rc3647`);", "(`rc3645`, `rc3646`, `rc3647`, `rc3648`);"),
    ("docs/KNOWN-LIMITS.md", "the line documented since 3.6.0.48 has no run counted here",
     "the line documented since 3.6.0.48, typed in such a scratch home, installed 3.6.0.48 on its tag"),
    ("docs/KNOWN-LIMITS.md", "What this version closes or changes", "What that version closes or changes"),
    ("docs/KNOWN-LIMITS.md", "\x00", "- of 3.6.0.49's changes: its one fix."),
    ("docs/KNOWN-LIMITS.md", "**A Read rule is held against the files of the commands Halo knows",
     "**A Read rule that names a path is held against the files of the commands Halo knows"),
    ("docs/KNOWN-LIMITS.md", "on Linux on the ten releases above", "on Linux on the eleven releases above"),
    ("docs/ARCHITECTURE-shell.md", "unless a Read deny rule of yours named that path",
     "named the path of one of the commands Halo read as file readers"),
    ("docs/ARCHITECTURE-shell.md", "that only reads on paths in the working folders (the table is on",
     "but `plan` only where each of its parts is a read-only command as it is written"),
    ("docs/COMMANDS-main-io.md", "is refused by any Read deny rule, asked about under a Read ask rule",
     "or, since 3.6.0.49, by a deny rule for the whole Read tool"),
    ("docs/COMMANDS-mcp.md", "a hex or base64 run counts only when no letter, digit or `_` stands right before or "
     "after it",
     "a base64 run (with up to two `=` at its end), or a part of one"),
    ("docs/HANDBOOK.md", "\x00",
     "(not one wrapped in another command, fed by `xargs` or led by a variable setting such as `FOO=1`, which "
     "plan refuses wherever it reads)"),
    ("docs/SLASH-COMMANDS-session.md", "\x00",
     "(not one wrapped in another command, fed by `xargs` or led by a variable setting such as `FOO=1`, which "
     "plan refuses wherever it reads)"),
    ("docs/STUDIO-workflows.md", "a Read rule for a path Halo can read in it). Nor is",
     "a Read rule for the path a reader such as `cat` or `grep` names, not for one that `ls`, `find`, `du` or "
     "`git` names"),
    ("docs/STUDIO-workflows.md", "a command reaching a path a Read or Edit rule denies",
     "a command Halo reads, in the command's own text, as a reader or writer of a path a Read or Edit rule denies"),
)


@test
def test_the_corrections_of_3_6_0_49_have_their_notes_and_their_entries(ctx: Ctx):
    """3.6.0.49: a reading of 3.6.0.48's notes and pages on that version's tag found sentences that said more, or
    less, than the code or the record. One of them named a fault of the code (a bare Read rule was not held against a
    `file:` address Halo cannot place), which this version fixes; the others are corrected as words. The notes say the
    fix, what the corrections say and the limit the limits page did not name (a Read rule and a command that lists a
    folder); SECURITY.md has a section for the fix; each corrected place has its entry in docs/CORRECTIONS.md's
    3.6.0.49 section (newest first): the pages, the released notes (a dated correction line under each) and the
    list's own places (a dated line under each entry, a dated paragraph under the 3.6.0.48 section's lead). Red on
    v3.6.0.48: no 3.6.0.49 section, and the old words stood."""
    def norm(s: str) -> str:
        return " ".join(s.split())
    log = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
    at, older = log.find("## [3.6.0.49]"), log.find("## [3.6.0.48]")
    sec = log[at:older] if 0 <= at < older else ""
    ctx.check("CHANGELOG.md: a 3.6.0.49 section (unreleased, or dated by its release) above 3.6.0.48", bool(sec))
    ctx.check("its lines are at most 118 characters", all(len(x) <= 118 for x in sec.splitlines()))
    for head in ("### Fixed", "### Docs", "### Known limits"):
        ctx.check(f"it has {head!r}", head in sec)
    ctx.check("it says how to go back, and that it writes nothing new",
              "Going back: `halo update --to v3.6.0.48` goes back from this version." in norm(sec)
              and "This version writes no new file or record kind." in norm(sec))
    ctx.check("it names the fix, its test, and that nothing else in the code changes",
              "meets a bare `Read` rule too" in norm(sec) and "`tests/test_security_round7_paths.py`" in sec
              and "fails on 3.6.0.48's code" in norm(sec) and "Nothing else in Halo's code changes." in norm(sec))
    ctx.check("it says that nothing is run on the tag yet, and what was not checked",
              "nothing here is yet run on this release's tag" in norm(sec)
              and "No browser was started for it" in norm(sec))
    ctx.check("it gives the limit the limits page did not name, as not new in Halo",
              "**A Read rule is not held against a command that lists a folder** (new on the limits page, not new "
              "in Halo)" in norm(sec))
    added = [x for x in log[older:].splitlines() if re.search(r"Correction \(\d{4}-\d{2}-\d{2}, in 3\.6\.0\.49\):", x)]
    ctx.check(f"thirty-nine correction lines of 3.6.0.49 stand under released notes, got {len(added)}",
              len(added) == 39)
    for line in added:
        ctx.check(f"a correction line starts its own line, at most 118 characters: {line[:50]!r}",
                  line.startswith("  Correction (") and len(line) <= 118)
    for rel, was, now in _V_CORRECTED:
        page = norm((REPO / rel).read_text(encoding="utf-8"))
        ctx.check(f"{rel}: {was[:40]!r} stands no more, and it says {now[:50]!r}", was not in page and now in page)
    security = (REPO / "SECURITY.md").read_text(encoding="utf-8")
    here = security.find("\n## 3.6.0.49: a bare Read rule and an address Halo cannot place\n")
    before = security.find("\n## 3.6.0.48: the open security items\n")
    ctx.check("SECURITY.md has the section for what 3.6.0.49 fixes, after 3.6.0.48's", 0 <= before < here)
    ctx.check("that section names the test of the fix", "`tests/test_security_round7_paths.py`" in security[here:])

    whole = (REPO / "docs" / "CORRECTIONS.md").read_text(encoding="utf-8")
    corr = norm(whole)
    head = re.search(r"## Corrected in 3\.6\.0\.49 \(\d{4}-\d{2}-\d{2}\)", corr)
    below = corr.find("## Corrected in 3.6.0.48 (2026-12-31)")
    new = corr[head.start():below] if head and 0 <= head.start() < below else ""
    ctx.check("docs/CORRECTIONS.md has a 3.6.0.49 section, newest first", bool(new))
    for sub in ("### The pages", "### The released notes", "### This list itself"):
        ctx.check(f"it has {sub!r}", sub in new)
    places = [f"`{rel}:{line}`" for rel, lines in _V_PLACES for line in lines]
    ctx.check(f"the table names its places, got {len(places)}", len(places) == _V_ENTRIES)
    for place in places:
        ctx.check(f"{place} has its entry in the 3.6.0.49 section", f"**{place}**" in new)
    ctx.check("each entry ends with its date and 3.6.0.49",
              len(re.findall(r"Corrected \d{4}-\d{2}-\d{2}, in 3\.6\.0\.49\.", new)) == _V_ENTRIES)
    # the list's own places: the words of an earlier section stay, and a dated line (under an entry) or a dated
    # paragraph (under the 3.6.0.48 section's lead) stands below them
    again = re.findall(r"^(  - )?Corrected again \d{4}-\d{2}-\d{2}, in 3\.6\.0\.49: ",
                       whole[whole.find("## Corrected in 3.6.0.48 (2026-12-31)"):], flags=re.M)
    ctx.check(f"forty-six dated lines of 3.6.0.49 stand in earlier sections of the list, got {len(again)}",
              len(again) == 46)
    ctx.check("two of them are paragraphs under the 3.6.0.48 section's lead", again.count("") == 2)


# 3.6.0.50 (one sentence of the shipped bug-fix workflow): the places of its section of the corrections list, as of
# tag v3.6.0.49.
_W_PLACES = ("docs/KNOWN-LIMITS.md:8-13", "docs/KNOWN-LIMITS.md:146-148", "docs/STUDIO-workflows.md:380",
             "docs/STUDIO-workflows.md:388")
_W_NEW = "the reproduction passes and no test that covers the change fails"
_W_OLD = "the reproduction passes and the tests that cover the change pass"


@test
def test_the_bug_fix_check_of_3_6_0_50_has_its_note_and_its_entries(ctx: Ctx):
    """3.6.0.50 changes one sentence of the bug-fix workflow that ships with Halo: its last check. The notes give the
    old words and the new, say what a copy keeps, how to go back and what was run for real; the row of the workflow
    on the Studio page gives both checks; the limits page's list of what is not run for real has its item and its
    paragraph on how it counts real runs names the checks on 3.6.0.49's tag, which it counts nowhere; each of
    the four places has its entry in docs/CORRECTIONS.md's 3.6.0.50 section (newest first). Red on v3.6.0.49: no
    3.6.0.50 section, and the row said "whether they pass"."""
    def norm(s: str) -> str:
        return " ".join(s.split())
    log = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
    at, older = log.find("## [3.6.0.50]"), log.find("## [3.6.0.49]")
    sec = log[at:older] if 0 <= at < older else ""
    ctx.check("CHANGELOG.md: a 3.6.0.50 section (unreleased, or dated by its release) above 3.6.0.49", bool(sec))
    ctx.check("its lines are at most 118 characters", all(len(x) <= 118 for x in sec.splitlines()))
    for head in ("### Changed", "### Docs", "### Known limits"):
        ctx.check(f"it has {head!r}", head in sec)
    ctx.check("it gives the check as it was and as it is", f'"{_W_OLD}"' in norm(sec) and f'"{_W_NEW}"' in norm(sec))
    ctx.check("it says how to go back, and that it writes nothing new",
              "Going back: `halo update --to v3.6.0.49` goes back from this version" in norm(sec)
              and "This version writes no new file or record kind." in norm(sec))
    ctx.check("it says what a copy keeps", "**A copy you made keeps its old line.**" in norm(sec))
    ctx.check("it says what was run for real and what was not",
              "from a terminal only" in norm(sec) and "It was not run from Studio and not on this release's tag."
              in norm(sec) and "Nothing else in Halo's code changes." in norm(sec))
    ctx.check("it names the test of the shipped words", "`tests/test_crew_formats.py`" in sec)
    ctx.check("no released note is rewritten for it: no correction line of 3.6.0.50",
              not re.search(r"Correction \(\d{4}-\d{2}-\d{2}, in 3\.6\.0\.50\):", log))

    page = norm((REPO / "docs" / "STUDIO-workflows.md").read_text(encoding="utf-8"))
    ctx.check("the row of bug-fix gives the check as it is and as it was",
              f"is asked once whether {_W_NEW} (since 3.6.0.50; before it, whether {_W_OLD}) | 9 |" in page)
    ctx.check("the page says what a copy of bug-fix keeps",
              "and a copy of `bug-fix` made before 3.6.0.50 keeps its old last check." in page)
    limits = norm((REPO / "docs" / "KNOWN-LIMITS.md").read_text(encoding="utf-8"))
    ctx.check("the limits page's list has the item for 3.6.0.50's change, after 3.6.0.49's",
              0 <= limits.find("- of 3.6.0.49's changes: its one fix.") < limits.find("- of 3.6.0.50's changes: the new"))
    ctx.check("the limits page says that it counts the checks on 3.6.0.49's tag nowhere",
              "The checks made on 3.6.0.49's tag (2027-01-01, `rc3649`:" in limits
              and "are counted in no sentence of this page: its counts of real runs made on a release's tag, the "
                  "installer's among them, stop at 3.6.0.48's tag or before." in limits)

    corr = norm((REPO / "docs" / "CORRECTIONS.md").read_text(encoding="utf-8"))
    head = re.search(r"## Corrected in 3\.6\.0\.50 \(\d{4}-\d{2}-\d{2}\)", corr)
    below = re.search(r"## Corrected in 3\.6\.0\.49 \(\d{4}-\d{2}-\d{2}\)", corr)
    new = corr[head.start():below.start()] if head and below and head.start() < below.start() else ""
    ctx.check("docs/CORRECTIONS.md has a 3.6.0.50 section, newest first", bool(new))
    for place in _W_PLACES:
        ctx.check(f"`{place}` has its entry in the 3.6.0.50 section", f"**`{place}`**" in new)
    ctx.check("each entry ends with its date and 3.6.0.50",
              len(re.findall(r"Corrected \d{4}-\d{2}-\d{2}, in 3\.6\.0\.50\.", new)) == len(_W_PLACES))
    ctx.check("the section has no part for released notes or for the list itself",
              "### The pages" in new and "### The released notes" not in new and "### This list itself" not in new)


# 3.6.0.51 (the HorizonKV engine, the sign-in with ChatGPT, dictation, and how the file tools read a path in Git
# Bash's spelling on Windows): the places of its section of the corrections list, as of tag v3.6.0.50.
_P51_PLACES = ("docs/ARCHITECTURE-modules-two.md:257", "docs/ARCHITECTURE-modules.md:309",
               "docs/ARCHITECTURE-modules.md:316-317", "docs/ARCHITECTURE-permissions.md:30",
               "docs/COMMANDS-local-servers.md:45", "docs/COMMANDS-local-servers.md:55", "docs/COMMANDS-main.md:54",
               "docs/DEVELOPMENT.md:503", "docs/DEVELOPMENT.md:530", "docs/KNOWN-LIMITS.md:13-16",
               "docs/KNOWN-LIMITS.md:152-159", "docs/KNOWN-LIMITS.md:1071", "docs/MODELS-engines.md:3",
               "docs/MODELS-engines.md:11-12", "docs/MODELS-engines.md:18-19", "docs/MODELS-engines.md:34",
               "docs/MODELS-engines.md:45-46", "docs/MODELS-engines.md:53", "docs/MODELS-engines.md:72",
               "docs/MODELS-engines.md:88", "docs/MODELS-engines.md:112-113", "docs/MODELS-openai-codex.md:3",
               "docs/MODELS-openai-codex.md:79-80", "docs/MODELS.md:39", "docs/MODELS.md:41", "docs/README.md:56",
               "docs/README.md:62", "docs/README.md:156", "docs/STUDIO-local-voice.md:3",
               "docs/STUDIO-local-voice.md:14", "docs/STUDIO-local-voice.md:75", "docs/STUDIO-setup.md:242",
               "docs/STUDIO.md:76", "docs/VOICE.md:11", "docs/VOICE.md:282-283")


@test
def test_the_additions_of_3_6_0_51_have_their_notes_and_their_entries(ctx: Ctx):
    """3.6.0.51 adds the HorizonKV engine, the sign-in with ChatGPT and dictation, and fixes how the file tools read a
    path in Git Bash's spelling on Windows. The notes say what each is, how to go back and how little of it was run
    for real; the pages say what a reading of the change before the tag set right; the limits page has its item and
    its section on a ChatGPT plan; the quote of the `no route` line is the program's line; and every released
    sentence of the pages that changed has its entry in docs/CORRECTIONS.md's 3.6.0.51 section (newest first). Red on
    v3.6.0.50: no 3.6.0.51 section, and the quote lacked `cp:work`."""
    def norm(s: str) -> str:
        return " ".join(s.split())

    def page(name: str) -> str:
        return norm((REPO / "docs" / name).read_text(encoding="utf-8"))
    log = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
    at, older = log.find("## [3.6.0.51]"), log.find("## [3.6.0.50]")
    sec = log[at:older] if 0 <= at < older else ""
    ctx.check("CHANGELOG.md: a 3.6.0.51 section (unreleased, or dated by its release) above 3.6.0.50", bool(sec))
    ctx.check("its lines are at most 118 characters", all(len(x) <= 118 for x in sec.splitlines()))
    for head in ("### Added", "### Changed", "### Fixed", "### Docs", "### Known limits"):
        ctx.check(f"it has {head!r}", head in sec)
    flat = norm(sec)
    for lead in ("**HorizonKV is an engine `halo local serve` can start.**",
                 "**A cache folder of the server's own (`--kv-dir DIR`).**",
                 "**Sign in with ChatGPT: OpenAI's models on your ChatGPT plan.**",
                 "**A plan's model serves this Halo's own sessions only.**",
                 "**Dictation into Studio's Prompt box.**",
                 "**On Windows the file tools read a path in Git Bash's spelling as its drive.**"):
        ctx.check(f"it has the item {lead!r}", lead in flat)
    ctx.check("it says how to go back, and what the older version does not know",
              "Going back: `halo update --to v3.6.0.50` goes back from this version." in flat
              and "`HALO_SECRET_CHATGPT_REFRESH` line (it stays, unused" in flat
              and "It brings the Windows fault back." in flat)
    ctx.check("it says how little was run for real",
              "HorizonKV runs on Apple Silicon only and was never started; no request was made to OpenAI's sign-in "
              "host or its API; dictation was run twice with a real speech model and Chrome's fake microphone;" in flat
              and "Nothing here is yet run on this release's tag." in flat
              and "The sign-in with ChatGPT was never made against OpenAI." in flat
              and "Dictation was never run with a real microphone" in flat
              and "in one of them one of the two sentences came with a word wrong" in flat)
    ctx.check("it says that a sign-out ends the sign-in in every running Halo, and that background use has no switch",
              "ends it in every Halo running on this home" in flat
              and "Background use of a plan has no switch." in flat)
    ctx.check("it says what the reading before the tag found, and that its changes were not read again",
              "a seventh checked the nine findings they called material" in flat
              and "What was changed then was not read again by those readers." in flat
              and "a model of another maker was given eight files of the new code" in flat
              and "Those four changes were read by no one else." in flat)
    ctx.check("it names the tests of the Windows fix", "`tests/test_win_gitbash_file_paths.py`" in sec
              and "`tests/test_pack_concord.py`" in sec)
    ctx.check("no released note is rewritten for it: no correction line of 3.6.0.51",
              not re.search(r"Correction \(\d{4}-\d{2}-\d{2}, in 3\.6\.0\.51\):", log))

    ctx.check("the shell page says that an armed pack's policy is asked about the same reading",
              "An armed pack's policy is asked about the same reading, before the rules"
              in page("ARCHITECTURE-shell.md"))
    ctx.check("the sign-in page says that a sign-out ends it in every running Halo",
              "A sign-out ends the sign-in in every Halo running on this home" in page("MODELS-openai-codex.md"))
    setup = page("STUDIO-setup.md")
    ctx.check("the setup page says what the card's link is for",
              "a link to the same page, for when no tab opened." in setup
              and "for a Studio on another machine" not in setup)
    ctx.check("the voice page says that a recording ends when the button goes away, and what was not tried",
              "When the button goes away while it records" in page("STUDIO-local-voice.md")
              and "no real one was tried" in page("STUDIO-local-voice.md"))
    ctx.check("the engines page says that the folders' clean-up goes by the rows",
              "That clean-up goes by the rows, not by the processes" in page("MODELS-engines.md"))
    limits = page("KNOWN-LIMITS.md")
    ctx.check("the limits page's list has the item for 3.6.0.51's changes, after 3.6.0.50's",
              0 <= limits.find("- of 3.6.0.50's changes: the new")
              < limits.find("- of 3.6.0.51's changes: the HorizonKV engine"))
    ctx.check("the limits page has its section on a ChatGPT plan, before Security",
              0 <= limits.find("## OpenAI's models on a ChatGPT plan") < limits.find("## Security")
              and "**Nothing was run against OpenAI.**" in limits and "**Background use has no switch.**" in limits)
    ctx.check("the limits page says that it counts the checks on 3.6.0.50's tag nowhere",
              "The same holds for the checks made on 3.6.0.50's tag (2027-01-01, `rc3650`)." in limits)
    from halo_harness.model import InvalidModelError, parse_model_ref
    try:
        parse_model_ref("not-a-real-model-ref")
        said = ""
    except InvalidModelError as e:
        said = str(e)[:str(e).find(")") + 1]
    ctx.check(f"the program's `no route` line names chatgpt: and cp:work, got {said!r}",
              said.startswith("no route: 'not-a-real-model-ref' (accepted forms are") and " chatgpt:, " in said
              and " cp:work, " in said)
    ctx.check("docs/COMMANDS-main.md quotes that line as the program prints it",
              bool(said) and f"halo: invalid --model: {said}"
              in (REPO / "docs" / "COMMANDS-main.md").read_text(encoding="utf-8"))

    corr = norm((REPO / "docs" / "CORRECTIONS.md").read_text(encoding="utf-8"))
    head = re.search(r"## Corrected in 3\.6\.0\.51 \(\d{4}-\d{2}-\d{2}\)", corr)
    below = re.search(r"## Corrected in 3\.6\.0\.50 \(\d{4}-\d{2}-\d{2}\)", corr)
    new = corr[head.start():below.start()] if head and below and head.start() < below.start() else ""
    ctx.check("docs/CORRECTIONS.md has a 3.6.0.51 section, newest first", bool(new))
    ctx.check("its lead says how many entries it has", "The section has thirty-five entries, all for the pages" in new
              and len(_P51_PLACES) == 35)
    for place in _P51_PLACES:
        ctx.check(f"`{place}` has its entry in the 3.6.0.51 section", f"**`{place}`**" in new)
    ctx.check("each entry ends with its date and 3.6.0.51",
              len(re.findall(r"Corrected \d{4}-\d{2}-\d{2}, in 3\.6\.0\.51\.", new)) == len(_P51_PLACES))
    ctx.check("the section has no part for released notes or for the list itself",
              "### The pages" in new and "### The released notes" not in new and "### This list itself" not in new)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
