"""halo_harness.workflows_cli -- `halo workflows` (Halo 3.6.0.0 R5: the workflows of ~/.halo/crew/workflows; the board
of squares before).

    halo workflows list                         yours, this project's (a trusted folder), then the ones that ship with Halo
    halo workflows show <name>                  its file (workflow/1) and the maps it is on
    halo workflows new <name> [--from <start>]  one of yours: a copy of one that ships with Halo (code, plan, review, research, media,
                                                test-first, bug-fix, idea-check)
                                                or another workflow, else a blank one-step one
    halo workflows copy <name> [--as <new>]     your own copy of one (one that ships with Halo, a pack's, the project's), to edit
    halo workflows edit <name>                  your $VISUAL / $EDITOR on your file; else Studio, Agents -> 2 · Workflows
    halo workflows try <name> "<request>"       runs it on a throwaway copy of this repo, step by step
    halo workflows run <name> "<request>" [--allow-commands AGENTS] [--hold-before STEP]
                                                runs it here, for real, on the step runner (each step's agents as
                                                children of a session on your default model); --allow-commands
                                                coder,tester lets those agents of this workflow run commands
                                                without asking, for this run only (off by default); its last line
                                                says how it ended, the task's outcome and how that is known, and the
                                                exit code: EXIT_CODES (crew/run_truth.py EXIT_MEANINGS) says each;
                                                --hold-before 2 asks on the terminal before step 2 runs (P11)

`enable`, `disable` and `when` went with the board: when main hands a workflow work is the map's line (halo maps,
Studio's Agents -> 3 · Map).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from halo_harness.crew.run_truth import EXIT_CODES  # noqa: E402  O3: written once, in crew/run_truth.py
BLANK = {"format": "workflow/1", "for": "Say in one sentence what it is for.",
         "steps": [{"name": "Do it", "agents": ["coder"], "gets": "the task", "hands": "what it did"}]}


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="halo workflows", description="Your workflows (~/.halo/crew/workflows).")
    sub = p.add_subparsers(dest="cmd")
    sub.add_parser("list", help="every workflow, nearest first")
    show = sub.add_parser("show", help="one workflow's file")
    show.add_argument("name")
    new = sub.add_parser("new", help="a workflow of yours")
    new.add_argument("name")
    new.add_argument("--from", dest="start", default=None, metavar="WORKFLOW", help="copy this one (one that ships with Halo or another)")
    cp = sub.add_parser("copy", help="your own copy of one (one that ships with Halo, a pack's, the project's), to edit")
    cp.add_argument("name")
    cp.add_argument("--as", dest="as_name", default=None, metavar="NAME", help="the copy's name (default my-<name>)")
    edit = sub.add_parser("edit", help="open it in your editor, or in Studio")
    edit.add_argument("name")
    for verb, what in (("try", "once on a throwaway copy of this repo"), ("run", "here, for real, on the step runner")):
        sp = sub.add_parser(verb, help=f"run it {what}", epilog=EXIT_CODES if verb == "run" else None)
        sp.add_argument("name")
        sp.add_argument("request")
        if verb == "run":  # 3.6.0.32 R: command consent for this one run (crew/run_consent.py); off by default
            sp.add_argument("--allow-commands", dest="allow_commands", default=None, metavar="AGENTS",
                            help="these agents of this workflow (comma-separated) run commands without asking you, in "
                                 "this run only; a deny rule, an ask rule of yours and everything else still hold, and "
                                 "a command can reach outside the folder it runs in")
            # P11 (3.6.0.37; crew/runner_hold.py): a hold before one step, given for this run only, never stored
            sp.add_argument("--hold-before", dest="hold_before", type=int, default=0, metavar="STEP",
                            help="ask you on the terminal before this step runs (2 or later); only y goes on; with no "
                                 "terminal the run does not start")
    return p


def _load(name: str, cwd: Path, verb: str):
    from halo_harness.crew import runner, store
    from halo_harness.crew.formats import workflow_problems
    got = store.load("workflow", name, cwd=cwd)
    _full, said = store.resolve("workflow", name, cwd=cwd)  # 3.6.0.0 R5c: a pack's workflow named bare
    if said:
        print(said, file=sys.stderr)
    if got is None:
        print(f"halo workflows {verb}: no workflow named {name!r} (halo workflows list)", file=sys.stderr)
        return None, None
    wf = store.clean(got)
    bad = workflow_problems(wf, name=name)
    if not bad:
        bad, agents = runner.preflight(wf, lambda n: store.load("agent", n, cwd=cwd))
    if bad:
        print(f"halo workflows {verb}: cannot run it: {bad[0]}", file=sys.stderr)
        return None, None
    return wf, {n: store.clean(a) for n, a in agents.items()}


def _terminal() -> bool:
    """P11: someone to ask a hold's question: stdin and stdout are a terminal."""
    try:
        return bool(sys.stdin.isatty() and sys.stdout.isatty())
    except (AttributeError, ValueError, OSError):
        return False


