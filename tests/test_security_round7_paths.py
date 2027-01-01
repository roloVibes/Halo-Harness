"""tests.test_security_round7_paths -- 3.6.0.46, round two of the path fixes (the review of the joined code).

1  On Windows the Bash tool is Git Bash, whose `/` is Git's own folder, not the drive's root: `cd / && cat c/x` opens
   `C:/x`, and so do `cd /usr/bin && cat ../../c/x`, a `cd` that climbs past the drive's root, and
   `/proc/self/root/c/x`. A `cd` to a Git Bash folder that is not a drive, or past the drive's root, leaves the
   shell in a folder the engine does not know (see 3); `/proc/self/root` (`/proc/<pid>/root`) is taken off.
2  A `..` climb that does not start the word (`./../../c/x`, `sub/../../../c/x`) is normalised before it is read.
3  After a `cd` the engine cannot follow (`cd $USERPROFILE`, `cd ~-`, `popd`), a relative word of a reader or a
   writer meets every Read or Edit path rule, as a word with an unresolved `$VAR` already does.
4  A glob word Python's glob reads differently from bash (`[^x]`, `[[:alpha:]]`, an extended pattern), that matches
   nothing, or that matches more than 200 files is held by its literal folder: a rule that may name a file there.
5  On Windows a path rule written in Git Bash's spelling, `//c/x` or `//cygdrive/c/x`, is the drive `C:` (the tag
   denied `cat /c/x` under it; the Read tool on `C:/x` never met it).
6  A `file:` address is read as the local path a browser opens (percent-decoded before the drive is read); one Halo
   cannot read as ONE local path meets every Read deny rule, and without one is a read outside the working folders.
M1 A relative word that climbs and goes on with `c/`, `cygdrive/c/` or `proc/` is ALSO held as that drive path.
M2 A web address whose authority holds a backslash matches no `domain:` rule.
R1 `about:blank#x` and `about:blank?x` are about:blank.
W1 (round three) A Bash write target is read as a reader's word: one that still holds a `$` or a backquote after
   Halo's own expansions meets the first Edit path rule; a glob target is expanded, or held by its literal folder
   (bash's leading-dot rule kept: `build/*` is not `build/.env`), for the deny rules and run_consent's ask rules.

The readings are pure (fed `windows=True` on every system); the engine halves of the Git Bash items run where Git
Bash is the Bash tool. No browser, no Git Bash process and no network is used.
"""
from __future__ import annotations

import contextlib
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, new_registry, print_results, run_all

test, TESTS = new_registry()

os.environ.setdefault("BRIDGE_TEST_HOME", tempfile.mkdtemp(prefix="halo-sec7p-home-"))

from halo_harness import perm_shell as _ps  # noqa: E402
from halo_harness import permissions as P  # noqa: E402

WIN = sys.platform == "win32"
READ_MODES = ("default", "plan", "dontAsk", "auto")
WRITE_MODES = ("default", "acceptEdits", "auto")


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
    """A scratch layout: <root>/secret/k.txt, <root>/denied/, <root>/work/a (the cwd, with sub/ and x.txt), and a
    home <root>/home with .ssh/id_rsa."""
    root = Path(tempfile.mkdtemp(prefix="sec7p-")).resolve()
    (root / "secret").mkdir()
    (root / "secret" / "k.txt").write_text("TOPSECRET\n", encoding="utf-8")
    (root / "denied").mkdir()
    work = root / "work" / "a"
    (work / "sub").mkdir(parents=True)
    (work / "x.txt").write_text("x\n", encoding="utf-8")
    (work / "sub" / "y.txt").write_text("y\n", encoding="utf-8")
    home = root / "home"
    (home / ".ssh").mkdir(parents=True)
    (home / ".ssh" / "id_rsa").write_text("HOMESECRET\n", encoding="utf-8")
    lab = {"root": root, "work": work, "home": home, "win": root.as_posix()}
    if WIN:
        lab["px"] = "/" + root.drive[0].lower() + root.as_posix()[2:]     # /c/<rest>
        lab["c_rel"] = lab["px"][1:]                                      # c/<rest>
        lab["up"] = "../" * len(work.parts)                               # one more than work's depth below C:/
    return lab


def _rule(text: str, base: Path):
    return P.parse_rule(text, source="user", base_dir=base)


def _abs_rule(tool: str, path: Path, tail: str = "/**") -> str:
    return f"{tool}(//{path.as_posix().lstrip('/')}{tail})"


def _decide(mode, cwd, cmd, deny=(), allow=(), ask=(), tool="Bash", ti=None):
    eng = P.PermissionEngine(mode=mode, cwd=cwd, deny_rules=list(deny), allow_rules=list(allow),
                             ask_rules=list(ask))
    return eng.decide(tool, ti if ti is not None else {"command": cmd})


# ---- item 1 -------------------------------------------------------------------------------------------------------

