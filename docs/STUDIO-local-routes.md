# Studio: the Local section's routes

Read this when you call Studio's Local routes yourself or want the live frames the Local section listens to.

Part of [Halo Studio](STUDIO.md), which lists every part. The pages they serve are in
[STUDIO-local.md](STUDIO-local.md).

## The pages index

Local's pages past the nine [STUDIO-local.md](STUDIO-local.md) lists (that page sits at its 400-line cap):

| Page | What it holds | Filled in |
|---|---|---|
| Voice | the speech servers and the catalog, Talk with this browser's microphone, the session's voice loop, the last turns' latency cards ([STUDIO-local-voice.md](STUDIO-local-voice.md)) | 3.3.9.0 R3 |

## The routes

Studio's API under `/api/local/` (`halo_harness/studio/local_api.py`), the same loopback / origin / token guard as the
rest of `/api/`; never a model call:

| Route | What it answers |
|---|---|
| `GET local/hosts` | every host as a card (`studio/local_hosts_view.py`) |
| `POST local/host/<name>/load {model, num_ctx?, keep_alive?}` | a load from here or through the host door; 409 with the reason when neither can |
| `POST local/host/<name>/unload {model}` | the same with `keep_alive: 0` |
| `POST local/host/add {url, name}` | the entry written through Setup's Ollama writer |
| `GET local/resources?host=` | the last five minutes of samples and the sampler's state |
| `POST local/resources/watch {on}` | the page's lease on the sampler |
| `GET local/traffic?host=&since=15m` | the ledger's rows, the server events, the per-host minute buckets |
| `POST local/traffic {lines, events}` | another process's ledger tap: `traffic` frames on the live feed |
| `GET local/models?host=` | every model per host with its card, its meter and its intent scores |
| `GET local/library?source=ollama\|hf\|all&q=&host=&window=&fits=1&intent=&family=&quant=&cap=&max_gb=&license=&page=` | the library's rows with their card, fit badge and intent scores, the total, and where each source came from (`studio/models_library_api.py`) |
| `GET local/library/<source>/<id>?host=&window=` | one Ollama model's tags or one hub repo's files, each with its badge |
| `POST local/library/refresh` | the library's cache dropped: the next read is live |
| `GET local/library?...&preset=&for_role=&ask=&need=tools=declared,coder&exclude_crashed=1&edited=1&<fit and supply filters>` | 3.3.6.0 R2: the search (`studio/local_search_api.spec_of`): the rows ranked with their facts, cost and verdicts, and `search`, `presets`, `strip` |
| `GET local/library/presets` | the nine presets, each bundle expanded |
| `POST local/library/template {preset, model?, bundle?}` | Save as role template: the agent `local-<preset>` (agent/1, `~/.halo/crew/agents/`) on the model; refused in one line with no model (3.6.0.0 R5c) |
| `POST local/library/verify {host, name, role?}`, `GET local/library/verifies` | Download and verify (`studio/local_verify_job.py`); its jobs |
| `POST local/library/assign {role, ref}` | the role offer accepted: `roles.<role>` = the model, nothing else (3.6.0.0 R5c) |
| `GET local/crashes?host=` | the crash fingerprints (`ollama_steward/fingerprints.py`) |
| `GET local/host/<name>/log?n=200&kind=all\|fit\|headroom\|truncation\|failure` | 3.3.6.0 R3: the bounded tail, each line's group and time, its source, `cli` and `tail_cli` |
| `GET local/host/<name>/log/status`, `GET local/host/<name>/log/models` | the log status (`ollama_steward/log_status.py`); per model the last load, this session's cuts, the errors, the crash |
| `GET local/logs/servers` | 3.3.8.0 R2: the local servers the Logs page lists beside the hosts (`{name, runtime, source, url}`); the three log routes above answer a server's name too (`studio/local_logs_servers.py`: its runtime, the window per slot, what its log never says) |
| `POST local/host/<name>/pull {name}` | a pull job (a second ask joins it); its view and `cli` |
| `POST local/pull/<id>/cancel` | stop it (Ollama keeps the layers it has) |
| `GET local/pulls` | every pull running and the last ended ones |
| `POST local/host/<name>/delete {name, force?}` | 422 with the uses card when something uses it (`force`: delete anyway); 409 while a live session is on it |
| `GET local/host/<name>/uses?model=` | the uses card alone (`studio/local_uses.py`) |
| `GET local/host/<name>/show?model=` | `/api/show`'s facts |
| `POST local/host/<name>/copy {src, dst}`, `.../rename {src, dst}` | a copy; a copy then the delete of the old name |
| `POST local/host/<name>/twin {name, window?, dry?}` | the tuned twin (`dry`: the plan, its name and cost); recorded in the tune store |
| `GET local/host/<name>/loaded` | `/api/ps` (another machine's host: its newest resources sample) |
| `POST local/host/<name>/probe {model, force?}` | 3.3.6.0: a probe job (the battery; a second ask joins it), its view, `cost` and `cli` |
| `GET local/probes`, `GET local/profiles?host=` | the probe jobs running and the last ended ones; every kept profile (that host's only with `?host=`), without the raw evidence |
| `GET local/hf/dirs?host=&window=` | each model folder and what is on disk in it, with the card, the fit and who serves it (`studio/local_hf_view.py`) |
| `POST local/hf/dirs {path}`, `POST local/hf/forget {path}` | a folder added to or taken off `huggingface.model_dirs` |
| `POST local/hf/download {repo, file?, dir?, accept}` | 422 with the licence line (`needs_accept`) until `accept`; a gated repo without `HF_TOKEN` 422 `needs_token`; then a download job |
| `POST local/download/<id>/cancel`, `GET local/downloads` | stop one (the part file stays); the download jobs |
| `GET local/hf/uses?path=`, `POST local/hf/delete {path, force?}` | the uses card; the delete (409 while a server Halo started serves it, 422 with the card unless `force`) |
| `POST local/hf/serve {path, runtime?, window?, port?, keep?, dry?}` | `dry`: the flags and their sources; else the server started (`studio/local_server_api.py`) |
| `GET local/servers`, `POST local/server/<id>/stop`, `GET local/server/<id>/log?n=`, `GET local/server/<id>/status` | the servers Halo started; stop one; its log's tail; `/health` and `/slots` |

Every R3 answer carries `cli`, the `halo models` line that does the same (`studio/local_control_api.py`). A host
another machine serves answers 409 with the reason and the way (`halo host serve` there, `halo host join` here).

Live frames: `resources` (one sample), `traffic` (`{rows}`), `pull` (a job's view: host, name, status, digest,
total, completed, percent, speed, eta, done, error) and `download` (the same view with kind, repo, file, dir and path), `probe` (3.3.6.0: a probe job's view: host,
model, step, of, probe, say, done, ok, error, cost), `twin-verify` (a new twin's verify line) and `verify` (3.3.6.0 R2:
Download and verify's stage: pull, probe, offer, done), beside the steward's own `steward` frames. From a terminal,
`halo local hosts`, `halo local models [--host H]` and `halo local resources` print what the first three pages show, and
`halo models browse` what the Library shows, `halo local ls` what the Hugging Face page shows
([COMMANDS-local.md](COMMANDS-local.md)).

## The measured card, the dialect record and the shelf (3.3.6.0 R4)

| Route | What it answers |
|---|---|
| `GET local/host/<name>/measured?model=` | the measured facts (`providers/measured.py`) and their lines, `cli` |
| `GET local/host/<name>/dialect?model=` | the dialect record, each field's value and `from`, `cli` (`studio/local_card_api.py`) |
| `POST local/host/<name>/dialect {model, set?: {field: value}, reset?: FIELD \| ""}` | your edit (marked `user`) or a reset; 422 with the problem when a value does not fit its field |
| `GET local/host/<name>/shelf` | per installed model: last used, size, picked by a role, never used, the hint (`studio/local_shelf_api.py`) |
| `POST local/host/<name>/retire {name, why?, force?}` | the delete's uses card first (409 while a live session is on it, 422 with the card unless `force`), then the delete and a shelf line; another machine's host 409 |
| `GET local/shelf?host=`, `POST local/shelf/repull {host, model}` | the retired models; the pull job that brings one back (a fitted twin: 409 with its recipe) |


## The bench, the tuning report and the changes (3.3.6.0 R5)

| Route | What it answers |
|---|---|
| `GET local/host/<name>/bench?model=&quick=` | that host's bench jobs, the cost line and `cli` (`halo local bench`) (`studio/local_bench_api.py`); 3.3.8.1: on a host another machine serves with no halo host taking it, the cost line ends with the link's label and the answer carries `via` ("over the LAN from mac") and `offer` (`halo host serve` there, `halo host join <addr>` here) |
| `POST local/host/<name>/bench {model, quick?}` | a bench job (`studio/local_bench_job.py`); 409 with one line while the host answered a call in the last minute, a session uses it or another bench runs there; 422 with no model. A host a paired halo host serves (with `control`): the host runs it. 3.3.8.1: any other host this machine does not serve: it runs over the LAN from here, the card labelled with the link ([MODELS-cards.md](MODELS-cards.md#a-card-measured-over-the-lan-3381)), `via` and `offer` as above; the Benchmarks row shows the `over the LAN from mac` chip |
| `GET local/benches?host=` | per host every installed model and its speed card (its lines, the stale mark), and the jobs |
| `GET local/host/<name>/sweep?model=` | 3.6.0.25: "Find the best window" (`studio/local_sweep_api.py`): the kept sweep under this digest and server (each window: on the card / spilled / on the card, but slow; free MiB or unknown; prompt and reply tok/s), the pick and its one-line reason, the running job, `offer` (the line said before a start: loads, about how long, that it unloads what is loaded and puts it back, what it writes) and `cli` (`halo local bench --sweep`) |
| `POST local/host/<name>/sweep {model, loads?, again?}` | a sweep job (`studio/local_bench_job.py`, kind `sweep`); 409 with one line while the host answered a call in the last minute, a session uses it or a bench or sweep runs there |
| `POST local/host/<name>/sweep/stop {model}` | the sweep's Stop: it ends after the running load; what was measured is kept and a second start goes on from there |
| `POST local/host/<name>/sweep/use {model}` | "Use in Halo": the pick as the profile's window through Changes (revertable); nothing is written to the Ollama store |
| `GET local/host/<name>/tune` | the tuning report (`ollama_steward/tune_report.py`) with `cli` (`studio/local_tune_api.py`) |
| `POST local/host/<name>/tune/apply {id, scope?, session_id?}` | a Halo-side option landed with its scope (keep unless named; `session` ends with the named or the newest live session); a server-side option 409 with its line |
| `POST local/changes/apply {key, field, to, scope?, why?}` | one profile change of yours (the KV dial's Apply); 422 when it is not a profile change |
| `GET local/changes?host=&all=`, `POST local/changes/revert {id \| "all", scope?, host?}`, `POST local/changes/scope {id, scope}` | the changes with their lines; put one or all back (the lines say what); a new scope |

Live frames: `bench` (a job's view: host, model, quick, line, lines, done, ok, error, card, cost).

## The guards, the refresh and the adviser (3.3.7.0 R4)

| Route | What it answers |
|---|---|
| `GET local/idle?host=` | per Ollama host: idle or busy (the line), the foreign models and their line, the refresh's plan and last run; through the halo host that serves it (`GET idle`, `GET refresh`), else this machine's reads (`studio/local_guard_api.py`) |
| `GET local/refresh` | this machine's off-hours refresh: the plan line, the last run, the last roster review, the settings |
| `GET local/advise?host=&lineup=` | the roster adviser's suggestions (kind, says, unlocks / frees, cost, value per GB, one action) and whether it was due (`studio/local_advise_api.py`) |
| `POST roles/<role>/point {to}` | `roles.<role>` -> `to`, nothing else (`studio/roles_point_api.py`); 422 with no target |
