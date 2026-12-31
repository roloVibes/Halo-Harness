"""tests.test_security_round8r_ps1 -- 3.6.0.48, the review's fixes for halo_harness/permissions_ps.py (fixer ps1).

powershell#0  a wildcard word with many `*` against a long name must not hang the check (each star's chunk is matched
              atomically, as fnmatch.translate does)
powershell#1  removing a big folder (node_modules) under an Edit path rule must not take seconds: the walk reads each
              name against the rules once compiled, resolving each folder once, not each name
powershell#2  a switch's colon value (`-Confirm:$false`, `-Force:$true`) is no path word
powershell#3  a `>` inside a quoted string redirects nothing, but its `$` word must not lift a real `$` target of the
              same text elsewhere in the line
Run: python -m tests.test_security_round8r_ps1
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.provider_env_defaults import ensure_default_provider_credentials  # noqa: E402
ensure_default_provider_credentials()

from tests.helpers.runner import Ctx, new_registry, print_results, run_all  # noqa: E402

test, TESTS = new_registry()
ROOT = Path(__file__).resolve().parent.parent


def _engine(mode: str, cwd: Path, deny=(), ask=(), allow=()):
    from halo_harness import permissions as P
    mk = lambda rs, act: [P.parse_rule(r, source="user", base_dir=cwd, action=act) for r in rs]  # noqa: E731
    return P.PermissionEngine(mode=mode, cwd=cwd, deny_rules=mk(deny, "deny"), ask_rules=mk(ask, "ask"),
                              allow_rules=mk(allow, "allow"))


def _decide(eng, cmd: str) -> str:
    try:
        return eng.decide("PowerShell", {"command": cmd}, None).action
    except Exception as e:  # noqa: BLE001 -- a crash is a finding of its own
        return "CRASH " + repr(e)


def _with_lab(fn):
    def run(ctx: Ctx):
        lab = Path(tempfile.mkdtemp(prefix="halo-sec8r-ps1-")).resolve()
        try:
            fn(ctx, lab)
        finally:
            shutil.rmtree(lab, ignore_errors=True)
    run.__name__ = fn.__name__
    run.__doc__ = fn.__doc__
    return run


# ---- powershell#0 --------------------------------------------------------------------------------------------------

_REDOS_CHILD = r"""
import sys, time
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from halo_harness import permissions as P
lab = Path(sys.argv[2])
mk = lambda r, a: [P.parse_rule(r, source="user", base_dir=lab, action=a)]
for rule, tool, cmd in (("Read(.env)", "deny", "Get-Content d/" + "*a" * 8 + "*b"),
                        ("Read(.env)", "deny", "Get-Content d/" + "*a" * 12 + "*b"),
                        ("Edit(.env)", "deny", "Remove-Item d/" + "*a" * 12 + "*b")):
    eng = P.PermissionEngine(mode="auto", cwd=lab, deny_rules=mk(rule, "deny"), ask_rules=[], allow_rules=[])
    t = time.time()
    d = eng.decide("PowerShell", {"command": cmd}, None)
    print(d.action, round(time.time() - t, 2), flush=True)
