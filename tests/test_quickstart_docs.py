"""tests.test_quickstart_docs -- H12 brief Part D: README's new "Quick start
(Kali / Linux)" first section, INSTALL.md pointing to `init`, the CHANGELOG
entry, and the version bump. Pure text/metadata checks -- no subprocess, no
network.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.doc_parts import doc_text  # 3.1.1.0 R3: COMMANDS.md is split into parts
from tests.helpers.runner import Ctx, new_registry, print_results, run_all

REPO_DIR = Path(__file__).resolve().parent.parent
test, TESTS = new_registry()

_SECTION_RE = re.compile(r"^##\s+(.+)$", re.MULTILINE)


@test
def test_readme_first_section_is_quick_start(ctx: Ctx):
    """3.4.0.0 E supersedes the 2.0.10 'install first' shape: the hero, the
    tagline, the short description and the opening sentence lead (the owner's
    approved wording, word for word), then the five pillars, then Install."""
    text = (REPO_DIR / "README.md").read_text(encoding="utf-8")
    sections = _SECTION_RE.findall(text)
    ctx.check(f"README has at least one ## section, got {sections[:3]}", sections)
    ctx.check(f"the FIRST ## section is See, got {sections[0]!r}", sections[0].strip() == "See")
    head = text.split("\n## ", 1)[0]
    for words in ("Multi-agent. Multi-workflow. Fully visible.",
                  "The multi-agent, multi-workflow harness you can watch: every model's thinking, hand-offs and cost, "
                  "live, and yours to steer.",
                  "See, shape and steer multi-model agent work, on any model, including your own."):
        ctx.check(f"the approved wording leads the page: {words!r}", words in head)
    ctx.check("the tagline, then the description, then the opening sentence",
              head.index("Fully visible.") < head.index("harness you can watch") < head.index("See, shape and steer"))
    ctx.check("the hero image is above every ## section",  # 3.1.6.0 R4: the wordmark over Studio's Session
              text.index("docs/media/hero.png") < text.index("\n## "))
    ctx.check("the banner block is above every ## section",  # 2.0.11: the block art
              text.index("██╗  ██╗") < text.index("\n## "))


@test
def test_readme_quick_start_mentions_init_and_windows(ctx: Ctx):
    text = (REPO_DIR / "README.md").read_text(encoding="utf-8")
    quick_start = text.split("## Install", 1)[1].split("\n## ", 1)[0]
    ctx.check("mentions `halo init`", "halo init" in quick_start)
    ctx.check("mentions an install command (uv tool install or pipx)",
              "uv tool install" in quick_start or "pipx install" in quick_start)
    ctx.check("covers Windows too, in the same leading section", "Windows" in quick_start)
    ctx.check("the Windows recipe names install-halo.ps1", "install-halo.ps1" in quick_start)


@test
def test_install_md_points_to_init_near_the_top(ctx: Ctx):
    text = (REPO_DIR / "docs" / "harness" / "INSTALL.md").read_text(encoding="utf-8")
    head = text.split("## Kali / Linux", 1)[0]
    ctx.check("INSTALL.md mentions `halo init` before the first real OS section",
              "halo init" in head)


@test
def test_rest_of_readme_unchanged_below_quick_start(ctx: Ctx):
    """Superseded shape (was: 'every pre-existing section still present,
    pushed down by Quick start') -- 2.0.5 round 2d rewrote the README
    around the gallery; 2.0.10 round 6 moved the install block and the
    stories above it. This pins the current section set and its order so
    the restructure itself is protected."""
    text = (REPO_DIR / "README.md").read_text(encoding="utf-8")
    # 3.4.0.0 E: the five pillars (one verb each), the two notes, Install, the packs, the links.
    headings = ("## See", "## Shape", "## Mix", "## Local", "## Start", "## Honest about what it knows",
                "## Claude Code compatible", "## Install", "## Everything else is a pack", "## Links")
    found = re.findall(r"^## .+$", text, flags=re.M)
    ctx.check(f"the ## sections are the brief's, in its order, got {found}", tuple(found) == headings)
    for pillar in headings[:5]:
        body = text.split(f"\n{pillar}\n", 1)[-1].split("\n## ", 1)[0]
        shots = re.findall(r'src="(docs/media/[^"]+)"', body)
        ctx.check(f"{pillar}: one Studio picture and a How line, got {shots}",
                  len(shots) == 1 and Path(shots[0]).name.startswith("studio-") and "**How:**" in body)
    ctx.check("no ### parts: no feature list longer than the pillars", not re.findall(r"^### ", text, flags=re.M))
    packs = text.split("\n## Everything else is a pack\n", 1)[-1].split("\n## ", 1)[0]
    shipped = sorted(p.name for p in (REPO_DIR / "halo_harness" / "templates" / "packs").iterdir()
                     if (p / "pack.yaml").is_file())
    ctx.check(f"the packs table has one row per shipped pack {shipped}", all(f"| `{s}` |" in packs for s in shipped))
    ctx.check("writing one: halo pack new, docs/PACKS.md and the template repo",
              "halo pack new" in packs and "docs/PACKS.md" in packs and "halo-pack-template" in packs)
    images = re.findall(r'src="(docs/media/[^"]+)"', text)
    ctx.check(f"3.4.0.0 E: the hero, then See, Shape, Mix, Local and Start's pictures, got {images}",
              images == ["docs/media/hero.png", "docs/media/studio-session.gif", "docs/media/studio-map.png",  # 3.6.0.0 R5: Cast's two went
                         "docs/media/studio-agents-tab.png", "docs/media/studio-local.png", "docs/media/studio-setup.png"])
    for gone in ("studio-run-", "studio-fleet", "studio-roles", "halo team ", "Runs view", "studio-modes"):
        ctx.check(f"3.4.0.0 E: nothing 3.4.0.0 took out of the core is pictured ({gone!r})", gone not in text)
    # the sections the owner took off the page (the features stay in the product)
    for gone in ("The dock that cannot hide", "Code review with a judge", "Remote control from Signal",
                 "One paste instead of screenshots", "Your subscription, your call", "The levels"):
        ctx.check(f"{gone!r} is off the front page", gone not in text)
    for word in ("Signal", "bugreport", "/review", "cc:", "cx:", "subscription"):
        ctx.check(f"the front page no longer mentions {word!r}", word not in text)


@test
def test_version_bumped_to_0_4_1_and_changelog_has_an_entry(ctx: Ctx):
    """H12's own pinning -- kept exact (checked against the CHANGELOG's own
    still-present [0.4.1] entry, not the CURRENT version) now that H13 has
    bumped past it; see `test_version_bumped_to_0_5_0_and_changelog_has_an_
    entry` below for H13's own version-bump pin."""
    changelog = (REPO_DIR / "CHANGELOG.md").read_text(encoding="utf-8")
    ctx.check("CHANGELOG.md still has a [0.4.1] entry", "[0.4.1]" in changelog)
    # 2.0.0 rename: CHANGELOG history keeps the name it was WRITTEN under
    # (brief: "history in CHANGELOG keeps old names for old releases") --
    # the [0.4.1] entry predates the rename, so it still says the old
    # command name verbatim; only entries at/after [2.0.0] say `halo`.
    ctx.check("the [0.4.1] entry mentions rolo-claude init",
              "rolo-claude init" in changelog.split("[0.4.1]", 1)[1].split("[0.4.0]", 1)[0])


