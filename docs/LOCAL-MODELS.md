# Local and cloud models

Read this when you set up Ollama, Hugging Face or the OpenAI API end to end.

Halo 2.0.3 adds three new ways to point Halo at a model: Ollama (on this
machine, on another machine on your network, or Ollama's own hosted
cloud), Hugging Face (its router, a dedicated endpoint, or a server you
run yourself), and the real OpenAI API.
This page is the walkthrough: what each route can do and the exact
commands to use it, in plain sentences. [docs/MODELS.md](MODELS.md) is
the exhaustive reference this page simplifies; [docs/CONFIG.md](CONFIG.md)
documents every config key named below.

Every host/model name below is a placeholder; `halo local` shows yours.

## Ollama

Ollama runs models on hardware you control, local or not. Halo always
talks to its native API, never the OpenAI-compatible shim -- only the
native API lets Halo set the context window on every request.

### Found on this machine

Install Ollama and pull a model, then just use it -- no Halo
configuration needed:

```sh
ollama pull qwen3:30b
halo -p "reply with the single word pong" --model ol:qwen3:30b
```

With no `ollama.hosts` entries configured, Halo talks to
`127.0.0.1:11434` (or whatever `OLLAMA_HOST` says) automatically.

A second daemon (another port, Docker, the other side of WSL) is found
rather than typed (Halo 3.2.3.0):

```sh
halo ollama discover            # this machine's doors, about 4 s
halo ollama discover --add      # write the new ones as ollama.hosts entries
```

`discover` asks `OLLAMA_HOST`, 127.0.0.1 and [::1] on the ports in
`ollama.discover.ports` (default `[11434]`; add `11435` and so on for a
second daemon), this machine's own LAN address, `host.docker.internal`,
and on Windows a running WSL distro (inside WSL, the Windows host). Each
one is confirmed with `/api/version` and `/api/tags`; a server that
answers on two of those addresses is one row, the loopback address kept.
One line per server, with the models it serves:

```
pc        http://127.0.0.1:11434       0.12.6    3 models: qwen3:30b, gpt-oss:20b, llama3.2:3b  configured
local-11435 http://127.0.0.1:11435     0.12.6    1 model: qwen3-coder:30b  new
```

`--add` writes the `new` rows (or `--add NAME,NAME` the named ones): an
existing host is never repointed, the first entry stays the default, no
key is written, and the models are `ol:<model>@<name>` at once. `halo
ollama` and `halo local` list a local server that is found but not added
as "found, not added (halo ollama discover --add)".

In Studio (3.3.0.0): Setup's Ollama card (`halo studio --mode setup`,
`Alt+5`) has **Find Ollama servers**, the same local pass at once. Each
server found is a row with its name, address, version and models, marked
"configured" or with a tick; **Add the ticked** writes the ticked ones the
same way `--add` does, and the Models panel then lists each new host as
`Ollama (<name>)` ([STUDIO-setup.md](STUDIO-setup.md)).

### Found on the network

