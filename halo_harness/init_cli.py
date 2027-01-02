"""halo_harness.init_cli -- `halo init` (H12 brief Part A /
RECOMMENDATIONS.md P0 #1): the whole first run in one command. On a terminal
it opens Studio's Setup; `--terminal` (or no browser) is the console setup:
plain line-by-line prompts (3.4.0.0 B2: the Textual wizard and pickers left);
`--yes` accepts every default without prompting; `--provider ... --yes` is
fully non-interactive whenever the needed value (a key/token) is already
discoverable, and never BLOCKS even when it isn't (a piped/non-tty stdin is
read for one line instead of hanging on a real terminal prompt -- see
`_prompt_secret`).

1.0.1 hotfix 13: step 1 is now "select a provider to set up" (Databricks,
OpenRouter or the Anthropic API), never a home/work PRESET naming a bundle of choices the owner found confusing ("work is
actually setting up databricks... the init should scroll thru all possible
providers and the user go thru that path of setup") -- each provider runs
its own credentials -> catalog/discovery -> default-model-pick -> live-pong
path, and `init` offers to set up another when one finishes, looping until
the user is done; when more than one provider ends up configured, one last
cross-provider pick chooses the actual default. `--preset home|work`
still parses, as a deprecated one-line-noticed alias for `--provider
openrouter|databricks` (`docs/COMMANDS.md`'s own examples keep working
verbatim).

Idempotent throughout: re-running shows the current state and changes
nothing already correctly configured (must-do for the Linux VM, which
already has its key/rg/PATH set up). Never writes `~/.claude.json` or
`~/.claude/settings.json` (this harness only ever READS those); never
prints a key or token anywhere, success or failure.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import sys
from pathlib import Path
from typing import Optional

from rich.console import Console
from rich.prompt import Confirm

from halo_harness.init_providers import (
    PRESET_TO_PROVIDER, PROVIDER_DEFAULT_MODEL, PROVIDER_LABEL, PROVIDERS,
    configured_providers, detect_default_provider, model_entries_for_provider,
    provider_status,
)


def _non_interactive(args) -> bool:
    """`--yes`, OR stdin isn't a real terminal at all (a test harness, a
    script, a CI runner) -- the stronger of the two the brief names
    (`--preset ... --yes`) plus the standard "no tty means don't block"
    convention every other CLI here already follows (cli.py's own -p stdin
    handling)."""
    return bool(args.yes) or not (sys.stdin.isatty() or getattr(args, "terminal", False))  # 3.4.0.0 B2: --terminal asks


class InputEnded(Exception):
    """fx jb15: the input ended at a prompt of the setup that asks (Ctrl+D, a closed terminal, a pipe that ran out).
    cmd_init stops there like Ctrl+C; it is never "the default answer" (a closed terminal walked through every step and
    wrote a configuration nobody chose)."""


class SetupQuit(Exception):
    """fx jb15: 'q' typed at a numbered pick: stop the setup."""


INPUT_ENDED_LINE = "halo init: setup stopped: the input ended; nothing more was written."
_ASKING: list = []  # fx jb15: the running cmd_init's args (an ended input stops the setup only where it asks)


def _ended() -> str:
    """What a prompt does when its input ended: in the setup that asks (a terminal, or --terminal, without --yes) it
    stops the setup; in a run that does not ask (--yes, a pipe without --terminal) it is no value, as it always was."""
    if _ASKING and not _non_interactive(_ASKING[-1]):
        raise InputEnded()
    return ""


def _ask_number(label: str, count: int, default: int, console: Console) -> int:
    """fx jb15: a numbered pick. Enter (an empty line the person sent) is `default`; a number from 1 to `count` is that
    row; 'q' stops the setup; anything else is no answer: one line says what can be typed and it asks again."""
    while True:
        raw = (_prompt_plain(label) or "").strip()
        if not raw:
            return default
        from halo_harness.numbered import pick
        if pick(raw, count) is not None:
            return pick(raw, count)
        if raw.lower() in ("q", "quit"):
            raise SetupQuit()
        console.print(f"   type a number from 1 to {count}, Enter for the default ({default}), q or Ctrl+C to stop",
                      markup=False, highlight=False)


def _prompt_secret(label: str) -> str:
    """Hidden input via `getpass` on a real terminal; a single line read
    directly off stdin otherwise -- `getpass.getpass()` targets the
    process's CONTROLLING terminal (`/dev/tty`), not whatever this
    process's stdin was redirected to, so a piped/redirected run (every
    test, and any real non-interactive automation) must read stdin
    directly instead or the piped value would never be seen at all."""
    if sys.stdin.isatty():
        import getpass
        try:
            return pasted_value(getpass.getpass(f"{label}: "))
        except EOFError:  # Ctrl+C is cmd_init's: it stops init (fx studio pass 2); Ctrl+D too (fx jb15)
            return _ended()
    line = sys.stdin.readline()
    return pasted_value(line) if line else _ended()  # fx jb15: "" is an ended input; Enter reads "\n"


_PASTED_NAME = re.compile(r"^(?:export\s+)?[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+\s*=\s*")


def pasted_value(value) -> str:
    """A secret as pasted: the whitespace, a leading `NAME=` / `export NAME=` (a line copied from an env file or a
    shell) and the quotes around it come off, so `OPENROUTER_API_KEY="sk-..."` stores `sk-...` (fx studio pass 2: it
    was stored whole and every call failed with 401). A value is never cut to nothing."""
    v = (value or "").strip()
    m = _PASTED_NAME.match(v)
    if m and v[m.end():].strip():
        v = v[m.end():].strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        v = v[1:-1].strip()
    return v


def _prompt_plain(label: str) -> str:
    """Same shape as `_prompt_secret` for a NON-secret value (a host name)
    -- echoed normally on a real terminal, one stdin line otherwise."""
    if sys.stdin.isatty():
        try:
            return input(f"{label}: ").strip()
        except EOFError:
            return _ended()
    line = sys.stdin.readline()
    return line.strip() if line else _ended()


def _confirm(args, console: Console, question: str, *, default: bool) -> bool:
    if _non_interactive(args):
        return default
    try:
        return Confirm.ask(question, default=default)
    except EOFError:  # Ctrl+C is cmd_init's: it stops init, never "the default answer" (fx studio pass 2); so does
        raise InputEnded() from None  # an ended input (fx jb15)


def _env_file_path() -> Path:
    """The env file `init` reads from and writes to (2.0.0 fixpass finding
    4): `HALO_ENV_FILE`, else legacy `BRIDGE_ENV_FILE`, else always
    `~/.config/halo/env` -- copying the legacy `~/.config/vibes-hacker/env`
    file forward (content + 0700/0600 permissions) the FIRST time this is
    called when the new one doesn't exist yet but the legacy one does, so
    every credential already there survives into the new file instead of
    being silently orphaned. See `config.paths.env_file_path_for_write`."""
    from halo_harness.config.paths import env_file_path_for_write
    return env_file_path_for_write()


def _write_env_var(path: Path, key: str, value: str) -> None:
    """Set `KEY=value` in the env file at `path`: creates the directory
    (0700) and file (0600) on POSIX, preserves every other line, replaces
    an existing `KEY=`/`export KEY=` line in place, else appends one.
    Windows has no matching permission-bit concept -- the file is still
    written, just without the chmod calls (a harmless no-op there, not an
    error)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    prefix_re = re.compile(rf"^(export\s+)?{re.escape(key)}\s*=")
    new_lines, replaced = [], False
    for line in lines:
        if prefix_re.match(line.strip()):
            new_lines.append(f"{key}={value}")
            replaced = True
        else:
            new_lines.append(line)
    if not replaced:
        new_lines.append(f"{key}={value}")
    # vibes/review.md finding 15: three bugs in the old tail. (1) In-place
    # `write_text` truncated every stored key on a mid-write crash and was
    # briefly world-readable under the umask before the chmod -- now
    # mkstemp(0600) + os.replace, atomic and private by construction.
    # (2) `path.parent.chmod(0o700)` chmod'd the parent of WHATEVER
    # HALO_ENV_FILE pointed at -- `~/.env` made it chmod $HOME. The chmod
    # now only runs for halo's OWN canonical config directory (computed
    # from the default base, never from the override).
    from halo_harness.privateio import write_private_atomic, ensure_private_dir
    write_private_atomic(path, "\n".join(new_lines) + "\n")
    if os.name != "nt":
        from halo_harness.config.paths import env_file_default_parent
        if path.parent == env_file_default_parent():
            ensure_private_dir(path.parent)