@test
def test_version_bumped_to_0_5_0_and_changelog_has_an_entry(ctx: Ctx):
    """H13's own pinning -- kept exact (checked against the CHANGELOG's own
    still-present [0.5.0] entry, not the CURRENT version) now that H14 has
    bumped past it; see `test_version_bumped_to_0_6_0_and_changelog_has_an_
    entry` below for H14's own version-bump pin."""
    changelog = (REPO_DIR / "CHANGELOG.md").read_text(encoding="utf-8")
    ctx.check("CHANGELOG.md still has a [0.5.0] entry", "[0.5.0]" in changelog)
    entry = changelog.split("[0.5.0]", 1)[1].split("\n## [", 1)[0]
    for phrase in ("lazy", "inline", "/resume"):
        ctx.check(f"the [0.5.0] entry mentions {phrase!r}", phrase in entry.lower())


@test
def test_version_bumped_to_0_6_0_and_changelog_has_an_entry(ctx: Ctx):
    """H14's own pinning -- kept exact (checked against the CHANGELOG's own
    still-present [0.6.0] entry, not the CURRENT version) now that V2a has
    bumped past it; see `test_version_bumped_to_0_7_0_and_changelog_has_an_
    entry` below for V2a's own version-bump pin."""
    changelog = (REPO_DIR / "CHANGELOG.md").read_text(encoding="utf-8")
    ctx.check("CHANGELOG.md still has a [0.6.0] entry", "[0.6.0]" in changelog)
    entry = changelog.split("[0.6.0]", 1)[1].split("\n## [", 1)[0]
    for phrase in ("databricks", "work", "team.json"):
        ctx.check(f"the [0.6.0] entry mentions {phrase!r}", phrase in entry.lower())


