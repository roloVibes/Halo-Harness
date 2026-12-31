"""tests.test_security_round8e2 -- 3.6.0.48, batch E2: PowerShell, how a line is read for deny and ask rules.

O244    From PowerShell, a deny or ask rule on a program's name did not fire on that program inside `bash -c '...'` or
        `wsl <program> ...`. Halo now reads the `-c` string of sh / bash / zsh / dash / ksh and wsl's Linux command line.
O238 / open-module-keywords  Inside a `configuration`, a module's resource keyword (`File f { }`) ends its statement:
        PowerShell runs `Remove-Item x` in `configuration C { File f { } Remove-Item x }`. Halo did not read it.
open-name-built-at-run-time (the constant half)  `& ("New" + "-Item") x` runs New-Item; Halo read no name there.
        A name that only exists when the line runs (`& $n x`) is still not read (the limits page says so).
open-quoted-word-before-bracket  `N"ew"-Item(x)` (and `New-Item(x)`) runs New-Item: PowerShell ends the command word
        at the bracket. Halo kept the bracket in the word.
open-hash-after-operator  `$a=#'` + LF + `New-Item x ; #'`: after `=` the `#` starts a comment, so the quote in it
        hides nothing and New-Item runs. Halo read a string to the second quote.
L1124b / open-coarse-reading-limits  For a line Halo cannot place, the rough reading stops after 256 texts and cuts each
        at 1,024 characters; past that, a statement was not held. Halo now fails closed there: a deny rule refuses,
        an ask rule asks, a path rule meets its first rule.
Run: python -m tests.test_security_round8e2
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.provider_env_defaults import ensure_default_provider_credentials  # noqa: E402
ensure_default_provider_credentials()

from tests.helpers.runner import Ctx, SkipTest, new_registry, print_results, run_all  # noqa: E402

test, TESTS = new_registry()

# what PowerShell's own parser reads in each line (checked on Windows by the last test): the command it runs
SEEN = [
    ("Remove-Item", "configuration C { File f { } Remove-Item x }"),
    ("Remove-Item", 'configuration C { Node n { File f { DestinationPath = "a" } Remove-Item x } }'),
    ("New-Item", '& ("New" + "-Item") x'),
    ("New-Item", "& ('{0}-{1}' -f 'New','Item') x"),
    ("New-Item", ". ('New'+'-Item') x"),
    ("New-Item", 'N"ew"-Item(x)'),
    ("New-Item", "New-Item(x)"),
    ("New-Item", 'N"ew"-Item{x}'),
    ("New-Item", "$a=#'\nNew-Item x ; #'"),
]


def _decide(rule: str, command: str, mode: str = "auto", action: str = "deny", tmp=None):
    from halo_harness import permissions as P
    tmp = tmp or Path(tempfile.mkdtemp(prefix="halo-sec8e2-"))
    rules = [P.parse_rule(rule, source="user", base_dir=tmp)]
    engine = P.PermissionEngine(mode=mode, cwd=tmp, **{action + "_rules": rules})
    return engine.decide("PowerShell", {"command": command}).action


@test
def test_a_name_rule_holds_inside_bash_c_and_wsl_from_powershell(ctx: Ctx):
    from halo_harness import permissions as P
    held = ["bash -c 'python -m unittest'", "bash.exe -lc 'cd x && python -m unittest'",
            "& 'C:\\Program Files\\Git\\bin\\bash.exe' -c 'python x.py'", "sh -c \"python x.py\"",
            "wsl python -m unittest", "wsl.exe -d Ubuntu -u root -- python x.py", "wsl -e python x.py",
            "wsl --cd ~ python x.py", "cmd /c bash -c 'python x'", "wsl bash -c 'python x'",
            "Start-Process bash -ArgumentList '-c','python'"]
    rule = [P.parse_rule("PowerShell(python:*)", source="user")]
    for cmd in held:
        ctx.check(f"held: {cmd}", P.powershell_deny_or_ask_matches(cmd, rule) is not None)
        ctx.check(f"denied in auto: {cmd}", _decide("PowerShell(python:*)", cmd) == "deny")
        ctx.check(f"asked in auto under an ask rule: {cmd}", _decide("PowerShell(python:*)", cmd, action="ask") == "ask")
    for cmd in ["bash -c 'echo python'", "wsl --list --verbose", "wsl -l", "wsl --shutdown", "bash ./run.sh",
                "wsl echo python", "bash -c 'git status'"]:
        ctx.check(f"not held (no python runs): {cmd}", P.powershell_deny_or_ask_matches(cmd, rule) is None)


@test
def test_a_command_after_a_resource_block_in_a_configuration_meets_the_deny_rule(ctx: Ctx):
    for cmd in ["configuration C { File f { } Remove-Item x }",
                'configuration C { Node n { File f { DestinationPath = "a" } Remove-Item x } }',
                "Configuration C {\n Node $AllNodes.NodeName { WindowsFeature w { Name = 'x' } Remove-Item x }\n}"]:
        ctx.check(f"denied: {cmd!r}", _decide("PowerShell(Remove-Item:*)", cmd) == "deny")
        ctx.check(f"asked: {cmd!r}", _decide("PowerShell(Remove-Item:*)", cmd, action="ask") == "ask")
    # outside a configuration, a block after a command word is its argument: PowerShell runs no Remove-Item here
    ctx.check("Where-Object { } Remove-Item x stays as on the tag",
              _decide("PowerShell(Remove-Item:*)", "Where-Object { $_.Name } Remove-Item x") == "allow")


@test
def test_a_call_on_a_name_built_from_constants_meets_the_rule(ctx: Ctx):
    for cmd in ['& ("New" + "-Item") x', "& ('{0}-{1}' -f 'New','Item') x", ". ('New'+'-Item') x",
                '&("New"+"-Item") x', '& $("New" + "-Item") x']:
        ctx.check(f"denied: {cmd}", _decide("PowerShell(New-Item:*)", cmd) == "deny")
    # a constant Halo does not work out: asked under any PowerShell rule (the existing opaque question)
    for cmd in ['& ("New","Item" -join "-") x', '& ([char]78 + "ew-Item") x', "& (('New') + '-Item') x"]:
        ctx.check(f"asked: {cmd}", _decide("PowerShell(New-Item:*)", cmd) == "ask")
        ctx.check(f"no rule, as before: {cmd}", _decide("PowerShell(Get-Date:*)", cmd, action="allow") == "allow")
    # still open (the limits page): a name that only exists when the line runs
    for cmd in ["& $n x", "& (Get-Command New-I*) x", '& "$p-Item" x']:
        ctx.check(f"a run-time name, as on the tag: {cmd}", _decide("PowerShell(New-Item:*)", cmd) == "allow")


@test
def test_a_command_word_a_bracket_follows_is_read_as_powershell_ends_it(ctx: Ctx):
    for cmd in ['N"ew"-Item(x)', "New-Item(x)", 'N"ew"-Item{x}', "New-Item{x}", "& N'ew'-Item(x)"]:
        ctx.check(f"denied: {cmd}", _decide("PowerShell(New-Item:*)", cmd) == "deny")


@test
def test_a_hash_after_an_equals_sign_is_read_as_a_comment(ctx: Ctx):
    for cmd in ["$a=#'\nNew-Item x ; #'", "$a = 1; $b+=#'\nNew-Item x ; #'", "$a=#\"\nNew-Item x ; #\""]:
        ctx.check(f"denied: {cmd!r}", _decide("PowerShell(New-Item:*)", cmd) == "deny")
        ctx.check(f"asked: {cmd!r}", _decide("PowerShell(New-Item:*)", cmd, action="ask") == "ask")


@test
def test_a_line_past_the_coarse_readings_caps_fails_closed(ctx: Ctx):
    from halo_harness import perm_ps_allow as A
    many = "(1)" * 300 + " if (1) { 'a' } Remove-Item x '"
    long = "if (1) { 'a' } Remove-Item " + "a" * 1100 + " -Recurse '"
    capped = getattr(A, "CAPPED", None)
    texts, placed = A.statements(many)
    ctx.check("the line is not placed and the cap is named", not placed and capped in texts)
    ctx.check("past 256 texts: denied", _decide("PowerShell(Remove-Item:*)", many) == "deny")
    ctx.check("past 256 texts: asked", _decide("PowerShell(Remove-Item:*)", many, action="ask") == "ask")
    ctx.check("a text cut at 1,024 characters: denied", _decide("PowerShell(Remove-Item*-Recurse*)", long) == "deny")
    tmp = Path(tempfile.mkdtemp(prefix="halo-sec8e2-"))
    try:
        (tmp / ".env").write_text("x", encoding="utf-8")
        line = "(1)" * 300 + " if (1) { 'a' } Get-Content .env '"
        ctx.check("a Read path rule: denied", _decide("Read(.env)", line, tmp=tmp) == "deny")
        ctx.check("an Edit path rule: denied", _decide("Edit(.env)", line.replace("Get-Content", "Set-Content"),
                                                       tmp=tmp) == "deny")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    # under the caps nothing changes: a placed line, and an unplaced one with few closers
    for cmd in ["(1)" * 300 + " Write-Output x", "if (1) { 'a' } Write-Output x '"]:
        texts, _placed = A.statements(cmd)
        ctx.check(f"no cap named: {cmd[-30:]!r}", capped is None or capped not in texts)
        ctx.check(f"allowed as on the tag: {cmd[-30:]!r}", _decide("PowerShell(Remove-Item:*)", cmd) == "allow")


@test
def test_ordinary_lines_keep_their_decision(ctx: Ctx):
    ordinary = ["ls", "Get-ChildItem", "Get-Content README.md", "git status", "git log", "python -m pytest",
                "echo ${HOME}", "Get-ChildItem -Recurse -Filter *.py", "Select-String -Path *.py -Pattern x",
                "$a = 1 # a note", "$x = Get-Date", "Write-Output (Get-Date)", "& .\\build.ps1", "& $exe --version",
                "Get-Process | Where-Object { $_.CPU -gt 1 }", "wsl --list", "bash -c 'ls'", "git log --format=#%h",
                "Write-Output https://example.com/?a=#b 'x'"]
    for rule in ("PowerShell(Remove-Item:*)", "PowerShell(New-Item:*)"):
        for mode in ("auto", "default"):
            for cmd in ordinary:
                want = "allow" if mode == "auto" else _decide_tagless(cmd, mode)
                got = _decide(rule, cmd, mode=mode)
                ctx.check(f"{rule} {mode}: {cmd} -> {got} (want {want})", got == want)


def _decide_tagless(cmd: str, mode: str) -> str:
    """The decision with no rule at all (what the mode says): a rule on another program must not change it."""
    from halo_harness import permissions as P
    tmp = Path(tempfile.mkdtemp(prefix="halo-sec8e2-"))
    return P.PermissionEngine(mode=mode, cwd=tmp).decide("PowerShell", {"command": cmd}).action


@test
def test_powershell_runs_these_commands(ctx: Ctx):
    """Windows only: PowerShell 5.1's own parser names, in each line above, the command Halo now holds."""
    if sys.platform != "win32" or not shutil.which("powershell.exe"):
        raise SkipTest("needs Windows PowerShell")
    script = ("$ErrorActionPreference='Stop'; foreach ($c in $input) { $c = $c.Replace('\\n', \"`n\"); "
              "$t=$null; $e=$null; $a=[System.Management.Automation.Language.Parser]::ParseInput($c,[ref]$t,[ref]$e); "
              "$n = $a.FindAll({ param($x) $x -is [System.Management.Automation.Language.CommandAst] }, $true) | "
              "ForEach-Object { $k = $_.GetCommandName(); if ($null -eq $k) { $k = $_.CommandElements[0]."
              "Extent.Text; $k = & ([scriptblock]::Create($k)) }; $k }; "
              "Write-Output (($n -join ',') + '|' + $e.Count) }")
    lines = "\n".join(c.replace("\n", "\\n") for _w, c in SEEN)
    run = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script], input=lines,
                         capture_output=True, text=True, timeout=120)
    got = run.stdout.strip().splitlines()
    ctx.check(f"one answer a line ({len(got)} of {len(SEEN)}): {run.stderr[-300:]}", len(got) == len(SEEN))
    for (want, cmd), answer in zip(SEEN, got):
        names = answer.rsplit("|", 1)[0].split(",")
        ctx.check(f"PowerShell runs {want} in {cmd!r} (it names {answer})", want in names)
        rule = f"PowerShell({want}:*)"
        ctx.check(f"Halo denies it: {cmd!r}", _decide(rule, cmd) == "deny")


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
