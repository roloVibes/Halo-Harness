"""tests.test_security_round8a1 -- 3.6.0.48, batch A1: a Bash command that only reads, outside the working folders;
the folder the persistent shell is really in.

Q12  A Bash line whose every segment is on the read-only list (`ls`, `cat`, `grep` ...) was `readonly_bash`, allowed
     in every mode whatever path it named. Now a read-only line that names, or may name, a path outside the working
     folders is a `read_outside`, the row the Read tool already has: default ask, acceptEdits ask, plan ask, dontAsk
     deny; auto and bypassPermissions allow as before. A line whose words are all inside (or that names none and runs
     in a folder inside) is `readonly_bash` as before. A word Halo cannot place counts as outside. This session's
     tool-results folder, the plan file in plan mode and every working folder are inside; the temp folder is not. A
     Read allow rule of the person's that covers every outside word keeps the line allowed, and the card's "always"
     answer proposes such a rule for the folder. A workflow run's command consent lifts the ask as it lifts any
     other ask a mode makes for a command (the join first left it unlifted: tests.test_security_round8r_consent).
L929 The engine starts a Bash line's walk in the folder the session's persistent shell is in (an earlier call's `cd`
     moved it), handed over by agent/policy_gate from the session's bash_state, not in the session's own folder.
L934 A `cd` in a segment that begins inside a `#` comment (`ls # ; cd <project>`) does not run: the folder after it is
     unknown, so the relative words after it meet every Read rule and count as outside.

No model, no network, no shell process: the engine is fed the command text, the paths are a scratch layout.
"""
from __future__ import annotations

import contextlib
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, new_registry, print_results, run_all

test, TESTS = new_registry()

os.environ.setdefault("BRIDGE_TEST_HOME", tempfile.mkdtemp(prefix="halo-sec8a1-home-"))

from halo_harness import permissions as P  # noqa: E402

MANUAL = {"default": "ask", "acceptEdits": "ask", "plan": "ask", "dontAsk": "deny"}
OPEN_MODES = ("auto", "bypassPermissions")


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
    """<root>/secret/k.txt (outside), <root>/work/a (the cwd, with sub/y.txt and x.txt), a home <root>/home with
    .ssh/id_rsa and notes.txt, <root>/spill/r.txt and <root>/plans/p.md."""
    root = Path(tempfile.mkdtemp(prefix="sec8a1-")).resolve()
    (root / "secret").mkdir()
    (root / "secret" / "k.txt").write_text("TOPSECRET\n", encoding="utf-8")
    work = root / "work" / "a"
    (work / "sub").mkdir(parents=True)
    (work / "x.txt").write_text("x\n", encoding="utf-8")
    (work / "README.md").write_text("r\n", encoding="utf-8")
    (work / "sub" / "y.txt").write_text("y\n", encoding="utf-8")
    home = root / "home"
    (home / ".ssh").mkdir(parents=True)
    (home / ".ssh" / "id_rsa").write_text("HOMESECRET\n", encoding="utf-8")
    (home / "notes.txt").write_text("n\n", encoding="utf-8")
    (root / "spill").mkdir()
    (root / "spill" / "r.txt").write_text("r\n", encoding="utf-8")
    (root / "plans").mkdir()
    (root / "plans" / "p.md").write_text("p\n", encoding="utf-8")
    return {"root": root, "work": work, "home": home, "secret": root / "secret", "s": (root / "secret").as_posix()}


def _rule(text: str, base: Path, action: str = "deny"):
    return P.parse_rule(text, source="user", base_dir=base, action=action)


def _eng(mode, lab, **kw):
    return P.PermissionEngine(mode=mode, cwd=lab["work"], **kw)


def _outside_lines(lab) -> list:
    s = lab["s"]
    return [f"cat {s}/k.txt", f"ls {s}", f"ls -la {s}", "ls ..", "cd .. && ls", "cd ..; cat b.txt", "cd ..; cat a/x.txt b.txt",
            f"head -n 1 {s}/k.txt", f"find {s} -name '*.txt'", f"grep -r TOP {s}", f"grep TOP {s}/k.txt",
            f"wc -l {s}/k.txt", f"du -sh {s}", f"stat {s}/k.txt", f"diff x.txt {s}/k.txt", "cat ~/notes.txt",
            "ls ~", 'cd "$DIR" && cat notes.txt', "cat $FOO/x", f"cat {s}/*.txt", "cat ../../*/k.txt",
            f"git status && cat {s}/k.txt", "cd ~ && ls", f"cd {s} && cat k.txt"]