@test
def test_version_bumped_to_0_7_0_and_changelog_has_an_entry(ctx: Ctx):
    """H14's own pinning shape, kept exact (checked against the CHANGELOG's
    own still-present [0.7.0] entry, not the CURRENT version) now that V2b/
    V2c has bumped past it; see `test_version_bumped_to_0_8_0_and_changelog_
    has_an_entry` below for THIS milestone's own version-bump pin."""
    changelog = (REPO_DIR / "CHANGELOG.md").read_text(encoding="utf-8")
    ctx.check("CHANGELOG.md still has a [0.7.0] entry", "[0.7.0]" in changelog)
    entry = changelog.split("[0.7.0]", 1)[1].split("\n## [", 1)[0]
    for phrase in ("v2a", "reasoning replay", "route split"):
        ctx.check(f"the [0.7.0] entry mentions {phrase!r}", phrase in entry.lower())


@test
def test_version_bumped_to_0_8_0_and_changelog_has_an_entry(ctx: Ctx):
    """V2 brief (docs/harness/V2-brief.md) V2b+V2c's own pinning shape, kept
    exact (checked against the CHANGELOG's own still-present [0.8.0] entry,
    not the CURRENT version) now that the 1.0.0 docs pass has bumped past
    it; see `test_version_bumped_to_1_0_0_and_changelog_has_an_entry` below
    for THIS release's own version-bump pin."""
    changelog = (REPO_DIR / "CHANGELOG.md").read_text(encoding="utf-8")
    ctx.check("CHANGELOG.md still has a [0.8.0] entry", "[0.8.0]" in changelog)
    entry = changelog.split("[0.8.0]", 1)[1].split("\n## [", 1)[0]
    for phrase in ("work-matrix", "roles", "researcher"):
        ctx.check(f"the [0.8.0] entry mentions {phrase!r}", phrase in entry.lower())


@test
def test_version_bumped_to_1_0_0_and_changelog_has_an_entry(ctx: Ctx):
    """rolo-claude 1.0.0 (the name this release actually shipped under --
    see the [2.0.0] CHANGELOG entry for the rename itself): the stable
    general harness release -- a docs pass
    summarising the 0.7.0/0.8.0 Databricks-correctness-and-tooling line,
    NOT a rename and NOT a new console-script alias (a separate
    `databricks-claude` repository was spun off instead; see the
    CHANGELOG's own [1.0.0] entry for why the version jumped straight past
    `2.0.0`). H14's own pinning shape, kept exact (checked against the
    CHANGELOG's own still-present [1.0.0] entry, not the CURRENT version)
    now that the 1.0.1 hotfix has bumped past it; see
    `test_version_bumped_to_1_0_1_and_changelog_has_an_entry` below for
    THIS release's own version-bump pin."""
    changelog = (REPO_DIR / "CHANGELOG.md").read_text(encoding="utf-8")
    ctx.check("CHANGELOG.md has a [1.0.0] entry", "[1.0.0]" in changelog)
    entry = changelog.split("[1.0.0]", 1)[1].split("\n## [", 1)[0]
    for phrase in ("stable", "databricks-claude", "roles"):
        ctx.check(f"the [1.0.0] entry mentions {phrase!r}", phrase in entry.lower())


