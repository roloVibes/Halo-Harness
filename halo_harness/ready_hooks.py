"""halo_harness.ready_hooks -- the two ready-made hooks, off by default (Halo 3.6.0.37 P15).

Two keys of Halo's own config (`~/.halo/config.json`, Settings -> Steer and turn), each a command, empty = off:
`turn.format_after_edit` (run on the file an Edit, Write, MultiEdit or NotebookEdit changed, the path added last;
a helper's edits too) and `turn.tests_before_stop` (run when MAIN wants to end its turn; a failure goes back to the
model). `turn.ready_hooks_folder`, when set, keeps both to sessions started in that folder or below it.

They are ordinary exec-form command hooks made at session start (`headless.build_hook_runner`), so the hook runner's
own rules hold: off under `--bare` and `disableAllHooks`, the process group ended on a time-out or Esc, provider
keys kept out of the environment. Each hook runs THIS module, which splits the person's command WITHOUT a shell
(no pipes, no `&&`; a Windows .cmd/.bat gets its arguments quoted for cmd.exe, `cmd_line`), runs it with its own
time limit and reads at most OUTPUT_CAP bytes of what it printed.

What a model is sent (and nothing else): FORMAT_NOTE when the formatter changed the file (at most FORMAT_NOTE_CAP
characters, appended to the edit's result); the failing tests' text (at most TESTS_REASON_CAP characters, as the
Stop hook's continuation), at most TESTS_SENT_BACK_MAX times in one turn. Every other line is the person's.
"""

from __future__ import annotations

import hashlib
import json
import os
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Optional

from halo_harness.hooks import READY_TESTS_SOURCE, HookDef, combine_outcomes

FORMAT_TIMEOUT_S = 60
TESTS_TIMEOUT_S = 600
RUNNER_MARGIN_S = 5            # the hook runner's own limit sits this far above the module's
OUTPUT_CAP = 64 * 1024         # bytes of the command's output read back (its last ones)
FORMAT_NOTE_CAP = 300          # the format line to the model
TESTS_REASON_CAP = 1800        # the failing tests' text to the model (under hooks.REASON_CAP, so never cut there)
TESTS_SENT_BACK_MAX = 2        # failures sent back in one turn (a pass resets); the next one ends the turn
COMMAND_SHOWN_CAP = 200        # a command quoted in a line is cut to this

FORMAT_SOURCE = "halo:format_after_edit"
TESTS_SOURCE = READY_TESTS_SOURCE
FORMAT_MATCHER = "Edit|Write|MultiEdit|NotebookEdit"
EXIT_KEY = "haloExitCode"      # rides in the failing run's JSON so the runner can name the exit code

FORMAT_NOTE = "Halo ran the format command on {path}; the file changed. Read it again before you edit it."
TESTS_TEXT = ("Halo ran the test command before your turn could end: `{cmd}` exited {code}. Its last lines:\n"
              "{tail}\nFix what fails, then end your turn.")
TESTS_RUNNING = "tests before a stop: running `{cmd}`"
TESTS_NOT_CHECKED = "tests before a stop: not checked ({why})"
TESTS_STILL_FAILING = "tests before a stop: `{cmd}` exited {code}, still failing after {n} tries"
FORMAT_EXITED = "format after an edit: `{cmd}` exited {code} on {path}"
FORMAT_TIMED_OUT = "format after an edit: `{cmd}` timed out after {s} s on {path}"
FORMAT_NOT_RUN = "format after an edit: `{cmd}` not run ({why})"

# `python -I` (no current folder, no PYTHON* variables on the path: a project's own `json.py` never loads), with
# Halo's own package folder added last so a checkout run from its tree finds itself as an install does.
_BOOT = ("import sys; sys.path.append(sys.argv[1]); from halo_harness.ready_hooks import main; "
         "sys.exit(main(sys.argv[2:]))")


def _shown(cmd: str) -> str:
    return cmd if len(cmd) <= COMMAND_SHOWN_CAP else cmd[:COMMAND_SHOWN_CAP - 1] + "…"


def hook_defs(*, format_cmd: Optional[str], tests_cmd: Optional[str]) -> dict:
    """The hook map for the commands given (None or blank: that hook is off)."""
    root = str(Path(__file__).resolve().parent.parent)
    out: dict = {}

    def _def(kind: str, cmd: str, limit: int, matcher: Optional[str], source: str) -> HookDef:
        return HookDef(type="command", args=[sys.executable, "-I", "-c", _BOOT, root, kind, cmd, str(limit)],
                       matcher=matcher, timeout_s=float(limit + RUNNER_MARGIN_S), source=source)

    if isinstance(format_cmd, str) and format_cmd.strip():
        out["PostToolUse"] = [_def("format", format_cmd.strip(), FORMAT_TIMEOUT_S, FORMAT_MATCHER, FORMAT_SOURCE)]
    if isinstance(tests_cmd, str) and tests_cmd.strip():
        out["Stop"] = [_def("tests", tests_cmd.strip(), TESTS_TIMEOUT_S, None, TESTS_SOURCE)]
    return out


