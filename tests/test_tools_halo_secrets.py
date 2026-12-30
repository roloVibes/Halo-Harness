"""tests.test_tools_halo_secrets -- Halo 3.6.0.0 R0a-finish (item 5): Halo's own secret files stay out of what its tools
show (halo_harness/tools/halo_secrets.py, through tools/registry.py dispatch). A scratch home with a Studio info file
(port, token, owner salt), a provider key file, an MCP OAuth token and the host steward's key:

1. the list is the files the code that writes them names, each one there;
2. Read shows each with its secret values hidden and one line naming the setting (nothing is refused); another
   file reads as before;
3. Grep with one as its path, and a Grep over the state folder, show the lines with each secret value hidden;
4. Bash: `cat` of the Studio file prints its port, the token and the salt hidden, and one line saying so;
5. `halo config set tools.show_halo_secrets true`: Read, Grep and Bash show them again;
6. 3.6.0.47: the live-session list (`run/sessions.json`, remote/registry.py) is one of them while a row of it holds a
   control-socket token: the token is hidden in what Read, Grep and Bash show, the row's other fields stay, the
   setting shows it again, and a hand-out worker is refused the file; a list whose rows hold no token is not one;
7. 3.6.0.47: a file nested so deep that reading it as JSON ends in a RecursionError (the live-session list, or one
   of the listed files) does not turn the hiding off for the others;
8. 3.6.0.47: a live-session list that cannot be read as one is still one of the files while its text holds the word
   `"token"`, and is then read as any listed file that is not JSON.
Run: python -m tests.test_tools_halo_secrets
"""
from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.config_seed import ConfigHome  # noqa: E402
from tests.helpers.runner import Ctx, new_registry, print_results, run_all  # noqa: E402

test, TESTS = new_registry()
TOKEN, SALT, KEY, OAUTH, STEWARD = "tok-0123456789abcdef", "salt-fedcba9876543210", "sk-test-not-a-real-key-42", "oauth-access-77-test", "steward-key-55aa55aa"


def _seed(h) -> dict:
    from halo_harness.config.paths import env_file_path
    from halo_harness.host.duty import _key_path
    from halo_harness.mcp.oauth import token_path
    from halo_harness.studio.server import studio_info_path
    files = {"studio": studio_info_path(h.state), "env": env_file_path(), "oauth": token_path("docs-server"), "steward": _key_path(h.state)}
    for p in files.values():
        p.parent.mkdir(parents=True, exist_ok=True)
    files["studio"].write_text(json.dumps({"pid": 4242, "port": 51234, "token": TOKEN, "salt": SALT}), encoding="utf-8")
    files["env"].write_text(f"ANTHROPIC_API_KEY={KEY}\nHALO_MODEL=a-model-name-here\n", encoding="utf-8")
    files["oauth"].write_text(json.dumps({"access_token": OAUTH, "expires_at": 1}), encoding="utf-8")
    files["steward"].write_text(STEWARD + "\n", encoding="utf-8")
    return files


def _run(name: str, args: dict, cwd: Path):
    from halo_harness.tools.base import ToolContext
    from halo_harness.tools.registry import ToolRegistry
    return ToolRegistry().dispatch(name, args, ToolContext(cwd=cwd, bash_state={"cwd": str(cwd)}))


@test
def test_the_list_and_read(ctx: Ctx):
    from halo_harness.tools.halo_secrets import SETTING, secret_files
    with ConfigHome() as h:
        files = _seed(h)
        listed = {p.resolve() for p in secret_files()}
        ctx.check(f"every file is on the list, got {sorted(map(str, listed))}", {p.resolve() for p in files.values()} <= listed)
        for what, p in files.items():
            r = _run("Read", {"file_path": str(p)}, h.repo)
            text = str(r.content)
            ctx.check(f"Read shows the {what} file, its values hidden, one line naming the setting, got {text!r}", not r.is_error
                      and "[hidden]" in text and "Halo hid" in text and SETTING in text
                      and not any(s in text for s in (TOKEN, SALT, KEY, OAUTH, STEWARD)))
        text = str(_run("Read", {"file_path": str(files["studio"])}, h.repo).content)
        ctx.check(f"the Studio file still shows its port, got {text!r}", "51234" in text)
        other = h.write("repo/notes.md", "a plain note\n")
        r = _run("Read", {"file_path": str(other)}, h.repo)
        ctx.check(f"another file reads as before, got {r.content!r}", not r.is_error and "a plain note" in str(r.content))