# ---------------------------------------------------------------------------
# Step 1: provider selection (1.0.1 hotfix 13)
# ---------------------------------------------------------------------------

def _args_for(provider: str, args):
    """jb10 repair: the args a key provider's step sees -- an `ol:` --model is the Ollama step's, never this one's."""
    if provider != "ollama" and str(getattr(args, "model", None) or "").startswith("ol:"):
        return argparse.Namespace(**{**vars(args), "model": None})
    return args


def _requested_providers(args, console: Console) -> "Optional[list[str]]":
    """`None` means "run the fully interactive picker loop"; otherwise the
    exact, ordered list of providers to walk through non-interactively (no
    "set up another?" prompt between them, no picker shown at all) --
    either `--provider` (repeatable, first-listed first) or the deprecated
    `--preset` alias (one line, exactly once, per the hotfix 13 spec:
    "docs/COMMANDS.md's own examples keep working verbatim")."""
    if args.provider:
        return list(dict.fromkeys(args.provider))  # de-dup, keep first-seen order
    if args.preset:
        provider = PRESET_TO_PROVIDER[args.preset]
        console.print(f"[dim](--preset {args.preset} is a deprecated alias for --provider {provider})[/dim]")
        return [provider]
    return None


def _provider_row_label(name: str, *, mark_default: bool) -> str:
    status = provider_status(name)
    marker = "  (detected)" if mark_default else ""
    return f"{name:<11} {status:<11} {PROVIDER_LABEL[name].split(' -- ', 1)[1]}{marker}"


def _step_select_provider(args, console: Console, *, header: str) -> Optional[str]:
    """Returns the chosen provider name, `"done"` (stop the loop -- only
    reachable interactively, via the picker/prompt's own "Done" row), or
    `None` on cancel. `provider_status`/`detect_default_provider` are
    re-read fresh on every call, so a second lap through the loop (after
    "set up another provider?") shows updated tags."""
    default_provider = detect_default_provider()
    rows = [(p, _provider_row_label(p, mark_default=(p == default_provider))) for p in PROVIDERS]
    from halo_harness.init_ollama import ROW_LABEL as _OLLAMA_ROW  # fix: a person with local models only
    rows.append(("ollama", _OLLAMA_ROW))
    rows.append(("done", "Done -- finish init"))
    if _non_interactive(args):
        console.print(f"{header} {default_provider} (detected; pass --provider to choose explicitly)")
        return default_provider
    console.print(header)
    for i, (ref, label) in enumerate(rows, 1):
        console.print(f"   {i}. {label}")
    default_idx = [r for r, _l in rows].index(default_provider) + 1
    idx = _ask_number(f"   choose [1-{len(rows)}], default {default_idx}", len(rows), default_idx, console)  # fx jb15
    return rows[idx - 1][0]


# ---------------------------------------------------------------------------
# Step 2: credentials
# ---------------------------------------------------------------------------

def _ensure_openrouter_key(args, console: Console) -> Optional[Path]:
    from halo_harness.providers.config import redact, resolve_openrouter
    existing = resolve_openrouter()
    if existing is not None and not getattr(args, "replace_key", False):
        console.print(f"   [OK] OpenRouter key: already configured ({redact(existing.api_key)}) -- not changed "
                      f"(--replace-key asks for a new one).")
        return None
    if args.yes and sys.stdin.isatty():
        console.print("   [WARN] OpenRouter key not found, and --yes skips the prompt -- "
                       "set OPENROUTER_API_KEY (or re-run `halo init` without --yes).")
        return None
    console.print("   OpenRouter key not found (get one at https://openrouter.ai/keys).")
    value = _prompt_secret("   OPENROUTER_API_KEY")
    if not value:
        console.print("   [WARN] no key entered -- OpenRouter will not be configured yet.")
        return None
    path = _env_file_path()
    _write_env_var(path, "OPENROUTER_API_KEY", value)
    os.environ["OPENROUTER_API_KEY"] = value
    console.print(f"   [OK] wrote OPENROUTER_API_KEY to {path}")
    return path


def _known_databricks_host() -> Optional[str]:
    """H14 scope E/I: host-only discovery -- Claude Code's own settings env
    may set ANTHROPIC_BASE_URL/DATABRICKS_HOST without a usable token yet
    (a fresh box, or the work settings.json template before the token line
    is filled in); `resolve_databricks()` itself returns None in that case
    (it requires both), so this mirrors just the host half of its chain.

    Gated on `databricks_work_signal_present` (ANTHROPIC_MODEL/ANTHROPIC_
    DEFAULT_*_MODEL, the SAME signal scope C uses) -- a bare, incidental
    DATABRICKS_HOST/ANTHROPIC_BASE_URL with none of those set is NOT treated
    as "already known" here. Without this gate, a box that happens to have
    an unrelated DATABRICKS_HOST exported (a different Databricks tool,
    nothing to do with Claude Code) would silently skip the host prompt on
    a fresh `init --preset work` -- verified live: this exact box's own
    ambient DATABRICKS_HOST, with no ANTHROPIC_MODEL alongside it, is NOT
    Claude Code's work settings and must never be adopted as one."""
    return known_databricks_host_where()[0]


def known_databricks_host_where() -> "tuple[Optional[str], Optional[str]]":
    """Halo 3.3.5.0 R0 (g): `_known_databricks_host`'s host and where it was
    found -- "the environment" or "Claude Code's settings.json" -- so a card
    can say where a prefilled host came from."""
    from halo_harness.providers.config import (
        databricks_work_signal_present, derive_workspace_root, load_settings_env_chain, looks_like_databricks_host,
    )
    settings_env = load_settings_env_chain(Path.cwd())
    for where, source in (("the environment", os.environ), ("Claude Code's settings.json", settings_env)):
        if not databricks_work_signal_present(source):
            continue
        anth_host = source.get("ANTHROPIC_BASE_URL")
        if anth_host and looks_like_databricks_host(anth_host):
            return derive_workspace_root(anth_host), where
        dbx_host = source.get("DATABRICKS_HOST")
        if dbx_host:
            return derive_workspace_root(dbx_host), where
    return None, None


def _load_team_config(args, console: Console) -> Optional[dict]:
    from halo_harness.team_config import load_team_config
    cfg, warnings = load_team_config(Path.cwd(), team_flag=getattr(args, "team", None))
    for w in warnings:
        console.print(f"   [WARN] {w}")
    return cfg


