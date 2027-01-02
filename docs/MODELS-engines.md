# Models: other local engines

Read this when you run (or want to run) a local engine beyond llama-server and mlx_lm.server -- FreeToken, Strata, TensorFold or HorizonKV -- and need to know what Halo does with it, how to install it, whether a model fits your box, what the steward reads in its log, or how to add another engine.

Part of [Models](MODELS.md), which lists every part. The steward's side of every local server: [MODELS-steward-servers.md](MODELS-steward-servers.md); the pool, built to spread one model across several machines instead (tested on stand-ins; not run for real for this release): [POOL.md](POOL.md).

## One adapter, one table (3.3.13.0)

Halo knows these engines through **one OpenAI-compatible adapter** (`halo_harness/engines/`) whose per-engine
knowledge is **one short descriptor table** (`halo_harness/engines/descriptors.py`). Each entry names the engine's port,
its OpenAI-compatible base path, its health and queue routes, how to recognise it on a port, its program and the
words that print its version (`--version`; for HorizonKV, `hkv info`), the install line per OS, where it runs, its
managed start (and stop), the handful of its log lines the steward reads (each with the sentence the steward says),
the fix it states for each, its fit rule and its tuning flags. To Halo each engine is a local server of runtime
`<id>`: `hf:local/<model>@<id>` on this machine, `hf:local/<model>@<host>` from a peer.

What Halo does: starts and stops an engine you installed (`halo local serve --runtime <id>`, `halo local stop <id>`),
recognises one you started yourself on its port (not HorizonKV: from outside it answers like a plain mlx-lm server,
so only one Halo started counts as it), reads its log and queue, says whether a model fits, benches it, serves it to
paired peers through `halo host` (not HorizonKV, which Halo keeps on 127.0.0.1), and places lanes on it. What Halo
does **not** do: download or install an engine, or download a model for one (the engine's own download is yours to
run; Halo says its size and the command first). Nothing runs unless the runtime word names an engine, its program is
configured or on PATH, or its port answers: a user with none of them sees no change, and llama-server and
mlx_lm.server are untouched.

**`verified: false`.** Every port, route, pattern and figure in the table is from the engine's own source and docs,
read on the date the entry says. None has been checked against a live run yet: a live log may word a line otherwise.
An owner's live run turns an entry's `verified` to true.

## The table