def _inside_lines() -> list:
    return ["ls", "ls -la", "cat x.txt", "cat README.md", "cat sub/y.txt", "cd sub && cat y.txt", "grep -r x .",
            "grep -rn x sub", "cd ..; cat a/x.txt", 'find . -name "*.py"', "echo ${HOME}", "echo ~", "pwd", "head -n 5 x.txt",
            "wc -l x.txt sub/y.txt", "cat *.txt", "du -sh .", "ls sub", "stat x.txt", "which git"]


# ---- Q12 ----------------------------------------------------------------------------------------------------------

@test
def test_q12_a_read_only_line_outside_the_working_folders_is_a_read_outside(ctx: Ctx):
    lab = _lab()
    with _home(lab["home"]):
        for cmd in _outside_lines(lab):
            for mode, want in MANUAL.items():
                d = _eng(mode, lab).decide("Bash", {"command": cmd})
                ctx.check(f"{mode}: {cmd!r} -> {want}, got {d.action} ({d.reason[:70]})", d.action == want)
            for mode in OPEN_MODES:
                d = _eng(mode, lab).decide("Bash", {"command": cmd})
                ctx.check(f"{mode}: {cmd!r} -> allow as on the tag, got {d.action}", d.action == "allow")
        d = _eng("default", lab).decide("Bash", {"command": f"cat {lab['s']}/k.txt"})
        ctx.check(f"the ask names the read_outside row and is the mode's, got {d.reason!r} {d.mode_ask}",
                  "read_outside" in d.reason and d.mode_ask and d.matched_rule is None)
        # the Read tool on the same path is decided the same, mode for mode
        for mode in list(MANUAL) + list(OPEN_MODES):
            r = _eng(mode, lab).decide("Read", {"file_path": str(lab["secret"] / "k.txt")}).action
            b = _eng(mode, lab).decide("Bash", {"command": f"cat {lab['s']}/k.txt"}).action
            ctx.check(f"{mode}: Bash cat and Read of the same outside file agree ({r}), got {b}", r == b)


@test
def test_q12_a_read_only_line_inside_is_decided_as_on_the_tag(ctx: Ctx):
    lab = _lab()
    with _home(lab["home"]):
        for cmd in _inside_lines():
            for mode in list(MANUAL) + list(OPEN_MODES):
                d = _eng(mode, lab).decide("Bash", {"command": cmd})
                ctx.check(f"{mode}: {cmd!r} -> allow, got {d.action} ({d.reason[:70]})", d.action == "allow")
        # extra working folders are inside; the temp folder is not a working folder
        eng = _eng("default", lab, extra_dirs=[lab["secret"]])
        d = eng.decide("Bash", {"command": f"cat {lab['s']}/k.txt"})
        ctx.check(f"an added working folder is inside, got {d.action}", d.action == "allow")
        tmp = Path(tempfile.gettempdir()).resolve().as_posix()
        d = _eng("default", lab).decide("Bash", {"command": f"ls {tmp}"})
        ctx.check(f"the temp folder is not inside, got {d.action}", d.action == "ask")


@test
def test_q12_print_mode_and_nobody_to_answer_refuse_with_a_denial(ctx: Ctx):
    lab = _lab()
    d = _eng("default", lab, print_mode=True).decide("Bash", {"command": f"cat {lab['s']}/k.txt"})
    ctx.check(f"print mode: a recorded denial, got {d.action} {d.permission_denial}",
              d.action == "deny" and isinstance(d.permission_denial, dict) and d.mode_ask)
    d = _eng("default", lab, print_mode=True).decide("Bash", {"command": "cat x.txt"})
    ctx.check(f"print mode: inside is allowed, got {d.action}", d.action == "allow")


@test
def test_q12_spill_folder_and_plan_file_are_inside(ctx: Ctx):
    lab = _lab()
    for mode in MANUAL:
        eng = _eng(mode, lab)
        eng.tool_results_dir = lab["root"] / "spill"
        d = eng.decide("Bash", {"command": f"cat {(lab['root'] / 'spill' / 'r.txt').as_posix()}"})
        ctx.check(f"{mode}: this session's tool-results folder is inside, got {d.action}", d.action == "allow")
    eng = _eng("plan", lab, plan_file=lab["root"] / "plans" / "p.md")
    d = eng.decide("Bash", {"command": f"cat {(lab['root'] / 'plans' / 'p.md').as_posix()}"})
    ctx.check(f"plan: the plan file is inside, got {d.action}", d.action == "allow")
    d = eng.decide("Bash", {"command": f"ls {(lab['root'] / 'plans').as_posix()}"})
    ctx.check(f"plan: the plan file's folder is not, got {d.action}", d.action == "ask")


