# Studio: the Local section

Read this when you watch the machines that serve your local models and what they serve: the live resources and traffic, every host with its controls, every model with its fit, the library of models you could install, and the Hugging Face models on disk with the local servers Halo starts for them.

Part of [Halo Studio](STUDIO.md), which lists every part.

## Local: the machines and the models (3.3.5.0)

**Local** is Studio's third section, on `Alt+3` (3.3.16.0 R2: a machine's models, as Agents -> Map is its agents;
the pack's own sections follow the six core ones on `Alt+7` to `Alt+0`). It holds everything Halo knows about local models in one tab, paged like Settings: a
page rail on the left, one page on the right, a head on each page that says what it holds, which of Local's four ideas
it carries, and its help behind **How this page works**. Nothing opens on its own; the page last open in this browser
comes back (`halo.studio.local.page`). The ten pages, in the rail's order (Voice's row is in [STUDIO-local-routes.md](STUDIO-local-routes.md#the-pages-index)):

| Page | What it holds | Filled in |
|---|---|---|
| Resources | a live strip per host (GPU, VRAM and what holds it, RAM, CPU, temperature) and the traffic view | 3.3.5.0 R1 |
| Hosts | every server Halo knows as a card, with Load, Unload, keep-alive, Make it fit and Add to hosts | 3.3.5.0 R1 |
| Models | every installed model per host with its card, its fit meter, its roles and the intent filter | 3.3.5.0 R1 |
| Library | Ollama's library and the Hugging Face Hub to browse, each row with a fit badge | 3.3.5.0 R2 |
| Hugging Face | the model folders and what is on disk in them; downloads, local servers started and stopped, deletes | 3.3.5.0 R5 |
| Logs | each host's server log: its status, the last load per model, the cut prompts, errors and crashes, the newest lines | 3.3.6.0 R3 |
| Benchmarks | the speed cards per host (the bench), the tuning report, the changes with their scopes and Revert | 3.3.6.0 R5 |
| Steward | the job's status and note, the chat with the steward, its model and candidates, the refresh ([STUDIO-local-steward.md](STUDIO-local-steward.md)) | 3.3.7.0 R5 |
| Pool | the pool's members (free VRAM, link, RTT, the split), Warm and Stop with the preflight, what it can run, Scan; the Library's Pool preset ([STUDIO-local-pool.md](STUDIO-local-pool.md)) | 3.3.8.0 R1, R3 |

The doors: `halo local` opens Studio on Local's Hugging Face page (3.3.5.0 R5; a Studio already running for this home
takes it in its open page), a page word opens that page (`halo local library`), `halo local hosts` on the Hosts page (`?mode=local&page=hosts`), `halo studio --edit local:models` the same from the
studio command, `halo studio --mode local`, `/studio local` in the TUI, and the palette's **Local: <page>** rows. Hosts'
**steward block** and Steward's **Run now**, note and changes ([MODELS-ollama-steward.md](MODELS-ollama-steward.md)); the `ollama_steward` attention row's `O` opens Hosts on its host.

![Local -> Resources: a live strip per host, the traffic view under it](media/studio-local.png)

## Resources

**The strips.** One per host this machine serves (the `ollama.hosts` entries whose address is this machine; "this
machine" when none is), sampled **once a second** while the page is open, and while the Ollama steward's job runs (it
starts with Studio). The page holds the sampler on with a 45-second lease it renews every 15 seconds
(`POST local/resources/watch {on}`), so a closed tab lets it stop. Each strip shows:

- **VRAM** used of total as a bar, and **what holds most of it**: the model `/api/ps` has loaded (read every five
  seconds), or the process `nvidia-smi --query-compute-apps` names when the driver gives per-process bytes. Under
  Windows' WDDM driver every process reads `[N/A]`, so the holder there is always a model from `/api/ps`.
- **GPU use** as a number and a line of the last minute.
- **RAM** used of total, **CPU** (the whole machine, between two reads) and the **temperature** when the tool reports one.
- **not Ollama**: the bytes on the card that Ollama's own models do not account for (another program, the desktop).

