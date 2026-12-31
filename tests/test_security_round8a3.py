"""tests.test_security_round8a3 -- 3.6.0.48, batch A3: Edit rules held against Bash writes; program names inside
another shell; rules added to a running session.

L1081a     An Edit rule for the files below a folder (`Edit(build/**)`, or `Edit(.env)` with a `.env` below) did not
           hold when the folder itself was removed (`rm -rf build`) or moved (`mv build old`): the rule was held
           against the word `build`, not against the files that go with it.
L1086a     An Edit ASK rule did not ask about a Bash write to the path it names (`echo x > .env` under ask
           `Edit(.env)`): only deny rules were held against a Bash command's write targets.
O243       From Bash, a deny or ask rule on a program's name did not see that program inside another shell's string
           (`cmd /c python ...`, `powershell -Command "python ..."`); from PowerShell it did.
O834       A bare relative path in a rule of the user settings (`Read(.env)` in ~/.claude/settings.json) was read
           against ~/.claude, not the folder Halo runs in. Claude Code reads only `/path` against the settings file's
           place; a plain `path` or `./path` is relative to the current folder.
O829       A deny or ask rule added to the running session (the card's "Yes, but always ask", a hook's addRules) did
           not reach a helper that was already running.

No model, no network, no shell process: the engine is fed the command text, the paths are a scratch layout.
"""
from __future__ import annotations

import os
import sys
import tempfile
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, new_registry, print_results, run_all

test, TESTS = new_registry()

os.environ.setdefault("BRIDGE_TEST_HOME", tempfile.mkdtemp(prefix="halo-sec8a3-home-"))

from halo_harness import permissions as P  # noqa: E402


def _rule(text: str, base: Path, action: str = "deny"):
    return P.parse_rule(text, source="user", base_dir=base, action=action)


def _eng(mode, cwd, deny=(), ask=(), allow=(), parent=None):
    return P.PermissionEngine(mode=mode, cwd=cwd, deny_rules=list(deny), ask_rules=list(ask),
                              allow_rules=list(allow), parent=parent)


def _work() -> Path:
    w = Path(tempfile.mkdtemp(prefix="sec8a3-")).resolve()
    (w / "build" / "sub").mkdir(parents=True)
    (w / "build" / "key.txt").write_text("k\n", encoding="utf-8")
    (w / "build" / "sub" / ".env").write_text("SECRET=1\n", encoding="utf-8")
    (w / "dist").mkdir()
    (w / "dist" / "a.js").write_text("x\n", encoding="utf-8")
    (w / "notes.txt").write_text("n\n", encoding="utf-8")
    return w


# ---- L1081a + fix-A-write/open-rm-rf-folder ------------------------------------------------------------------------

@test
def test_l1081_removing_or_moving_a_folder_meets_an_edit_rule_for_the_files_below_it(ctx: Ctx):
    w = _work()
    under_build = [_rule("Edit(build/**)", w)]
    for cmd in ("rm -rf build", "rm -r build", "rm -R build/", "rm --recursive build", "mv build old",
                "mv -f build old", "mv -t old build", "rm -rf .", "cd build && rm -rf sub ..", "rm -rf ./*"):
        for mode in ("default", "acceptEdits", "auto"):
            d = _eng(mode, w, under_build).decide("Bash", {"command": cmd})
            ctx.check(f"{mode}, Edit(build/**): `{cmd}` is denied, got {d.action} ({d.reason})", d.action == "deny")
    under_env = [_rule("Edit(.env)", w)]
    for cmd in ("rm -rf build", "rm -rf build/*", "mv build/sub elsewhere", "rm -fr build/sub"):
        d = _eng("auto", w, under_env).decide("Bash", {"command": cmd})
        ctx.check(f"auto, Edit(.env), a .env below: `{cmd}` is denied, got {d.action} ({d.reason})",
                  d.action == "deny")


