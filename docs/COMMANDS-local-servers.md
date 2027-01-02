# Commands: a local server's log and events

Read this when you want to read a llama-server, LM Studio or mlx_lm.server log from a terminal, see the events the steward found in it, or know why a server's log is not read.

Part of [Commands](COMMANDS.md), which lists every part.
Exit codes: 0 done, 1 could not (the reason on stderr), 2 usage. What the steward reads in each runtime's log, and what
it cannot: [MODELS-steward-servers.md](MODELS-steward-servers.md).

A `<server>` is any local server the steward reads (3.3.8.0 R2): a `huggingface.local_servers` entry by its `name`, one
the probe found (`auto:<port>`), or one Halo started by its id (`llama-8080`), its port or its model. Both commands are
read-only: nothing is sent to the server and nothing on it changes.

### `halo local log <server> [-n N] [--kind fit|headroom|truncation|failure|all] [--follow]`

The first line names where the log is read, the server, its runtime and its log's state (`live`, `stale`, `quiet`;
llama-server prints no timestamps, so the file's modification time stands in), then the newest lines, each marked with
its group: `fit` (the load: `offloaded N/M layers to GPU`, the KV buffers), `headroom`, `truncation` (`input truncated`,
`context shift`, the context-overflow error, `stopped by limit`), `failure` (CUDA errors, `GGML_ASSERT`, a failed load, a
crashed model, a Traceback, a 500).

- `-n N`: how many lines (40).
- `--kind K`: only one group's lines.
- `--follow`: read again every 2 seconds and print what arrived (Ctrl+C stops).

A server whose log cannot be read prints its status line and why: "the server log of <name> is not readable from here:
start it with `halo local serve` or set `log`" (exit 1). A server on another machine is read through the `halo host`
there, when one is paired.

### `halo local events <server> [--since 24h] [--kind K] [--from-start] [--json]`

Reads the server's log now (from the last read; `--from-start` from its top) and prints its events, newest last: cut and
refused prompts, replies cut by the server's own limit, spills, out of memory, failed loads, crashes, 500s, each load's
window per slot. Then the kinds that runtime's log never prints ("its log never says: prompt-trimmed, cpu-spill ...
(not asked of mlx)").

- `--since`: how far back (`1h`, `24h`, `7d`).
- `--kind K`: one kind (`prompt-trimmed`, `reply-cut`, `cpu-spill`, `gpu-memory`, `load-failed`, `load-result`, ...).
- `--from-start`: read the log from its top; its events are written again.
- `--json`: the events as JSON lines.

`halo ollama crashes` lists a local server's crash fingerprints beside the Ollama hosts' (`llama-8080 [llama-server]
qwen3-8b: crashed here on ...`), `--why` with the command Halo launched it with and that runtime's fixes. `halo doctor
--local` prints one line per local server: its log's state, or a WARN saying how to make it readable.

### `halo local serve --runtime <engine id> --model M [--window N] [--parallel N] [--kv-dir DIR] [--port P] [--keep] [--lan] [--json]` (3.3.13.0)

Starts an engine of the descriptor table ([MODELS-engines.md](MODELS-engines.md) lists them) with its own start
command: the command line first, then the URL and `hf:local/<model>@<id>`, or "still
starting" when the load outlasts the descriptor's wait (it goes on; exit 0). The model is what the engine takes: a
checkpoint folder, a `<family>/<set>`, or a repo in the Hugging Face cache. A missing program is one line with the
owner's install line for this OS (exit 2); an engine whose own plan says its first start downloads starts nothing and
says the GB and the command you run yourself (exit 2). It is the server `<id>` for `halo local servers | log | stop`;
the stop is the engine's own when it has one (a supervised engine), and removes the entry and its key file. The
program is `huggingface.engine_bins.<id>` or the engine's own on PATH. `--lan` binds every address behind Halo's key,
for peers through `halo host`. The key and every request travel as plain HTTP: a trusted network only. An engine
with no key option (HorizonKV) serves on 127.0.0.1 only, with `--lan` too, and says so. HorizonKV's model is named
by the `--model` value itself (the repo id, or the folder's whole path), as its server lists it. Since 3.6.0.51 `--kv-dir DIR`
gives an engine that keeps its attention cache on disk (HorizonKV, TensorFold) a folder of this server's own inside
DIR, which Halo removes once the server's processes have ended (a stop its process outlives keeps the row and the
folder, and says so); another engine or runtime refuses it (exit 2, nothing starts), and
with TensorFold it needs `--parallel 2` or more ([MODELS-engines.md](MODELS-engines.md)). The words of
`huggingface.engine_args.<id>` go at the end of the start line.

### `halo local bench --host <engine id | its server's name> [--quick] [--yes] [--json]` (3.3.13.0)

The engine server's speed card through its OpenAI-compatible route (the battery's windows and reply reserve, two calls
per window, an untimed warm-up first), its cost line first; it asks unless `--yes`. The card is kept under the model's
own id too, so the engine's fit line says "measured".