Every number's title says where it came from, or why there is none. The readers, per OS:

| Figure | Linux | Windows | macOS |
|---|---|---|---|
| GPU use, VRAM, temperature | `nvidia-smi --query-gpu=utilization.gpu,memory.used,memory.total,temperature.gpu`, else `rocm-smi --json` | the same | `ioreg -r -d 1 -w 0 -c IOAccelerator` (the GPU's memory in use; its utilization when the registry gives it) over `sysctl -n hw.memsize` (unified memory) |
| GPU use when not reported | -- | -- | `powermetrics` when it runs without sudo, else **n/a** |
| Who holds the card | `nvidia-smi --query-compute-apps`, else `/api/ps` | `/api/ps` (WDDM gives no bytes per process) | `/api/ps` |
| RAM | `/proc/meminfo` (MemTotal minus MemAvailable) | `GlobalMemoryStatusEx` | `memory_pressure`'s free share of `hw.memsize` |
| CPU | `/proc/stat` | `GetSystemTimes` | `ps -A -o %cpu` over the core count |
| Temperature | nvidia-smi, rocm-smi | nvidia-smi | not read (it needs sudo) |

Nothing here needs sudo, and the readers are the standard library and those tools only. A host another machine serves
has a strip here when that machine runs `halo host serve`, is paired with this one and its own sampler runs: its newest
samples ride its ledger push (`ollama.share`), and this machine keeps the last five minutes per host, under its own name
for the host when one of its `ollama.hosts` entries points at that machine's address. The strip then says **via
<machine>**.

The fit planner reads the newest sample too: when a sample is newer than a host's hardware card, its **not Ollama**
bytes are what the planner counts as held by other programs, so a ComfyUI that starts now shrinks the budget at once.

**The traffic view.** Under the strips, the Live display's cousin: every call to a local server as it happens, newest at
the foot. One row per call (the ledger's line, [MODELS-ollama-steward.md](MODELS-ollama-steward.md)): the time, the host,
the model, the machine that called (the ledger's `from`), the kind (turn, compaction, small, repair, calibrate), the
prompt tokens in and the reply tokens out, the window sent (its source as the title), trimmed / cut / the status, the
reply's tok/s, the request and reply bytes, and the `fitted` and `from <model>` marks of a switch. The steward's server
events (loaded, unloaded, reloaded, spilled, trimmed) sit between them as muted rows. Above the list a sparkline per
host counts the calls per minute of the last 15 minutes, a trim or a cut marked on its minute, with the bytes in and out
of the newest minute. Filters narrow it by host, model, machine and kind; **Follow** keeps the newest row in view, and
scrolling up pauses it (a pill counts what came since).

A row arrives the moment its call ends: the ledger writer publishes each line (`ollama_steward/ledger_tap.py`). In
Studio's own process (and the lines a paired host forwards) that is a `traffic` frame at once; a session in
another process posts the line to the Studio running for its home (`POST /api/local/traffic`). A page that opens later
reads the last 15 minutes (`GET local/traffic?since=15m`); a row is never shown twice (its id is the line's own text
hashed).

## Hosts

Every host Halo knows, as a card, grouped: the configured `ollama.hosts` entries, the Hugging Face local servers
(`huggingface.local_servers`), the hosts paired machines serve (their samples reached this one), and the servers Setup's
Find or Scan found that are not added yet. A card shows the URL, the kind (Ollama, an OpenAI-dialect gateway, a local
server), the server's version, who serves it, what is loaded now (each model's VRAM share and when it unloads), the
hardware card's lines, the steward profiles for it, **who calls it** (the ledger's `from` over the last 24 hours), and the
steward's newest open finding.

The controls its kind allows:

- **Load** warms an installed model the way Ollama documents it, a `POST /api/generate` with no prompt, at the steward
  profile's window (else the host's `max_ctx`, else the server's default) and kept for the **keep-alive** you pick (the
  profile's by default). Nothing is generated.
- **Unload** sends `keep_alive: 0`.
- **Make it fit** (idea 4): when the models the halos ask for do not fit the card together, the fit planner's chosen
  option (a window per model, one model at a time, another host) is applied as steward profiles through the steward's
  own guards (`ollama/steward/apply`), **Undo** beside it takes them back; a server-side option is a line to copy.
- **Add to hosts** on a found server writes the `ollama.hosts` entry through Setup's own Ollama writer.

**The steward block** (3.3.16.0 R2), under the cards: a host picker (every Ollama host and
HF local server the steward reads), the host's models table (the last hour's calls, trims, cuts, errors, the p95 prompt
against the window, the profile and who set it, the VRAM share), its traffic timeline and its fit plan (Apply, Copy).