`halo ollama discover --lan` also sweeps the network: the /24 of this
machine's LAN address plus every CIDR in `ollama.discover.subnets` (a
network wider than a /24 is skipped with one line), a 0.3 s TCP connect
on each address and port, 64 at a time, about 10 s in all. Responders are
confirmed the same way and named from reverse DNS, else
`ollama-<last octet>`. The scan runs only when you ask (this command,
**Scan this network** in the wizard's Ollama tab, or the same button in
Studio Setup's Ollama card), never on its own, and not in offline mode.
In Studio the scan is a background job with a live line ("scanning
192.0.2.0/24 · 3 s") and a Stop; its rows join the found table, ticked and
added like the local ones.

```sh
halo ollama discover --lan
halo ollama discover --lan --add gpubox
halo -p "reply with the single word pong" --model ol:qwen3:30b@gpubox
```

A host the scan cannot reach (another network, a cloud host) still goes
in by hand, as an `ollama.hosts` entry referenced with `@<name>`:

```sh
halo config set ollama.hosts '[{"name": "lan", "url": "http://<lan-host>:11434"}]'
halo -p "reply with the single word pong" --model ol:qwen3:30b@lan
```

Ollama itself has no authentication; a reverse proxy in front of a LAN
host needs its own `api_key` on that host entry, same as a cloud host
(below). A daemon bound to loopback only reports as "not reachable from
here" rather than an error -- see "Where settings live" for the switch
(`OLLAMA_HOST=0.0.0.0` on the server is what makes the scan find it).

### Measured after finding

`halo ollama discover --add --calibrate` then measures every model of the
hosts it just added (and of a configured host you name in `--add`) with
the same calibration `halo ollama calibrate` runs: each model is loaded at
a few windows and the largest one that sits fully in GPU memory is
recorded in `~/.halo/ollama-fit.json`, one progress line per model:

```
qwen3:30b on gpubox: 32k fits, 65k does not (2 min 10 s)
```

So the first real turn on a found model already knows its window instead
of finding out mid-prompt. `--timeout S` sets the per-step budget; the
wizard offers the same measurement after its Save adds hosts, and Studio
Setup's Ollama card has **Measure the found models** after Add the ticked
(the models of the hosts just added, each with a tick, one log line per
model and a summary).

Both then ask "make tuned twins of the models that fit? (Enter / n)"
(`--twins` answers yes without asking, `--no-twins` skips it). A tuned
twin is a derived model on the same server, `<name>-halo:<tag>` (for
`qwen3:30b`, `qwen3-halo:30b`), that shares the original's weights and
sets the window just measured as safe plus every layer on the GPU as its
defaults, so Ollama stops moving part of the model to the CPU past its
own cautious window; `halo ollama tune MODEL --host NAME` makes one at
any time and `--remove` deletes it. The twin is listed under its original
and offered first where models are picked. See
[MODELS-ollama-tuning.md](MODELS-ollama-tuning.md)'s "A tuned twin".

### Ollama Cloud

Get a key from `ollama.com/settings/keys`, then either set
`OLLAMA_API_KEY` in your environment (Halo picks it up for the
synthesized default host) or add a named cloud host:

```sh
halo config set ollama.hosts '[{"name": "cloud", "url": "https://ollama.com", "api_key": "<your key>"}]'
halo -p "reply with the single word pong" --model ol:gpt-oss:120b@cloud
```

Structured output (`format`) does not work against Ollama Cloud (Ollama's
own docs say so); tools and streaming are expected to behave like a
local host, but that parity is unconfirmed (see "Still unconfirmed").

### OpenAI-dialect hosts: a proxy in front of Ollama

A gateway that serves only the OpenAI paths (`/v1/chat/completions`,
`/v1/models`) -- a no-think proxy in front of Ollama, for instance --
has no native `/api/chat` for the `ol:` dialect to post to. Add
`"dialect": "openai"` to that host entry and the whole `ol:` route rides
the OpenAI wire shape instead: requests go through the same
openai-chat machinery `or:`/`dbx:` use, with the entry's own `url` (a
`/v1` segment is added for you) and `api_key` as the bearer, and model
enumeration (`halo models`, `/model`, `/local`) reads `/v1/models`.

```json
{"ollama": {"hosts": [{"name": "lan", "url": "http://host:11435", "api_key": "<token>", "dialect": "openai"}]}}
```

```sh
halo -p "reply with the single word pong" --model ol:qwen3-coder:30b@lan
```

The `ol:` provider identity is kept throughout (picker grouping, balances
reporting, error mapping), unlike routing the same gateway through an
`or:` alias. Everything native stays native: a host entry with no
`dialect` field behaves exactly as before, `halo doctor` names the
dialect per host, and an unrecognized dialect value falls back to native
with a WARN line. Context sizing note: a gateway reports no trained
context (there is no `/api/show`), so `num_ctx`/fit calibration do not
apply -- set `max_ctx` on the entry or a routes.json profile if you need
a specific window.

### `ollama.hosts`, calibration, and learned caps

A host entry is `{name, url, default, keep_alive, max_ctx,
num_parallel_hint, api_key, kv_cache_type, ssh}`. Halo computes and sends
`options.num_ctx` -- the context size for that one request -- from the
model's own trained context, the host's `max_ctx` if set, a memory
estimate and a saved calibration, never above 131072.

**The prompt floor.** Ollama does not refuse a prompt longer than the
request's `num_ctx`: it trims it (the oldest messages go first) and
answers anyway. So before every Ollama call Halo estimates the request
-- its serialized characters (system text, messages, tool definitions)
divided by 3.5, plus the reply's room (the request's `num_predict`, 1,024
at least: prompt and reply both have to fit the window, a reply that
reaches its end is cut there) -- and `num_ctx` is never below that. When
only the prompt (and 1,024 for the reply) fits the largest window, the
window is that largest one and the reply's `num_predict` is lowered to
the room left. The floor raises the window above a saved calibration, the
remote default or a fallback, up to the trained context, the memory
estimate, `max_ctx` and 131072. When even that cannot hold the request
(one large tool result can do it), the turn compacts first and says so
in one line: "the request (14k tokens, 9k of it tool output) is larger
than qwen3.8:27b's window on pc (8k): compacted". When Ollama still reads
far fewer tokens than were sent (`prompt_eval_count` under 70 % of the
estimate), answers 500 "no user query found in messages", or stops the
reply at the window's end (`done_reason: "length"` with prompt + reply
filling `num_ctx`; Ollama still answers 200), the request did not fit: Halo raises the window and sends it again when there is room
("pc trimmed the request (4.1k of 11k tokens): re-sent with a 16k
window"), else compacts and sends it again -- once per turn; a second trim
in the same turn is an error line.

**Calibration measures or says unknown.** `halo ollama calibrate` loads
the model at candidate windows (every layer asked onto the GPU) and reads
`/api/ps` back:

```sh
halo ollama calibrate qwen3-coder:30b
halo ollama calibrate qwen3-coder:30b --timeout 180
```

A load counts only when it finished within its budget and `/api/ps` lists
the model at that very window; a load that ran out of time, or an
`/api/ps` without the model (or with it at another size), is unknown. An
unknown step is tried once more with twice the budget, then the run ends
**inconclusive** and nothing is saved -- a slow host is never recorded as
a small window. The budget per load: 20 s + 4 s per GB of the model on
this machine, 40 s + 6 s per GB over the network, 60 s when the size is
unknown; `--timeout S` sets it.

**The headroom rule.** A window fully on the GPU is **safe** when the
card keeps at least 8 % of its memory (or 1.5 GB, the larger) free, and
**tight** above that; the saved window is the largest safe one and the
line names the tight one too ("65k safe, 98k tight (22.1 of 23 GB), 131k
does not fit (6 min 10 s)"). With the headroom rule a `max_ctx` on the
host is normally unnecessary; it stays the hard ceiling when you set one.

The result is saved (`~/.halo/ollama-fit.json`) and used from then on --
it changes when you re-pull the model or upgrade Ollama; a saved window
below the current request's floor is raised over, never measured again
on its own. Since 3.6.0.0 no turn measures a model: a turn uses the
window the model is already loaded at when that holds the request (the
prompt with a 15 % margin for the estimate, plus the reply's full room at
that window) and is not known to spill to the CPU; otherwise a `halo -p`
run asks for the window its request needs, and a session that takes more
turns (the TUI, Studio, `--input-format stream-json`) asks for the largest
window it may use, so it loads once. A `halo -p` run tries each window
with the tool block a session of that window is sent (at 16,384: the core
tools first, at most 2,200 tokens; the rest by ToolSearch) and asks the
first that holds it (most one-shots ask 16,384, a very small one 8,192)
and, on Auto, reads
the same lines about handing work out and the helpers it can start as
every other session; its later calls keep that block until the window
grows. A session that has to grow goes
straight to that largest window, never a step at a time (helper calls --
the small model, compaction, titles, hooks -- stay on the ladder, and two
calls of one process never ask the same model for different windows at
once). A `halo -p` run on a model loaded at a window that runs partly on
the CPU is reloaded at the largest window known to fit the card when its
request and the reply's room fit there, and that window is the one sent,
even when the prompt is more than half of it (a second line then says how
many tokens the reply has); when the request does not fit there, the
larger window is kept and the line says so. Since 3.6.0.19 a session that
takes more turns on such a model is held at that window too, on every call
(its compaction's as well: a conversation larger than it is summarised from
a transcript cut to fit), and "the largest known to fit the card" is said
only of a window Halo saw spill above or measured; with nothing known the
line is "loading <model> on <host> again at a 16k window", the window that
is sent. A conversation with no earlier answer is not compacted before it is
sent: a first request that cannot fit its window says so and goes out as
"send anyway" sends it, and a reply cut at the window then stands. Since
3.6.0.20 the same holds after the send: a first request the server trims,
cuts or refuses is never compacted (one line says what stands, or that the
window cannot grow). Since 3.6.0.20 an observation of the model raises a
memory estimate that is too low while the card has the room it had: a
measured window (`halo local measure MODEL`; the lines say "learned cap")
and a window a session saw sit wholly on the card ("seen to fit"). A
window of your own is `halo ollama profile set HOST MODEL num_ctx 32768`,
and a session then starts there with one load. Ollama cuts a prompt longer than the window and answers anyway:
one long message to half the window (`prompt_eval_count` = `num_ctx / 2 +
2`), a chat by dropping whole messages from the front. A count at that
half, a count reaching into the room kept for the reply, a count smaller
than the last call's while the conversation only grew, or one under 70 %
of the estimate means the prompt was cut: the call is sent once more at
the largest window, with one line, and the count teaches nothing. The
read before a call waits 3 s at most, and says so in one line when it
gives up. At the end of each turn one `/api/ps` read (one second at most) says
whether the model sat wholly on the card; a read that fails is unknown,
never "not loaded". The ladder of loads runs only when you ask: `halo
local measure MODEL [--host NAME]` (never above the host's `max_ctx`, the
cold first load counted as a load, once per model digest and server
version; `--again` repeats it) or Measure on the host's card. One
measurement per server runs at a time (a second one is refused with a
line), and afterwards the model is back at the window it had, or unloaded
when it was not loaded; the report says which.

A model on another machine is controlled from this one with nothing but
Ollama running there: `halo local ps` (what is loaded where, its window,
the card, how long it stays), `halo local warm MODEL [--window N] [--keep
30m|forever]`, `halo local unload MODEL|--all`, `halo local pull MODEL`
and `halo local measure MODEL`, each with `--host NAME`, `--json` and exit
codes 0 (done), 1 (the server said no, or answered with something that is
not Ollama's answer: a sign-in page, a 401, a redirect; nothing is
reported from it), 2 (usage), 3 (no answer).

### The host panel and `halo ollama doctor`

```sh
halo ollama              # or /ollama in the TUI
halo ollama doctor       # the same page, plus tuning recommendations
```

`halo ollama` shows, per host: reachable or not, version, each loaded
model's memory use as one sentence ("fully loaded in GPU memory" or
"partially offloaded: ... the rest in system RAM (slower)"), and what
context it fits at, with the one-phrase reason (learned cap, host
`max_ctx`, fit estimate...). `halo ollama doctor` adds the server-side
settings Halo can't read back (flash attention, KV cache type,
keep-alive) and where to set each one for your OS (below).

