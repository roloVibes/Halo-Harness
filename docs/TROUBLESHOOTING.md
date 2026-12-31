# Troubleshooting

Read this when something looks wrong: each symptom, the doctor line that names it, and the fix.

Symptom -> the `doctor` line that names it -> the fix. Run
`halo doctor` (or `doctor --work` at a Databricks box) first for
almost everything below -- every `[WARN]`/`[MISSING]` line already ends
with `-> fix: <command>` or `-> see: <reference>`. See
[DATABRICKS.md](DATABRICKS.md) for the full Databricks status-code table
and [ARCHITECTURE.md](ARCHITECTURE.md) for how compaction/retries work.

## Install

- **`error: externally-managed-environment` from `pip install --user -e .`**
  -- Debian/Kali's PEP 668 guard on the system Python. Fixes, in order of
  preference: use `uv tool install --editable .` instead (never hits this
  at all); install into your own venv
  (`python3 -m venv ~/.venvs/halo && ~/.venvs/halo/bin/pip
  install -e .`); last resort, `pip install --user -e . --break-system-packages`.
- **`halo: command not found` right after installing** -- `~/.local/bin`
  (where `uv tool install`/`pip install --user` puts the console script)
  isn't on `PATH` yet, especially for a non-interactive shell/tmux/`ssh
  host cmd`. `doctor`'s `local_bin_on_path` check names the exact rc-file
  line to add (`halo init` offers to add it for you on Linux);
  `~/.zshenv` for zsh, `~/.profile` otherwise (read by every invocation,
  not just interactive login shells).
- **Offline/work-box install fails with `ModuleNotFoundError: No module
  named 'setuptools'`** -- a fresh Python >=3.12 venv has no setuptools
  preinstalled; see `docs/harness/INSTALL.md`'s "Work box" section
  (`tools/vendor_wheels.py`, and specifically **do not** pass
  `--no-build-isolation`).
- **`uv tool install --reinstall` ends with `failed to remove directory
  '...\uv\tools\halo-harness\Scripts': Access is denied. (os error 5)`
  and `halo` then prints `ModuleNotFoundError: No module named
  'halo_harness'`** (Windows) -- another `halo` was running (a session, a
  `halo studio` server, a `--bg` run, the supervisor, a `halo proxy`) and
  held `halo.exe` open, so uv emptied the old environment but could not
  finish. Run the same reinstall again once nothing holds it, and it
  rebuilds cleanly. Since 3.2.2.0 `halo update` stops what lingers and
  installs after halo exits: it ends every other process of this install
  first (one line each, `stopped: Studio (pid 4242)`; the supervisor is
  started again on the new version), and `/update` in the TUI installs from
  a detached updater once halo has exited (its log: `~/.halo/update.log`).
  `halo update --keep-running` if you want to look first: it names each
  process and the command that stops it, and installs nothing. A quit
  (`/quit`, Ctrl+C twice, Ctrl+D, Ctrl+Q, the end of `-p`) also stops the
  Studio and the background runs and schedule fires the session started;
  only the supervisor stays (`halo supervise stop`). The quit's last line
  names what it stopped and what it left running (a `--bg` run started from
  a shell, the Studio while another session is open, the supervisor), each
  with the command that ends it.
- **A different `python3`/version than expected gets picked up** -- both
  `uv tool install` and `pip install --user -e .` bind to whichever
  interpreter ran the install command; pin one explicitly with
  `python3.X -m pip install --user -e .` or `uv tool install --python 3.X
  --editable .`.

## PATH, `rg`, clipboard (Linux)

- **`rg` (ripgrep) not on PATH** -- `doctor` reports this as a `WARN`, not a
  failure: the Grep tool falls back to a slower pure-Python search engine
  automatically. `halo init` offers to install a static binary into
  `~/.local/bin` straight from ripgrep's own GitHub releases (Linux only;
  since 3.6.0.46 it is kept only when the download matches the sha256 that
  GitHub lists for it, and one that does not run is removed);
  otherwise use your package manager (`doctor` names the one it detects on
  PATH).
- **`Ctrl+E`/`/improve`'s `e` do nothing** -- `$VISUAL`/`$EDITOR` isn't set;
  `export EDITOR=nano` (or your preferred editor) in your shell rc.
- **Copy (`Ctrl+C` on a selection) doesn't reach the system clipboard** --
  the primary mechanism is OSC 52 (works over SSH/tmux with no extra
  tooling); a terminal/multiplexer that doesn't relay it needs `xclip`/
  `xsel` (X11) or `wl-clipboard` (Wayland) on PATH as the best-effort
  fallback `doctor`'s clipboard check names. See "Copy does nothing on
  Linux" below for every status line a copy can leave.
- **tmux: mouse click-to-focus/drag-scroll doesn't work** -- `doctor`
  reports tmux mouse mode when `$TMUX` is set; `tmux set -g mouse on`. Hold
  `Shift` while dragging any time you want the terminal's own native text
  selection instead, regardless of mouse mode.

## Copy and paste

- **Selecting and copying**: select with the mouse (a drag, anywhere --
  the chat box or the transcript) and `Ctrl+C` copies it; `Ctrl+A` selects
  everything currently in the chat box, `Shift`+arrow keys extends a
  selection from the keyboard there. A selection always wins over `Ctrl+C`'s
  other job (interrupt/quit) and `Ctrl+X`'s other job (the session-actions
  chord prefix) -- `Ctrl+X` on a chat-box selection cuts it instead of
  opening the which-key overlay. 2.0.1 (W4c): a transcript selection always
  copies each touched widget's own SOURCE text (the assistant message's
  markdown, a tool card's full output, ...), never whatever happens to be
  on screen -- no box-drawing borders or `⏺`/`❯`/`✻` glyphs end up in the
  copy, and a selection spanning several messages/cards concatenates them
  in order.
- **Copying without a mouse**: `/copy` copies the last assistant reply,
  `/copy code` its last fenced code block (`/copy code 2` for the 2nd, in
  order), `/copy tool` the last tool call's full output, `/copy draft` the
  chat box's unsent text (`Ctrl+Shift+C` too, where the terminal passes
  that key on). `y` on a focused
  tool card -- or inside its `o` pager -- copies that card's full output
  directly; `Y` copies the whole current turn (the last prompt plus
  everything produced for it so far), but only while the chat box does NOT
  have focus (a bare `Y` there just types a capital Y as normal). Every one
  of these shows a toast naming what was copied and how many characters.
- **Pasting**: a terminal's own native paste (bracketed paste -- most
  reliable) always works in the chat box already: `Ctrl+Shift+V` on most
  Linux terminals, right-click or `Ctrl+V` in Windows Terminal, or
  `Shift`+middle-click anywhere (X11's PRIMARY-selection paste; `Shift`
  bypasses the app's own mouse capture the same way it does for a
  transcript drag-select). Plain `Ctrl+V` ALSO works directly in the chat
  box now, reading the real system clipboard through whatever tool is on
  PATH (`xclip`/`xsel`/`wl-paste` on Linux, `pbpaste` on macOS,
  PowerShell's `Get-Clipboard` on Windows) -- if none is found, it notifies
  you to use your terminal's own shortcut instead rather than silently
  doing nothing. A paste of 4 or more lines becomes a `[Pasted text #1]`
  placeholder either way (the model still sees the full text).
- **Why a selection sometimes doesn't copy** -- see "PATH, `rg`, clipboard
  (Linux)" above and "Windows specifics" below: `doctor`'s "Clipboard
  backend" line always names the mechanism actually in use. On Linux/macOS
  the primary mechanism is OSC 52, which works over SSH with no extra
  tooling, but a terminal/multiplexer that doesn't relay it needs
  `xclip`/`xsel`/`wl-clipboard` (or `pbcopy`, already on every Mac) on PATH
  as the fallback. Line endings in a copy are always `\n`, even on Windows
  (every editor and terminal this has been checked against accepts it);
  set `clipboard.crlf: true` in `~/.halo/config.json` if you specifically
  need `\r\n`.
- **Does Ctrl+C close my terminal?** No. Ctrl+C is captured entirely inside
  halo -- the first press copies a selection if one exists, otherwise
  interrupts the running turn; a second press within the countdown quits
  HALO (never the terminal window itself, which stays open either way).
  Set `quit_on_double_ctrl_c: false` in `~/.halo/config.json` to turn the
  second-press quit off entirely, leaving `/exit`, `Ctrl+D` (on an empty
  prompt) and `Ctrl+Q` as the only ways to leave.

## Copy does nothing on Linux

Symptom: you copy (a selection with `Ctrl+C`, `/copy`, `/copy draft`,
`Ctrl+Shift+C`) and nothing reaches the clipboard -- common on a stock Kali
desktop. The status line after the copy says what happened, and `halo
doctor`'s "Clipboard backend" row says which tool and display session halo
found:

- **"no clipboard tool: sudo apt install xclip (or wl-clipboard on
  Wayland); sent OSC 52, which ... may ignore"** -- halo copies two ways: it
  pipes the text into `xclip` / `wl-copy` / `xsel`, and it sends the OSC 52
  escape to your terminal. Kali installs none of those tools by default,
  and its default terminals (QTerminal, xfce4-terminal, GNOME Terminal)
  ignore OSC 52, so neither lands. Fix: `sudo apt install xclip` on X11
  (Kali's Xfce desktop), `sudo apt install wl-clipboard` on Wayland, then
  copy again; the line then reads "copied N characters via xclip".
- **The words are never lost.** Whenever no tool landed, the copied text is
  also written to `~/.halo/clipboard.txt` (only you can read it; the next
  such copy replaces it), and the status line names that file -- open it
  and copy from there.
- **Use the terminal's own selection**: halo turns on mouse tracking, so a
  plain drag selects inside halo (and `Ctrl+C` copies that). Hold `Shift`
  while dragging to get the terminal's own selection instead, then use the
  terminal's own copy key (`Ctrl+Shift+C` in QTerminal, xfce4-terminal and
  GNOME Terminal) -- that copy needs no clipboard tool at all. halo shows
  this hint once, the first time you drag.
