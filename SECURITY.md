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
lines. Versions before 3.6.0.49 have known security problems that are fixed
in 3.6.0.46, 3.6.0.47, 3.6.0.48 and 3.6.0.49 ("3.6.0.46: the security pass",
"3.6.0.48: the open security items" and "3.6.0.49: a bare Read rule and an
address Halo cannot place" below, and the notes of 3.6.0.47 in
[CHANGELOG.md](CHANGELOG.md), name them): update with `halo update` (`halo
--version` says which you run).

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
  every git command. Since 3.6.0.48 the same holds for a gh command that
  only reads (`gh pr view`), and a nested repository that the index
  records without a `.gitmodules` entry has its own config read too. A
  Git LFS extension (`lfs.extension.<name>.clean` or `.smudge`) names a
  program, a Git LFS custom transfer agent
  (`lfs.customtransfer.<name>.path`) is one of the keys git uses only to
  reach a remote, and those keys count for `git cat-file --filters` too,
  which runs the filters, Git LFS among them. A gh command with `--web` or
  `-w` (not `gh run list -w`) opens your browser and is not one that only
  reads (3.6.0.48).
  What this leaves open is in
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
  still runs; since 3.6.0.48, in a folder you have not trusted, Halo tells
  Git LFS to download nothing for its git that reads or checks out files,
  and runs no Git LFS for that git when the folder's own config names a Git
  LFS extension). In a folder you have not trusted
  ([docs/CONFIG.md](docs/CONFIG.md#settingsjson-precedence)) it also runs none
  of the filters and diff converters (`textconv`) that the folder's own git
  config names, nor those of its submodules (the ones its index records,
  listed in `.gitmodules` or not), nor the hooks in its `.git/hooks` or in a
  hooks folder its config chose. Since 3.6.0.48 it there also gives every
  `git diff` `--no-ext-diff` (no `diff.external`, no `diff.<name>.command`),
  signs no commit or merge when the folder's own config names a signing
  program (`gpg.program` and the like), replaces a merge driver that config
  names with git's own text merge, and, for its git that handles the
  folder's filters, denies by name a transport that a config allows by a
  name other than git's own seven (`protocol.<name>.allow`). A trusted
  folder keeps them, and so does a
  worktree that `git worktree add` made of a trusted repository. Try it's
  throwaway copy (an agent's or a workflow's) is made the same way in a
  folder you have not trusted, and with plain git in one you trusted; since
  3.6.0.48 so is Orchestra's git (its worktrees, merges and commits). `halo
  audit`'s git (3.6.0.48) runs with `core.fsmonitor`, `log.showSignature`
  and the transports git names (`file`, `git`, `ssh`, `http`, `https`,
  `ext`, `fd`) off in every folder (a transport a config allows by another
  name is not denied for it): in a partial clone it scans only the files
  already on this computer. The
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
  An `mcp:<server>` grant lets that MCP server start, and one that Halo starts as a program runs with your rights;
  since 3.6.0.48 `--grant-all` on a pack Halo does not ship asks for it in the same one question, also for a server
  reached by a url.
- A `.mcp.json` entry that is approved by name: a name in `enabledMcpjsonServers`, or `enableAllProjectMcpServers` (in
  the folder's own entry in `~/.claude.json`, or, in a trusted folder, in your settings, a `--settings` value, managed
  policy or the folder's `.claude/settings.local.json`; since 3.6.0.48 not in the repo's own `.claude/settings.json`),
  approves whatever command the entry of that name holds, also after the entry was edited, for example by a
  `git pull`. To be asked again after every change, take the name off that list and approve the server in Halo
  (`/mcp`).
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

A sign-in that answers in the browser (`halo copilot signin`, and since 3.6.0.51 `halo chatgpt signin`) listens on
`127.0.0.1` only, for one answer, and closes when it comes, when the wait ends or when you cancel. The ChatGPT
listener takes port 1455, or any free port when that one is taken, and never shares a port another program holds:
on Windows it asks for the port alone (`SO_EXCLUSIVEADDRUSE`). A test shows it on Windows, on `127.0.0.1`: while it
listens, a second listener on its port is refused, and when another listener holds the port it asks for, it takes
another one. On the Windows machine that ran the test a second bind on the same address was refused even without that
option, so the test shows the result, not that the option alone makes it. Only a request that carries the
sign-in's `state` is taken as the answer: any other gets a 400 and the wait goes on, so a page or a program on
this machine cannot end a sign-in by calling the listener first (tested against a stand-in). It uses PKCE, and
checks the ID token's signature against OpenAI's published keys, read only from OpenAI's sign-in host
([docs/MODELS-openai-codex.md](docs/MODELS-openai-codex.md#sign-in-with-chatgpt)).

A llama.cpp, MLX or FreeToken server that Halo starts without `--lan` (`halo local serve`, a model served from the
Local page) listens on this machine only. Since 3.6.0.48 Halo gives llama.cpp's server a fresh key in a private file
(`--api-key-file`, `~/.halo/local/servers/llama-<port>.key`) and FreeToken its key in its environment, and Halo's
own calls send it; what each server refuses without it is its build's, and no real llama-server or FreeToken was
run with it. A llama-server build that does not know `--api-key-file` is started again with `--api-key` (by `halo
local serve <path>`, the Local page and the terminal's `/local` view), and the answer says that its key is then on
its command line, which the process list shows to other local users. MLX's server and the speech servers get no
key: other programs and other accounts on this machine can send them requests, and so can a web page in your
browser where the browser lets pages reach this machine's own addresses. Stop a server when you are not using it
(`halo local stop <id>`).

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
| The ChatGPT sign-in (3.6.0.51) | its refresh token in the env file as `HALO_SECRET_CHATGPT_REFRESH`; the access token in memory only; `~/.halo/chatgpt/account.json` (0600) holds the host id, the client id OpenAI issued, the ID token's subject and the sign-in's times, never a token | your account, root |
| Host pair keys | `~/.halo/fleet/keys/` (peer), `<state>/host/peers.json` (host), both 0600 | your account, root |
| Local model server keys | `~/.halo/local/servers/*.key` (0600; llama-server's since 3.6.0.48) | your account, root |
| Settings, prompt history | `~/.halo/config.json`, `history.jsonl` (0600) | your account, root |
| Session transcripts, edit snapshots, logs | `~/.halo/sessions/`, `bridge.log` | your account, root. Linux and macOS: Halo makes these files 0600 and their folders 0700; each `halo` start and each `halo -p` run sets `~/.halo` to 0700, the first one also takes other accounts' access from everything already in it, and `halo doctor` does that again. Windows: they keep your profile folder's permissions |
| A kept job's environment, provider keys included (Windows only, and only when Halo runs inside a job object that keeps its children: `halo --bg`, `halo host serve`, a server started with `--keep`) | `%TEMP%\halo-kept-*\spec.json`, for the seconds the start takes; the helper deletes it when it has read it. One left by a Halo that was ended during the start is removed by the next such start once it is ten minutes old | the folder has the permissions Python's `tempfile.mkdtemp` gives it. Tried by hand on one Windows PC: your account, SYSTEM and administrators only on Python 3.10.20, 3.12.13 and 3.13.13; on 3.11.7 the permissions it inherits from your temp folder, by default your account, SYSTEM and administrators ([docs/KNOWN-LIMITS.md](docs/KNOWN-LIMITS.md#security)) |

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
  A command on the line after a `#` right after an assignment's `=`, an operator or a value that ends in neither a
  quote nor a closing bracket is not held against them when the quote after that `#` is closed by one that stands
  after the command and none is left open after it (`$a=$b#'`, a line break, then `New-Item x ; #'`): 3.6.0.46 and
  3.6.0.47 do not read that `#` as a comment, and the command gets the mode's answer, save a redirect in it, which an
  Edit deny rule refuses; 3.6.0.48 reads it as one right after `=`, `+`, `-`, `*`, `/`, `%` or `,`, and elsewhere only
  where the statement as Halo reads it (the text since the last `;`, `|`, `&`, `{`, `(` or line break), after its
  assignments, starts with `$`, `[`, a digit, a quote, `(`, `@`, `-` or `!`: not after another start, also where
  PowerShell reads one (`++$a#'`, `,$a#'`, `$x = .5#'`, `return $a#'`), and there the command still gets the mode's
  answer.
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
  by a Read deny rule that names a path, whatever the path, and asked about under such a Read ask rule, and since
  3.6.0.49 the same holds under a rule for the whole Read tool, a bare `Read` or a tool-name pattern such as `Re*`);
  another scheme than http, https and `file:` is decided as a change; a `domain:` rule matches http and https
  addresses only, none with a `\` in its host part (`tests/test_browser_tool.py`,
  `tests/test_security_round7_paths.py`).
- No git command counts as one that only reads in a repository whose own config names a program or includes another
  file, or whose hooks folder holds `post-index-change`, nor after a `cd` Halo cannot follow, after `BROWSER=`,
  `GH_CONFIG_DIR=`, `XDG_CONFIG_HOME=` and four other such words (gh commands too), or with a `$'..'` quote (gh and
  find too); `git ls-remote` and `git remote show` without `-n` do not where the config sets a key git uses only to
  reach a remote, and in a partial clone no git command does; in acceptEdits an edit under `.git`, and a `cp`, `mv`,
  `rm`, `touch`, `mkdir` or `rmdir` into it, is asked (`tests/test_security_round7_git.py`,
  `tests/test_review3_c4.py`).
- An allow rule allows a Bash line only when every command of it is allowed by an allow rule or only reads (since
  3.6.0.48 on paths in the working folders or ones a Read allow rule of yours covers): the commands inside `$( )`,
  backquotes and `<( )`, in the text of an unquoted here-document and on the line after a here-document's end word
  too; a bare `Bash` rule, `auto` and `bypassPermissions` decide as before (`tests/test_security_round7_reader.py`,
  `tests/test_security_round4.py`, `tests/test_security_round8a1.py`).
- A deny or ask rule meets a command after a `case` pattern's `)` inside `$( )` and one on the lines after an array
  that opens a here-document (`tests/test_security_round7_reader.py`).
- A Bash write target that still holds a `$VAR` Halo cannot resolve, a `$( )` or a backquote meets every Edit deny
  rule and, since 3.6.0.48, every Edit ask rule: under one it is asked about in `default`, `acceptEdits`, `plan` and
  `auto` and refused in `dontAsk`, and a workflow run's command consent does not lift the ask (up to 3.6.0.47 an ask
  rule counted for such a target only against that consent); a write target with glob characters is expanded, and
  each file it names is held against your Edit rules (`tests/test_security_round7_paths.py`,
  `tests/test_security_round8r_consent.py`).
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
  ([docs/KNOWN-LIMITS.md](docs/KNOWN-LIMITS.md#security)). Since 3.6.0.48 they and `/mcp` show the command and args
  as the entry writes them, and `halo mcp fix` the command (a `${VAR}` as its name), and they also hide a value that
  starts with `-` after such a flag, an arg (or its part after `=`) equal to a secret-named variable's value at any
  length, and an arg or a url path segment that looks random; there a secret-named variable may also be one that
  your settings files' `env` blocks set, but not in the fix line of `/mcp` and `halo mcp fix`
  ([docs/COMMANDS-mcp.md](docs/COMMANDS-mcp.md), `tests/test_security_round8c2.py`,
  `tests/test_security_round8r_mcp.py`).
- A settings file's `enabledMcpjsonServers` and `enableAllProjectMcpServers` approve a project's `.mcp.json` server
  only in a folder you have trusted or in a git worktree of a trusted repository; since 3.6.0.48 the repo's own
  `.claude/settings.json` approves none of its servers, trusted or not, and only the JSON value `true` of
  `enableAllProjectMcpServers` approves them all (`tests/test_security_round8r_mcp.py`). `halo mcp list`, `get`,
  `test` and `fix`, `halo doctor --mcp deep` and `D` and `A` in `/mcp` read the folder's trust and start no server
  that waits for approval (`tests/test_security_round6g.py`).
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
  `error_description` and key names, not the answer itself (`tests/test_mcp_oauth.py`). Since 3.6.0.48 it names only
  the key names on a list Halo keeps (those OAuth and OpenID Connect token answers use, and a few more) and counts the
  others, and scrubs the two fields as an MCP error text (`tests/test_security_round8c1.py`).
- On a Python without tarfile's `filter=`, each member of a llama.cpp archive is checked before it is written, and on
  every Python a hard link to a symlink fails the unpack: a member that would end up outside the runtime folder, a
  name with a root or a drive, or anything other than a file, a folder or a link fails too
  (`tests/test_local_runtime_fetch.py`, `tests/test_security_round7_fetch.py`).
- The Linux ripgrep download and the llama.cpp runtime download stay in their own temporary folder whatever the
  release asset's name says, and the download check takes only a sha256 or sha512 digest
  (`tests/test_security_round7_fetch.py`).
- The Linux ripgrep install keeps the download only when it matches the sha256 GitHub lists for that file, and removes
  an `rg` that does not run (`tests/test_security_round6f.py`).

## 3.6.0.48: the open security items

After 3.6.0.47 the open items of the Security part of [docs/KNOWN-LIMITS.md](docs/KNOWN-LIMITS.md#security), of the
security review of 3.6.0.45 and of the reviews of 3.6.0.46's fixes were read against 3.6.0.47's code, together with
what other parts of that page and the records of earlier fixes had left open (266 items; a check of that list found
eight more), and the 53 alerts GitHub's code scanning listed were read in the code (six read as real, 23 as false
alarms, 18 in test code, six as how the thing is meant to work). 3.6.0.48 closes what a bounded change closes, each
fix after a failing test for it was written, but for the Windows install line (tried by a script against a stand-in
installer) and the fixes made after the reading of this version's notes and pages before its tag (their tests were
written with them). A second pass then tried to get past the fixes by attempts against the code, most of them run (874
attempts, 64 findings, 51 of them material: all 51 are fixed, three of the other 13, and two more in part), and one
review of the joined fixes (nine reviewers that had not written the fixes, each told to show a finding by running it)
listed 19 findings to fix before a release, 12 lesser ones and 14 notes. The 19 are fixed, and ten of the 12 lesser
ones; the fixes made after that review were not reviewed again. What is left open, and what the fixes cost in ordinary
use, is on the limits page.

Each line is what 3.6.0.48 does; what 3.6.0.47 did is in [CHANGELOG.md](CHANGELOG.md). A line ends with the test
modules that hold it, where it names any. The tests work on stand-ins; what was not run for real is on the limits
page.

**Reads outside the working folders.**

- A Bash command that only reads and names a path outside the working folders, or one Halo cannot place (a `$VAR`, a
  relative word after a `cd` Halo cannot follow, a glob that climbs after its first wildcard, what `xargs` hands to a
  reader unless a listing of the working folders feeds it), gets the Read tool's row for a read outside: asked in
  default, acceptEdits and plan (plan refuses, as before, a line it does not read as one that only reads: one fed by
  `xargs`, one wrapped in `timeout`, one inside `$( )`; consent does not lift that), refused in dontAsk; a Read allow
  rule that covers the path allows it, and a workflow run's command consent lifts it for the agents it names, as any
  ask a mode makes for a command (`tests/test_security_round8a1.py`, `tests/test_security_round8a_break.py`,
  `tests/test_security_round8a4.py`, `tests/test_security_round8r_reads.py`,
  `tests/test_security_round8r_consent.py`).
- Halo reads a Bash line from the folder the Bash tool's shell is in after an earlier call's `cd`, so Read rules hold
  there (`tests/test_security_round8a1.py`).
- A `cd` in a `#` comment, in a pipeline or in a loop body leaves the folder unknown or unchanged, and one in a list
  sent to the background leaves it unchanged; a `cd` that may or may not run (after `&&` or `||`, in an `if` or `case`
  branch) leaves each folder the shell may be in, and a Read or Edit rule that matches from any of them holds
  (`tests/test_security_round8a1.py`, `tests/test_security_round8a_break.py`, `tests/test_security_round8r_bash1.py`).
- Halo deletes a backslash at the end of a line as bash does before it reads a Bash line's words for the Read and Edit
  rules and for reads outside the working folders (`tests/test_security_round8r_bash1.py`, for the Read rules and
  the reads outside; the Edit rules read the same joined line: read in the code).

**Rules, and how Halo reads a Bash line.**

- Read rules also meet the file of `source` / `.`, the files `scp`, `rsync` and `zip` send, curl's and wget's file
  options (also in a cluster, shortened wget long options, `-w @FILE`, `--url-query n@FILE`, `--proxy-header @FILE`,
  and `curl.exe`), and `fold`, `fmt`, `expand`, `unexpand`, `pr`, `column`, `comm` and `tsort`; a Bash folder walk for
  a Read rule looks at up to 100000 files, then the first rule that may name a file below the folder decides
  (`tests/test_security_round8a2.py`, `tests/test_security_round8a_break.py`, `tests/test_security_round8r_bash2.py`).
- A line that changes bash's glob options (`shopt`, also `sh''opt`; `GLOBIGNORE`; `BASHOPTS`; `bash -O <glob option>`)
  has each glob word held against every Read or Edit rule that may name a file below its folder, dot files included
  (`tests/test_security_round8a2.py`, `tests/test_security_round8a_break.py`).
- On Windows a word in Git Bash's own folders (`/tmp`, `/TMP`, `/usr`, `/etc`, `/bin`) is also held as the folder Git
  Bash opens, and a relative `cd` from the temp folder or Git's folder that Git Bash reads otherwise leaves the folder
  unknown (`tests/test_security_round8a2.py`, `tests/test_security_round8a_break.py`).
- In Bash, a folder that `rm -r` (also a shortened `--recursive`), `mv` or `rsync --delete` takes away is walked, a
  link written with a slash at the end is followed, and each file below meets your Edit rules (a moved folder's files
  also meet your Read rules) (`tests/test_security_round8a3.py`, `tests/test_security_round8a_break.py`,
  `tests/test_security_round8r_bash2.py`).
- An Edit ask rule asks about the Bash writes Halo reads (redirects including `&>`, `>|`, `>&`; `sed -i`; the writers'
  operands). Command consent does not lift that ask, and `&>`, `>|`, `>&` and `sed -i` also meet Edit deny rules
  (`tests/test_security_round8a3.py`, `tests/test_security_round8a_break.py`, `tests/test_security_round8a4.py`).
- From Bash, a deny or ask rule on a program's name meets the text handed to `cmd /c` (also `/q/c` and the program
  behind cmd's `if` and `for ... do`) and to `powershell` / `pwsh` (`-Command` or a prefix of it, `/c`, the words
  after the switches), up to three texts deep; under a Bash deny or ask rule a PowerShell text that runs a string Halo
  cannot read (`iex`, `-EncodedCommand`, `-File`) is asked about (`tests/test_security_round8a3.py`,
  `tests/test_security_round8a_break.py`, `tests/test_deny_rule_program_path.py`,
  `tests/test_security_round8r_ps2.py`).
- An escaped `\>` or `\<` before `|` or `&` is a word, and the command after the `|` or `&` meets your Bash rules
  (`tests/test_security_round8r_bash1.py`).
- A plain `path` or `./path` in a path rule of your user settings, of a `--settings` file or of a managed settings
  file is read in the folder Halo runs in, and `/path` against that settings file's folder (`~/.claude` for the user
  settings; the other two read in the code, not run), following Claude Code's documented path forms
  (`tests/test_security_round8a3.py`, `tests/test_settings.py`).
- A deny or ask rule added to a running session (the card's `5`, a PermissionRequest hook's `addRules`) reaches the
  helpers already running and theirs (`tests/test_security_round8a3.py`).
- A shell started with its options written together or with a long option that takes a word (`bash -eo pipefail -c
  '...'`, `bash --rcfile FILE -c '...'`, zsh's `-oNAME` and `--emulate MODE`) hands its text to your rules as `bash -c
  '...'` does (`tests/test_security_round8r_bash2.py`).

**Rules, and how Halo reads a PowerShell line.**

- A PowerShell write to a target Halo cannot place (a `$` word other than `$HOME`, `$env:USERPROFILE`, `$env:HOME` and
  `$PWD`, a group such as `(Join-Path $d .env)`, a splat `@p`) meets the first Edit rule: an Edit deny rule refuses
  it, an Edit ask rule asks (refused in `dontAsk` and `plan`, allowed in `bypassPermissions`), and a workflow run's
  command consent does not lift that ask; a switch's own value (`-Confirm:$false`) is no target
  (`tests/test_security_round8e1.py`, `tests/test_security_round8e_break.py`, `tests/test_security_round8r_ps1.py`).
- An Edit ask rule asks about a PowerShell write to its path (`Set-Content .env x`), refused in `dontAsk`; in `plan`
  it is refused as before, and in `bypassPermissions` it is allowed (`tests/test_security_round8e1.py`,
  `tests/test_security_round8e_break.py`).
- A folder that `Remove-Item`, `Move-Item`, `Rename-Item` or `[IO.Directory]::Delete` / `::Move` takes away is held
  against Edit rules with every file and folder in it (past 20,000 names, by the first Edit rule that may name
  anything below it: read in the code, no test holds that case), and a copy or move into a folder by the name it
  lands under (`tests/test_security_round8e1.py`, `tests/test_security_round8e_break.py`,
  `tests/test_security_round8r_ps1.py`).
- After a PowerShell folder change Halo cannot follow (`Set-Location $d`, a group, a location piped in, no path word),
  a relative reader's or writer's word meets the first Read or Edit rule (`tests/test_security_round8e1.py`,
  `tests/test_security_round8e_break.py`).
- A PowerShell wildcard word is listed as PowerShell lists it (`*` names dot files, `[!a]` is a set), and one that
  names nothing here or more than 200 files is held by its folder (`tests/test_security_round8e1.py`,
  `tests/test_security_round8e_break.py`, `tests/test_security_round8r_ps1.py`); so is one with a set Halo cannot
  read (`[z-a]`): read in the code, and a test holds only that such a word gets an answer.
- From PowerShell, a deny or ask rule on a program's name meets the text of `bash -c` (also sh, zsh, dash, ksh) and
  the command line of `wsl`, read as PowerShell and as Bash read it (`tests/test_security_round8e2.py`,
  `tests/test_security_round8e_break.py`, `tests/test_deny_rule_program_path.py`).
- Deny and ask rules meet a command after a resource block in a `configuration`, a call whose name is built from
  quoted text (also with a group or a variable right after it, a line break inside it, or after an assignment), a
  command word with a bracket after it and a command after a `#` that follows an assignment's `=`, an operator or a
  value; another constant call is asked about under any PowerShell deny or ask rule
  (`tests/test_security_round8e2.py`, `tests/test_security_round8e_break.py`, `tests/test_security_round8r_ps2.py`).
- A PowerShell line past the rough reading's caps meets the first PowerShell deny or ask rule and the first Read and
  Edit rule, and one with a fourth `cmd /c`, `powershell -Command` or `Start-Process` text nested inside three others
  meets the first PowerShell deny or ask rule (`tests/test_security_round8e2.py`,
  `tests/test_security_round8e_break.py`; the `Start-Process` form is read in the code, no test holds it); a fourth
  text that is another shell's, such as `bash -c`, is not held so: under `PowerShell(New-Item:*)`, `cmd /c cmd /c
  cmd /c bash -c dir` gets the mode's answer (no test holds that case).
- From Bash and from PowerShell, a deny or ask rule on a program's name meets the program behind cmd's switches
  written together (`cmd /q/c`) and behind cmd's own `if` and `for ... do` (`tests/test_security_round8r_ps2.py`).

**git and gh, and the git Halo runs by itself.**

- A gh command that only reads is decided with the repository's git config, as `git status` is; git and gh spelled
  with quotes the shell removes count as the plain spelling for that check (`tests/test_security_round8b1.py`,
  `tests/test_security_round8b4.py`, `tests/test_security_round8b_break.py`); an allow rule for the plain spelling
  does not match them (no test module holds this part: tried in a permission engine made for the try, on
  3.6.0.48's code).
- The permission side reads the config of a nested repository the index records without a `.gitmodules` entry, and a
  split index with the shared index it names; a repository whose index it cannot read counts as one whose config names
  a program (`tests/test_security_round8b1.py`, `tests/test_security_round8r_git.py`).
- A Git LFS extension a repository's own config names counts as a program for the permission side, and Halo's own git
  in a folder you have not trusted runs no Git LFS where the folder names one (`tests/test_security_round8r_git.py`;
  real git-lfs where it is installed; they skip where it is not).
- `git cat-file --filters` (also shortened, as `--filt`) counts the keys git uses only to reach a remote, a Git LFS
  custom transfer agent among them; a gh command with `--web` or `-w` (not `gh run list -w`) is not one that only
  reads (`tests/test_security_round8r_git.py`; gh not run).
- Halo's own git in a folder you have not trusted sets `GIT_LFS_SKIP_SMUDGE=1` for its calls that read or check out
  files (`tests/test_security_round8b1.py`; git-lfs not run).
- Before git 2.31 (or an unreadable version) the settings Halo's own git turns off go on the command line too, and in
  a folder you have not trusted a transport a config allows by name is denied by name for Halo's git there that
  handles the folder's filters (`tests/test_security_round8b1.py`, injected versions only); before git 2.26 only a
  name the repository's own config or a submodule's allows is denied (read in the code).
- Orchestra's git in a folder you have not trusted is Halo's own: no fsmonitor, filters, hooks, signing program or
  merge driver of the folder, and `--no-ext-diff` on every diff (`tests/test_security_round8b1.py`,
  `tests/test_security_round8b4.py`, `tests/test_security_round8b_break.py`, `tests/test_security_round8r_git.py`).
- `halo audit`'s git runs with `core.fsmonitor`, `log.showSignature` and the transports git names (`file`, `git`,
  `ssh`, `http`, `https`, `ext`, `fd`) off in every folder (a transport a config allows by another name is not denied
  for it), and in a partial clone scans only the blobs on this computer (`tests/test_security_round8b1.py`).

**MCP servers, keys and settings.**

- MCP error texts: every `scheme://` address, of any scheme, is cut to scheme://host:port/path, one by one, known key
  shapes and, where the text is made with the server's config at hand, the values of 8 characters or more Halo put
  into its headers, its credential-named or random-looking env values and its url's user, password, query and fragment
  read `***`; the tools/list errors of `halo mcp test` and of a server that connects, and the error texts of an MCP
  tool's call, of listing and reading resources, of loading an MCP prompt, of an `@`-mention of a resource and of
  `halo mcp login`, are scrubbed too (those of an `@`-mention, and those of `halo mcp login` other than a discovery
  that cannot fetch or cannot read the url and the line for a token answer without an access_token, are read in the
  code), and a long run of letters is read once (`tests/test_security_round8c1.py`, `tests/test_security_round8c4.py`,
  `tests/test_security_round8c_break.py`, `tests/test_mcp_doctor_deep.py`, `tests/test_security_round8r_mcp.py`).
- `L` in `/mcp` and the deep dive show a server's log scrubbed, with the values of 8 characters or more in its
  config's headers, credential-named or random-looking env values and url user, password, query and fragment masked;
  on Linux and macOS the log file is created readable by its owner only (`tests/test_security_round8c1.py`,
  `tests/test_security_round8c4.py`).
- `halo mcp login`'s OAuth discovery asks and names the server's host and port without the url's userinfo, in one
  line; a token answer's error names only the key names on a list Halo keeps and counts the others
  (`tests/test_security_round8c1.py`).
- `halo mcp list`, `get`, `fix` and `/mcp` show a stdio entry's command and args as written, a `${VAR}` as its name,
  and hide a value starting with `-` after a secret-named flag, an arg equal to a secret-named variable's value, and a
  random-looking arg or url path segment; a url path hides a secret-named variable's value of 8 characters or more, in
  `halo mcp list`, `get` and `/mcp` also one set only in a settings file's `env` block
  (`tests/test_security_round8c2.py`, `tests/test_security_round8c_break.py`, `tests/test_security_round8r_mcp.py`).
- `halo mcp add`'s echo and `halo media`'s status mask an entry with `halo mcp list`'s rules (a settings file's `env`
  block not counted), and the deep dive's prompt masks its command and a value starting with `-` after a credential
  flag (`tests/test_security_round8c2.py`).
- A repo's own `.claude/settings.json` approves none of its `.mcp.json` servers, trusted or not; in a trusted folder
  (or a git worktree of a trusted repository) `enableAllProjectMcpServers` and `enabledMcpjsonServers` count from your
  settings, a `--settings` value, managed policy and `.claude/settings.local.json`, and in any folder from
  `~/.claude.json`'s entry for that folder; only the JSON value `true` approves all; a name list of another shape
  names nothing; an `.mcp.json` nested too deep is a notice, and a `--mcp-config`, `--settings` or `--agents` value
  nested too deep stops the command with one line (`tests/test_security_round8r_mcp.py`,
  `tests/test_security_round8r_coord.py`, `tests/test_security_round3.py`).
- Halo's own secret values are now hidden in the text output of every tool its tool registry runs (up to 3.6.0.47:
  Read, Grep, Bash, BashOutput, PowerShell). More key files are listed: pair records and keys, TLS keys, `halo
  proxy`'s token, the `launch-*.json` files, engine and pool keys. Base64 lines of a PEM key, and quoted values under
  a key-like quoted name in a listed file that cannot be read as JSON, are found (`tests/test_tools_halo_secrets.py`).
- `halo export -o FILE` creates its file 0600 on Linux and macOS (`tests/test_security_round8c3.py`).
- Studio answers 500 instead of sending a header that holds a line break (`tests/test_security_round8c3.py`).
- An unnamed `ollama.hosts` entry's moved key is named by its address without userinfo, query and fragment, also when
  Halo cannot read the address (`tests/test_ollama_key_migrate.py`, `tests/test_security_round8c4.py`,
  `tests/test_security_round8c_break.py`).
- The close trace names a refused start by the first item of its argument list only; a command given as one string is
  written as that string after `refused after close: `, the two cut at 200 characters (read in the code)
  (`tests/test_security_round8c3.py`).
- Not closed: on Windows a kept start's `spec.json`, provider keys included, stands in the temp folder for the seconds
  the start takes ([docs/KNOWN-LIMITS.md](docs/KNOWN-LIMITS.md#security)).

**Links, the Browser, packs, plugins and unpacking.**

- Glob lists a name only when its real place, after file links, folder links and Windows junctions, is in the folder
  it lists, in its pattern's root or in a working folder (`tests/test_tools_glob_grep.py`,
  `tests/test_security_round8r_links.py`).
- Before a Browser call's answer gives a page's text or picture, the page's live address and each frame's `file:`
  address, other than the one the call was decided on, are decided as a Read of that file. A Read that is denied, or
  would ask, turns the answer into a refusal after the action has run (`tests/test_browser_tool.py`, and
  `tests/test_browser_tool_real.py` with a real Chrome).
- On Windows a `file:` address with no host or `localhost` whose path starts with a drive's share name
  (`file://localhost/c$/x`) is one Halo cannot place: a Read deny rule that names a path refuses it, whatever the
  path, and such a Read ask rule asks about it. 3.6.0.48 did not hold a rule for the whole Read tool (a bare `Read`,
  or a tool-name pattern such as `Re*`) against such an address (3.6.0.46 and 3.6.0.47 held one against this spelling,
  which they read as a folder `c$`); 3.6.0.49 does, see "3.6.0.49: a bare Read rule and an address Halo cannot place"
  below (`tests/test_security_round7_paths.py`).
- A question about a Read, Glob or Grep outside the working folders through a link names where the link leads
  (`tests/test_permissions.py`).
- A plugin's or a pack's PowerShell hook under a folder whose path holds a character PowerShell reads gets that path
  as `${env:CLAUDE_PLUGIN_ROOT}`, read from the variable, not written into its command
  (`tests/test_security_round8b2.py`; its real-run test runs a stand-in hook in the first of `pwsh` and `powershell`
  it finds, and is skipped where neither is found).
- A plugin's or a pack's MCP server that Halo starts as a program expands `${VAR}` in its command and args without the
  provider keys Halo knows and the names in Halo's key file; its own `env` block still expands from the whole
  environment (`tests/test_security_round8b2.py`).
- `halo pack enable <id> --grant-all` on a pack Halo does not ship asks for its `mcp:<server>` grants in the same one
  question, also for a server reached by a url, and Studio's Pack Manager shows them in its dialog
  (`tests/test_security_round8b2.py`).
- `halo doctor`'s effort line, the config conflicts list, the where views and the gateway check before `claude auth
  status` pass the folder's trust to `resolve_settings`, so they read an untrusted folder's settings filtered, as a
  session does; every `resolve_settings` call in `halo_harness/` names `trusted=` (`tests/test_security_round8b2.py`).
- `~/.claude.json` and a project's `.mcp.json` are written through a temp name that is removed and created anew, on
  Linux and macOS without following a link (`tests/test_security_round8b2.py`).
- On a Python without tarfile's `filter=`, each llama.cpp archive member loses its set-user-id, set-group-id and
  sticky bits and its group and other write and gets the running user as owner, and a member whose place cannot be
  resolved fails the unpack, except on a Windows volume that does not support resolving a final path (Windows error 1
  or 50), where its place is read without the strict check; a link whose target is not written yet is allowed, as the
  `data` filter allows it (`tests/test_security_round8b3.py`, `tests/test_security_round8r_links.py`).
- A llama.cpp `.zip` is unpacked into a new folder and moved into `~/.halo/runtimes/<tag>/`; a folder whose place
  there is a link or junction fails the unpack (`tests/test_security_round8b3.py`).
- `pyproject.toml` pins the build backend to setuptools 84.1.0, the version CI builds with, and
  `tools/vendor_wheels.py` downloads the version it names (`tests/test_security_round8b3.py`,
  `tests/test_security_round8r_links.py`).

**Studio, local model servers and hand-outs.**

- `halo studio`, `--edit` and `--stop` use the Studio that `~/.halo/studio.json` names only when the recorded process
  still runs and its start time, read now, matches; where the file holds no start time, the process's command line
  must show `halo studio` instead (never on macOS). Otherwise the old key goes to no port
  (`halo_harness/studio/launch.py`; `tests/test_security_round8d1.py`, `tests/test_security_round8d_break.py`).
- Studio's page, served without its key, no longer names the newest live session's id or the running packs' sections.
  The page gets them from the keyed `GET /api/boot` (`halo_harness/studio/session_open.py`,
  `halo_harness/studio/ui/src/lib/boot.ts`; `tests/test_studio_cli_session.py`, `tests/test_packs_studio_api.py`).
- A path click reads each link and junction on the way without following it. It refuses one that leads to another
  machine or into `/net`, and a Windows drive mapped to a share (`halo_harness/reveal.py`;
  `tests/test_path_click_core.py`, `tests/test_security_round8r_local.py`).
- A llama-server Halo starts on this machine gets a fresh key in a private file (`--api-key-file`), and FreeToken gets
  its key on 127.0.0.1 too. Halo's own calls send it. A llama-server build without `--api-key-file` is started again
  with `--api-key`, and the answer says the key is then on its command line. mlx_lm.server and the speech servers get
  no key (`halo_harness/providers/local_server.py`, `halo_harness/providers/local_server_cmd.py`,
  `halo_harness/providers/local_runtime.py`, `halo_harness/engines/launch.py`; `tests/test_security_round8d2.py`,
  `tests/test_security_round8r_local.py`, `tests/test_security_round8r_coord.py`).
- In a hand-out's worker, a marked host with a key is reached direct. Each connection to it is closed before anything
  is sent unless its peer address is loopback, private or link-local (not Teredo) (`halo_harness/providers/http.py`,
  `halo_harness/model.py`; `tests/test_security_round8d2.py`, `tests/test_security_round8d_break.py`).

**Installing.**

- The Windows install line the README and docs/INSTALL.md give runs the saved installer only when its download
  succeeded (`tests/test_quickstart_docs.py` holds the line's form on both pages).

## 3.6.0.49: a bare Read rule and an address Halo cannot place

3.6.0.49 corrects sentences of 3.6.0.48's notes and pages ([docs/CORRECTIONS.md](docs/CORRECTIONS.md) lists each). One
of them named a fault of the code, not only of its words, and 3.6.0.49 fixes that one, with a test that fails on
3.6.0.48's code on Windows; nothing else in Halo's code changes in 3.6.0.49.

- On Windows a Browser open, read or screenshot of a `file:` address Halo cannot place as a path of this computer
  (`file://server/share/x`, `file://localhost/c$/x`) meets a bare `Read` rule too, and a rule with a tool-name
  pattern that matches Read (`Re*`): such a deny rule refuses it in every mode and such an ask rule asks about it,
  `auto` included.
  From 3.6.0.46 to 3.6.0.48 only a Read rule that names a path was held against such an address, so under a bare
  `Read` deny rule alone it got the answer of a read outside the working folders, allowed in `auto` and
  `bypassPermissions`; 3.6.0.46 and 3.6.0.47 still refused the share-name spelling under one, read as a folder `c$`
  (`tests/test_security_round7_paths.py`).

The 2.0.10 review of Halo's own attack surface, with every finding, its
evidence and the fix rounds: [docs/harness/SECURITY-REVIEW-2.0.10.md](docs/harness/SECURITY-REVIEW-2.0.10.md).