@test
def test_version_bumped_to_1_0_1_and_changelog_has_an_entry(ctx: Ctx):
    """rolo-claude 1.0.1 (the name this release actually shipped under):
    the hotfix release from the owner's first real 1.0.0 run on the Kali
    work VM (DNS down, then a live `/model` screenshot from it once
    fixed) -- thirteen fixes, no behavior changes beyond them; see the
    CHANGELOG's own [1.0.1] entry for the full list. H14c's own pinning
    shape, kept exact (checked against the CHANGELOG's own still-present
    [1.0.1] entry, not the CURRENT version) now that the 2.0.0 rename has
    bumped past it; see `test_version_bumped_to_2_0_0_and_changelog_has_
    an_entry` below for THIS release's own version-bump pin."""
    changelog = (REPO_DIR / "CHANGELOG.md").read_text(encoding="utf-8")
    ctx.check("CHANGELOG.md has a [1.0.1] entry", "[1.0.1]" in changelog)
    entry = changelog.split("[1.0.1]", 1)[1].split("\n## [", 1)[0]
    for phrase in ("fail fast", "provider", "x509_strict"):
        ctx.check(f"the [1.0.1] entry mentions {phrase!r}", phrase in entry.lower())


@test
def test_version_bumped_to_2_0_0_and_changelog_has_an_entry(ctx: Ctx):
    """Halo Harness 2.0.0: the rename release -- rolo-claude 1.0.1
    continues unchanged as its own repository; this one is where every
    later feature lands. H14c's own pinning shape, kept exact (checked
    against the CHANGELOG's own still-present [2.0.0] entry, not the
    CURRENT version) now that the 2.0.1 "run from any directory" release
    has bumped past it; see `test_version_bumped_to_2_0_1_and_changelog_
    has_an_entry` below for THIS release's own version-bump pin (the
    single `__version__ == ...` exact-match check lives in the
    newest-added test only, per this file's own established convention)."""
    changelog = (REPO_DIR / "CHANGELOG.md").read_text(encoding="utf-8")
    ctx.check("CHANGELOG.md has a [2.0.0] entry", "[2.0.0]" in changelog)
    entry = changelog.split("[2.0.0]", 1)[1].split("\n## [", 1)[0]
    for phrase in ("halo", "migration", "rename", "intro"):
        ctx.check(f"the [2.0.0] entry mentions {phrase!r}", phrase in entry.lower())


@test
def test_version_bumped_to_2_0_1_and_changelog_has_an_entry(ctx: Ctx):
    """Halo Harness 2.0.1: the "run from any directory" release -- makes
    the install unmistakable and proves (by test) that no behavior
    depends on `halo` being started from inside the checkout. H14c's own
    pinning shape, kept exact (checked against the CHANGELOG's own
    still-present [2.0.1] entry, not the CURRENT version) now that 2.0.2
    has bumped past it; see `test_version_bumped_to_2_0_2_and_changelog_
    has_an_entry` below for THIS release's own version-bump pin."""
    changelog = (REPO_DIR / "CHANGELOG.md").read_text(encoding="utf-8")
    ctx.check("CHANGELOG.md has a [2.0.1] entry", "[2.0.1]" in changelog)
    # Anchor on the section HEADER: a later section may mention "[2.0.1]" in
    # passing (the 2.0.5 deprecation note does), and the bare text split
    # then sliced the wrong section (CI after round 3).
    entry = changelog.split("\n## [2.0.1]", 1)[1].split("\n## [", 1)[0]
    for phrase in ("install.md", "pythonpath fallback", "scratch", "unique sentence"):
        ctx.check(f"the [2.0.1] entry mentions {phrase!r}", phrase in entry.lower())