"""


@test
@_with_lab
def test_ps1_0_many_stars_against_a_long_name_return_in_time(ctx: Ctx, lab: Path):
    """powershell#0: `Get-Content d/*a*a*...*b` against a file of 60 / 80 `a`s hung the check (the joined code turned
    each `*` into a bare `.*`); it must return, in a bound a ten times slower machine still meets."""
    (lab / "d").mkdir()
    (lab / "d" / ("a" * 80)).write_text("x", encoding="utf-8")
    (lab / "d" / ("a" * 60)).write_text("x", encoding="utf-8")
    t = time.time()
    try:
        out = subprocess.run([sys.executable, "-B", "-c", _REDOS_CHILD, str(ROOT), str(lab)], capture_output=True,
                             text=True, timeout=90, cwd=str(lab))
        lines, err = out.stdout.split(), out.stderr[-400:]
    except subprocess.TimeoutExpired:
        lines, err = [], "TIMEOUT after 90 s"
    ctx.check(f"three decisions came back ({time.time() - t:.1f} s): {lines} {err!r}", len(lines) == 6)
    ctx.check(f"each is a decision: {lines[0::2]}", all(a in ("allow", "ask", "deny") for a in lines[0::2]))


@test
@_with_lab
def test_ps1_0_wildcards_still_read_as_powershell_reads_them(ctx: Ctx, lab: Path):
    """The atomic reading names the same files: stars with chunks, `?`, sets, a backtick escape, case, dot names."""
    from halo_harness import permissions_ps as S
    for n in ("abcab", "aXbYab", "ab", ".env", "x.env", "q[1]", "Readme.MD", "abab.txt"):
        (lab / n).write_text("x", encoding="utf-8")
    cases = {
        "*a*b": ["abcab", "aXbYab", "ab"],
        "a*b*ab": ["abcab", "aXbYab"],
        "*.env": [".env", "x.env"],
        "?.env": ["x.env"],
        "*[xy].env": ["x.env"],
        "q`[1`]": ["q[1]"],
        "readme.m?": ["Readme.MD"],
        "*b*": ["abcab", "aXbYab", "ab", "abab.txt"],
        "**ab*.t?t": ["abab.txt"],
        "a*b*a*b*": ["abcab", "aXbYab", "abab.txt"],
    }
    for pat, want in cases.items():
        found, unsure = S._ps_glob(str(lab).replace("\\", "/") + "/" + pat)
        got = sorted(os.path.basename(f) for f in found)
        ctx.check(f"{pat!r} names {sorted(want)}, got {got} (unsure {unsure!r})", got == sorted(want) and unsure is None)


# ---- powershell#1 --------------------------------------------------------------------------------------------------

def _tree(lab: Path, packages: int, files: int) -> Path:
    nm = lab / "node_modules"
    for i in range(packages):
        d = nm / f"pkg{i}" / "lib"
        d.mkdir(parents=True)
        for j in range(files):
            (d / f"f{j}.js").write_text("", encoding="utf-8")
    return nm


_FOUR = ("Edit(.env)", "Edit(secrets/**)", "Edit(**/*.pem)", "Edit(config/*.json)")


@test
@_with_lab
def test_ps1_1_removing_a_big_folder_reads_each_name_cheaply(ctx: Ctx, lab: Path):
    """powershell#1: `Remove-Item -Recurse -Force node_modules` under Edit deny rules walked every name through the
    engine's full path check (each resolving the name and every rule's base): seconds per decision. The walk now
    calls that check only for names it cannot place cheaply (links), and the decision is the tag's (allow)."""
    _tree(lab, 40, 100)
    eng = _engine("auto", lab, deny=_FOUR)
    calls = [0]
    orig = eng._path_rule_hit

    def counted(*a, **k):
        calls[0] += 1
        return orig(*a, **k)

    eng._path_rule_hit = counted
    t = time.time()
    got = _decide(eng, "Remove-Item -Recurse -Force node_modules")
    took = time.time() - t
    ctx.check(f"allow, as on the tag: got {got}", got == "allow")
    ctx.check(f"the full path check ran for few of the 4,000+ names: {calls[0]} calls ({took:.2f} s)", calls[0] < 200)
    ctx.check(f"returns well inside 30 s: {took:.2f} s", took < 30)


@test
@_with_lab
def test_ps1_1_the_cheap_walk_finds_what_the_full_check_finds(ctx: Ctx, lab: Path):
    """The walk's answer is the same as the engine's full check of every name: a rule naming a file deep in the
    folder is found, a `!` rule cancels, a name with no rule is no hit."""
    from halo_harness import permissions_ps as S
    nm = _tree(lab, 3, 5)
    (nm / "pkg1" / "lib" / ".env").write_text("x", encoding="utf-8")
    (nm / "pkg2" / "key.pem").write_text("x", encoding="utf-8")
    (nm / "pkg0" / "config").mkdir()
    (nm / "pkg0" / "config" / "a.json").write_text("x", encoding="utf-8")
    for deny, want in (((".env",), "Edit(.env)"), (("**/*.pem",), "Edit(**/*.pem)"),
                       (("config/*.json",), "Edit(config/*.json)"), (("**/*.pem", "!**/key.pem"), None),
                       (("nothing.txt",), None), (("node_modules/pkg2",), "Edit(node_modules/pkg2)")):
        eng = _engine("auto", lab, deny=tuple(f"Edit({x})" for x in deny))
        hit = S._gone_hit(eng, eng.deny_rules, str(nm), "Edit", "deny")
        full = None
        for root, dirs, files in os.walk(str(nm)):
            for n in dirs + files:
                full = full or eng._path_rule_hit(eng.deny_rules, "Edit", {"file_path": os.path.join(root, n)},
                                                  None, action="deny")
        ctx.check(f"{deny}: walk {getattr(hit, 'raw', None)} == full {getattr(full, 'raw', None)} == {want}",
                  getattr(hit, "raw", None) == getattr(full, "raw", None) == want)
    for cmd in ("Remove-Item -Recurse -Force node_modules", "Move-Item node_modules old", "Rename-Item node_modules x"):
        got = _decide(_engine("auto", lab, deny=("Edit(.env)",)), cmd)
        ctx.check(f"{cmd!r} under deny Edit(.env) with a .env inside -> deny, got {got}", got == "deny")
    got = _decide(_engine("auto", lab, ask=("Edit(.env)",)), "Remove-Item -Recurse -Force node_modules")
    ctx.check(f"under ask Edit(.env) -> ask, got {got}", got == "ask")