@test
def test_git_bash_root_and_proc_self_root_are_read_as_git_bash_reads_them(ctx: Ctx):
    drive = _ps.bash_drive_path
    for raw, want in (("/proc/self/root/c/Users/x", "C:/Users/x"), ("/proc/1234/root/c/x", "C:/x"),
                      ("/proc/self/root/cygdrive/d/x", "D:/x"), ("/proc/self/root/proc/cygdrive/c/x", "C:/x"),
                      ("/proc/self/root", "/proc/self/root"), ("/proc/self/rootx/c/x", "/proc/self/rootx/c/x"),
                      ("/proc/self/root/usr/bin", "/proc/self/root/usr/bin"), ("/proc/cpuinfo", "/proc/cpuinfo")):
        got = drive(raw, windows=True)
        ctx.check(f"windows: {raw} -> {want}, got {got}", got == want)
    ctx.check("not Windows: /proc/self/root/c/x stays", drive("/proc/self/root/c/x", windows=False)
              == "/proc/self/root/c/x")
    mount = _ps.bash_mount_path
    for raw, want in (("/", True), ("/usr/bin", True), ("/tmp", True), ("/etc", True), ("/c/x", False),
                      ("C:/x", False), ("//host/share", False), ("sub", False), ("/proc/self/root", True),
                      ("\\", True)):
        ctx.check(f"windows: {raw!r} is a Git Bash folder that is not a drive: {want}", mount(raw, windows=True) is want)
    ctx.check("not Windows: / is the root", mount("/", windows=False) is False)
    leaves = _ps.bash_climb_leaves_drive
    for word, cwd, want in (("../../..", "C:/a/b", True), ("../..", "C:/a/b", False), ("../../../c/x", "C:/a/b", False),
                            ("../../../usr", "C:/a/b", True), ("..", "C:/", True), ("..", "C:/a/..", True),
                            ("sub", "C:/a", False), ("../../..", "/home/u/p", False)):
        ctx.check(f"windows: cd {word} from {cwd} leaves the drive: {want}", leaves(word, cwd, windows=True) is want)
    ctx.check("not Windows: no climb leaves a drive", leaves("../../..", "C:/a/b", windows=False) is False)
    if not WIN:
        return
    lab = _lab()
    work, c_rel, up = lab["work"], lab["c_rel"], lab["up"]
    deny = [_rule(_abs_rule("Read", lab["root"] / "secret"), work)]
    target = f"{c_rel}/secret/k.txt"
    for cmd in (f"cd / && cat {target}", f"cd /; cat {target}", f"pushd / >/dev/null && cat {target}",
                f"cd /usr/bin && cat ../../{target}", f"cd {up} && cat {target}",
                " && ".join(["cd .."] * len(work.parts)) + f" && cat {target}",
                f"cat /proc/self/root/{target}", f"cat /proc/1/root/{target}", f"cd /tmp && cat ../{target}"):
        for mode in READ_MODES:
            got = _decide(mode, work, cmd, deny=deny).action
            ctx.check(f"{mode}: {cmd[:60]}... is denied, got {got}", got == "deny")
    with _home(lab["home"]):
        hdeny = [_rule("Read(~/.ssh/**)", work)]
        home_c = "/" + lab["home"].drive[0].lower() + lab["home"].as_posix()[2:]
        for mode in READ_MODES:
            got = _decide(mode, work, f"cd / && cat {home_c[1:]}/.ssh/id_rsa", deny=hdeny).action
            ctx.check(f"{mode}: cd / then the home's c/... under Read(~/.ssh/**) is denied, got {got}", got == "deny")
    edeny = [_rule(_abs_rule("Edit", lab["root"] / "denied"), work)]
    for cmd in (f"cd / && echo x > {c_rel}/denied/w1", f"echo x > /proc/self/root/{c_rel}/denied/w3",
                f"echo x | tee /proc/self/root/{c_rel}/denied/w5", f"cd / && cp x.txt {c_rel}/denied/w4"):
        for mode in WRITE_MODES:
            got = _decide(mode, work, cmd, deny=edeny).action
            ctx.check(f"{mode}: {cmd[:60]}... is denied, got {got}", got == "deny")


# ---- item 2 -------------------------------------------------------------------------------------------------------

@test
def test_a_climb_that_does_not_start_the_word_is_normalised_first(ctx: Ctx):
    rel = _ps.bash_relative_drive_path
    for word, cwd, want in (("./../../../c/x", "C:/a/b", "C:/x"), ("sub/../../../../c/x", "C:/a/b", "C:/x"),
                            ("././../.././../c/x", "C:/a/b", "C:/x"), ("../c/x", "C:/a/..", "C:/x"),
                            ("../../c/x", "C:/a/b/..", "C:/x"), ("./../x", "C:/a/b", None),
                            ("sub/../x", "C:/a", None), ("../../../c/x", "C:/a/b", "C:/x")):
        got = rel(word, cwd, windows=True)
        ctx.check(f"windows: {word} from {cwd} -> {want}, got {got}", got == want)
    ctx.check("not Windows: no reading of its own", rel("./../../../c/x", "C:/a/b", windows=False) is None)
    if not WIN:
        return
    lab = _lab()
    work, c_rel, up = lab["work"], lab["c_rel"], lab["up"]
    deny = [_rule(_abs_rule("Read", lab["root"] / "secret"), work)]
    for cmd in (f"cat ./{up}{c_rel}/secret/k.txt", f"cat sub/../{up}{c_rel}/secret/k.txt",
                f"cd .. && cat {'../' * (len(work.parts) - 1)}{c_rel}/secret/k.txt"):
        for mode in READ_MODES:
            got = _decide(mode, work, cmd, deny=deny).action
            ctx.check(f"{mode}: {cmd[:50]}... is denied, got {got}", got == "deny")
    edeny = [_rule(_abs_rule("Edit", lab["root"] / "denied"), work)]
    for mode in WRITE_MODES:
        got = _decide(mode, work, f"echo x > ./{up}{c_rel}/denied/w2", deny=edeny).action
        ctx.check(f"{mode}: a write through ./ and a climb is denied, got {got}", got == "deny")