def _ensure_databricks_creds(args, console: Console) -> Optional[Path]:
    from halo_harness.providers.config import databricks_work_env_active, redact, resolve_databricks
    existing = resolve_databricks()
    if existing is not None and not getattr(args, "replace_key", False):
        source = "Claude Code's settings" if databricks_work_env_active() else "existing config"
        console.print(f"   [OK] Databricks: already configured via {source} (host={existing.host}, "
                       f"token={redact(existing.token)}) -- not changed (--replace-key asks for a new token).")
        return None

    # H14 scope I: "the team just inserts their databricks token and
    # they're off" -- a host already known (Claude Code's own settings env,
    # or a shared team.json) means ONLY the token is asked for.
    team_cfg = _load_team_config(args, console)
    host = _known_databricks_host()
    team_host = (team_cfg or {}).get("host")
    if not host and team_host:
        # finding 10: a token is about to be stored for this host, so name
        # the file it came from, require https, and make a host chosen by a
        # project file be retyped before it is trusted.
        from halo_harness.team_config import same_host, team_host_needs_confirm, team_host_problem
        source = (team_cfg or {}).get("_source", "the team config")
        problem = team_host_problem(team_host)
        if problem:
            console.print(f"   [WARN] team config {source}: {problem} ({team_host!r}) -- ignored.")
        elif team_host_needs_confirm(team_cfg):
            console.print(f"   [WARN] {source} (a file in this project folder) names the Databricks host "
                           f"{team_host}.")
            typed = "" if args.yes else _prompt_plain("   retype that host to use it for your token (blank to skip)")
            if same_host(typed, team_host):
                host = team_host
            else:
                console.print("   [WARN] host not confirmed -- enter your own below, or use "
                               "`--team <path>` / ~/.halo/team.json.")
        else:
            host = team_host
    if host:
        console.print(f"   [OK] Databricks host configured: {host} -- only the token is needed.")
        if args.yes and sys.stdin.isatty():
            console.print("   [WARN] token not found, and --yes skips the prompt -- "
                           "set DATABRICKS_TOKEN, or re-run without --yes.")
            return None
        token = _prompt_secret("   DATABRICKS_TOKEN (hidden)")
        if not token:
            console.print("   [WARN] no token entered -- Databricks will not be configured yet.")
            return None
        path = _env_file_path()
        _write_env_var(path, "DATABRICKS_HOST", host)
        _write_env_var(path, "DATABRICKS_TOKEN", token)
        os.environ["DATABRICKS_HOST"] = host
        os.environ["DATABRICKS_TOKEN"] = token
        console.print(f"   [OK] wrote DATABRICKS_HOST/DATABRICKS_TOKEN to {path}")
        if team_cfg and team_cfg.get("gateway_preference"):
            from halo_harness.team_config import apply_gateway_preference
            apply_gateway_preference(team_cfg["gateway_preference"])
        if team_cfg and team_cfg.get("roles"):
            # V2c (H15): the SAME "seed config.json, never clobber a local
            # override" idiom as gateway_preference above, for team.json's
            # own shared `roles` table.
            from halo_harness.roles import apply_role_preference
            apply_role_preference(team_cfg["roles"])
        return path

    if args.yes and sys.stdin.isatty():
        console.print("   [WARN] Databricks host/token not found, and --yes skips the prompt -- "
                       "set DATABRICKS_HOST/DATABRICKS_TOKEN (or ~/.databrickscfg), or re-run without --yes.")
        return None
    console.print("   Databricks host/token not found (checked env, team.json, ~/.databrickscfg, "
                   "ucode-settings.json).")
    host = pasted_value(_prompt_plain("   DATABRICKS_HOST (e.g. https://your-workspace.cloud.databricks.com)"))
    if not host:
        console.print("   [WARN] no host entered -- Databricks will not be configured yet.")
        return None
    token = _prompt_secret("   DATABRICKS_TOKEN")
    if not token:
        console.print("   [WARN] no token entered -- Databricks will not be configured yet.")
        return None
    path = _env_file_path()
    _write_env_var(path, "DATABRICKS_HOST", host)
    _write_env_var(path, "DATABRICKS_TOKEN", token)
    os.environ["DATABRICKS_HOST"] = host
    os.environ["DATABRICKS_TOKEN"] = token
    console.print(f"   [OK] wrote DATABRICKS_HOST/DATABRICKS_TOKEN to {path}")
    return path


def _ensure_anthropic_key(args, console: Console) -> Optional[Path]:
    """1.0.1 hotfix 13: the fourth provider -- a direct `ANTHROPIC_API_KEY`
    against api.anthropic.com (`ant:` models), previously not offered by
    `init` at all (the old home/work/claude presets had no slot for it)."""
    from halo_harness.providers.config import redact, resolve_anthropic
    existing = resolve_anthropic()
    if existing is not None and not getattr(args, "replace_key", False):
        console.print(f"   [OK] Anthropic API key: already configured ({redact(existing.api_key)}) -- not changed "
                      f"(--replace-key asks for a new one).")
        return None
    if args.yes and sys.stdin.isatty():
        console.print("   [WARN] ANTHROPIC_API_KEY not found, and --yes skips the prompt -- "
                       "set ANTHROPIC_API_KEY (or re-run `halo init` without --yes).")
        return None
    console.print("   ANTHROPIC_API_KEY not found (get one at https://console.anthropic.com/settings/keys).")
    value = _prompt_secret("   ANTHROPIC_API_KEY")
    if not value:
        console.print("   [WARN] no key entered -- the Anthropic API will not be configured yet.")
        return None
    path = _env_file_path()
    _write_env_var(path, "ANTHROPIC_API_KEY", value)
    os.environ["ANTHROPIC_API_KEY"] = value
    console.print(f"   [OK] wrote ANTHROPIC_API_KEY to {path}")
    return path


def _step_credentials(provider: str, args, console: Console) -> list:
    console.print("Credentials:")
    if provider == "openrouter":
        path = _ensure_openrouter_key(args, console)
    elif provider == "databricks":
        path = _ensure_databricks_creds(args, console)
    else:
        path = _ensure_anthropic_key(args, console)
    return [str(path)] if path else []


# ---------------------------------------------------------------------------
# Step 3: default model
# ---------------------------------------------------------------------------

def _model_belongs_to_provider(model_ref_raw: str, provider: str) -> bool:
    """1.0.1 part 2 fixpass finding 7: whether an already-configured custom
    `config.json` model ref plausibly belongs to `provider` -- the gate for
    init's own "keep a custom value" rule below, which must never keep
    ANOTHER provider's ref just because the user happens to have one
    configured. Verified live: config pinned to `or:deepseek/...`, running
    `init --provider databricks --yes` "kept" it, so the live pong -- and
    every later launch -- targeted OpenRouter through a Databricks setup
    run, which the gate then refused outright (every later launch failed
    "invalid --model")."""
    prefix = {"databricks": "dbx:", "openrouter": "or:", "anthropic": "ant:"}.get(provider)
    if prefix and model_ref_raw.startswith(prefix):
        return True
    if provider == "databricks":
        if model_ref_raw.startswith("databricks-") or model_ref_raw.startswith("system.ai."):
            return True
        from halo_harness.model import _is_cached_databricks_endpoint
        return _is_cached_databricks_endpoint(model_ref_raw)
    if provider == "openrouter":
        # The bare `vendor/model` OpenRouter form (no `or:` prefix).
        if "/" in model_ref_raw and model_ref_raw.count("/") == 1 and not any(ch.isspace() for ch in model_ref_raw):
            vendor, _, rest = model_ref_raw.partition("/")
            return bool(vendor and rest)
    return False


def _step_default_model(provider: str, args, console: Console, *, write: bool = True) -> "tuple[str, Optional[Path]]":
    """The provider's own STARTING default -- `write=False` (used when this
    provider isn't the only one in play, see `_step_finalize_default_model`
    below) computes it without touching config.json at all, so a later
    cross-provider pick is never fighting an intermediate write."""
    from halo_harness.config.paths import bridge_home
    from halo_harness.theme import get_config_value, set_config_value
    team_default = None
    if provider == "databricks" and not args.model:
        from halo_harness.team_config import load_team_config
        team_cfg, _warnings = load_team_config(Path.cwd(), team_flag=getattr(args, "team", None))
        team_default = (team_cfg or {}).get("default_model")
    chosen = args.model or team_default or PROVIDER_DEFAULT_MODEL[provider]
    if not write:
        return chosen, None
    current = get_config_value("model", default=None)
    if current == chosen:
        console.print(f"   Default model: {chosen} (unchanged)")
        return chosen, None
    # 1.0.1 part 2 (reviewer minor): a custom model already configured must
    # survive a re-run of init for the SAME (or any) provider unless the
    # user explicitly passed --model THIS run -- init's own module
    # docstring already promises "re-running shows the current state and
    # changes nothing already correctly configured", but this step used to
    # overwrite ANY existing value with the provider's own hardcoded
    # default the moment they merely differed (e.g. `init --provider
    # databricks --yes` on a box already pinned to a non-default endpoint
    # silently reset it back to the Databricks preset's own default).
    # `_step_finalize_default_model` already applies this exact rule for
    # the cross-provider pick (1.0.1 fixpass finding 9); this is the SAME
    # rule for the earlier per-provider step finding 9 never touched.
    #
    # 1.0.1 part 2 fixpass finding 7: kept ONLY when `current` actually
    # belongs to the PROVIDER BEING SET UP right now (never another
    # provider's ref -- see `_model_belongs_to_provider`'s own docstring)
    # AND no team.json default applies (a team default is an explicit,
    # shared decision that outranks whatever one person's box happened to
    # have configured before).
    if (isinstance(current, str) and current and not args.model and not team_default
            and _model_belongs_to_provider(current, provider)):
        console.print(f"   Default model: {current} (kept -- custom value already configured)")
        return current, None
    set_config_value("model", chosen)
    path = bridge_home() / "config.json"
    console.print(f"   Default model: {chosen} -- wrote {path}")
    if args.model:  # 3.3.5.0 R0b (d): a --model that cannot orchestrate here says so, with the lineup command
        try:
            from halo_harness.agent.main_model_check import config_lines
            for line in config_lines(chosen, bridge_home()):
                console.print(f"   {line}", markup=False)
        except Exception:
            pass
    return chosen, path


