"""tests.test_security_round8r_ps2 -- 3.6.0.48 review fixes, fixer ps2: PowerShell and cmd texts the deny and ask
rules did not meet.

powershell#4  A name built from constants (`& ("New" + "-Item") x`) met a `PowerShell(New-Item:*)` rule, but not
              when a group or a variable followed the call with no space (`& ("New" + '-Item')(x)`,
              `& ("New" + "-Item")$x`) or when the group held a line break (`& ('New'+<LF>'-Item') x`).
powershell#5  A `#` right after a value in expression mode (`$a=$b#'`, `$b#'`, `$a=1#'`) starts a comment in
              PowerShell; a quote in that comment hid the next line's command from the rules.
powershell#6  `wsl -d=Ubuntu python x.py` (an option spelled `--opt=value`) was not read as wsl running python.
bash-rules#7  `cmd /q/c python x.py` (cmd switches glued together) and a program behind cmd's own `if` and
              `for ... do` met no program-name rule, from Bash and from the PowerShell tool.
bash-rules#9  A PowerShell text that Bash starts was read for program names, but its `iex` / `Invoke-Expression`
              text (and `-EncodedCommand` / `-File`) was not treated as text the rules cannot read: asked about from
              the PowerShell tool, allowed from Bash.
Run: python -m tests.test_security_round8r_ps2
"""
from __future__ import annotations

import shutil
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.provider_env_defaults import ensure_default_provider_credentials  # noqa: E402
ensure_default_provider_credentials()

from tests.helpers.runner import Ctx, new_registry, print_results, run_all  # noqa: E402

test, TESTS = new_registry()


def _lab() -> Path:
    return Path(tempfile.mkdtemp(prefix="halo-sec8r-ps2-")).resolve()


def _engine(mode: str, cwd: Path, deny=(), ask=(), allow=()):
    from halo_harness import permissions as P
    mk = lambda rs, act: [P.parse_rule(r, source="user", base_dir=cwd, action=act) for r in rs]  # noqa: E731
    return P.PermissionEngine(mode=mode, cwd=cwd, deny_rules=mk(deny, "deny"), ask_rules=mk(ask, "ask"),
                              allow_rules=mk(allow, "allow"))


def _want(ctx: Ctx, eng, tool: str, cmd: str, want) -> None:
    d = eng.decide(tool, {"command": cmd}, None)
    wants = (want,) if isinstance(want, str) else tuple(want)
    ctx.check(f"{eng.mode} {tool}: {cmd!r} -> {'/'.join(wants)}, got {d.action} {d.reason!r}", d.action in wants)


# ---- powershell#4 -------------------------------------------------------------------------------------------------

_NAME_BUILT = ["& (\"New\" + '-Item')(x)", "& (\"New\" + \"-Item\")$x", "& (\"New\" + \"-Item\"){x}",
               "& ('New'+\n'-Item') x", "& ('New' +\r\n '-Item') x", "$r = & ('New'+\n'-Item') x",
               '$r = & ("New" + "-Item") x', '$r = & ("New" + "-Item")(x)']


@test
def built_name_followed_by_a_group_or_a_variable_meets_the_deny_rule(ctx: Ctx) -> None:
    lab = _lab()
    try:
        eng = _engine("auto", lab, deny=["PowerShell(New-Item:*)"])
        for cmd in _NAME_BUILT:
            _want(ctx, eng, "PowerShell", cmd, "deny")
        _want(ctx, eng, "PowerShell", '& ("New" + "-Item") x', "deny")  # the round's own case stays
    finally:
        shutil.rmtree(lab, ignore_errors=True)


@test
def built_name_meets_an_ask_rule_too(ctx: Ctx) -> None:
    lab = _lab()
    try:
        eng = _engine("auto", lab, ask=["PowerShell(New-Item:*)"])
        for cmd in _NAME_BUILT:
            _want(ctx, eng, "PowerShell", cmd, ("ask", "deny"))  # asked (deny where nobody can answer)
    finally:
        shutil.rmtree(lab, ignore_errors=True)


@test
def const_head_gives_the_name_its_space(ctx: Ctx) -> None:
    from halo_harness import perm_ps as pa
    for seg, want in [("& (\"New\" + '-Item')(x)", "New-Item (x)"), ('& ("New" + "-Item")$x', "New-Item $x"),
                      ('& ("New" + "-Item") x', "New-Item x"), ('& ("New" + "-Item")', "New-Item"),
                      ("& $name x", "& $name x")]:
        got = pa.const_head(seg)
        ctx.check(f"const_head({seg!r}) = {want!r}, got {got!r}", got == want)