### Tool reliability

Small models mostly fail at tool calling by sending a malformed call, not
by picking the wrong tool. Halo never forces a rigid output format on an
ordinary turn -- a model always gets to answer in plain prose first.
Only when a call actually fails to parse does Halo send one isolated,
schema-constrained repair request before giving up with a plain error.
Three identical tool calls in a row stops the turn instead of looping.

### Roles for local models

A local model defaults to a supporting role (`small`, `researcher`,
`judge`, `subagent_default`) -- never main -- the moment you give it
one; press `u` on a model in the picker to set its role. You can still
pick one as your main model directly; if it can't call tools, Halo says
so and lets you proceed anyway. Halo 3.3.5.0: that line comes from the
model's card, and it offers to keep the model as the coder lane under one
that can orchestrate ([MODELS-cards.md](MODELS-cards.md)).

### The gym and `halo doctor --local`

`halo gym` runs a fixed set of tasks against your own local models, on
your own hardware, and scores them:

```sh
halo gym --models ol:qwen3-coder:30b,ol:gpt-oss:20b
halo gym show                 # print saved cards
halo gym propose --apply      # turn the scores into a role table
```

Scores: tool-call accuracy, edit success, context recall,
instruction-following, tokens per second -- measured here, never a
vendor claim. `halo doctor --local` is the 60-second "does this work"
check for one model: load it, one real tool call, one structured-output
call, summarize a fixture transcript, PASS/FAIL per step. Run this
first on any new local model.