- **"over SSH, OSC 52 is the only path to your local clipboard"** -- a tool
  on the remote machine writes to the remote clipboard, so only OSC 52
  reaches the computer you are sitting at: use a terminal that honours it
  (Windows Terminal, kitty, WezTerm, Alacritty, foot), and inside tmux run
  `tmux set -g set-clipboard on` (then detach and re-attach). The text is
  saved to `~/.halo/clipboard.txt` on the remote machine too.
- **"xclip failed (Error: Can't open display ...)"** -- the tool is
  installed but no X11 session is visible to halo (`DISPLAY` unset, e.g.
  halo started over SSH or from a service). Run halo from a terminal inside
  the desktop, or use OSC 52 as above. `halo doctor` names the session it
  sees (`DISPLAY` / `WAYLAND_DISPLAY`).
- **`Ctrl+Shift+C` does nothing** -- most Linux terminals keep that key for
  their own copy and never pass it on. `/copy draft` copies the unsent chat
  box from any terminal; `Ctrl+A` then `Ctrl+C` does too.

## MCP servers

- **A server shows `✗ Failed to connect`** (or `! Needs authentication`/
  `⏸ Pending approval`) -- the round4 walkthrough: open `/mcp`, highlight
  the row. The line already names WHY (command not found on PATH,
  connection refused on host:port, or the approval/auth state) and ends
  with a `-> fix:` line naming the ONE thing to do -- the same text `halo
  mcp fix <name>` prints from a script. From there:
  - **command not found on PATH** -- press `i` for a copyable install
    line (guessed from the missing command: `npx`/`node`/`uvx`/`uv`/
    `pipx`/`pip`/`python`), or run `halo mcp fix <name>` to see it without
    opening the dialog.
  - **pending approval** (a `.mcp.json` project server) -- press `a`, or
    `halo mcp fix <name> --apply`.
  - **needs authentication** (a local `http`/`sse` server, or a claude.ai
    connector row) -- press `l` (the 2.0.1 OAuth flow, or the connector
    re-auth pointer), or `halo mcp fix <name> --apply`.
  - **anything else** -- press `t` to re-test it (a timed `tools/list`
    round trip) and `L` to read its log (`~/.halo/mcp/<name>.log`, stdio
    stderr plus connect/transport errors, rotated at 1 MB); press `e` to
    open its entry at the right line in `$EDITOR`, or fill in an inline
    form with no `$EDITOR` set, if the command/args/url itself is wrong.
  - If it died PARTWAY through the session (it was connected, then
    wasn't) -- it reconnects on its own next use, backed off (1, 2, 4, 8s,
    then every 30s, giving up after 10 minutes of failure); the row shows
    the attempt count and next retry. `r`/`R` always reconnect right now
    and reset that backoff, since asking by hand is itself the reset.
  - `halo mcp get <name>`/`halo doctor`'s MCP line are the read-only,
    non-interactive versions of the same information (status/error, and
    the eager/lazy split with each lazy server's cache age).
- **A tool isn't visible to the model** -- check whether it's a deferred
  tool from a *lazy* server that hasn't been called yet (`ToolSearch` finds
  it by name/description without connecting anything), or excluded by
  `--tools`/a deny rule/a bare-tool-name `--disallowedTools` entry.