@test
def test_version_bumped_to_2_0_2_and_changelog_has_an_entry(ctx: Ctx):
    """Halo Harness 2.0.2 (W7 round 1): terminal tab title re-assertion
    and roles v2 (per-role effort, custom role names, tab/shell
    completion, role templates). H14c's own pinning shape, kept exact
    (checked against the CHANGELOG's own still-present [2.0.2] entry, not
    the CURRENT version) now that 2.0.3 has bumped past it; see
    `test_version_bumped_to_2_0_3_and_changelog_has_an_entry` below for
    THIS release's own version-bump pin."""
    changelog = (REPO_DIR / "CHANGELOG.md").read_text(encoding="utf-8")
    ctx.check("CHANGELOG.md has a [2.0.2] entry", "[2.0.2]" in changelog)
    entry = changelog.split("\n## [2.0.2]", 1)[1].split("\n## [", 1)[0]
    for phrase in ("terminal", "role"):
        ctx.check(f"the [2.0.2] entry mentions {phrase!r}", phrase in entry.lower())


@test
def test_version_bumped_to_2_0_3_and_changelog_has_an_entry(ctx: Ctx):
    """Halo Harness 2.0.3 round 2 (`plans/2.0.3-ollama-round2-brief.md`):
    the `ol:` provider on Ollama's native `/api/chat` API. H14c's own
    pinning shape, kept exact (checked against the CHANGELOG's own
    still-present [2.0.3] entry, not the CURRENT version) now that
    2.0.3.1 has bumped past it; see `test_version_bumped_to_2_0_3_1_and_
    changelog_has_an_entry` below for THIS release's own version-bump pin."""
    changelog = (REPO_DIR / "CHANGELOG.md").read_text(encoding="utf-8")
    ctx.check("CHANGELOG.md has a [2.0.3] entry", "[2.0.3]" in changelog)
    entry = changelog.split("[2.0.3]", 1)[1].split("\n## [", 1)[0]
    for phrase in ("ollama", "num_ctx"):
        ctx.check(f"the [2.0.3] entry mentions {phrase!r}", phrase in entry.lower())


@test
def test_version_matches_the_newest_dated_changelog_section(ctx: Ctx):
    """The version pin, release-proof. The 2.0.3.1 form of this test pinned
    the literal "2.0.3.1", so it could only break AFTER `scripts/release.py`
    bumped the version -- which happens after every suite has run -- and
    it did, on the first CI run after the v2.0.4 tag. The rule now: the
    package version equals the newest DATED `## [x.y.z] - YYYY-MM-DD`
    section of the CHANGELOG (an `unreleased` section above it is the next
    version in progress and is skipped). True during development, true the
    moment the release script dates a section, no literal to forget."""
    import re
    from halo_harness import __version__
    changelog = (REPO_DIR / "CHANGELOG.md").read_text(encoding="utf-8")
    dated = re.findall(r"^## \[(\d+(?:\.\d+)+)\] - \d{4}-\d{2}-\d{2}\s*$", changelog, flags=re.M)
    ctx.check("CHANGELOG.md has at least one dated section", bool(dated))
    newest = dated[0] if dated else None
    ctx.check(f"__version__ equals the newest dated CHANGELOG section {newest!r}, got {__version__!r}",
              __version__ == newest)
    ctx.check("CHANGELOG.md has a [2.0.3.1] entry", "[2.0.3.1]" in changelog)
    entry = changelog.split("[2.0.3.1]", 1)[1].split("\n## [", 1)[0]
    for phrase in ("clipboard", "image"):
        ctx.check(f"the [2.0.3.1] entry mentions {phrase!r}", phrase in entry.lower())


@test
def test_readme_badge_matches_version(ctx: Ctx):
    """2.0.5 round 2b (brief item 6, packaging): the README's own version
    badge -- both the alt text and the shields.io badge URL -- tracks
    `__version__` exactly, the SAME derived-never-literal rule `test_
    version_matches_the_newest_dated_changelog_section` above already
    applies one level up (CHANGELOG -> __version__ -> here, never a
    literal in either test). Owner's own report, from a review of v2.0.4:
    "the README badge embedded in METADATA still says version 2.0.1" --
    three releases stale; `scripts/release.py` now rewrites this file's
    own badge on every release (`tests/test_release_script.py` pins that
    rewrite itself)."""
    from halo_harness import __version__
    readme = (REPO_DIR / "README.md").read_text(encoding="utf-8")
    ctx.check(f'README.md badge alt text says "version {__version__}", got '
              f'the stale-badge check in the surrounding text',
              f'alt="version {__version__}"' in readme)
    ctx.check(f"README.md badge URL encodes {__version__!r}",
              f"badge/version-{__version__}-" in readme)


