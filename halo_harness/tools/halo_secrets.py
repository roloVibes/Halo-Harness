"""halo_harness.tools.halo_secrets -- Halo's own secret files kept out of what its tools show (Halo 3.6.0.0 R0a-finish,
item 5: the owner's own agent once printed the Studio token file in a session).

The files, each named by the code that writes it with the private-file helper:
    studio.json        studio/server.py studio_info_path: the running Studio's port, token and owner salt
    the provider keys  config/paths.py env_file_path (and its legacy path): API keys and refresh tokens
    MCP OAuth tokens   mcp/oauth.py oauth_dir: one <server>.json each
    steward.key        host/duty.py: the host steward's signing key
    run/sessions.json  remote/registry.py registry_path (3.6.0.47), while a row holds a control-socket token (Windows)
    3.6.0.48 (L1136d): host/peers.json and fleet/hub/members.json (host/state.py, peers/pairing.py: pair keys),
    host/key.pem and fleet/hub/key.pem (peers/tls.py), fleet/keys/*.key (peers/store.py), token and launch-*.json
    (providers/config.py ensure_token, bridge.py: `halo proxy`), local/servers/*.key (engines/adapter.py key_file)
    and pool/api-key (local_pool/launch.py key_path)

    secret_files() -> [Path]                  the files above that exist now (a folder: each file of its pattern)
    guarded(tool, name, input, ctx) -> ToolResult
        every tool call goes through it (tools/registry.py dispatch): the text output of every tool (3.6.0.48, L1136b;
        up to 3.6.0.47 Read, Grep, Bash, BashOutput and PowerShell only), and each text block of a list of blocks,
        has each secret value those files hold replaced by [hidden], with one line saying so and naming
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
HIDDEN = "[hidden]"


def secret_files() -> "list[Path]":
    from halo_harness.config.paths import bridge_home, env_file_path, legacy_env_file_path
    from halo_harness.host.duty import _key_path
    from halo_harness.mcp.oauth import oauth_dir
    from halo_harness.studio.server import studio_info_path
    from halo_harness.host.state import PEERS_FILE, host_dir
    from halo_harness.local_pool.launch import key_path as pool_key_path
    from halo_harness.peers.pairing import hub_dir
    from halo_harness.peers.store import keys_dir
    from halo_harness.peers.tls import KEY as TLS_KEY
    from halo_harness.providers.local_server import servers_dir
    state = bridge_home()
    out = [studio_info_path(state), env_file_path(), legacy_env_file_path(), _key_path(state), *_live_sessions(state),
           # 3.6.0.48 (L1136d): the host's pair records and TLS key, the hub's, `halo proxy`'s server token
           # (providers/config.py ensure_token) and the pool's key file
           host_dir(state) / PEERS_FILE, host_dir(state) / TLS_KEY, hub_dir(state) / "members.json",
           hub_dir(state) / TLS_KEY, state / "token", pool_key_path(state)]
    for folder, pattern in ((oauth_dir(), "*.json"), (keys_dir(state), "*.key"), (state, "launch-*.json"),
                            (servers_dir(state), "*.key")):  # a peer's pair keys, bridge.py's launch files, engine keys
        try:
            out += sorted(folder.glob(pattern))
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
    `secret_files` runs for every tool call that gives text back (unless the setting shows the values; up to
    3.6.0.47 for Read, Grep, Bash, BashOutput and PowerShell only), and for a hand-out worker's Read and Grep and its Browser call on a `file:`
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
QUOTED = re.compile(r'"([^"\\\n]{1,200})"\s*:\s*"((?:[^"\\\n]|\\.){1,4096})"')
PEM_BODY = re.compile(r"^[A-Za-z0-9+/=]{8,}$")


def _values(path: Path) -> "list[str]":
    """The secret values in one file: a JSON file's strings under a token / salt / secret / key name, an env file's
    values under such a name, a key file's text (a port, a path or a model name is not a secret and stays)."""
    try:
        text = path.read_text(encoding="utf-8-sig", errors="replace")  # 3.6.0.48 (L1136c): a byte-order mark skipped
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
    # 3.6.0.48 (L1136c): a file that is meant as JSON and cannot be read as JSON (a comma too many, nesting too deep)
    # still gives each quoted value under a quoted key-like name
    quoted = []
    for k, v in QUOTED.findall(text):
        if KEYISH.search(k):
            quoted.append(v)
            try:
                quoted.append(json.loads(f'"{v}"'))  # the value as a tool that reads the JSON gives it
            except ValueError:
                pass
    pairs = re.findall(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.+)$", text, re.M)
    every = in_a_worker()  # 3.6.0.32 C2 (check C2-1): in a hand-out worker every value of the file, whatever its name
    named = [v.strip().strip("'\"") for k, v in pairs if every or KEYISH.search(k)]
    if "-----BEGIN" in text:  # 3.6.0.48 (L1136d): a PEM key gives each body line, so a part of it printed is hidden.
        # The pre-release reading: looked at before the NAME=value reading, because a body line that ends in `=`
        # padding reads as one (`<line>=` and the next line as its value), and such a file then gave no value at all
        lines = [ln.strip() for ln in text.splitlines() if PEM_BODY.match(ln.strip())]
        return quoted + named + lines + [text.strip()]
    if pairs:
        return quoted + named
    # a one-line key file (`<key>`, or `halo: <key>` as engines/launch_env.py writes one): its last word too
    words = text.split()
    lines = words[-1:] if text.strip() and "\n" not in text.strip() and text.lstrip()[:1] not in "{[" else []
    return quoted + lines + [text.strip()]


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


