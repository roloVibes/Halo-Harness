# Studio: Local -> Steward

Read this when you talk to the steward from Studio, choose the model it runs on, or press a button its answer left.

Part of [Halo Studio](STUDIO.md), which lists every part. The other Local pages are in
[STUDIO-local.md](STUDIO-local.md); what the chat reads and does is in
[MODELS-ollama-steward-chat.md](MODELS-ollama-steward-chat.md).

## The Steward page (3.3.7.0 R5)

Local's eighth page, built in 3.3.7.0 R5 from the frame it had since 3.3.5.0, holds four blocks (five since 3.3.8.0 R2).
3.6.0.0 R13: while the steward is off (`ollama.steward.job`, off unless turned on in Settings -> Ollama) the page is one
line that says so and how to turn it on; none of the blocks below shows old findings or notes as if it were watching.

- **The steward now**: the steward job's status line and its last note (the Ollama panel's steward block, read the
  same way: `GET ollama/steward`).
- **Findings** (3.3.8.0 R2, `StewardFindings.tsx`): every host's and every local server's findings of the last day
  (`GET ollama/hosts`), the Ollama panel's rows with Apply and Dismiss; a local server's carries its runtime as a chip.
- **Talk to the steward**: the chat box (below).
- **The steward's model**: the candidates in three groups (below), open while none is chosen.
- **The off-hours refresh** (3.3.7.0 R4): tonight's plan, the last run, the last roster review.

## The chat box

Its head names the model the steward runs on and why ("ol:qwen3.5:9b@pc: ollama.steward.model"). Type a question --
"Why is the card busy?", "What does the refresh do tonight?", "Make the 27B fit" -- and press **Ask** (or Enter).
The conversation shows each question, each tool the model used as one muted line (`[card] Hardware of 'pc' ...`,
amber when the tool refused), each button an answer left, and each answer with its cost chip ("local, 4 s", or the
dollars of a cloud model). A button names its one thing and its cost -- "Retire qwen3.6:27b from pc", "Download and
verify nomic-embed-text (0.3 GB, ~1 min)", "Bench qwen3.8:27b on pc", "Probe ... on pc" -- with its terminal line
beside it, and posts to the route that already does that one thing; nothing runs until it is pressed.

**Ask a bigger model...** first reads what the call costs (`GET local/steward/bigger-cost`: "ask or:vendor/model
once: ~3,412 tokens in -- about $0.0104 at or:vendor/model's catalog price") and shows it with **Ask it** and
**Cancel**; Ask it sends the same context once to the session's main model, whose answer is marked "main model".
The conversation is the steward's own session log, `<state>/ollama/steward-chat.jsonl`; `halo ollama steward chat`
writes to the same log.

## The model picker

One row per candidate, best first inside its group, each with why (fits beside the main model, its size, tool calls
verified, its measured speed, its host's group); "in use" marks the steward's model. Three groups (3.6.0.38), told
from config.json and the addresses alone:

- **DEDICATED HOST**: no session or role model (the default `model`, a `roles.*` model) is set to run on these hosts,
  so asking the Steward swaps none of them out. Halo reads addresses: a second address of one machine is not
  recognised, and other programs (hand-outs among them, when they are on) can still load models there.
- **LOCAL, CO-RESIDING**: on a machine your session or role models run on (the same address, any port): the Steward's
  model takes memory beside them, and a load can push one out.
- **CLOUD**: closed at first draw. Opened, the shared picker lists the cloud models of the providers you set up, each
  with its price in / out ("?": price not known), and **Make Steward** writes `ollama.steward.model` only. Its lines
  say what a cloud Steward costs, from the code's numbers: a note is one call (up to 700 tokens out), at most one per
  `ollama.steward.note_every_s`, written only while the job watches; a chat question is up to 4 calls, their context
  trimmed toward `ollama.steward.chat_tokens`.

A host whose models could not be read is named under its group ("'gpu-box': no models read"). **Make Steward** on an
installed row is one request (`POST local/steward/model`): it writes `ollama.steward.model` and, by one rule, the
model's thinking -- `models.think[<ref>] = off` on a thinking model, `low` on gpt-oss (it has no off), nothing on a
model Halo does not read as thinking, nothing when the same ref is also your session, a role's or the compaction
model (`models.think` is keyed by the ref: those would change too; Settings -> Models turns it off), and nothing on an
OpenAI-dialect host (Halo does not send `models.think` there). The words next to the button say what the press writes;
the answer says what it wrote. Settings -> Models shows and turns back the think setting. An installed row whose
model does not fit at the steward's window (8,192) shows the command that makes a full-GPU twin,
`halo models twin <model> --window 8192 --host <host>`: it makes `<name>-halo:<tag>` on that host, loads it there and
times one warm call (Studio does not run it; the twin then shows as its own row; no line on an
OpenAI-dialect host, where the command cannot run, and none for a model that is a twin already). With nothing
installed that fits, the rows are known-good small models to download, each with its pull line. `halo ollama steward
candidates` prints the same list with each row's group.

## The routes

| Route | What it does |
|---|---|
| `GET local/steward/chat` | the log's last rows, the steward's model and why |
| `POST local/steward/chat {question, bigger?}` | one turn: `{answer, model, cost, seconds, tools, buttons, left_out, context_tokens, usage}` (409 when no model can answer) |
| `GET local/steward/bigger-cost?question=` | `{model, tokens, line}`: what "ask a bigger model" costs |
| `GET local/steward/candidates` | `{candidates, line, chosen, why, not_read, cloud}`; each row with `group`, `make` (what Make Steward writes) and `twin` (the shown command, or null) |
| `POST local/steward/model {model}` | Make Steward: `ollama.steward.model`, and `models.think` for that ref by the rule above; `{ok, model, think, line}` |

The routes are `halo_harness/studio/local_steward_chat_api.py`; the page is `ui/src/routes/local/StewardPage.tsx`,
`StewardChat.tsx`, `StewardModel.tsx` (with `StewardModelRows.tsx` and `StewardCloud.tsx`) and the slice
`chatstore.ts`.