## Hugging Face

Hugging Face covers three different things Halo treats as separate
routes: a shared router, a dedicated endpoint you pay for by compute
time, and a server running on a machine you control.

### The router (`HF_TOKEN`)

```sh
export HF_TOKEN=...
halo -p "reply with the single word pong" --model hf:Qwen/Qwen3-32B
halo -p "..." --model hf:openai/gpt-oss-120b:cheapest
```

`HF_TOKEN` is the only env var name Halo reads here (not
`HUGGING_FACE_HUB_TOKEN`/`HF_API_TOKEN`). An optional `:fastest`/
`:cheapest`/`:preferred`/`:<provider-name>` suffix picks the partner;
with none, the router decides. `huggingface.bill_to` (a Team/Enterprise
org name) adds the router's own billing header, router requests only.

### Dedicated endpoints

A model you've provisioned onto its own compute, with its own URL and
token -- a separate product from the router, never sharing credentials:

```sh
halo config set huggingface.endpoints '[{"name": "my-prod", "url": "https://...", "token": "..."}]'
halo -p "..." --model hf:endpoint/my-prod
```

### Local servers

`llama-server`, vLLM, `transformers serve`, LM Studio and TGI all speak
the same OpenAI-compatible shape; Halo looks for one on this machine's
documented default ports automatically:

```sh
halo local                    # or /local in the TUI -- shows what it found
halo -p "..." --model hf:local/qwen3-30b
```

A server on another machine, or one needing a bearer token, needs a
manual entry instead (`huggingface.local_servers`, same shape as
`ollama.hosts`) -- auto-detection only ever checks this machine.

### Model folders

`halo local` also lists model files it finds on disk, even ones nothing
is currently serving: the Hugging Face Hub cache, LM Studio's own model
folder, and any folder you add yourself:

```sh
/local add /path/to/your/models     # or: halo local add /path/to/your/models
```

Each file's own header -- a GGUF's metadata block, or a safetensors
folder's `config.json` -- tells Halo its trained context length and
quantization without loading it.

### Serve a file with the managed runtime

```sh
halo local serve /path/to/model.gguf
halo local serve mlx-community/Qwen2.5-7B-Instruct-4bit --runtime mlx   # Apple Silicon
```

Starts a small background server on your own machine, sized to what
fits, and gives you an `hf:local/<name>` reference for the rest of the
session. If `llama-server` isn't already on your machine, Halo offers to
download the right build for your OS/GPU, names the size, and waits for
a yes.

### Download, serve and stop from Studio (3.3.5.0)

Studio's Local -> Hugging Face page ([STUDIO-local.md](STUDIO-local.md)) and `halo local download | ls | rm | serve |
stop | servers | log` ([COMMANDS-local.md](COMMANDS-local.md)) do all of it: a repo downloaded into a model folder
(the licence line first; resume; the hub's checksums), what is on disk with the fit meter, a server started and stopped,
its log, a delete behind the uses card.

### Managed local servers

A server Halo starts for a model on disk (Local -> Hugging Face's **Serve**, `halo local serve`) is a child process on
`127.0.0.1` and a free port:

```sh
llama-server -m <file.gguf> --alias <model> -c <window> -ngl <layers> -np 1 --port <p> --host 127.0.0.1 \
  --api-key-file ~/.halo/local/servers/llama-<p>.key \
  [--cache-type-k q8_0 --cache-type-v q8_0 --flash-attn on] [-n <num_predict>]
