"""tests.test_security_round8r_consent -- 3.6.0.48, after the review of the join: a workflow run's command consent
and a Bash line that reads outside the working folders.

The join first refused such a line in a run with consent too (crew/run_consent.lift looked for any path a command of
the line might read, and for any word it could not place). Replayed against the 2,400 Bash commands real agents typed
in the kept runs of six earlier gates, that rule left unlifted, among the commands that had run there: a loop over the
folder's own files (`for f in *.csv; do cat "$f"; done`), a scratch file in the temp folder (`cat /tmp/o.txt`), a
relative read after the shell had been moved to the temp folder, `ls ..`. In a rehearsal run of a workflow made from a
plan one such refusal was the last command of a step: the run's task was met and the run was "not a success" (exit 3).
Consent is the person's own answer, given before the run, to the asks a named agent's commands raise in it; a
consented agent can run any program, and a program can read any file. So consent lifts this ask as it lifts every
other ask a mode makes for a command, as it did up to 3.6.0.47 (where such a line was not asked at all).

What does not change: without consent the line is asked, and refused where nobody can answer (a run, print mode); an
agent the consent does not name holds none; a rule of the person's own (an ask rule, a deny rule, a Read path rule) is
not lifted; a call sent to the background is not lifted.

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

os.environ.setdefault("BRIDGE_TEST_HOME", tempfile.mkdtemp(prefix="halo-sec8rc-home-"))

from halo_harness import permissions as P  # noqa: E402
from halo_harness.crew.run_consent import Consent, lift  # noqa: E402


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
    """<root>/secret/k.txt (outside), <root>/work/a (the cwd, with x.txt, app.py and data/a.csv), a home <root>/home
    with notes.txt, and <root>/elsewhere (a folder outside, where a shell may have been moved to)."""
    root = Path(tempfile.mkdtemp(prefix="sec8rc-")).resolve()
    (root / "secret").mkdir()
    (root / "secret" / "k.txt").write_text("TOPSECRET\n", encoding="utf-8")
    work = root / "work" / "a"
    (work / "data").mkdir(parents=True)
    (work / "x.txt").write_text("x\n", encoding="utf-8")
    (work / "app.py").write_text("x = 1\n", encoding="utf-8")
    (work / "data" / "a.csv").write_text("a,1\n", encoding="utf-8")
    home = root / "home"
    home.mkdir()
    (home / "notes.txt").write_text("n\n", encoding="utf-8")
    (root / "elsewhere").mkdir()
    return {"root": root, "work": work, "home": home, "s": (root / "secret").as_posix(),
            "elsewhere": root / "elsewhere"}


def _rule(text: str, base: Path, action: str = "deny"):
    return P.parse_rule(text, source="user", base_dir=base, action=action)


def _eng(mode, lab, **kw):
    return P.PermissionEngine(mode=mode, cwd=lab["work"], **kw)


def _session(eng, agent="coder", names=("coder",)):
    return SimpleNamespace(_run_consent=Consent(list(names)).grant(agent), permission_engine=eng)


def _reads_outside_lines(lab) -> list:
    """Lines a manual mode asks about because they read, or may read, outside the working folders."""
    s = lab["s"]
    return [f"cat {s}/k.txt", f"ls -la {s}", "ls ..", "cat ~/notes.txt", 'cat "$F"', f"touch n.txt && cat {s}/k.txt",
            f"mkdir -p o; cat {s}/k.txt > o/k.txt", 'for f in data/*.csv; do echo "== $f"; cat "$f"; done',
            'D=$(mktemp -d) && cp app.py "$D/" && cat "$D/app.py"', f"sed -n 1,5p {s}/k.txt",
            f"python app.py > o.txt; cat {s}/k.txt"]


@test
def test_consent_lifts_a_line_that_reads_outside_as_it_lifts_any_ask_of_the_mode(ctx: Ctx):
    lab = _lab()
    with _home(lab["home"]):
        for mode in ("default", "acceptEdits"):
            for print_mode in (False, True):
                for cmd in _reads_outside_lines(lab):
                    eng = _eng(mode, lab, print_mode=print_mode)
                    ti = {"command": cmd}
                    d = eng.decide("Bash", dict(ti))
                    shown = cmd.replace(lab["s"], "<outside>")
                    ctx.check(f"{mode}, print_mode={print_mode}: {shown!r} is not allowed by itself, got {d.action}",
                              d.action in ("ask", "deny"))
                    got = lift(_session(eng), "Bash", ti, None, d)
                    ctx.check(f"{mode}, print_mode={print_mode}: consent lifts {shown!r}, got {d.action} -> "
                              f"{got.action} ({got.reason[:60]})", got.action == "allow" and got.source == "consent")


@test
def test_consent_lifts_a_relative_read_after_the_shell_was_moved_outside(ctx: Ctx):
    """The rehearsal's case: an earlier command left the persistent shell in a folder outside (`cd /tmp`), and the
    next line reads a relative name there."""
    lab = _lab()
    with _home(lab["home"]):
        for mode in ("default", "acceptEdits"):
            eng = _eng(mode, lab)
            eng.bash_cwd = str(lab["elsewhere"])
            ti = {"command": "sed -n 60,120p app.py"}
            d = eng.decide("Bash", dict(ti))
            got = lift(_session(eng), "Bash", ti, None, d)
            ctx.check(f"{mode}: lifted, got {d.action} -> {got.action}", got.action == "allow" and got.source == "consent")
            ti = {"command": "cat app.py"}
            d = eng.decide("Bash", dict(ti))
            ctx.check(f"{mode}: without consent the read-only line there is asked, got {d.action} "
                      f"({getattr(d, 'category', '')})", d.action == "ask" and getattr(d, "category", "") == "read_outside")
            got = lift(_session(eng), "Bash", ti, None, d)
            ctx.check(f"{mode}: and consent lifts it, got {got.action}", got.action == "allow" and got.source == "consent")


@test
def test_without_consent_the_line_is_asked_and_refused_where_nobody_can_answer(ctx: Ctx):
    lab = _lab()
    with _home(lab["home"]):
        for cmd in (f"cat {lab['s']}/k.txt", "ls ..", "cat ~/notes.txt"):
            shown = cmd.replace(lab["s"], "<outside>")
            for mode in ("default", "acceptEdits", "plan"):
                eng = _eng(mode, lab)
                d = eng.decide("Bash", {"command": cmd})
                ctx.check(f"{mode}: {shown!r} is asked, got {d.action}", d.action == "ask")
                none = SimpleNamespace(_run_consent=None, permission_engine=eng)
                got = lift(none, "Bash", {"command": cmd}, None, d)
                ctx.check(f"{mode}: no consent, nothing lifted for {shown!r}, got {got.action}", got is d)
                other = _session(eng, agent="tester", names=("coder",))
                ctx.check(f"{mode}: an agent the consent does not name holds none", other._run_consent is None)
                got = lift(other, "Bash", {"command": cmd}, None, d)
                ctx.check(f"{mode}: so its line {shown!r} is not lifted, got {got.action}", got is d)
            d = _eng("default", lab, print_mode=True).decide("Bash", {"command": cmd})
            ctx.check(f"print mode: {shown!r} is refused, got {d.action}", d.action == "deny")
            d = _eng("dontAsk", lab).decide("Bash", {"command": cmd})
            ctx.check(f"dontAsk: {shown!r} is refused, got {d.action}", d.action == "deny")


@test
def test_consent_does_not_lift_a_rule_of_the_persons_own(ctx: Ctx):
    lab = _lab()
    s = lab["s"]
    with _home(lab["home"]):
        cmd = f"cat {s}/k.txt"
        eng = _eng("default", lab)
        eng.ask_rules.append(_rule("Bash(cat:*)", lab["work"], "ask"))
        d = eng.decide("Bash", {"command": cmd})
        got = lift(_session(eng), "Bash", {"command": cmd}, None, d)
        ctx.check(f"an ask rule for the command is not lifted, got {d.action} -> {got.action}",
                  got is d and got.action == "ask")
        eng = _eng("default", lab)
        eng.deny_rules.append(_rule(f"Read(//{s.lstrip('/')}/**)", lab["work"], "deny"))
        d = eng.decide("Bash", {"command": cmd})
        got = lift(_session(eng), "Bash", {"command": cmd}, None, d)
        ctx.check(f"a Read deny rule that names the file refuses it, got {d.action} -> {got.action}",
                  got is d and got.action == "deny")
        eng = _eng("default", lab)
        eng.ask_rules.append(_rule("Edit(o/**)", lab["work"], "ask"))
        cmd2 = f"cat {s}/k.txt > o/k.txt"
        d = eng.decide("Bash", {"command": cmd2})
        got = lift(_session(eng), "Bash", {"command": cmd2}, None, d)
        ctx.check(f"a write where an Edit ask rule points is not lifted, got {d.action} -> {got.action}",
                  got.action != "allow")
        eng = _eng("default", lab)
        ti = {"command": cmd, "run_in_background": True}
        d = eng.decide("Bash", dict(ti))
        got = lift(_session(eng), "Bash", ti, None, d)
        ctx.check(f"a call sent to the background is not lifted, got {d.action} -> {got.action}", got is d)


@test
def test_a_write_halo_cannot_place_meets_an_edit_ask_rule_in_every_mode(ctx: Ctx):
    """3.6.0.48: under an ask rule for changes to a path (`Edit(.env)`), a Bash write whose target Halo cannot place
    (`echo x > $LOG`, a `$( )`, a backquote, a relative target after a `cd` Halo cannot follow) may be a write to that
    path, so it is asked about in default, acceptEdits, plan and auto and refused in dontAsk; bypassPermissions allows
    it. Up to 3.6.0.47 the ask rule counted for such a target only against a workflow run's command consent:
    `echo x > $LOG` got the mode's answer (allowed in auto, refused in plan). Consent does not lift the ask: the rule
    is the person's. With no rule nothing changed."""
    lab = _lab()
    want = {"default": "ask", "acceptEdits": "ask", "plan": "ask", "dontAsk": "deny", "auto": "ask",
            "bypassPermissions": "allow"}
    with _home(lab["home"]):
        for cmd in ("echo x > $LOG", "echo x > $(echo a)", "echo x > `echo a`", "cd $X && echo x > n.txt"):
            for mode, action in want.items():
                eng = _eng(mode, lab)
                eng.ask_rules.append(_rule("Edit(.env)", lab["work"], "ask"))
                d = eng.decide("Bash", {"command": cmd})
                ctx.check(f"{mode}: {cmd!r} under an ask rule Edit(.env) is {action}, got {d.action}", d.action == action)
                if d.action == "ask":
                    got = lift(_session(eng), "Bash", {"command": cmd}, None, d)
                    ctx.check(f"{mode}: consent does not lift it, got {got.action}", got.action == "ask")
            d = _eng("auto", lab).decide("Bash", {"command": cmd})
            ctx.check(f"auto, no rule: {cmd!r} is allowed as before, got {d.action}", d.action == "allow")


@test
def test_a_grant_that_has_ended_lifts_nothing(ctx: Ctx):
    lab = _lab()
    with _home(lab["home"]):
        eng = _eng("default", lab)
        consent = Consent(["coder"])
        session = SimpleNamespace(_run_consent=consent.grant("coder"), permission_engine=eng)
        cmd = f"cat {lab['s']}/k.txt"
        d = eng.decide("Bash", {"command": cmd})
        ctx.check("while the run lives the line is lifted", lift(session, "Bash", {"command": cmd}, None, d).action == "allow")
        consent.end()
        got = lift(session, "Bash", {"command": cmd}, None, d)
        ctx.check(f"after the run's end nothing is lifted, got {got.action}", got is d)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