@test
def test_changelog_2_0_0_mentions_the_fixpass_additions(ctx: Ctx):
    """2.0.0 fixpass finding 3: the state-dir migration (and the deliberate
    choice to leave no link behind -- item B), the env-file copy-forward,
    the team.json fallback, the kept-recognizing-old markers, and the
    stream-json version alias must all be mentioned somewhere in the
    [2.0.0] entry -- not just fixed in code with no record of why."""
    changelog = (REPO_DIR / "CHANGELOG.md").read_text(encoding="utf-8")
    entry = changelog.split("## [2.0.0]", 1)[1].split("\n## [", 1)[0].lower()
    for phrase in ("no link is created", "content forward", "team.json", "provenance marker",
                   "rolo_claude_version"):
        ctx.check(f"the [2.0.0] entry mentions {phrase!r}", phrase in entry)


@test
def test_upgrading_section_exists_in_readme_and_install_md(ctx: Ctx):
    """2.0.0 fixpass finding 3 (superseded by 2.0.1, see CHANGELOG): 2.0.0
    briefly had an upgrader's install command break outright against an
    already-installed rolo-claude 1.0.1 console script (uv aborted, pipx
    silently refused, pip silently overwrote) -- as of 2.0.1, `halo`'s own
    distribution ships exactly one console script and never conflicts with
    it at all, so there is no `--force` escape hatch left to document; both
    README.md and INSTALL.md must still say plainly that uninstalling the
    old tool first is recommended (not required), with the exact uninstall
    command for each of the three installers."""
    readme = (REPO_DIR / "README.md").read_text(encoding="utf-8")
    install = (REPO_DIR / "docs" / "harness" / "INSTALL.md").read_text(encoding="utf-8")
    # The front page no longer talks about the previous name at all (2026-10-02
    # README redo; 2.0.5 round 2d took it off every front page, and the
    # upgrade section itself now says "pre-2.0" instead of the name); the
    # upgrade path lives in docs/INSTALL.md, which the README links to.
    ctx.check("README.md links to docs/INSTALL.md for the upgrade path", "docs/INSTALL.md" in readme)
    ctx.check("docs/INSTALL.md names the upgrade path", "upgrading from" in install.lower()
              and "pre-2.0 install" in install.lower())
    ctx.check("INSTALL.md has a real '## Upgrading from a pre-2.0 install (1.0.1)' section",
              "## Upgrading from a pre-2.0 install (1.0.1)" in install)
    install_section = install.split("## Upgrading from a pre-2.0 install (1.0.1)", 1)[1].split("\n## ", 1)[0]
    for cmd in ("uv tool uninstall <old-name>", "pipx uninstall <old-name>", "pip uninstall <old-name>"):
        ctx.check(f"INSTALL.md's upgrade section names the exact command form {cmd!r}", cmd in install_section)
    ctx.check("INSTALL.md's upgrade section says plainly that uninstalling is recommended, not required",
              "recommended" in install_section.lower())
    ctx.check("INSTALL.md's upgrade section says plainly that no link is left at the old location",
              "no link is created" in install_section.lower())
    ctx.check("...and that the separate 1.0.1 install must not be used again",
              "1.0.1" in install_section and "must not" in install_section.lower())
    ctx.check("INSTALL.md points an upgrader at the section before the install commands run",
              install.index("## Upgrading from a pre-2.0 install (1.0.1)") < install.index("## Kali / Linux"))