@test
@_with_lab
def test_ps1_1_a_link_inside_the_folder_is_read_where_it_leads(ctx: Ctx, lab: Path):
    """A link inside the folder is checked with the engine's full check (it resolves the link), as before."""
    from halo_harness import permissions_ps as S
    (lab / "secret").mkdir()
    (lab / "secret" / "token.txt").write_text("x", encoding="utf-8")
    nm = _tree(lab, 1, 2)
    try:
        os.symlink(str(lab / "secret" / "token.txt"), str(nm / "pkg0" / "lib" / "link.txt"))
    except (OSError, NotImplementedError) as e:
        ctx.check(f"no symlink on this system ({e!r}): nothing to check", True)
        return
    eng = _engine("auto", lab, deny=("Edit(//" + str(lab / "secret").replace("\\", "/").lstrip("/") + "/**)",))
    full = eng._path_rule_hit(eng.deny_rules, "Edit", {"file_path": str(nm / "pkg0" / "lib" / "link.txt")}, None,
                              action="deny")
    hit = S._gone_hit(eng, eng.deny_rules, str(nm), "Edit", "deny")
    ctx.check(f"the walk's answer {getattr(hit, 'raw', None)} is the full check's {getattr(full, 'raw', None)}",
              getattr(hit, "raw", None) == getattr(full, "raw", None))


# ---- powershell#2 --------------------------------------------------------------------------------------------------

_COLON = ("Remove-Item -Recurse -Force build -Confirm:$false", "Copy-Item src\\a.py dist\\ -Force:$true",
          "Remove-Item x.tmp -WhatIf:$false", "New-Item -ItemType File x.txt -Force:$true",
          "Remove-Item x.tmp -Verbose:$false")


@test
@_with_lab
def test_ps1_2_a_switch_colon_value_is_no_path(ctx: Ctx, lab: Path):
    """powershell#2: `-Confirm:$false` and the like were read as a write target Halo cannot place (deny under any
    Edit deny rule, in every mode). The tag's decisions: allow in auto and bypassPermissions, the mode's ask in
    default and acceptEdits."""
    (lab / "build").mkdir()
    for mode, want in (("auto", ("allow",)), ("bypassPermissions", ("allow",)), ("default", ("ask",)),
                       ("acceptEdits", ("ask", "allow"))):
        eng = _engine(mode, lab, deny=("Edit(.env)",))
        for cmd in _COLON:
            got = _decide(eng, cmd)
            ctx.check(f"{mode}: {cmd!r} -> {want}, got {got}", got in want)
    eng = _engine("auto", lab, ask=("Edit(.env)",))
    for cmd in _COLON:
        got = _decide(eng, cmd)
        ctx.check(f"auto, ask Edit(.env): {cmd!r} -> allow, got {got}", got == "allow")
    eng = _engine("auto", lab, deny=("Edit(.env)",))
    for cmd in ("Remove-Item .env -Confirm:$false", "Remove-Item -Path:$f -Force:$true", "Remove-Item -Path:.env",
                "Copy-Item a.txt -Destination:$d -Force:$true", "Set-Content $f x -Force:$true"):
        got = _decide(eng, cmd)
        ctx.check(f"still held: {cmd!r} -> deny, got {got}", got == "deny")


# ---- powershell#3 --------------------------------------------------------------------------------------------------

@test
@_with_lab
def test_ps1_3_a_quoted_redirect_word_does_not_lift_a_real_target(ctx: Ctx, lab: Path):
    """powershell#3: the quoted `> $f` put `$f` among the value words, so the real `$f` target (or a real redirect to
    `$f`) of the same line was skipped."""
    held = ('Set-Content $f "x > $f done"', "Set-Content $f 'x > $f done'", 'Out-File $f -InputObject "log > $f now"',
            'Write-Output "a > $f " > $f', "Set-Content $f x")
    eng = _engine("auto", lab, deny=("Edit(.env)",))
    for cmd in held:
        got = _decide(eng, cmd)
        ctx.check(f"deny Edit(.env): {cmd!r} -> deny, got {got}", got == "deny")
    eng = _engine("auto", lab, ask=("Edit(.env)",))
    for cmd in held[:4]:
        got = _decide(eng, cmd)
        ctx.check(f"ask Edit(.env): {cmd!r} -> ask, got {got}", got == "ask")
    eng = _engine("auto", lab, deny=("Edit(.env)",))
    for cmd in ('Write-Output "a > $b"', "Write-Output 'x > $f done'", 'Write-Host "copy > $dst ok"'):
        got = _decide(eng, cmd)
        ctx.check(f"the round's exemption holds: {cmd!r} -> allow, got {got}", got == "allow")
    got = _decide(eng, 'Write-Output "a > .env"')
    ctx.check(f"a literal word in a quoted redirect is held as on the joined code: deny, got {got}", got == "deny")


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