@test
def test_grep(ctx: Ctx):
    with ConfigHome() as h:
        files = _seed(h)
        r = _run("Grep", {"pattern": "token", "path": str(files["studio"]), "output_mode": "content"}, h.repo)
        ctx.check(f"Grep with the Studio file as its path shows the line, the token hidden, got {r.content!r}", not r.is_error
                  and "[hidden]" in str(r.content) and TOKEN not in str(r.content) and SALT not in str(r.content))
        r = _run("Grep", {"pattern": "token|steward", "path": str(h.state), "output_mode": "content", "-i": True}, h.repo)
        text = str(r.content)
        ctx.check(f"a Grep over the state folder shows the lines, each secret hidden, got {text!r}", text.count("[hidden]") >= 3
                  and not any(s in text for s in (TOKEN, SALT, OAUTH, STEWARD)) and "Halo hid" in text)


@test
def test_bash(ctx: Ctx):
    if not shutil.which("bash") and sys.platform != "win32":
        ctx.check("no bash here", True)
        return
    with ConfigHome() as h:
        files = _seed(h)
        r = _run("Bash", {"command": f"cat '{files['studio'].as_posix()}'"}, h.repo)
        text = str(r.content)
        ctx.check(f"cat prints the port, the token and the salt hidden, one line saying so, got {text!r}",
                  "51234" in text and TOKEN not in text and SALT not in text and text.count("[hidden]") == 2
                  and "Halo hid 2 secret value(s)" in text and "tools.show_halo_secrets" in text)
        r = _run("Bash", {"command": f"cat '{files['env'].as_posix()}'"}, h.repo)
        ctx.check(f"the key file: the key hidden, a model name kept, got {r.content!r}", KEY not in str(r.content)
                  and "a-model-name-here" in str(r.content))


@test
def test_the_setting_shows_them(ctx: Ctx):
    with ConfigHome() as h:
        files = _seed(h)
        h.config({"tools": {"show_halo_secrets": True}})
        r = _run("Read", {"file_path": str(files["studio"])}, h.repo)
        ctx.check(f"Read shows it, got {r.content!r}", not r.is_error and TOKEN in str(r.content))
        r = _run("Grep", {"pattern": "token", "path": str(files["studio"]), "output_mode": "content"}, h.repo)
        ctx.check(f"Grep shows it, got {r.content!r}", TOKEN in str(r.content))
        if shutil.which("bash") or sys.platform == "win32":
            r = _run("Bash", {"command": f"cat '{files['steward'].as_posix()}'"}, h.repo)
            ctx.check(f"Bash shows it, got {r.content!r}", STEWARD in str(r.content) and "[hidden]" not in str(r.content))


SESSION_TOKEN, SESSION_ID = "0f1e2d3c4b5a69788796a5b4c3d2e1f0", "5e55" * 8


class _Env:
    """os.environ entries set for a test and put back exactly as found."""

    def __init__(self, **values):
        self.values = values
        self.saved = {k: os.environ.get(k) for k in values}

    def __enter__(self):
        os.environ.update(self.values)
        return self

    def __exit__(self, *exc):
        for k, v in self.saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def _seed_registry(h, token=SESSION_TOKEN) -> Path:
    """The live-session list as remote/registry.py writes it for one session: on Windows a row with its `token`, on
    Linux and macOS (`token=None`) a row without one."""
    from halo_harness.remote import registry
    p = registry.registry_path()
    row = registry.make_entry(session_id=SESSION_ID, cwd=h.repo, endpoint="127.0.0.1:50999", pid=4242,
                              token=token, title="a session's title", mode="default")
    p.write_text(json.dumps({"version": 1, "sessions": [row]}, indent=2, sort_keys=True), encoding="utf-8")
    return p