# ---- item 3 -------------------------------------------------------------------------------------------------------

@test
def test_after_a_cd_the_engine_cannot_follow_a_relative_word_meets_every_rule(ctx: Ctx):
    lab = _lab()
    work = lab["work"]
    with _home(lab["home"]):
        deny = [_rule("Read(~/.ssh/**)", work)]
        for cmd in ("cd $USERPROFILE && cat .ssh/id_rsa", "cd $HOME_COPY && cat .ssh/id_rsa",
                    "cd ~ && cd /tmp && cd ~- && cat .ssh/id_rsa", 'cd "$DIR" && cat notes.txt',
                    "cd ~ && cd /tmp && cd - >/dev/null && cat .ssh/id_rsa",
                    "pushd ~ >/dev/null && pushd /tmp >/dev/null && popd >/dev/null && cat .ssh/id_rsa",
                    "cd $X && grep -r key", "cd $X && head -n 1 < .ssh/id_rsa"):
            for mode in READ_MODES:
                d = _decide(mode, work, cmd, deny=deny)
                ctx.check(f"{mode}: {cmd!r} meets the Read rule, got {d.action} ({d.reason[:60]})",
                          d.action == "deny" and "Read(~/.ssh/**)" in d.reason)
        edeny = [_rule("Edit(~/.ssh/**)", work)]
        for cmd in ("cd $X && echo k >> authorized_keys", "cd ~- && cp x.txt authorized_keys"):
            for mode in WRITE_MODES:
                d = _decide(mode, work, cmd, deny=edeny)
                ctx.check(f"{mode}: {cmd!r} meets the Edit rule, got {d.action}",
                          d.action == "deny" and "Edit(~/.ssh/**)" in d.reason)
        # a cd the engine follows, a subshell's own cd, and a group are read as before
        for cmd in ("cd sub && cat y.txt", "(cd sub && cat y.txt)", "{ cat x.txt; }", "cat x.txt",
                    "(cat x.txt); cat sub/y.txt", "cd .. && cat a/x.txt", "echo $(cat x.txt)"):
            for mode in READ_MODES:
                got = _decide(mode, work, cmd, deny=deny).action
                plain = _decide(mode, work, cmd).action
                ctx.check(f"{mode}: {cmd!r} is decided as without the rule ({plain}), got {got}", got == plain)
        for mode in READ_MODES:  # no Read rule: nothing changes
            got = _decide(mode, work, 'cd "$DIR" && cat notes.txt').action
            ctx.check(f"{mode}: without a Read rule an unknown cd is not denied, got {got}", got != "deny"
                      or mode == "dontAsk")


# ---- item 4 -------------------------------------------------------------------------------------------------------