def _run_here(wf: dict, request: str, cwd: Path, allow=(), hold: int = 0) -> int:
    from halo_harness import headless
    from halo_harness.crew.run_consent import Consent
    from halo_harness.crew.key_stop import SECOND, Guard, SecondStop
    from halo_harness.crew.runner_hold import on_terminal
    from halo_harness.crew.runner_session import run_workflow
    # P1 (F7): a stop from the keyboard ends the run as stopped by the runner's own path (crew/key_stop.py), exit 1
    try:
        with Guard() as guard:
            session = headless.build_session(cwd=cwd, print_mode=True, cli_flags={}).session
            guard.aim(session.abort)
            try:
                res, text = run_workflow(session.agent_runtime, wf, request, cwd=cwd, tool_id="cli",
                                         consent=Consent(allow) if allow else None,
                                         first=lambda line: print(line, flush=True), hold=hold,
                                         ask=((lambda i, step: on_terminal(i, step, session.abort))
                                              if hold and _terminal() else None))
            finally:
                session.close_runtimes()
            print(text)
            from halo_harness.crew.run_truth import exit_code, last_line
            print(last_line(res), flush=True)  # O2: the last line says the run's end in the receipt's words, and its exit code
            return exit_code(res)  # EXIT_CODES says what each one means
    except SecondStop:
        print(SECOND, file=sys.stderr, flush=True)
        return 1


def cmd_workflows(argv) -> int:
    from halo_harness import crew_cli_parts as P
    try:
        args = _parser().parse_args(list(argv))
    except SystemExit as e:  # R-S4: a usage error of `run` or `try` could not start: 1, its written meaning; --help 0
        return 1 if e.code and list(argv)[:1] in (["run"], ["try"]) else int(e.code or 0)
    cwd = Path.cwd()
    if args.cmd in (None, "list"):
        return P.print_list("workflow", cwd, extra=lambda r: f"{len(r.get('steps') or [])} step{'' if len(r.get('steps') or []) == 1 else 's'}")
    if args.cmd == "show":
        return P.show("workflow", args.name, cwd)
    if args.cmd == "new":
        return P.new("workflow", args.name, args.start, cwd, BLANK)
    if args.cmd == "copy":  # 3.6.0.0 R5d: own_copy
        from halo_harness.crew_cli_parts import copy
        return copy("workflow", args.name, args.as_name, cwd)
    if args.cmd == "edit":
        return P.edit("workflow", args.name, cwd)
    wf, agents = _load(args.name, cwd, args.cmd)
    if wf is None:
        return 1
    if args.cmd == "run":
        from halo_harness.crew import run_consent
        allow = run_consent.split(getattr(args, "allow_commands", None))
        bad = ([run_consent.NO_NAMES] if getattr(args, "allow_commands", None) is not None and not allow
               else run_consent.problems(allow, wf, agents))
        if bad:  # before anything runs
            print(f"halo workflows run: --allow-commands: {bad[0]}", file=sys.stderr)
            return 1
        hold = int(getattr(args, "hold_before", 0) or 0)
        if hold:  # P11: a step that cannot hold is an error before anything runs
            from halo_harness.crew.runner_hold import problem
            why = problem(wf.get("steps") or [], hold)
            if why:
                print(f"halo workflows run: --hold-before: {why}", file=sys.stderr)
                return 1
        return _run_here(wf, args.request, cwd, allow, hold)
    from halo_harness.crew import trial_flow
    print(f"Trying {args.name} on a throwaway copy, step by step...")
    return P.say_try(P.wait_try(trial_flow.start_flow(wf, agents, args.request, cwd=cwd)), wf)
