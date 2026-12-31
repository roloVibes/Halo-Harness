"""tests.test_security_round8e1 -- 3.6.0.48, batch E1: PowerShell writes and path words against Read / Edit path rules.

L1081b  Under an Edit deny rule for a folder's files (`Edit(build/**)`), `Remove-Item -Recurse build`, `Move-Item build
        old` and `Rename-Item build b2` took the folder (and the files the rule names) away: the folder's own path is
        not a file the rule names. Halo now also holds every file and folder inside a folder such a command takes away
        (and `[IO.Directory]::Delete` / `::Move`, and a copy or move INTO a folder) against the rule.
L1086a  An Edit ASK rule (`Edit(.env)`) was not asked about for a PowerShell write to that path (`Set-Content .env x`):
        only deny rules were held against PowerShell's writers. Now the person's ask rule asks.
L1086c / L1071c / extra:ps-write-target-unplaced  A PowerShell write to a target Halo cannot place (`Set-Content $f x`)
        met no Edit rule (a read to such a word met the first Read rule); under an ask rule a workflow run's command
        consent let it run. It now meets the first Edit rule, as the Bash reading does since 3.6.0.46.
extra:ps-relative-word-after-unknown-set-location  After a `Set-Location $d` Halo cannot follow, a relative word
        (`Get-Content .ssh/id_rsa`) was not checked at all. It now meets the first rule, as in Bash.
extra:ps-glob-cap-and-no-match  A PowerShell wildcard word was checked against Python glob's first 200 matches only,
        and Python reads a wildcard otherwise than PowerShell (PowerShell 5.1's `*` also names a dot file such as
        `.env`; its `[!a]` is the set of `!` and `a`, not "not a"). Halo now reads the word as PowerShell does, and holds
        the word's literal folder when it names more than 200 files or nothing here.
Run: python -m tests.test_security_round8e1
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.provider_env_defaults import ensure_default_provider_credentials  # noqa: E402
ensure_default_provider_credentials()

from tests.helpers.runner import Ctx, SkipTest, new_registry, print_results, run_all  # noqa: E402

test, TESTS = new_registry()


def _lab() -> Path:
    return Path(tempfile.mkdtemp(prefix="halo-sec8e1-")).resolve()


def _engine(mode: str, cwd: Path, deny=(), ask=(), allow=()):
    from halo_harness import permissions as P
    mk = lambda rs, act: [P.parse_rule(r, source="user", base_dir=cwd, action=act) for r in rs]  # noqa: E731
    return P.PermissionEngine(mode=mode, cwd=cwd, deny_rules=mk(deny, "deny"), ask_rules=mk(ask, "ask"),
                              allow_rules=mk(allow, "allow"))


def _ps(eng, cmd: str):
    return eng.decide("PowerShell", {"command": cmd}, None)


def _want(ctx: Ctx, eng, cmd: str, want: str, label: str = "") -> None:
    d = _ps(eng, cmd)
    ctx.check(f"{eng.mode}{label}: {cmd!r} -> {want}, got {d.action} {d.reason!r}", d.action == want)


@test
def test_a_folder_a_command_takes_away_meets_the_edit_rules_for_its_files(ctx: Ctx):
    """L1081b: removing, moving or renaming a folder takes the files an Edit rule names away with it."""
    lab = _lab()
    try:
        (lab / "build" / "sub").mkdir(parents=True)
        (lab / "build" / "sub" / "out.bin").write_text("x", encoding="utf-8")
        (lab / "dist").mkdir()
        (lab / "dist" / "a.js").write_text("x", encoding="utf-8")
        (lab / "notes.txt").write_text("x", encoding="utf-8")
        for mode in ("auto", "default", "acceptEdits", "bypassPermissions"):
            eng = _engine(mode, lab, deny=("Edit(build/**)",))
            for cmd in ("Remove-Item -Recurse build", "Remove-Item build -Recurse -Force", "rm -r build",
                        "Move-Item build old", "mv build old", "Rename-Item build b2", "ren build b2",
                        f"Remove-Item -Recurse -Path '{lab / 'build'}'", "Set-Location dist; Remove-Item -Recurse ../build",
                        "[IO.Directory]::Delete('build', $true)", "[System.IO.Directory]::Move('build', 'old')",
                        "Move-Item notes.txt build/sub", "Copy-Item notes.txt build"):
                _want(ctx, eng, cmd, "deny")
        eng = _engine("auto", lab, deny=("Edit(build/**)",))
        for cmd in ("Remove-Item -Recurse dist", "Move-Item dist old", "Remove-Item notes.txt", "Move-Item notes.txt n2.txt",
                    "Rename-Item dist d2", "Copy-Item notes.txt dist", "[IO.Directory]::Delete('dist', $true)",
                    "Remove-Item -Recurse nothing-here"):
            _want(ctx, eng, cmd, "allow", " (no file the rule names is taken away)")
        _want(ctx, _engine("default", lab, ask=("Edit(build/**)",)), "Remove-Item -Recurse build", "ask", " ask rule")
    finally:
        shutil.rmtree(lab, ignore_errors=True)


@test
def test_an_edit_ask_rule_asks_about_a_powershell_write_to_its_path(ctx: Ctx):
    """L1086a (PowerShell half)."""
    lab = _lab()
    try:
        for mode, want in (("auto", "ask"), ("default", "ask"), ("acceptEdits", "ask"), ("dontAsk", "deny"),
                           ("bypassPermissions", "allow")):
            eng = _engine(mode, lab, ask=("Edit(.env)",), allow=("PowerShell(Set-Content:*)",))
            for cmd in ("Set-Content .env x", "Add-Content -Path .env -Value x", "'x' > .env", "Out-File .env"):
                _want(ctx, eng, cmd, want)
            d = _ps(eng, "Set-Content .env x")
            if want == "ask":
                ctx.check(f"{mode}: the ask names the person's rule, got {d.matched_rule!r} {d.reason!r}",
                          d.matched_rule is not None and d.matched_rule.raw == "Edit(.env)"
                          and d.reason == "matched ask rule 'Edit(.env)'")
        _want(ctx, _engine("auto", lab, ask=("Edit(.env)",)), "Set-Content notes.txt x", "allow", " another file")
        _want(ctx, _engine("default", lab, ask=("Edit(.env)",), allow=("PowerShell(Set-Content:*)",)),
              "Set-Content notes.txt x", "allow", " another file, allow rule")
    finally:
        shutil.rmtree(lab, ignore_errors=True)


@test
def test_a_write_to_a_target_halo_cannot_place_meets_the_first_edit_rule(ctx: Ctx):
    """L1071c / L1086c / extra:ps-write-target-unplaced."""
    lab = _lab()
    try:
        for mode in ("auto", "default", "acceptEdits", "bypassPermissions"):
            eng = _engine(mode, lab, deny=("Edit(.env)",))
            for cmd in ("Set-Content $f x", "Add-Content $f checked", "'x' > $out", "Remove-Item $tmp", "Set-Content $f $f",
                        "Set-Content -Path $f -Value x", "Set-Content -Value $v $f", "Set-Content -LiteralPath:$f x",
                        "Out-File $f", "Move-Item a.txt $dest", "Rename-Item a.txt $n",
                        '"x" > "$out"', "'a' > $o; Write-Output 'done'",
                        "Get-ChildItem | ForEach-Object { Set-Content $_.FullName x }"):
                _want(ctx, eng, cmd, "deny")
        eng = _engine("auto", lab, deny=("Edit(.env)",))
        for cmd in ("Set-Content notes.txt $x", "Set-Content -Path notes.txt -Value $v", "Get-Content $f",
                    "Set-Content -Path notes.txt $v", "Add-Content log.txt $line", "Out-File out.txt $enc",
                    'Write-Output "a > $b"', "Write-Output 'x >> $y'", "Write-Host \"n: $n > $max\"",
                    "'x' > $null", "Write-Output $x 2>&1", "Set-Content $HOME/x.txt y", "Set-Content $PWD/x.txt y"):
            _want(ctx, eng, cmd, "allow", " (nothing unplaced is written)")
        _want(ctx, _engine("auto", lab), "Set-Content $f x", "allow", " no rule")
        _want(ctx, _engine("auto", lab, ask=("Edit(secret/**)",)), "Add-Content $f checked", "ask", " ask rule")
    finally:
        shutil.rmtree(lab, ignore_errors=True)


@test
def test_a_run_consent_does_not_lift_an_ask_for_an_unplaced_powershell_write(ctx: Ctx):
    """L1086c: crew/run_consent.lift under an Edit ask rule."""
    from halo_harness.crew.run_consent import Consent, lift
    from halo_harness.permissions import Decision
    lab = _lab()
    try:
        eng = _engine("acceptEdits", lab, ask=("Edit(secret/**)",))
        g = Consent(["coder"]).grant("coder")
        session = SimpleNamespace(_run_consent=g, permission_engine=eng)
        asked = Decision("ask", "the agent's mode asks", source="mode", mode_ask=True)
        for cmd in ("Add-Content $f checked", "Set-Content secret/k x"):
            got = lift(session, "PowerShell", {"command": cmd}, None, asked)
            ctx.check(f"{cmd!r}: the ask stays, got {got.action} {got.reason!r}", got.action == "ask")
        got = lift(session, "PowerShell", {"command": "Set-Content notes.txt x"}, None, asked)
        ctx.check(f"a write elsewhere is still lifted, got {got.action}", got.action == "allow")
    finally:
        shutil.rmtree(lab, ignore_errors=True)


@test
def test_a_relative_word_after_a_folder_change_halo_cannot_follow_meets_the_first_rule(ctx: Ctx):
    """extra:ps-relative-word-after-unknown-set-location."""
    lab = _lab()
    try:
        for mode in ("auto", "default"):
            eng = _engine(mode, lab, deny=("Read(~/.ssh/**)",))
            for cmd in ("Set-Location $d; Get-Content .ssh/id_rsa", "Push-Location $d; gc .ssh/id_rsa",
                        "cd $env:SOMEWHERE; Get-Content .ssh/id_rsa"):
                _want(ctx, eng, cmd, "deny")
            eng = _engine(mode, lab, deny=("Edit(.env)",))
            _want(ctx, eng, "Set-Location $d; Set-Content .env x", "deny")
        eng = _engine("auto", lab, deny=("Read(~/.ssh/**)",))
        for cmd in ("Set-Location sub; Get-Content a.txt", "Get-Content a.txt", "Set-Location $d; Get-ChildItem"):
            _want(ctx, eng, cmd, "allow", " (a placed folder, or no reader)")
    finally:
        shutil.rmtree(lab, ignore_errors=True)


@test
def test_a_wildcard_word_is_read_as_powershell_reads_it(ctx: Ctx):
    """extra:ps-glob-cap-and-no-match: more than 200 matches, a dot file under `*`, `[!a]` as a set."""
    lab = _lab()
    try:
        (lab / "aaa").mkdir()
        for i in range(251):
            (lab / "aaa" / f"k.txt{i}").write_text("x", encoding="utf-8")
        (lab / "secret").mkdir()
        (lab / "secret" / "k.txt").write_text("s", encoding="utf-8")
        (lab / "secret" / ".env").write_text("s", encoding="utf-8")
        (lab / "secret" / "a.txt").write_text("s", encoding="utf-8")
        (lab / "pub").mkdir()
        (lab / "pub" / "a.txt").write_text("x", encoding="utf-8")
        for mode in ("auto", "default"):
            _want(ctx, _engine(mode, lab, deny=(f"Read({lab.as_posix()}/secret/**)",)), f"Get-Content {lab}/*/k.txt*",
                  "deny", " 251 files before the one")
            eng = _engine(mode, lab, deny=("Read(secret/.env)",))
            _want(ctx, eng, "Get-Content secret/*", "deny", " `*` names .env")
            _want(ctx, eng, "Get-Content secret/?env", "deny", " `?` may name the dot")
            eng = _engine(mode, lab, deny=("Read(secret/a.txt)",))
            _want(ctx, eng, "Get-Content secret/[!a].txt", "deny", " `[!a]` is a set")
            eng = _engine(mode, lab, deny=("Read(secret/**)",))
            _want(ctx, eng, "Get-Content secret/zz*", "deny", " a word that names nothing here")
            if os.name == "nt":
                _want(ctx, eng, f"Get-Content '\\\\?\\{lab}\\secret\\k.txt'", "deny", " a long path's `?`")
                _want(ctx, eng, f"Get-Content '\\\\?\\{lab}\\secret\\*'", "deny", " a long path's wildcard")
            eng = _engine(mode, lab, deny=("Edit(secret/**)",))
            _want(ctx, eng, "Remove-Item secret/*", "deny", " a writer's wildcard")
        eng = _engine("auto", lab, deny=("Read(secret/**)",))
        for cmd in ("Get-Content pub/*", "Get-Content pub/*.txt", "Get-Content aaa/k.txt1*", "Get-Content pub/zz*") + (
                (f"Get-Content '\\\\?\\{lab}\\pub\\*'",) if os.name == "nt" else ()):
            _want(ctx, eng, cmd, "allow", " (the rule's folder is not reached)")
    finally:
        shutil.rmtree(lab, ignore_errors=True)


@test
def test_the_wildcard_reading_matches_windows_powershell(ctx: Ctx):
    """Windows only: the files Halo's reading names for a wildcard word are the files PowerShell 5.1 resolves."""
    if os.name != "nt" or shutil.which("powershell.exe") is None:
        raise SkipTest("Windows PowerShell only")
    from halo_harness import permissions_ps as _pw
    lab = _lab()
    try:
        (lab / "s").mkdir()
        for name in (".env", "a.txt", "x.txt", "!b.txt", "B.md"):
            (lab / "s" / name).write_text("x", encoding="utf-8")
        for word in ("s/*", "s/?env", "s/[!a].txt", "s/[!x]*", "s/*.TXT", "s/[a-b]*", "s/b.*"):
            found, unsure = _pw._ps_glob(str(lab / word))
            ours = sorted(Path(p).name for p in found)
            out = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                                  f"Resolve-Path -Path '{lab / word}' | ForEach-Object {{ Split-Path -Leaf $_.Path }}"],
                                 capture_output=True, text=True, timeout=60, cwd=str(lab))
            theirs = sorted(x.strip() for x in out.stdout.splitlines() if x.strip())
            # PowerShell 5.1 on Windows also applies the system's own filter, whose `?` never names a `.`: there
            # Halo's reading may name more (never fewer)
            same = set(theirs) <= set(ours) if "?" in word else ours == theirs
            ctx.check(f"{word!r}: Halo reads {ours}, PowerShell resolves {theirs}", same and (unsure is None or not theirs))
    finally:
        shutil.rmtree(lab, ignore_errors=True)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