@test
def test_install_md_top_level_exists_is_linked_from_readme_and_leads_with_one_liners(ctx: Ctx):
    """2.0.1 "run from any directory" release: a NEW top-level docs/
    INSTALL.md (distinct from the existing docs/harness/INSTALL.md, which
    keeps its own exhaustive walkthrough and its own "Upgrading from
    rolo-claude 1.0.1" section pinned above) leads with one install line
    per platform and is linked from the README, not just sitting there
    unreferenced."""
    readme = (REPO_DIR / "README.md").read_text(encoding="utf-8")
    install_path = REPO_DIR / "docs" / "INSTALL.md"
    ctx.check("docs/INSTALL.md exists", install_path.is_file())
    install = install_path.read_text(encoding="utf-8")
    ctx.check("README links to docs/INSTALL.md", "[docs/INSTALL.md](docs/INSTALL.md)" in readme)
    ctx.check("docs/INSTALL.md names the --reinstall form (the one command for first install AND "
              "every post-`git pull` reinstall)", "uv tool install --reinstall ." in install)
    ctx.check("docs/INSTALL.md names the pipx alternative", "pipx install --force -e ." in install)
    ctx.check("docs/INSTALL.md mentions the PEP 668 externally-managed-environment note",
              "externally-managed-environment" in install)
    ctx.check("docs/INSTALL.md names the direct-from-GitHub install",
              "uv tool install git+https://github.com/roloVibes/Halo-Harness" in install)
    ctx.check("docs/INSTALL.md says to cd anywhere and type halo",
              "cd anywhere" in install.lower() and "type `halo`" in install.lower())
    ctx.check("docs/INSTALL.md says the clone is for git pull only",
              "git pull` only" in install.lower() or "git pull only" in install.lower())
    ctx.check("docs/INSTALL.md keeps its own pre-2.0 upgrade section (2.0.5 round 2d naming)",
              "## Upgrading from a pre-2.0 install (1.0.1)" in install)
    ctx.check("docs/INSTALL.md links onward to the exhaustive docs/harness/INSTALL.md",
              "harness/INSTALL.md" in install)


@test
def test_round6_update_docs_are_in_place(ctx: Ctx):
    """Halo 2.0.2 round 6: clear install/update steps -- README's Install
    (three one-liners) and new Update section, docs/INSTALL.md's Windows
    PowerShell/Uninstall/Update sections, HANDBOOK/COMMANDS naming `halo
    update`/`/update`, and the CHANGELOG [2.0.2] entry."""
    readme = (REPO_DIR / "README.md").read_text(encoding="utf-8")
    # 2.0.5 round 2d put the update guidance INSIDE ## Install; 3.3.16.1 gave it its own ## Update
    # section again, with the one-line repair for `invalid peer certificate`.
    ctx.check("README names halo update and /update",
              "halo update" in readme and "/update" in readme)
    upd = readme.split("\n## Install\n", 1)[-1].split("\n## ", 1)[0]  # 3.4.0.0 E: Update is a paragraph of Install
    ctx.check("README's Install names the certificate error and both repair lines",
              "invalid peer certificate" in upd and "UV_SYSTEM_CERTS=1 UV_NATIVE_TLS=1 uv tool install --reinstall" in upd
              and "$env:UV_SYSTEM_CERTS='1'" in upd)
    ctx.check("README's Install section names all three one-liners",
              "install-halo.sh" in readme and "uv tool install git+" in readme and "pipx install git+" in readme)

    install = (REPO_DIR / "docs" / "INSTALL.md").read_text(encoding="utf-8")
    ctx.check("docs/INSTALL.md has a Windows PowerShell one-liner naming install-halo.ps1",
              "install-halo.ps1" in install and "### Windows" in install)
    ctx.check("docs/INSTALL.md has its own ## Update section", "## Update" in install)
    ctx.check("docs/INSTALL.md has an ## Uninstall section", "## Uninstall" in install)
    ctx.check("docs/INSTALL.md's Update section names halo --force and the Windows order",
              "--force" in install.split("## Update", 1)[1].split("## ", 1)[0])

    handbook = (REPO_DIR / "docs" / "HANDBOOK.md").read_text(encoding="utf-8")
    ctx.check("HANDBOOK.md documents halo update and /update",
              "halo update" in handbook and "/update" in handbook)

    commands = doc_text("COMMANDS.md")
    ctx.check("COMMANDS.md has a ## `halo update` heading", "## `halo update`" in commands)

    slash = doc_text("SLASH-COMMANDS.md")
    ctx.check("SLASH-COMMANDS.md has a ### `/update` heading", "### `/update`" in slash)

    changelog = (REPO_DIR / "CHANGELOG.md").read_text(encoding="utf-8")
    entry = changelog.split("## [2.0.2]", 1)[1].split("\n## [", 1)[0]
    ctx.check("the [2.0.2] entry mentions halo update and /update", "halo update" in entry and "/update" in entry)