- **Startup feels slow with several MCP servers configured** -- lazy start
  is the default since H13 (a server connects on first real use, not at
  session start); an unusually slow server can be marked
  `"alwaysLoad": true` if you specifically want it eager, but that's the
  opposite of the fix for slow startup -- leave it lazy.
- **A newly-added/edited server doesn't show up mid-session** -- `/mcp`'s
  own reconnect re-reads `~/.claude.json`/`.mcp.json` from disk
  (`resync_from`); a plain reconnect of an already-known server does not
  pick up a config *edit* on its own.
- **A `.mcp.json` (project-scope) server never connects, but `mcp list`
  shows it configured** -- it's pending first-time approval; approve it
  interactively (`/mcp` in the TUI), or, in a folder you trusted, add it
  to `enabledMcpjsonServers`/set `enableAllProjectMcpServers` to `true` in
  your settings or the folder's `.claude/settings.local.json` (since
  3.6.0.48 the repo's own `.claude/settings.json` approves none of its
  servers). In a folder you have not trusted those settings approve
  nothing (since 3.6.0.46; what makes a folder trusted is in
  [CONFIG.md](CONFIG.md), under **Trust**). A `-p` run in a trusted folder
  auto-approves a `.mcp.json` server (there's no one to ask), but `mcp
  list`/`mcp get` deliberately do **not** auto-approve just to run a health
  check.
- **A failed server disappears instead of staying listed as down** --
  it shouldn't: `McpManager.status()` always returns one row per
  CONFIGURED server regardless of state (never pruned on a failed
  connect/reconnect), so `mcp list`/`/mcp`/the status bar's own N/total
  never drop one that's down. A `failed`/`needs_auth` row carries its
  last error AND the wall-clock time it happened (`last failed
  YYYY-MM-DD HH:MM:SS`, next to the reason) -- if you ever see one
  genuinely vanish, that's a bug; `halo mcp get <name>` still finds it
  by name even while down.

### The deep dive -- `halo doctor --mcp deep [name]` / `D` in `/mcp`

Halo 2.0.4 round 6: when the ordinary repair actions above don't fix a
server, this runs a deeper, evidenced diagnosis and asks a model for ONE
concrete fix. Per server, in order, each step bounded by a timeout and
printed with its own evidence. Each step's printed line is masked by
shape: what follows `Authorization:` (a scheme word such as `Bearer` and
the credential after it), what follows `Bearer`, and the value after a
name in which `api_key` (also `apikey`, `api-key`), `token`, `secret`,
`password` or `passwd` stands as a word of its own, with at most two
more words after it (`access_token`, `client_secret`, `secret_key`),
followed by `=` or `:`, with or without quotes (plain, or escaped as
`\"`). After such a name, `Bearer`, `Basic`, `Digest` or `Token` goes
with the credential after it. A value that begins with a quote, after
such a name or after `Authorization`, is masked up to its closing quote,
spaces included, with any text that follows that quote directly (no
white space, and none of `,;}])`) up to the next white space, or up to
the line's end where it does not close on that line. Inside the quotes a
backslash takes the next character of the line with it, so a value in
escaped quotes (`\"...\"`) is masked past its own closing quote, up to
the next plain quote (with what follows that one directly, by the same
rule) or the line's end. Any other value is masked up to the next white
space, and so is a credential in quotes that follows `Bearer` or another
scheme word: `Authorization: Bearer "a b"` reads `Authorization: ***
b"`. 3.6.0.46's shape is still applied beside these, and where it
matches too the mask covers everything from the value's first character
up to the next white space, whatever stands there: `token: "ab",rest
more` reads `token: *** more`. Since 3.6.0.48 each address in the line
is also cut, as in an MCP error text: to scheme://host:port/path, a path
segment that looks random as `<redacted>`
([COMMANDS-mcp.md](COMMANDS-mcp.md) gives the rule), an address Halo
cannot read as `scheme://<url>`; and a bare key of a shape Halo's
redaction knows (`sk-...`, `ghp_...`) reads `***`. A secret in another
shape (a bare key, for one) is printed as it stands. When a server does
not connect, the step's line holds up to five of the last lines of that
server's own log, masked the same way; since 3.6.0.48 the values of 8
characters or more in that server's config as its file writes them (its
header values, its env values whose names read as a credential or that
look random, its url's userinfo, query and fragment values) read `***`
there too, and a value filled in from a `${VAR}` is not one of them:

1. **resolve** -- PATH lookup for the command (or the url's scheme/host/
   port shape for http/sse/ws); a Windows `.cmd`/`.bat`/`.ps1` shim is
   read for the real interpreter it execs, with a note if that
   interpreter doesn't exist; a bounded `--version` probe of whatever
   resolved (node/python/uv/npx/uvx).
2. **port_tls** (http/sse/ws only) -- a bare TCP connect to the host:
   port, then a real TLS handshake for `https`/`wss`.
3. **handshake** -- the real connect (stdio spawn, or http/sse/ws),
   `initialize`, then `tools/list`, each its own evidence; a tools/list
   failure after a clean `initialize` is reported as its OWN step
   (`tools_list`), distinct from a hard connect/handshake failure. When
   the server does not connect, up to five of the last lines of its own
   log are included (masked as said above): a stdio server's stderr and
   Halo's own connect and transport error lines go to that log, so a
   crash's last lines are in the evidence and earlier ones are not.
   Since 3.6.0.46, in a folder you have not trusted, a `.mcp.json`
   server's `headersHelper` is not run for it, as a session there does
   not (before, the deep dive ran it): only its static headers are sent.
4. **env_diff** -- the actual child environment this server would run
   with, diffed against your shell: `${VAR}` references the config
   itself names that aren't set anywhere, and PATH entries your shell
   has that the child process doesn't -- names only, never a value.
5. **config_shape** -- the entry's own scope/file, missing required keys
   for its type, and any key this harness doesn't recognize.

The evidence block plus the server's (masked) config entry then go to
the session model (or `roles.judge` when one is configured) with a fixed
prompt asking for exactly ONE concrete fix, one of: a config edit (`key=
value`, or `env.NAME=value` for one env var), a missing package (the
exact install command), a wrong path (the exact correct one), a port/url
change, or an env var to set (the name only -- never a value, and never
set for you: add it to the server's own `env` block, or to your shell).
The proposal is always SHOWN; only a config-edit/path/url fix is ever
something halo can mechanically apply itself (an install command/env var
name is advisory -- run it yourself), and even that only happens on an
explicit yes: `--apply` on the CLI, or `A` in `/mcp` (`D` alone only
diagnoses and shows the proposal, never applies anything). After
applying, the server is re-tested; a fix that verifies healthy is
remembered by its failure signature (command + error kind + a
normalized stderr fingerprint) so the SAME failure on ANY server is
fixed automatically next time, with no model call and no fresh yes
needed -- announced in one line either way. `/mcp` shows a `D`eep dive/
`A`pply-fix action and each server's own last diagnosis (when, the
verdict, the fix proposed or applied) right in its row.

**Feeding it the owner's real failures from another box**: `halo doctor
--mcp deep --from <dir>` reads a captured corpus instead of probing a
live server (handy from the orchestrator's own machine, or any box
without the failing servers installed) -- it still proposes a fix, but
never applies one (there's nothing live to re-test against). Directory
layout, one name's worth of files all optional but at least one needed
per server:

```
<dir>/<name>.log            a copy of ~/.halo/mcp/<name>.log
<dir>/<name>.test.txt       captured output of `halo mcp test <name>`
                            (or `halo mcp list`/`halo mcp fix <name>`)
<dir>/<name>.config.json    that server's resolved entry (optional --
                            improves the fix proposal; omit if unsure)
