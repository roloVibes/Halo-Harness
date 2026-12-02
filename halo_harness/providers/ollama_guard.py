"""halo_harness.providers.ollama_guard -- Halo 3.3.5.0 R3: what the test flag
keeps away from a real Ollama.

Under `BRIDGE_TEST_NO_BACKGROUND_NET=1` (every test run sets it):

- `skip_default(host)`: True for the host `resolve_ollama_hosts` made up from
  `OLLAMA_HOST` / 127.0.0.1:11434 (`OllamaHost.synthesized`, `ollama.hosts`
  empty). Every catalog reader asks it first -- the model list behind Roles,
  Setup's state read, `halo local`'s view, the catalog refresh, Local's Hosts
  and Models pages -- so a test that leaves `OLLAMA_HOST` unset (or pointing
  at this machine's own server) never reads that server's `/api/tags`. A
  test reads a fake through a configured `ollama.hosts` entry instead.
- `control_blocked(host)`: the reason a pull, delete, copy, show, twin or
  `/api/ps` read is not sent, or None: the made-up default host, and any
  address that is not a loopback fake (a test's fakes listen on 127.0.0.1:0,
  never Ollama's own 11434).

3.6.0.36 (the owner: "do not be scanning for it unless explicitly selected
that ollama is hosted"): `local_opted_in()` is the ONE question every path
asks before Halo contacts a local model server by itself -- did the person
choose local model servers? `skip_default` also answers True for the made-up
host when the answer is no, in a real run too.
"""

from __future__ import annotations

import urllib.parse
from typing import Optional

OLLAMA_PORT = 11434


def flag_on() -> bool:
    from halo_harness.config.paths import background_net_disabled
    return background_net_disabled()


NOT_SET_UP_DOCTOR = ("Ollama: not set up. Halo looks for local model servers only after you add one (halo init, "
                     "or Setup in Studio).")
NOT_SET_UP_SETUP = ("Local model servers are not set up, so Halo does not look for them. Add one under Providers, "
                    "or press Find there.")
NOT_SET_UP_OLLAMA = ("No Ollama host is set up, so Halo did not look for one: `halo ollama discover` looks for one "
                     "on this machine.")
NOT_SET_UP_LOCAL = ("No local model server is set up, so Halo did not look for one: `halo ollama discover` looks "
                    "for one on this machine.")


def local_opted_in(env=None) -> bool:
    """Did the person choose local model servers? True only when an `ollama.hosts` entry exists or `OLLAMA_HOST` is
    set (enablement's own Ollama rule), a `huggingface.local_servers` entry exists, or a probe port list was given
    (`huggingface.local_probe_ports`, `HF_LOCAL_PROBE_PORTS`). Reads config and env only; writes nothing."""
    import os
    e = env if env is not None else os.environ
    from halo_harness.providers.enablement import credentials_present
    if credentials_present("ollama", e) or e.get("HF_LOCAL_PROBE_PORTS"):
        return True
    from halo_harness.theme import get_config_value
    if get_config_value("huggingface.local_probe_ports", default=None):
        return True
    from halo_harness.providers.huggingface import resolve_huggingface_local_servers
    return bool(resolve_huggingface_local_servers())


def not_chosen(host, env=None) -> bool:
    """The host `resolve_ollama_hosts` made up while nobody chose local model servers: nothing reads it by itself."""
    return bool(getattr(host, "synthesized", False)) and not local_opted_in(env)


def skip_default(host, env=None) -> bool:
    return bool(getattr(host, "synthesized", False)) and (flag_on() or not local_opted_in(env))


def control_blocked(host) -> Optional[str]:
    if not flag_on() or host is None:
        return None
    if getattr(host, "synthesized", False):
        return "the test flag (BRIDGE_TEST_NO_BACKGROUND_NET) keeps the default host out of reach"
    try:
        parsed = urllib.parse.urlparse(str(getattr(host, "url", "") or ""))
        name, port = (parsed.hostname or "").lower(), parsed.port
    except ValueError:
        return "the test flag: the host's address does not parse"
    if not (name.startswith("127.") or name in ("localhost", "::1")) or port in (None, OLLAMA_PORT):
        return f"the test flag (BRIDGE_TEST_NO_BACKGROUND_NET) reaches loopback fakes only, not {name}:{port}"
    return None


__all__ = ["NOT_SET_UP_DOCTOR", "NOT_SET_UP_LOCAL", "NOT_SET_UP_OLLAMA", "NOT_SET_UP_SETUP", "OLLAMA_PORT",
           "control_blocked", "flag_on", "local_opted_in", "not_chosen", "skip_default"]