_WINDOWS_LINE = re.compile(
    r"^irm https://raw\.githubusercontent\.com/roloVibes/Halo-Harness/v\d+(?:\.\d+){2,3}/scripts/install-halo\.ps1 "
    r"-OutFile \$env:TEMP\\install-halo\.ps1; if \(\$\?\) \{ powershell -ExecutionPolicy ByPass -File "
    r"\$env:TEMP\\install-halo\.ps1 \}$",
    re.MULTILINE)
_FENCED = re.compile(r"^```[^\n]*\n(.*?)^```", re.MULTILINE | re.DOTALL)


@test
def test_the_windows_install_line_saves_the_installer_and_runs_the_file(ctx: Ctx):
    """3.6.0.45: the documented Windows line saves the installer to a file and runs the file. Up to 3.6.0.44 the pages
    gave `powershell -ExecutionPolicy ByPass -c "irm .../install-halo.ps1 | iex"`. On 2026-12-26 Microsoft Defender
    stopped that line on the PC the releases are checked on (its log: Trojan:Win32/Commando.B!ml, on the line's own
    command line), and nothing was installed. README.md and docs/INSTALL.md give one and the same line, every
    documented installer line is fetched from one tag, and no command block pipes an installer of Halo's into iex.
    3.6.0.48: the line runs the saved file only when its download succeeded (`...; if ($?) { powershell ... }`). The
    line of 3.6.0.45 to 3.6.0.47 ran the part after `;` whatever `irm` did: typed against an address where nothing
    answers, with a file already in the temp folder, it ran that file and the new line did not (2026-12-30)."""
    lines = {}
    tags = []
    for name in ("README.md", "docs/INSTALL.md"):
        text = (REPO_DIR / name).read_text(encoding="utf-8")
        got = [m.group(0) for m in _WINDOWS_LINE.finditer(text)]
        ctx.check(f"{name} gives the Windows line once, on a line of its own, got {len(got)}", len(got) == 1)
        lines[name] = got[0] if got else ""
        blocks = _FENCED.findall(text)
        ctx.check(f"{name}: the Windows line stands in a command block",
                  bool(lines[name]) and any(lines[name] in b.splitlines() for b in blocks))
        piped = [b.strip()[:120] for b in blocks if "install-halo" in b and re.search(r"\|\s*iex\b", b)]
        ctx.check(f"{name}: no command block pipes Halo's installer into iex, got {piped}", not piped)
        tags += re.findall(r"/Halo-Harness/(v[0-9.]+)/scripts/install-halo\.(?:sh|ps1)", text)
    ctx.check("README.md and docs/INSTALL.md give the same Windows line",
              bool(lines.get("README.md")) and lines.get("README.md") == lines.get("docs/INSTALL.md"))
    ctx.check(f"every documented installer line is fetched from one tag, got {sorted(set(tags))}",
              len(tags) >= 4 and len(set(tags)) == 1)
    ps1 = (REPO_DIR / "scripts" / "install-halo.ps1").read_text(encoding="utf-8")
    ctx.check("the installer's own header names the -File form the documented line uses",
              "powershell -ExecutionPolicy ByPass -File install-halo.ps1" in ps1)
    install = (REPO_DIR / "docs" / "INSTALL.md").read_text(encoding="utf-8")
    windows = install.split("### Windows", 1)[1].split("\n## ", 1)[0]
    ctx.check("docs/INSTALL.md says where the line is typed and where an option goes",
              "Type it in PowerShell, not in `cmd`" in windows
              and "-File $env:TEMP\\install-halo.ps1 -Yes }" in windows)
    ctx.check("docs/INSTALL.md says what the line does when the download fails, and what it does not look at",
              "Since 3.6.0.48 the line runs nothing when the download fails" in " ".join(windows.split())
              and "does not look at what was downloaded" in " ".join(windows.split()))
    ctx.check("docs/INSTALL.md names the earlier line and what stopped it",
              "| iex" in windows and "Microsoft Defender" in windows and "Unexpected attribute 'CmdletBinding'" in windows)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