python -m mlx_lm.server --model <folder> --port <p>      # an MLX folder, on a Mac
```

- **The flags and where they come from.** `-c` and `-ngl` are the fit planner's (`ollama_steward/fit.py`'s
  `model_window_on_card` on this machine's hardware card: the largest window with every layer on the GPU, the same
  arithmetic as the fit meter), capped by the file's trained context; `-ngl` is every layer while that window holds,
  else the share of the layers the card holds with the KV cache. `-np 1` keeps the whole window for one request. The
  card's `kv_cache_type` (q8_0 or q4_0) gives `--cache-type-k/v`, with `--flash-attn on`, which llama.cpp needs for a
  quantized V cache. A steward profile's `num_predict` for the model gives `-n`. Each is printed (and titled in Studio)
  with its source before the server starts; a window you pick replaces the planner's.
- **The binary.** `huggingface.llama_server_bin` when set (a path, or a list: the program and its first arguments),
  else `llama-server` on `PATH`, else the build `halo local serve` fetched into `~/.halo/runtimes/`.
- **Its key (3.6.0.48).** Each llama-server start writes a fresh key, one line, to the private file
  `~/.halo/local/servers/llama-<port>.key` and passes that file with `--api-key-file`; the registry row's `key_file`
  names it, and Halo's own calls (`hf:local/<model>`, its probes, `/health`, `/slots`) send the key. Halo also sends
  it through a `huggingface.local_servers` entry with no key of its own whose url is such a server's loopback
  address, and to `embeddings.base_url` at such an address while `embeddings.api_key` is unset. Another program
  (curl, a chat page, an editor's plug-in) has to send it as `Authorization: Bearer <the file's line>`; without it,
  expect a 401 from a build that honours the option (no real llama-server was run with a key: only Halo's stand-in
  in the tests, which answers so). Up to 3.6.0.47 the server had no key. A build that does not know
  `--api-key-file` is started again with `--api-key` (by `halo local serve <path>`, Studio's **Serve** and the
  terminal's `/local` view, `s`), and the answer says that its key is then on its command line, which the process
  list shows to other local users. The key file stays after a stop; the next start on that port writes a new key.
  Halo gives `mlx_lm.server` and the speech servers no key.
- **The log.** Its stdout and stderr go to `~/.halo/local/servers/<id>.log` (`<id>` is `llama-<port>` or `mlx-<port>`):
  llama.cpp's own load lines (`load_tensors: offloaded N/N layers to GPU`, `llama_kv_cache: CUDA0 KV buffer size`,
  `graph splits`), the same lines the Ollama log reader keys on, and one line per request. `halo local log <id>` and
  Studio's **Log** show its tail.
- **Ready.** Halo polls `/health` until it answers `{"status": "ok"}`; past the wait (20 seconds from Studio, longer
  for a big file from the CLI) it says "still loading" and the server goes on; `/slots` is read for its status.
- **The registry.** Each server is a row of `~/.halo/run/local-servers.json` -- `{id, kind, model, model_path, runtime,
  pid, port, base_url, flags, sources, log, keep, ready, started, halo: true, owner_pid, ...}` -- the file the
  `hf:local/<model>` resolver already reads, so every model list shows `hf:local/<model>` while it runs, Local -> Hosts
  shows it as a host, and any `halo` process finds it.