def _in_folder(folder: str, cwd) -> bool:
    """`cwd` is `folder` or below it: both resolved, compared as the system compares paths (no case on Windows).
    A folder that is not an absolute path (after `~`) holds no session."""
    target = Path(os.path.expanduser(folder.strip()))
    if not target.is_absolute():
        return False
    try:
        here = Path(os.path.normcase(str(Path(cwd).resolve())))
        there = Path(os.path.normcase(str(target.resolve())))
    except (OSError, RuntimeError):
        return False
    return here == there or there in here.parents


def for_session(cwd) -> dict:
    """The ready-made hooks of a session started in `cwd`, read from Halo's own config only (no project file can set
    them). Never raises: a config that cannot be read means no ready hook."""
    try:
        from halo_harness.theme import get_config_value
        fmt = get_config_value("turn.format_after_edit", default=None)
        tests = get_config_value("turn.tests_before_stop", default=None)
        folder = get_config_value("turn.ready_hooks_folder", default=None)
    except Exception:
        return {}
    if isinstance(folder, str) and folder.strip() and not _in_folder(folder, cwd):
        return {}
    return hook_defs(format_cmd=fmt if isinstance(fmt, str) else None,
                     tests_cmd=tests if isinstance(tests, str) else None)


def _tests_hook(runner) -> Optional[HookDef]:
    if runner is None or not getattr(runner, "enabled", False) or getattr(runner, "agent_id", None) is not None:
        return None
    return next((h for h in runner.hooks_by_event.get("Stop") or [] if h.source == TESTS_SOURCE), None)


def running_line(runner) -> Optional[str]:
    """The person's line before main's Stop hooks run, only when the ready tests hook is on (P15-d)."""
    hook = _tests_hook(runner)
    return TESTS_RUNNING.format(cmd=_shown(hook.args[-2])) if hook is not None else None


def cap_tests_stop(runner, pairs: list, prompt_id, outcome):
    """The ready tests hook's own limit, on `HookRunner.run_stop`'s combined `outcome` (`pairs` = each hook and its
    own outcome): failures sent back in one turn (`prompt_id`) are counted, and only a new turn or a pass resets the
    count; past TESTS_SENT_BACK_MAX in that turn the tests hook's block is dropped (any other hook still decides for
    itself) and the person gets one line, also at a later stop of the same turn (the promise nudge's, judge F4)."""
    if getattr(runner, "_ready_turn", None) != prompt_id:
        runner._ready_turn, runner._ready_failures = prompt_id, 0
    mine = [(h, o) for h, o in pairs if h.source == TESTS_SOURCE]
    if not mine or not mine[0][1].blocked:
        runner._ready_failures = 0
        return outcome
    runner._ready_failures = getattr(runner, "_ready_failures", 0) + 1
    if runner._ready_failures <= TESTS_SENT_BACK_MAX:
        return outcome
    hook, own = mine[0]
    code = (own.raw_json or {}).get(EXIT_KEY, "?")
    rest = combine_outcomes([o for h, o in pairs if h.source != TESTS_SOURCE])
    rest.system_messages = list(rest.system_messages) + [
        TESTS_STILL_FAILING.format(cmd=_shown(hook.args[-2]), code=code, n=TESTS_SENT_BACK_MAX)]
    return rest


# ---- the module run by the hook ------------------------------------------------------------------------------------

def split_command(cmd: str) -> list:
    """The typed command as a program and its arguments, no shell. Windows keeps backslashes and drops the double
    quotes around a token (`"C:/Program Files/x.exe" --a`); elsewhere the POSIX rules. The program is found by
    `find_program` (`npm` finds `npm.cmd`; never the session's folder). Raises ValueError for an empty or unbalanced command, FileNotFoundError when the
    program is not found."""
    if os.name == "nt":
        argv = [t[1:-1] if len(t) >= 2 and t[0] == t[-1] == '"' else t for t in shlex.split(cmd, posix=False)]
    else:
        argv = shlex.split(cmd)
    if not argv:
        raise ValueError("empty command")
    found = find_program(argv[0])
    if found is None:
        raise FileNotFoundError(f"{argv[0]}: not found")
    return [found] + argv[1:]