@test
def test_the_live_session_list(ctx: Ctx):
    """3.6.0.47 (found in a real run: an agent printed `run/sessions.json` with `cat` and its session's control token
    came back as it is): the list is one of Halo's own secret files."""
    from halo_harness.tools.halo_secrets import SETTING, secret_files
    with ConfigHome() as h:
        ctx.check(f"with no live-session list the file is not on the list, got {[str(x) for x in secret_files()]}",
                  not any(x.name == "sessions.json" for x in secret_files()))
        p = _seed_registry(h, token=None)
        r = _run("Read", {"file_path": str(p)}, h.repo)
        ctx.check(f"a list whose rows hold no token (Linux, macOS) is not on the list and reads as it is, got "
                  f"{[str(x) for x in secret_files()]} and {r.content!r}",
                  not any(x.name == "sessions.json" for x in secret_files()) and not r.is_error
                  and "[hidden]" not in str(r.content) and SESSION_ID in str(r.content))
        for junk in ("", "not json", "[1, 2]", '{"sessions": "x"}', '{"sessions": [1, null, "token"]}'):
            p.write_text(junk, encoding="utf-8")
            ctx.check(f"a list that cannot be read as one ({junk!r}) is not on the list and breaks nothing",
                      not any(x.name == "sessions.json" for x in secret_files()))
        p = _seed_registry(h)
        listed = {x.resolve() for x in secret_files()}
        ctx.check(f"the file remote/registry.py writes is on the list, got {sorted(map(str, listed))}", p.resolve() in listed)
        calls = [("Read", {"file_path": str(p)}), ("Grep", {"pattern": "token", "path": str(p), "output_mode": "content"})]
        if shutil.which("bash") or sys.platform == "win32":
            calls.append(("Bash", {"command": f"cat '{p.as_posix()}'"}))
        for tool, args in calls:
            r = _run(tool, args, h.repo)
            text = str(r.content)
            ctx.check(f"{tool} shows the row with its token hidden and one line naming the setting, got {text!r}",
                      not r.is_error and SESSION_TOKEN not in text and "[hidden]" in text
                      and "Halo hid 1 secret value(s)" in text and SETTING in text)
            if tool != "Grep":
                ctx.check(f"{tool} still shows the row's other fields (its id, its endpoint, its title), got {text!r}",
                          SESSION_ID in text and "127.0.0.1:50999" in text and "a session's title" in text)
        r = _run("Bash", {"command": f"echo the token is {SESSION_TOKEN}"}, h.repo) if len(calls) == 3 else None
        ctx.check(f"the value is hidden wherever a tool's output holds it, got {r.content if r else None!r}",
                  r is None or (SESSION_TOKEN not in str(r.content) and "[hidden]" in str(r.content)))
        from halo_harness.guest import WORKER_MARK
        from halo_harness.tools.halo_secrets import WORKER_DENIED, worker_refusal
        ctx.check("outside a hand-out worker nothing is refused", worker_refusal("Read", p) is None)
        with _Env(**{WORKER_MARK: "1"}):
            got = [worker_refusal("Read", p), worker_refusal("Grep", p), worker_refusal("Grep", p.parent),
                   worker_refusal("Read", h.repo / "another.txt")]
        ctx.check(f"a hand-out worker is refused a Read of the list, a Grep of it and a Grep of its folder, and no "
                  f"other file, got {got}", got == [WORKER_DENIED, WORKER_DENIED, WORKER_DENIED, None])
        h.config({"tools": {"show_halo_secrets": True}})
        r = _run("Read", {"file_path": str(p)}, h.repo)
        ctx.check(f"with the setting on Read shows the token, got {r.content!r}", not r.is_error and SESSION_TOKEN in str(r.content))


@test
def test_a_deeply_nested_file_leaves_the_hiding_on(ctx: Ctx):
    """3.6.0.47 (found by the review of this version's own change): the list of files is read for every call of
    Read, Grep, Bash, BashOutput and PowerShell that gives text back, and an error from the hiding's check lets the
    output pass as it is (`guarded`). Reading a file nested 100,000 deep as JSON ends in a RecursionError. Such a
    live-session list, which holds no `"token"`, is not one of the files and breaks nothing; such a file among the
    listed ones (an MCP OAuth token file here) is read as plain text. In both cases the Studio token still reads
    `[hidden]`. Up to 3.6.0.46 the second case let every value through."""
    from halo_harness.mcp.oauth import token_path
    from halo_harness.remote import registry
    from halo_harness.tools import halo_secrets
    nested = "[" * 100000 + "]" * 100000
    try:
        json.loads(nested)
        raises = "nothing"
    except (RecursionError, ValueError) as e:
        raises = type(e).__name__

    def studio_hidden(r) -> bool:
        text = str(r.content)
        return not r.is_error and TOKEN not in text and SALT not in text and "[hidden]" in text

    with ConfigHome() as h:
        files = _seed(h)
        p = registry.registry_path()
        p.write_text(nested, encoding="utf-8")
        try:
            listed, err = halo_secrets.secret_files(), None
        except Exception as e:  # noqa: BLE001 -- a RecursionError is what this test is about
            listed, err = [], e
        ctx.check(f"a live-session list nested 100,000 deep (reading it as JSON raises {raises} here) does not make "
                  f"the list of files raise, got {type(err).__name__ if err else None}", err is None)
        ctx.check(f"it is not one of the files and the others still are, got {[x.name for x in listed]}",
                  not any(x.name == "sessions.json" for x in listed)
                  and files["studio"].resolve() in {x.resolve() for x in listed})
        r = _run("Read", {"file_path": str(files["studio"])}, h.repo)
        ctx.check(f"with it in place the Studio token and salt still read [hidden], got {str(r.content)[:160]!r}",
                  studio_hidden(r))
        p.unlink()
        token_path("nested-server").write_text(nested, encoding="utf-8")
        r = _run("Read", {"file_path": str(files["studio"])}, h.repo)
        ctx.check(f"with a file nested like that among the MCP OAuth tokens they still read [hidden], got "
                  f"{str(r.content)[:160]!r}", studio_hidden(r))