@test
def a_call_group_its_segment_does_not_close_is_unreadable_when_it_holds_only_constants(ctx: Ctx) -> None:
    """A line the reader cannot place (an unclosed quote further on) is cut at its line breaks: the call's first
    line `& ('New'+` runs a command whose name Halo does not see whole."""
    from halo_harness import perm_ps as pa
    ctx.check("`& ('New'+` is opaque", pa.is_opaque("& ('New'+"))
    ctx.check("`& (Get-Command` is not (as `& (Get-Command New-I*)` is not)", not pa.is_opaque("& (Get-Command"))
    lab = _lab()
    try:
        eng = _engine("auto", lab, deny=["PowerShell(New-Item:*)"])
        _want(ctx, eng, "PowerShell", "& ('New'+\n'-Item') x; Write-Output \"open", ("ask", "deny"))
    finally:
        shutil.rmtree(lab, ignore_errors=True)


# ---- powershell#5 -------------------------------------------------------------------------------------------------

_HASH_HEADS = ["$a=$b#'", "$a=1#'", "$a=$true#'", "$b#'", "$a=$b.c#'", "$a=$env:X#'", "$a=1.5#'", "$a=0x1F#'",
               "$a=$b -eq $c#'", "[int]$x#'", "$a[0]#'", "$x.y#'", "-not $x#'", "$a=#'"]


@test
def a_hash_after_a_value_is_a_comment_and_hides_no_command(ctx: Ctx) -> None:
    lab = _lab()
    try:
        eng = _engine("auto", lab, deny=["PowerShell(New-Item:*)"])
        for head in _HASH_HEADS:
            _want(ctx, eng, "PowerShell", head + "\nNew-Item x ; #'", "deny")
        eng = _engine("auto", lab, ask=["PowerShell(New-Item:*)"])
        for head in _HASH_HEADS:
            _want(ctx, eng, "PowerShell", head + "\nNew-Item x ; #'", ("ask", "deny"))
    finally:
        shutil.rmtree(lab, ignore_errors=True)


@test
def a_hash_after_a_value_is_not_allowed_by_an_allow_rule_of_the_first_command(ctx: Ctx) -> None:
    lab = _lab()
    try:
        eng = _engine("default", lab, allow=["PowerShell(Write-Output:*)"])
        _want(ctx, eng, "PowerShell", "$b#'\nNew-Item x ; #'", ("ask", "deny"))
    finally:
        shutil.rmtree(lab, ignore_errors=True)


@test
def a_hash_in_an_argument_is_read_as_before(ctx: Ctx) -> None:
    """In a command's arguments (`Write-Output a#b`) PowerShell reads `#` as text: such a line keeps its decision."""
    from halo_harness import perm_ps_allow as psa
    for line in ["Write-Output a#b", "$x = 5#five", "$x = 5 # five", "git log --format=%H#x"]:
        ctx.check(f"{line!r} is still placed", psa.read(line) is not None)
    lab = _lab()
    try:
        eng = _engine("default", lab, allow=["PowerShell(Write-Output:*)"])
        _want(ctx, eng, "PowerShell", "Write-Output a#b", "allow")
        eng = _engine("auto", lab, deny=["PowerShell(New-Item:*)"])
        _want(ctx, eng, "PowerShell", "$x = 5#five", "allow")
    finally:
        shutil.rmtree(lab, ignore_errors=True)


# ---- powershell#6 -------------------------------------------------------------------------------------------------

@test
def wsl_options_as_wsl_reads_them(ctx: Ctx) -> None:
    """wsl.exe refuses an option spelled `--opt=value` ("Invalid command line argument: -d=Ubuntu") and runs nothing,
    so such a line is decided as one that runs no Linux command; the spelled-apart options are read."""
    lab = _lab()
    try:
        eng = _engine("auto", lab, deny=["PowerShell(python:*)"])
        for cmd in ["wsl -d Ubuntu python x.py", "wsl --distribution Ubuntu python x.py", "wsl -u root python x.py",
                    "wsl --shell-type login python x.py", "wsl -d Ubuntu -- python x.py"]:
            _want(ctx, eng, "PowerShell", cmd, "deny")
        _want(ctx, eng, "PowerShell", "wsl --list", "allow")
    finally:
        shutil.rmtree(lab, ignore_errors=True)


# ---- bash-rules#7 -------------------------------------------------------------------------------------------------

_CMD_FORMS = ["cmd /q/c python x.py", "cmd /s/c python x.py", "cmd /q/s/c python x.py", "cmd /c if 1==1 python x.py",
              "cmd /c if exist x.py python x.py", "cmd /c if not exist x.py python x.py",
              "cmd /c if /i a==b python x.py", "cmd /c for %i in (1) do python x.py",
              "cmd /c for /f %i in (a) do python x.py", "cmd /c if errorlevel 1 python x.py",
              "cmd /c if 1==2 (echo) else python x.py", "cmd /c \"if 1==1 python x.py\"",
              "cmd /c for %i in (1) do if 1==1 python x.py", "cmd /c \"echo a & if 1==1 python x.py\"",
              "cmd /c IF 1==1 python x.py", "cmd /c @if 1==1 python x.py"]