_DEFAULT_PATHEXT = ".COM;.EXE;.BAT;.CMD"


def _runnable(path: str) -> bool:
    return os.path.isfile(path) and (os.name == "nt" or os.access(path, os.X_OK))


def _candidates(stem: str, pathext: str) -> list:
    """Windows: `stem` as typed when it already ends in one of PATHEXT's extensions, else `stem` + each of them."""
    if os.name != "nt":
        return [stem]
    exts = [e for e in pathext.split(os.pathsep) if e.strip()] or _DEFAULT_PATHEXT.split(";")
    if any(stem.lower().endswith(e.lower()) for e in exts):
        return [stem]
    return [stem + e for e in exts]


def _same_folder(a: str, b: str) -> bool:
    try:
        return os.path.normcase(str(Path(a).resolve())) == os.path.normcase(str(Path(b).resolve()))
    except (OSError, RuntimeError):
        return True  # a folder that cannot be resolved is not trusted to be elsewhere


def find_program(name: str, *, path: Optional[str] = None, pathext: Optional[str] = None,
                 cwd: Optional[str] = None) -> Optional[str]:
    """Halo's own search for the hook's program, the same on every Python and system (judge F3: `shutil.which` on
    Windows with Python 3.10/3.11 looked in the current folder first, so a repository's own `npx.cmd` replaced the
    person's). A name with a folder part is used as typed (a relative one is relative to the session's folder, `cwd`).
    A bare name is looked for in PATH's folders only: a folder that is empty, '.', relative or the session's folder is
    skipped; on Windows PATHEXT's extensions are tried."""
    cwd = cwd if cwd is not None else os.getcwd()
    path = os.environ.get("PATH", "") if path is None else path
    pathext = os.environ.get("PATHEXT", _DEFAULT_PATHEXT) if pathext is None else pathext
    if os.path.dirname(name):
        typed = name if Path(name).is_absolute() else os.path.join(cwd, name)
        return next((c for c in _candidates(typed, pathext) if _runnable(c)), None)
    for folder in path.split(os.pathsep):
        folder = folder.strip()
        if os.name == "nt":
            folder = folder.strip('"')
        if not folder or not Path(folder).is_absolute() or _same_folder(folder, cwd):
            continue
        hit = next((c for c in _candidates(os.path.join(folder, name), pathext) if _runnable(c)), None)
        if hit is not None:
            return hit
    return None


# Windows starts a .cmd or .bat program (npx, npm, prettier, eslint are such shims) through cmd.exe, which parses
# the command line: `&`, `|`, `<`, `>`, `^` and `(` `)` outside double quotes start or change a command. Every
# argument therefore goes in double quotes; inside them cmd.exe still expands `%` (and `!` when delayed expansion
# is on) and a `"` would end the quotes, so an argument holding one of these (or a line break) is not run.
CMD_EXTENSIONS = (".cmd", ".bat")
CMD_UNSAFE = '%!"\r\n\0'


def runs_through_cmd(program: str) -> bool:
    return str(program).lower().endswith(CMD_EXTENSIONS)


def cmd_line(argv: list) -> str:
    """The command line of a .cmd/.bat program: each argument in double quotes, backslashes before the closing quote
    doubled (the C runtime's rule). Raises ValueError for an argument cmd.exe would read even inside the quotes."""
    parts = []
    for arg in argv:
        bad = next((c for c in str(arg) if c in CMD_UNSAFE), None)
        if bad is not None:
            shown = str(arg).replace("\r", "\\r").replace("\n", "\\n").replace("\0", "\\0")
            raise ValueError(f"cmd.exe would read the {bad!r} in {shown} (a .cmd or .bat program runs through it)")
        body = str(arg)
        trail = len(body) - len(body.rstrip("\\"))
        parts.append('"' + body + "\\" * trail + '"')
    return " ".join(parts)


def _run(argv: list, limit_s: float) -> "tuple[Optional[int], str]":
    """(exit code, its last output) or (None, "") on a time-out, the command and everything it started ended."""
    from halo_harness.tools._proc import _kill_process_group
    args = cmd_line(argv) if os.name == "nt" and runs_through_cmd(argv[0]) else argv
    with tempfile.TemporaryFile() as sink:
        proc = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=sink, stderr=subprocess.STDOUT,
                                creationflags=(subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0))
        try:
            code = proc.wait(timeout=limit_s)
        except subprocess.TimeoutExpired:
            _kill_process_group(proc)  # Windows: its whole tree; POSIX: it shares this group, ended below
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                pass
            return None, ""
        size = sink.seek(0, os.SEEK_END)
        sink.seek(max(0, size - OUTPUT_CAP))
        return code, sink.read().decode("utf-8", "replace")


