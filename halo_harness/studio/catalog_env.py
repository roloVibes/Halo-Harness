"""halo_harness.studio.catalog_env -- the environment Studio's model catalog
resolves providers with (Halo 3.1.4.0 R4).

The owner's live check of 3.1.3.0 on Kali: the TUI session ran on
`dbx:databricks-glm-5-3` while Studio's Models panel said "No provider is set
up in this Halo home yet". The session resolves providers through
`Settings.effective_env` (the env file, then the shell < user < trusted
project/local < policy settings.json `env` chain, headless.build_session);
Studio's catalog built `dict(os.environ)` -- a COPY, so every resolver's
settings-chain fallback (gated on `env is os.environ`) was skipped, and a key
that lives in a settings.json `env` block (a Databricks gateway's
ANTHROPIC_BASE_URL / ANTHROPIC_AUTH_TOKEN, DATABRICKS_HOST / TOKEN) never
counted. `catalog_env(cwd)` is the session's resolution: the env file loaded,
then `providers.config.listing_effective_env(cwd)` (the same chain, trust-aware).

Halo 3.6.0.41: `refresh_in_background(state_dir, cwd)` -- Studio's start
(studio/server.py `start_server`) refreshes every enabled provider's STALE
catalog on a daemon thread, as the terminal UI's launch does: the same function
(providers/catalog_refresh.refresh_stale_catalogs) and age rules, with this
module's env. It never holds the start, stores nothing beyond the catalog files
a refresh always rewrites, and asks nothing under offline mode or the test
seam. Before it, only the terminal UI's launch, its `/model` and `halo models
--refresh` refreshed a stale catalog, so a person who used only Studio kept a
list a provider had since changed (the gate's run on 3.6.0.40: an auto pick of
an OpenRouter model that was gone, HTTP 404).
"""

from __future__ import annotations

import logging
import threading
from pathlib import Path
from typing import Optional


def catalog_env(cwd: "Optional[Path | str]" = None) -> dict:
    """The env file, then the settings chain a session in `cwd` resolves (a fresh dict)."""
    from halo_harness.providers.config import listing_effective_env, load_provider_env_files
    load_provider_env_files()
    return dict(listing_effective_env(Path(cwd) if cwd else None))


def refresh_in_background(state_dir, cwd=None) -> "Optional[threading.Thread]":
    """Start the stale catalogs' refresh on a daemon thread and return it; None (nothing started) under the test seam
    (`BRIDGE_TEST_NO_BACKGROUND_NET=1`) or offline mode. A failed refresh keeps its previous cache (logged, one line)."""
    from halo_harness.config.paths import background_net_disabled
    from halo_harness.providers.http import offline_mode_enabled
    if background_net_disabled() or offline_mode_enabled():
        return None

    def _run() -> None:
        try:
            from halo_harness.providers.catalog_refresh import refresh_stale_catalogs
            _notes, failures = refresh_stale_catalogs(state_dir, catalog_env(cwd))
            if failures:
                logging.getLogger("bridge").info("studio: catalog refresh failed, using the previous cache: %s",
                                                 ", ".join(failures))
        except Exception:  # a refresh never takes Studio down
            pass
    t = threading.Thread(target=_run, name="halo-studio-catalog-refresh", daemon=True)
    t.start()
    return t
