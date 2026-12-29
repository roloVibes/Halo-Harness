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
Round four (PS-allow): an allow rule was matched against the whole line, so `PowerShell(Get-ChildItem:*)` allowed
`Get-ChildItem | Remove-Item -Recurse`. It now allows a line only when every command of it (each statement and
pipeline element, each command inside `( )`, `$( )`, `@( )` and `{ }`) has an allow rule or is an expression that
runs no command; a line of one command is decided as on 3.6.0.45. The card's suggestion is one rule per command, or
one exact rule for the line when such rules cannot cover it.
Round five (PS-rest) and after: a method call in a command's arguments is not covered by the command's allow rule;
a command PowerShell runs as its own statement (after a keyword's block, a lone carriage return, a `--%` line, in an
assignment, as a `foreach`'s source, after `return`) meets deny, ask, Read and Edit rules. Each line of those tests
was read by PowerShell 5.1's own parser first (nothing run).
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


# ---- round four (PS-allow): an allow rule covers a PowerShell line only when it covers every command of it ----
_R = lambda *names: tuple(f"PowerShell({n}:*)" for n in names)  # noqa: E731
_GCI, _WO = "Get-ChildItem", "Write-Output"


def _asked(ctx: Ctx, cmd: str, allow: tuple) -> None:
    """Asked in default and acceptEdits, refused in dontAsk: no allow rule covers every command of the line."""
    for mode, want in (("default", "ask"), ("acceptEdits", "ask"), ("dontAsk", "deny")):
        d = _engine(mode, allow=allow).decide("PowerShell", {"command": cmd}, None)
        ctx.check(f"{mode}: {cmd!r} under {allow} -> {want}, got {d.action} {d.reason!r}", d.action == want)


def _allowed(ctx: Ctx, cmd: str, allow: tuple) -> None:
    for mode in ("default", "acceptEdits", "dontAsk"):
        d = _engine(mode, allow=allow).decide("PowerShell", {"command": cmd}, None)
        ctx.check(f"{mode}: {cmd!r} under {allow} -> allow, got {d.action} {d.reason!r}",
                  d.action == "allow" and d.reason == "allowed by an explicit PowerShell rule")


@test
def test_r4_the_shown_lines_need_a_rule_for_every_command(ctx: Ctx):
    for cmd in ("Write-Output a; New-Item x", 'Write-Output "$(New-Item x)"', "Write-Output $(New-Item x)",
                "Write-Output (New-Item x)", "Write-Output @(New-Item x)", 'Write-Output "a $(Remove-Item x) b"',
                'Write-Output @"\n$(Remove-Item x)\n"@'):
        _asked(ctx, cmd, _R(_WO))
    for cmd in ("Get-ChildItem | Remove-Item -Recurse", "Get-ChildItem . ; Remove-Item -Recurse build",
                "Get-ChildItem\nRemove-Item x", "Get-ChildItem . && Remove-Item x", "Get-ChildItem . || Remove-Item x",
                "Get-ChildItem . & Remove-Item x", "Get-ChildItem `\n -Force; Remove-Item x"):
        _asked(ctx, cmd, _R(_GCI))
    _allowed(ctx, "Get-ChildItem . ; Remove-Item -Recurse build", _R(_GCI, "Remove-Item"))
    for cmd in ("Get-ChildItem | Where-Object { Remove-Item x; $true }", "Get-ChildItem | Where-Object { $_.Delete() }"):
        _asked(ctx, cmd, _R(_GCI, "Where-Object"))
    _asked(ctx, "Get-ChildItem | ForEach-Object { Remove-Item $_ }", _R(_GCI, "ForEach-Object"))
    _allowed(ctx, "Get-ChildItem | ForEach-Object { Remove-Item $_ }", _R(_GCI, "ForEach-Object", "Remove-Item"))
    _allowed(ctx, "Write-Output @'\n$(Remove-Item x)\n'@", _R(_WO))  # a here-string that does not expand: text
    _allowed(ctx, "Write-Output '$(Remove-Item x)'", _R(_WO))


@test
def test_r4_everyday_lines_are_allowed_when_each_cmdlet_has_a_rule(ctx: Ctx):
    for cmd, names in (
            ("Get-ChildItem -Recurse | Where-Object { $_.Length -gt 1mb } | Sort-Object Length -Descending | "
             "Select-Object -First 10", (_GCI, "Where-Object", "Sort-Object", "Select-Object")),
            ("Get-ChildItem | ForEach-Object { $_.FullName }", (_GCI, "ForEach-Object")),
            ("Get-ChildItem | Where-Object { $_.Name -like '*.py' -and -not $_.PSIsContainer }", (_GCI, "Where-Object")),
            ("Get-ChildItem | Select-Object Name, @{n='MB';e={$_.Length/1mb}}", (_GCI, "Select-Object")),
            ('Get-ChildItem -Recurse | Select-String "TODO"', (_GCI, "Select-String")),
            ("Get-Content a.txt | Select-Object -First 5", ("Get-Content", "Select-Object")),
            ("Get-ChildItem src, tests -Filter *.py", (_GCI,)), ('Get-ChildItem "C:\\Program Files"', (_GCI,)),
            ("Get-ChildItem 'it''s here'", (_GCI,)), ('Write-Output "total: $($items.Count)"', (_WO,)),
            ("Write-Output $env:PATH", (_WO,)), ("Get-ChildItem (Join-Path $PWD 'src')", (_GCI, "Join-Path")),
            ("Get-Content (Resolve-Path a.txt)", ("Get-Content", "Resolve-Path"))):
        _allowed(ctx, cmd, _R(*names))
    _asked(ctx, "Get-ChildItem (Join-Path $PWD 'src')", _R(_GCI))
    _asked(ctx, "Get-Content (Resolve-Path a.txt)", _R("Get-Content"))


@test
def test_r4_a_single_command_is_decided_as_on_the_tag(ctx: Ctx):
    for cmd, allow in (("Get-ChildItem -Recurse -Filter *.ps1", _R(_GCI)), ("ls -Force", _R(_GCI)),
                       ("Get-ChildItem <# inline #> -Force", _R(_GCI)), ("Get-ChildItem # it's mine", _R(_GCI)),
                       ('& "C:\\Program Files\\Git\\bin\\git.exe" status', ("PowerShell(&:*)",)),
                       ("Get-ChildItem -Path . `\n  -Recurse `\n  -Filter *.py", _R(_GCI)),
                       ('powershell -Command "Remove-Item x"', _R("powershell")),  # its payload: its own rule's
                       ('cmd /c "del x & dir"', _R("cmd")), ("Invoke-Expression 'Remove-Item x'", _R("Invoke-Expression")),
                       ("git stash show -p stash@{0}", _R("git")), ("npm i lodash@4 --save", _R("npm")),
                       ("git log --pretty=format:'%h %s' -5", _R("git"))):
        _allowed(ctx, cmd, allow)
    _asked(ctx, "Get-ChildItem;", _R(_GCI))  # the tag asked: no space after the name


@test
def test_r4_what_the_reader_cannot_place_is_asked(ctx: Ctx):
    every = _R(_GCI, "Remove-Item", "Write-Output", "Select-Object")
    for cmd in ("Get-ChildItem . ; & $x", "Get-ChildItem . ; & 'Remove-Item' x", "Get-ChildItem . ; . $x",
                "Get-ChildItem . ; & (Get-ChildItem x)", "Get-ChildItem . ; R`emove-Item x",
                'Get-ChildItem . ; R"emove"-Item x', "Get-ChildItem | Write-Output 'abc",
                "Get-ChildItem | Write-Output (Remove-Item x", "Get-ChildItem | Write-Output { x",
                "Get-ChildItem | Write-Output " + "(" * 17 + "1" + ")" * 17):
        _asked(ctx, cmd, every)
    _allowed(ctx, "Get-ChildItem | Write-Output " + "(" * 15 + "1" + ")" * 15, every)
    # curly quotes are quotes, a comment is a comment: neither hides a command from the allow side
    _asked(ctx, 'Write-Output "a” ; Remove-Item x ; “b"', _R(_WO))
    _asked(ctx, "Get-ChildItem # it's\nRemove-Item x # '", _R(_GCI))
    _allowed(ctx, "Write-Output “a; Remove-Item x”", _R(_WO))
    # a lone carriage return is a line break (it also ends a `#` comment and a here-string's line); `--%` makes the
    # rest of its line text, so a quote or a backtick there does not reach past the line break
    for cmd in ("Get-ChildItem .\rRemove-Item x", "Get-ChildItem . # c\rRemove-Item x",
                'Write-Output @"\rx\r"@\rRemove-Item y\n"@ #"', 'Write-Output a --% "b\nRemove-Item x\n# "',
                "Write-Output a --% `\nRemove-Item x", "Write-Output (1)#'\nRemove-Item x\n#'",
                'Write-Output a --% "b | Remove-Item y #"'):
        _asked(ctx, cmd, _R(_WO, _GCI))
    # after a keyword's block or condition PowerShell runs the next statement with no separator between them
    kw = _R("if", "foreach", "function", "try", "Test-Path", "Get-Content", "Write-Output", "f")
    for cmd in ("if ($true) { 'a' } Remove-Item x", "if ($true) { 'a' }Remove-Item x",
                "if ($true) { 'a' } <# c #> Remove-Item x", "foreach ($i in 1) { $i } Remove-Item x",
                "function f { 'a' } Remove-Item x", "try { 'a' } catch { $_ } finally { 'b' } Remove-Item x"):
        _asked(ctx, cmd, kw)
    for cmd in ("if (Test-Path .env) { Get-Content .env } elseif ($x) { 1 } else { Write-Output none }",
                "try { Get-Content a } catch [System.IO.IOException] { $_ } finally { 'b' }",
                "function f { 'a' }; f"):
        _allowed(ctx, cmd, kw)
    for cmd in ("Write-Output https://example.com/page#part -NoEnumerate 'x'", "Write-Output a --% b c",
                "Get-ChildItem .\r\n", 'Write-Output https://example.com/?a=#b -NoEnumerate "x"',
                'Write-Output x --% /grant "Users:(F)"'):
        _allowed(ctx, cmd, _R(_WO, _GCI))
    # an expression runs no command; an assignment, a method call, a .NET call and a redirection are not one
    _allowed(ctx, "Get-ChildItem . ; $true; 1..3; $env:PATH -split ';'; $a[0].Name", _R(_GCI))
    for cmd in ("Get-ChildItem . ; $x = 1", "Get-ChildItem . ; ${C:\\t\\f} = 'x'", "Get-ChildItem . ; $x.Delete()",
                "Get-ChildItem . ; [IO.File]::Delete('x')", "Get-ChildItem . ; $x > f.txt", "Get-ChildItem . ; $i++",
                "Get-ChildItem | Select-Object @{n=[IO.File]::Delete('x')}"):
        _asked(ctx, cmd, every)
    _asked(ctx, "Get-ChildItem | Select-Object @{n={Remove-Item x}}", _R(_GCI, "Select-Object"))
    _allowed(ctx, "Get-ChildItem | Select-Object @{n={Remove-Item x}}", _R(_GCI, "Select-Object", "Remove-Item"))


@test
def test_r4_kept_as_on_the_tag(ctx: Ctx):
    line = "Get-ChildItem | Remove-Item x"
    _allowed(ctx, line, ("PowerShell(Get-ChildItem | Remove-Item x)",))  # an exact rule names this very line
    _allowed(ctx, line, ("PowerShell",))
    for mode in ("auto", "bypassPermissions"):
        ctx.check(f"{mode} allows", _engine(mode, allow=_R(_GCI)).decide("PowerShell", {"command": line}, None).action
                  == "allow")
    ctx.check("plan mode refuses", _engine("plan", allow=_R(_GCI)).decide("PowerShell", {"command": line}, None).action
              == "deny")
    d = _engine("default", deny=_R("Remove-Item"), allow=_R(_GCI, "Remove-Item")).decide(
        "PowerShell", {"command": line}, None)
    ctx.check(f"a deny rule still wins, got {d.action}", d.action == "deny")


# every everyday line of the brief and of the fixer's own list: the card's suggestion, saved, allows the line
_EVERYDAY = (
    "Get-ChildItem -Recurse | Where-Object { $_.Length -gt 1mb } | Sort-Object Length -Descending | Select-Object -First 10",
    "Get-ChildItem | ForEach-Object { $_.FullName }",
    "Get-ChildItem | Where-Object { $_.Name -like '*.py' -and -not $_.PSIsContainer }",
    "Get-ChildItem | Select-Object Name, @{n='MB';e={$_.Length/1mb}}", 'Get-ChildItem -Recurse | Select-String "TODO"',
    "Get-Content a.txt | Select-Object -First 5", "Get-ChildItem src, tests -Filter *.py",
    'Get-ChildItem "C:\\Program Files"', "Get-ChildItem 'it''s here'", 'Write-Output "total: $($items.Count)"',
    "Write-Output $env:PATH", "Get-ChildItem (Join-Path $PWD 'src')", "Get-Content (Resolve-Path a.txt)",
    "Get-ChildItem -Recurse -Filter *.log | Where-Object { $_.LastWriteTime -lt (Get-Date).AddDays(-7) }",
    "Get-ChildItem *.txt | ForEach-Object { $_.Name.ToUpper() }",
    "Get-ChildItem | Select-Object Name, @{Name='KB'; Expression={[math]::Round($_.Length / 1kb, 2)}}",
    "Get-Process | Sort-Object CPU -Descending | Select-Object -First 5 Name, CPU",
    "Get-ChildItem -Recurse -File | Measure-Object -Property Length -Sum", 'Select-String -Path *.py -Pattern "import os"',
    'Get-Content log.txt | Select-String "ERROR" | Select-Object -Last 20',
    "Get-Content package.json | ConvertFrom-Json | Select-Object name, version", "Test-Path .\\node_modules",
    "if (Test-Path .env) { Get-Content .env }", "Get-ChildItem (Join-Path $PWD 'src') -Filter *.py",
    "Join-Path $env:USERPROFILE '.config'", "git status --short", 'git log --oneline -10 | Select-String "fix"',
    "npm run build 2>&1 | Select-Object -Last 30", "npm test; git status", "Write-Output $env:PATH.Split(';')",
    "[math]::Round(1.2345, 2)", "$env:USERNAME", "(Get-Content data.csv).Count",
    "Get-ChildItem | Sort-Object LastWriteTime | Select-Object -Last 1 | ForEach-Object { $_.FullName }",
    "Get-Content .\\src\\app.py | Measure-Object -Line", "Get-ChildItem -Directory | Where-Object Name -like 'test*'",
    'Write-Output "$($env:USERNAME) on $env:COMPUTERNAME"',
    "Get-ChildItem *.md | ForEach-Object { Get-Content $_ | Measure-Object -Word }")
# asked whatever the card suggests: an exact rule for these would hold ", " (where the card's answer is split)
_ASKED_WHATEVER = ("Get-ChildItem | Select-Object Name, @{Name='KB'; Expression={[math]::Round($_.Length / 1kb, 2)}}",)


@test
def test_r4_the_cards_suggestion_covers_the_line(ctx: Ctx):
    probe = _engine("default")
    for cmd in _EVERYDAY:
        text = probe.suggest_rule("PowerShell", {"command": cmd})
        rules = tuple(r.strip() for r in (text or "").split(", ") if r.strip())  # as the card stores it (tui/app.py)
        got = _engine("default", allow=rules).decide("PowerShell", {"command": cmd}, None).action
        want = "ask" if cmd in _ASKED_WHATEVER else "allow"
        ctx.check(f"{cmd!r}: suggested {text!r}, saved it decides {got}, want {want}", got == want)
    sug = lambda c: probe.suggest_rule("PowerShell", {"command": c})  # noqa: E731
    ctx.check("one rule per command, in order, no repeats",
              sug('Get-ChildItem -Recurse | Select-String "TODO" | Select-String x') ==
              "PowerShell(Get-ChildItem:*), PowerShell(Select-String:*)")
    ctx.check("a single command keeps the tag's suggestion", sug("ls -Force") == "PowerShell(Get-ChildItem:*)"
              and sug('& "C:\\x\\git.exe" status') == "PowerShell(&:*)")
    got = sug("Get-ChildItem | Where-Object { $_.Delete() }")
    ctx.check(f"a method call: one exact rule for the line, got {got!r}",
              got == "PowerShell(Get-ChildItem | Where-Object { $_.Delete\\(\\) })")
    line = "Get-ChildItem *.py | ForEach-Object { $_.Name.ToUpper() }"
    ctx.check(f"a star in an exact rule is a star, got {sug(line)!r}",
              sug(line) == "PowerShell(Get-ChildItem \\*.py | ForEach-Object { $_.Name.ToUpper\\(\\) })")
    import json
    from halo_harness import permissions as P
    for cmd in (line, "(Get-Content data.csv).Count", 'Get-ChildItem -Recurse | Select-String "TODO"'):
        text = sug(cmd)  # stored as the card stores it: learned by the session, and written to settings.local.json
        live = _engine("default")
        for r in text.split(", "):
            live.add_session_allow_rule(r.strip())
        got = live.decide("PowerShell", {"command": cmd}, None).action
        ctx.check(f"{cmd!r}: learned by the session, {got}", got == "allow")
        cwd = Path(tempfile.mkdtemp(prefix="halo-sec7ps-")).resolve()
        for r in text.split(", "):
            P.add_allow_rule(r.strip(), "local", cwd=cwd)
        saved = json.loads((cwd / ".claude" / "settings.local.json").read_text(encoding="utf-8"))
        saved = saved["permissions"]["allow"]
        got = _engine("default", allow=tuple(saved), cwd=cwd).decide("PowerShell", {"command": cmd}, None).action
        ctx.check(f"{cmd!r}: read back from the file {saved}, {got}", got == "allow")


# ---- round five (PS-rest) item 1: PowerShell evaluates a method call written in a command's arguments ----
# Each line below was read by PowerShell 5.1's own parser (Parser.ParseInput, nothing run): the first list holds a
# method call (an InvokeMemberExpressionAst) in an argument of the command; the second holds none.
_ARG_CALLS = ("Write-Output $ExecutionContext.InvokeCommand.InvokeScript('New-Item x')", "Write-Output $x.Delete()",
              "Write-Output $t::Delete('x')", "Write-Output $env:PATH.Split(';')", "Write-Output $x.P.M()",
              "Write-Output $x[0].M()", "Write-Output (Get-Date).AddDays(1)", 'Write-Output "a".ToUpper()',
              "Write-Output 'a'.ToUpper()", "Write-Output @(1,2).Contains(1)", "Write-Output $(1).ToString()",
              "Write-Output @{a=1}.ContainsKey('a')", "Write-Output ${x}.M()", "Write-Output $x.'M'()",
              "Write-Output $x.$m()", "Write-Output -Name:$x.M()", "Write-Output -Name $x.M()", "Write-Output 1,$x.M()",
              "Write-Output $x.M{1}", "Write-Output $x::M{1}", "Write-Output $x.('M')()", "Write-Output $x[0, 1].M()",
              "Write-Output $a[$x.M()]", "Write-Output {1}.Invoke()", "Write-Output $x.M()--% a",
              "Write-Output $x -f $y.M()", "Write-Output $_.M()")
_NO_ARG_CALLS = ("Write-Output $x.Name", "Write-Output $env:PATH", 'Write-Output "total: $($items.Count)"',
                 "Write-Output [IO.File]::Delete('x')", "Write-Output a.b(1)", "Write-Output C:\\x.y(1)",
                 "Write-Output $PSScriptRoot\\x.ps1(1)", "Write-Output $x.M<#c#>(1)", "Write-Output $x.M[0](1)",
                 "Write-Output a --% $x.M()", "Write-Output $x.M@(1)", "Write-Output -Name:$x.Name",
                 'Write-Output "$x.M()"', "Write-Output a,b.c(1)", "Write-Output $x.a-b(1)")


@test
def test_r5_a_method_call_in_a_commands_arguments_is_asked(ctx: Ctx):
    for cmd in _ARG_CALLS:
        _asked(ctx, cmd, _R(_WO))
    _asked(ctx, "Get-ChildItem $x.Delete()", _R(_GCI))
    _asked(ctx, "Get-ChildItem | Select-Object $x.Delete()", _R(_GCI, "Select-Object"))
    _asked(ctx, "Get-ChildItem | ForEach-Object { Write-Output $_.Delete() }", _R(_GCI, "ForEach-Object", _WO))
    _asked(ctx, "& git $x.M()", _R("&", "git"))
    _asked(ctx, "git commit -m $msg.Trim()", _R("git"))


@test
def test_r5_no_method_call_in_the_arguments_stays_allowed(ctx: Ctx):
    for cmd in _NO_ARG_CALLS:
        _allowed(ctx, cmd, _R(_WO))
    _allowed(ctx, 'Get-ChildItem "C:\\Program Files"', _R(_GCI))
    _allowed(ctx, "Get-ChildItem | Select-Object $x.Name", _R(_GCI, "Select-Object"))


@test
def test_r5_a_method_call_line_keeps_what_the_tag_kept(ctx: Ctx):
    line = "Write-Output $x.Delete()"
    _allowed(ctx, line, ("PowerShell(Write-Output $x.Delete\\(\\))",))  # an exact rule names this very line
    _allowed(ctx, line, ("PowerShell",))
    for mode in ("auto", "bypassPermissions"):
        ctx.check(f"{mode} allows", _engine(mode, allow=_R(_WO)).decide("PowerShell", {"command": line}, None).action
                  == "allow")
    ctx.check("plan mode refuses", _engine("plan", allow=_R(_WO)).decide("PowerShell", {"command": line}, None).action
              == "deny")
    d = _engine("default", deny=_R(_WO), allow=_R(_WO)).decide("PowerShell", {"command": line}, None)
    ctx.check(f"a deny rule still wins, got {d.action}", d.action == "deny")
    d = _engine("default", ask=_R(_WO), allow=_R(_WO)).decide("PowerShell", {"command": line}, None)
    ctx.check(f"an ask rule still asks, got {d.action}", d.action == "ask")
    probe = _engine("default")
    for cmd in ("Write-Output $x.Delete()", "Write-Output $ExecutionContext.InvokeCommand.InvokeScript('New-Item x')",
                "Get-ChildItem | Select-Object $x.Delete()", "Write-Output $env:PATH.Split(';')"):
        text = probe.suggest_rule("PowerShell", {"command": cmd})
        ctx.check(f"{cmd!r}: the card offers one exact rule for the line, got {text!r}",
                  bool(text) and ", " not in text and not text.endswith(":*)"))
        got = _engine("default", allow=(text,)).decide("PowerShell", {"command": cmd}, None).action
        ctx.check(f"{cmd!r}: with only that rule the line is allowed, got {got}", got == "allow")


# ---- round five (PS-rest) item 2: what PowerShell runs as a command of the line meets deny, ask, Read and Edit ----
# rules. Each line below was read by PowerShell 5.1's parser (nothing run): it lists the cmdlet as a command of the
# line, with no parse error.
_RI, _RD, _ED = "PowerShell(Remove-Item:*)", "Read(.env)", "Edit(.env)"
_CR, _LF = "\r", "\n"
_RUNS_RI = ("if ($true) { 'a' } Remove-Item x", "function f { 'a' } Remove-Item x",
            "foreach ($i in 1) { 'a' } Remove-Item x", "try { 'a' } catch { } Remove-Item x",
            "while ($false) { } Remove-Item x", "do { } while ($false) Remove-Item x",
            "switch (1) { 1 { 'a' } } Remove-Item x", "Get-ChildItem\rRemove-Item x", "# c\rRemove-Item x",
            'Write-Output --% "b\nRemove-Item x',
            # the same mistake, also seen by the parser: after `else`, `elseif`, `finally`, `for`, an assignment of a
            # keyword's statement, a loop label, `filter`, `class`, `enum`, `trap`, `data` and a `param( )` block
            "if ($true) { 'a' } else { 'b' } Remove-Item x", "if ($true) { 'a' } elseif ($false) { 'b' } Remove-Item x",
            "try { 'a' } finally { 'c' } Remove-Item x", "for ($i = 0; $i -lt 1; $i++) { 'a' } Remove-Item x",
            "$x = if ($true) { 1 } Remove-Item x", "$x = switch (1) { 1 { 'a' } } Remove-Item x",
            "$x += if ($true) { 1 } Remove-Item x", "[int]$x = if ($true) { 1 } Remove-Item x",
            "$a.b = if ($true) { 1 } Remove-Item x", "$a = $b = if ($true) { 1 } Remove-Item x",
            "${x} = foreach ($i in 1) { $i } Remove-Item x", "$a[0] = do { } while ($false) Remove-Item x",
            ":outer foreach ($i in 1) { } Remove-Item x", "filter g { $_ } Remove-Item x", "class C { } Remove-Item x",
            "enum E { A } Remove-Item x", "trap { } Remove-Item x", "data { 'a' } Remove-Item x",
            "param($a) Remove-Item x", "[CmdletBinding()]param() Remove-Item x",
            "if ($true) { 'a' } # c\rRemove-Item x", "Write-Output a --% 'b\rRemove-Item x",
            "& { if ($true) { 1 } Remove-Item x }", "Write-Output $(if ($true) { 1 } Remove-Item x)",
            "if ($true) { 'a' } Remove-Item x --% \"", "powershell -Command \"if ($true) { 'a' } Remove-Item x\"",
            # what is assigned is run too, and so is the value of a hashtable entry (the tag missed these as well)
            "$x = Remove-Item y", "$x=Remove-Item y", "$a = $b = Remove-Item y", "[string]$x = Remove-Item y",
            "$h['k'] = Remove-Item y", "$x += Remove-Item y", "$x = & 'Remove-Item' y", "& { $x = Remove-Item y }",
            "if ($x = Remove-Item y) { 1 }", "$env:X = Remove-Item y", "${x} = Remove-Item y", "$x.y = Remove-Item z",
            "Select-Object @{n=Remove-Item x}", "$h = @{ a = Remove-Item x; b = 2 }", "$h = @{ 'a b' = Remove-Item x }",
            "$h = @{\n a = Remove-Item x\n}")
_RUNS_RD = ("if ($true) { 'a' } Get-Content .env", "function f { 'a' } Get-Content .env", "Get-ChildItem\rGet-Content .env",
            "$x = if ($true) { 1 } Get-Content .env", "param($a) Get-Content .env",
            'Write-Output --% "b\nGet-Content .env', "$c = Get-Content .env", "$h = @{ a = Get-Content .env }")


@test
def test_r5_a_command_powershell_runs_as_its_own_statement_meets_deny_and_ask_rules(ctx: Ctx):
    for cmd in _RUNS_RI:
        for mode in ("auto", "default", "plan"):
            d = _engine(mode, deny=(_RI,)).decide("PowerShell", {"command": cmd}, None)
            ctx.check(f"{mode}: {cmd!r} is denied by {_RI}, got {d.action} {d.reason!r}",
                      d.action == "deny" and d.reason == f"denied by rule {_RI!r}")
        d = _engine("auto", ask=(_RI,)).decide("PowerShell", {"command": cmd}, None)
        ctx.check(f"auto: {cmd!r} is asked by {_RI}, got {d.action} {d.reason!r}",
                  d.action == "ask" and d.reason == f"matched ask rule {_RI!r}")


@test
def test_r5_such_a_statement_meets_read_and_edit_rules(ctx: Ctx):
    for cmd in _RUNS_RD:
        for mode in ("auto", "default", "plan"):
            d = _engine(mode, deny=(_RD,)).decide("PowerShell", {"command": cmd}, None)
            ctx.check(f"{mode}: {cmd!r} is denied by {_RD}, got {d.action} {d.reason!r}",
                      d.action == "deny" and d.reason.startswith(f"denied by rule {_RD!r}"))
        d = _engine("auto", ask=(_RD,)).decide("PowerShell", {"command": cmd}, None)
        ctx.check(f"auto: {cmd!r} is asked by {_RD}, got {d.action}", d.action == "ask")
    for cmd in ("if ($true) { 'a' } Set-Content .env x", "function f { } Set-Content .env x",
                "Get-ChildItem\rSet-Content .env x", "$c = Set-Content .env x"):
        d = _engine("auto", deny=(_ED,)).decide("PowerShell", {"command": cmd}, None)
        ctx.check(f"auto: {cmd!r} is denied by {_ED}, got {d.action} {d.reason!r}",
                  d.action == "deny" and d.reason.startswith(f"denied by rule {_ED!r}"))
    # a folder changed by an earlier statement is still the folder of the later one
    d = _engine("auto", deny=(_RD,)).decide("PowerShell", {"command": "Set-Location sub; if ($true) { 1 } Get-Content "
                                                                        "..\\.env"}, None)
    ctx.check(f"after Set-Location, `..\\.env` is the project's .env, got {d.action}", d.action == "deny")


# decided as on 3.6.0.45 (the tag's code was asked: allowed in auto under each rule, asked in default; the last two
# are denied by the Remove-Item rule there and stay denied)
_NOT_RUN = ("Get-ChildItem | Where-Object { $_.Name -like '*.py' }", "Get-ChildItem | ForEach-Object { $_.FullName }",
            "if (Test-Path a.txt) { Get-Content a.txt }", "if (Test-Path a.txt) { Get-Content a.txt } else { 'none' }",
            "function Show-It { Get-ChildItem }", 'Write-Output "Remove-Item is a cmdlet"', "Write-Output 'Get-Content .env'",
            "git commit -m @'\nRemove-Item is fixed\n'@", 'git commit -m @"\nRemove-Item is fixed\n"@',
            "git commit -m @'\r\nRemove-Item is fixed\r\nGet-Content .env\r\n'@",
            "git commit -m @'\nGet-Content .env is read\n'@",
            "Get-ChildItem | Where-Object { $_.Name } Remove-Item x", "Write-Output (1) Remove-Item x",
            "Get-ChildItem | foreach { $_ } Remove-Item x", "ForEach-Object { 1 } Remove-Item x",
            "$x = 'Remove-Item y'", '$msg = "Get-Content .env"', "@{ a = 'Remove-Item x' }", "$x = $y",
            "Get-ChildItem | Select-Object Name, @{n='KB'; e={ $_.Length }}", 'Write-Output --% "a | Remove-Item x')


@test
def test_r5_lines_that_run_no_such_command_are_decided_as_on_the_tag(ctx: Ctx):
    for cmd in _NOT_RUN:
        for rule in (_RI, _RD):
            for mode, want in (("auto", "allow"), ("default", "ask")):
                d = _engine(mode, deny=(rule,)).decide("PowerShell", {"command": cmd}, None)
                ctx.check(f"{mode}: {cmd!r} under deny {rule} -> {want} as on the tag, got {d.action} {d.reason!r}",
                          d.action == want)
    for cmd in ("if ($true) { Remove-Item x }", "if ($true) { 'a' }; Remove-Item x"):
        d = _engine("auto", deny=(_RI,)).decide("PowerShell", {"command": cmd}, None)
        ctx.check(f"{cmd!r} stays denied, got {d.action}", d.action == "deny")


# ---- after round five: the same two readings in more shapes ----
# Found by holding round five against PowerShell 5.1's own parser (Parser.ParseInput, nothing run). For each line of
# the first three lists the parser gives no error and lists the cmdlet as a command of the line; for each line of
# _MORE_ARG_CALLS it lists a method call in the command's arguments. All were decided the same on 3.6.0.45.
_BT = "`"
_MORE_RUNS_RI = (
    # the command a `foreach` reads from, and the one `return`, `throw` and `exit` run
    "foreach ($i in Remove-Item x) { }", "foreach (${i} in Remove-Item x) { }", "FOREACH ($i IN Remove-Item x) { }",
    "return Remove-Item x", "throw Remove-Item x", "exit Remove-Item x", "function f { return Remove-Item x }",
    "if ($true) { return Remove-Item x }",
    # a statement after the block of `workflow` and `configuration`, of `parallel` and `sequence` inside a
    # workflow, and of `Node` inside a configuration
    "workflow w { 'a' } Remove-Item x", "workflow w { param($a) 'a' } Remove-Item x",
    "configuration C { } Remove-Item x", "configuration C { param($a) } Remove-Item x",
    "workflow w { parallel { 'a' } Remove-Item x }", "workflow w { sequence { 'a' } Remove-Item x }",
    "configuration C { Node n { } Remove-Item x }")
_MORE_RUNS_RD = ("foreach ($l in Get-Content .env) { $l }",
                 "foreach ($l in Get-Content .env | Select-Object -First 3) { $l }",
                 "function f { return Get-Content .env }", "return Get-Content .env", "throw Get-Content .env",
                 "workflow w { 'a' } Get-Content .env")
_MORE_ARG_CALLS = (
    # a redirection's target written right after the operator
    "Write-Output hi >$x.Delete()", "Write-Output hi 2>$x.Delete()", "Write-Output hi >>$x.Delete()",
    "Write-Output hi *>$x.M()", "Write-Output hi 1>$x.M()", "Write-Output hi 3>$x.M()",
    "Write-Output hi 2>&1 >$x.M()", 'Write-Output hi >"a".ToUpper()', "Write-Output hi >$x.A.B()",
    # an argument that starts right after a closing bracket or quote
    "Write-Output (1)$x.M()", 'Write-Output "a"$x.M()', "Write-Output 'a'$x.M()", "Write-Output {1}$x.M()",
    "Write-Output @(1)$x.M()", "Write-Output @{a=1}$x.M()",
    # the member's name on the next line of a continued line, or after a comment
    "Write-Output $x." + _BT + "\nDelete()", "Write-Output $x::" + _BT + "\nDelete('x')",
    "Write-Output $x." + _BT + "\rDelete()", "Write-Output $x." + _BT + "\n    Delete()",
    "Write-Output $x." + _BT + "\r\n    Delete()", "Write-Output $x[0]." + _BT + "\nDelete()",
    "Write-Output $x.A." + _BT + "\nB()", "Write-Output $x.<#c#>Delete()", "Write-Output $x::<#c#>Delete('x')")
# the parser lists no method call and no second command in these: allowed under the rule as on 3.6.0.45
_MORE_NO_ARG_CALLS = ("Write-Output hi >out.txt", "Write-Output hi >$x.Name", "Write-Output hi 2>&1",
                      'Write-Output "x >$x.M()"', "Write-Output $x::Name", "Write-Output --% $x.M()",
                      "Write-Output $x." + _BT + "\nName", "Write-Output $env:TEMP.Length",
                      "Write-Output [type]::GetType('x')", "Write-Output $x:: Delete('x')")
# the parser lists no Remove-Item and no Get-Content on .env as a command of these: decided as on 3.6.0.45
_MORE_NOT_RUN = ("Write-Output $i in Remove-Item x", "Write-Output return Remove-Item x",
                 "foreach ($f in Get-ChildItem) { $f.Name }", "foreach ($l in Get-Content notes.txt) { $l }",
                 "return 1", "throw 'Remove-Item failed'", "exit 0", "function f { return $x }", "node build.js",
                 "Write-Output 'return Get-Content .env'", "Write-Output 'foreach ($l in Get-Content .env) { }'",
                 "inlinescript { 'a' } Remove-Item x", ":outer Remove-Item x")


@test
def test_more_commands_powershell_runs_meet_deny_ask_read_and_edit_rules(ctx: Ctx):
    for cmd in _MORE_RUNS_RI:
        for mode in ("auto", "default", "plan"):
            d = _engine(mode, deny=(_RI,)).decide("PowerShell", {"command": cmd}, None)
            ctx.check(f"{mode}: {cmd!r} is denied by {_RI}, got {d.action} {d.reason!r}",
                      d.action == "deny" and d.reason == f"denied by rule {_RI!r}")
        d = _engine("auto", ask=(_RI,)).decide("PowerShell", {"command": cmd}, None)
        ctx.check(f"auto: {cmd!r} is asked by {_RI}, got {d.action} {d.reason!r}",
                  d.action == "ask" and d.reason == f"matched ask rule {_RI!r}")
    for cmd in _MORE_RUNS_RD:
        for mode in ("auto", "default", "plan"):
            d = _engine(mode, deny=(_RD,)).decide("PowerShell", {"command": cmd}, None)
            ctx.check(f"{mode}: {cmd!r} is denied by {_RD}, got {d.action} {d.reason!r}",
                      d.action == "deny" and d.reason.startswith(f"denied by rule {_RD!r}"))
        d = _engine("auto", ask=(_RD,)).decide("PowerShell", {"command": cmd}, None)
        ctx.check(f"auto: {cmd!r} is asked by {_RD}, got {d.action}", d.action == "ask")
    for cmd in ("foreach ($l in 1) { } Set-Content .env x", "workflow w { 'a' } Set-Content .env x",
                "return Set-Content .env x"):
        d = _engine("auto", deny=(_ED,)).decide("PowerShell", {"command": cmd}, None)
        ctx.check(f"auto: {cmd!r} is denied by {_ED}, got {d.action} {d.reason!r}",
                  d.action == "deny" and d.reason.startswith(f"denied by rule {_ED!r}"))


@test
def test_more_method_calls_in_a_commands_arguments_are_asked(ctx: Ctx):
    for cmd in _MORE_ARG_CALLS:
        _asked(ctx, cmd, _R(_WO))
    for cmd in _MORE_NO_ARG_CALLS:
        _allowed(ctx, cmd, _R(_WO))
    _asked(ctx, "Get-ChildItem | Select-Object Name >$x.M()", _R(_GCI, "Select-Object"))


@test
def test_more_lines_that_run_no_such_command_are_decided_as_on_the_tag(ctx: Ctx):
    for cmd in _MORE_NOT_RUN:
        for rule in (_RI, _RD):
            for mode, want in (("auto", "allow"), ("default", "ask")):
                d = _engine(mode, deny=(rule,)).decide("PowerShell", {"command": cmd}, None)
                ctx.check(f"{mode}: {cmd!r} under deny {rule} -> {want} as on the tag, got {d.action} {d.reason!r}",
                          d.action == want)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