# ---------------------------------------------------------------------------
# Step 4: checks (doctor + models --refresh)
# ---------------------------------------------------------------------------

def _print_work_catalog_summary(console: Console, model_raw: str) -> None:
    """H14 scope I: "prints the count of models available and the default"
    -- read straight back from the JUST-refreshed dbx-endpoints.json, so
    the number always matches what `/model`/`models --refresh` would show,
    never a separately-maintained count. 1.0.1 hotfix 4: "chat-capable" now
    counts by the endpoint's own `task` (`dbx_routing.is_chat_task`), not
    `bool(api_types)` -- verified live: a workspace whose cache predates
    this milestone's own `api_types` field showed "0 chat-capable" here
    while `halo models`' own table said "chat yes" for the SAME
    rows (that table used a different, name-based heuristic) -- the two
    must never disagree again."""
    from halo_harness.config.paths import bridge_home
    from halo_harness.providers.databricks import load_dbx_endpoints_json
    from halo_harness.providers.dbx_routing import is_chat_task
    endpoints = load_dbx_endpoints_json(bridge_home())
    chat = sum(1 for e in endpoints.values() if isinstance(e, dict) and is_chat_task(e.get("task")))
    console.print(f"   {len(endpoints)} Databricks endpoint(s) cached ({chat} chat-capable) -- default: {model_raw}")


def _step_checks(args, console: Console, cwd: Path, *, provider: str = "", model_raw: str = "") -> "tuple[list, bool]":
    console.print("Checks:")
    if getattr(args, "terminal", False) and not _non_interactive(args) and not _confirm(
            args, console, "   Run halo doctor now (reads this box: env file, providers, PATH; no model call)?",
            default=True):  # 3.4.0.0 B2: the console setup asks
        console.print("   doctor: skipped (halo doctor runs it any time)")
        lines, ok = [], True
    else:
        from halo_harness.doctor import run_checks
        lines, ok = run_checks(cwd=cwd)
    from rich.markup import escape
    for line in lines:  # (none when the console setup skipped doctor)
        # Doctor lines carry paths and brackets; print them literally so a
        # `[/home/...]` in a path can never read as a rich closing tag.
        console.print(f"   {escape(line)}")
    if args.no_live:
        console.print("   (catalog refresh skipped: --no-live)")
    else:
        console.print("   refreshing model catalogs (models --refresh)...")
        from halo_harness.catalog_cli import cmd_models
        try:
            cmd_models(["--refresh"])
            if provider == "databricks":
                _print_work_catalog_summary(console, model_raw)
        except Exception as e:
            console.print(f"   [WARN] catalog refresh failed: {type(e).__name__}: {e}")
    return lines, ok


# ---------------------------------------------------------------------------
# 1.0.1 hotfix 5: an interactive model picker, offered right after the
# catalog is refreshed (step 4) -- `--yes`/`--model` skip it outright (the
# user already made a choice); with no real terminal, a numbered list is
# printed and read off one stdin line instead of the full-screen picker.
# ---------------------------------------------------------------------------

def _run_entry_picker(args, console: Console, entries: "list[dict]") -> "Optional[str]":
    """The model pick for ANY `model_display`-shaped entries list (the per-provider default and the final
    cross-provider one): a short numbered list read off one line (3.4.0.0 B2: the full-screen picker left with the
    terminal wizard). `--yes` is checked by the caller; an empty line keeps the default, never blocks (fx jb15: an
    ended input stops the setup that asks)."""
    return _numbered_model_pick(entries, console)


def _chat_capable_dbx_entries(state_dir) -> "list[dict]":
    """`[{"ref": "dbx:<name>", "group": "<family>", "context_tokens",
    "max_output_tokens", "price_in_per_m", "price_out_per_m", "detail"},
    ...]`, chat-capable only (`dbx_routing.is_chat_task`) -- the SAME
    "family x api_types" data `halo models`/the `/model` picker
    already show (1.0.1 hotfix 12: including ctx/output/price, via
    `model_display.databricks_row_fields`), never a separately-maintained
    list. Rendered through `model_display.format_model_row`, same as every
    other model-listing surface."""
    from halo_harness.model_display import databricks_row_fields
    from halo_harness.providers.databricks import dbx_endpoints_cache_is_old_shape, load_dbx_endpoints_json
    from halo_harness.providers.dbx_routing import PATH_TYPE_DISPLAY, classify_family, default_path_type, is_chat_task
    from halo_harness.providers.profiles import decision_only_info, load_model_table
    endpoints = load_dbx_endpoints_json(state_dir)
    old_shape = dbx_endpoints_cache_is_old_shape(endpoints)
    # 2.0.2 review finding 8 (major): a decision-only/judge endpoint is
    # chat-shaped (`is_chat_task` alone lets it through) but takes no
    # tools at all -- shown here as an ordinary family row with nothing
    # marking it different, it could become `config.model`/the session's
    # default via init/the wizard's own default-model picker, after which
    # every real turn failed with ToolsNotSupported. Loaded ONCE for the
    # whole list rather than per-row.
    _decision_only_model_table = load_model_table()
    out = []
    for name in sorted(endpoints):
        e = endpoints[name] if isinstance(endpoints[name], dict) else {}
        if not is_chat_task(e.get("task")):
            continue
        if decision_only_info(name, _decision_only_model_table) is not None:
            continue
        family = classify_family(name, foundation_model_name=e.get("foundation_model_name") or "",
                                  model_class=e.get("model_class") or "")
        path_type = "unknown" if old_shape else default_path_type(name, state_dir)
        path_display = PATH_TYPE_DISPLAY.get(path_type, path_type)
        try:
            fields = databricks_row_fields(name, state_dir=state_dir)
        except Exception:
            fields = {}
        out.append({"ref": f"dbx:{name}", "group": family, "detail": f"{family} · {path_display}",
                    "context_tokens": fields.get("context_tokens"), "max_output_tokens": fields.get("max_output_tokens"),
                    "price_in_per_m": fields.get("price_in_per_m"), "price_out_per_m": fields.get("price_out_per_m")})
    return out


PICK_ROWS = 15


def _numbered_model_pick(entries: "list[dict]", console: Console) -> "Optional[str]":
    """The no-TTY fallback: a plain numbered list, one stdin line read for
    the choice -- `None` (keep whatever default is already chosen) on
    an empty line (fx jb15: anything else that is no answer asks again; an
    ended input stops the setup that asks and is `None` in a run that does not)."""
    from halo_harness.model_display import ROW_HEADER, format_model_row
    shown = entries[:PICK_ROWS]  # 3.4.0.0 B2: a short list; any other model is typed as its ref
    console.print("   Pick a default model: a number, or type a model ref (Enter keeps the current default):")
    console.print(f"   {ROW_HEADER}")
    for i, e in enumerate(shown, 1):
        console.print(f"     {i}. {format_model_row(e)}")
    if len(entries) > len(shown):
        console.print(f"     ... and {len(entries) - len(shown)} more: type one's ref (halo models lists them)")
    while True:
        raw = (_prompt_plain("   choice") or "").strip()  # fx jb15: an ended input stops the setup that asks
        if not raw:
            return None
        if ":" in raw:
            return raw
        from halo_harness.numbered import pick
        if pick(raw, len(shown)) is not None:
            return shown[pick(raw, len(shown)) - 1]["ref"]
        if raw.lower() in ("q", "quit"):
            raise SetupQuit()
        console.print(f"   type a number from 1 to {len(shown)}, a model ref (with its prefix, like or:), Enter to keep "
                      "the current default, q or Ctrl+C to stop", markup=False, highlight=False)