@test
def test_l1081_what_does_not_reach_the_rule_is_decided_as_before(ctx: Ctx):
    w = _work()
    for rules, cmd in (([_rule("Edit(build/**)", w)], "rm -rf dist"),
                       ([_rule("Edit(build/**)", w)], "mv dist old"),
                       ([_rule("Edit(build/**)", w)], "rm notes.txt"),
                       ([_rule("Edit(.env)", w)], "rm -rf dist"),
                       ([_rule("Edit(.env)", w)], "mv dist old"),
                       ([_rule("Edit(.env)", w)], "rm -rf no-such-folder"),
                       ([_rule("Edit(build/**)", w)], "rm build"),  # not recursive: rm refuses a folder
                       ([], "rm -rf build")):
        d = _eng("auto", w, rules).decide("Bash", {"command": cmd})
        ctx.check(f"auto, {[r.raw for r in rules]}: `{cmd}` is allowed as on the tag, got {d.action} ({d.reason})",
                  d.action == "allow")
    d = _eng("default", w, [_rule("Edit(build/**)", w)]).decide("Bash", {"command": "rm -rf dist"})
    ctx.check(f"default: `rm -rf dist` is the mode's question as on the tag, got {d.action} {d.matched_rule}",
              d.action == "ask" and d.matched_rule is None)


@test
def test_l1081_a_link_to_a_folder_is_not_walked(ctx: Ctx):
    w = _work()
    link = w / "link"
    try:
        os.symlink(str(w / "build"), str(link), target_is_directory=True)
    except (OSError, NotImplementedError):
        ctx.check("no symbolic links here (Windows without the right): nothing to pin", True)
        return
    d = _eng("auto", w, [_rule("Edit(build/**)", w)]).decide("Bash", {"command": "rm -rf link"})
    ctx.check(f"auto: `rm -rf link` takes the link away, not build's files: allowed, got {d.action} ({d.reason})",
              d.action == "allow")


@test
def test_l1081_sibling_a_moved_folder_meets_a_read_rule_for_the_files_below_it(ctx: Ctx):
    w = _work()
    rd = [_rule("Read(build/**)", w)]
    for mode in ("default", "auto"):
        d = _eng(mode, w, rd).decide("Bash", {"command": "mv build old"})
        ctx.check(f"{mode}, Read(build/**): `mv build old` is denied, got {d.action} ({d.reason})", d.action == "deny")
    d = _eng("auto", w, rd).decide("Bash", {"command": "mv dist old"})
    ctx.check(f"auto, Read(build/**): `mv dist old` is allowed as on the tag, got {d.action}", d.action == "allow")


@test
def test_l1081_the_word_helper(ctx: Ctx):
    from halo_harness import permissions_bash_io as io
    for tokens, want in ((["rm", "-rf", "a", "b"], ["a", "b"]), (["rm", "-r", "a"], ["a"]),
                         (["rm", "--recursive", "a"], ["a"]), (["rm", "a"], []), (["rm", "-f", "a"], []),
                         (["mv", "a", "b", "c"], ["a", "b"]), (["mv", "-t", "d", "a"], ["a"]),
                         (["cp", "-r", "a", "b"], []), (["/bin/rm", "-Rf", "a"], ["a"]), (["ls", "-r", "a"], [])):
        got = io.removed_trees(tokens)
        ctx.check(f"removed_trees({tokens}) == {want}, got {got}", got == want)


# ---- L1086a --------------------------------------------------------------------------------------------------------

@test
def test_l1086_an_edit_ask_rule_asks_about_a_bash_write(ctx: Ctx):
    w = _work()
    ask = [_rule("Edit(.env)", w, "ask")]
    for mode, want in (("default", "ask"), ("acceptEdits", "ask"), ("auto", "ask"), ("plan", "ask"),
                       ("dontAsk", "deny"), ("bypassPermissions", "allow")):
        for cmd in ("echo x > .env", "printf x >> .env", "cp notes.txt .env", "tee .env < notes.txt"):
            d = _eng(mode, w, ask=ask).decide("Bash", {"command": cmd})
            ctx.check(f"{mode}: `{cmd}` under ask Edit(.env) is {want}, got {d.action} ({d.reason})",
                      d.action == want)
    allow = [_rule("Bash(echo:*)", w, "allow")]
    d = _eng("default", w, ask=ask, allow=allow).decide("Bash", {"command": "echo x > .env"})
    ctx.check(f"default with Bash(echo:*): the person's ask rule asks first, got {d.action}",
              d.action == "ask" and d.matched_rule is not None and d.matched_rule.raw == "Edit(.env)")
    d = _eng("auto", w, ask=[_rule("Edit(build/**)", w, "ask")]).decide("Bash", {"command": "rm -rf build"})
    ctx.check(f"auto: `rm -rf build` under ask Edit(build/**) asks, got {d.action}", d.action == "ask")
    p = _eng("default", w, ask=ask)
    p.print_mode = True
    d = p.decide("Bash", {"command": "echo x > .env"})
    ctx.check(f"print mode: nobody can answer, refused, got {d.action}", d.action == "deny")
    for cmd in ("echo x > notes.txt", "echo x", "cat .env", "ls"):
        d = _eng("auto", w, ask=ask).decide("Bash", {"command": cmd})
        ctx.check(f"auto: `{cmd}` writes nothing the rule names: allowed as on the tag, got {d.action}",
                  d.action == "allow")