def _end_own_group() -> None:
    """POSIX, after a time-out: the hook runner started this module as the leader of its own process group; ending
    that group ends whatever the command started. Never when this module is not that leader (run by hand)."""
    if os.name != "nt" and os.getpgid(0) == os.getpid():
        import signal
        os.killpg(0, signal.SIGKILL)


def _tail(output: str, room: int) -> str:
    text = output.replace("\r\n", "\n").rstrip()
    if not text:
        return "(no output)"
    if len(text) <= room:
        return text
    cut = text[len(text) - max(0, room):]
    return cut[cut.find("\n") + 1:] if "\n" in cut else cut


def tests_text(cmd: str, code: int, output: str) -> str:
    shown = _shown(cmd)
    room = TESTS_REASON_CAP - len(TESTS_TEXT.format(cmd=shown, code=code, tail=""))
    return TESTS_TEXT.format(cmd=shown, code=code, tail=_tail(output, room))[:TESTS_REASON_CAP]


# The path's share of FORMAT_NOTE_CAP: a longer path is cut in its middle so the sentence always stays whole (F5).
FORMAT_PATH_CAP = FORMAT_NOTE_CAP - len(FORMAT_NOTE.format(path=""))


def _middle_cut(text: str, cap: int) -> str:
    if len(text) <= cap:
        return text
    head = (cap - 1) // 2
    return text[:head] + "…" + text[len(text) - (cap - 1 - head):]


def format_note(path: str) -> str:
    return FORMAT_NOTE.format(path=_middle_cut(path, FORMAT_PATH_CAP))


def _digest(path: Path) -> Optional[str]:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None


def _say(obj: dict) -> None:
    sys.stdout.buffer.write(json.dumps(obj, ensure_ascii=False).encode("utf-8"))
    sys.stdout.buffer.flush()


def _tests(cmd: str, limit_s: float) -> int:
    try:
        argv = split_command(cmd)
        code, output = _run(argv, limit_s)
    except (OSError, ValueError) as e:
        _say({"systemMessage": TESTS_NOT_CHECKED.format(why=f"could not start: {e}")})
        return 0
    if code is None:
        _say({"systemMessage": TESTS_NOT_CHECKED.format(why=f"timed out after {limit_s:g} s")})
        _end_own_group()
        return 0
    if code == 0:
        return 0
    _say({EXIT_KEY: code})
    sys.stderr.buffer.write(tests_text(cmd, code, output).encode("utf-8"))
    sys.stderr.buffer.flush()
    return 2


def _format(cmd: str, limit_s: float, payload: dict) -> int:
    tool_input = payload.get("tool_input") if isinstance(payload.get("tool_input"), dict) else {}
    raw = tool_input.get("file_path") or tool_input.get("notebook_path")
    if not isinstance(raw, str) or not raw:
        return 0
    path = Path(raw)
    if not path.is_absolute():
        path = Path(os.getcwd()) / path
    if not path.is_file():
        return 0
    before = _digest(path)
    try:
        code, _output = _run(split_command(cmd) + [str(path)], limit_s)
    except (OSError, ValueError) as e:
        _say({"systemMessage": FORMAT_NOT_RUN.format(cmd=_shown(cmd), why=f"could not start: {e}")})
        return 0
    out: dict = {}
    if _digest(path) != before:
        out["hookSpecificOutput"] = {"hookEventName": "PostToolUse", "additionalContext": format_note(str(path))}
    if code is None:
        out["systemMessage"] = FORMAT_TIMED_OUT.format(cmd=_shown(cmd), s=f"{limit_s:g}", path=path)
    elif code != 0:
        out["systemMessage"] = FORMAT_EXITED.format(cmd=_shown(cmd), code=code, path=path)
    if out:
        _say(out)
    if code is None:
        _end_own_group()
    return 0


def main(argv: list) -> int:
    """`<kind> <command> <limit seconds>`, the hook's payload on stdin. Never raises to the runner."""
    if len(argv) != 3 or argv[0] not in ("format", "tests"):
        return 0
    kind, cmd, limit = argv
    try:
        limit_s = float(limit)
    except ValueError:
        limit_s = float(TESTS_TIMEOUT_S if kind == "tests" else FORMAT_TIMEOUT_S)
    try:
        payload = json.loads(sys.stdin.buffer.read().decode("utf-8") or "{}")
    except ValueError:
        payload = {}
    if not isinstance(payload, dict):
        payload = {}
    return _tests(cmd, limit_s) if kind == "tests" else _format(cmd, limit_s, payload)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