def _step_pick_model(args, console: Console, provider: str, model_ref_raw: str, *, write: bool = True) -> str:
    """Returns the (possibly user-picked) model ref -- unchanged from
    `model_ref_raw` whenever the picker is skipped, cancelled, offers
    nothing (no chat-capable endpoint cached), or picks nothing. `write`
    (default True) persists the pick to config.json the SAME way step 3
    does; `_step_finalize_default_model` passes `write=False` when more
    than one provider is in play for THIS call (its own single final pick,
    across every configured provider, is what actually gets written)."""
    if args.yes or args.model:
        return model_ref_raw
    from halo_harness.config.paths import bridge_home
    state_dir = bridge_home()
    entries = model_entries_for_provider(provider, state_dir)
    if not entries:
        return model_ref_raw
    chosen = _run_entry_picker(args, console, entries)
    if write and chosen and chosen == model_ref_raw:  # 3.6.0.11: the default picked again is a pick too (nothing to
        # write). With write=False the run's final pick decides (it writes, or keeps the old model on Esc)
        from halo_harness.launch_state import forget_last_model
        forget_last_model()
    if not chosen or chosen == model_ref_raw:
        return model_ref_raw
    if write:
        from halo_harness.theme import set_config_value
        set_config_value("model", chosen)
        console.print(f"   Default model: {chosen} (picked interactively) -- wrote {state_dir / 'config.json'}")
    return chosen


def _step_finalize_default_model(args, console: Console, configured_this_run: "list[str]",
                                  picked_per_provider: "dict[str, str]") -> str:
    """1.0.1 hotfix 13: "when more than one provider ends up configured,
    one last arrow-key pick 'Default model' across all configured
    providers". `configured_providers()` re-checks ALL FOUR providers'
    real credential state (not just what this run itself touched), so a
    box that already had e.g. OpenRouter configured from before still
    offers it alongside whatever `init` just set up this time. With
    exactly one provider configured (now or already), that provider's own
    per-provider pick (already written) stands as-is -- no second prompt."""
    all_configured = configured_providers()
    if "ollama" in configured_this_run and "ollama" not in all_configured:  # jb10: no key, so not in that list;
        all_configured = ["ollama", *all_configured]  # first, so its models are never past the short list's end
    if len(all_configured) <= 1:
        only = all_configured[0] if all_configured else (configured_this_run[-1] if configured_this_run else None)
        if configured_this_run and configured_this_run[-1] == "ollama":  # fix: the Ollama pick was written last
            only = "ollama"
        return picked_per_provider.get(only, "") if only else ""
    from halo_harness.config.paths import bridge_home
    state_dir = bridge_home()
    entries = []
    for provider in all_configured:
        for e in model_entries_for_provider(provider, state_dir):
            entries.append({**e, "group": e.get("group") or provider})
    if not entries:
        # Nothing to pick from (e.g. every configured provider's own catalog
        # is still empty/unrefreshed) -- keep whichever provider was set up
        # LAST this run, same as the single-provider case above.
        last = configured_this_run[-1] if configured_this_run else all_configured[-1]
        return picked_per_provider.get(last, PROVIDER_DEFAULT_MODEL.get(last, ""))
    console.print(f"Default model ({len(all_configured)} providers configured: {', '.join(all_configured)}):")
    if args.yes:
        chosen = None
    else:
        chosen = _run_entry_picker(args, console, entries)
    if not chosen:
        # 1.0.1 fixpass finding 9: --yes / Esc'd out of the picker is NOT
        # "the user chose a value" -- keep the model each provider's own
        # setup step already wrote to config.json (the REAL current
        # default) instead of overwriting it with an arbitrary guess keyed
        # off all_configured's fixed definition order (which provider ends
        # up "last" there has nothing to do with what the user actually
        # just set up or already had -- verified: a box with Databricks AND
        # OpenRouter configured got `or:deepseek/...` written in place of
        # its real `dbx:` default on a plain double-Esc).
        from halo_harness.theme import get_config_value
        existing = get_config_value("model", default=None)
        if isinstance(existing, str) and existing:
            console.print(f"   Default model: {existing} (kept -- nothing chosen this run)")
            return existing
        # A genuinely fresh box with no model at all yet still needs ONE
        # written so init leaves it in a working state -- same fallback the
        # pre-fix code always used.
        last = configured_this_run[-1] if configured_this_run else all_configured[-1]
        chosen = picked_per_provider.get(last, PROVIDER_DEFAULT_MODEL.get(last, ""))
    from halo_harness.theme import set_config_value
    set_config_value("model", chosen)
    console.print(f"   Default model: {chosen} -- wrote {state_dir / 'config.json'}")
    return chosen


# ---------------------------------------------------------------------------
# 1.0.1 hotfix 18.1: default permission mode, after the provider(s)/default
# model are all settled.
# ---------------------------------------------------------------------------

_PERMISSION_MODE_ROWS = [
    ("auto", "auto (recommended) -- allow everything except explicit deny/ask rules"),
    ("acceptEdits", "acceptEdits -- file edits apply automatically, other tools still ask"),
    ("default", "default -- ask before edits and non-read-only tools"),
    ("plan", "plan -- research and propose a plan before making any change"),
]


def _step_pick_permission_mode(args, console: Console) -> str:
    """1.0.1 hotfix 18.1: "Default permission mode" -- a numbered list (3.4.0.0 B2: the arrow-key picker left
    with the terminal wizard), `auto` first and recommended since
    that's what `halo` itself runs in day to day and `default`
    (Claude Code's own factory setting) is the one new users most often
    find confusing on their FIRST run. Writes the flat `permission_mode`
    key straight to `~/.halo/config.json` -- `headless.py::
    build_session`'s own precedence chain (hotfix 18.2) reads it back as
    the layer between an explicit `--permission-mode` and settings.json's
    `permissions.defaultMode`. Never touches `~/.claude/settings.json`."""
    from halo_harness.config.paths import bridge_home
    from halo_harness.theme import get_config_value, set_config_value

    def _existing() -> "Optional[str]":
        v = get_config_value("permission_mode", default=None)
        return v if isinstance(v, str) and v else None

    console.print("Default permission mode:")
    if _non_interactive(args):  # 1.0.1 fixpass finding 9: --yes / no tty is NOT "the user chose a value": kept
        existing = _existing()
        if existing:
            console.print(f"   {existing} (non-interactive; kept the existing config.json value)")
            return existing
        console.print("   not set (non-interactive; pass `halo config set permission_mode ...` "
                       "or settings.json's own permissions.defaultMode to choose one)")
        return ""
    else:
        for i, (ref, label) in enumerate(_PERMISSION_MODE_ROWS, 1):
            console.print(f"   {i}. {label}")
        idx = _ask_number(f"   choose [1-{len(_PERMISSION_MODE_ROWS)}], default 1 (auto)", len(_PERMISSION_MODE_ROWS),
                          1, console)  # fx jb15: Enter is the default; letters are not
        chosen = _PERMISSION_MODE_ROWS[idx - 1][0]
    set_config_value("permission_mode", chosen)
    console.print(f"   Default permission mode: {chosen} -- wrote {bridge_home() / 'config.json'}")
    return chosen


# ---------------------------------------------------------------------------
# Step 5: live pong
# ---------------------------------------------------------------------------

def _pong_timer(seconds: float, fire):
    """3.6.0.36 A2d: the clock that bounds one pong (a test puts a stand-in here)."""
    import threading
    timer = threading.Timer(seconds, fire)
    timer.daemon = True
    return timer