@test
def test_l1086_consent_does_not_lift_the_ask(ctx: Ctx):
    from halo_harness.crew import run_consent
    w = _work()
    engine = _eng("default", w, ask=[_rule("Edit(.env)", w, "ask")])
    grant = types.SimpleNamespace(live=lambda: True, agent="coder")
    session = types.SimpleNamespace(_run_consent=grant, permission_engine=engine)
    tool_input = {"command": "echo x > .env"}
    d = engine.decide("Bash", tool_input)
    lifted = run_consent.lift(session, "Bash", tool_input, None, d)
    ctx.check(f"the engine asks under the rule, got {d.action}", d.action == "ask")
    ctx.check(f"consent leaves the person's own ask rule alone, got {lifted.action}", lifted.action == "ask")
    other = {"command": "echo x > notes.txt"}
    d2 = engine.decide("Bash", other)
    l2 = run_consent.lift(session, "Bash", other, None, d2)
    ctx.check(f"a write the rule does not name is the mode's ask and consent lifts it, got {d2.action}/{l2.action}",
              d2.action == "ask" and l2.action == "allow")


# ---- O243 ----------------------------------------------------------------------------------------------------------

@test
def test_o243_a_program_inside_another_shells_string_meets_the_rule(ctx: Ctx):
    rules = [P.parse_rule("Bash(python:*)", source="user")]
    seen = ["cmd /c python -m unittest", "cmd.exe /c \"python -m unittest\"", "cmd //c python -m unittest",
            "cmd /C python x.py", "cmd /c \"echo hi & python x.py\"", "C:/Windows/System32/cmd.exe /c python x",
            "powershell -Command \"python -m unittest\"", "powershell.exe -NoProfile -Command \"& python x.py\"",
            "pwsh -c 'python x.py'", "pwsh -NoLogo -c \"Write-Host a; python x.py\"",
            "cmd /c powershell -Command \"python x.py\"", "echo a && cmd /c python x.py"]
    for cmd in seen:
        hit = P.bash_deny_or_ask_matches(cmd, rules)
        ctx.check(f"Bash(python:*) fires on `{cmd}`, got {hit}", hit is not None)
    for cmd in ("cmd /c dir", "cmd /c echo python", "powershell -Command \"Get-ChildItem\"", "pwsh -c 'ls'",
                "echo cmd /c python"):
        hit = P.bash_deny_or_ask_matches(cmd, rules)
        ctx.check(f"Bash(python:*) does not fire on `{cmd}`, got {hit}", hit is None)
    tmp = Path(tempfile.mkdtemp())
    d = _eng("auto", tmp, deny=[_rule("Bash(python:*)", tmp)]).decide("Bash", {"command": "cmd /c python -m unittest"})
    ctx.check(f"auto: a deny rule refuses it, got {d.action}", d.action == "deny")
    d = _eng("auto", tmp, ask=[_rule("Bash(python:*)", tmp, "ask")]).decide(
        "Bash", {"command": "powershell -Command \"python -m unittest\""})
    ctx.check(f"auto: an ask rule asks, got {d.action}", d.action == "ask")
    d = _eng("auto", tmp, deny=[_rule("Bash(python:*)", tmp)]).decide("Bash", {"command": "cmd /c dir"})
    ctx.check(f"auto: `cmd /c dir` is allowed as on the tag, got {d.action}", d.action == "allow")


# ---- O834 ----------------------------------------------------------------------------------------------------------