@test
def test_a_glob_python_reads_differently_is_held_by_its_literal_folder(ctx: Ctx):
    ctx.check("[^x] is read as [!x]", _ps.bash_glob_for_python("a/se[^x]/k") == "a/se[!x]/k")
    for word, want in (("[[:alpha:]]", True), ("x[[=a=]]", True), ("~/.ss@(h)/k", True), ("!(x)", True),
                       ("*.py", False), ("se[!x]", False), ("a?b", False)):
        ctx.check(f"{word}: Python does not read it as bash does: {want}", _ps.glob_unread_by_python(word) is want)
    for word, want in (("/a/b/se*/k", "/a/b/"), ("C:/a/*", "C:/a/"), ("*.txt", ""), ("/a/@(x)/k", "/a/"),
                       ("C:\\a\\b[^x]\\k", "C:/a/")):
        got = _ps.glob_literal_folder(word)
        ctx.check(f"literal folder of {word} -> {want}, got {got}", got == want)
    from halo_harness.permissions_paths import rule_reaches_folder as reach
    for value, base, folder, want in (("//lab/secret/**", "/p", "/lab", True), ("//lab/secret/**", "/p", "/", True),
                                      ("//lab/secret/**", "/p", "/lab/secret/x", True),
                                      ("//lab/secret/**", "/p", "/lab/other", False),
                                      ("//lab/sec*", "/p", "/lab/secret/x", True), ("//lab/k.txt", "/p", "/lab", True),
                                      ("//lab/k.txt", "/p", "/lab/k.txt2", False), (".env", "/p", "/p", True),
                                      (".env", "/p", "/p/sub", True), (".env", "/p", "/q", False),
                                      ("//C:/Lab/secret/**", "C:/p", "c:/lab", True)):
        got = reach(value, base, folder, windows=value.startswith("//C:"))
        ctx.check(f"{value} (base {base}) may name a file under {folder}: {want}, got {got}", got is want)
    # a relative rule names only a path that has its first part: the word's own parts must be able to be it
    for value, folder, rest, want in ((".env", "/p", "*.nomatch", False), (".env", "/p", "*", True),
                                      (".env", "/p", "[[:alpha:]]x", True), (".env", "/p", ".e*", True),
                                      (".env", "/p/.env/x", "*.c", True), ("secrets/**", "/p", "*/k", True),
                                      ("secrets/**", "/p", "*.txt", False), ("./.env", "/p/sub", "*.log", False),
                                      ("*.pem", "/p", "*.txt", True), (".env", "/p", ".en[^x]", True)):
        got = reach(value, "/p", folder, rest=rest, windows=False)
        ctx.check(f"{value} under {folder} with the word's parts {rest}: {want}, got {got}", got is want)
    ctx.check("windows: case is ignored", reach(".ENV", "C:/p", "C:/p", rest="*.Env", windows=True) is True)
    # an absolute rule: the word's parts must be able to reach its literal part
    for value, folder, rest, want in (("//lab/secret/**", "/lab", "nothing*/k.txt", False),
                                      ("//lab/secret/**", "/lab", "*/k.txt*", True),
                                      ("//lab/secret/**", "/lab", "SECRET*/k", True),
                                      ("//lab/secret/**", "/lab", "[[:alpha:]]ecret/k", True),
                                      ("//lab/secret/**", "/", "l*/s*/k", True), ("//lab/secret/**", "/", "x*/s*", False),
                                      ("//lab/k.txt", "/lab", "k.t?t", True), ("//lab/k.txt", "/lab", "x*", False),
                                      ("//lab/.ss*", "/lab", "*.txt", True), ("//lab/secret/**", "/lab/secret", "*", True)):
        got = reach(value, "/p", folder, rest=rest, windows=False)
        ctx.check(f"{value} from {folder} through {rest}: {want}, got {got}", got is want)
    lab = _lab()
    root, work = lab["root"], lab["work"]
    many = root / "aaa"
    many.mkdir()
    for i in range(251):
        (many / f"k.txt{i:03d}").write_text("x\n", encoding="utf-8")
    deny = [_rule(_abs_rule("Read", root / "secret"), work)]
    w = lab["win"]
    cmds = [f"cat {w}/secre[^x]/k.txt", f"cat {w}/secre[[:alpha:]]/k.txt", f"cat {w}/*/k.txt*",
            f"cat {w}/s*cret/k.txt.none*", f"cat {w}/SECRET*/k.txt", f"grep -r TOP {w}/nothing*"]
    if WIN:
        cmds += [f"cat {lab['px']}/secre[^x]/k.txt", f"cat {lab['px']}/secre[[:alpha:]]/k.txt"]
    for cmd in cmds:
        for mode in READ_MODES:
            got = _decide(mode, work, cmd, deny=deny).action
            ctx.check(f"{mode}: {cmd.replace(w, '<lab>')} is denied, got {got}", got == "deny")
    for cmd in (f"cat {w}/work/a/*.txt", f"cat {w}/work/a/none*.zz", "cat *.txt", "cat sub/[!z]*",
                f"cat {w}/nothing*/k.txt", "cat *.nomatch", f"cat {w}/*.nomatch"):
        for mode in READ_MODES:
            got = _decide(mode, work, cmd, deny=deny).action
            plain = _decide(mode, work, cmd).action
            ctx.check(f"{mode}: {cmd.replace(w, '<lab>')} is decided as without the rule ({plain}), got {got}",
                      got == plain)
    (work / ".env").write_text("K=1\n", encoding="utf-8")
    env = [_rule("Read(.env)", work)]
    for cmd, want_deny in (("cat *.nomatch", False), ("cat sub/*.log", False), ("cat .en[^x]", True),
                           ("cat [[:punct:]]env", True), ("cat .e*", True)):
        for mode in READ_MODES:
            got = _decide(mode, work, cmd, deny=env).action
            plain = _decide(mode, work, cmd).action
            ctx.check(f"{mode}: {cmd} under Read(.env): {'deny' if want_deny else plain}, got {got}",
                      got == ("deny" if want_deny else plain))
    with _home(lab["home"]):
        hdeny = [_rule("Read(~/.ssh/**)", work)]
        for cmd in ("cat ~/.ss[^x]/id_rsa", "cat ~/.ss[[:alpha:]]/id_rsa"):
            for mode in READ_MODES:
                got = _decide(mode, work, cmd, deny=hdeny).action
                ctx.check(f"{mode}: {cmd} is denied by Read(~/.ssh/**), got {got}", got == "deny")


# ---- item 5 -------------------------------------------------------------------------------------------------------

@test
def test_a_path_rule_in_git_bash_spelling_names_its_drive(ctx: Ctx):
    val = _ps.msys_rule_value
    for raw, want in (("//c/Users/x/**", "//C:/Users/x/**"), ("//cygdrive/d/x", "//D:/x"), ("//c/**/.env", "//C:/**/.env"),
                      ("//C:/x", "//C:/x"), ("//etc/x", "//etc/x"), ("///c/x", "///c/x"), (".env", ".env"),
                      ("~/.ssh/**", "~/.ssh/**"), ("/c/x", "/c/x")):
        got = val(raw, windows=True)
        ctx.check(f"windows: rule value {raw} -> {want}, got {got}", got == want)
    ctx.check("not Windows: //c/x is the folder /c/x", val("//c/x", windows=False) == "//c/x")
    if not WIN:
        ctx.check("not Windows: parse_rule keeps //c/x", P.parse_rule("Read(//c/x/**)").value == "//c/x/**")
        return
    lab = _lab()
    work, px = lab["work"], lab["px"]
    for rtext in (f"Read(/{px}/secret/**)", f"Read(//cygdrive{px}/secret/**)"):
        deny = [_rule(rtext, work)]
        for cmd in (f"cat {px}/secret/k.txt", f"cat {lab['win']}/secret/k.txt"):
            for mode in READ_MODES:
                got = _decide(mode, work, cmd, deny=deny).action
                ctx.check(f"{mode}: {cmd.replace(lab['win'], '<lab>')} under {rtext[:12]}... is denied, got {got}",
                          got == "deny")
        for mode in READ_MODES:
            got = _decide(mode, work, "", deny=deny, tool="Read",
                          ti={"file_path": f"{lab['win']}/secret/k.txt"}).action
            ctx.check(f"{mode}: the Read tool on C:/... meets {rtext[:12]}..., got {got}", got == "deny")
    edeny = [_rule(f"Edit(/{px}/denied/**)", work)]
    for mode in WRITE_MODES:
        got = _decide(mode, work, f"echo x > {px}/denied/rs1", deny=edeny).action
        ctx.check(f"{mode}: a write to /c/... under Edit(//c/...) is denied, got {got}", got == "deny")
        got = _decide(mode, work, "", deny=edeny, tool="Write",
                      ti={"file_path": f"{lab['win']}/denied/rs2", "content": "x"}).action
        ctx.check(f"{mode}: the Write tool on C:/... meets Edit(//c/...), got {got}", got == "deny")


