"""tests.test_security_round8e_break -- 3.6.0.48, the breaker of tree E (batches E1, E2).

Each test is one way past a fix of this round, or one decision the round changed without saying so. Every test here
FAILS on the tree's code as the breaker found it (commit 9d868d14); the second fixer makes the material ones pass.
All lines were first put to Windows PowerShell 5.1's own parser (Parser.ParseInput, nothing run) to confirm the
command or redirect PowerShell would run.

E1  L1071c / L1086c (a write to a target Halo cannot place)
    - a target inside a group: `Set-Content (Join-Path $d .env) x` (the `$d` is read as Set-Content's value word)
    - a splatted target: `Set-Content @p $f`, `Set-Content @p`
    - a redirect after an escaped quote: ``Write-Output `"x > $f`` (the `"` is no string to PowerShell)
E1  L1081b (a folder taken away): `Rename-Item -NewName b2 -Path build` (the named new name is taken for the item)
E1  relative word after a folder change Halo cannot follow: `Set-Location (Join-Path $PWD secret)`, and a location
    piped in (`'secret' | Set-Location`)
E1  wildcards: a set with a backward range (`[z-a]`) raises re.error instead of giving a decision
E1  L1086a: in `plan`, a write an Edit ask rule names was refused on the tag and is now asked (the report says plan
    is unchanged)
E2  O244: the `bash -c` / `wsl` text is read with PowerShell's reader, so Bash's own forms that the Bash engine holds
    (an assignment prefix, `env` / `exec` / `command` / `sudo` / `nohup` / `time`, a backslash in the name, a
    backtick substitution, `if ...; then ...; fi`) and `wsl ~ <program>` escape the rule; four shells deep escapes
E2  O238: a resource block in a configuration with an attribute (`[DscLocalConfigurationManager()] configuration`)
E2  constant names: a literal with a backtick escape (``"Ne`w"``) and a method on a literal are neither read nor asked
E2  word before a bracket: `&New-Item(x)`, `& 'New-Item'(x)`
E2  hash after an operator: `$a=1+#'` LF `(New-Item x) ; #'`
Run: python -m tests.test_security_round8e_break
"""
from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.provider_env_defaults import ensure_default_provider_credentials  # noqa: E402
ensure_default_provider_credentials()

from tests.helpers.runner import Ctx, new_registry, print_results, run_all  # noqa: E402

test, TESTS = new_registry()


def _lab() -> Path:
    lab = Path(tempfile.mkdtemp(prefix="halo-sec8e-brk-")).resolve()
    (lab / "build" / "sub").mkdir(parents=True)
    (lab / "build" / "sub" / "out.bin").write_text("x", encoding="utf-8")
    (lab / "secret").mkdir()
    (lab / "secret" / ".env").write_text("x", encoding="utf-8")
    return lab


def _engine(mode: str, cwd: Path, deny=(), ask=(), allow=()):
    from halo_harness import permissions as P
    mk = lambda rs, act: [P.parse_rule(r, source="user", base_dir=cwd, action=act) for r in rs]  # noqa: E731
    return P.PermissionEngine(mode=mode, cwd=cwd, deny_rules=mk(deny, "deny"), ask_rules=mk(ask, "ask"),
                              allow_rules=mk(allow, "allow"))


def _held(ctx: Ctx, eng, cmds, want=("deny", "ask")) -> None:
    for cmd in cmds:
        try:
            d = eng.decide("PowerShell", {"command": cmd}, None)
            got, why = d.action, d.reason
        except Exception as e:  # noqa: BLE001 -- a crash is a finding of its own
            got, why = "CRASH", repr(e)
        ctx.check(f"{eng.mode}: {cmd!r} -> one of {want}, got {got} {why!r}", got in want)


def _with_lab(fn):
    def run(ctx: Ctx):
        lab = _lab()
        try:
            fn(ctx, lab)
        finally:
            shutil.rmtree(lab, ignore_errors=True)
    run.__name__ = fn.__name__
    run.__doc__ = fn.__doc__
    return run


# ---- E1 ------------------------------------------------------------------------------------------------------------

@test
@_with_lab
def test_e1_a_write_target_inside_a_group_meets_the_edit_rule(ctx: Ctx, lab: Path):
    """L1071c: the target `(Join-Path $d .env)` is a target Halo cannot place; its `$d` is taken as the value word."""
    for mode in ("auto", "default"):
        _held(ctx, _engine(mode, lab, deny=("Edit(.env)",)), [
            "Set-Content (Join-Path $d .env) x", "Set-Content -Path (Join-Path $d .env) -Value x"], want=("deny",))
    _held(ctx, _engine("auto", lab, ask=("Edit(.env)",)), ["Set-Content (Join-Path $d .env) x"], want=("ask",))


@test
@_with_lab
def test_e1_a_splatted_write_target_meets_the_edit_rule(ctx: Ctx, lab: Path):
    """L1071c: `@p` carries the path (or `$f` after it is the path): a target Halo cannot place."""
    _held(ctx, _engine("auto", lab, deny=("Edit(.env)",)), ["Set-Content @p $f", "Set-Content @p"], want=("deny",))


