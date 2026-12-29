"""tests.test_security_round7_powershell -- 3.6.0.46, round two, the PowerShell reader (review item 6 and M7).

Item 6  A quote inside a bare command word (`N"ew"-Item`, `N'ew'-Item`, `New-It''em`) hid the command from a
        PowerShell deny rule: PowerShell joins the parts of such a word (`New-Item`), Halo read the word with its
        quotes. Halo now also tries the word joined as PowerShell joins it.
M7      Four spellings made Halo's reader lose its place, so a later statement was not tried against the rules:
        a `$( )` inside a double-quoted string (or a double-quoted here-string), curly quotes (PowerShell reads
        `“ ” „` as `"` and `‘ ’ ‚ ‛` as `'`), a `<# #>` or `#` comment holding a quote, and a string opened with a
        straight quote and closed with a curly one. Halo now also reads the command that way.
Every reading is added beside the old one (a deny or ask candidate only): nothing the tag denied is let through,
and allow rules are not touched. No PowerShell is started here: the inputs are the ones PowerShell 5.1 was seen
to run (each made its marker file in the review).
Run: python -m tests.test_security_round7_powershell
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.provider_env_defaults import ensure_default_provider_credentials  # noqa: E402
ensure_default_provider_credentials()

from tests.helpers.runner import Ctx, new_registry, print_results, run_all  # noqa: E402

test, TESTS = new_registry()

_NI = "PowerShell(New-Item:*)"


def _engine(mode: str, deny=(), ask=(), allow=(), cwd: Path = None):
    from halo_harness import permissions as P
    cwd = cwd or Path(tempfile.mkdtemp(prefix="halo-sec7ps-")).resolve()
    mk = lambda rs, act: [P.parse_rule(r, source="user", base_dir=cwd, action=act) for r in rs]  # noqa: E731
    return P.PermissionEngine(mode=mode, cwd=cwd, deny_rules=mk(deny, "deny"), ask_rules=mk(ask, "ask"),
                              allow_rules=mk(allow, "allow"))


def _denied_everywhere(ctx: Ctx, cmd: str, rule: str = _NI) -> None:
    for mode in ("default", "auto", "acceptEdits", "dontAsk"):
        d = _engine(mode, deny=(rule,)).decide("PowerShell", {"command": cmd}, None)
        ctx.check(f"{mode}: {cmd!r} is denied by {rule}, got {d.action} {d.reason!r}",
                  d.action == "deny" and d.reason == f"denied by rule {rule!r}")


def _as_on_the_tag(ctx: Ctx, cmd: str) -> None:
    """Not New-Item as PowerShell reads it: decided as the tag decides it (ask in default, allow in auto)."""
    for mode, want in (("default", "ask"), ("auto", "allow")):
        d = _engine(mode, deny=(_NI,)).decide("PowerShell", {"command": cmd}, None)
        ctx.check(f"{mode}: {cmd!r} -> {want}, got {d.action} {d.reason!r}", d.action == want)


@test
def test_item6_quotes_inside_a_bare_command_word_are_joined(ctx: Ctx):
    for cmd in ('N"ew"-Item -ItemType File S4', "N'ew'-Item -ItemType File S5", '& N"ew"-Item -ItemType File X3',
                ". N'ew'-Item -ItemType File X4", 'N"e`w"-Item -ItemType File X5', 'New-"Item" -ItemType File X6',
                "New-It''em -ItemType File X7", 'New-It""em -ItemType File X8', 'New"-Item" -ItemType File X19',
                '&N"ew"-Item -ItemType File X16', '{N"ew"-Item -ItemType File X17}.Invoke()',
                'Write-Output a; N"ew"-Item -ItemType File X', 'Write-Output @(N"ew"-Item -ItemType File X)'):
        _denied_everywhere(ctx, cmd)
    _denied_everywhere(ctx, 'r"m" -Recurse x', "PowerShell(Remove-Item:*)")  # the joined word is an alias
    d = _engine("default", ask=(_NI,)).decide("PowerShell", {"command": "N'ew'-Item -ItemType File S5"}, None)
    ctx.check(f"an ask rule asks for the joined word, got {d.action} {d.reason!r}", d.action == "ask")


@test
def test_item6_the_joined_word_reaches_read_path_rules(ctx: Ctx):
    cwd = Path(tempfile.mkdtemp(prefix="halo-sec7ps-env-")).resolve()
    (cwd / ".env").write_text("FAKE=1\n", encoding="utf-8")
    eng = _engine("auto", deny=("Read(.env)",), cwd=cwd)
    for cmd in ('G"et"-Content .env', "g'c' .env", 'Write-Output x; Get-C"ont"ent -Raw .env',
                "Write-Output “'” ; Get-Content .env ; #'", 'Write-Output "$(Get-Content .env)"',
                "Write-Output a <# ' #> ; gc .env ; #'"):  # and the M7 spellings
        d = eng.decide("PowerShell", {"command": cmd}, None)
        ctx.check(f"{cmd!r}: deny, got {d.action} {d.reason!r}", d.action == "deny" and "Read-denied" in d.reason)
    # an empty string as the first word (`""`, and `“”` now that curly quotes are quotes) used to raise IndexError
    for cmd, want in (('"" "" ; Get-Content .env', "deny"), ("“” “” | Out-File a.txt", "allow"),
                      ("& '' ''", "allow")):
        try:
            got = eng.decide("PowerShell", {"command": cmd}, None).action
        except IndexError as e:
            got = f"IndexError {e}"
        ctx.check(f"{cmd!r}: {want}, got {got}", got == want)
    ctx.check("a file the rule does not name is still allowed",
              eng.decide("PowerShell", {"command": 'G"et"-Content a.txt'}, None).action == "allow")


@test
def test_item6_a_doubled_quote_inside_a_quoted_part_stays_a_quote(ctx: Ctx):
    # PowerShell 5.1 reads N'e''w'-Item as Ne'w-Item (no such command): not New-Item.
    _as_on_the_tag(ctx, "N'e''w'-Item -ItemType File X9")
    from halo_harness import perm_ps
    ctx.check("unescape_head joins N'e''w'-Item as Ne'w-Item",
              perm_ps.unescape_head("N'e''w'-Item x") == "Ne'w-Item x")
    ctx.check("a word without quotes or backticks is returned unchanged",
              perm_ps.unescape_head("New-Item -Name 'a b'") == "New-Item -Name 'a b'")


@test
def test_m7_a_subexpression_inside_a_double_quoted_string_is_read(ctx: Ctx):
    for cmd in ('Write-Output "$(New-Item -ItemType File S1)"',
                'Write-Output "`$(x) $(New-Item -ItemType File X12)"',
                'Write-Output "a $("b" + (New-Item -ItemType File X))"',
                'Write-Output @"\n$(New-Item -ItemType File X13)\n"@'):
        _denied_everywhere(ctx, cmd)
    for cmd in ('Write-Output "`$(New-Item -ItemType File X)"', "Write-Output '$(New-Item -ItemType File X)'",
                "Write-Output @'\n$(New-Item -ItemType File X)\n'@"):
        _as_on_the_tag(ctx, cmd)  # an escaped `$`, a single-quoted string: no subexpression


@test
def test_m7_curly_quotes_are_read_as_quotes(ctx: Ctx):
    for cmd in ("Write-Output “'” ; New-Item -ItemType File S2 ; #'",
                "Write-Output ‘\"’ ; New-Item -ItemType File X ; #\"",
                "Write-Output “a” ; N“ew”-Item -ItemType File X14"):
        _denied_everywhere(ctx, cmd)


@test
def test_m7_comments_holding_a_quote_do_not_hide_the_next_statement(ctx: Ctx):
    for cmd in ("Write-Output a <# ' #> ; New-Item -ItemType File S13 ; #'",
                "Write-Output a # '\nNew-Item -ItemType File X10",
                "Write-Output a;#'\nNew-Item -ItemType File X11",
                "Write-Output a <# \" #> ; New-Item -ItemType File X ; #\""):
        _denied_everywhere(ctx, cmd)


@test
def test_m7_a_string_opened_straight_and_closed_curly(ctx: Ctx):
    _denied_everywhere(ctx, 'Write-Output "a” ; New-Item -ItemType File S15 ; #"')
    _denied_everywhere(ctx, "Write-Output 'a’ ; New-Item -ItemType File X ; #'")


@test
def test_ordinary_lines_are_decided_as_before(ctx: Ctx):
    for cmd in ('Write-Output "it is $(Get-Date)"', "Get-ChildItem <# inline #> -Force", 'Write-Host "Tab`there"',
                "Get-ChildItem | Where-Object { $_.Name -like '*.tmp' }", "# a comment", "git commit -m \"it`'s\"",
                "Write-Output “hello”", "Write-Output 'New-Item x'", 'Write-Output "New-Item x"'):
        _as_on_the_tag(ctx, cmd)
    eng = _engine("default", allow=("PowerShell(Get-ChildItem:*)",))
    ctx.check("an allow rule still allows its command",
              eng.decide("PowerShell", {"command": "Get-ChildItem <# inline #> -Force"}, None).action == "allow")
    # what the tag denied stays denied (an over-read is kept: every reading only adds candidates)
    _denied_everywhere(ctx, "Write-Output “a ; New-Item x”")


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