<dir>/bugreport.txt         a full `halo bugreport` capture (optional --
                            its own "MCP servers:" block is read as a
                            fallback for any name with no .test.txt)
```

## Permission denials in print mode

`-p` has no interactive card -- an `ask`-category decision (per the mode
table in [ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md)) is
answered as a clean **deny**, naming what would have been asked and a
suggested rule, surfaced both as a tool_result the model sees and in the
`json` result object's `permission_denials` array. Two exceptions: the
mode table's ask of a TaskStop that names nothing running (since
3.6.0.43) or a background shell of the session (since 3.6.0.44) is
answered as an allow, and the call goes on as any allowed call (a pack's
policy and your own hooks still apply). One that names nothing stops
nothing, and the model gets the tool's own error; one that names a shell
stops it, or the tool answers that it had already ended; neither is
listed
([ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md#a-taskstop-that-names-nothing-running-36043),
[a background shell](ARCHITECTURE-permissions.md#a-taskstop-that-names-a-background-shell-36044)).
This is expected, not a bug: for an unattended
`-p` run, pass `--permission-mode auto` (allow everything except an
explicit deny/ask rule) or pre-authorize specific commands with
`--allowedTools`.

## Upstream errors by status/category

Every route retries a **retryable** failure up to `MAX_RETRIES` (5) times
with a doubling backoff (1s, 2s, 4s, 8s, 16s, or a provider's own
`Retry-After` header when present, capped at 300s total wait) before
surfacing it; `CONTEXT_WINDOW_EXCEEDED` is **never** retried (compaction
runs instead -- see `docs/ARCHITECTURE.md`), and a reasoning-replay bug
(this harness sending a malformed replay of its own) is never retried
either, since retrying wouldn't fix it.

| Category | Typical status | Meaning | What to do |
|---|---|---|---|
| `AUTH` | 401, 403 | a bad/expired key or token | Databricks: see `docs/DATABRICKS.md`'s status table; OpenRouter/Anthropic: check the key in your env file |
| `RATE_LIMIT` | 429 | too many requests | retried automatically; if it persists, the route/model is genuinely saturated |
| `CONTEXT_WINDOW_EXCEEDED` | 400 (overflow-shaped message) | the request is too large for the model's window | auto-compaction should have caught this first; `/compact` manually, or `/clear`/start a new session |
| `MALFORMED_RESPONSE` | 400 (anything else) | a bad request body -- usually a model/family whose quirks aren't yet in `model_table.json` | file it; include the model id and the exact error text |
| `PROVIDER_FAILURE` | 5xx, or a 404/other | the upstream itself failed, or (Databricks) a wrong path/endpoint name | retried automatically for 5xx; a 404 usually means a stale/incorrect endpoint name -- `halo models --refresh` |
| `EMPTY_RESPONSE` | 200 with no usable content | the model returned nothing usable | retried once automatically; persistent emptiness usually means the model/route itself is having an outage |

## DNS / connection failures (fail fast, 1.0.1)

A failure during the CONNECT phase itself -- unresolvable hostname
(DNS/`getaddrinfo`), connection refused, no route to host, or a hung/
black-holed resolver -- is a DIFFERENT class from the status-code table
above: it never rides the 1-2-4-8-16s retry ladder (phase 1 makes ONE
immediate retry with no delay, then surfaces it as terminal), and the
error message always names the host: `cannot resolve/reach <host> --
check the machine's network, DNS or VPN`. Bounded at 8 seconds
(`providers.http.open_upstream`'s own connect timeout, which now covers
DNS resolution too, not just the TCP handshake) -- before 1.0.1, an
unresolvable Databricks host could take upwards of 60 seconds to fail
(the OS resolver's own retry policy, completely unbounded from this
harness's side) on `-p`, a TUI turn, `init`'s own live pong, `models
--refresh`, `/models refresh`, and `doctor` alike. If you see this
message: check the VPN/network the host actually needs, not the model or
route -- retrying the same command won't help until connectivity itself is
fixed.

This fail-fast behavior is scoped to the CONNECT phase itself (H14c
fixpass finding 2) -- a failure AFTER the connection was already open (a
load balancer dropping a keep-alive, a mid-response reset while Databricks
queued the request) is a different, usually transient problem and rides
the ordinary 1-2-4-8-16s retry ladder instead, exactly like a 502 from the
upstream itself; it never shows the "cannot resolve/reach" wording above.

## `CERTIFICATE_VERIFY_FAILED` / TLS errors (1.0.1)

**"basic constraints of CA cert not marked critical"** -- seen fetching
models.dev or OpenRouter's catalog (`models --refresh`/`/models refresh`/
`init`), never Databricks (see why below): Python 3.13 turned on stricter
certificate verification (`ssl.VERIFY_X509_STRICT`) by default; a
network's TLS-inspecting proxy (common on a corporate VPN) re-signs
outside traffic with its own CA certificate, and some of those CA
certificates carry a technically-non-conformant (but universally accepted
by curl, browsers, Node, and Python before 3.13) certificate extension
that ONLY `X509_STRICT` rejects. Databricks itself is typically exempted
from that same inspection (which is why a live pong through it still
works when this fails) -- models.dev/OpenRouter are not. Fixed in 1.0.1:
every TLS context this harness builds (`providers.http.
default_tls_context`) clears `VERIFY_X509_STRICT` when the running
Python's `ssl` module has it at all, matching what every other HTTP client
on the same network already does -- nothing about certificate-chain or
hostname verification itself is weakened. A refresh that still fails this
way (an older, un-upgraded build) reports it as one line and keeps using
the vendored/cached catalog -- it's never fatal on its own. "Every TLS
context" genuinely means every one as of the H14c fixpass (finding 8):
WebFetch (its own `urllib.request.build_opener`) and MCP `http`/`sse`
servers (via `httpx`) were still on their own, unpatched default before
that -- the same error on a WebFetch call or an http/sse MCP server behind
the same inspecting proxy is fixed by the same build, no separate action
needed.