@test
def test_a_live_session_list_that_cannot_be_read_as_one(ctx: Ctx):
    """3.6.0.47 (added after a second reading of this version's change): a live-session list that cannot be read as
    one (a byte-order mark before it, a comma too many, a field nested too deep beside its rows, or a bare list of
    its rows) is one of the files while its text holds the word `"token"`: a hand-out worker is refused it, and it is
    read as any listed file is. One that is not JSON is read as plain text, so its whole text is hidden as ONE value:
    where the output holds the token and not the file's whole text, the token is shown (a limit the pages name; the
    fifth group of checks holds it). A list like that without the word is not one of the files. With 3.6.0.46's code
    the list was never one of the files."""
    from halo_harness.guest import WORKER_MARK
    from halo_harness.remote import registry
    from halo_harness.tools import halo_secrets
    with ConfigHome() as h:
        files = _seed(h)
        p = registry.registry_path()
        row = registry.make_entry(session_id=SESSION_ID, cwd=h.repo, endpoint="127.0.0.1:50999", pid=4242,
                                  token=SESSION_TOKEN, title="a session's title", mode="default")
        good = json.dumps({"version": 1, "sessions": [row]}, indent=2, sort_keys=True)
        nested = "[" * 100000 + "]" * 100000
        forms = (("a byte-order mark before it", "\ufeff" + good),
                 ("a comma too many", good[:good.rindex("}")] + ",}"),
                 ("a field nested 100,000 deep beside its rows", '{"sessions": [' + json.dumps(row) + '], "x": ' + nested + "}"),
                 ("nothing but a bare list of its rows", json.dumps([row])))
        for what, text in forms:
            p.write_text(text, encoding="utf-8")
            try:
                listed, err = {x.resolve() for x in halo_secrets.secret_files()}, None
            except Exception as e:  # noqa: BLE001 -- the check says how it ended
                listed, err = set(), e
            ctx.check(f"a live-session list with {what} is one of the files, got {type(err).__name__ if err else None} "
                      f"and {sorted(x.name for x in listed)}", err is None and p.resolve() in listed)
            with _Env(**{WORKER_MARK: "1"}):
                got = halo_secrets.worker_refusal("Read", p)
            ctx.check(f"a hand-out worker is refused a Read of a list with {what}, got {got!r}",
                      got == halo_secrets.WORKER_DENIED)
            out, n = halo_secrets.mask(p.read_text(encoding="utf-8"))
            ctx.check(f"what a command prints of a list with {what} holds no token, got {n} hidden and "
                      f"{out[:80].replace(SESSION_TOKEN, '<THE TOKEN>')!r}", n >= 1 and SESSION_TOKEN not in out)
            r = _run("Read", {"file_path": str(files["studio"])}, h.repo)
            ctx.check(f"with a list with {what} in place the Studio token and salt still read [hidden], got "
                      f"{str(r.content)[:120]!r}", not r.is_error and TOKEN not in str(r.content)
                      and SALT not in str(r.content) and "[hidden]" in str(r.content))
        p.write_text(forms[0][1], encoding="utf-8")
        out, n = halo_secrets.mask(f"the token is {SESSION_TOKEN}")
        ctx.check(f"the token of a list that is not JSON is not found by itself (the limit the pages name), got {n} "
                  f"hidden", n == 0 and SESSION_TOKEN in out)
        p.write_text(forms[3][1], encoding="utf-8")
        out, n = halo_secrets.mask(f"the token is {SESSION_TOKEN}")
        ctx.check(f"the token of a list that is JSON of another shape is found by itself, got {n} hidden", n == 1
                  and SESSION_TOKEN not in out)
        no_token = registry.make_entry(session_id=SESSION_ID, cwd=h.repo, endpoint="127.0.0.1:50999", pid=4242,
                                       token=None, title="a session's title", mode="default")
        for what, text in (("a byte-order mark before it", "\ufeff" + json.dumps({"version": 1, "sessions": [no_token]})),
                           ("nothing but a bare list of its rows", json.dumps([no_token])),
                           ("nothing but 100,000 nested lists", nested)):
            p.write_text(text, encoding="utf-8")
            ctx.check(f"a list with {what} and no `\"token\"` in it is not one of the files",
                      not any(x.name == "sessions.json" for x in halo_secrets.secret_files()))


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
