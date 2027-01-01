# Commands: MCP servers and connectors

Read this when you add, list, repair or log in to MCP servers and claude.ai connectors.

Part of [Commands](COMMANDS.md), which lists every part.

## `halo mcp`

Inspect and edit MCP server configuration -- reads/writes the exact same
`~/.claude.json`/`.mcp.json` files `claude mcp add`/`claude mcp list` do, so
a server either CLI adds is immediately visible to the other.

```sh
halo mcp --help
```
```
Usage: halo mcp [options] [command]

Commands:
  list                    List configured MCP servers with live health
  get <name>              Get details about an MCP server
  add [options] <name> <commandOrUrl> [args...]  Add a server
  add-json <name> <json>  Add a server via JSON
  remove <name>           Remove a server
  add-from-claude-desktop Import MCP servers from Claude Desktop's config
  reset-project-choices   Reset approved project-scoped (.mcp.json) servers
  serve                   Halo's MCP server for MCP clients: hand-outs to your local models
  login <name>            OAuth-authenticate a remote MCP server
  logout <name>           Clear stored OAuth credentials for a server
  fix <name> [--apply]    Diagnose (and, with --apply, fix) a failed server
  test <name>             A tools/list round trip with timing
```

### `mcp list [--cwd DIR] [--refresh]`
Builds a real (temporary) MCP manager against the resolved config and prints
one line per server, same format as the real `claude` binary:
`<name>: <command> <args> - <status>`, or `<name>: <url> (HTTP|SSE) - <status>`.
Status labels: `✔ Connected`, `✗ Failed to connect`, `! Needs authentication`,
`⏸ Pending approval`, `- Not configured`, `! Connected · tools fetch failed`,
and halo's own `◐ Cached (connects on first use)` for a lazy server
that hasn't connected yet (Claude Code has no lazy-start concept, so there is
no binary-derived wording for this one state). A `failed`/`needs_auth`/
`disabled` line also names WHY in parentheses (command not found on PATH,
connection refused on host:port, or the reason a transport is disabled).

Before the health check, `mcp list` always explains what it searched:
every scope (user `~/.claude.json`, project-local, this directory's own
`.mcp.json`, plugins, managed) with its own count, another directory's
`.mcp.json` when your own `~/.claude.json` history remembers one, and the
claude.ai connectors `claude` itself reports (see below) -- never a bare
"0 servers". `--refresh` forces a fresh connectors discovery first,
ignoring the `~/.halo/mcp/connectors.json` cache; without it, an EMPTY
cache still gets one bounded (20s) synchronous discovery when eligible
("connector cold start" -- a fresh box's first `mcp list` shows real
connectors, not an empty cache a background worker hadn't gotten to yet),
and an eligible-but-still-empty result says so explicitly rather than
staying silent.
```sh
halo mcp list
```
```
Checking MCP server health...
Searched -- user (~/.claude.json): 0; project-local (~/.claude.json (projects[...])): 0; this directory's .mcp.json (.../.mcp.json): 0; plugins (installed, enabled plugins): 0; managed (...): 0.
No MCP servers configured in this directory (see above for connectors/other scopes).
```

### `mcp get <name> [--cwd DIR]`
Prints one server's Scope/Status/Type/Command-or-URL/Instructions/Error/Tool
count. Exit 1, `No MCP server found with name: <name>`, if unconfigured.
Since 3.6.0.48 `mcp list`, `mcp get` and `/mcp` show a stdio server's
command and args as the entry writes them, before `${VAR}` is filled in, and
`mcp fix` names the command so: `-t ${MY_TOKEN}` prints as it stands, and a
plugin's `${CLAUDE_PLUGIN_ROOT}/server.js` too, not the expanded path (up to
3.6.0.47 they showed the values filled in). In the command and the args they
show as `<redacted>` the value after a flag whose name ends in a secret word
(`--token X`, `--api-key=X`, `--accessToken X`, `--auth`, `--pat`,
`--password`, `--pass`, `--cookie`, also written `/token X`), since 3.6.0.48
also one that starts with `-` (up to 3.6.0.47 it printed); the value of an
`-e NAME=value` or `--env NAME=value` pair; each value in the query or the
fragment of a url in an arg (`https://host/mcp?key=<redacted>`); the value
of an environment variable whose name ends in such a word (inside a longer
arg from 8 characters on, and since 3.6.0.48 a whole arg or its part after
`=` at any length); and the key shapes Halo's redaction knows. `mcp list`,
`mcp get` (its url line too) and `/mcp` also count your settings files'
`env` blocks there; the fix line of `mcp fix` and of `/mcp`, `mcp add`'s
confirmation line and `halo media`'s status count only the environment Halo
runs with.

