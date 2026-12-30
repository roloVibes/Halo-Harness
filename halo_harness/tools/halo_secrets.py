"""halo_harness.tools.halo_secrets -- Halo's own secret files kept out of what its tools show (Halo 3.6.0.0 R0a-finish,
item 5: the owner's own agent once printed the Studio token file in a session).

The files, each named by the code that writes it with the private-file helper:
    studio.json        studio/server.py studio_info_path: the running Studio's port, token and owner salt
    the provider keys  config/paths.py env_file_path (and its legacy path): API keys and refresh tokens
    MCP OAuth tokens   mcp/oauth.py oauth_dir: one <server>.json each
    steward.key        host/duty.py: the host steward's signing key
    run/sessions.json  remote/registry.py registry_path (3.6.0.47), while a row holds a control-socket token (Windows)

    secret_files() -> [Path]                  the files above that exist now (an MCP OAuth folder: each file in it)
    guarded(tool, name, input, ctx) -> ToolResult
        every tool call goes through it (tools/registry.py dispatch): the output of Read, Grep, Bash, BashOutput and
        PowerShell has each secret value those files hold replaced by [hidden], with one line saying so and naming
        the setting that shows them: `halo config set tools.show_halo_secrets true`. Nothing is refused: a file
        still reads (its names, its port, its shape), only the secret values are hidden.
    worker_refusal(tool, target) -> str | None
        3.6.0.32 C2: in a hand-out worker (guest.WORKER_MARK) a Read or Grep that reaches one of these files is a
        recorded denial (permissions.PermissionEngine.decide), every value of the files is hidden whatever its name,
        and the setting above does not count.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

SETTING = "tools.show_halo_secrets"
HOW = f"to look anyway: halo config set {SETTING} true"
MASKED = ("Read", "Grep", "Bash", "BashOutput", "PowerShell")
HIDDEN = "[hidden]"


def secret_files() -> "list[Path]":
    from halo_harness.config.paths import bridge_home, env_file_path, legacy_env_file_path
    from halo_harness.host.duty import _key_path
    from halo_harness.mcp.oauth import oauth_dir
    from halo_harness.studio.server import studio_info_path
    state = bridge_home()
    out = [studio_info_path(state), env_file_path(), legacy_env_file_path(), _key_path(state), *_live_sessions(state)]
    try:
        out += sorted(oauth_dir().glob("*.json"))
    except OSError:
        pass
    return [p for p in out if p.is_file()]


def _live_sessions(state: Path) -> "list[Path]":
    """3.6.0.47: the live-session list (remote/registry.py registry_path, named here without that call, which makes
    the folder) while a row of it holds a control token: on Windows each row does, on Linux and macOS none does, and
    there the file is not one of the secret files. An agent of a real run printed it with `cat` and its session's
    token came back unhidden. A list on which the reading below raises (not JSON, nested too deep, or JSON with
    something else than an object at its top, a bare list of rows for one) is one of the files while its text holds
    `"token"`, and `_values` then reads it as it reads any listed file; without that word it is not one. A list that
    is read and has no row with a token is not one either, whatever else it holds. No error leaves this function:
    `secret_files` runs for every call of Read, Grep, Bash, BashOutput and PowerShell that gives text back (unless
    the setting shows the values), and for a hand-out worker's Read and Grep and its Browser call on a `file:`
    address, and an error from it would leave every other file's values unhidden (`guarded`, below)."""
    p = state / "run" / "sessions.json"
    try:
        text = p.read_text(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001 -- no list, or one that cannot be opened
        return []
    try:
        rows = json.loads(text).get("sessions")
        return [p] if any(isinstance(r, dict) and r.get("token") for r in rows or []) else []
    except Exception:  # noqa: BLE001 -- a RecursionError among them (a deeply nested file)
        return [p] if '"token"' in text else []


KEYISH = re.compile(r"(token|salt|secret|key|password|auth|cred)", re.I)


def _values(path: Path) -> "list[str]":
    """The secret values in one file: a JSON file's strings under a token / salt / secret / key name, an env file's
    values under such a name, a key file's text (a port, a path or a model name is not a secret and stays)."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    try:
        stack, out = [(json.loads(text), False)], []
        while stack:
            d, named = stack.pop()
            if isinstance(d, dict):
                stack += [(v, named or bool(KEYISH.search(str(k)))) for k, v in d.items()]
            elif isinstance(d, list):
                stack += [(v, named) for v in d]
            elif isinstance(d, str) and named:
                out.append(d)
        return out
    except (ValueError, RecursionError):  # 3.6.0.47: a deeply nested file is read as text, like any that is not JSON
        pass
    pairs = re.findall(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.+)$", text, re.M)
    every = in_a_worker()  # 3.6.0.32 C2 (check C2-1): in a hand-out worker every value of the file, whatever its name
    return [v.strip().strip("'\"") for k, v in pairs if every or KEYISH.search(k)] if pairs else [text.strip()]


def in_a_worker() -> bool:
    import os
    from halo_harness.guest import WORKER_MARK
    return os.environ.get(WORKER_MARK) == "1"


WORKER_DENIED = ("denied: a file of Halo's own secrets (keys, tokens): a hand-out worker never reads or searches it; "
                 "search a folder that does not hold it")


def worker_refusal(tool_name: str, target) -> "str | None":
    """3.6.0.32 C2 (check C2-1): in a hand-out worker, a Read of one of Halo's secret files, or a Grep of one or of a
    folder that holds one (a project at the home folder holds the env file), is refused: WORKER_DENIED. None
    otherwise, and always outside a worker."""
    if not in_a_worker() or target is None or tool_name not in ("Read", "Grep"):
        return None
    t = Path(target).resolve()
    for f in secret_files():
        f = f.resolve()
        if f == t or (tool_name == "Grep" and t in f.parents):
            return WORKER_DENIED
    return None


def mask(text: str) -> "tuple[str, int]":
    """`text` with every secret value (8 characters or more) of Halo's files replaced; the count replaced."""
    vals = sorted({v for f in secret_files() for v in _values(f) if len(v) >= 8}, key=len, reverse=True)
    n = 0
    for v in vals:
        if v in text:
            n += text.count(v)
            text = text.replace(v, HIDDEN)
    return text, n


def _shown() -> bool:
    if in_a_worker():  # 3.6.0.32 C2 (check C2-1): the setting never shows them to a hand-out worker
        return False
    from halo_harness.theme import get_config_value
    try:
        return get_config_value(SETTING, default=False) is True
    except Exception:
        return False


def guarded(tool, name: str, input: dict, ctx):
    """`tool.run(input, ctx)` with the values of Halo's secret files hidden (above); a check that cannot run leaves
    the result as it is."""
    result = tool.run(input, ctx)
    try:
        if name in MASKED and isinstance(result.content, str) and result.content and not _shown():
            text, n = mask(result.content)
            if n:
                result.content = text + f"\n(Halo hid {n} secret value(s) of its own files in this output; {HOW})"
    except Exception:  # noqa: BLE001 -- the guard never breaks a tool
        pass
    return result