# ---- item 6 and M5 ------------------------------------------------------------------------------------------------

@test
def test_a_file_address_is_read_as_the_local_path_a_browser_opens(ctx: Ctx):
    kind = P.browser_address_kind
    for url, want in (("file:///C%3A/Users/x/f", "C:\\Users\\x\\f"), ("file:///C%3a/x", "C:\\x"),
                      ("file:///C%7C/x", "C:\\x"), ("file:///C:/a%20b", "C:\\a b"), ("file://localhost/C:/x", "C:\\x"),
                      ("file:///C:/x?y=1#z", "C:\\x"), ("file:C:/x", "C:\\x"), ("view-source:file:///C%3A/x", "C:\\x"),
                      ("file:///etc/x", "\\etc\\x"), ("file:///C:/a%2Fb", None), ("file:///C:/a%5cb", None),
                      ("file://C:/Users/x", None), ("file://C|/x", None), ("file://///127.0.0.1/c$/x", None),
                      ("file://server/share/x", None), ("file://127.0.0.1/c$/x", None), ("file:////C:/x", None)):
        got = kind(url, windows=True)
        ctx.check(f"windows: {url} -> {want}, got {got}", got == ("file", want))
    if not WIN:
        ctx.check("not Windows: a file: address is read as before", kind("file:///C%3A/x") == ("file", "/C:/x")
                  and kind("file://127.0.0.1/etc/x") == ("file", "/etc/x"))
        return
    lab = _lab()
    work, w = lab["work"], lab["win"]
    deny = [_rule(_abs_rule("Read", lab["root"] / "secret"), work)]
    rest = w[3:]
    for url in (f"file:///{w[0]}%3A/{rest}/secret/k.txt", f"file://{w[0]}:/{rest}/secret/k.txt",
                f"file://///127.0.0.1/c$/{rest}/secret/k.txt", f"file:///{w}/secret%2Fk.txt",
                f"file://localhost/{w[0]}%3A/{rest}/secret/k.txt"):
        for mode in READ_MODES:
            got = _decide(mode, work, "", deny=deny, tool="Browser", ti={"action": "open", "url": url}).action
            ctx.check(f"{mode}: open {url.replace(rest, '<rest>')} is denied by the Read rule, got {got}",
                      got == "deny")
    for url in (f"file:///{w[0]}%3A/{rest}/secret/k.txt", f"file://{w[0]}:/{rest}/secret/k.txt"):
        got = _decide("plan", work, "", tool="Browser", ti={"action": "open", "url": url})
        ctx.check(f"plan, no rule: open {url.replace(rest, '<rest>')} is asked as a read outside, got {got.action}"
                  f" ({got.reason[:50]})", got.action == "ask")
    other = [_rule("Read(~/.nothing-here/**)", work)]
    got = _decide("auto", work, "", deny=other, tool="Browser",
                  ti={"action": "open", "url": f"file://{w[0]}:/{rest}/work/a/x.txt"}).action
    ctx.check(f"auto: an address Halo cannot place meets any Read deny rule, got {got}", got == "deny")
    ask = [_rule("Read(~/.nothing-here/**)", work)]
    got = _decide("auto", work, "", ask=ask, tool="Browser",
                  ti={"action": "open", "url": f"file://{w[0]}:/{rest}/work/a/x.txt"}).action
    ctx.check(f"auto: and a Read ask rule, got {got}", got == "ask")


@test
def test_a_file_address_through_a_drive_share_name_is_a_read_halo_cannot_place(ctx: Ctx):
    """3.6.0.48 (L960b / A-path M5): `file://localhost/c$/x` (and `file:///c$/x`, `$` encoded or not) was read as a
    folder `c$` of the current drive (`\\c$\\x`), so no Read rule for the share's files (`C:\\x`) saw it. Which of the
    two a browser opens is not checked, so it is a read Halo cannot place: it meets every Read deny rule, in every
    mode. A rooted path with no share name (`file:///etc/x`) and a drive path are read as before."""
    kind = P.browser_address_kind
    for url in ("file://localhost/c$/Users/x/.env", "file:///c$/Users/x/.env", "file://LOCALHOST/C$/x",
                "file:///c%24/x", "file://localhost/c$", "view-source:file://localhost/d$/x"):
        got = kind(url, windows=True)
        ctx.check(f"windows: {url} is a read Halo cannot place, got {got}", got == ("file", None))
    for url, want in (("file:///etc/x", "\\etc\\x"), ("file://localhost/C:/x", "C:\\x"), ("file:///cc$/x", "\\cc$\\x"),
                      ("file:///c$x/y", "\\c$x\\y")):
        got = kind(url, windows=True)
        ctx.check(f"windows: {url} -> {want} as before, got {got}", got == ("file", want))
    if not WIN:
        ctx.check("not Windows: read as before", kind("file://localhost/c$/x") == ("file", "/c$/x"))
        return
    lab = _lab()
    work, w = lab["work"], lab["win"]
    deny = [_rule(_abs_rule("Read", lab["root"] / "secret"), work)]
    rest = w[3:]
    for url in (f"file://localhost/{w[0].lower()}$/{rest}/secret/k.txt", f"file:///{w[0]}$/{rest}/secret/k.txt"):
        for mode in READ_MODES:
            got = _decide(mode, work, "", deny=deny, tool="Browser", ti={"action": "open", "url": url}).action
            ctx.check(f"{mode}: open {url.replace(rest, '<rest>')} is denied by the Read rule, got {got}",
                      got == "deny")