@test
def cmd_glued_switches_and_its_if_and_for_meet_a_bash_deny_rule(ctx: Ctx) -> None:
    lab = _lab()
    try:
        eng = _engine("auto", lab, deny=["Bash(python:*)"])
        for cmd in _CMD_FORMS:
            _want(ctx, eng, "Bash", cmd, "deny")
        for cmd in ["cmd /c python x.py", "cmd /q /c python x.py"]:
            _want(ctx, eng, "Bash", cmd, "deny")
        for cmd in ["cmd /c dir", "cmd /q/c dir", "cmd /c if exist x.py echo yes", "cmd /c for %i in (1) do echo %i"]:
            _want(ctx, eng, "Bash", cmd, "allow")
        eng = _engine("auto", lab, ask=["Bash(python:*)"])
        for cmd in _CMD_FORMS[:5]:
            _want(ctx, eng, "Bash", cmd, ("ask", "deny"))
    finally:
        shutil.rmtree(lab, ignore_errors=True)


@test
def cmd_glued_switches_and_its_if_and_for_meet_a_powershell_deny_rule(ctx: Ctx) -> None:
    lab = _lab()
    try:
        eng = _engine("auto", lab, deny=["PowerShell(python:*)"])
        for cmd in _CMD_FORMS:
            _want(ctx, eng, "PowerShell", cmd, "deny")
        for cmd in ["cmd /c dir", "cmd /q/c dir", "cmd /c if exist x.py echo yes"]:
            _want(ctx, eng, "PowerShell", cmd, "allow")
    finally:
        shutil.rmtree(lab, ignore_errors=True)


@test
def cmd_reader_on_its_own(ctx: Ctx) -> None:
    from halo_harness import perm_ps as pa
    got = pa.payloads("cmd /q/c python x.py")
    ctx.check(f"/q/c: {got}", "python x.py" in got)
    got = pa.payloads("cmd /c for %i in (1 2 3) do python x.py")
    ctx.check(f"for ... do: {got}", "python x.py" in got)
    got = pa.payloads("cmd /c if not exist x.py python x.py")
    ctx.check(f"if: {got}", "python x.py" in got)
    got = pa.payloads("cmd /c dir")
    ctx.check(f"plain: {got}", got == ["dir"])


@test
def a_long_cmd_for_line_is_read_in_bounded_time(ctx: Ctx) -> None:
    lab = _lab()
    try:
        eng = _engine("auto", lab, deny=["Bash(python:*)", "PowerShell(python:*)"])
        words = " ".join(f"w{i}" for i in range(3000))
        for tool in ("Bash", "PowerShell"):
            t0 = time.monotonic()
            eng.decide(tool, {"command": f'cmd /c if "{words}"=="x" python x.py'}, None)  # its time only
            eng.decide(tool, {"command": f"cmd /c if {words} python x.py"}, None)
            _want(ctx, eng, tool, f"cmd /c for %i in ({words}) do python x.py", "deny")
            took = time.monotonic() - t0
            ctx.check(f"{tool}: long cmd lines read in {took:.1f}s (bound 60s)", took < 60)
    finally:
        shutil.rmtree(lab, ignore_errors=True)


# ---- bash-rules#9 -------------------------------------------------------------------------------------------------

@test
def a_powershell_text_bash_starts_is_opaque_as_on_the_powershell_tool(ctx: Ctx) -> None:
    lab = _lab()
    try:
        eng = _engine("auto", lab, deny=["Bash(python:*)"])
        for cmd in ["powershell -c \"iex 'python x.py'\"", "powershell -c \"Invoke-Expression 'python x.py'\"",
                    "pwsh -Command \"iex 'python x.py'\"", "powershell.exe -NoProfile -c \"iex $s\"",
                    "powershell -EncodedCommand ZQBjAGgAbwA=", "pwsh -File x.ps1",
                    "cmd /c powershell -c \"iex 'python x.py'\""]:
            _want(ctx, eng, "Bash", cmd, ("ask", "deny"))
        for cmd in ["powershell -c \"Get-ChildItem\"", "pwsh -c \"Write-Output iex\"", "ls"]:
            _want(ctx, eng, "Bash", cmd, "allow")
        _want(ctx, eng, "Bash", "powershell -c \"python x.py\"", "deny")
        eng = _engine("auto", lab)  # no Bash rule: nothing changes
        _want(ctx, eng, "Bash", "powershell -c \"iex 'python x.py'\"", "allow")
    finally:
        shutil.rmtree(lab, ignore_errors=True)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