@test
def test_q12_a_read_allow_rule_keeps_it_allowed_and_is_what_always_proposes(ctx: Ctx):
    lab = _lab()
    s = lab["s"]
    allow = [_rule(f"Read(//{s.lstrip('/')}/**)", lab["work"], "allow")]
    for mode in MANUAL:
        for cmd in (f"cat {s}/k.txt", f"ls {s}", f"grep -r TOP {s}", f"cd {s} && cat k.txt"):
            d = _eng(mode, lab, allow_rules=list(allow)).decide("Bash", {"command": cmd})
            ctx.check(f"{mode}: {cmd!r} under Read(<secret>/**) -> allow, got {d.action}", d.action == "allow")
        d = _eng(mode, lab, allow_rules=list(allow)).decide("Bash", {"command": f"cat {s}/k.txt ../x"})
        ctx.check(f"{mode}: one word the rule does not cover still counts, got {d.action}", d.action == MANUAL[mode])
    d = _eng("default", lab).decide("Bash", {"command": f"cat {s}/k.txt"})
    want = f"Read(//{s.lstrip('/')}/**)"
    ctx.check(f"the ask proposes {want}, got {d.suggested_rule!r}", d.suggested_rule == want)
    eng = _eng("default", lab)
    for text in (d.suggested_rule or "").split(", "):
        eng.add_session_allow_rule(text)
    d2 = eng.decide("Bash", {"command": f"cat {s}/k.txt"})
    ctx.check(f"after the proposed rule is given, the line is allowed, got {d2.action}", d2.action == "allow")
    d = _eng("default", lab).decide("Bash", {"command": f"ls {s}"})
    ctx.check(f"a folder operand proposes the folder itself, got {d.suggested_rule!r}", d.suggested_rule == want)
    d = _eng("default", lab).decide("Bash", {"command": "cat $FOO/x"})
    ctx.check(f"a word Halo cannot place keeps the tag's proposal, got {d.suggested_rule!r}",
              d.suggested_rule == "Bash(cat:*)")


@test
def test_q12_consent_lifts_a_read_outside_like_any_ask_of_the_mode(ctx: Ctx):
    from halo_harness.crew.run_consent import Consent, lift
    lab = _lab()
    for print_mode in (False, True):
        eng = _eng("default", lab, print_mode=print_mode)
        grant = Consent(["coder"]).grant("coder")
        session = SimpleNamespace(_run_consent=grant, permission_engine=eng)
        ti = {"command": f"cat {lab['s']}/k.txt"}
        d = eng.decide("Bash", dict(ti))
        got = lift(session, "Bash", ti, None, d)
        ctx.check(f"print_mode={print_mode}: without consent it is not allowed, got {d.action}",
                  d.action in ("ask", "deny"))
        ctx.check(f"print_mode={print_mode}: a consented read outside is lifted, got {d.action} -> {got.action}",
                  got.action == "allow" and got.source == "consent")
        ti = {"command": "curl http://example.invalid"}
        d = eng.decide("Bash", dict(ti))
        got = lift(session, "Bash", ti, None, d)
        ctx.check(f"print_mode={print_mode}: an ordinary consented command is lifted, got {d.action} -> {got.action}",
                  got.action == "allow" and got.source == "consent")


@test
def test_q12_wrapped_nested_and_mixed_commands_and_the_persons_bash_rules(ctx: Ctx):
    """The read-only list also passes a wrapped command (`timeout 5 cat`), one inside `$( )` of a command a rule
    allows, and the read-only segments of a line whose other segments a rule allows: each is read for paths. A
    command one of the person's own Bash allow rules names is left to that rule, as on the tag."""
    lab = _lab()
    s = lab["s"]
    allow = lambda *raws: [_rule(r, lab["work"], "allow") for r in raws]  # noqa: E731
    for mode in ("default", "acceptEdits", "dontAsk"):
        want = MANUAL[mode]
        for cmd, rules in ((f"timeout 5 cat {s}/k.txt", ()), (f"npm test && cat {s}/k.txt", ("Bash(npm:*)",)),
                           (f"echo $(cat {s}/k.txt)", ("Bash(echo:*)",))):
            d = _eng(mode, lab, allow_rules=allow(*rules)).decide("Bash", {"command": cmd})
            ctx.check(f"{mode}: {cmd!r} under {rules} -> {want}, got {d.action} ({d.reason[:60]})", d.action == want)
        for cmd, rules in ((f"cat {s}/k.txt", ("Bash(cat:*)",)), (f"npm test && cat x.txt", ("Bash(npm:*)",)),
                           ("echo $(cat x.txt)", ("Bash(echo:*)",)), (f"cat {s}/k.txt", ("Bash",))):
            d = _eng(mode, lab, allow_rules=allow(*rules)).decide("Bash", {"command": cmd})
            ctx.check(f"{mode}: {cmd!r} under {rules} -> allow as on the tag, got {d.action}", d.action == "allow")


