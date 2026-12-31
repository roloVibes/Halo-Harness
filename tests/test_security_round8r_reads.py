"""tests.test_security_round8r_reads -- 3.6.0.48, review fixer `reads`: the read-outside check of a Bash line.

Items bash-reads#1..#5 of the review of the joined round: git's own reads of a file (`git diff <outside> f`, `git
blame --contents`), here-document bodies read as file names (consent), globs and links that lead out of the working
folder, the device names that hold no file, and the card's Read rule for a quoted folder name with glob characters.

No model, no network, no shell process: the engine is fed the command text, the paths are a scratch layout.
"""
from __future__ import annotations

import contextlib
import os
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, SkipTest, new_registry, print_results, run_all

test, TESTS = new_registry()

os.environ.setdefault("BRIDGE_TEST_HOME", tempfile.mkdtemp(prefix="halo-sec8rreads-home-"))

from halo_harness import permissions as P  # noqa: E402

MANUAL = {"default": "ask", "acceptEdits": "ask", "plan": "ask", "dontAsk": "deny"}


@contextlib.contextmanager
def _home(path: Path):
    saved = {k: os.environ.get(k) for k in ("HOME", "USERPROFILE")}
    try:
        os.environ["HOME"] = os.environ["USERPROFILE"] = str(path)
        yield
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def _lab() -> dict:
    """<root>/secret/k.txt (outside), <root>/work (the cwd) with x.txt, README.md, v/k.txt; a home <root>/home."""
    root = Path(tempfile.mkdtemp(prefix="sec8rreads-")).resolve()
    (root / "secret").mkdir()
    (root / "secret" / "k.txt").write_text("TOPSECRET\n", encoding="utf-8")
    work = root / "work"
    (work / "v").mkdir(parents=True)
    (work / "x.txt").write_text("x\n", encoding="utf-8")
    (work / "README.md").write_text("r\n", encoding="utf-8")
    (work / "v" / "k.txt").write_text("v\n", encoding="utf-8")
    home = root / "home"
    home.mkdir()
    return {"root": root, "work": work, "home": home, "s": (root / "secret").as_posix(), "w": work.as_posix(),
            "r": root.as_posix()}


def _link_out(lab) -> None:
    """work/lnk -> <root>/secret: a junction on Windows (no privilege needed), a symbolic link elsewhere."""
    link, target = lab["work"] / "lnk", lab["root"] / "secret"
    try:
        if os.name == "nt":
            import _winapi
            _winapi.CreateJunction(str(target), str(link))
        else:
            os.symlink(str(target), str(link), target_is_directory=True)
    except (OSError, AttributeError) as e:
        raise SkipTest(f"cannot make a link here: {e}")


def _eng(mode, lab, **kw):
    return P.PermissionEngine(mode=mode, cwd=lab["work"], **kw)


def _manual_modes_ask(ctx, lab, cmd, label, plan_refuses=False):
    """A read outside the working folders: asked in the manual modes, refused in dontAsk (the read_outside row)."""
    with _home(lab["home"]):
        for mode, want in MANUAL.items():
            want = "deny" if (plan_refuses and mode == "plan") else want
            d = _eng(mode, lab).decide("Bash", {"command": cmd})
            ctx.check(f"{mode}: {label} -> {want}, got {d.action} ({d.reason[:60]})", d.action == want)


def _allowed(ctx, lab, cmd, label, modes=("default", "acceptEdits", "plan", "dontAsk")):
    with _home(lab["home"]):
        for mode in modes:
            d = _eng(mode, lab).decide("Bash", {"command": cmd})
            ctx.check(f"{mode}: {label} -> allow, got {d.action} ({d.reason[:60]})", d.action == "allow")


# ---- bash-reads#1: git's own reads of a file ------------------------------------------------------------------

@test
def test_r1_git_diff_reads_an_outside_file_without_no_index(ctx: Ctx):
    """git runs `diff` as --no-index by itself when a path is outside the work tree, and prints the file."""
    lab = _lab()
    s = lab["s"]
    for cmd in (f"git diff {s}/k.txt x.txt", f"git diff -- {s}/k.txt x.txt", f"git --no-pager diff {s}/k.txt x.txt",
                "git diff ../secret/k.txt x.txt", f"git --no-pager diff --no-index {s}/k.txt x.txt"):
        _manual_modes_ask(ctx, lab, cmd, cmd.replace(s, "<S>"), plan_refuses="--no-pager" in cmd)


@test
def test_r1_git_blame_contents_and_grep_pattern_file_read_an_outside_file(ctx: Ctx):
    lab = _lab()
    s = lab["s"]
    for cmd in (f"git blame --contents {s}/k.txt x.txt", f"git blame --contents={s}/k.txt x.txt",
                f"git --no-pager blame --contents {s}/k.txt x.txt", f"grep -f {s}/k.txt x.txt",
                f"grep --file={s}/k.txt x.txt", f"grep --file {s}/k.txt x.txt"):
        # plan mode's read-only list has no `git --no-pager`: refused there already on the tag
        _manual_modes_ask(ctx, lab, cmd, cmd.replace(s, "<S>"), plan_refuses="--no-pager" in cmd)