def _hidden_values() -> "list[str]":
    """Every secret value (8 characters or more) of Halo's files, the longest first."""
    return sorted({v for f in secret_files() for v in _values(f) if len(v) >= 8}, key=len, reverse=True)


def mask(text: str, vals: "list[str] | None" = None) -> "tuple[str, int]":
    """`text` with every secret value (8 characters or more) of Halo's files replaced; the count replaced."""
    vals = _hidden_values() if vals is None else vals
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


def hidden_text(text: str) -> str:
    """3.6.0.48 (the pre-release reading): one text with the values of Halo's secret files hidden, for the error line
    tools/registry.py writes itself when a tool raises (`guarded` below never sees that line). The text as it is when
    the setting shows the values or the check cannot run."""
    try:
        if not isinstance(text, str) or not text or _shown():
            return text
        out, n = mask(text, _hidden_values())
        note = "\n(Halo hid {} secret value(s) of its own files in this output; " + HOW + ")"
        return out + note.format(n) if n else text
    except Exception:  # noqa: BLE001 -- the guard never breaks a tool
        return text


def guarded(tool, name: str, input: dict, ctx):
    """`tool.run(input, ctx)` with the values of Halo's secret files hidden (above); a check that cannot run leaves
    the result as it is."""
    result = tool.run(input, ctx)
    try:
        content, note = result.content, "\n(Halo hid {} secret value(s) of its own files in this output; " + HOW + ")"
        # 3.6.0.48 (L1136b): every tool's text, and each text block of a list of blocks (an MCP server's answer)
        is_text = lambda b: isinstance(b, dict) and b.get("type") == "text" and isinstance(b.get("text"), str)  # noqa: E731
        if (isinstance(content, str) and content or isinstance(content, list) and any(map(is_text, content))) \
                and not _shown():
            vals = _hidden_values()
            if isinstance(content, str):
                text, n = mask(content, vals)
                if n:
                    result.content = text + note.format(n)
            else:
                blocks, n, last = list(content), 0, None
                for i, b in enumerate(blocks):
                    if is_text(b):
                        text, k = mask(b["text"], vals)
                        if k:
                            blocks[i], n, last = {**b, "text": text}, n + k, i
                if n:
                    blocks[last] = {**blocks[last], "text": blocks[last]["text"] + note.format(n)}
                    result.content = blocks
    except Exception:  # noqa: BLE001 -- the guard never breaks a tool
        pass
    return result