@test
@_with_lab
def test_e1_a_redirect_after_an_escaped_quote_meets_the_edit_rule(ctx: Ctx, lab: Path):
    """L1071c: PowerShell reads `` `" `` as a plain character, so `> $f` redirects (its parser shows the
    FileRedirectionAst); Halo's quote scan opens a string there and takes `$f` for text."""
    _held(ctx, _engine("auto", lab, deny=("Edit(.env)",)), ['Write-Output `"x > $f', "Write-Output `'x > $f"],
          want=("deny",))


@test
@_with_lab
def test_e1_a_rename_with_its_new_name_given_first_holds_the_folder(ctx: Ctx, lab: Path):
    """L1081b: `Rename-Item -NewName b2 -Path build` takes `build` away; Halo takes `b2` for the item."""
    _held(ctx, _engine("auto", lab, deny=("Edit(build/**)",)), [
        "Rename-Item -NewName b2 -Path build", "Rename-Item -NewName b2 build", "ren -NewName b2 -LiteralPath build"],
        want=("deny",))


@test
@_with_lab
def test_e1_a_relative_word_after_set_location_on_a_group_meets_the_rule(ctx: Ctx, lab: Path):
    """extra/ps-relative-word-after-unknown-set-location: `Set-Location (Join-Path $PWD secret)` is a folder change
    Halo cannot follow, but it is read as a move into a folder named `(Join-Path`."""
    _held(ctx, _engine("auto", lab, deny=("Read(secret/**)",)), [
        "Set-Location (Join-Path $PWD secret); Get-Content .env"], want=("deny",))


@test
@_with_lab
def test_e1_a_relative_word_after_a_location_piped_in_meets_the_rule(ctx: Ctx, lab: Path):
    """extra/ps-relative-word-after-unknown-set-location: `'secret' | Set-Location` moves PowerShell's location (the
    path comes in through the pipeline); Halo keeps the old folder and checks `.env` there."""
    _held(ctx, _engine("auto", lab, deny=("Read(secret/**)",)), [
        "'secret' | Set-Location; Get-Content .env", "$d | Set-Location; Get-Content .env",
        "Get-Item secret | Push-Location; Get-Content .env"], want=("deny",))


@test
@_with_lab
def test_e1_a_wildcard_set_with_a_backward_range_gets_a_decision(ctx: Ctx, lab: Path):
    """extra/ps-glob-cap-and-no-match: `_ps_wild_rx` turns `[z-a]` into a regex set that `re` refuses: an exception
    instead of a decision (the tag's glob gave one)."""
    _held(ctx, _engine("auto", lab, deny=("Read(.env)",)), ["Get-Content [z-a].txt"], want=("allow", "ask", "deny"))
    _held(ctx, _engine("default", lab, deny=("Read(.env)",)), ["Get-Content src/[b-a]*.py"],
          want=("allow", "ask", "deny"))
    _held(ctx, _engine("auto", lab, deny=("Edit(.env)",)), ["'x' > out[9-0].txt"], want=("allow", "ask", "deny"))


@test
@_with_lab
def test_e1_plan_mode_still_refuses_a_write_an_edit_ask_rule_names(ctx: Ctx, lab: Path):
    """L1086a: in `plan` the tag refused `Set-Content .env x` under `Edit(.env)` as an ask rule (the plan ban); the
    new write-ask check now asks first, so a plan-mode write can be approved. FIX-E1 says `plan` is unchanged."""
    _held(ctx, _engine("plan", lab, ask=("Edit(.env)",)), ["Set-Content .env x", "Set-Content $f x"], want=("deny",))


# ---- E2 ------------------------------------------------------------------------------------------------------------

@test
@_with_lab
def test_e2_bash_c_text_with_an_assignment_or_a_wrapper_meets_the_rule(ctx: Ctx, lab: Path):
    """O244: the Bash engine holds these for a Bash rule on `python` (tag and tree); read from PowerShell with
    PowerShell's reader, the same text escapes `PowerShell(python:*)`."""
    _held(ctx, _engine("auto", lab, deny=("PowerShell(python:*)",)), [
        "bash -c 'FOO=1 python x'", "bash -c 'env python x'", "bash -c 'exec python x'",
        "bash -c 'command python x'", "bash -c 'sudo python x'", "bash -c 'nohup python x'",
        "bash -c 'time python x'"])


@test
@_with_lab
def test_e2_bash_c_text_with_a_backslash_in_the_name_meets_the_rule(ctx: Ctx, lab: Path):
    """O244: Bash runs `pyth\\on` as `python`; the Bash engine holds it, the PowerShell reading does not."""
    _held(ctx, _engine("auto", lab, deny=("PowerShell(python:*)",)), ["bash -c 'pyth\\on x'"])


@test
@_with_lab
def test_e2_bash_c_text_in_bash_grammar_meets_the_rule(ctx: Ctx, lab: Path):
    """O244: a backtick substitution and an `if ...; then ...; fi` are Bash's grammar, not PowerShell's."""
    _held(ctx, _engine("auto", lab, deny=("PowerShell(python:*)",)), [
        "bash -c 'echo `python x`'", "bash -c 'if true; then python x; fi'"])