| Engine | What it is | Port | Recognised by | Runs on | Start / stop | Fit rule |
|--------|------------|------|---------------|---------|--------------|----------|
| `freetoken` -- [FreeToken](https://github.com/FlashML-org/FreeToken) (Apache-2.0; main at dacac5f) | a big Mixture-of-Experts model on one machine: the routed experts in host RAM, an LRU cache of them on the GPU, each miss streamed over PCIe | 1919 | `/v1/models` `owned_by: FreeToken` | Linux x86_64, NVIDIA driver r580+ (CUDA 13), nvcc on PATH | `ft serve --model <dir> --served-model-name <name> --host 127.0.0.1 --port P --moe-collect-stats`; Halo stops the process; its first request compiles kernels for minutes (the session waits 30 minutes for that first one; later requests keep the normal wait) | paged-moe |
| `strata` -- [Strata](https://github.com/Niko1221/Strata) (MIT; main at ffa80d73) | one big Mixture-of-Experts model on one machine, natively on Windows, Linux and the Mac: experts in RAM, the rest from the SSD | 8080 | `/health` `"service": "strata"` (asked only for rows with `meta.n_ctx`) | NVIDIA, AMD or Apple Silicon | `strata launch --family F --model S --yes --no-tui --access local --port P --api-key-env ...` after `strata launch --plan` says nothing to download; its own supervisor runs the server; the stop is `strata launch --stop --preset <its launch>` | paged-moe |
| `tensorfold` -- [TensorFold](https://github.com/ashhart/TensorFold) (Apache-2.0; main at 532589e4, release v1.2.1; its serve words read again at bb091d92, release v1.5.3) | a Hugging Face checkpoint held whole in the card's memory, one Zig binary: Metal on Apple Silicon, CUDA on NVIDIA | 8080 | `/v1/models` `owned_by: tensorfold` | Apple Silicon or NVIDIA (CUDA 13, driver R580+) | `tensorfold serve <repo or dir> --name <name> --host 127.0.0.1 --port P --context N [--parallel N] [--horizon-kv <its own folder>] --api-key-file <0600 file>`; Halo stops the process | vram |
| `horizonkv` -- [HorizonKV](https://github.com/ashhart/HKV) (MIT; main at dc096519, release v0.9.0) | mlx-lm's OpenAI-compatible server with HorizonKV attached: a small window of the model's attention keys and values on the GPU, the older ones in a folder on disk | 8080 | only as a server Halo started (its registry row): from outside it answers like a plain mlx-lm server | a Mac with Apple Silicon (Metal), Python 3.10 or newer | `hkv serve <repo or dir> --host 127.0.0.1 --port P --nvme-dir <its own folder>`; no key (mlx-lm's server has none), so 127.0.0.1 only; Halo stops `hkv` and the mlx-lm server it runs | vram (no figures: the fit says unknown) |

The install line per OS -- the owner's to run, never Halo's:

| Engine | Linux | macOS | Windows |
|--------|-------|-------|---------|
| `freetoken` | `uv pip install "freetoken[accel]"` | none | none (WSL2 with Ubuntu: Linux) |
| `strata` | `curl -fsSL https://github.com/Niko1221/Strata/releases/latest/download/install.sh -o install.sh && sh install.sh` | the same | in PowerShell: `irm https://github.com/Niko1221/Strata/releases/latest/download/install.ps1 \| iex` |
| `horizonkv` | none | `pip install git+https://github.com/ashhart/HKV.git` (it is not on PyPI yet) | none |
| `tensorfold` | the release archive `tensorfold-<version>-linux-<x86_64\|aarch64>.tar.gz` from its releases page (check its `.sha256`), then `huggingface.engine_bins.tensorfold` at its `bin/tensorfold-native` | `brew install ashhart/tensorfold/tensorfold` | built from source (its `docs/WINDOWS.md`), then `huggingface.engine_bins.tensorfold` at `tensorfold-native.exe` |

The models each engine names in its own docs (16 FreeToken checkpoints, 24 Strata sets, 24 TensorFold models, with
the sizes they state; HorizonKV names none of its own) are the Library's download targets
(`halo models browse --source hf <id>`) when the search names the engine or it is set up here
(`halo_harness/engines/models.py`).

## Serve one

```
halo local serve --runtime freetoken --model ~/models/Qwen3.6-35B-A3B-NVFP4      # a checkpoint folder
halo local serve --runtime strata --model qwen/IQ3_XXS                           # <family>/<set>
halo local serve --runtime tensorfold --model TensorFold/Qwen3.8-27B-MLX-4bit    # a repo in the Hugging Face cache
halo local serve --runtime horizonkv --model ~/models/Qwen3-8B-4bit              # a folder, or a cached repo
halo local servers        halo local log <id>        halo local stop <id>
```

The program is `huggingface.engine_bins.<id>` (a path, or the program and its first arguments) or the engine's own on
PATH; the old `huggingface.<id>_bin` words are still read, and `halo doctor --local` names the new one. Exit 0 serving
(or still loading in the background), 1 not started (no such model, another model runs, an entry of that name Halo
did not write), 2 the program or the model is missing, or the engine's plan says its first start downloads (the GB and
the command said). `--lan` binds every address behind Halo's key (`HALO_SECRET_<ID>_API_KEY` in the env file, never on
a command line or in config.json); 3.3.14.0: once it serves, one request without the key goes to its loopback port, and
only a refusal (401 / 403) is announced as "behind Halo's key" -- an engine that answers it is stopped and started
again on 127.0.0.1, the line and the registry row (`lan_off`) say why. The key and every request travel as plain HTTP:
a trusted network only. Every managed server (an engine, llama-server, mlx, the speech servers) gets a tool child's
environment, with Halo's provider keys left out. Strata, TensorFold and FreeToken also get their own key; since
3.6.0.48 FreeToken gets it on 127.0.0.1 too (in `FREETOKEN_API_KEY`; another program sends the value of
`HALO_SECRET_FREETOKEN_API_KEY` in Halo's env file), and llama-server as `halo local serve`, the Local page or
`/local` start it gets one in a private file it reads with `--api-key-file` (a build without that option: on its
command line) ([LOCAL-MODELS.md](LOCAL-MODELS.md#managed-local-servers)); mlx and the speech servers get no key
([KNOWN-LIMITS.md](KNOWN-LIMITS.md#security)). That FreeToken checks the key without `--lan` was not run.
`--window` and `--parallel` go to an engine that takes them; `--kv-dir DIR` is for an engine that keeps its
attention cache on disk (HorizonKV and TensorFold, below), and any other engine refuses it. Since 3.6.0.51
`huggingface.engine_args.<id>` is a list of your own words that Halo adds to the end of that engine's start line:
the engine's own options Halo does not set. Halo does not read them; the whole line shows in the command it prints
and in the first line of the server's log ([CONFIG.md](CONFIG.md)). The words are yours: Halo adds them, unread, at
the end of the line. Halo itself starts an engine with no key option (HorizonKV) on 127.0.0.1 only, so a word of
yours that makes such an engine listen beyond this machine is your own choice, and nothing guards that server.
The registry row and the `huggingface.local_servers` entry are named by the engine id and carry `engine: <id>`; an
entry Halo wrote before 3.3.13.0 (`freetoken: true`, `strata: true`, `tensorfold: true`) is still Halo's. `halo local
bench --host <id>` runs the speed card through the engine's OpenAI-compatible route, its cost line first.

## HorizonKV (3.6.0.51)

HorizonKV keeps a small window of a model's attention keys and values on the GPU and the older ones in a folder on
disk, so a long conversation needs far less memory. Its server, `hkv serve MODEL`, is mlx-lm's OpenAI-compatible
server with HorizonKV attached, and it runs on a Mac with Apple Silicon only.

**Install it yourself.** Halo never installs an engine. HorizonKV is not on PyPI yet: its README says `pip install
horizonkv` "once published", and its line from GitHub is `pip install git+https://github.com/ashhart/HKV.git`
(Python 3.10 or newer; mlx and mlx-lm are installed with it on a Mac with Apple Silicon). Halo runs `hkv` from PATH,
or `huggingface.engine_bins.horizonkv`, and reads its version from `hkv info` (it has no `--version`).

**Start it with Halo.**

```
halo local serve --runtime horizonkv --model ~/models/Qwen3-8B-4bit
halo local serve --runtime horizonkv --model ~/models/Qwen3-8B-4bit --kv-dir ~/kv
halo local stop horizonkv
```

The model must already be on this machine: its folder, or a repo in the Hugging Face cache. Halo names no download
for it. mlx-lm's server lists the model it was started with by that `--model` value itself: the repo id, or the
folder's whole path. So Halo names the model the same way, in the registry and in the ref it prints, for example
`hf:local/mlx-community/Qwen3-8B-4bit@horizonkv`. mlx-lm's server loads whatever model a request names, and it
downloads that name from the Hugging Face Hub when it is not on disk (read in its `mlx_lm/server.py` and
`mlx_lm/utils.py` at bd0c171d on 2027-01-01, not run). So every request Halo sends to a HorizonKV server it started
asks for the model it started it with, whatever name the ref gives. The start line is
`hkv serve <model> --host 127.0.0.1 --port P --nvme-dir <its folder>`. mlx-lm's server has no key option, so Halo
never starts it beyond 127.0.0.1: with `--lan` it serves on 127.0.0.1 only and says so. It takes no window option:
`--window` is only Halo's own budget for the server. `hkv serve` runs mlx-lm's server as a child process and passes
no signal on to it, so Halo stops both: the process group on Linux and macOS, the process tree on Windows. That stop
is tested with a stand-in `hkv` and its child.

**The cache folder.** Halo always gives HorizonKV a folder; without one it keeps the older rows in memory. With
`--kv-dir DIR` Halo makes a folder of this server's own inside DIR (`halo-kv-horizonkv-...`, only you can open it);
without it, inside `~/.halo/local/servers/kv/`, beside the server's log. HorizonKV makes its own `hkv_<id>` folders
in there. The server's registry row names the folder. Halo removes the folder when the row leaves the registry (a
stop, a start that takes its place, a row found dead), and only once the server's processes have ended. It never
follows a link out of it, and a removal that fails says where the files are. When a stop leaves the process running,
the row and the folder both stay and the stop says so. A row that leaves another way while its process still runs
leaves its folder where it is. When a crash leaves a row behind, its folder goes the next time Halo starts that
engine, or anything else on that port. A HorizonKV start without `--kv-dir` also removes the folders in
`~/.halo/local/servers/kv/` that are more than two minutes old and that no running server's row names. That
clean-up goes by the rows, not by the processes: the folder of a server that still runs after its row left goes then
too, under that server. Stop such a server yourself before you start another.
HorizonKV's SECURITY.md says why: "Raw KV tensors are not opaque. With access to the base model and a persisted L4
file, an attacker can mount the cache and prompt it to recover prior conversation text, credentials, or PII." It
also says: "`unlink()` and `rm` do not erase underlying NAND flash pages because of SSD wear-leveling."

**What its defaults keep.** HorizonKV's own help text for `--l4-frac`: "Fraction of GQA (layer, KV group) pairs
with L4 archives (default: 0.50). Unarchived pairs permanently discard KV entries evicted past L1/L2. Use 1.0 for
full L4 coverage." Halo passes no `--l4-frac`; `huggingface.engine_args` can, for example
`{"horizonkv": ["--l4-frac", "1.0"]}`.

**What Halo cannot know.** From outside, a HorizonKV server answers like a plain mlx-lm server: its `/v1/models`
rows carry no `owned_by`, and its `/health` says `{"status": "ok"}`. So Halo names a server HorizonKV only when
Halo started it (its registry row says so); one you start yourself is never named HorizonKV. HorizonKV publishes no
memory figures Halo could fit a model with, and names no models of its own (its README lists the model families it
attaches to): the fit says unknown. The steward reads its log: the attach line is the load, "skipped auto-attach"
means the server runs without HorizonKV, a refused encrypted attach is an error, and mlx-lm's "Starting httpd" line
says it listens.

These lines were read from HorizonKV's source at dc096519 (release v0.9.0) and from mlx-lm's server at bd0c171d on
2027-01-01, not run; Halo's side is tested with a stand-in `hkv` only.

## TensorFold's `--horizon-kv` (3.6.0.51)

`halo local serve --runtime tensorfold --model M --parallel 2 --kv-dir DIR` adds `--horizon-kv <its own folder>`:
TensorFold then keeps the newest attention keys and values in memory and the older ones in a file on SSD. Halo makes
the folder inside DIR as for HorizonKV, only you can open it, and removes it at the stop. Without `--kv-dir` nothing
changes. TensorFold's own limits, read in its `docs/recipes/horizon-kv-metal.md` at bb091d92 (release v1.5.3) on
2027-01-01 (the flag is new in 1.5.2), not run:

- Metal and Qwen4-35B-A3B without an MTP head only;
- `--parallel 2` or more; its default, auto, is refused. This is the one limit Halo checks before it starts anything;
- the folder on an APFS volume, belonging to you, and nobody else may write in it;
- refused beside `--speed-up`, `--drafter` (unless `--no-drafts`), `--vision`, the `--learn` flags,
  `--prompt-cache-disk`, `--spill-gib` above 0, `--precog-dir`, `--auto-fit` and `--confidential`;
- replies are mostly written more slowly with the flag ("27 to 42% in this chat"), and "No speedup is claimed."

Every other refusal is TensorFold's own: when it exits before it serves, Halo shows the end of its log, with the
engine's own sentence. Its `--horizon-window` is one of its own options: `huggingface.engine_args` can pass it.

## The fit

Two rules, the engine's figures in its entry:

- **paged-moe** (FreeToken, Strata): RAM and the disk link, not VRAM. The experts live in host RAM with the engine's
  spare, the dense part on the card. FreeToken: the dense part within 90 % of the card, the experts within 75 % of RAM
  to fit and 90 % to be tight, under WSL2 a pin cap of 40 % of RAM makes it slower. Strata: the experts plus 10 GB to
  fit, plus 6 GB to be tight, and up to twice the RAM it maps them from the model files, slower; its VRAM guide (12 GB
  runs 1 request, 20 GB 2, 24 GB 3, 32 GB and more 4); DeepSeek wants a 12 GB card and 46 GB of RAM.
- **vram** (TensorFold): the checkpoint whole in the card's memory plus the engine's reserve (a 32nd of the card, at
  least 1 GB; on unified memory a tenth of RAM, at least 4 GB); NVFP4 on sm_80-sm_89 cards is slower; a model qualified
  on two machines is out on one. HorizonKV's entry names this rule with no figures (it publishes none), so its fit
  always says unknown.

A Library row's badge, `halo local place` and the adviser read the same line; a speed card from the bench replaces
the table's speed with "measured".

## The steward

The steward reads an engine's log through its descriptor: the first pattern that matches a line makes the event --
`engine-loading`, `load-result`, `timing`, `engine-slots`, `engine-waiting`, `engine-backend-fallback`,
`engine-disk-bound`, `other-error` -- with the descriptor's sentence and the line's numbers. A descriptor with a queue
route (TensorFold) is also read each tick, loopback only: `/health`'s `live` block, else `/metrics` with Halo's key.
One rule turns the events into findings, one per kind, keyed `<server>|<model>`, each with the descriptor's fix line,
never applied by itself ([MODELS-steward-servers.md](MODELS-steward-servers.md)).

## Through the host and in placement

`halo host` lists an engine's server among its servers and offers it in its catalog's `engines` (`{<id>: {url, model,
api_key}}`) when it was started with `--lan`; a paired peer resolves `hf:local/<model>@<host>` (the table's order picks
among a host's engines) or `@<id>` through it. Placement scores each engine server like a host: warm for the model it
serves, else a restart with its loading tax (its size over the disk's speed, the download said), any other model out.

## Adding an engine

One entry in `halo_harness/engines/descriptors.py` -- about ten lines: its id (the `runtime` word), label, url, port,
routes, how it is recognised, its program and `--version` pattern (`version_argv` when its version comes from other
words), its install lines, where it runs, its start (or `None`: detect-only; a `kv` group when it keeps its attention
cache in a folder), its log patterns with sentences, its fixes, its fit rule and figures, `verified: False` -- and,
optionally, the models it names in `engines/models.py`. `tests/test_engines_descriptors.py` checks the entry is
complete; sample lines in `tests/helpers/engine_lines.py` pin what its patterns make of its own wording.
