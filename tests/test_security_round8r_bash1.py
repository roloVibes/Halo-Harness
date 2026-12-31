"""tests.test_security_round8r_bash1 -- 3.6.0.48, the review's fixes of fixer `bash1`.

bash-rules#0   `\\>|`: an escaped `>` before a `|` is a word, and the `|` a pipe (not the `>|` redirection).
bash-rules#10  `\\>&` / `\\<&`: the same for `&` (a background separator, not `>&`).
bash-rules#1   `if cd X; ...; else ...`: the else branch runs where the condition left the shell.
bash-rules#6   `test -d src && cd src; cat a.py`: both folders the shell may be in are known; each relative word is
               held against both, instead of meeting the first Read/Edit path rule as an unplaced word.
bash-reads#0   a backslash-newline is deleted before bash reads a word (`cat ..\\<nl>/x` reads `../x`).

No model, no network, no shell process: the engine is fed the command text, the paths are a scratch layout.
"""
from __future__ import annotations

import contextlib
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, new_registry, print_results, run_all

test, TESTS = new_registry()

os.environ.setdefault("BRIDGE_TEST_HOME", tempfile.mkdtemp(prefix="halo-sec8rb1-home-"))

from halo_harness import permissions as P  # noqa: E402

MANUAL = {"default": "ask", "acceptEdits": "ask", "plan": "ask", "dontAsk": "deny"}
NL = "\\\n"  # a backslash-newline (a line continuation)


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
    """<root>/work (the cwd) with a.py, secret.txt, .env, src/a.py, docs/; <root>/secret/k.txt outside; a home."""
    root = Path(tempfile.mkdtemp(prefix="sec8rb1-")).resolve()
    work = root / "work"
    (work / "src").mkdir(parents=True)
    (work / "docs").mkdir()
    (work / "a.py").write_text("x\n", encoding="utf-8")
    (work / "src" / "a.py").write_text("x\n", encoding="utf-8")
    (work / "secret.txt").write_text("S\n", encoding="utf-8")
    (work / ".env").write_text("E\n", encoding="utf-8")
    (root / "secret").mkdir()
    (root / "secret" / "k.txt").write_text("TOPSECRET\n", encoding="utf-8")
    (root / "home").mkdir()
    return {"root": root, "work": work, "home": root / "home", "s": (root / "secret").as_posix(),
            "w": work.as_posix()}


def _rule(text: str, base: Path, action: str = "deny"):
    return P.parse_rule(text, source="user", base_dir=base, action=action)


def _dec(lab, mode, cmd, **kw):
    with _home(lab["home"]):
        return P.PermissionEngine(mode=mode, cwd=lab["work"], **kw).decide("Bash", {"command": cmd})


# ---- bash-rules#0 and #10: an escaped `>`/`<` is no redirection operator ------------------------------------------

@test
def test_escaped_gt_before_a_pipe_is_a_word_and_a_pipe(ctx: Ctx):
    """`echo \\>|python x.py`: bash prints `>` and pipes it to python (checked with Git Bash: `echo \\>|cat`
    printed `>`)."""
    got = P.split_bash_segments("echo \\>|python x.py")
    ctx.check(f"split at the pipe, got {got}", got == ["echo \\>", "python x.py"])
    lab = _lab()
    deny = [_rule("Bash(python:*)", lab["work"])]
    for cmd in ("echo \\>|python x.py", "ls \\>|python x.py", "git status \\>|python x.py"):
        d = _dec(lab, "auto", cmd, deny_rules=deny)
        ctx.check(f"auto: {cmd!r} meets deny Bash(python:*), got {d.action}", d.action == "deny")
    allow = [_rule("Bash(echo:*)", lab["work"], "allow")]
    for mode, want in (("default", "ask"), ("dontAsk", "deny")):
        d = _dec(lab, mode, "echo \\>|rm -rf ~", allow_rules=allow)
        ctx.check(f"{mode}: allow Bash(echo:*) does not cover the piped rm, got {d.action}", d.action == want)


