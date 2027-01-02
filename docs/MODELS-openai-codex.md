# Models: the OpenAI API

Read this when you use OpenAI's models: `oai:` with an OpenAI key, or `chatgpt:` with your ChatGPT plan.

Part of [Models](MODELS.md), which lists every part.

## OpenAI API

Halo 2.0.3 round 5i part 1 (`plans/2.0.3-ollama-round2-brief.md` "Round
5i", design doc `docs/harness/OPENAI-RESEARCH.md`). `oai:<model>` against
the real `https://api.openai.com/v1`, `Authorization: Bearer
$OPENAI_API_KEY` -- separate from a Databricks-hosted `gpt-*` foundation-model
endpoint (`dbx:databricks-gpt-...`), which is a different host entirely.
`BRIDGE_OPENAI_BASE_URL` (or the `HALO_`/`ROLO_CLAUDE_` twin,
`config/paths.py::env_compat`) overrides the base URL for tests, exactly
like every other provider's own base-URL knob. **No OpenAI key exists on
the build host as of this round -- every behaviour below is verified
against the parameterized fake (`tests/helpers/mock_openai.py`) only,
never against the real API; treat it as unverified live until a key is
available and the orchestrator runs a real check.**

**Two dialects.** Chat completions (`openai-chat`, the default) goes
through the SAME request/stream/profile code every other openai-chat-
dialect provider already uses -- tools supported, reasoning effort
passthrough, no OpenRouter-only fields. The Responses dialect
(`openai-responses`, `POST /v1/responses`) is a full second wire shape:
`instructions` for the system prompt, `input` items (message items;
`function_call`/`function_call_output` items for tool use, replacing
chat completions' `tool_calls`/`tool` messages) instead of `messages`,
`tools` as flat function items (never nested under a `"function"` key),
`reasoning: {effort}` from the session's effort, `store: false` and
NEVER `previous_response_id` on every request -- Halo always keeps
owning the transcript itself, the same way every other dialect here
replays its own history rather than leaning on server-side state. A
reply's reasoning item is captured for DISPLAY only (like the `ollama`
dialect's own `reasoning_replay="empty"`) -- never replayed on the wire;
replaying it would need `store` on plus `previous_response_id`, or the
encrypted-reasoning-content alternative, neither of which this round
implements (`docs/harness/OPENAI-RESEARCH.md`'s own documented scope
cut). Streamed `response.*` SSE events decode into the same Anthropic-
shaped events every other dialect's decoder produces
(`providers/responses_stream.py`).

**Dialect selection.** Exactly the two bare ids the Responses API
reference names as REQUIRING this dialect for function calling --
`gpt-6-astra`, `gpt-6.1-sol` -- default to `openai-responses`; every
other `oai:` model defaults to `openai-chat`. Similarly-named ids the
same page does NOT name (`gpt-6-sol`, `gpt-6-luna`, `gpt-5.6-sol`, ...)
are deliberately left on chat completions by default -- a substring match
would have wrongly swept them in. `openai.dialect_overrides`
(`~/.halo/config.json`, `{"<bare id>": "chat"|"responses"}`) always wins
over the table, in either direction, since the guide only ever documents
a requirement, never a complete negative list.

**Reasoning effort.** `none`, `minimal`, `low`, `medium`, `high`,
`xhigh`, `max` are all real, current, documented values on this dialect
(confirmed live against the Responses API reference) -- a strict
superset of this harness's own `--effort`/`/effort` vocabulary, so
nothing the harness itself can ask for is ever clamped on this route.

**Catalog.** `GET /v1/models` cached in its own `~/.halo/openai-
models.json` with the same TTL knob every other network catalog here
shares (`databricks.catalog_max_age_hours`) -- this endpoint carries no
context length or pricing at all (confirmed live), so it only ever
proves "this key can see this id" for the `/model` picker's OpenAI group
and `halo providers`' model-count column. Price and context come from
the SEPARATE models.dev cross-check instead (`providers/catalog/
models_dev_openai_fallback.json`, all 53 current ids, vendored the same
way the Databricks fallback is; a refreshed `~/.halo/models-dev.json`
cache -- `halo models --refresh` -- wins when fresher).

**Balance.** The OpenAI API has no public balance endpoint for ordinary
keys -- `/providers`/`halo providers` say so plainly and show this
session's computed spend instead (from the catalog's own price, the
same rule part B of the original 2.0.3 brief gives for a provider with no balance endpoint), falling
back to "see `/cost`" when no live session is attached (the standalone
CLI).

**Setup.** Studio's Setup -> Providers, the "OpenAI API (key)" card
(paste the key, Save & test), or hand-write `OPENAI_API_KEY` to
the env file; auto-enabled once detected, same rule every other key-only
provider here follows. `halo doctor`'s provider count already includes
it once enabled (the generic `PROVIDER_NAMES` table, no bespoke doctor
line needed).

## Sign in with ChatGPT

Halo 3.6.0.51. There are two ways to use OpenAI's models in Halo:

- **An API key** (`oai:<model>`, above): you pay OpenAI per token.
- **Your ChatGPT plan** (`chatgpt:<model>`): you sign in with your ChatGPT account and there is no API key. Use
  counts toward your plan's allowance instead.

The sign-in is OpenAI's own program for open-source apps ("Sign in with ChatGPT", developers.openai.com/siwc, read
2027-01-01). The app registers a client of your own with OpenAI. You sign in and agree on OpenAI's page. The app then
calls OpenAI's public Responses API (`https://api.openai.com/v1`) with your token. Halo never sees your password.

