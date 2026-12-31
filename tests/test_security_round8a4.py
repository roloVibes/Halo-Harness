"""tests.test_security_round8a4 -- 3.6.0.48, tree A, the second fixer (FIX2-A): the neighbours of the breaker's ways
through that the fixes also close, and the ordinary lines they must leave as they were.

No model, no network, no shell process: the engine is fed the command text, the paths are a scratch layout.
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, new_registry, print_results, run_all

test, TESTS = new_registry()

os.environ.setdefault("BRIDGE_TEST_HOME", tempfile.mkdtemp(prefix="halo-sec8a4-home-"))

from halo_harness import permissions as P  # noqa: E402
from halo_harness import permissions_bash_io as IO  # noqa: E402


def _lab():
    root = Path(tempfile.mkdtemp(prefix="sec8a4-")).resolve()
    work = root / "work"
    (work / "sub").mkdir(parents=True)
    (work / "x.txt").write_text("x\n", encoding="utf-8")
    (work / ".env").write_text("K=V\n", encoding="utf-8")
    (root / "secret").mkdir()
    (root / "secret" / "k.txt").write_text("s\n", encoding="utf-8")
    return root, work


def _deny(rule, work):
    return [P.parse_rule(rule, source="user", base_dir=work, action="deny")]


@test
def test_fix2a_a_case_branch_cd_and_an_else_branch(ctx: Ctx):
    """A `cd` in a `case` branch (bash runs it when the pattern matches) leaves the folder unknown after `esac`; an
    `else` branch runs where the `if` began, not where its `then` branch's `cd` went."""
    root, work = _lab()
    eng = P.PermissionEngine(mode="auto", cwd=work, deny_rules=_deny(f"Read(//{(root / 'secret').as_posix()}/**)",
                                                                     work))
    s = (root / "secret").as_posix()
    for cmd in (f"case x in x) cd {s};; esac; cat k.txt", f"cd {s}; if false; then cd {work.as_posix()}; else cat k.txt; fi",
                f"cd {s}; for i in 1 2; do cat k.txt; cd {work.as_posix()}; done"):
        d = eng.decide("Bash", {"command": cmd})
        ctx.check(f"{cmd.replace(s, '<secret>')!r} meets the Read rule, got {d.action}",
                  d.action == "deny")


@test
def test_fix2a_ordinary_cd_lines_are_decided_as_before(ctx: Ctx):
    """`cd sub && ls`, `make && cd sub && ls`, an `if` without a `cd`, a pipeline and a loop without a `cd` are read
    in the folders they were read in before."""
    _root, work = _lab()
    eng = P.PermissionEngine(mode="default", cwd=work)
    for cmd, want in (("cd sub && ls", work / "sub"), ("make && cd sub && ls", work / "sub"),
                      ("if [ -f x.txt ]; then cat x.txt; fi; ls", work), ("ls | grep x; ls", work),
                      ("for f in *.txt; do cat $f; done; ls", work)):
        last = eng._bash_cwd_walk(cmd, work)[0][-1][1]
        ctx.check(f"{cmd!r}: the last command runs in {want}, got {last}", last is not None and Path(last) == want)


@test
def test_fix2a_xargs_after_a_placed_listing_is_decided_as_before(ctx: Ctx):
    """`find . | xargs grep x`, `git ls-files | xargs wc -l`, `ls *.txt | xargs cat` print paths in the working
    folder: allowed in default as on the tag; `find <outside> | xargs cat` and `find . -printf ... | xargs cat`
    are a read Halo cannot place: asked."""
    root, work = _lab()
    eng = P.PermissionEngine(mode="default", cwd=work)
    for cmd in ("find . -name '*.py' | xargs grep foo", "git ls-files | xargs wc -l", "ls *.txt | xargs cat"):
        d = eng.decide("Bash", {"command": cmd})
        ctx.check(f"{cmd!r} -> allow, got {d.action}", d.action == "allow")
    s = (root / "secret").as_posix()
    for cmd in (f"find {s} -name k.txt | xargs cat", "find . -printf '%p\\n' | xargs cat"):
        d = eng.decide("Bash", {"command": cmd})
        ctx.check(f"{cmd.replace(s, '<secret>')!r} -> ask, got {d.action}", d.action == "ask")