@test
@_with_lab
def test_e2_wsl_home_and_wsl_wrappers_meet_the_rule(ctx: Ctx, lab: Path):
    """O244: `wsl ~ python x` runs python in the Linux home (tried on the PC with `wsl ~ echo`); `wsl FOO=1 python`
    and `wsl env python` run it through the Linux shell."""
    _held(ctx, _engine("auto", lab, deny=("PowerShell(python:*)",)), [
        "wsl ~ python x", "wsl FOO=1 python x", "wsl env python x"])


@test
@_with_lab
def test_e2_another_shell_four_deep_meets_the_rule(ctx: Ctx, lab: Path):
    """O244 (not material: the payload depth cap of `ps_candidates` is the tag's, `cmd /c` four deep escapes there
    too): past three nested shells the text is not read and nothing fails closed."""
    _held(ctx, _engine("auto", lab, deny=("PowerShell(python:*)",)), [
        "wsl bash -c \"bash -c 'bash -c python'\"", "cmd /c cmd /c cmd /c cmd /c python x"])
    # the pre-release reading: a shell started with clustered options hands its text over too (perm_words)
    _held(ctx, _engine("auto", lab, deny=("PowerShell(python:*)",)), [
        "bash -eo pipefail -c 'python x'", "bash --rcfile f -c 'python x'"], want=("deny",))
    # the pre-release reading: SECURITY.md says such a line meets the FIRST deny or ask rule, whatever it names
    _held(ctx, _engine("auto", lab, deny=("PowerShell(New-Item:*)",)), [
        "cmd /c cmd /c cmd /c cmd /c dir", "powershell -Command powershell -Command powershell -Command "
        "powershell -Command dir"], want=("deny",))
    _held(ctx, _engine("auto", lab, ask=("PowerShell(New-Item:*)",)), ["cmd /c cmd /c cmd /c cmd /c dir"],
          want=("ask",))
    d = _engine("auto", lab, deny=("PowerShell(New-Item:*)",)).decide("PowerShell", {"command": "cmd /c cmd /c dir"},
                                                                     None)
    ctx.check(f"two deep and no rule on `dir`: allowed in auto, got {d.action}", d.action == "allow")


@test
@_with_lab
def test_e2_a_resource_block_in_a_configuration_with_an_attribute_meets_the_rule(ctx: Ctx, lab: Path):
    """O238: `[DscLocalConfigurationManager()] configuration C { Settings { } Remove-Item x }`: PowerShell's parser
    gives Remove-Item a command of its own; Halo's `configuration` test needs the word at the statement's start."""
    _held(ctx, _engine("auto", lab, deny=("PowerShell(Remove-Item:*)",)), [
        "[DscLocalConfigurationManager()] configuration C { Settings { } Remove-Item x }",
        "[DscLocalConfigurationManager()]configuration C { Settings { } Remove-Item x }"])


@test
@_with_lab
def test_e2_a_constant_name_with_an_escape_in_a_literal_meets_the_rule(ctx: Ctx, lab: Path):
    """fix-A-ps/open-name-built-at-run-time: ``"Ne`w"`` is the constant `New` (`` `w `` is `w` in 5.1 and 7); the
    literal is neither read (no backtick allowed) nor asked (its quote counts as a word)."""
    _held(ctx, _engine("auto", lab, deny=("PowerShell(New-Item:*)",)), [
        '& ("Ne`w" + "-Item") x'])


@test
@_with_lab
def test_e2_a_constant_name_made_by_a_method_meets_the_rule(ctx: Ctx, lab: Path):
    """fix-A-ps/open-name-built-at-run-time: a method on literals is a constant expression with no variable and no
    command; it is neither read nor asked."""
    _held(ctx, _engine("auto", lab, deny=("PowerShell(New-Item:*)",)), [
        '& ("New_Item".Replace("_","-")) x', '& ([string]::Concat("New","-Item")) x', "& ('New-ItemZ'.TrimEnd('Z')) x"])


@test
@_with_lab
def test_e2_a_call_operator_glued_to_a_name_with_a_bracket_meets_the_rule(ctx: Ctx, lab: Path):
    """fix-A-ps/open-quoted-word-before-bracket: `&New-Item(x)` and `& 'New-Item'(x)` run New-Item (the parser
    gives a New-Item CommandAst); the spaced form needs `& ` with a space and a bare word."""
    _held(ctx, _engine("auto", lab, deny=("PowerShell(New-Item:*)",)), [
        "&New-Item(x)", "& 'New-Item'(x)", '&"New-Item"{x}'])


@test
@_with_lab
def test_e2_a_hash_after_another_operator_is_read_as_a_comment(ctx: Ctx, lab: Path):
    """fix-A-ps/open-hash-after-operator: after `+` or `*` PowerShell reads `#` as a comment and goes on to the next
    line for the operand (the parser gives the New-Item command); the quote in that comment hides it from Halo."""
    _held(ctx, _engine("auto", lab, deny=("PowerShell(New-Item:*)",)), [
        "$a=1+#'\n(New-Item x) ; #'", "$a=1*#'\n(New-Item x) ; #'"])


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