**Plans.** OpenAI's pages do not all name the same plans (read 2027-01-01):

- The developer docs' quickstart (`https://developers.openai.com/siwc`) and the cookbook
  (`https://developers.openai.com/cookbook/articles/sign-in-with-chatgpt`) say "Eligible ChatGPT Plus and Pro users".
- The ChatGPT page for the program (`https://learn.chatgpt.com/docs/sign-in-with-chatgpt`) says eligible ChatGPT Go,
  Plus, Pro and Business subscribers.
- The help article (`https://help.openai.com/en/articles/20001542-using-your-chatgpt-plan-in-other-apps-and-sites`)
  names Go, Plus, Pro and Business for participating commercial apps, and says "Supported open-source tools remain
  available to all ChatGPT users."

Whether your plan is eligible is up to OpenAI. An account that is not eligible gets
OpenAI's answer in one line (`subscription_sharing_user_not_eligible`).

**Usage.** Use counts toward your plan's Codex allowance. In ChatGPT's settings (Usage) you can cap each app at 10%
to 100% of your weekly limit. The Plus five-hour limit is shared by every app. When a limit is reached, Halo shows
OpenAI's own message and the usage page (`https://chatgpt.com/settings/usage`), and does not retry an answer that
comes with the limit's status (429). A limit that arrives inside a stream is shown the same way, but there Halo may
first send the request again a few times, when OpenAI's own message reads like a passing fault ("try again later");
which of the two OpenAI sends is not known. The cost meter never shows `$0.00` for these turns: it says "ChatGPT
plan: counts toward your plan's allowance".

**Sign in.** `halo chatgpt signin` ([COMMANDS-chatgpt.md](COMMANDS-chatgpt.md)), or Studio's Setup -> Providers,
the "OpenAI (ChatGPT plan)" card ([STUDIO-setup.md](STUDIO-setup.md)). Halo:

1. listens once on `127.0.0.1`, port 1455 (any free port when that one is taken), path `/auth/callback`; a request
   there that does not carry this sign-in's `state` gets a 400 and does not end the wait;
2. opens OpenAI's sign-in page in your browser (it prints the address too);
3. checks the answer's `state` (and its `iss`, when it names one), exchanges the code with its PKCE verifier
   (S256), and checks the ID token's signature against OpenAI's published keys, its issuer, audience, expiry and
   `nonce`; the keys are read only from OpenAI's sign-in host;
4. checks that you allowed plan use (the `chatgpt.tokens.use.direct` scope); if not, it keeps no token, keeps the
   client id, and asks for plan use again next time.

OpenAI documents no code-to-type sign-in for this program, so Halo has none. With no browser on this machine (SSH,
no display), Halo prints the address: open it in a browser that reaches this machine's `127.0.0.1` (over SSH,
forward the port).