@test
def test_a_rule_for_the_whole_read_tool_meets_a_file_address_halo_cannot_place(ctx: Ctx):
    """3.6.0.49: a `file:` address Halo cannot place met only a Read rule that names a path. Under a rule for the
    whole Read tool (`Read` alone, or a tool-name pattern such as `Re*`) the Browser's open of it, and a read or
    screenshot of the page it leaves, got the answer of a read outside the working folders, allowed in auto and
    bypassPermissions, where the same rule refuses an address Halo can place; 3.6.0.46 and 3.6.0.47 still refused
    the share-name spellings under it, read as a folder `c$`. It meets such a rule too: a deny rule refuses in every
    mode, an ask rule asks (refused in dontAsk, not applied in bypassPermissions, as any ask rule). Off Windows
    every `file:` address is a path, decided as a Read of it."""
    from halo_harness.tools.browser import BrowserTool
    modes = ("default", "acceptEdits", "plan", "dontAsk", "auto", "bypassPermissions")
    work = _lab()["work"]
    urls = ["file://server/share/k.txt"]
    if WIN:
        urls += ["file://localhost/c$/x/k.txt", "file:///c$/x/k.txt", "file:///c%24/x/k.txt",
                 "file:////server/share/k.txt", "view-source:file://server/share/k.txt"]
        for url in urls:
            got = P.browser_address_kind(url)
            ctx.check(f"windows: {url} is a read Halo cannot place, got {got}", got == ("file", None))

    def answers(url, action, deny=(), ask=()):
        tool = BrowserTool()
        tool._page_url = url  # the page the session's browser has open: what a read or a screenshot acts on
        ti = {"action": "open", "url": url} if action == "open" else {"action": action}
        return [P.PermissionEngine(mode=m, cwd=work, deny_rules=[_rule(r, work) for r in deny], allow_rules=[],
                                   ask_rules=[_rule(r, work) for r in ask]).decide("Browser", ti, tool).action
                for m in modes]

    for url in urls:
        for action in ("open", "read", "screenshot"):
            for raw in ("Read", "Re*"):
                got = answers(url, action, deny=(raw,))
                ctx.check(f"deny {raw}: {action} {url} is refused in every mode, got {got}", got == ["deny"] * 6)
            for raw in ("Read", "Re*"):
                got = answers(url, action, ask=(raw,))
                ctx.check(f"ask {raw}: {action} {url} is asked about, refused in dontAsk, not applied in "
                          f"bypassPermissions, got {got}", got == ["ask", "ask", "ask", "deny", "ask", "allow"])
            got = answers(url, action)
            ctx.check(f"no rule: {action} {url} is a read outside the working folders, as before, got {got}",
                      got == ["ask", "ask", "ask", "deny", "allow", "allow"])


# ---- M1 -----------------------------------------------------------------------------------------------------------

@test
def test_a_climb_that_goes_on_with_a_drive_letter_is_also_that_drive(ctx: Ctx):
    m = _ps.bash_mount_drive_path
    for word, cwd, want in (("../../c/Users/x", "C:/a/b/c/d", "C:/Users/x"), ("../cygdrive/d/x", "C:/a/b", "D:/x"),
                            ("../proc/self/root/c/x", "C:/a/b", "C:/x"), ("../proc/cpuinfo", "C:/a/b", None),
                            ("../sub/x", "C:/a/b", None), ("c/x", "C:/a/b", None), ("../../../c/x", "C:/a/b", None),
                            ("../../c/x", "/home/u/a/b/c", None)):
        got = m(word, cwd, windows=True)
        ctx.check(f"windows: {word} from {cwd} may also be {want}, got {got}", got == want)
    ctx.check("not Windows: no second reading", m("../../c/x", "C:/a/b/c/d", windows=False) is None)
    if not WIN:
        return
    lab = _lab()
    work, c_rel = lab["work"], lab["c_rel"]
    deny = [_rule(_abs_rule("Read", lab["root"] / "secret"), work)]
    edeny = [_rule(_abs_rule("Edit", lab["root"] / "denied"), work)]
    for mode in READ_MODES:
        got = _decide(mode, work, f"cat ../../{c_rel}/secret/k.txt", deny=deny).action
        ctx.check(f"{mode}: a short climb then c/... (a folder under a Git Bash mount) is denied, got {got}",
                  got == "deny")
    for mode in WRITE_MODES:
        got = _decide(mode, work, f"echo x > ../../{c_rel}/denied/m1", deny=edeny).action
        ctx.check(f"{mode}: and a write so, got {got}", got == "deny")


# ---- M2 and R1 ----------------------------------------------------------------------------------------------------