Since 3.6.0.48 they also hide a whole arg, its part after `=`, and a path
segment of a url in an arg, that looks random. A value of 20 characters or
more looks random when it is made only of letters, digits and `_ . + = ~ -`
and holds a lower case letter, an upper case letter and a digit, or when it
holds a UUID, a run of 32 or more hex digits, or a run of 40 or more base64
characters (letters, digits, `+`, `/`) with a lower case letter, an upper
case letter and a digit; a hex run counts only when no letter, digit or `_`
stands right before or after it, a UUID when no letter or digit does, and a
base64 run (with up to two `=` at its end), or a part of one, only when no
letter, digit or `_` stands right beside an end of it that is a letter or a
digit and a letter, digit or `_` stands right beside each end of it that is
`+`, `/` or `=`. So a UUID, a commit id and a name such as
`--name=Project_Alpha-Release-2` read `<redacted>` too, and so does the arg
after a secret-named switch that takes no value (`--auth --port 8080` reads
`--auth <redacted> 8080`). A name of lower case words, digits and `- _ .`
(`server-postgres-v2.1.0`, `my-database-2024-backup.sqlite`) prints at any
length when it holds none of those runs. An arg that none of these masks
catches prints as written, after `-t`, `-k`, `--port`, `--token-file`,
`--tokenizer` or `--max-tokens` too: for example a key under 20 characters
(`-t svcValue1`), one that lacks a lower case letter, an upper case letter
or a digit, one under 40 characters with a `/` or a `:` in it, and a key
inside a path that is not a url (`/opt/<key>/run`) when the path as a whole
does not look random. Give a server its token in the entry's `env`, or as a
`${VAR}`. A remote server's url is shown with its `${VAR}` filled in, cut to
scheme://host:port/path; a path segment that looks random, and the value (8
characters or more) of a secret-named variable, read `<redacted>` there.
`mcp add`'s confirmation line masks the args and cuts a url the same way,
and the file keeps what you typed; the deep dive's prompt masks the entry by
its own rules (`***`, see [TROUBLESHOOTING.md](TROUBLESHOOTING.md)) and
`halo media`'s status masks it by the rules of `mcp list`.

### `mcp add [-t stdio|sse|http] [-s local|user|project] [-e KEY=VALUE ...] [-H 'Key: Value' ...] <name> <commandOrUrl> [args...]`
Writes a new server entry. `-s local` (default) -> `~/.claude.json`'s
`projects[cwd].mcpServers`; `-s user` -> `~/.claude.json`'s top-level
`mcpServers`; `-s project` -> `<cwd>/.mcp.json`. A stdio entry always writes
`"env": {}` even with no `-e`, byte-for-byte matching the real `claude mcp
add`. A `--` separator lets the command's own flags follow without argparse
mistaking them for `mcp add`'s own:
```sh
halo mcp add my-server -- npx -y @some/mcp-server --flag
```
```
Added stdio MCP server 'my-server' (local scope) to ~/.claude.json: npx -y @some/mcp-server --flag
```

### `mcp add-json [-s, --scope local|user|project] <name> <json>`
Same storage path as `mcp add`, but the entry is a literal JSON object
string:
```sh
halo mcp add-json my-remote '{"type":"http","url":"https://example.com/mcp"}'
```

### `mcp remove [-s, --scope local|user|project] <name>`
Without `-s`, tries `local`, then `user`, then `project`, removing from the
first scope where the name is found.