A host this machine serves is controlled from here. A host another machine serves with a halo host on it is controlled
through its host door (`halo host serve` there, `halo host join` here, a control grant). 3.6.0.0 R8: an `ollama.hosts`
entry with only Ollama on that machine is controlled from here through Ollama's own API (`halo local warm | unload |
measure --host NAME` are the same calls; each button's title is its line). A host whose last read got no Ollama answer
(nothing listening, or a page that is not Ollama's) has Load, Unload and Measure off until **Refresh** reads one. When
a control cannot run, the buttons are off and the card says why and the way. Nothing here writes a server's settings.

3.3.7.0 R1: a machine a paired `halo host` serves ([HOST.md](HOST.md)) is grouped first, under **SERVED BY HALO
HOST**, and its card says **served by halo host at <addr> -- running since ..., last seen ..., N requests in its
audit** (or why it did not answer). Its hardware lines, its `log:` line ("via host"), its profiles and the Logs page
read through that host. 3.3.7.0 R2: the card's **grants there** line says what this peer holds on that host and
whether its owner is asked first (`host.allow_control: ask`); with `control`, Load, Unload, Probe and Bench go
through the host ("through halo host at <addr>", no member session), the battery and the bench run there and their
frames come here, and a server-setting picker asks the host for the stated line (the KV type, flash attention, a
restart: the exact line for its OS, applied false). Without it, **Request control** writes a pending row the owner
answers; on the host machine those rows sit at the top of Hosts, **ASKED OF THIS HOST**, with Allow and Deny.
3.3.7.0 R3: each card has the active lineup's **warm-set** line ("warm on pc: qwen3-coder:30b (main, coder) -- 19.3
of 21.5 GB; ..."), and under the cards **Place** asks where each lane should run and **Apply** writes `host_for`
([MODELS-ollama-steward-sched.md](MODELS-ollama-steward-sched.md)). 3.3.7.0 R4: the **foreign** line (a model in
`/api/ps` no halo explains), the idle line and the off-hours **refresh** plan and last run ([MODELS-ollama-steward-guards.md](MODELS-ollama-steward-guards.md)).

## Models

Every model each host has installed (Ollama's `/api/tags` with `/api/show`; a local server's `/v1/models`), one row each:
the card's chips (think, tools, vision, the purpose, the window: [MODELS-cards.md](MODELS-cards.md)), the **fit meter** on
that host's card (idea 1), its size, whether it is loaded, the steward profile's window and reserve, the roles it can
hold (a role it cannot hold says why as its title) and, unfolded on click, **how Halo calls it**. **Use as default** saves
it as the model a session starts on (Setup's save, `setup/config`); **Make it the coder lane** appears on a model that
cannot orchestrate here but can code, and writes the `local-coder` lineup with the best local orchestrator as main
(`models/lane`, the same offer `/model` makes).

**Intents, not model names** (idea 3): the filter on top ranks the rows for what you want a model for -- **code** (coding
models first, then instruct models that call tools), **chat** (instruct, then reasoning, then coders), **read long
documents** (the largest window this card runs), **look at images** (models that see) and **embed** (embedding models
only) -- each band ordered by the fit meter, a model that is not for the intent left out, and one line under the filter
saying why this order.

**The actions** (3.3.5.0 R3): each installed Ollama model's `...` menu (`local-model-acts`), every item titled with
the `halo models` line that does the same:

- **Show**: `/api/show`'s facts -- family, parameters, quantization, format, the parent model, the trained context,
  the capabilities, the Modelfile's `PARAMETER` lines, the licence's first line and the template's length (its start
  as the title) -- beside the model card.
- **Load now** / **Unload**: R1's warm generate at the profile's window, and `keep_alive: 0`.
- **Make a tuned twin**: pick the window; the card names the twin (`qwen3.5:9b` -> `qwen3.5-halo:9b`), its plan line
  and what it costs (a second name on disk: a manifest of a few KB pointing at the original's layers, no new blobs, no
  download), then **Make it** creates it through `/api/create` and records it in the tune store
  ([MODELS-ollama-tuning.md](MODELS-ollama-tuning.md)).
- **Copy** / **Rename**: a new name for the same layers (`/api/copy`); a rename is a copy, then the old name deleted.
- **Delete**: first the **uses card** -- what names the model: your lineups (the role it holds in each), the `roles`
  table, the default `model`, `compactionModel`, the steward profiles (`ollama.profiles`) and the live sessions on it,
  in one line ("qwen3-coder:30b is the coder in `local-coder` and the model of 2 profiles; 1 live session is on it").
  Nothing uses it: **Delete**. Something does: **Delete anyway**, which always works while no session is on the model;
  a live session keeps the button disabled with the reason until it ends or moves to another model.

**The battery** (3.3.6.0): an Ollama row's **Probe** (`local-model-probe`; its title is the cost line -- "about 8
requests to <model> on <host>, 1-3 minutes, no cost; it loads the model" -- and `halo models probe <model> --host
<host>`) runs the capability battery as a job on the server; a progress strip under the row says the cost line and each
probe as it runs (`probe` frames), then the result. The row then shows **where it sits** (the placement chip: `full
agent`, `coder`, `reasoner`, `bulk worker · non-agentic`, `compactor`, with `pivot-only` / `not interactive`), "probed
<date> · re-probe", the fit meter's word with the measured speed ("fits, ~187 tok/s at 32k"), and in its unfolded card
the four blocks -- use it for, don't use it for, where it sits, limits -- each value marked verified or expected
([MODELS-cards.md](MODELS-cards.md#the-profile-what-the-battery-measured-3360)). Before a probe the chip is dashed and
every value says "(expected)". A fitted twin's row carries its verify line ("twin of qwen3.5:9b · verified"); its
original's row says **raw tag** and, once the twin is verified, offers "delete the raw tag, keep the twin" (the Delete
card). The Library warns under a row whose weights alone exceed the card ("23 GB on a 23 GB card: it will always spill").

On top of the page, **Loaded now** (`local-loaded-row`): every model a host holds in memory (`/api/ps`), its share on
the GPU, its window, when it unloads, and **Unload**; under it the **Jobs** list. A host another machine serves goes
through its host door (below); a control that cannot run from here is disabled with the reason as its title.

**Measured, the dialect, the shelf** (3.3.6.0 R4): a row's speed chip is the card's measured tok/s (the median of its
last answered calls here, never the first after a load); its unfolded card adds the **Measured** block (each line
"value (source, date, n)"), the KV dial under the fit line and **How Halo talks to this model**, every dialect field
editable where it stands with its `from` tag (battery, ledger, you; "back" undoes your edit)
([MODELS-cards.md](MODELS-cards.md#measured-what-the-model-did-here-3360-r4)). An idle model's row says so ("not used in
30 days, 17 GB"); its `...` menu has **Retire** (the uses card, a why, then the delete with a note) and the folded
**Shelf** at the bottom of the page lists the retired models, each with **Re-pull** (the pull job; a fitted twin shows its
recipe). 3.3.7.0 R4: above it the **Adviser** -- gap, overlap, mismatch, freshness, ranked by value per GB, one button each
(Add, Retire, Point) and its CLI line ([MODELS-adviser.md](MODELS-adviser.md)).

The page reads each host's catalog through one cache keyed by the catalog's mtime: `/api/tags` alone is read (at most
every 15 seconds), and the per-model `/api/show` calls run again only when a model was pulled, deleted or changed; the
steward block reads them the same way.

## Library

**What could be installed** (3.3.5.0 R2), from the two sites that list it, every row with its model card and a **fit
badge** for the host and the window you pick. **Pull** (3.3.5.0 R3) puts it on the host picked above the list (its
title is the line, `halo models pull gemma3:4b --host box`): a progress bar on the row while it runs -- the percent of
the layers' bytes, the speed over the last 5 seconds and the time left, each titled with where it comes from -- with
**Cancel**, then "installed on <host>" (the host's own `/api/tags` has it, so the Models page lists it too). A GGUF file
of a hub repo pulls through Ollama as `hf.co/<repo>:<quant>` (**Pull to <host>**). 3.3.5.0 R5: every hub row, GGUF or
MLX, also has **Download** (into a model folder, below: the licence card first, the progress on the row, then "on disk
in <folder>"). **Pull by name** is the list's "not listed" row (3.4.1.3): a name the list lacks (a library
tag or `hf.co/<repo>:<quant>`). **Copy** puts a row's pull line on the clipboard.

- **Ollama's library**: one row per model and size chip (`qwen3.5:9b`, `qwen3.5:27b`), from ollama.com/library (the
  name, its one-line description, the capability chips, the pulls, when it was updated) and each model's tags page
  (the size, the context, the input). A size chip's bytes come from the registry's own manifest (the model layer and a
  vision projector apart) and its config blob (family, parameters, quantization). Until ollama.com is read the list is
  the **snapshot** Halo ships (`models_library/snapshot_ollama.json`: the 150 most pulled models, dated): the source line
  says "Ollama: snapshot from <date>" with **Refresh** beside it.
- **The Hugging Face Hub**: one row per GGUF or MLX repo from the hub's search (most downloaded first; its size an
  estimate until it is opened, marked `≈`), with its downloads, licence and a **gated** mark. Opening a repo lists its
  files with their sizes (a GGUF repo one row per quant, shards summed; an MLX repo its weights as one), and its
  `config.json` gives the exact shape. A gated repo's files are read with your `HF_TOKEN`.

**The fit badge** (ideas 1 and 2): fits (every layer on the GPU with room), tight (only with every layer forced on),
spill (part on the CPU), no (not on this machine), or `?` (no hardware card read for the host yet). Its title is the
numbers: the weights plus the KV cache at the window picked (and a projector) against the card's free memory, other
programs taken off (the newest Resources sample when it is newer than the card). For a model that is not installed
the shape is the family's published one or a typical one for its size, so the badge says "an estimate until pulled";
a hub repo's `config.json` makes it exact. The arithmetic is the steward's ([LOCAL-MODELS.md](LOCAL-MODELS.md)).

**The controls**: a search box; the source switch (Both, Ollama, Hugging Face); **fit on** (the host) and **at window**
(4,096 to 262,144, default the host's `max_ctx`, else 32,768): every badge follows both; the intent filter (R1's code,
chat, long documents, images, embed; long documents ranks by the window that runs here, not the longest trained one);
fits this host (fits or tight); and (3.3.6.0 R2) the filters under a chevron, in three groups (below).

**A row**: the name and tag (or repo and file), its source, the card's chips, the badge, the size on disk, then the
parameters, quantization, context, downloads, updated, licence and gated mark; every number's title says where it came
from. A click on the name unfolds the card's `how` lines (each "once pulled") and the model's other tags or files, each
with its own badge and pull line. The list draws every row (a long one a window at a time, R0's `WindowedRows`).

### The search: presets, the three truths, the cost (3.3.6.0 R2)

The page opens with **the resource strip** pinned on top (`local-resource-strip`): the host every row is worked out on,
its GPU, usable and free VRAM (usable minus the resident models), disk free (the Ollama models folder of a host this
machine serves; another host's disk is not read), what is resident, the window and its Ollama version. Moving the host
or the window reads every row again against it ("fits at 32,768 with 2.8 GB free").

**The presets** (`local-preset`): Coder · Reasoner / planner · Bulk worker · Compactor · Verifier · Security / pentest
· Multimodal · Embeddings · Offline-only. A preset opens its **bundle** (`local-preset-bundle`): each capability it
needs at a truth floor (verified, verified or declared, expected, or any: "any" also keeps a model that needs a probe),
its fit and supply values; every one is editable or removable, and the list reads again. **Save as role template**
writes the bundle as the lineup `local-<preset>` (main on the session model, the preset's role -- `verify`, `planner`,
`small`, `compaction`, `eyes`, `coder`, `security` -- its filters kept as the lineup's `search` block; 3.6.0.0 R5c: it writes the agent `local-<preset>` instead,
as `halo models browse --save-template` does). The filters under the chevron are F2's three groups: **role and capability** (every capability at
its floor), **fit and resources** (fits at the window, fully on the GPU, co-resides with a model, quant, params, disk,
tok/s, cold load, KV per token) and **supply, licence, platform** (licence class, gated, source, runs on this OS and
GPU, this Ollama loads it, updated within N months, exclude crashed, and the family / quant / licence words).

**The three truths.** Every capability chip on a row carries one, as a glyph and a title: **✓ verified** (the battery
probed it on this host), **◇ declared** (the metadata says it: the library's chips, the hub's tags, `/api/show`),
**≈ expected** (inferred from the family, size or name), **?** needs a probe (agentic-ready, verifier and tool-call
accuracy: nothing reliable declares them). Only verified makes a model **role-ready**: each row says
`fits: yes · role-ready: no (no tool calls)` side by side ([MODELS-cards.md](MODELS-cards.md)).

**The cost line** on every row: the download and its time (from the last pull's measured speed, else an assumed 50
MB/s), VRAM at the window, the cold load (its probe, else this host's measured disk speed, else assumed), tok/s (its
probe, else this host's measured read rate over the row's active weights) and the resident models it would evict;
each number's source is the title. When a search ranks the rows, "why this order" says it: passes the gates (verified
first, declared second, expected last), then fits at the window, measured speed, download size, licence; each row
has its own rank line.

**Download and verify** (`local-library-verify`) is one job: the pull (its bar), then the battery on the new tag
(about 9 requests, 1-3 minutes), the profile written, then the role offer ("assign `verify` to ol:qwen3:8b@box?"):
**Assign** puts the model on that role of the active lineup (applied again) or of `local-<preset>`. Nothing downloads
until it is pressed; the Jobs list shows both stages. **A model that crashed here** shows its fingerprint's line
("crashed here on <date>: CUDA error (an illegal memory access) after a spill at 65,536 with q8_0 KV"); **exclude:
crashed on this host** greys it and puts it last. The Models page's row says "crashed here" too.

**Find a model for this role**: Roles -> Problems lists a lineup gap (a role with no model of its own, or on a local
model that fails its gate) with **Find a model**, which opens this page with the role's preset applied
([ROLES.md](ROLES.md)).

The cache is `<state>/cache/models-library.json`: the catalog, a model's tags and a manifest a day, a hub search an
hour, a repo's files a day; Refresh (`POST local/library/refresh`, `halo models browse --refresh`) reads them again.
`halo models browse` prints the same rows from a terminal ([COMMANDS-local.md](COMMANDS-local.md)).

## Hugging Face

**The Hugging Face models on this machine's disk** (3.3.5.0 R5): every `huggingface.model_dirs` folder, what is in it,
and the local servers Halo starts for them. On top: **fit on** (the host whose hardware card rates the fit; this
machine's by default -- the first host it serves that has a card) and **at** (the window); **Add folder** (the
`/local add` writer: the folder goes on `huggingface.model_dirs`) and the **Jobs** list.

**A folder** (`local-hf-dir`): its path, how many models and their size, **Forget** (it leaves the list; nothing on disk
moves), its models, and any download stopped part-way (its `.part` bytes kept: Download again resumes). **A model**
(`local-hf-row`): the repo and file (a hub-cache download, `models--<org>--<name>/snapshots/<commit>/`) or the path
(any `.gguf` file or model folder in the folder), its kind (gguf, mlx, safetensors), its size (a GGUF quant split in
shards is one model, the sizes summed), the card's chips, the **fit meter** at the window on the host picked, the
other hosts' fit words, and which server serves it ("served by llama-8123 on :8123"). Its actions, each titled with its
`halo local` line:

- **Serve** opens the serve card before anything starts: the runtime (llama-server; mlx_lm.server on a Mac), each flag
  and where it comes from -- the window `-c` and the layers on the GPU `-ngl` from the fit planner on this machine's
  card (every layer while the window holds, capped by the file's trained context), one slot `-np 1`, the card's KV
  cache type as `--cache-type-k/v` (with `--flash-attn on`, which a quantized V cache needs), a steward profile's
  `num_predict` as `-n` -- a window to pick instead, a port (a free one by default), keep, and the command line
  (3.6.0.48: a llama-server's with `--api-key-file <key file>`). **Start** runs it on `127.0.0.1` (a llama-server with
  a fresh key in `~/.halo/local/servers/llama-<port>.key` that Halo's own calls send, another program as a bearer key:
  [LOCAL-MODELS.md](LOCAL-MODELS.md#managed-local-servers); mlx_lm.server none), polls `/health` until it answers (up
  to 20 seconds here, then "still loading": it goes on), and says `use it as hf:local/<model>`.
- **Stop** (terminate, then kill after 10 seconds) and **Log** (the tail of its log) while a server Halo started
  serves it.
- **Use as default** (`hf:local/<model>`, once served): the model a session starts on (Setup's save).
- **Delete** opens the uses card first: what names `hf:local/<model>` (or `hf:mlx/<repo>`) -- the roles, your lineups,
  the default and compaction models, `huggingface.local_servers`, the steward profiles, live sessions. Nothing:
  **Delete**; something: **Delete anyway**. While a server Halo started serves it the button waits (Stop it first). A
  hub-cache repo whose snapshot holds no other model goes whole.

**Downloads** start from Library: a Hugging Face row's **Download** opens the licence card -- the repo's licence line
(`cardData.license`; a gated repo's terms, and that `HF_TOKEN` reads its files), the files and their sizes, the folder
-- and nothing moves until **Accept and download**. The bytes go through the hub cache's layout with resume (a `.part`
file per file, `Range` on the next try), checked against the hub's checksums. A running server is a host too: Local ->
Hosts shows it under **Local servers · started by Halo** (its port, model, flags, Stop, Log), Models lists
`hf:local/<model>` under it, and every model list has it. A local server Halo did not start (a
`huggingface.local_servers` entry) keeps its card with Stop disabled: it is stopped where it was started. Halo's servers
stop when the last Halo process on this home exits, unless keep was ticked ([LOCAL-MODELS.md](LOCAL-MODELS.md)).

## Logs

Each host's Ollama server log, read-only (3.3.6.0 R3, `studio/local_logs_api.py`; how it is read:
[MODELS-ollama-logs.md](MODELS-ollama-logs.md)). A host picker on top (the Ollama hosts and, since 3.3.8.0 R2, the local
servers, [MODELS-steward-servers.md](MODELS-steward-servers.md); a server's status line carries its runtime); then three blocks, each with its own **?**:

- **Log status**: one line -- live, stale, quiet, unreadable, on that machine (no ssh entry) or missing, the last
  line's age, `debug: on` -- with the path, **Copy the tail command** (`Get-Content -Wait -Tail 50 ...`, `tail -f ...`,
  `journalctl -u ollama -f`, or the same over `ssh`) and **Copy** `halo ollama log --host <name> --follow`, each said
  on the row under it; the debug window as a stated action Halo never takes.
- **Per model**: the last load result (layers on the GPU, where the KV cache sits, the graph splits, tok/s, when) with
  the fit badge's state, the prompts the log cut in this session (since the first call of the newest session that called
  the host), the error lines with their times, and **crashed here** with the fingerprint's line.
- **The newest lines**: the last 200, each marked fit, headroom, truncation or failure; the kind filter; **Live** reads
  them again every 5 seconds while the page is shown (a poll, never a stream). Nothing opens over the page.

Local -> Hosts' cards carry the same status as one `log:` line with the path; `halo local logs` opens the page.

## Benchmarks

Three blocks (3.3.6.0 R5, `routes/local/BenchPage.tsx`; the bench itself: [MODELS-cards.md](MODELS-cards.md)):

- **Speed cards**: per host a table of every installed model -- the cold load, the reply tok/s at each window tried
  (a spilled one amber, "(spills)"), the largest window that stayed on the GPU with the planner's number beside it when
  they differ, the reply reserve, the Ollama version and date it was measured on, and the stale mark ("measured on
  0.40.6") -- with **Bench** / **Re-bench** per row. The button first shows the cost line ("local: ~N min on <host>, the
  card is busy meanwhile, writes the speed card; no tokens leave this machine") with **Run the bench**; the job's lines
  arrive as `bench` frames under the row (a page that opens later reads `GET local/benches`). A busy card answers one
  line instead. Bench sits beside Probe on every Models row too, with the card's chip ("bench: 41 tok/s at 64k · GPU to
  32k").
- **Tuning report** (a host picker when there are several): the warm set that fits together and what a pivot to each
  other model costs, each model's window alone, beside the warm set and with q8_0 KV, the reserve, the steward's
  findings for that host, then every option with what it writes and how long it takes. A Halo-side option has the scope
  pick (keep, until halo exits, until the session ends; keep preselected) and **Apply**; a server-side one shows the
  exact line for that host's shell and its revert line (every OS's when the host's is not known). Halo runs neither.
  An applied option often leaves the report (its change is in effect): its "what landed" line stays until the page is left.
- **Changes**: every change Halo made to a local model's profile still in force -- who made it, from and to, its
  scope (a new pick changes it) -- with **Revert** (and **Revert all**); the line under the list says what went back.
  Settings -> Local shows the same list; the model card's KV dial has its own Apply with the scope pick.

## Jobs

A pull is the server's job (3.3.5.0 R3, `studio/local_pull_job.py`): Studio runs one per host and name (a second Pull of
the same name joins it), and it goes on when the page closes. The **Jobs** list on the Library and Models pages shows
every pull running and the last ended ones, each with its bar and **Cancel**; a page that opens later reads them
(`GET local/pulls`) and follows the `pull` frames. A cancel closes the connection: Ollama stops and keeps the layers it
already has in its own blob folder, so pulling the same name again starts from them. When a pull ends well every model
list drops its cached catalog, so the next read shows the new model. A host another machine serves pulls through its host door
([HOST.md](HOST.md)).

A Hugging Face download is a job of the same list (3.3.5.0 R5, `studio/local_download_job.py`, kind `download`): one
per folder and repo or file (a second Download joins it), its bar the files' bytes of their total, its **Cancel**
keeping the part file so the next Download resumes, its frames `download`. When one lands the folder listing and the
Library read again.

## The pages still to come

None (3.3.7.0 R5 built the last, Steward); a later round's page is framed first: what it will hold, today's commands.

## Local's four ideas

Every page names which of them it carries (its head's "ideas here" line), and the section's help lists all four:

1. **The fit meter**: a small green-to-red bar wherever a model is named -- will this run here at this window
   (Hosts, Models, the Library's badge, the Hugging Face rows).
2. **Why on every number**: each figure carries its source and a one-line cause as its title (every strip number, every
   traffic figure, the profiles, the Library's sizes and badges).
3. **Intents, not model names**: code, chat, long documents, images, embed rank the models by fit for this card (Models
   and the Library).
4. **Make it fit**: the fit planner's chosen option in one click, Undo beside it (Hosts).

## The routes

Every route of the section (`GET local/hosts`, `local/models`, the Library's, the controls, the probe, the logs, the
Hugging Face downloads and servers, 3.3.6.0 R4's measured card, dialect record and shelf, R5's bench, tuning report
and changes) and its live frames are in
[STUDIO-local-routes.md](STUDIO-local-routes.md).

Loaded now's eyes (3.3.6.0 R6): each loaded model's row carries the eye chip, and the header counts how many of them
can see images, so the model that sees is loaded before a screenshot is shared ([MODELS-vision.md](MODELS-vision.md)).
