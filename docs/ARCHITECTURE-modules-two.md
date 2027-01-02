# Architecture: the module map, part two

Read this when you look for the module behind the Ollama steward, packs, the extension API, isolation, Setup or Settings.

Part of [Architecture](ARCHITECTURE.md), which lists every part. Part one, [the module map](ARCHITECTURE-modules.md),
holds Studio, Orchestra, the unit of work, team, supervise, outcomes and knowledge.

## Module map, part two: the steward, packs, isolation, Setup, Settings

**The Ollama steward** (`halo_harness/ollama_steward/`, Halo 3.3.4.0 R1,
docs/MODELS-ollama-steward.md): the knowledge (`ollama_steward/
knowledge/*.md`, every claim tagged to `SOURCES.md`) and the hardware card
-- `ollama_steward/hardware_sources.py` (the parsers: the log's startup
block, `nvidia-smi` CSV, `system_profiler`, `/api/ps`),
`ollama_steward/hardware_readers.py` (the read-only readers: the log or
journald, the API, the GPU tools, over ssh for a remote host),
`ollama_steward/hardware.py` (the card and its lines) and
`ollama_steward/cli.py` (`halo ollama hardware`, `traffic`, `events`). R2,
every call leaves a record: `ollama_steward/ledger.py` (the ledger line,
`traffic.jsonl` written under a lock and rotated, read back, a calibration
load's line), `ollama_steward/ledger_call.py` (the observer
`agent/loop.py`'s `_stream` wraps every local-server call in),
`ollama_steward/ledger_switch.py` (3.3.5.0 R0: the line's `switched_from` and `fitted`),
`ollama_steward/ledger_prompt.py` (3.3.5.0 R4: the prompt budget's fields -- the composition, the prefix,
the preflight's decision, `warming`, `cache_reused_pct`),
`ollama_steward/traffic.py` (the rollups per host and model),
`ollama_steward/server_rules.py` (one server-log line to an event),
`ollama_steward/server_context.py` (the rules that need the lines around a
line and a clock), `ollama_steward/server_events.py` (`events.jsonl`, the
quiet period, the `/api/ps` deltas) and `ollama_steward/server_log.py` (the
read-only tail, journald, the watch loop); `peers/ollama_share.py` sends a
member's ledger lines to its hub and appends them there. R3: `ollama_steward/rules.py` (gather, the finding), the rules in
`ollama_steward/rules_window.py`, `ollama_steward/rules_reply.py`, `ollama_steward/rules_host.py`, `ollama_steward/fit.py` (the planner),
`ollama_steward/profiles.py` (`ollama.profiles`), `ollama_steward/profiles_role.py` (3.3.7.0 R3: a lane's own `<host>|<model>|<role>` key, `lane`), `ollama_steward/steward.py` (modes, journal, undo), `ollama_steward/cli_steward.py`;
`providers/ollama_fit_parts.py` (the corrected memory arithmetic), `agent/ollama_window_steward.py` (compaction before the call).
R4: `ollama_steward/job.py` (the one job per state dir: the tail, the timer, the frames), `ollama_steward/job_state.py` (its lock and status), `ollama_steward/notes.py` (the note lines, the hub's note on a member), `ollama_steward/agent.py` + `ollama_steward/agent_prompt.py` + `ollama_steward/agent_proposals.py` (the model, what it reads, its checked proposals), `ollama_steward/explain.py` (`halo ollama explain`); `tui/steward_notice.py` (the status bar and transcript line), `live/steward_attention.py` (the attention row).
R5: `studio/ollama_steward_api.py` (the `ollama/` routes: the steward, the hosts, the timeline, apply / dismiss / undo / run), `studio/ollama_hosts_view.py` (per host the card through a 60 s cache, the rollups, the models, the findings and the fit plan; the Hugging Face local servers' rows), `ollama_steward/steward_rollback.py` (the rollback judge, out of `steward.py`, which gained the profile lock and Dismiss), `commands/ollama_slash.py` (`/ollama`), `ui/src/routes/local/ostore.ts` (the steward panel), `ui/src/routes/settings/OllamaBlock.tsx`, `ui/src/routes/setup/StewardLine.tsx`. 3.3.13.1 (the steward hotfix): `ollama_steward/rules_reply_bound.py` (the reply reserve's bounds: from the measured cut, under the model's context minus the prompt and half the window, one an hour, never twice for a cut; the `reserve-loop` finding), `ollama_steward/agent_quiet.py` (a note only when a finding, a server or a profile changed), `ollama_steward/profiles_reset.py` (`halo ollama steward profiles reset`, Local's Reset); `providers/ollama_key_migrate.py` (a host's key value moved to the env file; the doctor row).
3.6.0.38 (P4): `ollama_steward/hand_out_note.py` (a finished hand-out's Steward line: the rules on its calls).
3.3.5.0 R0b (the model card): `providers/model_card.py` (`card_of`: what a model is and its sources),
`providers/model_card_purpose.py` (the family rules as code), `providers/model_card_words.py` (the `how` lines, the
chips), `providers/fit_meter.py` (fits / tight / spill / no), `agent/main_model_check.py` (the main-model line and the
coder-lane lineup), `agent/model_card_switch.py` (the card and the check in a `/model` switch), `model_card_cli.py`
(`halo models show`, `--cards`), `studio/model_card_api.py` (`models/card`, `models/lane`, `models/effort`,
`models/think`), `ollama_steward/rules_card.py` (`called-wrong`), `ollama_steward/rules_prompt.py` (3.3.16.1 `prompt-heavy`), `tui/widgets/lane_offer.py` +
`tui/lane_offer_flow.py` (the one-key offer), `ui/src/lib/ui/FitMeter.tsx`, `ui/src/routes/shared/ModelCard.tsx`,
`ui/src/routes/session/EffortMenu.tsx`.

**The host** (`halo_harness/host/`, Halo 3.3.7.0 R1, docs/HOST.md): `halo host`, the model-free process on the
machine that serves models -- `host/service.py` (the process: the listener, the steward's watch with `where="host"`,
the resources sampler, the ledger forwarder and the announce to a joined hub), `host/state.py` (its files, config
keys, peers and grants, the audit), `host/http.py` (the signed `/host/v1/` routes), `host/routes_view.py` (the
`view` answers: card, catalog with fit, profiles, events, the tail without request bodies), `host/answers.py` (the
fit simulation and the routing answer), `host/join.py` (a peer's half of pairing); `host_cli.py` (`halo host serve
| status | stop`), `host_pair_cli.py` (`pair | join`, `status --peer`), `host_install.py` (`install | uninstall`
through logon_units.py, remote/daemon_units.py before 3.3.13.0). The harness side: `ollama_steward/host_client.py` (`for_host`, the signed client,
the ladder's host rung) and `ollama_steward/host_reads.py` (the card, log, tail, events and profiles read through
it); `peers/hub_hosts.py` (the hub's list of announced hosts); `ui/src/routes/local/HostServedBy.tsx`.

**The host acts** (Halo 3.3.7.0 R2, docs/HOST.md "The vocabulary"): `host/grants.py` (per-peer grants under the host
machine's `host.allow_control`, `me`) and `host/pending.py` (the rows `ask` queues); `host/ops.py` (the typed
vocabulary's registry, `Ctx`, the params check), `host/ops_control.py` (warm, pin, unload, pivot, the profile
fixes), `host/ops_jobs.py` (the stated KV / flash lines, the battery, the bench, a twin's verify),
`host/ops_manage.py` (pull, delete, retire, the stated restart / env lines, revert), `host/routes_act.py` (the
acting routes behind the grants, the guards and the preview), `host/jobs.py` (the frames bus and the jobs),
`host/stream.py` (`GET stream`, moved out of http.py), `host/guards.py` (evidence, one at a time, the cooldown, the
rate limit), `host/verify.py` (before / after, keep or revert), `host/invariants.py` (the fit, one resident, the
helper's footprint), `host/findings.py` (`GET findings` with where / suggest), `host/ledger_take.py` and
`host/ledger_push.py` (a peer's calls into the host's ledger), `host/duty.py` (the duty steward's pass;
`host_steward_cli.py` is its command); `peers/hub_host_cmd.py` (a Studio command to a host, no member session),
`peers/ollama_share_cards.py` (speed cards, dialect records and the crash fingerprints with the ledger push);
`ollama_steward/host_land.py` (the steward lands through the host, the verdicts back), `ollama_steward/host_fold.py`
(a host's findings in a peer's run, the ledger push tick), `ollama_steward/steward_review.py` (the review half of
steward.py, moved for the cap); `studio/local_host_acts.py` (controls via the host, the job waiter) and
`studio/local_host_api.py` (request control, the pending rows, the stated line, the offline promise);
`agent/offline_promise.py`; `ui/src/routes/local/HostPending.tsx`, `HostStated.tsx`,
`ui/src/routes/session/OfflineChip.tsx`.

**The scheduler** (`halo_harness/local_sched/`, Halo 3.3.7.0 R3, docs/MODELS-ollama-steward-sched.md): what a
lineup's local models cost on a card and where they run -- `local_sched/facts.py` (a host's card, catalog row,
`/api/ps`, the helper, a lane's window), `local_sched/swap_cost.py` (a load's seconds: the ledger, the speed card,
the weights), `local_sched/warm_set.py` (the warm set: bin packing, the swaps a pass), `local_sched/pivot.py` (one
pivot as a visible step, one at a time per card, the minimum residency), `local_sched/preview.py` (a lineup's swap
preview and hygiene lines), `local_sched/loads.py` (the loading tax), `local_sched/place.py` (the placement solver
over the hosts' `route` answers and the local reads); `local_warm_cli.py` (`halo local warm <lineup>`),
`local_place_cli.py` (`halo local place`), `ollama_profile_cli.py` (`halo ollama profile`), `roles_fit.py` (the
spawn-time verdict), `models_auto_local.py` (Auto's fit + warm weights), `agent/local_hop.py` (the local -> local
hop), `studio/local_sched_api.py`; `ui/src/routes/local/HostWarm.tsx` (3.6.0.0 R5: the lineup's LineupSched.tsx went),
`HostsPlace.tsx`, `ui/src/routes/session/LoadingTax.tsx`.

**The guards, the refresh and the adviser** (Halo 3.3.7.0 R4, docs/MODELS-ollama-steward-guards.md and
docs/MODELS-adviser.md): `ollama_steward/idle.py` (is a card idle; a client that is not a halo in `/api/ps`),
`providers/local_bench_busy.py` (the busy wait's foreign reason), `host/residency.py` (the host's residency clock
every peer's `held_for` reads), `host/routes_guard.py` (`GET residency | idle | refresh`), `host/refresh_plan.py`
(what the off-hours refresh measures, why, when, how long) and `host/refresh.py` (the tick, one model at a time, the
stop on a call, the stamp, the roster review), `local_refresh_cli.py` (`halo local refresh`, `halo host refresh`);
`ollama_steward/tag_digests.py` (each tag's digest, the stale records), `ollama_steward/rules_drift.py` (`tag-drift`,
`tag-deleted`), `ollama_steward/dead_tag.py` (the one dead-tag line, `halo roles point`),
`models_library/nearest.py` (the nearest equivalent); `models_library/advise.py`, `advise_rules.py` and
`advise_lines.py` (the roster adviser), `local_advise_cli.py`; `agent/degrade_crash.py` (the ladder's crash
trigger); `providers/battery_vision_hf.py` and
`models_probe_hf.py` (the vision probe on a Hugging Face local server); `studio/local_guard_api.py`,
`studio/local_advise_api.py`, `studio/roles_point_api.py`; `ui/src/routes/local/HostGuards.tsx`,
`StewardRefresh.tsx`, `Adviser.tsx`, `advstore.ts`.

**Bundles and the steward's chat** (Halo 3.3.7.0 R5, docs/MODELS-bundles.md and docs/MODELS-ollama-steward-chat.md):
`packs/manifest_bundle.py` (the `bundle:` block: needs, reservation, routing, latency budget), `packs/bundles.py` (the
bundles here and the nine Halo ships, `templates/bundles/`), `packs/cli_bundle.py` (`halo pack verdict | on | off`,
`list --bundles`); `local_sched/bundle_fit.py` (the honest verdict), `local_sched/bundle_needs.py` (which model fills
each need, through a halo host's `route` or the local reads), `local_sched/bundle_options.py` (the ways out, each a
number), `local_sched/reserve.py` (the claims on each card and what is left for tasks), `local_sched/reserve_act.py`
(claim, release, the keep_alive change), `local_sched/claims_file.py` (where the claims live); `host/ops_claim.py` (the
host's `claim` / `release`, its invariants count them); `ollama_steward/chat.py`, `ollama_steward/chat_tools.py`,
`ollama_steward/chat_acts.py` and `ollama_steward/chat_log.py` (the chat, its tools, its acting tools, its log),
`ollama_steward/candidates.py` (the models that could run the steward), `ollama_steward/cli_steward_chat.py`
(`halo ollama steward chat | candidates`); `checks/steward.py` (the checklist's row);
`studio/packs_bundles_api.py`, `studio/local_steward_chat_api.py`; `ui/src/routes/packs/manager/Bundles.tsx`,
`bundlestore.ts`, `ui/src/routes/local/StewardPage.tsx`, `StewardChat.tsx`, `StewardModel.tsx`, `chatstore.ts`.

**The pool** (`halo_harness/local_pool/`, Halo 3.3.8.0 R1, docs/POOL.md): several paired hosts' GPU memory built to
serve one model over llama.cpp RPC (tested on stand-ins), known and told before anything runs. `local_pool/members.py`
(`<state>/pool/pool.json`: the members, their checks, who answers for a member's card), `local_pool/link.py` (the
adapter that carries a host's address: wired or Wi-Fi and its speed, per OS behind a runner seam; on the host card's `link` through
`host/routes_view.py` and in `peers/capabilities_host.py`), `local_pool/budget.py` (each member's free VRAM from its
host card, the tensor split), `local_pool/catalog.py` (the pool's models, every estimate marked), `local_pool/fit.py`
(single node / fits the pool / does not fit, every number said), `local_pool/recommend.py` (the ranking and the
preview before any download), `local_pool/scan.py` (the RPC-port scan and the members' RTT), `local_pool/library.py`
(the Library's Pool preset); `providers/rpc_probe.py` (the RPC-port probe: a TCP connect and its time, the sweep on
explicit action); `pool_cli.py`, `pool_scan_cli.py` (`halo pool`); `studio/pool_api.py`; `ui/src/routes/local/
PoolPage.tsx`, `PoolMembers.tsx`, `PoolRecommend.tsx`, `poolstore.ts`. 3.3.8.0 R3, the controller:
`local_pool/versions.py` (the llama.cpp build of llama-server and each rpc-server, compared), `local_pool/preflight.py` (every
check before a launch), `local_pool/hosts.py` (a member through its halo host: rpc, claim, unload, warm),
`local_pool/claims.py` (the pool's claim on every member, its lease, the release and the return pivots),
`local_pool/gguf.py` (where the GGUF is), `local_pool/launch.py` (the argv, start, stop, run.json),
`local_pool/spawn.py` (the llama-server process), `local_pool/entry.py` (the `pool` local-server entry and its key),
`local_pool/degrade.py` (running / degraded / down, the failed request's line), `local_pool/route.py` (the pool's
`route` answer, its pseudo-host for `place.solve`), `local_pool/peer.py` (the pool offered through the host's catalog
and resolved from a peer); `local_sched/lease.py` (the heartbeat that renews leased claims); `host/ops_rpc.py` (the
`rpc_server` op, `GET rpc`), `host/rpc_runner.py` (rpc-server's binary and its runner seam);
`ollama_steward/changes_pool.py` (warm / stop as changes, the auto-revert); `pool_run_cli.py` (`halo pool preflight | rpc | status |
stop`, `halo local serve --pool`), `host_rpc_cli.py` (`halo host rpc`); `studio/pool_act_api.py`; `ui/src/routes/
local/PoolRun.tsx`, `poolrunstore.ts`.

**Packs** (`halo_harness/packs/`, Halo 3.2.0.0 R1, docs/PACKS.md): the
names (`packs/names.py`: ids, `<id>--<name>`, the `pack:<id>` label and
`read_only_source`), `packs/semver.py` (versions and ranges),
`packs/manifest.py` (pack.yaml: read and validate; its shape is
`schemas/pack_yaml.py`, its JSON twin `packs/schema/pack.schema.json`),
`packs/discover.py` (the packs on disk, nearest first), `packs/state.py`
(state.json), `packs/settings.py` (`packs.settings.<id>` against the pack's
schema), `packs/resolve.py` (requires, the API and Halo ranges, cycles),
`packs/registry.py` (the active packs, cached), `packs/conflicts.py` (one name
offered twice), `packs/offers.py` (the names a pack offers, by kind),
`packs/grants.py` (requests, grants, enable and disable),
`packs/contribute.py` (the plugin roots, the bio and lineup tier, the hook and
MCP grant filters), `packs/journal.py` (the journal and its journaled writes),
`packs/fetch.py` (a folder or a git url), `packs/install.py` (install and
update), `packs/remove.py` (remove; your work stays), `packs/doctor.py`
(every problem; 3.3.10.0 R3: `packs/doctor_mcp.py`, an MCP command not on PATH), `packs/cli.py`, `packs/cli_ask.py` (3.4.1.2: the questions it asks in a terminal) and `packs/cli_views.py` (`halo pack`; 3.3.12.0 R4, the pack kit: `packs/scaffold/` and `packs/cli_new.py` for `halo pack new`, `packs/test_run.py`, `packs/test_run_parts.py`, `packs/test_run_proc.py`, `packs/test_run_mcp.py`, `packs/cli_test.py` and `ext/testing.py` for `halo pack test`, `packs/link.py` for `--link`, `packs/manifest_requires.py` for `requires:` tools);
`where/pack_files.py` is the packs group of `halo config where`. 3.2.0.0 R2,
a pack's bios and lineups: `packs/bio_models.py` (`models.capabilities` to the
best catalog model), `packs/bio_rules.py` (what a pack's bio and lineup may not
say, with the manifest), `packs/memory.py` (a pack bio's memory namespace,
recall's filter), `packs/lineup_run.py` (`workflows`, `acceptance.test` /
`review` as the Orchestra defaults), `packs/roles.py` (the bios and lineups
`halo pack inspect` / `doctor` and the list groups read; 3.6.0.0 R5d: `halo agents | workflows | maps copy` makes
your own copy of a pack's crew). 3.2.0.0 R3, Studio contributions:
`packs/studio_rules.py` and `packs/studio_keys.py` (what `contributes.studio` may say, with the manifest: the
panels, then the other keys),
`packs/studio_registry.py` (the registry the shell reads: ids qualified, routes
resolved, grant state); `studio/packs_studio_api.py` (`/api/pack/...`: the
registry, a pack's files and bundle, its settings form; 3.3.10.0 R3: `studio/packs_studio_bundle_api.py`, the
routes behind a bundle panel's `api`: publish, attention, mode) and
`studio/packs_studio_live.py` (the `pack_changed` frame; 3.2.2.0 R6: `studio/files_live.py`, the
`files_changed` frame for the lineup, bio, config and layout files). 3.2.0.0 R4, pack
capabilities: `packs/capability_rules.py` (what `contributes.capabilities` may say, with
the manifest: names, requires, no path in a description, no secret or
environment reference anywhere), `packs/capability_check.py` (each running
pack's capabilities, available here or not and why) and
`packs/contrib_views.py` (`halo pack inspect`'s contributes block, the doctor's
capability rows), 3.4.0.0 B (draft, API 1.3): `packs/contrib_cli.py` (a pack's own `halo <verb>`), `packs/contrib_slash.py` (its `/<name>`), `packs/contrib_doctor.py` (its doctor rows), `packs/contrib_settings.py` (its Settings rows), `packs/contrib_lines.py` (their rules for the manifest) and `ext/core.py` (the core modules the shipped packs that left the core drive). 3.2.0.0 R5, workflows and artifacts (docs/WORKFLOWS.md):
3.6.0.0 R5b (extension API 2.0): `packs/crew_v1.py` (a pack's crew: its `crew/` agents, workflows and maps, and a 1.x
pack's bios, lineups and plain workflows read as them, `<pack>--<name>`; the one line of what is not carried).
`packs/workflow_rules.py` and `packs/workflow_stages.py` (what a workflow file
may say, with the manifest; its shape is `schemas/workflow_yaml.py`, its JSON
twin `packs/schema/workflow.schema.json`), `packs/typed.py` (artifact and
event schemas, their check and view hint), `packs/events_log.py` (each pack's
kept events, the running check), `packs/event_triggers.py` (a bio's trigger on
`<pack>:<kind>`), `packs/memory_meta.py` (a memory entry's provenance, sharing
and retention), `studio/workflow_api.py` (a run's artifact and an artifact
panel's latest); the compile itself is `halo_harness/workflows/`:
`workflows/spec.py` (a pack's workflow, found by its reference), `workflows/inputs.py`
(the typed inputs and their check), `workflows/conditions.py` (a stage's `when`),
`workflows/compile.py` (a workflow and its inputs compiled to a Goal, its hand-offs
and a pinned plan), `workflows/bounds.py` (the compiled block in goal.json),
`workflows/pinned.py` (the lead's split of a workflow run, the stage set pinned),
`workflows/runtime.py` (a lane's stage each time its worker starts),
`workflows/gate.py` (the quality gate widened with typed outputs and evidence),
`workflows/outputs.py` (a run's outputs and its part of the report),
`workflows/cli.py` (it was `halo workflow`, gone in 3.6.0.0) and `workflows/goal.py` (a workflow run as a
goal of the supervisor, `halo goal add --workflow`). 3.2.0.0 R6, the Pack Manager
and the reference pack: `packs/sources.py` (where a bare id is looked for:
`packs.sources`, then the packs Halo ships under `templates/packs/`; `halo pack
sources`, `list --available`), `packs/manager.py` (what Studio's Packs section
shows: each pack's list row, inspect payload, health, compatibility lines and
workflows, the sources) and `studio/packs_manager_api.py` (its routes, each
running the function `halo pack` runs). 3.2.0.0 R7, compatibility and the
lifecycle hardened: `packs/update.py` (`halo pack update [--dry-run]`: the
migration notes first, the new version staged and swapped in by two renames,
the old kept as `<id>.previous`; 3.2.1.0 R4: the files that change one line
each, and `confirm`, the question `packs/cli.py` asks in a terminal unless
`--yes`), `packs/rollback.py` (`halo pack rollback`),
`packs/migrate.py` (a pack's `migrations` between two versions, the `settings`
renames applied and journaled), `packs/deprecations.py` (the doctor's rows for
an extension API name announced for removal and a grant an update asked for)
and `packs/interpreter.py` (`${halo_python}` and PYTHONPATH for a pack's hook
and MCP server; 3.2.1.0 R4: `${CLAUDE_PLUGIN_ROOT}` in any plugin hook's shell
`command`, filled for the quotes it sits in, forward slashes on Windows).

**The extension API** (`halo_harness/ext/`, API 1.2 since 3.3.13.0 R2, docs/EXTENSION_API.md):
`ext/names.py` (the name rules), `ext/yamlio.py` (`read_yaml`, `write_yaml`), `ext/subprocess_safe.py` (3.4.1.2),
`ext/schema.py` (`check_schema`), `ext/config.py` (`get_config`,
`set_config`), `ext/files.py` (`pack_dir`, `data_dir`, `write_private`),
`ext/events.py` (`publish_event`), `ext/grants.py` (`is_granted`),
`ext/memory.py` (`memory.write`, 3.2.0.0 R5), `ext/compat.py` (the version policy: `api_version`,
`compatible`, `deprecations`, 3.2.0.0 R7; `CHANGES`, what each minor added, 3.3.10.0 R1), `ext/mode.py`
(`set_mode`, `current_mode`, API 1.1; API 1.2's two in ARCHITECTURE-modules.md); the package's `__init__` is the contract.


**Isolation** (`halo_harness/isolation/`, Halo 3.1.8.0 R5, docs/ISOLATION.md):
`isolation/spec.py` (the `isolation` / `secrets` declarations, their
checks, what a lane runs with), `isolation/lane.py` (`prepare`: the opt-ins
applied where a worker starts), `isolation/container.py` (the `docker run`
argv, the image, the build), `isolation/seed.py` (the scoped state dir),
`isolation/scoped_user.py` (the `sudo -n -u` argv and the share step),
`isolation/secrets.py` (the broker reads, the strip names, `halo secrets`),
`isolation/capabilities.py` (the one table, which list wins, the narrowing),
`isolation/lines.py` (the report lines), `isolation/declared.py` (what your
lineups and bios declare), `isolation/doctor_rows.py` (the two doctor rows),
`isolation/cli.py` (`halo isolation`), `isolation/tools_view.py` (`/tools`);
`isolation/brokers/` holds one file per broker (`onepassword.py`, `env.py`)
and `isolation/Dockerfile` the worker image.

- The checks after setup (3.2.2.0 R2; `halo_harness/checks/` since 3.4.0.0 B): `checks/catalog.py` the five checks,
  `checks/run.py` what each runs, `checks/steward.py`, `checks/pack.py` (a pack's Setup check), `checks/provider.py`;
  `check_cli.py` (`halo check`), `tui/dialogs/summary_checks.py` + `check_rows.py` the Summary's rows;
  `studio/glossary_api.py` (`GET /api/glossary`, docs/GLOSSARY.md). The guided first run left for the first-run pack
  (`halo_harness/templates/packs/first-run/`: `first_run/` the engine, `cli/` `halo start` and `/start`, `server/` its
  routes and job, `studio/first-run.js` its panel); `left.py` holds the one line a verb that left the core says
- Setup's Ollama finders (3.3.0.0 R5): `studio/setup_discover_api.py` (`setup/ollama/find`, `scan`, `add`,
  `measure`: `providers/ollama_discover.py` and the calibration from the page) and
  `studio/setup_discover_jobs.py` (the scan and measure background jobs, their `setup` frames, the rows found)
- Studio's Setup section (3.3.0.0 R1): `studio/setup_api.py` (its routes: `GET setup/state`,
  `POST setup/config` for model / permission_mode / theme, `POST setup/team` {map} for the Map step and its preview)
  and `studio/setup_state.py` (what the state holds, read from the places the wizard reads);
  R2: `studio/setup_providers_api.py` (the Providers and Local models routes, each calling the
  wizard's writer) and `studio/setup_providers_state.py` (the provider cards' masked state, the
  Ollama hosts, the Hugging Face entries, the model folders, the runtime, the detection lines); 3.3.17.0 R2: `studio/setup_copilot_api.py` (the Copilot card's routes); 3.6.0.51: `studio/setup_chatgpt_api.py` (the ChatGPT plan card's routes).
  R3: `studio/setup_check_api.py` (the Check and Linux fixes routes), `studio/setup_check_job.py`
  (the Check job: `checks/catalog.py` run in order on a thread, `setup` frames), `studio/setup_check_state.py`
  (the checks, the last check, the
  Linux fixes, the fresh-home flag) and `providers/local_models_cached.py` (the local model rows
  from what is cached, never a probe: `build_local_view(cached=True)` for a page read).
  R4: `studio/setup_door.py` (the doors: `SetupTarget` = `setup`, `setup:first`, `setup:<block>` as an
  edit target, `?mode=setup&first=1` / `&block=team`; the no-browser rule; `open_setup` starting or
  reusing Studio; `cli_door`, the one line `halo init` and `halo setup` print before the
  terminal wizard runs as the fallback) and `ui/src/routes/setup/door.ts` (the page's side).
  3.3.3.0 R1: `studio/setup_done.py` (Done: `POST setup/done`, `setup-done.json`, `setup_done_at`), `init_wait.py`
  (`halo init` waits, then bare halo via `cli.launch_bare`), `ui/src/routes/setup/done.ts`; 3.3.15.0 R6:
  `studio/init_waiting.py` (`setup-wait.json`: an init waits) and `studio/halo_terminal.py` (Done opens a terminal).
- Studio's Settings section (3.3.3.0 R2): `settings_catalog.py` (every `~/.halo/config.json` key as one row:
  key, group, title, kind, default, choices, help, effect, secret; the rows in `settings_catalog_rows_{a,b,c}.py`;
  `cli_line`, `match` for a keyed row's entry), `studio/settings_api.py` (`GET settings/catalog`,
  `GET settings/values`, `POST settings/set`, `POST settings/unset`, 3.3.12.0 `GET settings/themes`, through
  `theme.set_config_value`, `theme` through `theme.persist_theme` since 3.3.12.0 R2), `studio/settings_values.py` (each row's masked value against its default, a keyed row's
  entries, a posted value coerced and checked), `studio/settings_door.py` (`settings:<group>` as an edit target,
  `?mode=settings&group=remote`, `?page=themes`), `settings_cli.py` (`halo settings`), `ui/src/routes/settings/` (the
  rail, a page per group, Themes) and, 3.3.12.0, `themes/` (the ten palettes, the registry) with `studio/theme_boot.py`.
- Studio's Local section (3.3.5.0 R1, docs/STUDIO-local.md): `ollama_steward/resources.py` (the sampler: one sample a
  second per host this machine serves while the tab or the steward job holds it on, the 5-minute STORE, the watch
  lease), `ollama_steward/resources_readers.py` (nvidia-smi, rocm-smi, a Mac's ioreg and sysctl, the compute processes),
  `ollama_steward/resources_system.py` (RAM and CPU per OS: /proc, GlobalMemoryStatusEx / GetSystemTimes, memory_pressure
  and ps), `ollama_steward/resources_share.py` (the recent file, a member's samples on its ledger push and the hub's
  side, the member that serves a host, the planner's `others_for`), `ollama_steward/ledger_tap.py` (every ledger line and
  server event published: a listener in Studio's process, else a POST to the Studio running for the home),
  `ollama_steward/ledger_bytes.py` (`bytes_in` / `bytes_out`), `providers/ollama_load.py` (Load / Unload: a generate with
  no prompt and a keep-alive), `peers/control_models.py` (`ollama_load` / `ollama_unload` from a hub, under
  `host.allow_control`), `peers/ollama_share_take.py` (the member's side of the push's answer, out of
  `peers/ollama_share.py`), `studio/local_api.py` (the `local/` routes), `studio/local_hosts_view.py` (every host as a
  card and its controls), `studio/local_models_view.py` (every model per host, its card, its meter, the intent scores),
  `studio/local_traffic.py` (the ledger as rows, the per-host minute buckets, the tap's `traffic` frames),
  `studio/local_warm.py` (3.3.5.0 R4: a model row's "warm" / "cold (~N s to load)" and "cache reused N %"),
  `studio/local_catalog.py` (one catalog per host keyed by `/api/tags`' signature), `studio/local_door.py`
  (`LocalTarget` = `local`, `local:<page>`, `?mode=local&page=hosts`), `local_tab_cli.py` (`halo local` opens it,
  `halo local hosts | models | resources` print) and `ui/src/routes/local/` (the page rail, the seven pages, the
  strips, the traffic view, the host cards, the model rows).
- Local -> Library (3.3.5.0 R2, docs/STUDIO-local.md "Library"): `models_library/` -- `ollama_library.py`
  (ollama.com/library and a model's tags page, parsed from HTML; `ShapeChanged` when the markup moves),
  `ollama_registry.py` (the registry's manifest and config blob), `hf_hub.py` (the hub's search, a repo's files, its
  config.json as a shape; the token for a gated repo), `snapshot.py` (`snapshot_ollama.json`, the shipped catalog),
  `cache.py` (`<state>/cache/models-library.json` and the one fetch through `providers/http.urlopen_tls`), `shapes.py`
  (a family's shape before it is installed), `row_builders.py` (LibraryRow from each listing), `rows.py`
  (`card_for_row`, `fit_for_row`), `browse.py` (the query) -- with `studio/models_library_api.py` (the `local/library`
  routes), `models_browse_cli.py` (`halo models browse`), `tools/library_snapshot.py` (takes the snapshot) and
  `ui/src/routes/local/Library*.tsx` + `libstore.ts`.
- Ollama, controlled (3.3.5.0 R3, docs/STUDIO-local.md "Jobs"): `providers/ollama_control.py` (pull streamed with a
  cancel, delete, show and its facts, copy, rename, `/api/ps`), `providers/ollama_guard.py` (under the test flag no
  catalog reader reads the made-up default host, and no control call leaves for anything but a loopback fake),
  `studio/local_pull_job.py` (one pull job per host and name, its `pull` frames, `current()`, the caches dropped after
  a success), `studio/local_control_api.py` (the `local/` pull / delete / show / copy / rename / twin / loaded / uses
  routes), `studio/local_uses.py` (`uses_of`: what names a model), `peers/control_models.py` (`ollama_pull`,
  `ollama_delete`, `ollama_copy`, `ollama_twin` from a hub) with `peers/control_pulls.py` (a member's jobs on its
  ledger push), `models_control_cli.py` (`halo models pull | rm | load | unload | copy | rename | twin | loaded`) and
  `ui/src/routes/local/` `jobs.ts`, `Pulls.tsx`, `LibraryPull.tsx`, `ctl.ts`, `ModelCards.tsx`, `LoadedNow.tsx`.
- Hugging Face local, controlled (3.3.5.0 R5, docs/STUDIO-local.md "Hugging Face"): `providers/hf_download.py` (a repo or
  a file into a model folder through the hub cache's layout: the licence line first, `Range` resume from a `.part`,
  the sha256 / git blob id check, the token for a gated repo), `providers/local_server.py` + `local_server_cmd.py` (a
  managed `llama-server` / `mlx_lm.server`: the fit planner's flags and their sources, the log, `/health` until ready,
  the registry row, stop, tail, status, the exit sweep), `studio/local_download_job.py` (the pull jobs' store with kind
  `download`), `studio/local_hf_view.py` (the folders and what is on disk, with the card, the fit and who serves it),
  `studio/local_hf_api.py` + `studio/local_server_api.py` (the `local/hf/*`, `local/download*`, `local/server*` routes),
  `local_hf_cli.py` + `local_hf_serve_cli.py` (`halo local download | ls | rm | serve | stop | servers | log`) and
  `ui/src/routes/local/` `HfPage.tsx`, `HfRow.tsx`, `HfCards.tsx`, `hfstore.ts`.
- The battery (3.3.6.0 R1, docs/MODELS-cards.md "The profile"): `providers/battery_probes.py` (the six probes and how
  each answer is read), `providers/capability_battery.py` (`run`: the requests, the fit, the profile kept in
  `providers/ollama_capability.py`'s cache by digest + Ollama version + probe set), `providers/battery_profile.py` (the
  derived labels), `providers/placement.py` + `placement_apply.py` (the rules, the gates, the reserve, the pivot
  schedule), `providers/model_card_blocks.py` (the card's four blocks), `providers/ollama_twin_verify.py` (a fitted twin
  verified), `agent/local_failure.py` + `ollama_steward/failure_lines.py` (the failure lines),
  `ollama_steward/probe_new.py` (the steward's job probes a new model), `studio/local_probe_job.py` +
  `studio/local_probe_api.py` (the probe jobs and routes), `studio/local_twin_verify.py` (raw tag vs twin, the verify
  thread), `peers/control_probes.py` (a member's profiles on its ledger push), `models_probe_cli.py`
  (`halo models probe`), `doctor_local_roles.py` and `ui/src/routes/local/` `probes.ts`, `ProbeBits.tsx`,
  `ui/src/routes/shared/ModelCardBlocks.tsx`.
- The search (3.3.6.0 R2, docs/STUDIO-local.md "The search", docs/MODELS-cards.md "the three truths"):
  `models_library/truths.py` + `truth_rules.py` (declared / expected / verified per capability and fit fact),
  `search.py` (the gates, the ranking, the verdicts), `search_filters.py` (fit, supply, licence, platform, the
  architectures per Ollama version), `search_cost.py` (the cost preview), `search_query.py` (the search as browse.py
  runs it, the resource strip), `presets.py` + `presets_save.py` (the nine presets, the sentence parser, Save as role
  template, the role offer), `role_gaps.py` (a lineup's gaps), `ollama_steward/fingerprints.py` (the crash
  fingerprints, `halo ollama crashes`), `studio/local_verify_job.py` (Download and verify: the pull, the battery, the
  offer), `studio/local_search_api.py` (the presets, template, verify, assign and crashes routes),
  `doctor_local_ids.py` (dead role ids, Ollama version drift) and `ui/src/routes/local/` `SearchBar.tsx`,
  `SearchFilters.tsx`, `LibraryRowBits.tsx`, `VerifyList.tsx`, `verify.ts`.
- Logs and diagnostics (3.3.6.0 R3, docs/MODELS-ollama-logs.md, docs/STUDIO-local.md "Logs"):
  `ollama_steward/server_log_remote.py` (another machine's log over its `ssh:` entry: the read command, base64 bytes,
  the per-host state, rotation, the journal, Windows), `ollama_steward/log_tail.py` (the bounded tail of any host,
  `halo ollama log`'s reader, the steward job's remote reads), `ollama_steward/log_status.py` (live, stale, quiet,
  unreadable, on that machine, missing; the ladder; the line groups), `ollama_steward/fingerprint_facts.py` (the load
  block: `load-result` events, the load a crash died in, `crashes --why`), `ollama_steward/rules_crash.py` (a crash
  that repeats proposes the fix), `ollama_steward/cli_logs.py` (`halo ollama log`, `events`, `crashes`),
  `agent/ollama_log_recovery.py` (the log read after each call drives the recovery, the preflight's evidence),
  `providers/fit_evidence.py` (the fit badge's evidence), `peers/control_probes.py` `read_events` / `take_events` (a
  member's server events on its ledger push), `studio/local_logs_api.py` (the Logs routes) and `ui/src/routes/local/`
  `LogsPage.tsx`, `LogTail.tsx`, `LogModelRows.tsx`, `logstore.ts`, `ui/src/routes/shared/FitEvidence.tsx`.
- Measured cards and the dialect record (3.3.6.0 R4, docs/MODELS-cards.md "Measured", "The dialect record", "The KV
  dial"; docs/MODELS-ollama-logs.md "The degradation ladder", "The model shelf"): `providers/battery_multitool.py` (the
  battery's multi-tool probe: tool-call accuracy), `providers/measured.py` (the measured facts, each with its source,
  date and n), `providers/model_card_measured.py` (the card's Measured, dialect and KV-dial blocks),
  `providers/dialect.py` (the record, your edits), `providers/dialect_refine.py` (the ledger's rules per the apply
  modes), `providers/dialect_apply.py` (the record applied: the body, fences, the repair loop's bound, the loop guard,
  the tool budget), `providers/kv_dial.py` (the windows per KV type, the crash note), `models_library/shelf.py` (last
  use, Retire, the shelf, Re-pull), `agent/postmortem.py` (Why this answer?), `agent/degrade.py` (the degradation
  ladder), `models_card_facts_cli.py` (`halo models measured | dialect`), `models_shelf_cli.py` (`halo models retire |
  shelf`), `studio/local_card_api.py` (the measured and dialect routes), `studio/local_shelf_api.py` (the shelf
  routes), `studio/postmortem_api.py` (`GET sessions/<sid>/postmortem`) and `ui/src/routes/shared/DialectBlock.tsx`,
  `ui/src/routes/local/ShelfBits.tsx`, `ui/src/routes/session/Why.tsx`, `ui/src/styles/model-measured.css`.
- The bench, the tuning report and the changes' scopes (3.3.6.0 R5, docs/MODELS-cards.md "The speed card: the bench";
  docs/MODELS-ollama-steward.md "Scopes"): `providers/local_bench.py` (the bench over the gym's send path, the windows,
  the cost line), `providers/local_bench_runs.py` (the speed card's store, the stale rule, where it shows, the busy
  wait), `ollama_steward/tune_report.py` (the warm set, the windows per model, the findings),
  `ollama_steward/tune_options.py` (the options: fit.plan's, the bench's, the server's), `ollama_steward/tune_lines.py` (the per-OS
  server lines and their reverts, Apply), `ollama_steward/changes.py` (every change's row and scope, revert, the
  session end and the exit path), `local_bench_cli.py` (`halo local bench | tune | changes | revert`),
  `studio/local_bench_api.py` (the bench routes), `studio/local_bench_job.py` (the bench jobs, `bench` frames),
  `studio/local_tune_api.py` (the tuning report and the changes' routes), `studio/local_sweep_api.py` (the sweep's and the tuner job's routes, 3.6.0.25),
  `ollama_steward/tuner.py` (the tuner job: its fixed tools, the scrub, its rounds), `ollama_steward/tuner_notes.py` (the tuner's texts, the allow-list) and `ui/src/routes/local/` `BenchPage.tsx`,
  `BenchTable.tsx`, `TuneReport.tsx`, `ChangesList.tsx`, `BenchBits.tsx`, `benchstore.ts`, `ui/src/routes/shared/`
  `ScopePick.tsx`, `KvApply.tsx`, `ui/src/routes/settings/LocalBlock.tsx`, `ui/src/styles/local-bench.css`.
- Eyes: the screenshot tool and which models can see (3.3.6.0 R6, docs/MODELS-vision.md; docs/COMMANDS-main-io.md
  "The eyes offer"; docs/STUDIO-session.md "The steer's image and the Screenshot button"): `providers/vision_fact.py`
  (one vision fact with its truth, read by the card, the search, placement, the measured card and the chip),
  `providers/battery_probes.py` `vision_turn` (the battery's one-image probe), `tools/screenshot.py` (the Screenshot
  tool, `/screenshot`'s capture), `tools/screenshot_capture.py` (the per-OS capture behind the runner seam),
  `agent/eyes_offer.py` (the fact for the session's model, the visual lane, the describer, the three choices, the
  card), `agent/eyes_turn.py` (what the choice does to the turn; the Screenshot tool's lines), `tui/widgets/eyes_card.py`
  (the TUI's menu), `studio/session_eyes_api.py` (the steer's image, the screenshot command, `GET sessions/<sid>/eyes`, and
  3.6.0.6 W's one read-only `GET sessions/<sid>/attachments/<name>`: a picture of the session's own attachments folder)
  and `ui/src/routes/shared/EyeChip.tsx`, `ui/src/routes/session/` `steerImage.ts`, `LiveImage.tsx`.
- The steward sees every local server (3.3.8.0 R2, docs/MODELS-steward-servers.md, docs/COMMANDS-local-servers.md):
  `ollama_steward/servers_hf.py` (the roster: manual entries, Halo's registry rows, the probe's cache; a ledger url's
  server name), `ollama_steward/server_log_hf.py` (each server's log source, the new lines, the events, the job's tick),
  `ollama_steward/server_rules_hf.py` + `ollama_steward/server_context_hf.py` (what llama-server, LM Studio and
  mlx_lm.server print, by kind; what each never prints), `ollama_steward/log_status_hf.py` (the status line),
  `ollama_steward/rules_servers.py` (the findings keyed `<server>|<model>`), `ollama_steward/tune_lines_hf.py` (the
  stated lines per runtime), `ollama_steward/fingerprint_hf.py` (the build a crash ran on),
  `ollama_steward/host_reads_hf.py` and `ollama_steward/hardware_servers.py` (a machine's servers through its halo host
  and on its card), `providers/hf_profile.py` (the call reads the server's profile), `agent/server_log_recovery.py` (the
  post-call read), `host/session_push.py` (a terminal session's calls reach its host), `doctor_local_servers.py`,
  `local_log_cli.py` (`halo local log | events`), `studio/local_logs_servers.py` (Local -> Logs for a server) and
  `ui/src/routes/local/StewardFindings.tsx`.