@test
def test_r1_everyday_git_diff_lines_stay_allowed(ctx: Ctx):
    lab = _lab()
    for cmd in ("git diff", "git diff HEAD~1", "git diff --stat", "git diff main..feature -- v", "git diff x.txt",
                "git diff HEAD -- x.txt v/k.txt", "git blame x.txt",
                "git diff --cached", "grep -f v/k.txt x.txt"):
        _allowed(ctx, lab, cmd, cmd)


@test
def test_late_git_ls_remote_of_a_folder_outside_is_a_read_outside(ctx: Ctx):
    """The pre-release reading: `git ls-remote <folder>` prints that repository's branch and tag names and commit
    ids, and 3.6.0.48's read-outside check did not count its repository operand: a folder outside the working
    folders ran without a question in every mode. A remote's name, a pattern and an address of another machine are
    no path outside."""
    lab = _lab()
    s = lab["s"]
    for cmd in (f"git ls-remote {s}", f"git ls-remote --heads {s} main", "git ls-remote ../secret",
                f"git ls-remote file://{s}", f"git ls-remote file:///{s.lstrip('/')}", f"git ls-remote -o x {s}",
                f"git ls-remote --sort version:refname {s}"):
        _manual_modes_ask(ctx, lab, cmd, cmd.replace(s, "<S>").replace(s.lstrip("/"), "<S>"))
    for cmd in ("git ls-remote", "git ls-remote origin", "git ls-remote --tags origin 'v*'", "git ls-remote .",
                "git ls-remote https://example.com/x.git", "git ls-remote git@example.com:x/y.git main",
                "git ls-remote ssh://example.com/srv/x.git", "git ls-remote origin refs/heads/main"):
        _allowed(ctx, lab, cmd, cmd)


# ---- bash-reads#2: a here-document's text is no file name ------------------------------------------------------

def _lifted(lab, cmd, mode="default"):
    from halo_harness.crew.run_consent import Consent, lift
    with _home(lab["home"]):
        eng = _eng(mode, lab)
        session = SimpleNamespace(_run_consent=Consent(["coder"]).grant("coder"), permission_engine=eng)
        ti = {"command": cmd}
        d = eng.decide("Bash", dict(ti))
        return d, lift(session, "Bash", ti, None, d)


@test
def test_r2_consent_lifts_heredoc_writes_whose_text_holds_dollars_and_paths(ctx: Ctx):
    lab = _lab()
    for cmd in ("cat > run.sh <<'EOF'\n#!/bin/bash\necho \"$1\"\nEOF",
                "cat > app.js <<'EOF'\nconst s = `${a}`;\nEOF",
                "cat > README.md <<'EOF'\nInstall to /usr/local/bin\nEOF",
                "cat > notes.md << 'EOF'\nsee ~/.config and ../other\nEOF",
                "git commit -m \"$(cat <<'EOF'\nUse $HOME for config\nEOF\n)\"",
                "tee out.txt <<< \"$HOME/x\" > /dev/null"):
        for mode in ("default", "acceptEdits"):
            d, got = _lifted(lab, cmd, mode)
            ctx.check(f"{mode}: consent lifts {cmd[:40]!r}: {d.action} -> {got.action} ({got.reason[:50]})",
                      d.action != "ask" or got.action == "allow")


@test
def test_r2_consent_lifts_a_read_outside_next_to_a_heredoc_too(ctx: Ctx):
    """Written when consent left a read outside unlifted; that rule was taken back after the review of the join
    (tests.test_security_round8r_consent): the line is the mode's ask without consent and lifted with it."""
    lab = _lab()
    s = lab["s"]
    for cmd in (f"cat > o.txt < {s}/k.txt", f"cat > o.txt <<EOF\n$(cat {s}/k.txt)\nEOF",
                f"cat > o.txt <<'EOF'\nx\nEOF\ncat {s}/k.txt > p.txt", f"cp {s}/k.txt o.txt <<'EOF'\nx\nEOF"):
        d, got = _lifted(lab, cmd)
        ctx.check(f"without consent {cmd.replace(s, '<S>')[:50]!r} is not allowed: {d.action}",
                  d.action in ("ask", "deny"))
        ctx.check(f"consent lifts {cmd.replace(s, '<S>')[:50]!r}: {d.action} -> {got.action}",
                  got.action == "allow" and got.source == "consent")