def _run_live_pong(model_raw: str, cwd: Path, timeout: "Optional[float]" = None) -> "tuple[bool, str]":
    """Builds a real (bare) session for `model_raw` and drives one turn
    in-process (never shells out to `halo` itself), capturing the
    JSON result into an in-memory stream rather than real stdout -- the
    printed summary line is built from THAT (model/provider/reply/cost),
    so a key/token is never anywhere near what this function prints.
    3.6.0.36 A2d: with `timeout`, a model that has not answered within it is
    stopped by the session's own interrupt (`session.abort`, what Esc sets)
    and the line says it ran out of time; the wizard's pong passes none."""
    import io
    import json as json_mod
    try:
        from halo_harness import headless
        from halo_harness.output import PrintModeSink
    except Exception as e:
        return False, f"could not load the agent loop: {type(e).__name__}: {e}"
    try:
        build = headless.build_session(cwd=cwd, model_ref_raw=model_raw, bare=True, print_mode=True, max_turns=1)
    except Exception as e:
        return False, f"could not start a session for {model_raw!r}: {type(e).__name__}: {e}"
    session, mcp_manager = build.session, build.mcp_manager
    stream = io.StringIO()
    sink = PrintModeSink(output_format="json", session_id=build.session_log.session_id,
                          model=build.model_ref.raw, stream=stream, permission_denials=session.permission_denials)
    ran_out = []
    timer = None
    if timeout is not None:
        timer = _pong_timer(timeout, lambda: (ran_out.append(True), session.abort.set()))
        timer.start()
    try:
        exit_code = sink.consume(session.turn("Reply with the single word pong"))
    except Exception as e:
        if ran_out:
            return False, f"model={model_raw} ran out of time: no answer within {timeout:g} s, so Halo stopped the call"
        return False, f"live call failed: {type(e).__name__}: {e}"
    finally:
        if timer is not None:
            timer.cancel()
        try:
            session._fire_session_end("quit")
        except Exception:
            pass
        try:
            session.job_registry.kill_all()
        except Exception:
            pass
        if mcp_manager is not None:
            try:
                mcp_manager.close_all()
            except Exception:
                pass
    if ran_out:
        return False, f"model={model_raw} ran out of time: no answer within {timeout:g} s, so Halo stopped the call"
    try:
        obj = json_mod.loads(stream.getvalue())
    except ValueError:
        return False, "could not parse the live response"
    reply = str(obj.get("result") or "").strip()
    cost = obj.get("total_cost_usd")
    cost_str = f"${cost:.6f}" if isinstance(cost, (int, float)) else "n/a"
    line = f"model={build.model_ref.raw} provider={build.model_ref.provider} reply={reply!r} cost={cost_str}"
    if exit_code != 0 or not reply:
        return False, f"{line} (no valid reply)"
    return True, line


def _step_live_pong(model_raw: str, cwd: Path, console: Console, provider: str = "") -> bool:
    console.print(f"Live pong ({model_raw}):")
    ok, line = _run_live_pong(model_raw, cwd)
    console.print(f"   {'[OK]' if ok else '[WARN]'} {line}")
    if not ok and provider and re.search(r"HTTP 40[13]\b|credentials", line, re.I):  # fx studio pass 2: a key refused
        console.print(f"   Next: `halo init --provider {provider} --replace-key` asks for the key again.")
    elif not ok:
        console.print("   Next: `halo doctor` explains what's missing.")
    return ok


# ---------------------------------------------------------------------------
# Step 6: Linux fixes / Windows PATH check
# ---------------------------------------------------------------------------

def _fix_ripgrep(args, console: Console) -> Optional[str]:
    existing = shutil.which("rg")
    if existing:
        console.print(f"   [OK] rg (ripgrep): already on PATH ({existing}) -- not changed.")
        return None
    dest = Path.home() / ".local" / "bin"
    if not _confirm(args, console, f"   install a static rg into {dest}?", default=True):
        console.print("   skipped rg install.")
        return None
    from halo_harness.linux_fixes import install_static_ripgrep
    ok, msg = install_static_ripgrep(dest)
    if ok:
        console.print(f"   [OK] installed rg -> {msg}")
        return msg
    console.print(f"   [WARN] could not install a static rg -- fix: {msg}")
    return None


def _fix_local_bin_path(args, console: Console) -> Optional[str]:
    from halo_harness.linux_fixes import ensure_local_bin_on_rc, local_bin_on_noninteractive_path, rc_file_for_shell
    if local_bin_on_noninteractive_path():
        console.print("   [OK] ~/.local/bin already on PATH for a non-interactive shell -- not changed.")
        return None
    rc_path = rc_file_for_shell()
    if not _confirm(args, console, f"   add ~/.local/bin to PATH via {rc_path}?", default=True):
        console.print("   skipped the PATH rc-file line.")
        return None
    written, path = ensure_local_bin_on_rc()
    if written:
        console.print(f"   [OK] added the PATH line to {path}")
        return str(path)
    console.print(f"   [OK] {path} already has the PATH line -- not changed.")
    return None


def _check_windows_launcher(console: Console) -> None:
    exe = shutil.which("halo") or shutil.which("halo.exe")
    if exe:
        console.print(f"   [OK] halo launcher on PATH: {exe}")
        return
    console.print("   [WARN] halo launcher not found on PATH -- add the directory `uv tool install`/"
                   "`pip install --user` put it in (typically %USERPROFILE%\\.local\\bin, or a venv's own "
                   "Scripts\\ dir), or run `python -m halo_harness` from this checkout instead.")


def _check_macos(console: Console) -> None:
    """fx jb15: macOS gets none of the Linux offers (a static rg download from GitHub, a PATH line in ~/.profile, a
    file the Mac's zsh does not read): it says what a Mac user does, offers nothing and writes nothing."""
    rg = shutil.which("rg")
    if rg:
        _say(console, f"   [OK] rg (ripgrep): {rg}")
    else:
        _say(console, "   rg (ripgrep) is not installed: `brew install ripgrep` installs it.")
    local_bin = os.path.normcase(str(Path.home() / ".local" / "bin"))
    on_path = [os.path.normcase(p.rstrip("/")) for p in os.environ.get("PATH", "").split(os.pathsep) if p]
    if local_bin not in on_path:
        _say(console, "   ~/.local/bin (where `uv tool install` puts halo) is not on PATH: add the line "
                      "export PATH=\"$HOME/.local/bin:$PATH\" to ~/.zprofile (the file zsh reads), then open a new "
                      "terminal.")


def _step_linux_fixes(args, console: Console) -> list:
    console.print({"win32": "Windows PATH:", "darwin": "macOS checks:"}.get(sys.platform, "Linux fixes:"))
    if args.no_fixes:
        console.print("   skipped (--no-fixes)")
        return []
    if sys.platform == "win32":
        _check_windows_launcher(console)
        return []
    written = []
    if sys.platform == "darwin":  # fx jb15: no Linux offer on a Mac
        _check_macos(console)
    else:
        rg_path = _fix_ripgrep(args, console)
        if rg_path:
            written.append(rg_path)
        rc_path = _fix_local_bin_path(args, console)
        if rc_path:
            written.append(rc_path)
    if not (os.environ.get("VISUAL") or os.environ.get("EDITOR")):
        console.print("   $VISUAL/$EDITOR is not set -- add e.g. `export EDITOR=nano` to your shell rc "
                       "if you want Ctrl+E (edit the prompt draft) to work.")
    return written


# ---------------------------------------------------------------------------
# Step 7: summary
# ---------------------------------------------------------------------------

_FIX_RE = re.compile(r"-> (?:fix|see): (.+)$")


def _first_fix_hint(lines: list) -> Optional[str]:
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("[WARN]") or stripped.startswith("[MISSING]"):
            m = _FIX_RE.search(stripped)
            if m:
                return m.group(1).strip()
    return None