**"unable to get local issuer certificate"** -- a DIFFERENT problem: the
corporate CA itself isn't in this machine's trust store at all (not a
strictness issue). Export `HALO_CA_BUNDLE` (legacy `BRIDGE_CA_BUNDLE` still
honoured; `NODE_EXTRA_CA_CERTS`/`REQUESTS_CA_BUNDLE` are tried first if
set, then this one, first one present that loads wins) pointing at the
corporate CA's PEM file.

## `halo update` stops at `invalid peer certificate: UnknownIssuer`

The update runs `uv tool install --reinstall`, and uv checks the server's certificate against its
own bundled roots, not the system's. A network that re-signs traffic (a corporate proxy, a VPN) or
a CA that only the system store has fails that check with `invalid peer certificate:
UnknownIssuer`, and Halo's own Python TLS (above) is not involved. Halo 3.3.16.0 and later retry on
the system store by themselves and say so; an install older than that cannot update itself past
it. Repair it once with this line (`UV_SYSTEM_CERTS` is uv 0.11's name, `UV_NATIVE_TLS` the one
before it, so it works on every uv version):

```sh
UV_SYSTEM_CERTS=1 UV_NATIVE_TLS=1 uv tool install --reinstall git+https://github.com/roloVibes/Halo-Harness
```

```powershell
$env:UV_SYSTEM_CERTS='1'; $env:UV_NATIVE_TLS='1'; uv tool install --reinstall git+https://github.com/roloVibes/Halo-Harness
```

Append `@v<version>` to pin a release. Running the installer one-liner again does the same. If the CA
is in no store at all, this is the "unable to get local issuer certificate" case above.

## `Function tools with reasoning_effort are not supported for gpt-6-sol` (1.0.1)

The gpt-6 family's own chat-completions route 400s when `reasoning_effort`
(any value but `none`) is sent alongside `tools` -- fixed in 1.0.1:
Databricks endpoints named `databricks-gpt-6-{sol,luna,terra}` OR
`databricks-gpt-5-6-{sol,luna,terra}` (models.dev's real catalog naming --
the H14c fixpass, finding 12, added explicit `model_table.json` rows for
both shapes; the original hotfix's bare "gpt-6" substring check matched
neither an OpenRouter model that happens to have "gpt-6" in its name, nor,
accidentally, the real `-5-6-` Databricks shape) force
`reasoning_effort: "none"` whenever the request carries tools (tool-less
requests are unaffected; `/effort`/the status bar still show whatever
level you picked). An untabled Databricks OpenAI-family endpoint that hits
the IDENTICAL wording ("Function tool..." + "reasoning_effort") on a
different model name retries once with `reasoning_effort` set explicitly
to `none`; if that retry ALSO fails, a second, independent retry strips
the field entirely rather than giving up (the H14c fixpass, finding 10) --
if you still see this exact message after both retries, report the
endpoint name.

## GLM seems to pause (2.0.1)

