# Security

## Reporting an issue

Use this repository's issue tracker on GitHub. For anything that gives an
attacker a head start, open the issue with a one-line summary only ("security:
<area>"), no exploit detail, and ask for a private channel there; or use the
repository's private vulnerability reporting (Security tab, "Report a
vulnerability"; it is on since 2026-12-28). Include `halo --version`, the
platform and the smallest steps that show it.

## Supported versions

The newest release is the supported one; fixes land there, not in older
lines. Versions before 3.6.0.46 have known security problems that are fixed
in 3.6.0.46 ("3.6.0.46: the security pass" below names them): update with
`halo update` (`halo --version` says which you run).

## What Halo protects against

- Provider keys leaking into tool children, exports made with `--sanitize`,
  bug reports and logs: keys are stripped from the environment of Bash, hooks
  and status lines, and `redact.py` redacts known key shapes (best-effort).
- Your own deny, ask and allow rules: they are evaluated in every mode and
  deny always wins; auto mode with no rules allows everything by design.
- A repository's own git config that names a program (`core.fsmonitor` set
  to one, a diff or filter driver; `git lfs install --local` writes one), or a
  `post-index-change` hook in its hooks folder: since 3.6.0.46 no git command
  there counts as one that only reads, so it is asked in default and
  acceptEdits and refused in plan and dontAsk, and an allow rule such as
  `Bash(git status:*)` allows it outside plan. A key git uses only to reach a
  remote (`core.sshCommand`, `credential.helper`) counts for `git ls-remote`
  and for `git remote show` without `-n` there, and in a partial clone for
  every git command. What this leaves open is in
  [KNOWN-LIMITS.md](docs/KNOWN-LIMITS.md#security).
- Edited `.mcp.json` entries after an approval given in Halo (those are
  keyed by the entry's hash and the project folder it was approved in; an
  approval by name is not, see the next section) and untrusted
  project settings (`env`, `hooks`, `disableAllHooks`, `plansDirectory`,
  `permissions.allow` and `permissions.defaultMode` are dropped from an
  untrusted folder, as are a project team template's `mode` and allow rules).
  Since 3.6.0.46 an untrusted folder's `enabledPlugins` may only switch a
  plugin off: its `true` entries and its list form are dropped.
- A project folder's own git config when Halo runs git by itself (3.6.0.46):
  the session's environment block and project details, the shadow around
  each Bash command, a worktree for `-w` or `isolation: worktree`, `/review`,
  a workflow's check for changes, an outcome's line counts and the branch in
  the terminal's status bar. Halo turns off `core.fsmonitor`,
  `log.showSignature` and git's transports for that git, so it fetches
  nothing (a filter program your own git config names, such as Git LFS,
  still runs). In a folder you have not trusted
  ([docs/CONFIG.md](docs/CONFIG.md#settingsjson-precedence)) it also runs none
  of the filters and diff converters (`textconv`) that the folder's own git
  config names, nor those of its submodules (the ones its index records,
  listed in `.gitmodules` or not), nor the hooks in its `.git/hooks` or in a
  hooks folder its config chose. A trusted folder keeps them, and so does a
  worktree that `git worktree add` made of a trusted repository. Try it's
  throwaway copy (an agent's or a workflow's) is made the same way in a
  folder you have not trusted, and with plain git in one you trusted. The
  update check runs `git ls-remote` in an empty folder of Halo's own
  (`~/.halo/run/git-empty`), outside any repository. Less of this applies
  with an older git ([docs/KNOWN-LIMITS.md](docs/KNOWN-LIMITS.md#security)).
- A stranger on Signal, a swapped phone, a replayed or delayed command, and
  another local account reaching the control sockets (see below).

The 2.0.10 review lists where each of these is still incomplete.
## What it does not protect against

- Anything running as your account: it reads every file Halo writes and
  every control socket. Bash, hooks, plugins and MCP servers run as you,
  unconfined.
- A model acting on instructions it finds in content it reads: Halo applies
  your rules and does not judge commands.
- A compromised provider, gateway, Signal account, phone or computer; secrets
  sit in plain files (no OS keyring in this release).
- A pack you grant `studio-script`, `studio-routes`, `doctor`, `services`, `hooks`, `setup-check` (3.6.0.46) or
  `cli:<verb>`: its code runs with your power (inside Studio's page as Studio, or inside halo with your rights and
  Halo's keys). Each grant says so in
  one line, and a pack Halo does not ship gets one only on your explicit yes (3.4.1.2).
- A `.mcp.json` entry that is approved by name: a name in `enabledMcpjsonServers`, or `enableAllProjectMcpServers` (in
  the folder's own entry in `~/.claude.json`, or in a settings file in a trusted folder), approves whatever command
  the entry of that name holds, also after the entry was edited, for example by a `git pull`. To be asked again
  after every change, take the name off that list and approve the server in Halo (`/mcp`).
- A fetch of an address on this computer or on your network: WebFetch and the Browser tool check an address's scheme,
  not where it leads ([docs/KNOWN-LIMITS.md](docs/KNOWN-LIMITS.md#security)).
- A release that was replaced at its source: an install or an update from git is compared with no checksum and no
  signature, Halo's tags are not signed, and the tool that builds the package is not pinned
  ([docs/KNOWN-LIMITS.md](docs/KNOWN-LIMITS.md#security)).

## Remote control (2.0.9) in five lines

1. Since 3.0.5.0 every session opens its control socket (`control.enabled`;
   `--private` or `/private on` for one that should not); it is a Unix
   socket (mode 0600, directory 0700) or Windows loopback TCP plus a random
   token, never a network address. The phone bridge is a pack, off until
   you install and enable it (3.3.13.0: the signal pack); `remote.enabled`
   stops every transport.
2. The signal pack answers nobody it has not paired: a six-word phrase made
   on the computer, texted once from the phone, pinned on its ACI with the
   safety number recorded; a changed safety number blocks it.
3. Per-command signing (`#<counter>:<mac>`, HMAC, rising counter, 5-minute
   window) is per phone and off by default (the Signal session authenticates
   the channel); turn it on for a shared phone (`/signal sign on <n>`).
4. A paired phone can do everything the keyboard can, including answering
   permission cards: treat it like the keyboard. Unpair a lost phone with
   `/signal unpair <n>`.
5. Full threat model, layer by layer: the signal pack's README
   (`halo_harness/templates/packs/signal/README.md`); the socket: [docs/REMOTE.md](docs/REMOTE.md).

## What listens on your network, and when

Studio listens on this machine only (loopback). Four things listen on the network, and each only after you
start it:

1. **`halo host serve`** (port 7431): the model-free monitor of this machine's model servers, for paired Halo
   peers only; offline mode refuses it, and `halo host stop` ends it. A peer pairs only with a one-time six-word
   code (`halo host pair`, one peer, ten minutes); the pair key comes from a code-authenticated key exchange,
   every request is HMAC-signed, and TLS is pinned to the host's certificate fingerprint when `cryptography` is
   installed (else, or with `--no-tls`, signed plain HTTP).
2. A paired peer holds `view` only. More (`control`, `manage`) is given peer by peer with
   `halo host grant <peer> <grant>` and taken back with `halo host revoke <peer> <grant>`; this machine's
   `host.allow_control` caps every grant (`none`: view only; `ask`, the default: each acting request waits for
   you in `halo host pending`; `all`). No grant runs a shell; every request leaves an audit line.
3. **`halo host rpc on`** starts llama.cpp's rpc-server for a pool on this machine's LAN address. It has no
   authentication: a trusted LAN only. `halo host rpc off` stops it.
4. **`halo local serve --runtime <engine> --lan`** serves one model on every address, behind a key Halo makes;
   without `--lan` it serves loopback only.
   The key, the prompts and the replies travel as plain HTTP, and so does the host's list that hands the key to
   paired peers when `halo host` runs without TLS: someone who can watch this network's traffic can read them and
   then use the server. A trusted network only.
5. **The pool's controller** (`halo local serve --pool <model>`, the Pool page's Warm) runs llama-server on this
   machine's LAN address, behind a key Halo makes at each Warm; `halo pool stop` stops it. Its key, prompts and
   replies travel as plain HTTP too.

A llama.cpp, MLX or FreeToken server that Halo starts without `--lan` (`halo local serve`, a model served from the
Local page) listens on this machine only and has no key: other programs and other accounts on this machine can send
it prompts, and so can a web page in your browser where the browser lets pages reach this machine's own addresses.
What such a page can read back depends on the server's build and was not checked. Stop the server when you are not
using it (`halo local stop <id>`).

Details: [docs/HOST.md](docs/HOST.md), [docs/COMMANDS-local-servers.md](docs/COMMANDS-local-servers.md). Fleet,
and its hub, left Halo in 3.5.0.0.

## 3.4.1.2: the engine, a hub's files and what you share

- A folder you have not trusted cannot replace a shipped square, lineup or bio with its own `.halo/` files, and a
  project file never takes a shipped or pack name; a test command a project file wrote is decided as a Bash call;
  `Workflow` lanes run in your session's mode. Its CLAUDE.md imports only from inside the folder, and nothing under
  `~/.claude` but `*.md` is ever imported.
- A mode change never answers a pack's, a hook's or an untrusted skill's card, and reaches running sub-agents; the
  Read / Edit deny rules cover more shell readers and writers.
- A fleet member takes only what its part may read from a hub, never a configuration file, and a mission folder is
  never trusted. On Windows Halo never runs a program from the current folder by its bare name.
- The session export, the report card, the bug report and Record's page pass one redaction (keys, paths, user and
  machine names, any spelling: docs/PRIVACY.md).

## Where keys live and who can read them

| What | Where | Readable by |
|---|---|---|
| Provider keys | `~/.config/halo/env` (0600, dir 0700) | your account, root |
| Signal signing secrets, signal-cli keys, registration PIN | the signal pack's data folder `~/.halo/packs/.data/signal/` (files 0600; `~/.halo/remote/` before 3.3.13.0) | your account, root |
| MCP OAuth tokens | `~/.halo/mcp/oauth/*.json` (0700 / 0600) | your account, root |
| Host pair keys | `~/.halo/fleet/keys/` (peer), `<state>/host/peers.json` (host), both 0600 | your account, root |
| Settings, prompt history | `~/.halo/config.json`, `history.jsonl` (0600) | your account, root |
| Session transcripts, edit snapshots, logs | `~/.halo/sessions/`, `bridge.log` | your account, root. Linux and macOS: Halo makes these files 0600 and their folders 0700; each `halo` start and each `halo -p` run sets `~/.halo` to 0700, the first one also takes other accounts' access from everything already in it, and `halo doctor` does that again. Windows: they keep your profile folder's permissions |
| A kept job's environment, provider keys included (Windows only, and only when Halo runs inside a job object that keeps its children: `halo --bg`, `halo host serve`, a server started with `--keep`) | `%TEMP%\halo-kept-*\spec.json`, for the seconds the start takes; the helper deletes it when it has read it. One left by a Halo that was ended during the start is removed by the next such start once it is ten minutes old | whoever can read your temp folder: by default your account and administrators |

## 3.4.1.2: the security pass

A review of v3.4.1.1 (2026-11-12) by three read-only reviewers; every finding fixed in 3.4.1.2 has its pinning test.
Studio: every write needs the owner's own page (a pack's page reaches only its own routes, and the handlers that type
into a session, answer its cards or change what runs check again); the owner's salt goes only to a page you opened
yourself, and the proof is kept out of reach of other scripts on the page; a clip's browser never holds the running
Studio's key and opens no DevTools port on Linux and macOS. Packs: a bare id never resolves to a folder of the current
directory or a source that shadows a shipped pack; every grant says what it gives, and the ones that run a pack's code
need your explicit yes for a pack Halo does not ship. Supply chain: `halo update` and the installers stop when the
dependency lock cannot be fetched; the CI workflow takes a dispatch input as data. The speech servers refuse other
Host names and browser Origins; a host's engine offer carries only the engine's own key. Not done in this release: a
real fence for a pack's page script (a sandboxed frame; the design is the roadmap's "Pack trust" item) -- until then
`studio-script` is Studio's own power.

## 3.6.0.46: the security pass

A review of v3.6.0.45 (2026-12-28), with GitHub's code scanning switched on that day, found 7 high and 8 medium faults
and 21 low ones. Each high and medium finding of a reviewer was confirmed by a second reader who was told to refute
it; one medium fault is a code scanning alert, read in the code. 3.6.0.46 fixes the fifteen and eleven of the low
ones; the other ten low ones are written down on [docs/KNOWN-LIMITS.md](docs/KNOWN-LIMITS.md#security). A second
review then tried to get past the joined fixes: for six areas by running attempts against the code, for three (which
git commands count as ones that only read, the git Halo runs by itself, and the approval of a project's MCP servers)
by reading the code and calling its deciding functions directly. It found ways around several of the fixes and like
faults beside them. What of that is fixed
is in the lines below; what is left is on the limits page. The fixes made after that second review were not reviewed
again: each came with a test written before it. Reading their results, and comparing Halo's decisions for made-up Bash
lines with 3.6.0.45's, led to more fixes of the same kind, each with a test written before it and none reviewed again:
what an allow rule covers in a Bash line, where a Bash command writes when Halo cannot place the target, and `git
remote -v` before a subcommand. After those came, in the same way: what an allow rule covers in a PowerShell line, the
rule the ask card saves, which commands of a PowerShell line a deny, ask, Read or Edit rule meets, and a method call
in a PowerShell command's arguments. The PowerShell readings were held against the parser of Windows PowerShell 5.1
only. On this version's code the comparison covers 60,134 made-up Bash texts (three seeds), each holding one `touch`
and decided nine times by both versions: under a deny rule `Bash(touch:*)`, under no rule and under an allow rule
`Bash(echo:*)`, in `default`, `plan` and `auto`. 219 of the texts are decided more loosely than in 3.6.0.45 in at
least one of the nine, and 24,937 others more strictly; run in bash 5.2 on Windows (Git Bash) and on Linux, none of
the 219 ran its `touch`. A list of everyday lines (219 Bash, 64 PowerShell) is decided as in 3.6.0.45 except four of
the PowerShell lines, each a pipeline under an allow rule for its first command only.

Each line is what 3.6.0.46 does; what 3.6.0.45 did is in [CHANGELOG.md](CHANGELOG.md). A line ends with the test
modules that hold it, where it names any.

**Rules, and how Halo reads a shell line.**

- A Bash line is cut into its commands as bash cuts it: a stray `{`, a `{` inside a word, a `$'..'` quote or an
  apostrophe in a `#` comment no longer hides the commands after it, and a command word split by a backslash and a
  line break, or written right after a backquote, meets deny and ask rules as the command bash runs
  (`tests/test_security_round7_reader.py`).
- A PowerShell command word written with PowerShell's escape character or with quotes inside it (``R`emove-Item``,
  `G"et"-Content`, `r'm'`) is read as PowerShell reads it, and a command in a double-quoted string's `$( )`, or behind
  curly quotes or a comment, is held against the same deny, ask, Read and Edit rules
  (`tests/test_security_round7_powershell.py`).
- `git ls-remote --upload-pack` and `--exec`, `git grep --open-files-in-pager` abbreviated or as `O` in a word of
  short flags, and `git stash list` or `show` with `--output=`, `--ext-diff` or `-O` no longer count as commands that
  only read (`tests/test_security_round7_git.py`).
- `git reflog expire`, `delete` and `drop`, and `gh auth status -t` and `--show-token`, no longer count as commands
  that only read (`tests/test_security_round7_git.py`).
- A path in a Bash command is read as the shell opens it: `~name/x`, and on Windows Git Bash's `/c/x`,
  `/cygdrive/c/x`, `/proc/cygdrive/c/x`, `/proc/self/root/c/x`, `/tmp/../c/x` and a `..` climb that reaches Git Bash's
  own `/`; `~-/x`, `~1/x` and a reader's relative word after a `cd` Halo cannot follow meet every Read rule, a glob
  Halo cannot list as bash does is held by the folder before its pattern, and a `//c/x/**` rule is one for `C:/x/**`
  (`tests/test_security_round7_paths.py`).
- A Browser open, read or screenshot of a `file:` address is also decided as a Read of that file, the stricter answer
  winning (on Windows after its `%` escapes are decoded; one Halo cannot place as a path of this computer is refused
  by any Read deny rule and asked about under a Read ask rule); another scheme than http, https and `file:` is decided
  as a change; a `domain:` rule matches http and https addresses only, none with a `\` in its host part
  (`tests/test_browser_tool.py`, `tests/test_security_round7_paths.py`).
- No git command counts as one that only reads in a repository whose own config names a program or includes another
  file, or whose hooks folder holds `post-index-change`, nor after a `cd` Halo cannot follow, after `BROWSER=`,
  `GH_CONFIG_DIR=`, `XDG_CONFIG_HOME=` and four other such words (gh commands too), or with a `$'..'` quote (gh and
  find too); `git ls-remote` and `git remote show` without `-n` do not where the config sets a key git uses only to
  reach a remote, and in a partial clone no git command does; in acceptEdits an edit under `.git`, and a `cp`, `mv`,
  `rm`, `touch`, `mkdir` or `rmdir` into it, is asked (`tests/test_security_round7_git.py`,
  `tests/test_review3_c4.py`).
- An allow rule allows a Bash line only when every command of it is allowed by an allow rule or only reads: the
  commands inside `$( )`, backquotes and `<( )`, in the text of an unquoted here-document and on the line after a
  here-document's end word too; a bare `Bash` rule, `auto` and `bypassPermissions` decide as before
  (`tests/test_security_round7_reader.py`, `tests/test_security_round4.py`).
- A deny or ask rule meets a command after a `case` pattern's `)` inside `$( )` and one on the lines after an array
  that opens a here-document (`tests/test_security_round7_reader.py`).
- A Bash write target that still holds a `$VAR` Halo cannot resolve, a `$( )` or a backquote meets every Edit deny
  rule and, for a workflow run's command consent, every Edit ask rule; a write target with glob characters is
  expanded, and each file it names is held against your Edit rules (`tests/test_security_round7_paths.py`).
- `git remote -v` or `--verbose` followed by a subcommand is read as that subcommand: `git remote -v set-url`, `add`,
  `remove`, `rename`, `prune` and `update` do not count as commands that only read
  (`tests/test_security_round7_git.py`).
- An allow rule allows a PowerShell line only when every command of it is allowed by an allow rule or is an expression
  that runs no command: each statement and pipeline element, and the commands inside `( )`, `$( )`, `@( )`, a script
  block and a double-quoted string's `$( )`; a line Halo cannot read for this is asked. An exact rule that names the
  whole line and a bare `PowerShell` rule allow as in 3.6.0.45; a rule with a `*` of its own is held against each
  command (`tests/test_security_round7_powershell.py`).
- A deny or ask rule on a PowerShell command, and the Read and Edit path rules, meet each command PowerShell runs as a
  statement of its own (after a keyword's block or condition, a lone carriage return, a line with `--%`) and the
  command an assignment, a hashtable entry, a `foreach` or a `return`, `throw` or `exit` runs
  (`tests/test_security_round7_powershell.py`).
- An allow rule for a PowerShell command does not cover a method call in the command's arguments: such a line is asked
  (`tests/test_security_round7_powershell.py`).
- The ask card's "Yes, always" saves a rule for every command of the line that needs one, and for a PowerShell line
  that cmdlet rules cannot cover one exact rule where the card can save it; an exact rule for a whole Bash line of one
  command allows it as in 3.6.0.45 (`tests/test_security_round7_reader.py`,
  `tests/test_security_round7_powershell.py`).

**The git Halo runs by itself, and worktrees.**

- The update check's `git ls-remote` runs in an empty folder of Halo's own with GIT_CEILING_DIRECTORIES at its parent,
  so the working folder's git config no longer applies to it (`tests/test_update.py`).
- Halo's own git in the project folder (environment block, Bash shadow, worktrees for `-w` and `isolation: worktree`,
  /review, a session's project details, a workflow's change check, outcome line counts, the status bar's branch) runs
  with `core.fsmonitor`, `log.showSignature` and git's transports off; in a folder you have not trusted it also runs
  none of the folder's own filters, diff converters or hooks (`tests/test_security_round6b.py`).
- Try it's throwaway copy, in a folder you have not trusted, is made and removed with the same git as Halo's other
  worktrees, so the folder's fsmonitor, filters and `post-checkout` hook do not run
  (`tests/test_security_round7_owngit.py`).
- Halo's own git takes a folder's submodules from its index's gitlinks, not only from `.gitmodules`; past 64
  submodules or after a failed read its status and diff go into none of them, a diff gets `--submodule=short` where a
  converter is named, and when the folder's own config cannot be read the call is not made
  (`tests/test_security_round7_submodules.py`).
- A folder counts as a worktree of a trusted repository (for the settings' MCP name list and for Halo's own git) only
  when its record sits in that repository's `.git/worktrees` and names its `.git` file; a record the folder carries
  itself, or a `.git` that is a link, does not count (`tests/test_security_round7_worktree.py`).
- The MCP deep dive (`halo doctor --mcp deep`, `/mcp` D and A) builds its probe with the folder's trust, so a
  `.mcp.json` server's `headersHelper` is not run in a folder you have not trusted
  (`tests/test_security_round7_worktree.py`).

**Commands and skills.**

- A typed `/command` or `/skill` is expanded once: a `` !`cmd` `` in what its own pre-run commands printed, or in an
  MCP prompt's text, goes to the model as text and is not run.
- A project's `.claude/commands` command or a plugin's, in a folder you have not trusted, gets no grant from its
  `allowed-tools`, and its pre-run commands are decided like any Bash call; your own `~/.claude/commands` keep theirs.
- The model's `Skill` call to an untrusted skill shows every pre-run command on its card, read-only ones too, in
  default, acceptEdits and plan mode, and dontAsk refuses it; the commands are found before any `${CLAUDE_...}` value
  is filled in.
- A running pack's skills and prompt commands get the `Bash`, `BashOutput`, `PowerShell` and `TaskStop` entries of
  their `allowed-tools` only while the pack holds the `bash` grant, and in a folder you have not trusted none of their
  entries.
- A project's skill that is a link to one of yours counts as the project's, and a skill of a parent folder's
  `.claude/skills` needs that folder trusted too (`tests/test_security_round7_skills.py`).
- A `${CLAUDE_...}` value holding anything but letters, digits, spaces and `_ . / : @ % + = , ~ -` is not filled into
  a pre-run command, which then does not run; a plugin's folder path like that reaches a shell hook through
  `CLAUDE_PLUGIN_ROOT`, not its command text (`tests/test_security_round7_skills.py`).

**Packs, plugins, settings and MCP servers.**

- A Setup check of a pack Halo does not ship runs its program only once you grant `setup-check` (naming it, or the
  explicit yes of `--grant-all`); before, enabling the pack was enough. `halo pack test`, a command for a pack's
  author, still runs it without the grant ([docs/KNOWN-LIMITS.md](docs/KNOWN-LIMITS.md#security)).
- A repo's `.halo/packs/<id>` is not used in place of a pack of yours that you enabled; doctor names the repo's copy
  as not used.
- In a folder you have not trusted, the repo's `enabledPlugins` may only switch a plugin off (its `true` entries and
  its list form are dropped), and `halo doctor --mcp deep` and `halo worktree rm` read the folder's trust as a session
  does (`tests/test_security_round7_settings.py`).
- A Claude Code plugin's or a pack's MCP server reached by a url expands `${VAR}` without the provider keys Halo knows
  and without the variables named in Halo's key file.
- `halo mcp list` and `halo mcp get` show as `<redacted>`, in a stdio server's args, the value after a flag whose
  name ends in a secret word (camelCase and `/flag` spellings included; not a value that is an arg of its own and
  starts with `-`), the value of an `-e`/`--env NAME=value` pair, each value in a url's query or fragment, the value
  (8 characters or more) of a secret-named variable of the environment Halo runs with and the key shapes Halo knows
  (`tests/test_security_round7_settings.py`). Any other arg prints as written, a value after `-t` for one
  ([docs/KNOWN-LIMITS.md](docs/KNOWN-LIMITS.md#security)).
- A settings file's `enabledMcpjsonServers` and `enableAllProjectMcpServers` approve a project's `.mcp.json` server
  only in a folder you have trusted or in a git worktree of a trusted repository; `halo mcp list`, `get`, `test` and
  `fix`, `halo doctor --mcp deep` and `D` and `A` in `/mcp` read the folder's trust and start no server that waits for
  approval (`tests/test_security_round6g.py`).
- `halo mcp add` creates a new `~/.claude.json` readable by its owner only on Linux and macOS; an existing file keeps
  its mode (`tests/test_security_round6f.py`).
- `halo recall` reads a folder's settings with the folder's trust, as a session does: in a folder you have not
  trusted, the `autoMemoryDirectory` of its `.claude/settings.local.json` is not taken
  (`tests/test_security_round7_settings.py`).

**Search, downloads and Studio's pages.**

- Grep's built-in search reads a file only when its real place, after links and Windows junctions, is the searched
  folder or a working folder, and ripgrep is started with `--no-follow`, so a `--follow` in your ripgrep config does
  not apply (`tests/test_tools_glob_grep.py`, `tests/test_security_round7_fetch.py`).
- Studio's page route answers 404 before any lookup for a file name with a backslash, a colon or a NUL, and a pack's
  Setup note named as another drive or a share is shown empty without being looked up (`tests/test_studio_dist.py`,
  `tests/test_setup_packs_api.py`).
- The `halo mcp login` error for a token answer without an `access_token` gives only the answer's `error`,
  `error_description` and key names, not the answer itself (`tests/test_mcp_oauth.py`).
- On a Python without tarfile's `filter=`, each member of a llama.cpp archive is checked before it is written, and on
  every Python a hard link to a symlink fails the unpack: a member that would end up outside the runtime folder, a
  name with a root or a drive, or anything other than a file, a folder or a link fails too
  (`tests/test_local_runtime_fetch.py`, `tests/test_security_round7_fetch.py`).
- The Linux ripgrep download and the llama.cpp runtime download stay in their own temporary folder whatever the
  release asset's name says, and the download check takes only a sha256 or sha512 digest
  (`tests/test_security_round7_fetch.py`).
- The Linux ripgrep install keeps the download only when it matches the sha256 GitHub lists for that file, and removes
  an `rg` that does not run (`tests/test_security_round6f.py`).

The 2.0.10 review of Halo's own attack surface, with every finding, its
evidence and the fix rounds: [docs/harness/SECURITY-REVIEW-2.0.10.md](docs/harness/SECURITY-REVIEW-2.0.10.md).