@test
def test_escaped_gt_or_lt_before_an_ampersand_is_a_word_and_a_separator(ctx: Ctx):
    """`echo \\>&python x.py`: bash runs echo in the background and python as the next command (checked with Git
    Bash: the command after `\\>&` ran)."""
    for cmd in ("echo \\>&python x.py", "echo \\<&python x.py"):
        got = P.split_bash_segments(cmd)
        ctx.check(f"{cmd!r}: split at the `&`, got {got}", got == [cmd.split("&")[0], "python x.py"])
    lab = _lab()
    deny = [_rule("Bash(python:*)", lab["work"])]
    for cmd in ("echo \\>&python x.py", "echo \\<&python x.py"):
        d = _dec(lab, "auto", cmd, deny_rules=deny)
        ctx.check(f"auto: {cmd!r} meets deny Bash(python:*), got {d.action}", d.action == "deny")


@test
def test_real_redirections_stay_one_segment(ctx: Ctx):
    """`>|`, `2>&1`, `&>`, `<&3`, `>&2` are still redirections; a quoted `'>'|` is still a pipe."""
    for cmd in ("echo a >| f.txt", "make 2>&1", "make &> log.txt", "cat <&3", "echo x >&2"):
        got = P.split_bash_segments(cmd)
        ctx.check(f"{cmd!r} is one segment, got {got}", got == [cmd])
    for cmd, want in (("make 2>&1 | tail -n 5", ["make 2>&1", "tail -n 5"]),
                      ("echo '>'|cat", ["echo '>'", "cat"]), ('echo ">"&cat', ['echo ">"', "cat"]),
                      ("echo a >|f | cat", ["echo a >|f", "cat"])):
        got = P.split_bash_segments(cmd)
        ctx.check(f"{cmd!r} -> {want}, got {got}", got == want)


# ---- bash-rules#1: an if's else runs where its condition left the shell -------------------------------------------

@test
def test_else_branch_runs_where_the_condition_left_the_shell(ctx: Ctx):
    """`if cd src; false; then :; else cat ../secret.txt; fi` reads <work>/secret.txt (checked with Git Bash: it
    printed the file)."""
    lab = _lab()
    w = lab["w"].lstrip("/")
    deny = [_rule(f"Read(//{w}/secret.txt)", lab["work"]), _rule(f"Edit(//{w}/secret.txt)", lab["work"])]
    for cmd in ("if cd src; false; then :; else cat ../secret.txt; fi",
                "if cd src; false; then :; else echo x > ../secret.txt; fi",
                "if cd src && false; then :; else cat ../secret.txt; fi",
                "if false; then :; elif cd src; false; then :; else cat ../secret.txt; fi",
                "case a in a) cd src ;& b) cat ../secret.txt;; esac",
                "case a in a) cd src ;;& *) cat ../secret.txt;; esac"):
        for mode in ("auto", "default"):
            d = _dec(lab, mode, cmd, deny_rules=deny)
            ctx.check(f"{mode}: {cmd!r} meets the rule on <work>/secret.txt, got {d.action}", d.action == "deny")


@test
def test_a_branch_without_the_cd_still_starts_where_the_compound_began(ctx: Ctx):
    """`if true; then cd src; else cat secret.txt; fi`: the else branch runs in <work> (the then branch's cd did not
    run); `case a in a) cd src;; b) cat secret.txt;; esac`: the second pattern runs in <work>."""
    lab = _lab()
    w = lab["w"].lstrip("/")
    deny = [_rule(f"Read(//{w}/secret.txt)", lab["work"])]
    for cmd in ("if true; then cd src; else cat secret.txt; fi", "case a in a) cd src;; b) cat secret.txt;; esac"):
        d = _dec(lab, "auto", cmd, deny_rules=deny)
        ctx.check(f"auto: {cmd!r} meets the rule, got {d.action}", d.action == "deny")