@test
def test_r2_quoted_operators_and_redirections_hide_no_read(ctx: Ctx):
    """Only an output redirection's target, a here-string's word and a here-document's body are dropped."""
    lab = _lab()
    s = lab["s"]
    for cmd in (f"grep '>' {s}/k.txt", f'grep ">" {s}/k.txt', f"cat {s}/k.txt 2>/dev/null", f"cat {s}/k.txt >&2",
                f"grep '<<EOF' {s}/k.txt", f"cat x.txt 2>&1 {s}/k.txt", f"wc -l < {s}/k.txt",
                f"cat x.txt>/dev/null {s}/k.txt", f"grep x\\>y {s}/k.txt"):
        with _home(lab["home"]):  # plan mode refuses some of these as writes already (stricter than the ask)
            for mode in MANUAL:
                d = _eng(mode, lab).decide("Bash", {"command": cmd})
                ctx.check(f"{mode}: {cmd.replace(s, '<S>')} is not allowed, got {d.action}", d.action != "allow")


# ---- bash-reads#3: a glob and a link that lead out -------------------------------------------------------------

@test
def test_r3_a_glob_is_rated_by_what_it_matches(ctx: Ctx):
    lab = _lab()
    _link_out(lab)
    for cmd in ("cat */k.txt", "cat l*/k.txt", "head -n 1 ?nk/k.txt", "cat v/../l*/k.txt", "cat ../*/k.txt"):
        _manual_modes_ask(ctx, lab, cmd, cmd)


@test
def test_r3_find_that_follows_links_does_not_place_xargs(ctx: Ctx):
    lab = _lab()
    _link_out(lab)
    for cmd in ("find -L . -type f | xargs cat", "find . -follow -type f | xargs cat",
                "grep -Rl TOP . | xargs cat", "grep --dereference-recursive -l TOP . | xargs cat"):
        _manual_modes_ask(ctx, lab, cmd, cmd, plan_refuses=True)


@test
def test_r3_everyday_globs_and_walks_stay_allowed(ctx: Ctx):
    lab = _lab()
    for cmd in ("cat */k.txt", "cat *.txt", "ls *", "wc -l *.md v/*", "grep -R x .", "grep -r x .",
                "cat nomatch*.txt", "ls -d */", "cat ../*/x.txt"):  # the last matches only work/x.txt
        _allowed(ctx, lab, cmd, cmd)
    for cmd in ("find . -type f | xargs cat", "grep -rl x . | xargs cat"):  # plan refuses xargs (not read-only there)
        _allowed(ctx, lab, cmd, cmd, modes=("default", "acceptEdits", "dontAsk"))


@test
def test_r3_a_glob_over_many_files_is_decided_quickly(ctx: Ctx):
    lab = _lab()
    many = lab["work"] / "many"
    many.mkdir()
    for i in range(400):
        (many / f"f{i}.txt").write_text("x", encoding="utf-8")
    with _home(lab["home"]):
        eng = _eng("default", lab)
        t0 = time.monotonic()
        d = eng.decide("Bash", {"command": "cat many/*.txt many/f1*.txt"})
        took = time.monotonic() - t0
    ctx.check(f"cat many/*.txt -> allow, got {d.action}", d.action == "allow")
    ctx.check(f"decided in {took:.2f}s (bound 10s)", took < 10)


# ---- bash-reads#4: the device names -----------------------------------------------------------------------------

@test
def test_r4_device_names_count_as_inside(ctx: Ctx):
    lab = _lab()
    for cmd in ("diff README.md /dev/null", "cat /dev/null", "git diff --no-index /dev/null x.txt",
                "head -c 16 /dev/urandom", "head -c 4 /dev/zero", "head -c 4 /dev/random", "cat /dev/stdin",
                "wc -c /dev/stdin", "ls /dev/null /dev/stdout /dev/stderr /dev/tty"):
        _allowed(ctx, lab, cmd, cmd)


@test
def test_r4_other_paths_below_dev_stay_outside(ctx: Ctx):
    lab = _lab()
    for cmd in ("cat /dev/sda", "ls /dev", "cat /dev/null/../../etc/hosts", "cat /dev/fd/3"):
        _manual_modes_ask(ctx, lab, cmd, cmd)


# ---- bash-reads#5: the card's rule for a quoted folder name with glob characters -------------------------------

@test
def test_r5_suggestion_for_a_quoted_bracket_folder_is_that_folder(ctx: Ctx):
    lab = _lab()
    br = lab["root"] / "br[1]"
    br.mkdir()
    (br / "f.txt").write_text("f\n", encoding="utf-8")
    with _home(lab["home"]):
        eng = _eng("default", lab)
        parent = f"Read({P._escape_rule_content(eng._suggest_abs_path_value(lab['root']) + '/**')})"
        for cmd in (f"cat '{lab['r']}/br[1]/f.txt'", f"ls '{lab['r']}/br[1]'"):
            d = eng.decide("Bash", {"command": cmd})
            got = eng.suggest_rule("Bash", {"command": cmd})
            ctx.check(f"{cmd.replace(lab['r'], '<LAB>')}: asked, got {d.action}", d.action == "ask")
            ctx.check(f"{cmd.replace(lab['r'], '<LAB>')}: suggestion names br[1], not the parent: "
                      f"{(got or '').replace(lab['r'], '<LAB>')}", bool(got) and "br" in got and got != parent)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