def _step_summary(console: Console, written: list, pong_ok: bool, doctor_lines: list, *, no_live: bool,
                   configured_this_run: "list[str]", final_model: str) -> None:
    console.print("Summary:")
    if configured_this_run:
        console.print(f"   provider(s) set up this run: {', '.join(configured_this_run)}")
    if final_model:
        console.print(f"   default model: {final_model}")
    if written:
        for w in written:
            console.print(f"   wrote {w}")
    else:
        console.print("   nothing new written (already configured).")
    if no_live or pong_ok:
        console.print("   Run `halo` to start.")
    else:
        hint = _first_fix_hint(doctor_lines)
        console.print(f"   Next: {hint}" if hint else "   Next: run `halo doctor` for details.")
    # Addendum to H15 (owner report from the work VM): `halo` typed
    # OUTSIDE the checkout did not work -- only the checkout's own bin/
    # wrapper had ever been used. The SAME doctor check/fix line ends every
    # init run, success or not, so this is never missed on a first run.
    from halo_harness.doctor import MISSING, WARN, check_command_on_path
    path_line = check_command_on_path()
    console.print(f"   {path_line}")
    if path_line.startswith(WARN) or path_line.startswith(MISSING):
        console.print("   Run it from any directory -- the checkout is only for `git pull`.")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="halo init", add_help=True,
        description="Set up halo. On a terminal it opens Halo Studio on its Setup section (providers, the "
                     "default model, permissions, the terminal theme, the map, the checks) and waits: press Done on "
                     "Setup's Summary and halo starts in this terminal (Ctrl+C stops waiting and closes Studio; "
                     "--no-launch serves Setup and starts nothing). --terminal asks the essentials line by line here "
                     "instead (a provider and its key, the default model, the permission mode, doctor), and so does a "
                     "box where no browser can open (SSH, no DISPLAY, HALO_NO_BROWSER); it ends on the Studio address for the rest. --provider/--yes set a "
                     "provider up without asking: its credentials, a default model, doctor, a live pong and the Linux "
                     "setup fixes.",
    )
    parser.add_argument("--provider", action="append", choices=list(PROVIDERS) + ["ollama"], default=None,
                         metavar="{databricks,openrouter,anthropic,ollama}",
                         help="set up this provider non-interactively (repeatable, first-listed first); "
                              "omit for the interactive provider picker. ollama: no key; --model <name>[@<host>] "
                              "picks one of the server's models (beside another provider: --model ol:<name>)")
    parser.add_argument("--preset", choices=["home", "work"], default=None,
                         help="deprecated alias for --provider: home=openrouter, work=databricks")
    parser.add_argument("--model", default=None, metavar="REF", help="override the provider's own default model")
    parser.add_argument("--yes", action="store_true", help="accept every default without prompting")
    parser.add_argument("--replace-key", action="store_true",
                        help="ask for the provider's key (or token) again even when one is set: replaces a key the "
                             "provider refuses")
    parser.add_argument("--no-live", action="store_true", help="skip the catalog refresh and the live pong")
    parser.add_argument("--no-fixes", action="store_true", help="skip the Linux rg/PATH fixes step")
    parser.add_argument("--team", default=None, metavar="PATH|URL",
                         help="a team.json preset (host/default model/gateway preference/DBU price -- "
                              "never a token); overrides .halo/team.json / ~/.halo/team.json")
    # 3.4.0.0 B2: `--step` is `halo setup <step>`: Studio's Setup on that page (the console line where no browser opens)
    parser.add_argument("--step", default=None, metavar="STEP",
                         help="open Studio's Setup on one page (providers, local, model, permissions, theme, team, "
                              "linux, check): the same as `halo setup <step>`")
    parser.add_argument("--terminal", action="store_true",
                         help="ask the essentials line by line here instead of opening Setup in Studio "
                              "(also what runs when no browser can open: SSH, no DISPLAY, HALO_NO_BROWSER)")
    # 3.3.3.0 R1: `halo init` waits for Setup's Done and starts halo; this returns.
    parser.add_argument("--timings", action="store_true",
                        help="print the wall and CPU time of each step: init's own, then the Studio it starts (each "
                             "start phase, its first 40 requests, its CPU at 5, 10, 30 and 60 s)")
    parser.add_argument("--no-launch", action="store_true",
                         help="open Setup and serve it from here, but start no halo after its Done (Ctrl+C here "
                              "closes Studio; a Studio already running for this home is used and this returns; "
                              "HALO_INIT_NO_LAUNCH=1 does the same)")
    return parser


def _run_provider_setup(provider: str, args, console: Console, cwd: Path,
                         *, write_model: bool) -> "Optional[tuple]":
    """Runs ONE provider's whole path: credentials -> checks/catalog
    refresh -> default-model pick -> live pong. Returns `(model_ref_raw,
    written_paths, doctor_lines, pong_ok)`, or `None` when the provider
    flatly can't be set up right now."""
    console.print(f"[bold]{PROVIDER_LABEL[provider].split(' -- ', 1)[0]}[/bold]")
    written = _step_credentials(provider, args, console)
    # H15 item 21.1: enabled as soon as credentials/a login actually
    # resolve -- BEFORE the catalog refresh/model-pick/live-pong steps
    # below, every one of which resolves a real `--model`-style ref for
    # THIS SAME provider and would otherwise refuse it outright (item
    # 21.3's own refusal rule applies the instant a `providers` block
    # exists, e.g. from the one-time migration above) -- completing a tab
    # is what enables it, but "completing" starts the moment credentials
    # are confirmed present, not only once every later step has also run.
    # Only when the provider actually HAS credentials/a login now (the
    # user may have declined every prompt and left it unconfigured, in
    # which case there's nothing to enable yet).
    #
    # 1.0.1 part 2 fixpass finding 15: `enable_if_was_explicitly_disabled`,
    # never a bare `enable()` -- auto-detection already covers the ordinary
    # case; writing a permanent override here would survive a LATER
    # revocation (a deleted key) that auto-detection
    # alone would otherwise have reflected immediately. Only an existing
    # explicit `enabled: false` (e.g. a previous `providers disable`) gets
    # flipped back to `true` by completing this provider's setup again.
    if provider_status(provider) == "configured":
        from halo_harness.providers.enablement import enable_if_was_explicitly_disabled
        enable_if_was_explicitly_disabled(provider)
    model_ref_raw, model_path = _step_default_model(provider, args, console, write=write_model)
    if model_path:
        written.append(str(model_path))
    doctor_lines, _doctor_ok = _step_checks(args, console, cwd, provider=provider, model_raw=model_ref_raw)
    model_ref_raw = _step_pick_model(args, console, provider, model_ref_raw, write=write_model)
    pong_ok = True
    if args.no_live:
        console.print("Live pong: skipped (--no-live)")
    else:
        pong_ok = _step_live_pong(model_ref_raw, cwd, console, provider)
    return model_ref_raw, written, doctor_lines, pong_ok


def _studio_line(console: Console, *, printed: bool) -> None:
    """3.4.0.0 B2: the console setup ends on where the rest is: Studio's Setup (local models, the theme,
    the Linux fixes, the checks, the machines). A Studio already running for this home gives its address and the
    port-forward line; none: how to start one (it prints both). `printed`: the door already printed the address."""
    from halo_harness.studio import launch
    from halo_harness.studio.setup_door import _state_dir, forward_hint
    url = "" if printed else (launch.existing_url(_state_dir(), "setup", "setup") or "")
    if url:
        _say(console, f"The rest (local models, theme, Linux fixes, checks, machines) is in Studio's Setup: {url}")
        if forward_hint(url):
            _say(console, forward_hint(url))
    elif not printed:
        _say(console, "The rest (local models, theme, Linux fixes, checks, machines) is in Studio's Setup: "
                      "halo studio --mode setup starts it and prints its address (over SSH, with the port-forward line).")
    else:
        _say(console, "The rest (local models, theme, Linux fixes, checks, machines) is in Studio's Setup "
                      "at the address above.")
    # 3.6.0.51: OpenAI on a ChatGPT plan is its own sign-in, never a key this setup asks for
    _say(console, "OpenAI's models on your ChatGPT plan, with no API key: `halo chatgpt signin` (or Studio's Setup -> "
                  "Providers).")