@test
def test_a_branch_taken_when_the_cd_failed_runs_where_it_was(ctx: Ctx):
    """`if cd src; then :; else cat x; fi`, `if ! cd src; then cat x; fi`, `cd src || cat x`: the read runs where
    the `cd` failed, in <work>; `if cd src; then cat a.py; fi` reads in src only."""
    lab = _lab()
    w = lab["w"].lstrip("/")
    deny = [_rule(f"Read(//{w}/secret.txt)", lab["work"])]
    for cmd in ("if cd src; then :; else cat secret.txt; fi", "if ! cd src; then cat secret.txt; fi",
                "cd src || cat secret.txt", "if cd docs; then :; elif cd src; then :; else cat secret.txt; fi"):
        d = _dec(lab, "auto", cmd, deny_rules=deny)
        ctx.check(f"auto: {cmd!r} meets the rule, got {d.action}", d.action == "deny")
    eng = P.PermissionEngine(mode="default", cwd=lab["work"])
    for cmd, seg in (("if cd src; then cat a.py; fi", "then cat a.py"), ("cd src && cat a.py", "cat a.py")):
        got = [c for s_, c in eng._bash_cwd_walk(cmd, lab["work"])[0] if s_ == seg]
        ctx.check(f"{cmd!r}: {seg!r} runs in src only, got {got}", got == [lab["work"] / "src"])


# ---- bash-rules#6: both possible folders are known ----------------------------------------------------------------

_IDIOMS = ("test -d src && cd src; cat a.py", "[ -d src ] && cd src; cat a.py", "make && cd src; cat a.py",
           "cd src || cd docs; cat a.py", "if true; then cd src; fi; cat a.py", "npm ci && cd src; grep x a.py",
           "test -d src && cd src; echo x > out.txt")


@test
def test_a_cd_that_may_not_run_keeps_both_folders(ctx: Ctx):
    """Deny Read(.env) and Edit(.env), auto: an ordinary line whose `cd` may or may not run is allowed as on the tag
    (the reviewer's lines)."""
    lab = _lab()
    deny = [_rule("Read(.env)", lab["work"]), _rule("Edit(.env)", lab["work"])]
    for cmd in _IDIOMS:
        d = _dec(lab, "auto", cmd, deny_rules=deny)
        ctx.check(f"auto: {cmd!r} -> allow, got {d.action} ({d.reason[:60]})", d.action == "allow")
    d = _dec(lab, "default", "test -d src && cd src; cat a.py", deny_rules=deny)
    ctx.check(f"default: `test -d src && cd src; cat a.py` -> ask as on the tag, got {d.action}", d.action == "ask")


@test
def test_both_folders_meet_the_rules(ctx: Ctx):
    """A relative word is held against each folder the shell may be in: a rule that matches from either matches, and
    a read is inside only when it is inside from both."""
    lab = _lab()
    w = lab["w"].lstrip("/")
    deny_top = [_rule(f"Read(//{w}/a.py)", lab["work"])]
    deny_src = [_rule(f"Read(//{w}/src/a.py)", lab["work"])]
    for cmd in ("test -d src && cd src; cat a.py", "cd src || cd docs; cat ../a.py", "if true; then cd src; fi; cat a.py",
                "false && cd src; cat a.py"):
        for rules, name in ((deny_top, "<work>/a.py"), (deny_src, "<work>/src/a.py")):
            if "docs" in cmd and name.endswith("src/a.py"):
                continue
            d = _dec(lab, "auto", cmd, deny_rules=rules)
            ctx.check(f"auto: {cmd!r} meets the rule on {name}, got {d.action}", d.action == "deny")
    for mode, want in MANUAL.items():  # from <work> `../secret/k.txt` is outside; from <work>/src not
        d = _dec(lab, mode, "ls src && cd src; cat ../secret/k.txt", deny_rules=[])
        ctx.check(f"{mode}: may read <root>/secret/k.txt -> {want}, got {d.action}", d.action == want)
    eng = P.PermissionEngine(mode="default", cwd=lab["work"])
    pairs = eng._bash_cwd_walk("test -d src && cd src; cat a.py", lab["work"])[0]
    got = sorted(str(c) for s, c in pairs if s == "cat a.py")
    ctx.check(f"`cat a.py` is placed in both folders, got {got}",
              got == sorted([str(lab["work"]), str(lab["work"] / "src")]))
    ctx.check("`cd $X || cd src; cat a.py` stays unknown (one folder is not known)",
              any(c is None for s, c in eng._bash_cwd_walk("cd $X || cd src; cat a.py", lab["work"])[0]
                  if s == "cat a.py"))