@test
def test_xargs_after_a_grep_that_lists_files_is_decided_as_before(ctx: Ctx):
    """`grep -rl x . | xargs wc -l` prints the names of files in the working folder, as `find` does: allowed in
    default and acceptEdits as on the tag. A grep that prints lines (no -l), one whose listing option could be the
    value of another option (`-e -l`), one with a value-taking option, and one that lists outside are a read Halo
    cannot place: asked."""
    root, work = _lab()
    s = (root / "secret").as_posix()
    for mode in ("default", "acceptEdits"):
        eng = P.PermissionEngine(mode=mode, cwd=work)
        for cmd in ("grep -rl foo . | xargs wc -l", "grep -l foo *.txt | xargs cat", "grep -rIl foo | xargs head -n 3",
                    "grep -lr foo --include='*.py' . | xargs grep bar", "egrep -L foo *.txt | xargs cat",
                    "grep --files-with-matches -r foo . | xargs cat"):
            d = eng.decide("Bash", {"command": cmd})
            ctx.check(f"{mode}: {cmd!r} -> allow, got {d.action}", d.action == "allow")
        for cmd in ("grep -r foo . | xargs cat", "grep -e -l foo.txt | xargs cat", "grep -rl -m 1 foo . | xargs cat",
                    "grep -rlf pats . | xargs cat", f"grep -rl foo {s} | xargs cat", "grep -rl foo .. | xargs cat",
                    "grep -rlc foo . | xargs cat", "grep -rl foo $D | xargs cat"):
            d = eng.decide("Bash", {"command": cmd})
            ctx.check(f"{mode}: {cmd.replace(s, '<secret>')!r} -> ask, got {d.action}", d.action == "ask")


@test
def test_fix2a_more_write_spellings_meet_an_edit_deny_rule(ctx: Ctx):
    """`>& .env`, `&>> .env`, `sed -i.bak`, `sed --in-place`, `sed -e s/a/b/ -i .env` and `rsync --remove-source-files`
    write or remove .env: refused under deny Edit(.env) (the deny side of the breaker's ask cases)."""
    _root, work = _lab()
    eng = P.PermissionEngine(mode="auto", cwd=work, deny_rules=_deny("Edit(.env)", work))
    for cmd in ("echo x >& .env", "echo x &>> .env", "echo x &> .env", "echo x >| .env", "sed -i.bak s/a/b/ .env",
                "sed --in-place s/a/b/ .env", "sed -e s/a/b/ -i .env", "rsync --remove-source-files .env h:x"):
        d = eng.decide("Bash", {"command": cmd})
        ctx.check(f"{cmd!r} -> deny, got {d.action}", d.action == "deny")
    for cmd in ("echo x 2>&1", "sed -n 1p .env", "sed s/a/b/ .env", "echo x > out.txt"):
        d = eng.decide("Bash", {"command": cmd})
        ctx.check(f"{cmd!r} -> allow (writes no ruled file), got {d.action}", d.action == "allow")


@test
def test_fix2a_sed_in_place_files_unit(ctx: Ctx):
    """The files sed rewrites, as permissions_bash_io reads them."""
    cases = {("sed", "-i", "s/a/b/", "f"): ["f"], ("sed", "-n", "p", "f"): [], ("sed", "-e", "p", "-i", "f", "g"): ["f", "g"],
             ("sed", "-ni", "p", "f"): ["f"], ("sed", "-f", "s.sed", "-i", "f"): ["f"], ("sed", "-ie", "p", "f"): ["f"]}
    for toks, want in cases.items():
        got = IO.write_targets(list(toks))
        ctx.check(f"{' '.join(toks)} -> {want}, got {got}", got == want)


@test
def test_fix2a_powershell_switch_reading_unit(ctx: Ctx):
    """The command text powershell runs: -Command by a prefix, `/c`, or the words after the switches; none for -File."""
    cases = {'powershell -Com "a b"': ["a b"], "powershell -NoProfile -ExecutionPolicy Bypass a b": ["a b"],
             "pwsh -File s.ps1": [], "powershell -enc AAAA": [], 'powershell /c "a"': ["a"],
             "powershell -w hidden -c a": ["a"]}
    for cmd, want in cases.items():
        got = P._ps_command_texts(cmd)
        ctx.check(f"{cmd!r} -> {want}, got {got}", got == want)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