def _open_setup_in_studio(args, console: Console, cwd: Path) -> bool:
    """3.3.0.0 R4: bare `halo init` on a terminal starts or reuses Studio and opens it on Setup
    (`?mode=setup&first=1`), prints one line and is done: True. False runs the console setup (3.4.0.0 B2):
    `--terminal`, or a flag only the console honours (`--team`, `--no-live`), or no browser could open here (the URL
    and the port-forward hint are printed first: studio/setup_door.py)."""
    if args.terminal or args.team or args.no_live:
        return False
    from halo_harness import init_wait
    from halo_harness.studio.setup_door import SetupTarget, cli_door
    say = lambda line: _say(console, line)  # noqa: E731
    if getattr(args, "timings", False):  # 3.6.0.0 R14: init's own time to the door, then the Studio's lines
        import time
        from halo_harness.studio import timings as T
        from halo_harness.studio.setup_door import _state_dir
        t0, c0 = time.perf_counter(), time.process_time()
        path = T.init_file(_state_dir())
        if path:
            T.tail(path, say)
        opened = cli_door(SetupTarget(first=True), terminal_cli="halo init --terminal", fallback="setup", cwd=cwd,
                          say=say, wait=init_wait.wanted(args))
        say(f"timings: init: Studio's door in {time.perf_counter() - t0:.3f} s wall, {time.process_time() - c0:.3f} s cpu"
            " (this process; a Studio already running prints no lines of its own)")
        return opened
    return cli_door(SetupTarget(first=True), terminal_cli="halo init --terminal", fallback="setup", cwd=cwd,
                    say=say, wait=init_wait.wanted(args))


def _say(console: Console, line: str) -> None:
    console.print(line, markup=False, highlight=False, soft_wrap=True)


def _wait_for_setup_done(args, console: Console, cwd: Path) -> int:
    """3.3.3.0 R1: after the door, unless `--no-launch` / HALO_INIT_NO_LAUNCH=1: wait for Setup's Done, then
    the Summary's four lines and bare halo here (halo_harness/init_wait.py); Ctrl+C or Studio gone: one line, 0."""
    from halo_harness import init_wait
    if not init_wait.wanted(args):
        _say(console, init_wait.FINAL_LINE)  # 3.3.15.0 R6: --no-launch returns, saying how both come up
        return 0
    from halo_harness.studio.setup_door import _state_dir
    return init_wait.run(lambda line: _say(console, line), cwd=cwd, state_dir=_state_dir())


STOPPED_LINE = "halo init: stopped; nothing more was written."


def cmd_init(argv: list) -> int:
    """`halo init`. Ctrl+C at any of its prompts stops it here: one line, exit 130 (fx studio pass 2: a prompt read it
    as "no key" or as the default answer and init went on writing config.json and running doctor)."""
    try:
        return _cmd_init(argv)
    except KeyboardInterrupt:
        print(f"\n{STOPPED_LINE}", file=sys.stderr, flush=True)
        return 130
    except InputEnded:  # fx jb15: Ctrl+D, a closed terminal, a pipe that ran out: a stop, never the defaults
        print(f"\n{INPUT_ENDED_LINE}", file=sys.stderr, flush=True)
        return 1
    except SetupQuit:  # fx jb15: 'q' at a numbered pick
        print(STOPPED_LINE, file=sys.stderr, flush=True)
        return 1
    finally:
        _ASKING.clear()


def _cmd_init(argv: list) -> int:
    args = _build_parser().parse_args(argv)
    _ASKING[:] = [args]  # fx jb15: read by _ended (args.terminal may still be set below)
    console = Console()
    if args.step:  # 3.4.0.0 B2: `halo init --step X` is `halo setup X`
        from halo_harness.setup_cli import cmd_setup
        return cmd_setup([args.step] + (["--terminal"] if args.terminal else []))

    from halo_harness.providers.config import load_env_file
    load_env_file(_env_file_path())

    # H15 item 21.4: one-time migration before anything else runs -- a box
    # that already had credentials in its OWN env file from before provider
    # enablement existed gets exactly those enabled; a no-op once a
    # `providers` block already exists, however it got there.
    from halo_harness.providers.enablement import ensure_providers_migrated
    migration_note = ensure_providers_migrated()
    if migration_note:
        console.print(f"[dim]{migration_note}[/dim]")

    console.print("[bold]halo init[/bold]")
    cwd = Path.cwd()
    written: list = []
    doctor_lines: list = []
    pong_ok = True
    configured_this_run: "list[str]" = []
    picked_per_provider: "dict[str, str]" = {}

    requested = _requested_providers(args, console)
    interactive_loop = requested is None
    if not interactive_loop and not requested:
        console.print("[red]--provider needs at least one value.[/red]")
        return 2

    # 3.3.0.0 R4: on a terminal `halo init` opens Studio's Setup; 3.4.0.0 B2: where it cannot (or with --terminal) the
    # console setup below asks the essentials line by line -- the same loop a piped run (every test, any script) takes.
    door_printed = False
    if interactive_loop and sys.stdin.isatty() and sys.stdout.isatty() and not args.yes:
        if _open_setup_in_studio(args, console, cwd):  # 3.3.0.0 R4: Setup in Studio is the door
            return _wait_for_setup_done(args, console, cwd)  # 3.3.3.0 R1: its Done starts halo here
        door_printed = not args.terminal and not args.team and not args.no_live
        args.terminal = True  # 3.4.0.0 B2: the fallback is the console setup, the same as --terminal

    if interactive_loop:
        while True:
            header = ("Select a provider to set up:" if not configured_this_run
                      else "Select another provider to set up (or Done):")
            choice = _step_select_provider(args, console, header=header)
            if choice is None or choice == "done":
                break
            # `write_model` is always True here -- with only one provider
            # configured so far this IS the real default; if a second one
            # gets configured later, `_step_finalize_default_model` below
            # overwrites config.json with its own single cross-provider pick.
            if choice == "ollama":  # fix: Ollama, no key: server, then one of its models (init_ollama.py)
                from halo_harness.init_ollama import run_ollama_setup
                result = run_ollama_setup(args, console)
            else:
                result = _run_provider_setup(choice, _args_for(choice, args), console, cwd, write_model=True)
            if result is None:
                continue  # error already printed -- back to the picker
            model_ref_raw, prov_written, prov_doctor, prov_pong_ok = result
            written.extend(prov_written)
            doctor_lines = prov_doctor
            pong_ok = prov_pong_ok
            configured_this_run.append(choice)
            picked_per_provider[choice] = model_ref_raw
            if _non_interactive(args):
                break  # never loop in a non-interactive run (3.4.0.0 B2: --terminal asks)
            if not _confirm(args, console, "Set up another provider?", default=False):
                break
    else:
        for choice in requested:
            if choice == "ollama":  # jb10: the flag runs the picker's Ollama steps (--model takes the pick)
                from halo_harness.init_ollama import run_ollama_setup
                result = run_ollama_setup(args, console)
            else:
                result = _run_provider_setup(choice, _args_for(choice, args), console, cwd, write_model=True)
            if result is None:
                return 2
            model_ref_raw, prov_written, prov_doctor, prov_pong_ok = result
            written.extend(prov_written)
            doctor_lines = prov_doctor
            pong_ok = prov_pong_ok
            configured_this_run.append(choice)
            picked_per_provider[choice] = model_ref_raw

    final_model = _step_finalize_default_model(args, console, configured_this_run, picked_per_provider)

    _step_pick_permission_mode(args, console)  # 1.0.1 hotfix 18.1

    written.extend(_step_linux_fixes(args, console))

    _step_summary(console, written, pong_ok, doctor_lines, no_live=args.no_live,
                  configured_this_run=configured_this_run, final_model=final_model)

    if not args.no_live and not pong_ok:
        return 1
    # 3.4.0.0 B: no guided-first-run offer here (it is the first-run pack's `halo start`)
    if interactive_loop:
        _studio_line(console, printed=door_printed)  # 3.4.0.0 B2: the console setup ends on where the rest is
    from halo_harness.init_wait import FINAL_LINE  # 3.3.15.0 R6: the console flow starts nothing
    _say(console, FINAL_LINE)
    return 0