**What Halo sends.** The first sign-in sends `client_id=dynamic_agent_client`, the app's name (`Halo Harness`) and a
host id (`urn:uuid:...`, made once for this Halo home). Later sign-ins send the client id OpenAI issued. The scopes
are the set OpenAI's sign-in page documents: `openid profile email` for identity, then `offline_access
resource.invoke chatgpt.tokens.use.direct` for plan use. No page says a smaller set is accepted. Halo still keeps no
name and no e-mail address. It does not keep the ID token either, so it sends no `id_token_hint` (OpenAI's page
makes that optional). Each model call is `POST /v1/responses` with your access token, `store: false` and
`stream: true`. It never sends the fields the program rejects: `max_output_tokens`, `temperature`, `top_p`, `metadata`,
`previous_response_id` and the rest of OpenAI's list. Halo's tools go as function tools in one namespace, named
`halo`, in the shape of OpenAI's function-calling guide
([Defining namespaces](https://developers.openai.com/api/docs/guides/function-calling)); each tool call Halo sends back
names that namespace. `oai:` keeps plain function tools. The model list is `GET /v1/models`, kept in
`~/.halo/chatgpt-models.json`. Context windows and capabilities come from models.dev, as for `oai:`.

**What Halo stores.**

- The refresh token: the env file, as `HALO_SECRET_CHATGPT_REFRESH`, owner-only. OpenAI replaces it on every
  refresh.
- The access token: memory only. It is refreshed shortly before its hour ends, and once more when a call answers
  401. When OpenAI answers the refresh with one of its listed codes for an unusable refresh token, Halo removes the
  token and you are signed out, with one line naming `halo chatgpt signin`. Any other failed refresh keeps the token:
  the line says to try again, and to sign in again if it keeps failing. When OpenAI no longer accepts Halo's client
  (`invalid_client`), Halo forgets that client too, and the next sign-in registers a new one.
- `~/.halo/chatgpt/account.json`: the host id, the client id, the ID token's opaque subject, the scopes, when you
  signed in, when the access token ends, and the last error. Never a token, a name or an e-mail address.

The refresh token is kept out of logs, events, session records, `HALO_DUMP` dumps, bug reports and every tool's
child process.

**What the route does not support** (OpenAI's preview limits): background runs, stored conversations and
`previous_response_id`; image generation, file search, Code Interpreter, computer use and hosted MCP tools; audio
and video input. OpenAI's preview limits name the tools this route supports: function and custom tools grouped in
namespaces, or given in `additional_tools` input items. Halo uses the namespace. The stand-in refuses plain function
tools, but whether OpenAI itself accepts them, and whether a forced tool choice (`{"type": "function", "name": ...}`)
works for a tool in a namespace, are not known: no call to OpenAI was made.

**The terms' conditions** (OpenAI's Sign in with ChatGPT terms, effective November 4, 2026):

- The plan serves the person who signed in, in the app they connected.
- No pooling, sharing, reselling or giving away plan usage or tokens.
- No one else's activity may start a request on your plan, and it is no general API for other tools.
- Requests come only from your own machine, or from a remote machine only you control.
- Background use needs your express consent first.
- You can use your plan through the program without paying the app. Halo charges nothing.

So a `chatgpt:` model serves this Halo's own sessions, agents, sub-agents, workflows and planner only. It is never
offered to a guest (the MCP hand-out, `halo_models`), a hand-out worker, a host or peer operation, or the
Anthropic-compatible routing table that `halo proxy` serves. Each of these answers: "A ChatGPT plan's models
serve this Halo's own sessions only, by the terms of OpenAI's Sign in with ChatGPT program."

An isolated lane (a container or a scoped user, [ISOLATION.md](ISOLATION.md)) does not get a `chatgpt:` model either.
When its model, or its bio's, is a `chatgpt:` one, it stops before it starts with one line: the sign-in stays with
this Halo, outside the sandbox. The refresh token never goes into a sandbox: not under its own name when the
isolation's `env` names `HALO_SECRET_CHATGPT_REFRESH`, and not under another name that a secret reference of the
lane's gives it (Halo holds back any value equal to the stored token). This is tested with a container lane whose
engine is a stand-in.

A phone you pair for a transport (the signal pack), or a phone that opens your Studio, does what your keyboard
does, so it can start turns on your plan. Pair only phones that are yours. A goal you queue for `halo supervise` runs
in the background, also after a restart: when it would run on a `chatgpt:` model, queue it only when you mean your
plan to be used while you are away.

**Sign out and revoke.** `halo chatgpt signout` revokes the refresh token at OpenAI's revocation endpoint (the one
OpenAI's discovery document names), removes `HALO_SECRET_CHATGPT_REFRESH` and forgets the access token. It keeps
the host id and the client id for a later sign-in, as OpenAI's docs say. `--forget` drops the client id too. When
OpenAI does not confirm the revocation, Halo says so: disconnect Halo Harness in ChatGPT's settings to be sure. A
sign-out ends the sign-in in every Halo running on this home: wherever there is an env file, it alone says whether
you are signed in, each running Halo reads it at its next call, and one that finds no token there drops the access
token it still holds. A call that is already on its way when you sign out is not cut off.

**Tested.** Every step above is tested against a stand-in server (`tests/helpers/mock_chatgpt.py`) only, never
against OpenAI. RUN ONLY AGAINST A STAND-IN: the tests never open a real browser and never call `auth.openai.com`
or `api.openai.com`. A real sign-in with a real plan has not been done.