@test
def test_a_backslash_in_an_address_authority_matches_no_domain_rule(ctx: Ctx):
    for rv, url, want in (("domain:localhost", "http://evil.example\\@localhost/?k=1", False),
                          ("domain:example.com", "https://evil.example\\@example.com/", False),
                          ("domain:localhost", "http://evil.example\\.localhost/", False),
                          ("domain:localhost", "http://localhost:3000/a\\b", True),
                          ("domain:example.com", "http://user@example.com/", True),
                          ("domain:localhost", "http://localhost:3000/", True)):
        got = P.domain_rule_matches(rv, url)
        ctx.check(f"{rv} vs {url!r}: {want}, got {got}", got is want)
    allow = [P.parse_rule("Browser(domain:localhost)", source="user")]
    work = Path(tempfile.mkdtemp(prefix="sec7p-web-"))
    got = _decide("default", work, "", allow=allow, tool="Browser",
                  ti={"action": "open", "url": "http://evil.example\\@localhost/"}).action
    ctx.check(f"default: Browser(domain:localhost) does not open it unasked, got {got}", got == "ask")
    got = _decide("default", work, "", allow=allow, tool="Browser",
                  ti={"action": "open", "url": "http://localhost:3000/"}).action
    ctx.check(f"default: and still opens http://localhost:3000/, got {got}", got == "allow")


@test
def test_about_blank_with_a_fragment_or_query_is_about_blank(ctx: Ctx):
    work = Path(tempfile.mkdtemp(prefix="sec7p-blank-"))
    for url in ("about:blank#x", "about:blank?x", "ABOUT:BLANK#top"):
        ctx.check(f"{url} is a web address", P.browser_address_kind(url) == ("web", None))
        plan = _decide("plan", work, "", tool="Browser", ti={"action": "open", "url": url})
        ctx.check(f"plan: open {url} is a web read, got {plan.action}", plan.action == "allow")
        d = _decide("default", work, "", tool="Browser", ti={"action": "open", "url": url})
        ctx.check(f"default: open {url} is asked as a web read, got {d.reason}", "web_read" in d.reason)
    ctx.check("about:blankx is not about:blank", P.browser_address_kind("about:blankx") == ("other", None))


# ---- round three, A-write -----------------------------------------------------------------------------------------

def _write_lab() -> dict:
    lab = _lab()
    work = lab["work"]
    (work / "in.txt").write_text("in\n", encoding="utf-8")
    (work / "a.txt").write_text("a\n", encoding="utf-8")
    (lab["root"] / "denied" / "old9").write_text("old\n", encoding="utf-8")
    return lab


_EVERYDAY_WRITES = ("echo x > out.txt", 'echo x > "$HOME/notes.txt"', 'echo x > "$HOME"/notes.txt', "cp a.txt b.txt",
                    "rm -rf build/*", "rm *.tmp", "mv dist/*.js out/", "echo x > /dev/null", "echo x 2>/dev/null",
                    "echo x >&2", "ls 2>&1", "echo x > ~/notes.txt", "echo x > $PWD/out.txt", "tee out.txt < in.txt",
                    "cd sub && echo x > out.txt", "cd sub && rm *.tmp", "cd .. && cp a/x.txt a/sub/",
                    "echo x > /tmp/out.$$", "echo x > run.$$.log", "echo $? > status.txt")


@test
def test_a_write_target_halo_cannot_place_meets_the_first_edit_rule(ctx: Ctx):
    lab = _write_lab()
    work, w = lab["work"], lab["win"]
    edit = _abs_rule("Edit", lab["root"] / "denied")
    deny = [_rule(edit, work)]
    for cmd in ("echo x > $DENIED/w", 'echo x > "$D/w"', "tee $D/w < in.txt", "cp x.txt $D/w",
                "echo x > `echo $D`/w", "cp x.txt ${D}/w", "cd sub && echo x > $D/w", "(echo x > $D/w)",
                "echo x > $D/w.$$", "echo x > $$$D/w"):
        for mode in WRITE_MODES:
            d = _decide(mode, work, cmd, deny=deny)
            ctx.check(f"{mode}: {cmd!r} meets the Edit rule, got {d.action}", d.action == "deny" and edit in d.reason)
    for cmd in (f"cp x.txt {w}/den*/w9", f"echo x > {w}/den[!x]ed/w8", f"echo x > {w}/den?ed/w7",
                f"echo x > {w}/den*/old9", f"cp x.txt {w}/den*/", f"echo x > {w}/den[^x]ed/w6",
                f"echo x > {w}/den[[:alpha:]]ed/w5", f"tee {w}/*/old9 < in.txt", f"rm {w}/denied/o*",
                "cd ../.. && echo x > den*/old9", "cd ../.. && cp x.txt den?ed/w4"):
        for mode in WRITE_MODES:
            d = _decide(mode, work, cmd, deny=deny)
            ctx.check(f"{mode}: {cmd.replace(w, '<lab>')!r} meets the Edit rule, got {d.action}",
                      d.action == "deny" and edit in d.reason)
    # a `$( )` in a target is a word Halo cannot place either (an ordinary line that is now refused under a rule)
    (work / ".env").write_text("K=1\n", encoding="utf-8")
    for mode in WRITE_MODES:
        d = _decide(mode, work, "echo x >> logs/$(date +%F).log", deny=[_rule("Edit(.env)", work)])
        ctx.check(f"{mode}: a $( ) target meets Edit(.env), got {d.action}", d.action == "deny")
        d = _decide(mode, work, "cp x.txt .e*", deny=[_rule("Edit(.env)", work)])
        ctx.check(f"{mode}: cp x.txt .e* (bash opens .env) meets Edit(.env), got {d.action}", d.action == "deny")
    # bash's own leading-dot rule, for the write side's folder reading: `*` and `?` do not start a dot name
    from halo_harness.permissions_paths import rule_reaches_folder as reach
    for value, folder, rest, want in ((".env", "/p/build", "*", False), (".env", "/p", "?env", False),
                                      (".env", "/p", ".e*", True), (".env", "/p", "[.]env", True),
                                      (".env", "/p", "[[:punct:]]env", True), (".env", "/p", "*.env", False),
                                      ("//lab/.ssh/**", "/lab", "*/k", False), ("//lab/.ssh/**", "/lab", ".s*/k", True),
                                      ("//lab/denied/**", "/lab", "den*/w9", True)):
        got = reach(value, "/p", folder, rest=rest, windows=False, dots=False)
        ctx.check(f"dots=False: {value} under {folder} through {rest}: {want}, got {got}", got is want)
    ctx.check("the read side keeps its reading: * may be .env",
              reach(".env", "/p", "/p/build", rest="*", windows=False) is True)
    # the ask rules, as crew/run_consent.lift reads them
    eng = P.PermissionEngine(mode="default", cwd=work, ask_rules=[_rule(edit, work)])
    for cmd in ("echo x > $D/w", f"cp x.txt {w}/den*/w9", f"echo x > {w}/den*/old9"):
        ctx.check(f"ask: {cmd.replace(w, '<lab>')!r} meets the Edit ask rule",
                  eng._bash_write_deny_hit(cmd, action="ask") is not None)  # noqa: SLF001
    for cmd in ("echo x > out.txt", f"cp x.txt {w}/work/*/", f"echo x > {w}/nothing*/w"):
        ctx.check(f"ask: {cmd.replace(w, '<lab>')!r} meets no Edit ask rule",
                  eng._bash_write_deny_hit(cmd, action="ask") is None)  # noqa: SLF001


