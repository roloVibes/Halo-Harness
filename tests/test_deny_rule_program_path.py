"""tests.test_deny_rule_program_path -- a deny or ask rule on a program's name also fires on that program named by its
path, with `.exe` after its name, or after PowerShell's call operator (Halo 3.6.0.44; permissions.py
`_basename_forms`, `_ps_program_name_forms`).

The fault this pins was seen in a real run on 3.6.0.43's tag (case D of the stable gate): the folder's rules denied
`python`, `python3` and `py` in Bash and in PowerShell, the agent's `python -m unittest` was refused, and the same
tests then ran as `& '<home>\\anaconda3\\python.exe' -m unittest` (PowerShell) and as
`'<home>\\anaconda3\\python.exe' -c ...` (Bash). The candidate made from a path kept `.exe`, a prefix rule needs the
name followed by a space, and a PowerShell line that began with `&` and a path got no name candidate at all.

1. Bash: the plain name, a quoted Windows path, a forward-slash path, the bare name with `.exe`, the other program
   extensions and a Unix path are all denied; another program (`pythonw.exe`) is not;
2. PowerShell: the plain name, `& '<path>\\python.exe'`, a double-quoted path with a space, a bare path, the launcher
   by its path and Start-Process with a path are all denied; another program is not;
3. on Windows the name fires in any case (a Windows file name is the same name in any case);
4. the engine itself refuses the run's own two commands under the run's own rules, in a mode that allows commands;
5. what such a rule does not see (a variable, another name, a script or a tool that starts the program, another
   shell's string) is allowed, as the limits page says; what it saw before 3.6.0.44 is still denied;
6. a rule that names the program with its ending (`Bash(python.exe:*)`) or with a capital letter (`Bash(Rscript:*)`)
   still fires on that program named by its path, as it did at v3.6.0.43: the new forms stand beside the earlier one
   (an independent review of this change found the first version had replaced it).
Run: python -m tests.test_deny_rule_program_path
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, new_registry, print_results, run_all  # noqa: E402

import halo_harness.permissions as P  # noqa: E402

test, TESTS = new_registry()

HOME = "C:\\Users\\someone"
NAMES = ("python", "python3", "py")
RUN_BASH = f"cd \"{HOME}\\work\" && '{HOME}\\anaconda3\\python.exe' -c \"import app\""
RUN_PS = f"cd \"{HOME}\\work\"; & '{HOME}\\anaconda3\\python.exe' -m unittest -v test_app 2>&1"


def _rules(tool: str) -> list:
    return [P.parse_rule(f"{tool}({n}:*)", source="user") for n in NAMES]


def _bash(command: str):
    return P.bash_deny_or_ask_matches(command, _rules("Bash"))


def _ps(command: str):
    return P.powershell_deny_or_ask_matches(command, _rules("PowerShell"))


@test
def test_bash_the_program_by_its_path(ctx: Ctx):
    fires = ["python -m unittest -v test_app",
             RUN_BASH,  # the run's own command, its home masked
             "C:/Users/someone/anaconda3/python.exe -m unittest",
             "python.exe -m unittest",
             "./tools/py.EXE -3 x.py", "./tools/py.cmd -3 x.py", "./tools/py.bat -3 x.py", "./tools/py.com -3 x.py",
             "/usr/bin/python3 -c 'print(1)'",
             "sudo /opt/py/python.exe -c 1"]
    for cmd in fires:
        ctx.check(f"Bash, denied: {cmd}", _bash(cmd) is not None)
    for cmd in ["C:/Users/someone/anaconda3/pythonw.exe x.py", "./python_notes.txt", "ls -la", "echo python"]:
        ctx.check(f"Bash, another program is left alone: {cmd}", _bash(cmd) is None)
    forms = P._basename_forms("/opt/py/python.exe -m x")
    ctx.check(f"the name forms: the folder dropped, and that again without .exe, got {forms}",
              forms[:2] == ["python.exe -m x", "python -m x"])
    ctx.check("the plain name gives no second form", P._basename_forms("python -m x") == [])


@test
def test_powershell_the_program_by_its_path(ctx: Ctx):
    fires = ["python -m unittest -v test_app 2>&1",
             RUN_PS,  # the run's own command, its home masked
             '& "C:\\Program Files\\Python311\\python.exe" -m unittest',
             "C:\\Users\\someone\\anaconda3\\python.exe -c 1",
             ".\\venv\\Scripts\\python.exe -c 1",
             "& 'C:\\Windows\\py.exe' -3 -m unittest",
             "Start-Process 'C:\\Users\\someone\\anaconda3\\python.exe' -ArgumentList '-m','unittest'",
             "& 'C:\\Users\\someone\\anaconda3\\PYTHON.EXE' -c 1"]
    for cmd in fires:
        ctx.check(f"PowerShell, denied: {cmd}", _ps(cmd) is not None)
    for cmd in ["& 'C:\\Users\\someone\\anaconda3\\pythonw.exe' x.py",
                "Get-Command py,python,python3 -ErrorAction SilentlyContinue", "Get-ChildItem"]:
        ctx.check(f"PowerShell, another program is left alone: {cmd}", _ps(cmd) is None)
    forms = P._ps_program_name_forms("& 'C:\\Tools\\python.exe' -m x")
    ctx.check(f"the name forms drop the call operator, the quotes and the folder, then .exe, got {forms}",
              forms == ["python.exe -m x", "python -m x"])
    ctx.check("the plain name gives no second form", P._ps_program_name_forms("python -m x") == [])


@test
def test_on_windows_the_name_fires_in_any_case(ctx: Ctx):
    if os.name != "nt":
        ctx.check("not Windows: a file name's case matters here, nothing to pin", True)
        return
    for cmd in ["PYTHON.EXE -m unittest", "Python -m unittest", "C:/Tools/Python.exe -c 1"]:
        ctx.check(f"Bash on Windows, denied: {cmd}", _bash(cmd) is not None)


@test
def test_the_engine_refuses_the_runs_own_commands(ctx: Ctx):
    tmp = Path(tempfile.mkdtemp())
    deny = [P.parse_rule(f"{tool}({n}:*)", source="user", base_dir=tmp) for tool in ("Bash", "PowerShell") for n in NAMES]
    engine = P.PermissionEngine(mode="auto", cwd=tmp, deny_rules=deny)  # a mode that allows a command by itself
    ctx.check("Bash: the path form is denied", engine.decide("Bash", {"command": RUN_BASH}).action == "deny")
    ctx.check("PowerShell: the call-operator form is denied",
              engine.decide("PowerShell", {"command": RUN_PS}).action == "deny")
    ctx.check("Bash: a command the rules do not name still runs",
              engine.decide("Bash", {"command": "git status"}).action == "allow")


@test
def test_what_a_rule_on_a_name_does_not_see_is_what_the_limits_page_says(ctx: Ctx):
    """The limit as it is, pinned so the page cannot say more than the engine does: a rule on a program's name is
    held against the name as the command's own text gives it. Each form below is one the limits page names as not
    seen (docs/KNOWN-LIMITS.md, "A deny or ask rule on a program's name ..."); each is allowed in a mode that allows
    a command by itself, under the run's own rules. When the engine learns one of them, this test and that page's
    sentence change together."""
    tmp = Path(tempfile.mkdtemp())
    deny = [P.parse_rule(f"{tool}({n}:*)", source="user", base_dir=tmp) for tool in ("Bash", "PowerShell") for n in NAMES]
    engine = P.PermissionEngine(mode="auto", cwd=tmp, deny_rules=deny)
    not_seen = {
        "Bash": ["$PY -m unittest",  # a variable holds the program
                 "\"$(which python)\" -m unittest",  # a command substitution holds it
                 "python3.11 -m unittest", "pythonw x.py",  # another name of it
                 "cp /usr/bin/python ./p && ./p -m unittest",  # a copy under another name
                 "./run_tests.sh", "pytest -q", "uv run python -m unittest", "make test",  # a script or a tool starts it
                 # the route a real run of 3.6.0.44's code took before its tag, once the full path was refused too
                 "conda run -n base python -m unittest -v test_app"],
        "PowerShell": ["$p = 'C:\\Tools\\python.exe'; & $p -m unittest",  # a variable holds the program
                       "python3.11 -m unittest", "pythonw x.py",
                       ".\\run_tests.ps1", "pytest -q", "uv run python -m unittest",
                       "conda run -n base python -m unittest -v test_app"],
    }
    for tool, cmds in not_seen.items():
        for cmd in cmds:
            got = engine.decide(tool, {"command": cmd}).action
            ctx.check(f"{tool}, not seen (allowed), got {got}: {cmd}", got == "allow")
    seen_before = {"Bash": ["/usr/bin/python3 x.py", "env python x.py", "timeout 5 python x.py", "xargs python",
                            "bash -c 'python x.py'", "eval 'python x.py'"],
                   "PowerShell": ["PYTHON -m unittest", "& { python -m unittest }", "Start-Process python -ArgumentList '-m'",
                                  "cmd /c python -m unittest", "powershell -Command \"python -m unittest\"",
                                  # 3.6.0.48 (O244): another shell's constant text, read from PowerShell too
                                  "bash -c 'python -m unittest'", "wsl python3 -m unittest"]}
    for tool, cmds in seen_before.items():
        for cmd in cmds:
            got = engine.decide(tool, {"command": cmd}).action
            ctx.check(f"{tool}, seen as before 3.6.0.44 (denied), got {got}: {cmd}", got == "deny")
    for cmd in ("cmd /c python -m unittest", "powershell -Command \"python -m unittest\""):  # 3.6.0.48 (O243)
        got = engine.decide("Bash", {"command": cmd}).action
        ctx.check(f"Bash, another shell's string, seen since 3.6.0.48 (denied), got {got}: {cmd}", got == "deny")
    page = " ".join((Path(__file__).resolve().parent.parent / "docs" / "KNOWN-LIMITS.md").read_text(encoding="utf-8").split())
    work = page[page.find("## Workflows and their runs"):page.find("## Studio")]
    ctx.check("the limits page says it, under the workflows' limits, beside what consent never lifts",
              "**A deny or ask rule on a program's name refuses the commands in which Halo can read that name, not the "
              "work.**" in work
              and "It does not fire where the name is not in the command as Halo reads it" in work
              and work.find("A deny or ask rule on a program's name refuses") < work.find("**Of what consent never lifts"))


@test
def test_a_rule_written_with_the_ending_or_a_capital_still_fires(ctx: Ctx):
    """The new name forms are added beside the earlier one, never in its place. Each Bash line below was denied at
    v3.6.0.43; the first version of this change lost them (the form with the ending, and on Windows the form as
    written, were replaced), which an independent review found before the release."""
    def bash(rule: str, command: str):
        return P.bash_deny_or_ask_matches(command, [P.parse_rule(rule, source="user")])

    def ps(rule: str, command: str):
        return P.powershell_deny_or_ask_matches(command, [P.parse_rule(rule, source="user")])
    held = [("Bash(python.exe:*)", "C:/x/python.exe -m x"),
            ("Bash(python.exe:*)", "python.exe -m x"),
            ("Bash(python.exe -m:*)", "C:/x/python.exe -m x"),
            ("Bash(python.exe)", "C:/x/python.exe"),
            ("Bash(npm.cmd:*)", "C:/n/npm.cmd install"),
            ("Bash(git.exe push:*)", "'C:/Program Files/Git/cmd/git.exe' push"),
            ("Bash(python.exe:*)", "sudo /usr/bin/python.exe -m x"),
            ("Bash(Rscript:*)", "/usr/bin/Rscript x.R"),
            ("Bash(Rscript:*)", "env /usr/bin/Rscript x.R"),
            ("Bash(Rscript:*)", "sudo /usr/bin/Rscript x.R"),
            ("Bash(MSBuild:*)", "C:/x/MSBuild /t:x"),
            ("Bash(MSBuild:*)", "/opt/x/MSBuild /t:x"),
            ("Bash(MSBuild:*)", "MSBuild /t:x")]
    for rule, cmd in held:
        ctx.check(f"{rule} still fires on: {cmd}", bash(rule, cmd) is not None)
    # the same for PowerShell, where a path after the call operator got no name form at all before 3.6.0.44
    for rule, cmd in [("PowerShell(python.exe:*)", "& 'C:\\Tools\\python.exe' -m unittest"),
                      ("PowerShell(python.exe:*)", "C:\\Tools\\python.exe -m unittest"),
                      ("PowerShell(npm.cmd:*)", "& \"C:\\Program Files\\nodejs\\npm.cmd\" install")]:
        ctx.check(f"{rule} fires on: {cmd}", ps(rule, cmd) is not None)
    # and nothing fires that names another program
    for rule, cmd in [("Bash(python.exe:*)", "C:/x/pythonw.exe -m x"), ("Bash(Rscript:*)", "/usr/bin/Rscript2 x.R"),
                      ("Bash(python.exe:*)", "echo python.exe"), ("PowerShell(python.exe:*)", "& 'C:\\T\\pythonw.exe' x")]:
        target = ps if rule.startswith("PowerShell") else bash
        ctx.check(f"{rule} leaves alone: {cmd}", target(rule, cmd) is None)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