GLM (`z-ai/glm-5*` on OpenRouter, `databricks-glm-*` on Databricks) can go
quiet for a long stretch -- the status bar spinner keeps ticking, nothing
streams, and a steer you type seems to queue up and sit there ("↳
steering…") instead of taking effect. This is the model's own THINKING
phase, not a hang: GLM sends response headers immediately but then holds
the connection open, silent -- no reasoning text, no ping -- until it has
something to say. Two things make this worse at higher effort:

- **The effort level that's actually running may not be what you picked.**
  Databricks GLM endpoints accept exactly `low`, `high`, `max` for
  `reasoning_effort` -- anything else (`medium`, `minimal`, `xhigh`,
  `none`) the GATEWAY itself silently coerces to `max`, its slowest,
  priciest setting, with no error at all. Before 2.0.1 the harness didn't
  know this and let `medium` (etc.) through unclamped, so `/effort medium`
  silently ran as `max` every turn. `/effort` (no argument) now shows the
  value THIS route will actually send -- e.g. `medium (sent as high on
  this route)` -- and `/status`/`/context` list it under "this route
  changed" whenever a shown value differs from what's sent; run `/effort
  low` for the fastest setting. See
  [MODELS-families.md](MODELS-families.md#databricks-glm-201-glm-briefmd) for the full clamp
  table (OpenRouter GLM keeps the seven real Z.ai levels, unaffected).
- **A steer sent during the silent phase now cuts in immediately** (2.0.1,
  `steer.restart_when_silent` in `~/.halo/config.json`, default on): when
  no content has streamed yet for the in-flight call, typing something
  aborts that call and resends it with your text appended right away,
  rather than waiting for GLM to finish thinking first -- the transcript
  shows `↳ steering (restarting the model call)` so you know nothing from
  the aborted call was lost. Set it to `false` to go back to the old
  "cuts at the next chunk" behavior if you'd rather GLM finish its current
  thought first. The same cut reaches a running sub-agent (main forwards a
  steer typed during an Agent batch into its live children); before 3.1.7.0
  that cut killed the child on Linux and waited for the provider's first
  byte on Windows -- a child that reads "done" with a traceback right after a
  steer is that bug, fixed in 3.1.7.0.

If the pause is still surprising with the above understood, `halo stats
--models --since 1d` (`--wide` for the full column set) shows TTFT p50/p95
and a count of calls that waited over 20s for their first token, per
model -- useful for telling "this is just how long GLM thinks at this
effort" from a genuinely stuck route.

## Nothing happens after I type: a permission card is waiting (1.0.1)

If the TUI seems to stop accepting input -- prompts you type appear to do
nothing, or only ever show up as a "↳ steering…" note -- check the status
bar first: a **"permission needed: 1 yes · 2 session · 3 always · 4 no"**
tag in the warning color means a `PermissionCard` is pending somewhere in
the transcript (possibly scrolled out of view before 1.0.1's auto-scroll
fix landed on your version; the tag ends "· 5 ask" when the card has a
suggested rule). Press `1`-`4` (or `5`) to answer it, or just type why
not and press Enter -- 1.0.1 makes free text answer a pending permission/
plan/question card directly (deny-with-feedback for a permission ask, keep-
planning for a plan card, "Other" for a question), rather than silently
steering the turn underneath it. A `/`-prefixed submission (typed, or a
`/` completion accepted with Enter) always runs that command instead,
whatever card is pending (the H14c fixpass, finding 14 -- it used to deny
the tool with "The user said: /whatever"); the card itself is untouched
either way, still waiting for a later plain-text answer. Switching to
`auto`/`bypassPermissions`/`dontAsk` (`Shift+Tab`) re-decides an already-
pending card through the real permission engine right away (finding 4) --
an explicit `ask:` rule still asks even under `auto`, and a card you're
already answering (pressed `4`, mid-feedback) is left alone, never auto-
resolved out from under you. If the bottom bar's own spinner/elapsed time
is still ticking, the turn itself is not frozen -- something is just
waiting on you specifically. `Ctrl+End` re-anchors the transcript to the
bottom if it stopped following new output, and answering a card that
scrolled the view away from the bottom (a tall card, on a short terminal)
now re-anchors it automatically too, as long as you were following before
the card appeared (finding 15). If `Ctrl+C` twice doesn't exit (or gets
stuck itself), `Ctrl+Q` force-quits on its OWN path: its end is armed at
the press, the session gets at most 2s for a clean shutdown, then the app
is asked to close. When the app does not close (a screen that no longer
answers), Halo ends itself about ten seconds after the press, through its
closing procedure, so what it started ends with it (3.6.0.18; it shares no
flag with `Ctrl+C`'s own quit path, so it still works even when THAT is the
thing that's stuck); Ctrl+Q also kills every background job
(`job_registry.kill_all()`) on its way, so a
backgrounded `!cmd`/Bash job never outlives the process either, win or
lose on the ordinary quit path. Run with `--debug` and send `bridge.log`
if none of this explains what you're seeing.

## Is it frozen? (2.0.1)

Short answer: if ANY of the pieces below are still changing, the model is
working (or the network is slow) -- nothing is actually stuck. A real
freeze (the whole app stops responding to keys too) is the separate,
rarer case covered next, in "The TUI seems hung".

- **The live phase line**, one per model call, directly above wherever
  the answer is about to stream in: `✻ Sending request to <model>…` until
  the connection is made, `✻ Thinking… (12 s, no tokens yet)` once
  headers arrive but nothing has streamed yet, `✻ Thinking… (18 s · 412
  reasoning tokens)` once reasoning starts arriving, `✻ Writing… (23 s ·
  1.2k tokens)` once the answer (or a tool call) starts streaming,
  `✻ Waiting for model… (3 s)` between a tool result and the next call.
  The elapsed seconds tick every second on their own, driven by a timer,
  not by whatever the model happens to send -- a number that stopped
  moving for well over 30 seconds is the real signal to look at twice (see
  the next bullet), not silence by itself. On completion it collapses to
  `✻ Thought for 18 s (412 tokens)` when there was any reasoning, or
  disappears entirely when there wasn't; Ctrl+O expands the full reasoning
  text back out from the collapsed summary.
- **After 30 seconds with no data at all**, the phase line adds
  ` · no data for 30 s, Esc interrupts, typing steers` (refreshed every 10
  seconds: 40 s, 50 s, ...) -- naming the two things you can actually do
  about it right there, rather than just making you wait and wonder.
- **The status bar's own right-hand cluster** mirrors the same liveness
  while a turn runs: `⠋ thinking 18 s · ↓412`, `⠙ writing 23 s · ↓1.2k`,
  `⠹ tool Bash 4 s`, `⠸ waiting 3 s` -- the spinner frame and the elapsed
  number both change at least once a second, so a frozen terminal (nothing
  in this cluster moving at all, keys doing nothing either) reads
  completely differently from a model that's just being slow. It returns
  to idle the moment the turn actually finishes.
- **A running tool card** shows its own elapsed seconds right in the
  header (`⏺ Bash(pytest -q) · 12 s`) -- Bash also streams its live output
  underneath; Grep/Glob/WebFetch/MCP/Agent calls at least get the counter.
- **A running sub-agent** gets a one-line live summary in the parent's own
  transcript: `agent reviewer · thinking 9 s · 3 tools` -- its own phase
  and tool count, updating the same way.
- Tips cycle through the empty input box's placeholder (`/tips` lists them
  all) -- if even THAT has stopped changing after 15+ idle seconds with
  nothing typed and no turn running, something is more seriously wrong;
  see the next section.

If every one of these has been genuinely frozen -- not just slow -- for
more than about 15 seconds (no spinner movement, Ctrl+C/Ctrl+Q also doing
nothing), that's a real hang, not a slow model; see the next section.

## The TUI seems hung (1.0.1 part 2)

If the whole app stops responding -- no spinner movement, Ctrl+C/Ctrl+Q
both seem to do nothing for a few seconds -- a background watchdog thread
(independent of the UI's own event loop, so it keeps working even when
THAT is what's stuck) is already writing diagnostics for you: once the UI
thread's own heartbeat (bumped every second by the status bar's spinner
timer) goes stale for more than 15s, it dumps every thread's stack, the
named background-worker list, and the active screen to
**`~/.halo/hang-<UTC-timestamp>.log`** (one line also lands in
`bridge.log` naming the exact path), at most once a minute for as long as
the stall continues. Send that file along with a bug report -- the thread
stacks almost always show exactly which call is stuck (a lock shared with
the session thread, an unbounded wait, a subprocess with no timeout). On
POSIX, sending the process `SIGUSR1` (`kill -USR1 <pid>`) dumps the same
diagnostics on demand, without waiting for the 15s threshold at all. Run
with `--debug` for finer-grained tracing leading up to a hang -- every key
press (with the focused widget and active screen), window focus/blur, and
the start/finish/cancel of every named background worker all land in
`bridge.log`, so you can usually see the LAST thing that happened before
things went quiet.

## The starting permission mode isn't what I expected (1.0.1)

`halo doctor` prints the effective starting permission mode and
which layer decided it (`Permission mode: ... (source: ...)`). Precedence,
highest first: `--dangerously-skip-permissions` > `--permission-mode` (this
run's own flag) > `~/.halo/config.json`'s `permission_mode` (set
once via `halo init`'s own "Default permission mode" step, or
`halo config set permission_mode auto`) > `settings.json`'s
`permissions.defaultMode` > the hardcoded `default`. If you want every
session on this box to start in `auto` (never Claude Code's own `default`,
which asks before touching anything outside the working directory), either
re-run `halo init` or `halo config set permission_mode auto`
directly -- this never touches `~/.claude/settings.json`.

As of the H14c fixpass (finding 9), re-running `init` with `--yes` or
cancelling (Esc) out of its own permission-mode/default-model pickers
never overwrites a value already set -- it used to force `permission_mode`
to `auto` on every `--yes`/non-interactive run, and Esc at either picker
could write the literal `"default"`/an arbitrary other-provider's model
over whatever was actually configured. A fresh box with nothing chosen now
writes nothing for `permission_mode` (so `settings.json`'s own
`permissions.defaultMode` keeps working); `model` only ever falls back to
a guess when there is truly no existing value yet.

## A shortcut does nothing on macOS

- **Cmd+E (or any other Cmd+ chord) does nothing** -- a terminal app owns
  every Cmd shortcut itself; it never reaches halo (or any other program
  running inside it) at all. Use the Ctrl+ form instead (Ctrl+E for the
  prompt-draft editor, etc.) -- see the F1 help for the full list.
- **Ctrl+E (or another shortcut) still does nothing with the Ctrl+ form**
  -- first confirm whether halo receives the keystroke AT ALL: run
  `/keys` and press it. If nothing shows up there either, your terminal
  is eating it before halo ever sees it; if it DOES show up (or Ctrl+E's
  own action fires), halo is receiving it fine and the problem is
  elsewhere. `halo doctor` also prints `TERM_PROGRAM`/`TERM` (the
  `terminal_program` line) so you can tell which terminal app halo thinks
  it's running under.
- **VS Code's own integrated terminal specifically** -- it intercepts a
  number of chords (Ctrl+E included) before they ever reach the program
  running inside it. `halo doctor` detects `TERM_PROGRAM=vscode` and
  prints both of the following; add either one to your User Settings
  (JSON) (Cmd+Shift+P -> "Preferences: Open User Settings (JSON)"):
  - `"terminal.integrated.sendKeybindingsToShell": true` -- the blanket
    fix, forwards keybindings to the shell/program in general.
  - `"terminal.integrated.commandsToSkipShell": ["-<command owning
    ctrl+e>"]` -- releases just that one key instead of every
    keybinding; find the exact command id in Keyboard Shortcuts
    (Cmd+K Cmd+S), search `ctrl+e`.
  Either way, re-check with `/keys` afterward to confirm halo now
  receives it.
- **iTerm2 (or another terminal with its own profile key mappings)** --
  check Preferences -> Profiles -> Keys for a mapping that swallows the
  chord before halo's own terminal input ever sees it; remove or
  reassign it there.
- **No keyboard shortcut at all for a command that has a slash-command
  twin** -- `/editor` opens the prompt draft in `$VISUAL`/`$EDITOR`
  exactly like Ctrl+E (useful when a terminal never delivers that chord
  at all, since typing a command always works); `$EDITOR`/`$VISUAL` unset
  shows a toast either way (`doctor`'s own `editor` line names the fix).

## Windows specifics

- **`--file <path>` on a path that doesn't exist prints "looks like Claude
  Code's file_id:relative_path cloud-resource form" instead of a plain "not
  a file" message** -- a Windows absolute path (`C:\...`) and Claude Code's
  cloud-file shape (`file_id:relative_path`) both contain a `:`; a real,
  existing local file is always checked first and always wins, but a
  *missing* file falls through to the ambiguous-shape check. Fix: double-check
  the path, or use a `--cwd`-relative path instead of an absolute one.
- **Random `[<35;72;18M` or `8;17M` text types itself into the chat box
  while the mouse moves, mostly right after launch** -- the terminal's SGR
  mouse reports, or their tails, reaching the prompt as text. Cause:
  Textual's parser gives up on an escape sequence 100 ms after its last
  character, and a report that straddles two reads of the console while
  the main thread is busy (startup) is fed as `ESC` and then its tail as
  typed text; a console whose input mode flips mid-report (a child
  process that inherits it) hands over the tail alone. Fixed in 3.0.2.0
  (`tui/win32_input.py`: an incomplete trailing sequence is held until the
  rest arrives, a batch of orphaned tails is dropped); the prompt also
  strips any fragment that still arrives, and `Ctrl+U` clears the box.
  3.1.3.0: a held report head waits up to two seconds for its tail (a
  quiet console used to release it after 30 ms, and the parser typed it)
  and is dropped, never typed. If it persists, run with
  `HALO_INPUT_TRACE=<file>`, move the mouse, and send the file along with
  which terminal you run Halo in (Windows Terminal,
  conhost, VS Code, another app's terminal pane).
- **`--file`/`--add-dir`/`--mcp-config`/`--betas` swallow the prompt that
  follows them** -- these flags are `nargs="+"` (they accept more than one
  value) and will keep consuming bare words until the next flag; put
  `PROMPT` *before* any of them, or use `--` to separate.
- **The Bash tool doesn't work at all** -- Git for Windows isn't installed,
  or `CLAUDE_CODE_GIT_BASH_PATH` points somewhere wrong; `doctor` reports
  this as `[MISSING]` (not a soft warning) since the Bash tool, every
  `command`-type hook, and `` !`cmd` `` pre-execution all need it.
- **A copy doesn't reach the clipboard in a plain `cmd.exe`/PowerShell
  window** (2.0.1, W4c) -- OSC 52 (the primary mechanism everywhere else)
  is only relayed by Windows Terminal, which sets `WT_SESSION`; a bare
  `conhost.exe` console host (not inside Windows Terminal) doesn't relay it
  at all, so halo skips that write there and uses `clip.exe` (bundled with
  Windows) instead -- `doctor`'s "Clipboard backend" line names exactly
  which of the two is active. Either way the copy still happens; open the
  same session in Windows Terminal if you specifically want the OSC 52
  path (works over SSH/tmux too).

## Studio has stopped

The Studio page shows **Studio has stopped** and asks nothing more when its Studio has gone: the Halo that started it
closed (Studio closes with the launch that started it, 3.6.0.0 R10:
[PROCESSES.md](PROCESSES.md#studio-belongs-to-the-launch-that-started-it)), `halo studio --stop` ended it, or nothing
has answered on its port for 120 s (it was ended hard). A shorter silence (an SSH forward re-made, a paused machine) is
waited out: the page reconnects by itself. To go on, start Studio again (`halo studio`, or `halo` and `/studio`) and open
the address it prints; **Try this address again** reloads the page once a Studio serves there. If a Studio you did not
close keeps going away, `halo ps` lists what runs for this home and who owns it.

## `halo start` failed: read the log

`halo start` (the first-run pack, 3.4.0.0) ends a step that hit an unexpected error with one line and the path of a log
holding the traceback, `~/.halo/start/<yyyy-mm-dd>/<run>-error.log`; [the pack's README](../halo_harness/templates/packs/first-run/README.md).

## Resetting caches

Every cache under `~/.halo/` is safe to delete and will be rebuilt
on next use: `models.json`/`dbx-endpoints.json`/`models-dev.json`/
`ant-models.json` (re-fetched by `halo models --refresh`),
`stats-cache.json` (re-derived from the session logs themselves, nothing
is lost), `mcp/tools-cache/*.json` (a lazy server just reconnects for real
on next use instead of using a cached tool list).

## Where logs live

- **Session transcripts**: `~/.halo/sessions/<project-slug>/<id>.jsonl`
  (`halo export`/`/export` reads these; `halo stats`/`/stats`
  aggregates them).
- **A running commentary of model/tool calls**: `--verbose` (print mode,
  stderr) or `Ctrl+O` (TUI, expands every tool card and shows reasoning).
- **The older proxy mode's own log**: `~/.claude-bridge/bridge.log`
  (`halo proxy` only -- redacted, rotated at 2 MB).
- **`-d`/`--debug`** (or `--debug-file PATH`): real DEBUG-level file
  logging for the whole run, TUI or print mode -- default
  `~/.halo/bridge.log` (secrets redacted by the same
  `RedactingFormatter` every route uses). In the TUI this also turns on
  per-key/focus/worker-lifecycle tracing (see "The TUI seems hung" above);
  `--verbose` is a separate, UI-only "expand every tool card" toggle
  (`Ctrl+O`), not a logging level.
- **A stuck/hung TUI**: `~/.halo/hang-<UTC-timestamp>.log` -- see
  "The TUI seems hung" above.
- **A failed `halo start`** (the first-run pack): `~/.halo/start/<yyyy-mm-dd>/<run or start>-error.log`
  -- see "`halo start` failed: read the log" above.