@test
def test_everyday_writes_are_decided_as_before(ctx: Ctx):
    lab = _write_lab()
    work = lab["work"]
    with _home(lab["home"]):
        # a. no Edit path rule: the write side does not read the line at all
        for rules in ([], [_rule("Read(~/.ssh/**)", work)], [_rule("Bash(rm:*)", work)]):
            eng = P.PermissionEngine(mode="default", cwd=work, deny_rules=list(rules), ask_rules=list(rules))
            for cmd in _EVERYDAY_WRITES + ("echo x > $D/w", "echo x >> logs/$(date +%F).log", "cp x.txt */w"):
                ctx.check(f"no Edit rule {[r.raw for r in rules]}: {cmd!r} is no write hit",
                          eng._bash_write_deny_hit(cmd) is None  # noqa: SLF001
                          and eng._bash_write_deny_hit(cmd, action="ask") is None)  # noqa: SLF001
        # b. under Edit(.env) in the project, in every state of the folders the globs name
        (work / ".env").write_text("K=1\n", encoding="utf-8")
        env = [_rule("Edit(.env)", work)]
        for state in ("missing", "empty", "full"):
            for name in ("build", "dist", "out"):
                d = work / name
                if state != "missing":
                    d.mkdir(exist_ok=True)
                    (d / ".env").write_text("K=1\n", encoding="utf-8")
                if state == "full":
                    (d / "a.js").write_text("x\n", encoding="utf-8")
                    (d / "b.o").write_text("x\n", encoding="utf-8")
            if state == "full":
                (work / "c.tmp").write_text("x\n", encoding="utf-8")
                (work / "sub" / "d.tmp").write_text("x\n", encoding="utf-8")
            for cmd in _EVERYDAY_WRITES:
                for mode in WRITE_MODES + ("plan", "dontAsk"):
                    got = _decide(mode, work, cmd, deny=env).action
                    plain = _decide(mode, work, cmd).action
                    ctx.check(f"{state}: {mode}: {cmd!r} under Edit(.env) is decided as without it ({plain}), got {got}",
                              got == plain)
        # c. the null device and a descriptor are never a write hit
        eng = P.PermissionEngine(mode="default", cwd=work, deny_rules=env + [_rule(_abs_rule("Edit", lab["root"] / "denied"), work)])
        for cmd in ("echo x > /dev/null", "echo x 2>/dev/null", "echo x >&2", "ls 2>&1", "ls >/dev/null 2>&1"):
            ctx.check(f"{cmd!r} is no write hit", eng._bash_write_deny_hit(cmd) is None)  # noqa: SLF001
        # d. a cd Halo follows: the target is read from there, as before
        deny = [_rule(_abs_rule("Edit", lab["root"] / "denied"), work)]
        for cmd, want in ((f"cd {lab['win']}/denied && echo x > w", "deny"), ("cd ../.. && echo x > denied/w", "deny"),
                          ("cd sub && echo x > out.txt", None),
                          ("cd sub && rm *.tmp", None), ("cd ../.. && echo x > work/a/out.txt", None)):
            for mode in WRITE_MODES:
                got = _decide(mode, work, cmd, deny=deny).action
                plain = _decide(mode, work, cmd).action
                ctx.check(f"{mode}: {cmd.replace(lab['win'], '<lab>')!r}: {want or plain}, got {got}",
                          got == (want or plain))


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