@test
def test_o834_a_bare_path_in_the_user_settings_is_read_in_the_project(ctx: Ctx):
    import json
    from halo_harness.config.settings import resolve_settings
    home = Path(tempfile.mkdtemp(prefix="sec8a3-o834-home-")).resolve()
    proj = Path(tempfile.mkdtemp(prefix="sec8a3-o834-proj-")).resolve()
    saved = {k: os.environ.get(k) for k in ("BRIDGE_TEST_HOME", "CLAUDE_CONFIG_DIR")}
    try:
        os.environ["BRIDGE_TEST_HOME"] = str(home)
        os.environ.pop("CLAUDE_CONFIG_DIR", None)
        (home / ".claude").mkdir(parents=True)
        (home / ".claude" / "settings.json").write_text(json.dumps({"permissions": {
            "deny": ["Read(.env)", "Read(./keys/**)", "Read(/secret.txt)", "Edit(*.pem)"]}}), encoding="utf-8")
        (proj / ".claude").mkdir()
        (proj / ".claude" / "settings.json").write_text(json.dumps({"permissions": {
            "deny": ["Read(/proj-only.txt)"]}}), encoding="utf-8")
        settings = resolve_settings(proj)
        deny, ask, allow = P.build_rules_from_settings(settings, cwd=proj)
        engine = P.PermissionEngine(mode="auto", cwd=proj, deny_rules=deny, ask_rules=ask, allow_rules=allow)
        for tool, path, want in (("Read", proj / ".env", "deny"), ("Read", proj / "sub" / ".env", "deny"),
                                 ("Read", proj / "keys" / "a", "deny"), ("Edit", proj / "x.pem", "deny"),
                                 ("Read", home / ".claude" / "secret.txt", "deny"),
                                 ("Read", proj / "secret.txt", "allow"),
                                 ("Read", proj / "proj-only.txt", "deny"),
                                 ("Read", proj / "notes.txt", "allow")):
            inp = {"file_path": str(path)} if tool == "Read" else {"file_path": str(path), "old_string": "a",
                                                                     "new_string": "b"}
            d = engine.decide(tool, inp)
            ctx.check(f"{tool} {path}: {want}, got {d.action} ({d.reason})", d.action == want)
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


# ---- O829 ----------------------------------------------------------------------------------------------------------

@test
def test_o829_a_rule_added_to_the_session_reaches_a_running_helper(ctx: Ctx):
    tmp = Path(tempfile.mkdtemp())
    parent = _eng("default", tmp)
    child = _eng("default", tmp / "wt", list(parent.deny_rules), list(parent.ask_rules), list(parent.allow_rules),
                 parent=parent)
    grandchild = _eng("default", tmp, list(child.deny_rules), list(child.ask_rules), list(child.allow_rules),
                      parent=child)
    before = child.decide("Bash", {"command": "rm x"}).action
    ctx.check(f"before: the helper asks by its mode (no rule), got {before}", before == "ask")
    ctx.check("deny added", parent.add_session_rule("Bash(rm:*)", "deny"))
    ctx.check("ask added", parent.add_session_rule("Bash(git push:*)", "ask"))
    for eng, who in ((child, "helper"), (grandchild, "helper's helper")):
        d = eng.decide("Bash", {"command": "rm x"})
        ctx.check(f"{who}: the new deny rule refuses `rm x`, got {d.action} ({d.reason})",
                  d.action == "deny" and d.matched_rule is not None)
        auto = eng.mode
        d = eng.decide("Bash", {"command": "git push"})
        ctx.check(f"{who} ({auto}): the new ask rule asks, got {d.action}",
                  d.action == "ask" and d.matched_rule is not None)
    ctx.check("allow added", parent.add_session_rule("Bash(make:*)", "allow"))
    d = child.decide("Bash", {"command": "make x"})
    ctx.check(f"an allow rule added later stays the parent's, as before: the helper asks, got {d.action}",
              d.action == "ask" and d.matched_rule is None)
    ctx.check("the parent holds each rule once", len(parent.deny_rules) == 1 and len(parent.ask_rules) == 1)
    ctx.check("the helper holds each rule once", len(child.deny_rules) == 1 and len(child.ask_rules) == 1)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