# ---- bash-reads#0: a backslash-newline is deleted before a word is read ------------------------------------------

@test
def test_line_continuation_does_not_hide_an_outside_read(ctx: Ctx):
    """cwd <root>/work, default mode, no rules: `cat ..\\<nl>/secret/k.txt` reads <root>/secret/k.txt (checked with
    Git Bash: it printed the file)."""
    lab = _lab()
    s = lab["s"]
    for cmd in (f"cat ..{NL}/secret/k.txt", f"ls {NL}{s}", f"cd {NL}.. && cat secret/k.txt",
                f"cd ..{NL}/secret && cat k.txt", f"grep -r TOP {NL}.."):
        for mode, want in MANUAL.items():
            d = _dec(lab, mode, cmd)
            ctx.check(f"{mode}: {cmd!r} -> {want} (read_outside), got {d.action}", d.action == want)


@test
def test_line_continuation_does_not_hide_a_path_from_a_read_rule(ctx: Ctx):
    lab = _lab()
    s = lab["s"]
    deny = [_rule(f"Read(//{s.lstrip('/')}/**)", lab["work"])]
    for cmd in (f"cat ..{NL}/secret/k.txt", f"cd {NL}.. && cat secret/k.txt", f"cd ..{NL}/secret && cat k.txt"):
        for mode in ("auto", "default"):
            d = _dec(lab, mode, cmd, deny_rules=deny)
            ctx.check(f"{mode}: {cmd!r} meets the Read rule, got {d.action}", d.action == "deny")


@test
def test_line_continuation_is_removed_as_bash_removes_it(ctx: Ctx):
    """Not inside single quotes or `$'..'`, not in a comment, not in a here-document's body; in double quotes too
    (checked with Git Bash)."""
    j = P._join_bash_continuations
    for raw, want in ((f"cat ..{NL}/x", "cat ../x"), (f'echo "a{NL}b"', 'echo "ab"'), (f"echo 'a{NL}b'", f"echo 'a{NL}b'"),
                      (f"echo $'a{NL}b'", f"echo $'a{NL}b'"), (f"echo x # c {NL}cat y", f"echo x # c {NL}cat y"),
                      (f"cat <<'E'\nb{NL}E\necho after", f"cat <<'E'\nb{NL}E\necho after"),
                      (f"cat <<E {NL}> o\nb\nE\nls {NL}..", "cat <<E > o\nb\nE\nls .."),
                      ("echo \\\\\ncat x", "echo \\\\\ncat x"), ("ls -la", "ls -la")):
        ctx.check(f"{raw!r} -> {want!r}, got {j(raw)!r}", j(raw) == want)


@test
def test_ordinary_continued_lines_are_decided_as_before(ctx: Ctx):
    """A long command broken over lines inside the working folder is decided in default as on the tag (`cd src &&
    \\<nl> cat a.py` is asked there too: the read-only list does not read a continued line as one)."""
    lab = _lab()
    for cmd, want in ((f"grep -rn x {NL}  src", "allow"), (f"ls -la {NL}  src", "allow"),
                      (f"ls {NL}  src | xargs cat", "allow"), (f"cd src && {NL}  cat a.py", "ask")):
        d = _dec(lab, "default", cmd)
        ctx.check(f"default: {cmd!r} -> {want}, got {d.action} ({d.reason[:60]})", d.action == want)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