### `mcp add-from-claude-desktop [-s local|user|project] [--dry-run]`
Imports every server from Claude Desktop's own `claude_desktop_config.json`
(macOS `~/Library/Application Support/Claude/`, Windows `%APPDATA%\Claude\`,
or -- from WSL -- the Windows side's own AppData under `/mnt/c`; a plain
Linux box has no Claude Desktop to import from, same restriction the real
`claude mcp add-from-claude-desktop` documents). `--dry-run` lists what
would be imported and writes nothing.

### `mcp reset-project-choices [--cwd DIR]`
Forgets every approval halo recorded for a server currently listed in this
directory's `.mcp.json` -- it goes back to `⏸ Pending approval` and halo
asks again next time. Halo's own approval store only ever tracks
approvals (there is no separate "rejected" state to also reset).
An entry approved by a name in `enabledMcpjsonServers`, or by
`enableAllProjectMcpServers`, is not in that store: it stays approved
after a reset; take the name off that list (or turn the switch off) to be
asked again.

### `mcp serve [--cwd DIR] [--old-tools]`
Starts Halo's one MCP server for another harness, over its input and output:
the same server the Claude Code plugin starts, for MCP clients (Claude Code
through the plugin was run for real on 3.6.0.30, 3.6.0.40, 3.6.0.42, 3.6.0.43
and 3.6.0.44; a script was the
client in other real runs, `halo mcp serve` among them on 3.6.0.38's code
before its tag; other clients are tested on stand-ins only), with no plugin and
no hooks. It opens no network port: with hand-outs off it opens no
socket; with them on, its one listening socket is the loopback control socket
every Halo session opens (Studio reads the session through it), and each
worker opens its own. Its six tools: `halo_capabilities` (what this
installation can do now, as JSON a program reads) and, once you turn
hand-outs on (`halo config set guest.hand_out local`), `halo_models`,
`halo_hand_out`, `halo_job`, `halo_job_result` and `halo_job_stop`: bounded
tasks for your own local models, each one a row of the session in Studio.
With hand-outs off only `halo_capabilities` is listed, and a call of one of
those five answers one line that says how to turn them on.
`--cwd` is the project folder (default: this folder). Add it to a client the
way that client adds a stdio server, for example `claude mcp add halo -- halo
mcp serve` (with the Claude Code plugin you need not: it starts this server
itself). What a worker may do, the caps, what Studio shows and what a client
without the plugin does not get: [GUEST.md](GUEST.md).

`--old-tools` is deprecated: these tools will go in a later release (which one
is not decided), and every start says so in one line on stderr. It gives the old
raw tools instead (Bash/PowerShell, Read, Write, Edit, Glob, Grep,
NotebookEdit, TodoWrite, WebFetch). Their security limits, in plain words:
they hand the client a shell and file writes with no question from Halo
(Halo asks nothing before a command or a write; whatever the client asks is
done), as you, with everything your account may read or change; they keep no
state, show nothing in Studio and use no model. Bash and PowerShell run with
Halo's environment minus its own provider keys, the same environment every
other tool child gets.

### `mcp login <name> [--no-browser] [--timeout SECONDS]` / `mcp logout <name>`
A generic OAuth 2.0 authorization-code (+ PKCE) flow for one already-added
`http`/`sse` server: opens (or prints, with `--no-browser`) an authorize URL
built from that server's own `oauth` config block (`mcp add --client-id ...
--client-secret ... --callback-port ...`) or, failing that, OAuth 2.0
Authorization Server Metadata discovery (RFC 8414) at the server's own
`/.well-known/oauth-authorization-server`; waits for the browser's redirect
on a local callback, exchanges the code for tokens, and stores them at
`~/.halo/mcp/oauth/<name>.json` -- never in any of Claude Code's files, and
halo never reads `~/.claude/.credentials.json` either. `logout` deletes that
one file. Both endpoints must be `https` (or `http` on localhost); the token
endpoint used at login is recorded in the token file and is the one a later
refresh posts to. Tested only against a local fake OAuth server
(`tests/helpers/fake_oauth_server.py`); this flow has not been verified
against any specific vendor's real endpoints, and no vendor is named here
or in the code.
When the token endpoint answers `halo mcp login` without an `access_token`,
the error line names the answer's `error` and `error_description` (200
characters of each at most) and the names of its keys, and no other value
(3.6.0.46; before, it showed the whole answer, a refresh token in it
included). Since 3.6.0.48 it names only the key names on a list Halo keeps
(those OAuth and OpenID Connect token answers use, and a few more) and
counts the others (`keys: token_type, 2 other keys`), as a server's own key
name may hold a token, and the two fields are scrubbed as an MCP error text
is. A discovery that fails names, in one line, the address it asked, cut to
scheme://host:port/path: since 3.6.0.48 that address is built from the
server's host and port, without the userinfo its url may carry.

### `mcp fix <name> [--apply] [--cwd DIR]`
Halo 2.0.2 round 4: the same diagnosis the `/mcp` dialog shows per row --
prints the server's status, the WHY (`failure_reason`, the same text
`mcp list` shows in parentheses) and the one fix line (`fix_line_for`,
shared code, never duplicated between this command and the dialog).
Without `--apply`, prints only. With it, actually runs the matching
action: approves a pending `.mcp.json` server, runs the OAuth login for a
`needs_auth` http/sse server, reconnects a server that's merely down, or
-- for a command-not-found server -- prints the install hint (never runs
it; that line is for you to run):
```sh
halo mcp fix my-server
```
```
my-server: ✗ Failed to connect
  reason: command not found on PATH: npx
  fix: install Node.js (npx ships with it): https://nodejs.org/
Re-run with --apply to run it.
```

### `mcp test <name> [--cwd DIR]`
The `/mcp` dialog's `t` action from the CLI: connects (lazy servers
connect on first use, same as any real tool call) and times a fresh
`tools/list` round trip:
```sh
halo mcp test my-server
```
```
halo mcp test: my-server: ok in 42ms -- 7 tool(s).
```

### `mcp learned [--forget <endpoint>]`
Halo 2.0.2 round D: lists every endpoint
`providers/learned_rules.py` has learned something about (a learned
`tools_rejected` rule from a live 400, or a learned `reasoning_effort_
with_tools` override), each under its own `"<provider>:<model>"` key;
`--forget <endpoint>` clears that endpoint's `tools_rejected` rule before
its TTL would otherwise expire it naturally, leaving any other learned
field for that same endpoint untouched:
```sh
halo mcp learned
halo mcp learned --forget databricks:my-endpoint
```

## `/mcp` (the repair dialog)

Halo 2.0.2 round 4: lists every configured server and claude.ai connector
with a status glyph, and -- for anything not healthy -- the WHY and the
one fix line (`halo mcp fix`'s own `fix_line_for`, never duplicated) plus,
for a server that died mid-session, its reconnect-backoff attempt count
and next retry. The key legend is always shown at the bottom. All actions
act on the highlighted row (`R` excepted) and run off the UI thread, so a
hung/slow server never freezes the dialog -- Esc while one is in flight
cancels the WAIT on it, never the app.

| Key | Does |
|---|---|
| `r` | Reconnect the highlighted server (re-reads its config first, so an on-disk edit or a brand-new name takes effect without restarting halo). |
| `R` | Reconnect every server, one at a time; also resets the backoff on each one. |
| `a` | Approve a `pending_approval` project (`.mcp.json`) server, then reconnect it. |
| `l` | For a local `http`/`sse` server: the 2.0.1 OAuth login flow (`halo mcp login`). For a claude.ai connector row: the re-auth instructions (there is no local OAuth flow for one of these -- the login lives in claude.ai/claude itself). |
| `L` | A tail of `~/.halo/mcp/<server>.log` (stdio stderr + connect/transport errors, rotated at 1 MB) in a small viewer; Esc returns. |
| `e` | Edit the entry: opens the source file at that server's own line in `$VISUAL`/`$EDITOR`, using THAT editor's own line syntax (`+<line>` for vim/nvim/nano/emacs, `--goto file:line` for `code`, `file:line` for `subl`; any other editor opens the file plain, with no line argument at all), or, with neither set, an inline form (command/args/env, or url/headers) that writes back to the exact same scope file `mcp add` uses; reconnects after either path. |
| `i` | An install hint for a command-not-found server, guessed from the missing command itself (`npx`/`node`/`uvx`/`uv`/`pipx`/`pip`/`python`) -- shown as a copyable line, never run for you. |
| `d` | Disable (or re-enable) the server for THIS directory only -- Claude Code's own per-directory `disabledMcpServers` list, so its definition is untouched and every other project keeps seeing it. |
| `t` | A `tools/list` round trip with timing, shown in the hint line. |
| Esc | Cancel a busy action, or close the dialog. |

Since 3.6.0.48 `L` shows each line of the log scrubbed as an MCP error text
is, with the values of 8 characters or more of the server's config as its
file writes them (its header values, its env values whose names read as a
credential or that look random, its url's userinfo, query and fragment
values) read as `***`; the file keeps what a stdio server wrote to it
([KNOWN-LIMITS.md](KNOWN-LIMITS.md#security) says where that stops).

**Reconnect backoff**: a server that dies mid-session reconnects on its
next use, but not on every next use while it's still down -- 1, 2, 4, 8
seconds, then every 30 seconds, giving up automatically after 10 minutes
(the row then says so); `r`/`R`/`halo mcp fix --apply` always reset this,
since asking by hand is itself the reset.

**A helper** (a sub-agent main hands work to) may use a server's tools as main may when the helper starts, within its
own `tools:` line: it finds a deferred one with ToolSearch or has it at once with `alwaysLoad`. A helper that started
before a server connected (the terminal's note "mcp: {n} server(s) connected" comes after the first paint) finds that
server's tools with ToolSearch too; a direct call before that answers "Unknown tool 'mcp__<server>__<tool>'. If this is
a real MCP tool that just isn't loaded in this conversation yet, call ToolSearch with query
"select:mcp__<server>__<tool>" to load it, then call it again". The rules and the one
gap: [SUBAGENTS.md](SUBAGENTS.md#a-helper-and-an-mcp-servers-tools).

## claude.ai connectors bridge

When `claude` is installed and logged in with a claude.ai subscription,
halo discovers the account-side connectors it reports (Claude Docs today;
generic -- any future connector shows up the same way) through `claude`
itself, since halo can never see or authorize them directly and never
reads claude's own credentials file. Discovery (`claude mcp list` plus one
headless `claude -p --output-format stream-json` start, read only for its
`system/init` line's tool names) runs once per session on a background
worker -- never on the UI thread -- and is cached at
`~/.halo/mcp/connectors.json`; `halo mcp list --refresh` and the `/mcp`
dialog's `r` (reconnect) force a fresh one. "Connector cold start": when
that cache is still genuinely empty, both the session build (`-p` and the
TUI's first build alike) and a plain `halo mcp list` (no `--refresh`
needed) instead run ONE bounded (20s) synchronous discovery inline before
anything reads the cache, so the very first look at connectors on a fresh
box is the real list, not an empty one a background worker hadn't reached
yet; once anything real is cached, later launches go back to the
background-only path above.

Each connector becomes one halo tool, `connector__<slug>` (e.g.
`connector__claude_docs`), schema `{request: string, tool?: string, args?:
object}` -- describe what to do in plain words, or name one of the
connector's own tools directly. Running it spawns a scoped, headless
`claude -p --allowedTools "mcp__claude_ai_<Name>__*" --max-turns N
--output-format json` that performs exactly the request and returns the
result verbatim; halo's own permission rules gate the call exactly like
any other tool (`connector__claude_docs(batch)` targets one specific
underlying tool, the same parenthesised-content grammar every other tool
rule already has), and the bridge itself never refuses a call. A deny/ask
rule written for claude's own `mcp__claude_ai_<Name>__*` tool in Claude
Code's settings is automatically translated to the matching
`connector__<slug>` rule, so it still applies here. `tool`, when given, is
one of that connector's own tool names (the call reports an error
otherwise) and narrows `--allowedTools` to that single name; the session's
whole-tool deny rules (`Bash`, `Write`, `mcp__<server>`, ...) and the
connector's per-tool deny/ask rules are passed to the inner claude as
`--disallowedTools`.

Config (`~/.halo/config.json`, dotted `halo config` keys): `connectors.
bridge` (default `true`, `false` disables discovery and every connector
tool outright), `connectors.<slug>.enabled`, `connectors.<slug>.
alwaysLoad` (preload instead of leaving it to ToolSearch), `connectors.
<slug>.max_turns` (default 4). `/mcp`, `halo mcp list` and `halo doctor`
all show each connector's status, labelled `claude.ai connector (via
claude)`; a `needs_auth` one names the exact next step (authorize at
claude.ai or inside `claude` with `/mcp`, then reconnect here). When
`claude` is missing, not logged in with a subscription, or gateway-driven,
the connectors line says so in one sentence instead of being silently
absent. Nothing here is specific to any one vendor's connectors, by design.

## Unsupported MCP transports

`sdk`-type servers are always disabled: `'sdk'` describes embedding
another Claude Agent SDK process in the same run, not a subprocess or
network endpoint, so halo's out-of-process MCP manager has nowhere to
embed one (use stdio/http/sse/ws instead). `ws`/`websocket`-type servers
connect for real once halo's installed `mcp` package ships its own
websocket client (`mcp.client.websocket`) -- the pinned `mcp==2.2.0` this
build ships with does not, so they're disabled too today, with that exact
reason shown next to them (`halo doctor`, `mcp list`/`get`, `/mcp`).

## MCP audio content

An MCP tool's `audio` content block is passed through as a typed `audio`
block (same `{"source": {"type": "base64", ...}}` shape an image block
already uses) to a model whose profile declares audio support; every model
in this build's own table omits that today, so in practice every MCP
audio result still becomes the existing `[audio content (<mime>) omitted
-- this model has no audio support]` text note.