# ---- L929 ---------------------------------------------------------------------------------------------------------

@test
def test_l929_the_walk_starts_where_the_persistent_shell_is(ctx: Ctx):
    lab = _lab()
    with _home(lab["home"]):
        deny = [_rule("Read(~/.ssh/**)", lab["work"])]
        for mode in ("default", "plan", "dontAsk", "auto", "bypassPermissions"):
            eng = _eng(mode, lab, deny_rules=list(deny))
            eng.bash_cwd = str(lab["home"])
            d = eng.decide("Bash", {"command": "cat .ssh/id_rsa"})
            ctx.check(f"{mode}: after an earlier `cd ~`, `cat .ssh/id_rsa` meets Read(~/.ssh/**), got {d.action}",
                      d.action == "deny")
        eng = _eng("default", lab)
        eng.bash_cwd = str(lab["home"])
        d = eng.decide("Bash", {"command": "ls"})
        ctx.check(f"default: `ls` in the shell's folder outside asks, got {d.action}", d.action == "ask")
        eng.bash_cwd = str(lab["work"] / "sub")
        d = eng.decide("Bash", {"command": "cat y.txt"})
        ctx.check(f"default: `cat y.txt` in the shell's folder inside is allowed, got {d.action}", d.action == "allow")
        eng.bash_cwd = str(lab["root"] / "gone")
        d = eng.decide("Bash", {"command": "ls"})
        ctx.check(f"a shell folder that no longer exists falls back to the session's (as tools/bash.py), got {d.action}",
                  d.action == "allow")
        eng = _eng("acceptEdits", lab)
        eng.bash_cwd = str(lab["home"])
        d = eng.decide("Bash", {"command": "touch new.txt"})
        ctx.check(f"acceptEdits: a write in the shell's folder outside is not an edit inside, got {d.action}",
                  d.action == "ask")


@test
def test_l929_policy_gate_hands_the_session_shell_folder_to_the_engine(ctx: Ctx):
    from halo_harness.agent import policy_gate
    lab = _lab()
    with _home(lab["home"]):
        deny = [_rule("Read(~/.ssh/**)", lab["work"])]
        eng = _eng("auto", lab, deny_rules=list(deny))
        session = SimpleNamespace(_bash_state={"cwd": lab["home"]}, permission_engine=eng)
        d = policy_gate._engine(session, eng, "Bash", {"command": "cat .ssh/id_rsa"}, None)
        ctx.check(f"a model's Bash call is judged in the shell's folder, got {d.action}", d.action == "deny")
        ctx.check(f"the engine's own state is left as it was, got {eng.bash_cwd!r}", eng.bash_cwd is None)
        d = eng.decide("Bash", {"command": "cat .ssh/id_rsa"})
        ctx.check(f"a call outside the gate (a skill's pre-run span) is judged in the session folder, got {d.action}",
                  d.action == "allow")
        session = SimpleNamespace(_bash_state={"cwd": lab["home"]}, permission_engine=eng)
        d = policy_gate._engine(session, eng, "Read", {"file_path": str(lab["work"] / "x.txt")}, None)
        ctx.check(f"another tool is not touched, got {d.action}", d.action == "allow")


# ---- L934 ---------------------------------------------------------------------------------------------------------

@test
def test_l934_a_cd_inside_a_comment_does_not_move_the_folder(ctx: Ctx):
    lab = _lab()
    w = lab["work"].as_posix()
    with _home(lab["home"]):
        deny = [_rule("Read(~/.ssh/**)", lab["work"])]
        for mode in ("default", "auto"):
            for cmd in (f"cd ~; ls # ; cd {w}\ncat .ssh/id_rsa", f"cd ~; ls # x; pushd {w}\ncat .ssh/id_rsa"):
                d = _eng(mode, lab, deny_rules=list(deny)).decide("Bash", {"command": cmd})
                ctx.check(f"{mode}: {cmd.replace(w, '<work>')!r} meets the Read rule, got {d.action}", d.action == "deny")
        segs, born = P._split_bash(f"ls # ; cd {w}\ncat x", opener_scan=True)[0], []
        P._split_bash(f"ls # ; cd {w}\ncat x", opener_scan=True, comment_born=born)
        ctx.check(f"the split marks the comment's segment, got {list(zip(segs, born))}",
                  born == [False, True, False] and len(segs) == 3)
        for mode in ("default", "auto"):  # an ordinary line with a comment is read as before
            d = _eng(mode, lab).decide("Bash", {"command": "cat x.txt # the file\nls sub"})
            ctx.check(f"{mode}: a comment without a cd changes nothing, got {d.action}", d.action == "allow")


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