- **When they stop.** With the Halo process that started them (Studio, a session), and a server whose starter has
  exited (`halo local serve` returns at once) stops when the last Halo process on this home exits -- unless it was
  started with `--keep` (Studio's **keep**). `halo local stop <id|port>` or **Stop** ends one at any time: terminate,
  then kill after 10 seconds. A server Halo did not start (a `huggingface.local_servers` entry, an LM Studio) is listed
  as before and stopped where it was started.

### Import into Ollama

Often simpler than serving a GGUF separately, if you already run Ollama:

```sh
halo local import /path/to/model.gguf --name my-model
```

Halo names the file's size and waits for your yes; the result is an
ordinary `ol:my-model` with every Ollama feature above (fit, calibration,
roles). Only `.gguf` files are offered this path.

### Apple Silicon (the MLX extra)

On an Apple Silicon Mac only, an optional extra routes straight to a
Hugging Face Hub repo, no file management needed:

```sh
uv tool install --reinstall --constraints https://raw.githubusercontent.com/roloVibes/Halo-Harness/master/requirements.lock "halo-harness[mlx] @ git+https://github.com/roloVibes/Halo-Harness"
halo -p "..." --model hf:mlx/mlx-community/Qwen2.5-7B-Instruct-4bit
```

(Halo prints this line for your own install: your release or clone, with the extras you already have. `halo-harness` is not on PyPI, so the bare name never installs.)

Experimental, off by default, and unavailable to install on any other
OS/CPU combination. See [docs/MAC.md](MAC.md) for the full walkthrough
and what's still unverified about it.

## The OpenAI API

**Verified against the fake only until a key is available.** `oai:`
drives the real OpenAI API with `OPENAI_API_KEY`:

```sh
export OPENAI_API_KEY=...
halo -p "reply with the single word pong" --model oai:gpt-5
```

Two models (`gpt-6-astra`, `gpt-6.1-sol`) need a different request shape
for tool calling to work; Halo switches to it for exactly those two ids.

## The window of a model and where it came from

Halo 3.3.5.0: when a session moves to a model (`/model`, a lineup's per-task
pick, a resume, a compaction model; [MODELS-switching.md](MODELS-switching.md))
it reads that model's window first, from the best source it has, and names
the source in the switch line and in the steward's panel
(`agent/model_window.window_of`). The first source that knows a number wins:

| Order | Source | Ollama | llama-server | LM Studio | mlx-lm (`hf:mlx/`) | a `local:` server |
|---|---|---|---|---|---|---|
| 1 | the steward profile | `ollama.profiles["<host>\|<model>"].num_ctx` | - | - | - | - |
| 2 | the learned cap | `~/.halo/ollama-fit.json` (`halo ollama calibrate`) | - | - | - | - |
| 3 | the loaded window | `/api/ps` `context_length` (the hardware card) | `/props` `n_ctx` | its model API's loaded context | `/v1/models` when it says | - |
| 4 | the trained context | `/api/show` `model_info.*.context_length` | the HF `config.json` `max_position_embeddings` | the same | the repo's `config.json` | - |
| 5 | the host's `max_ctx` | the `ollama.hosts` entry | - | - | - | the `local.servers` entry's `context` |
| 6 | the server default | 4,096 (the "vram-based default context" under 23 GiB) | the trained context (`-c 0`) | 4,096 | the trained context | - |

A cloud route reads its catalog's context. A smaller bound the call itself
obeys holds the number and is named instead: the learned cap, the host's
`max_ctx`, what the hardware card fits, and Ollama's hard cap of 131,072
("window 32,768 (host max_ctx)"). The steward's panel and `halo ollama
traffic` show the same window and source per model, and the window's
ceiling (the learned cap, else what the card fits) is the most the model
can get on that host.

## What each local model is: the card and the fit meter

Halo 3.3.5.0 R0b: every local model has a card -- whether it thinks
(`yes`, `no`, `default-on`), calls tools (`declared`, `probed`, `none`),
sees images, what it is for (coder, instruct, reasoning, vision, embedding),
its window with the source above, and the exact way Halo calls it ("think off
(you set it)", "no tools: answers only", "images as captions (no vision)",
"window 32,768 (learned cap), reserve 4,096", "dialect: native"). The pickers
(Setup, Settings, Roles, the TUI's `/model`), the Ollama panel and
`halo models show <ref>` show it, with a fit meter -- fits / tight / spill /
no -- from the host's hardware card. Per server kind:

| Server | What the card reads | What stays unknown |
|---|---|---|
| Ollama | `/api/show` capabilities, details, `model_info`; the tool-call probe's cache | nothing the server knows |
| llama-server, LM Studio, vLLM, `local:` | the name (purpose, size, quantization); the server's loaded window | tools (sent as usual), thinking, the fit |
| mlx-lm (`hf:mlx/`) | the name; the repo's `config.json` window | tools, thinking, the fit |
| another local engine (`hf:local/<model>@<id>`, 3.3.13.0) | the id `/v1/models` reports; its window from `/v1/models`; the fit is the engine's rule, `vram` or `paged-moe` ([MODELS-engines.md](MODELS-engines.md)) | tools (sent as usual), thinking, the speed until benched |

See [MODELS-cards.md](MODELS-cards.md) for the fields, the roles each model
can hold and the coder-lane offer.

## What a local model can do here: the battery

Halo 3.3.6.0: a model's card is what it declares; the battery is what it
does. `halo models probe ol:<model>@<host>` (`--all` for every model on the
host; Studio: Local -> Models, **Probe**) sends about 8 short requests where
the model's GPU is -- a couple of minutes, no cost; it loads the model -- and
keeps a **profile**: whether it emits a tool call at all, whether it honours
the system role, whether it obeys a strict format, whether it returns JSON
(and why not), whether its reference ids can be trusted, whether it answers
in `thinking`, its measured tok/s, first token and cold load (never timed on
the first call after a load), and the fit at the window it ran (`/api/ps`
`size_vram == size`, the window trained vs usable, the cache per token, which
other models it can share the card with or that it is pivot-only).

The profile then decides where the model goes, on its own:

- **no tool calling** -> never a tool-using sub-agent: Auto never picks it for
  an agent, a spawn on it does not start and says what to do instead, a role
  that needs tools fails `halo doctor --local` with the fix; compaction, bulk
  and small single-shot steps stay open;
- **a weak system role** -> Halo's instructions go at the front of the first
  user message (and the transcript says so);
- **thinking** -> the reply reserve is raised (an empty `content` was a budget
  problem, not a failure);
- **fenced JSON** -> the fence is stripped before parsing;
- **unverified ids** -> a quirk on the card and a line on any answer citing a
  CVE or CWE: resolve it with a tool or a stronger model;
- **a 32k window** -> chunk inputs; never compaction (it receives whole
  sessions);
- **pivot-only** -> a map naming it beside another big model is flagged as
  a pivot schedule (`halo local place`);
- **not interactive** -> greyed in the `/model` picker with the reason.

On a 24 GB RTX 4090 only one of six models passed every gate (`qwen3-coder`:
a full agent); three ignored the system role, four answered in `thinking`,
one could not emit a tool call at all (the measured run behind this release).
The card says it in four blocks -- use it for, don't use it for, where it
sits, limits -- each value **verified** or **expected**
([MODELS-cards.md](MODELS-cards.md#the-profile-what-the-battery-measured-3360)).
The steward probes a newly pulled model on its own while the card is idle
([MODELS-ollama-steward.md](MODELS-ollama-steward.md#the-battery-on-new-models-3360)).

### All of it in one tab: Studio's Local section (3.3.5.0)

Studio's **Local** section (`Alt+3`; `halo local` opens it) puts the machines
that serve your local models and the models they serve on one tab:
**Resources** (this machine's GPU, VRAM and who holds it, RAM, CPU and
temperature, sampled once a second while you watch, and every call to a
local server as it happens), **Hosts** (every server Halo knows -- the
`ollama.hosts` entries, the Hugging Face local servers, the hosts paired
machines serve, the servers Find found -- with Load, Unload, keep-alive, Make
it fit and Add to hosts) and **Models** (every installed model per host with
its card, its fit meter and an intent filter: code, chat, long documents,
images, embed). See [STUDIO-local.md](STUDIO-local.md); `halo local hosts`,
`halo local models` and `halo local resources` print the same lines.

**What could be installed, and whether it would fit** (3.3.5.0 R2): the
**Library** page lists Ollama's library and the Hugging Face Hub's GGUF and
MLX repos, each row with its model card and a fit badge for the host and the
window you pick -- fits, tight, spill or no, with the numbers (the weights
plus the KV cache at that window against the card's free memory). A model
that is not installed has no `/api/show` yet, so its shape is the family's
published one (or a typical one for its size, or a hub repo's `config.json`)
and the badge says it is an estimate until it is pulled. `halo models
browse` prints the same rows; each row's pull line copies
([MODELS-ollama.md](MODELS-ollama.md) "Browsing the library",
[MODELS-huggingface.md](MODELS-huggingface.md) "Browsing the hub").

**A session that starts on a model that cannot take its tools** (3.3.5.0
R1): a session launched on a local model whose card says no tool calling
(or no vision while the history holds images, or a history larger than its
window) runs the switch step before its first call, `why: "start"`: the
line "this session runs on ol:<model>: window ..." in the transcript, the
tool catalog dropped (the model answers only), the reply reserve set, so
the steward's `called-wrong` has nothing to flag
([MODELS-switching.md](MODELS-switching.md)).

## Offline mode, escalation, and the savings meter

```sh
halo --offline -p "..." --model ol:qwen3-coder:30b   # works -- loopback
halo --offline -p "..." --model or:anything            # refused, one sentence
/offline on                                             # the persisted equivalent
```

Offline mode refuses any connection that isn't loopback or a local host
you've configured yourself (an Ollama host, a Hugging Face local
server) -- every route on this page except the local ones.

A local-first session can name a cloud fallback and the conditions that
should trigger it:

```sh
halo config set routing.escalation '{"to": "or:anthropic/claude-haiku-4.5", "when": ["low_confidence", "tool_failures", "context_overflow"], "ask": true}'
/escalation
```

`ask: true` (default) only ever notifies you; Halo switches models on
its own only if you set `ask: false`. For every local turn, the cost
meter also prices the same tokens against your escalation target (or a
median cloud price) and shows it as "saved $x"; `/cost` prints the total.

## Where settings live, per OS

Halo's own files (`~/.halo/config.json`, the env file, cached catalogs)
live under your home directory the same way on every OS -- you never
need to type the OS-specific form of `~` yourself.

**Windows**: the Ollama tray app's "Expose Ollama to the network" switch
(its Settings screen) decides whether the LAN can reach it -- setting
`OLLAMA_HOST` yourself has no effect until that switch is also on. Set
an Ollama env var as a user-scope environment variable, then quit and
relaunch the tray app.

**macOS**: the menu-bar app has the same switch, worded "Expose to
network," off by default. Setting an env var yourself is `launchctl
setenv <VAR> <value>` plus relaunching the app -- community knowledge,
not independently confirmed (see "Still unconfirmed"). Apple Silicon has
no separate GPU memory to query, so its GPU-usable RAM share is only an
estimate until `halo ollama calibrate` measures it for real.

**Linux**: `sudo systemctl edit ollama`, one `Environment="VAR=value"`
line per variable under `[Service]`, then `sudo systemctl daemon-reload`
and restart the service.

Every OS: the Hugging Face Hub cache is `~/.cache/huggingface/hub`
(or `$HF_HUB_CACHE`/`$HF_HOME/hub` if you've set either), and LM
Studio's own model folder is `~/.lmstudio/models` by default.

## What to expect

- A local model's first response takes longer than a cloud model's --
  prefill (processing your prompt before the first output token) runs on
  your own hardware, not a data center's.
- Compaction (summarizing older turns to make room) happens more often
  on a small context window than a large one -- a 16k window fills up
  faster than a 128k one, by definition.
- A one-word turn's very first request is not free: on a 16k window, the
  system prompt plus the 24 built-in tools cost about 10,000 prompt
  tokens before you've said anything, measured on a 27B model -- a larger
  window makes this proportionally smaller, not literally cheaper.
- A model with no reliable tool support can still answer questions as
  your main model -- it just can't edit files or run commands; Halo says
  so in one sentence when you pick one.

## Known limits in 2.0.3

Open items from the live runs that made this release, not promises of
when they'll be fixed:

- Reading a host's full catalog (`halo ollama`, `/local`) costs one
  request per model -- slow on a host with dozens of them.
- A provider error under `-p --output-format json` has no error text in
  the JSON `result` field yet (stderr only, text mode).
- `halo doctor` reads an unconfigured host and a configured-but-down one
  the same way ("not reachable"); the second deserves a stronger warning
  and doesn't get one yet.
- The fit estimate assumes an uncompressed (f16) KV cache; a host running
  a quantized cache (`OLLAMA_KV_CACHE_TYPE=q8_0`/`q4_0`) gets a
  smaller-than-necessary estimate unless you set `kv_cache_type` yourself.
- `halo local serve` doesn't validate a model file before launching a
  server with it -- a bad download fails with "didn't answer in time,"
  not a named reason; `halo local`'s listing doesn't skip it either.
- No turn measures a model on its own any more (3.6.0.0). A measurement
  you ask for (`halo local measure`, Studio's Measure) loads the model a
  few times, about a minute for a 27B-class model, one measurement per
  server at a time, and leaves the server as it found it. One cut off
  (Halo killed in the middle) cannot put it back: the next `halo doctor
  --local` and the Local host's card say so in one line while the model
  may still be loaded (for the keep-alive its loads asked, counted from
  the last one; `halo local unload` takes it off now; the models it
  moved off load again on next use, `halo local warm` loads one now).
  Halo loads and unloads nothing on its own.
- Escalation's "ask" mode is a plain notification, not yet a full
  accept/keep-local/turn-this-off card.
- The "saved $x" figure isn't in `-p --output-format json`'s result
  object yet (status bar and session log only).
- Offline mode stays silent about its one intentional exception: an MCP
  server with a remote URL.
- The gym counts a redundant-but-valid tool call (the same call made
  twice) as a pass -- it can read better than it should.
- **The lean prompt for small windows did not ship in 2.0.3** -- a
  compact tool-description mode for 16k-and-under windows (the source of
  the ~10,000-token cost above) moved to 2.0.6 hardening instead; this
  release ships the measurement, not the fix.

## Still unconfirmed after 2.0.3

Halo's own research for this release could not confirm these from a
primary source; each still matters if you hit it, and each has a way to
check it yourself:

- **Apple's GPU-usable memory share** ("about two-thirds to
  three-quarters of total RAM") isn't from an Apple/mlx-lm document --
  `halo ollama calibrate` on a Mac gives the real measured number instead.
- **Setting Ollama's env vars on macOS** (`launchctl setenv <VAR> <value>`
  plus relaunching the menu-bar app) is community knowledge, not Ollama's
  own docs -- try it, then check `halo ollama doctor`.
- **`mlx_lm.server`'s own flags** beyond `--model`/`--port` aren't in its
  README -- [docs/MAC.md](MAC.md) step 8 shows how to check what the
  managed server actually started with.
- **AMD/Intel GPU memory probes** (`rocm-smi`'s exact flags, `xpu-smi`'s
  exact JSON keys) aren't confirmed -- run `halo ollama` and see whether
  the GPU-memory line fills in or stays estimate-only.
- **Jan's default port** isn't confirmed, so Halo never guesses it -- run
  `halo local` and see whether it's auto-detected or needs a manual
  `huggingface.local_servers` entry.
- **Ollama Cloud's tool-calling/streaming parity** with a local host
  isn't confirmed (structured output IS confirmed unsupported) -- send a
  real tool-call turn to an `ol:<model>@cloud` host and see what comes back.
- **Exactly which OpenAI models need the Responses dialect** -- only
  `gpt-6-astra`/`gpt-6.1-sol` are confirmed; a silent tool-call failure on
  another `oai:` model is the sign to check `openai.dialect_overrides`.

## See also

[docs/MODELS.md](MODELS.md) (exhaustive reference), [docs/CONFIG.md](CONFIG.md)
(config keys), [docs/COMMANDS.md](COMMANDS.md)/[docs/SLASH-COMMANDS.md](SLASH-COMMANDS.md)
(commands), [docs/ROLES.md](ROLES.md) (roles), [docs/MAC.md](MAC.md) (Apple Silicon),
[docs/MODELS-engines.md](MODELS-engines.md) (the other local engines: one adapter, one descriptor table).
