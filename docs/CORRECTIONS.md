# Corrections

Read this when you want to know which sentences of the README, the docs and the released notes said more than their evidence, what each said, and what it says now.

This page keeps the trail of every sentence of Halo's README, docs and released notes that was corrected because it
said more than its evidence showed. Each entry gives where the sentence stood, what it said word for word, what it
says now, what the evidence showed, and the release that corrected it, newest first.

Released notes in [CHANGELOG.md](../CHANGELOG.md) are not rewritten: their lines stay as they were released, and a
dated line that starts `Correction (<date>, in <version>):` is added under each wrong one. The limits that still stand
are on [KNOWN-LIMITS.md](KNOWN-LIMITS.md).

## Corrected in 3.6.0.48 (2026-12-31)

Every place is the file and line as of tag `v3.6.0.47`. The section has 139 entries for the pages and five for
released notes. A link inside a quoted sentence is written as it resolves from this page, where the page's own would
not: a link to a heading of the quoted page itself, and a link of a page outside `docs/`. The words are the page's.
Where an entry quotes a long passage in part, `...` stands for words of the page that are left out, and the words
between are the page's own. The place of an added limit is the line of the limits page's heading `## Security`: the
limit stands at the end of that section.

Most entries say what 3.6.0.48 changes, or add or reword a limit. The changes are in eight areas: reads outside the
working folders, how Halo reads a Bash line for your rules, how it reads a PowerShell line, git and gh with the git
Halo runs by itself, MCP servers with their keys and settings, links with the Browser, packs, plugins and unpacking,
Studio with the local model servers and hand-outs, and the Windows install line. SECURITY.md has a new section,
"3.6.0.48: the open security items", with a line for each thing the release closes; it is not in this list, because no
sentence of it stood before. The limits page's Security part has eight new limits and loses one that this version
closes; each has its entry here.

Other entries correct a sentence that said more, or less, than the code or the record. The limits page said of one
real run what the records of three hold (two values of the Studio info file came back hidden in each), and it said
that where the cut of an MCP error text stops is tested on stand-ins, where a part of that had been tried by hand
only: both were found by a reading of the pages at tag `v3.6.0.47` (2026-12-30). The packs page said that Studio's
Grant toggle gives a grant at once, which does not hold for a grant that runs the code of a pack Halo does not ship.
The lead of the limits page's Security part named its last two lines as 3.6.0.47's. Five places of the limits page
that count the installer's real runs stopped at 3.6.0.46's tag, and so did the page's opening paragraph.

Each entry for a change of this version was written by one reader of the code and checked by a second, told to find
what the first got wrong; after the fixes that followed the review of this version, a second pair read each area again
(33 entries changed, one taken out, 22 added). Where an entry's first draft gave a sentence in other words than the
page's, the page's own words stand here.

### The pages

- **`README.md:142`**
  - Was: "-OutFile $env:TEMP\install-halo.ps1; powershell -ExecutionPolicy ByPass -File $env:TEMP\install-halo.ps1"
  - Now: "-OutFile $env:TEMP\install-halo.ps1; if ($?) { powershell -ExecutionPolicy ByPass -File
    $env:TEMP\install-halo.ps1 }"
  - The evidence: The words before these on the line (`irm` and the installer's address at the release's own tag) are
    unchanged; a release writes its own tag into the address. Up to 3.6.0.47 the part after `;` ran whatever
    `install-halo.ps1` stood in the temp folder, also when the download had failed (the limits page says so under
    Security since 3.6.0.46). Typed on 2026-12-30 in Windows PowerShell 5.1 against an address where nothing answers,
    with a stand-in file already in a scratch temp folder: with the line of 3.6.0.45 to 3.6.0.47 the stand-in ran;
    with the new line `irm` printed its error and the stand-in did not run. The new line was typed once for real
    before this release's tag (2026-12-30, by a script, in Windows PowerShell 5.1, in a scratch home on an existing
    account on the PC the releases are checked on, with Python and Git already on its PATH, against the released
    3.6.0.47): the installer ended with exit code 0; a new PowerShell found `halo` after the PATH line of the install
    page and it printed 3.6.0.47's version; Windows' own antivirus log holds no detection for that run's span. That
    run's script was ended from outside before it judged what the install left behind, so its record says nothing of
    that. `tests/test_quickstart_docs.py` holds the line's shape on both pages. Not typed in PowerShell 7, on another
    PC or with another antivirus. Not run on macOS (the line is Windows').
  - Corrected 2026-12-31, in 3.6.0.48.
- **`SECURITY.md:15-17`**
  - Was: "lines. Versions before 3.6.0.46 have known security problems that are fixed in 3.6.0.46 ("3.6.0.46: the
    security pass" below names them): update with `halo update` (`halo --version` says which you run)."
  - Now: "lines. Versions before 3.6.0.48 have known security problems that are fixed in 3.6.0.46 and 3.6.0.48
    ("3.6.0.46: the security pass" and "3.6.0.48: the open security items" below name them): update with `halo update`
    (`halo --version` says which you run)."
  - The evidence: Every version up to 3.6.0.47 has the faults that 3.6.0.48 closes: that page's new section,
    "3.6.0.48: the open security items", lists them, each line with the test modules that hold it. Two of them, read
    in 3.6.0.47's code and held by tests that fail on it: a Bash command that only reads ran in every mode whatever
    path it named (`tests/test_security_round8a1.py`), and a repository's own committed `.claude/settings.json`
    approved its own `.mcp.json` servers once the folder was trusted (`tests/test_security_round8r_mcp.py`).
  - Corrected 2026-12-31, in 3.6.0.48.
- **`SECURITY.md:34`**
  - Was: "every git command. What this leaves open is in"
  - Now: "every git command. Since 3.6.0.48 the same holds for a gh command that only reads (`gh pr view`), and a
    nested repository that the index records without a `.gitmodules` entry has its own config read too. A Git LFS
    extension (`lfs.extension.<name>.clean` or `.smudge`) names a program, a Git LFS custom transfer agent
    (`lfs.customtransfer.<name>.path`) is one of the keys git uses only to reach a remote, and those keys count for
    `git cat-file --filters` too, which runs the filters, Git LFS among them. A gh command with `--web` or `-w` (not
    `gh run list -w`) opens your browser and is not one that only reads (3.6.0.48). What this leaves open is in"
  - The evidence: `halo_harness/permissions.py` `_git_runs_repo_program`, `_gh_read_only` and `_gh_opens_browser`,
    `halo_harness/perm_gitconfig.py` `_runs` and `_gitlinks` (`tests/test_security_round8b1.py`,
    `tests/test_security_round8r_git.py`). gh itself was not run. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`SECURITY.md:50-51`**
  - Was: "Halo turns off `core.fsmonitor`, `log.showSignature` and git's transports for that git, so it fetches
    nothing (a filter program your own git config names, such as Git LFS, still runs)."
  - Now: "Halo turns off `core.fsmonitor`, `log.showSignature` and git's transports for that git, so it fetches
    nothing (a filter program your own git config names, such as Git LFS, still runs; since 3.6.0.48, in a folder you
    have not trusted, Halo tells Git LFS to download nothing for its git that reads or checks out files, and runs no
    Git LFS for that git when the folder's own config names a Git LFS extension)."
  - The evidence: `halo_harness/git_own.py` `command` sets `GIT_LFS_SKIP_SMUDGE=1` there. `folder` counts a Git LFS
    extension the folder names as its filter `lfs`, which `command` empties. Tests: `tests/test_security_round8b1.py`
    `test_lfs_downloads_nothing_for_halos_own_git_in_an_untrusted_folder` (the variable only);
    `tests/test_security_round8r_git.py` `test_lfs_extension_of_the_folder_empties_the_lfs_filter_for_halos_own_git`;
    and `test_lfs_extension_runs_in_no_git_halo_starts_in_an_untrusted_folder` with real git-lfs on Windows, skipped
    where git-lfs is not installed. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`SECURITY.md:56-59`**
  - Was: "hooks folder its config chose. A trusted folder keeps them, and so does a worktree that `git worktree add`
    made of a trusted repository. Try it's throwaway copy (an agent's or a workflow's) is made the same way in a
    folder you have not trusted, and with plain git in one you trusted. The"
  - Now: "hooks folder its config chose. Since 3.6.0.48 it there also gives every `git diff` `--no-ext-diff` (no
    `diff.external`, no `diff.<name>.command`), signs no commit or merge when the folder's own config names a signing
    program (`gpg.program` and the like), replaces a merge driver that config names with git's own text merge, and
    denies by name a transport that a config allows by name (`protocol.<name>.allow`). A trusted folder keeps them,
    and so does a worktree that `git worktree add` made of a trusted repository. Try it's throwaway copy (an agent's
    or a workflow's) is made the same way in a folder you have not trusted, and with plain git in one you trusted;
    since 3.6.0.48 so is Orchestra's git (its worktrees, merges and commits). `halo audit`'s git (3.6.0.48) runs with
    `core.fsmonitor`, `log.showSignature` and git's transports off in every folder: in a partial clone it scans only
    the files already on this computer. The"
  - The evidence: `halo_harness/git_own.py` `command` and `folder`, `halo_harness/orchestra/gitops.py` `git`,
    `halo_harness/privacy_scan.py`, `halo_harness/privacy_commits.py` (`tests/test_security_round8b1.py`,
    `tests/test_security_round8b4.py`, `tests/test_security_round8b_break.py`
    `test_orchestra_diff_runs_no_external_diff_program_of_an_untrusted_folder`, real git 2.45 on Windows and 2.43 on
    Linux). Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`SECURITY.md:78-79`**
  - Was: "Halo's keys). Each grant says so in one line, and a pack Halo does not ship gets one only on your explicit
    yes (3.4.1.2)."
  - Now: Added after it, nothing removed: "An `mcp:<server>` grant lets that MCP server start, and one that Halo
    starts as a program runs with your rights; since 3.6.0.48 `--grant-all` on a pack Halo does not ship asks for it
    in the same one question, also for a server reached by a url."
  - The evidence: Read `halo_harness/packs/grants.py` (`what` for `mcp:`, `is_power`, `enable`);
    `tests/test_security_round8b2.py` `test_l1030_grant_all_asks_before_a_packs_mcp_server_starts`. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`SECURITY.md:80-83`**
  - Was: "- A `.mcp.json` entry that is approved by name: a name in `enabledMcpjsonServers`, or
    `enableAllProjectMcpServers` (in the folder's own entry in `~/.claude.json`, or in a settings file in a trusted
    folder), approves whatever command the entry of that name holds, also after the entry was edited, for example by a
    `git pull`. To be asked again after every change, take the name off that list and approve the server in Halo
    (`/mcp`)."
  - Now: "- A `.mcp.json` entry that is approved by name: a name in `enabledMcpjsonServers`, or
    `enableAllProjectMcpServers` (in the folder's own entry in `~/.claude.json`, or, in a trusted folder, in your
    settings, a `--settings` value, managed policy or the folder's `.claude/settings.local.json`; since 3.6.0.48 not
    in the repo's own `.claude/settings.json`), approves whatever command the entry of that name holds, also after the
    entry was edited, for example by a `git pull`. To be asked again after every change, take the name off that list
    and approve the server in Halo (`/mcp`)."
  - The evidence: Read in `halo_harness/config/settings.py` (`_PROJECT_EXCLUDED_KEYS` now holds
    `enableAllProjectMcpServers` and `enabledMcpjsonServers`; `_merge_layers` skips them in the projectSettings layer)
    and `halo_harness/mcp/manager.py` `resolve_server_configs`; pinned by `tests/test_security_round8r_mcp.py`
    (`test_repo_settings_do_not_approve_their_own_servers`, `test_the_named_layers_still_approve`,
    `test_repo_settings_enable_all_starts_nothing`). Managed policy was read in the code, not set up in a test. Not
    run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`SECURITY.md:135-139`**
  - Was: "A llama.cpp, MLX or FreeToken server that Halo starts without `--lan` (`halo local serve`, a model served
    from the Local page) listens on this machine only and has no key: other programs and other accounts on this
    machine can send it prompts, and so can a web page in your browser where the browser lets pages reach this
    machine's own addresses. What such a page can read back depends on the server's build and was not checked. Stop
    the server when you are not using it (`halo local stop <id>`)."
  - Now: "A llama.cpp, MLX or FreeToken server that Halo starts without `--lan` (`halo local serve`, a model served
    from the Local page) listens on this machine only. Since 3.6.0.48 Halo gives llama.cpp's server a fresh key in a
    private file (`--api-key-file`, `~/.halo/local/servers/llama-<port>.key`) and FreeToken its key in its
    environment, and Halo's own calls send it; what each server refuses without it is its build's, and no real
    llama-server or FreeToken was run with it. A llama-server build that does not know `--api-key-file` is started
    again with `--api-key` (by `halo local serve <path>`, the Local page and the terminal's `/local` view), and the
    answer says that its key is then on its command line, which the process list shows to other local users. MLX's
    server and the speech servers get no key: other programs and other accounts on this machine can send them
    requests, and so can a web page in your browser where the browser lets pages reach this machine's own addresses.
    Stop a server when you are not using it (`halo local stop <id>`)."
  - The evidence: Read in halo_harness/providers/local_server.py, halo_harness/providers/local_server_cmd.py,
    halo_harness/providers/local_runtime.py, halo_harness/providers/local_use.py and halo_harness/engines/launch.py;
    pinned by tests/test_security_round8d2.py, tests/test_security_round8r_local.py and
    tests/test_security_round8r_coord.py. No real llama-server, FreeToken or mlx_lm.server was run.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`SECURITY.md:164`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "| Local model server keys | `~/.halo/local/servers/*.key` (0600;
    llama-server's since 3.6.0.48) | your account, root |"
  - The evidence: Read in halo_harness/providers/local_server_cmd.py loopback_key (privateio.write_private_atomic,
    0600 on POSIX) and halo_harness/engines/launch_env.py write_key (0o600); pinned by
    tests/test_security_round8d2.py. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`SECURITY.md:167`**
  - Was: "| A kept job's environment, provider keys included (Windows only, and only when Halo runs inside a job
    object that keeps its children: `halo --bg`, `halo host serve`, a server started with `--keep`) |
    `%TEMP%\halo-kept-*\spec.json`, for the seconds the start takes; the helper deletes it when it has read it. One
    left by a Halo that was ended during the start is removed by the next such start once it is ten minutes old |
    whoever can read your temp folder: by default your account and administrators |"
  - Now: "| A kept job's environment, provider keys included (Windows only, and only when Halo runs inside a job
    object that keeps its children: `halo --bg`, `halo host serve`, a server started with `--keep`) |
    `%TEMP%\halo-kept-*\spec.json`, for the seconds the start takes; the helper deletes it when it has read it. One
    left by a Halo that was ended during the start is removed by the next such start once it is ten minutes old | the
    folder has the permissions Python's `tempfile.mkdtemp` gives it. Tried by hand on one Windows PC: your account,
    SYSTEM and administrators only on Python 3.10.20, 3.12.13 and 3.13.13; on 3.11.7 the permissions it inherits from
    your temp folder, by default your account, SYSTEM and administrators
    ([docs/KNOWN-LIMITS.md](KNOWN-LIMITS.md#security)) |"
  - The evidence: Read in `halo_harness/closing.py` `start_outside_job` (`tempfile.mkdtemp(prefix="halo-kept-")`; Halo
    sets no permissions of its own). No test pins the folder's permissions. Tried by hand on one Windows PC with
    icacls on a fresh mkdtemp folder in the default temp folder: 3.10.20, 3.12.13 and 3.13.13 gave SYSTEM,
    administrators and OWNER RIGHTS, not inherited; 3.11.7 gave inherited entries for SYSTEM, administrators and the
    account. Not run on macOS or Linux (the file is written on Windows only).
  - Corrected 2026-12-31, in 3.6.0.48.
- **`SECURITY.md:242-245`**
  - Was: "An allow rule allows a Bash line only when every command of it is allowed by an allow rule or only reads:
    the commands inside `$( )`, ... (`tests/test_security_round7_reader.py`, `tests/test_security_round4.py`)."
  - Now: "An allow rule allows a Bash line only when every command of it is allowed by an allow rule or only reads
    (since 3.6.0.48 on paths in the working folders or ones a Read allow rule of yours covers): the commands inside
    `$( )`, ... (`tests/test_security_round7_reader.py`, `tests/test_security_round4.py`,
    `tests/test_security_round8a1.py`)."
  - The evidence: Read in `halo_harness/permissions.py` (`_decide_bash`'s allow branch: `_bash_reads_outside(command,
    allow_patterned)` unless a bare `Bash` allow rule); pinned by `tests/test_security_round8a1.py`
    (`test_q12_wrapped_nested_and_mixed_commands_and_the_persons_bash_rules`). Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`SECURITY.md:248-250`**
  - Was: "- A Bash write target that still holds a `$VAR` Halo cannot resolve, a `$( )` or a backquote meets every
    Edit deny rule and, for a workflow run's command consent, every Edit ask rule; a write target with glob characters
    is expanded, and each file it names is held against your Edit rules (`tests/test_security_round7_paths.py`)."
  - Now: "- A Bash write target that still holds a `$VAR` Halo cannot resolve, a `$( )` or a backquote meets every
    Edit deny rule and, since 3.6.0.48, every Edit ask rule: under one it is asked about in `default`, `acceptEdits`,
    `plan` and `auto` and refused in `dontAsk`, and a workflow run's command consent does not lift the ask (up to
    3.6.0.47 an ask rule counted for such a target only against that consent); a write target with glob characters is
    expanded, and each file it names is held against your Edit rules (`tests/test_security_round7_paths.py`,
    `tests/test_security_round8r_consent.py`)."
  - The evidence: Held by `tests/test_security_round8r_consent.py`
    (`test_a_write_halo_cannot_place_meets_an_edit_ask_rule_in_every_mode`: `echo x > $LOG`, a target in `$( )`, one
    in backquotes and a relative target after `cd $X`, each under an ask rule `Edit(.env)` in the six modes, and that
    consent does not lift the ask). Run against 3.6.0.47's code, `echo x > $LOG`, `echo x > $(echo a)` and `cd $X &&
    echo x > n.txt` under that rule gave ask, ask, deny, deny, allow, allow (`default`, `acceptEdits`, `plan`,
    `dontAsk`, `auto`, `bypassPermissions`). The deny rule's side and the sentence on glob characters are unchanged
    (`tests/test_security_round7_paths.py`). Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`SECURITY.md:326-328`**
  - Was: "(`tests/test_security_round7_settings.py`). Any other arg prints as written, a value after `-t` for one
    ([docs/KNOWN-LIMITS.md](KNOWN-LIMITS.md#security)). - A settings file's `enabledMcpjsonServers` and
    `enableAllProjectMcpServers` approve a project's `.mcp.json` server"
  - Now: "(`tests/test_security_round7_settings.py`). Any other arg prints as written, a value after `-t` for one
    ([docs/KNOWN-LIMITS.md](KNOWN-LIMITS.md#security)). Since 3.6.0.48 they and `/mcp` show the command and args as
    the entry writes them, and `halo mcp fix` the command (a `${VAR}` as its name), and they also hide a value that
    starts with `-` after such a flag, an arg (or its part after `=`) equal to a secret-named variable's value at any
    length, and an arg or a url path segment that looks random; there a secret-named variable may also be one that
    your settings files' `env` blocks set, but not in the fix line of `/mcp` and `halo mcp fix`
    ([docs/COMMANDS-mcp.md](COMMANDS-mcp.md), `tests/test_security_round8c2.py`,
    `tests/test_security_round8r_mcp.py`). - A settings file's `enabledMcpjsonServers` and
    `enableAllProjectMcpServers` approve a project's `.mcp.json` server"
  - The evidence: Read in `halo_harness/mcp_cli.py` `shown_args`, `shown_command`, `_written`, `format_mcp_list_line`,
    `_cmd_list`, `_cmd_get`, `fix_line_for`, `halo_harness/commands/builtins.py` `_cmd_mcp` and
    `halo_harness/tui/dialogs/mcp_status.py` `_row`; pinned by `tests/test_security_round8c2.py` and
    `tests/test_security_round8r_mcp.py`. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`SECURITY.md:329-331`**
  - Was: "only in a folder you have trusted or in a git worktree of a trusted repository; `halo mcp list`, `get`,
    `test` and `fix`, `halo doctor --mcp deep` and `D` and `A` in `/mcp` read the folder's trust and start no server
    that waits for approval (`tests/test_security_round6g.py`)."
  - Now: "only in a folder you have trusted or in a git worktree of a trusted repository; since 3.6.0.48 the repo's
    own `.claude/settings.json` approves none of its servers, trusted or not, and only the JSON value `true` of
    `enableAllProjectMcpServers` approves them all (`tests/test_security_round8r_mcp.py`). `halo mcp list`, `get`,
    `test` and `fix`, `halo doctor --mcp deep` and `D` and `A` in `/mcp` read the folder's trust and start no server
    that waits for approval (`tests/test_security_round6g.py`)."
  - The evidence: Read in `halo_harness/config/settings.py` `_PROJECT_EXCLUDED_KEYS` and `halo_harness/mcp/manager.py`
    `resolve_server_configs` (`is True`); pinned by `tests/test_security_round8r_mcp.py`
    (`test_repo_settings_do_not_approve_their_own_servers`, `test_only_true_enables_all`) and
    `tests/test_security_round6g.py`. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`SECURITY.md:346-347`**
  - Was: "- The `halo mcp login` error for a token answer without an `access_token` gives only the answer's `error`,
    `error_description` and key names, not the answer itself (`tests/test_mcp_oauth.py`)."
  - Now: "- The `halo mcp login` error for a token answer without an `access_token` gives only the answer's `error`,
    `error_description` and key names, not the answer itself (`tests/test_mcp_oauth.py`). Since 3.6.0.48 it names only
    the key names on a list Halo keeps (those OAuth and OpenID Connect token answers use, and a few more) and counts
    the others, and scrubs the two fields as an MCP error text (`tests/test_security_round8c1.py`)."
  - The evidence: Read in `halo_harness/mcp/oauth.py` `_answer_shape` and `_KNOWN_ANSWER_KEYS`; pinned by
    `tests/test_security_round8c1.py` `test_oauth_answer_shape_names_known_keys_only`. No live OAuth server was run.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/ARCHITECTURE-modules.md:55-57`**
  - Was: "target: Session on a session or any section, for `/studio` and `halo studio --session`; this harness's live
    sessions; the served page's `data-live-session` mark)"
  - Now: "target: Session on a session or any section, for `/studio` and `halo studio --session`; this harness's live
    sessions; 3.6.0.48: `GET /api/boot`, keyed, the newest live session and the pack sections the page puts on
    `<html>` before its first paint, which the served page no longer names)"
  - The evidence: Read in halo_harness/studio/session_open.py (boot_data, get_boot) and halo_harness/studio/api.py;
    pinned by tests/test_studio_cli_session.py.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/ARCHITECTURE-permissions.md:13-16`**
  - Was: "For a shell command (Bash, PowerShell) Halo reads the command's own text: for Bash, whether it only reads
    (every mode allows such a command; one with a redirect, ..."
  - Now: "For a shell command (Bash, PowerShell) Halo reads the command's own text: for Bash, whether it only reads
    (every mode allows such a command on paths in the working folders, and since 3.6.0.48 one that reads outside them
    gets its own row below; one with a redirect, ..."
  - The evidence: Read in `halo_harness/permissions.py` (`_decide_bash`, `_categorize`, `_bash_outside_reads`,
    `_read_inside`, `_MODE_TABLE` row `read_outside`); pinned by `tests/test_security_round8a1.py` and
    `tests/test_security_round8a_break.py`. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/ARCHITECTURE-permissions.md:70`**
  - Was: "4. An `allow` rule match → allow."
  - Now: "4. An `allow` rule match → allow; since 3.6.0.48 not for a Bash read outside that no rule of yours names
    (row below)."
  - The evidence: Read in `halo_harness/permissions.py` (`_decide_bash`'s allow branch sends a line whose read-only
    commands no Bash allow rule names and that reads outside to `_mode_table_decision(..., category="read_outside")`);
    a probe printed `npm test && cat ~/.gitconfig` under `Bash(npm:*)`: ask in default, deny in dontAsk. Pinned by
    `tests/test_security_round8a1.py` (`test_q12_wrapped_nested_and_mixed_commands_and_the_persons_bash_rules`). Not
    run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/ARCHITECTURE-permissions.md:77`**
  - Was: "| Read-only Bash (PowerShell has no read-only list: its calls are "Everything else") | allow | allow | allow
    | allow |"
  - Now: "| Read-only Bash in a working dir (PowerShell has none: see "Everything else") | allow | allow | allow |
    allow | | Read-only Bash outside a working dir, or on a path Halo cannot place (3.6.0.48) | ask | ask | ask | deny
    |"
  - The evidence: Read in `halo_harness/permissions.py` (`_decide_bash` sends such a line to
    `_mode_table_decision(..., category="read_outside")`, the Read tool's row in `_MODE_TABLE`); pinned by
    `tests/test_security_round8a1.py`. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/ARCHITECTURE-permissions.md:114-115`**
  - Was: "With `rg` on PATH ripgrep does the walk; that, and what Glob still lists, is in
    [KNOWN-LIMITS.md](KNOWN-LIMITS.md#security)."
  - Now: "Since 3.6.0.48 Glob lists a name only when its real place is in the folder it lists, in its pattern's root
    or in a working folder: a name reached through a file link, a folder link or a junction that leads elsewhere is
    left out, and one that stays inside is listed. A Glob whose `path` or pattern names the link itself is a read
    outside the working folders, and once allowed it lists that folder. When `default`, `plan` or `acceptEdits` asks
    about a Read, Glob or Grep outside the working folders whose path, with its `.` and `..` taken away by their
    words, leads through a link elsewhere, the question's reason ends with `; <path> leads to <real place>`
    (3.6.0.48). With `rg` on PATH ripgrep does the walk; that, and what the note leaves out, is in
    [KNOWN-LIMITS.md](KNOWN-LIMITS.md#security)."
  - The evidence: Read in `halo_harness/tools/glob_tool.py` (`GlobTool.run`: the real roots of the base,
    `pattern_root` and the working folders; a match is kept when its real place, or its folder's, is one of them or
    below one, `grep_tool._real_inside`) and `halo_harness/permissions.py` (`_link_note`, `_mode_table_decision`);
    pinned by `tests/test_tools_glob_grep.py` `test_glob_never_lists_names_through_a_link_out_of_the_project`,
    `tests/test_security_round8r_links.py` `test_glob_lists_one_exact_file_outside_once_allowed` and
    `test_glob_one_exact_file_does_not_open_a_way_past_the_root`, and `tests/test_permissions.py`
    `test_a_read_outside_card_names_the_place_a_link_leads_to`. Run by a probe on Windows with junctions; not run on
    macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/ARCHITECTURE-permissions.md:131-134`**
  - Was: "After your rules, plan mode lets these reads through: Read/Glob/Grep inside a working folder, read-only
    Bash, the read tools above, WebFetch and WebSearch; it asks about a Read, Glob or Grep outside the working
    folders, as `default` does (refused where nobody can answer, as in print mode), and refuses a PowerShell command
    even when it only reads."
  - Now: "After your rules, plan mode lets these reads through: Read/Glob/Grep and read-only Bash inside a working
    folder, the read tools above, WebFetch and WebSearch; it asks about a Read, Glob, Grep or read-only Bash command
    outside the working folders, as `default` does (refused where nobody can answer, as in print mode), and refuses a
    PowerShell command even when it only reads."
  - The evidence: Read in `halo_harness/permissions.py` (`_decide_bash`: plan's write ban, then the `read_outside`
    row, plan = ask); pinned by `tests/test_security_round8a1.py`. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/ARCHITECTURE-permissions.md:165-168`**
  - Was: "`cd` tracked per segment and the `\\?\` / `\\host\C$\` spellings normalised; a `Read(path)` ask rule asks
    for the same readers. 3.4.1.2 (`permissions_bash_io.py`): Bash's `tee`, `cp`, `mv`, `install`, `ln`, `rm`,
    `unlink`, `shred`, `truncate`, `dd of=`, `curl -o`, `wget -O` and `rsync` targets are checked against Edit deny,
    and the"
  - Now: "`cd` tracked per segment and the `\\?\` / `\\host\C$\` spellings normalised; a `Read(path)` ask rule asks
    for the same readers, and since 3.6.0.48 an `Edit(path)` ask rule asks for the same writers (3.6.0.47 allowed
    `Set-Content .env x` in `auto`). 3.4.1.2 (`permissions_bash_io.py`): Bash's `tee`, `cp`, `mv`, `install`, `ln`,
    `rm`, `unlink`, `shred`, `truncate`, `dd of=`, `curl -o`, `wget -O` and `rsync` targets are checked against Edit
    deny, and the"
  - The evidence: Read in `halo_harness/permissions.py` `_decide_powershell` (the `write_hit(action="ask")` check) and
    `_decide_bash` (`_bash_write_deny_hit(command, action="ask")`), and run in a scratch engine at a51fbabb and at the
    tag; pinned by `tests/test_security_round8e1.py`
    (`test_an_edit_ask_rule_asks_about_a_powershell_write_to_its_path`) and `tests/test_security_round8a3.py`
    (test_l1086_*). Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/ARCHITECTURE-permissions.md:172`**
  - Was: "Interpreters (`python -c`, `node -e`) stay out of scope: the engine does not read code."
  - Now: Added after it, nothing removed: "Since 3.6.0.48 the rules meet more of Bash's readers and writers:
    [ARCHITECTURE-shell.md](ARCHITECTURE-shell.md)."
  - The evidence: The paragraph that lists them stands on that page (docs/ARCHITECTURE-shell.md:116-117); this page,
    which may hold 400 lines, has room for one line.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/ARCHITECTURE-permissions.md:304-307`**
  - Was: "`shell: "powershell"`, the exec form's `args` (no shell), every other field and the child's
    `CLAUDE_PLUGIN_ROOT` env var get the path as it is."
  - Now: "`"..."` or `'...'`. `shell: "powershell"` gets the path as it is, but since 3.6.0.48 a path with a character
    PowerShell reads goes in as `${env:CLAUDE_PLUGIN_ROOT}` ([KNOWN-LIMITS.md](KNOWN-LIMITS.md#security)). The exec
    form's `args` (no shell), every other field and the child's `CLAUDE_PLUGIN_ROOT` env var get the path as it is.
    Both forms run on every platform; the exec form is the recommended one (`packs/interpreter.py` `expand_hook`)."
  - The evidence: Read `halo_harness/packs/interpreter.py` `expand_hook` (the powershell branch) and
    `halo_harness/hooks.py` (every plugin hook gets `CLAUDE_PLUGIN_ROOT`); `tests/test_security_round8b2.py`
    `test_l1012_a_powershell_hook_gets_an_unusual_root_from_its_environment`. Run in Windows PowerShell 5.1 only; not
    run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/ARCHITECTURE-shell.md:95-96`**
  - Was: "those tools read `//c/x/**` as `C:/c/x/**`. `~-/x` and `~1/x` meet every Read rule, as a `$VAR` Halo cannot
    resolve does."
  - Now: Added after it, nothing removed: "On Windows, since 3.6.0.48, a word in Git Bash's own folders is also held
    against your Read and Edit rules as the folder Git Bash opens: `/tmp/x` (also `/TMP/x`) as `x` in your temp
    folder, `/usr/x`, `/etc/x` and `/mingw64/x` below Git's install folder, `/bin/x` as its `usr/bin/x` (`/dev` and
    `/proc` are not files); and a relative `cd` from your temp folder or Git's install folder that Git Bash reads
    otherwise than Windows (`cd ../../c/x` from a folder right in your temp folder) leaves the folder unknown
    ([KNOWN-LIMITS.md](KNOWN-LIMITS.md#security))."
  - The evidence: Read in halo_harness/perm_shell.py (`bash_mount_real_path`, `bash_mount_relative_path`) and
    halo_harness/permissions.py (`_bash_drive_readings`, `_cd_destination`); pinned by tests/test_security_round8a2.py
    (test_l937_*, test_m1_*) and tests/test_security_round8a_break.py (test_brk_l937_tmp_in_upper_case_on_windows).
    Windows only by design; no real Git Bash run.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/ARCHITECTURE-shell.md:103-104`**
  - Was: "A writer's relative word there meets every Edit deny rule."
  - Now: "`bypassPermissions`, as with any ask rule. A writer's relative word there meets every Edit deny rule and,
    since 3.6.0.48, every Edit ask rule. Write the folder out (`cd src && cat notes.txt`) to have the word read in
    it."
  - The evidence: Read in halo_harness/permissions.py (`_decide_bash`: `_bash_write_deny_hit(command, action="ask")`;
    a relative target with no known folder gets `_first_path_rule`); run in a scratch engine by this pass;
    tests/test_security_round7_paths.py holds the deny side (`cd $X && echo k >> authorized_keys`), no test holds the
    ask side. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/ARCHITECTURE-shell.md:104`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "Since 3.6.0.48 Halo reads a model's Bash call from the folder the
    Bash tool's shell is in, which an earlier call's `cd` may have moved; up to 3.6.0.47 it read every line from the
    session's folder. After an allowed `cd ~`, a later `cat .ssh/id_rsa` meets a rule `Read(~/.ssh/**)`, a later `ls`
    or `git status` is a read outside the working folders
    ([below](ARCHITECTURE-shell.md#reads-outside-the-working-folders-36048)), a `git` command is judged by the config
    of the repository it runs in, and in `acceptEdits` a later `touch n.txt` is asked. Within the line Halo follows a
    `cd` as bash runs it, where 3.6.0.47 followed every `cd` it could read. After a `cd` in a `#` comment (`cd ~; ls #
    ; cd <project>` with `cat .ssh/id_rsa` on the next line), a `cd` in the last stage of a pipeline and a `cd` in a
    loop body, the folder is not known. A `cd` that may or may not run (`cd ~; false && cd <project>; cat
    .ssh/id_rsa`, `test -d sub && cd sub; cat y.txt`, a `cd` in an `if` or `case` branch) leaves each folder the shell
    may be in: Halo reads each later relative word in each of them, so a Read or Edit rule that matches from one of
    them matches, and the read is inside the working folders only when it is inside from each (with more than eight
    such folders, or one Halo cannot follow, the folder is not known). An `else` or `elif` is read where the `if`'s
    condition left the shell: `if cd sub; then cat y.txt; else cat x.txt; fi` reads `x.txt` where the line began. A
    `cd` in an earlier stage of a pipeline moves nothing, and after a list sent to the background with `&` the folder
    is the one the list began in. `builtin cd X` and `command cd X` are read as `cd X`. Each of the lines above with
    `cat .ssh/id_rsa` meets `Read(~/.ssh/**)` now, in every mode. `cd sub && ls`, `cd sub; cat y.txt` and `make && cd
    sub && ls` are read in `sub` as before: Halo takes a `cd` that no `if`, `||` or `!` tests to succeed (`cd sub &&
    make || cat y.txt` reads `y.txt` in `sub`). `cd sub || exit; ls` is read in `sub` and where the line began: Halo
    does not read `exit` as the end of the line. Halo deletes a backslash at the end of a line, outside single quotes,
    as bash does before it reads the words (`cat ..\` with `/x` on the next line is read as `cat ../x`); the read-only
    list does not, so `cd sub && \` with `cat a.py` on the next line is asked about in `default`, as in 3.6.0.47. A
    line you type with `!` is read from the session's folder ([KNOWN-LIMITS.md](KNOWN-LIMITS.md#security))."
  - The evidence: Read in `halo_harness/permissions.py` (`_bash_cwd_walk`, `_walk_union`, `_walk_cd`,
    `_join_bash_continuations`, `_bash_start`) and `halo_harness/agent/policy_gate.py` (`shell_folder`); a probe of
    the engine printed the folders of each example line and a deny for each under `Read(~/.ssh/**)`. Pinned by
    `tests/test_security_round8a1.py`, `tests/test_security_round8a_break.py`, `tests/test_security_round8r_bash1.py`
    (`test_a_cd_that_may_not_run_keeps_both_folders`, `test_else_branch_runs_where_the_condition_left_the_shell`,
    `test_line_continuation_does_not_hide_a_path_from_a_read_rule`). The real Bash tool was not run. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/ARCHITECTURE-shell.md:106-107`**
  - Was: "Halo holds what a Bash command writes or removes (...) against your Edit deny rules."
  - Now: "Halo holds what a Bash command writes or removes (a redirect's target, and the targets of `tee`, `cp`, `mv`,
    `rm` and the other writers [ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md) lists) against your Edit
    deny rules and, since 3.6.0.48, your Edit ask rules: under an ask rule `Edit(.env)`, `echo x > .env` is asked
    about in `auto` too."
  - The evidence: Read in halo_harness/permissions.py (`_decide_bash`, the ask check with
    `_bash_write_deny_hit(command, action="ask")`); pinned by tests/test_security_round8a3.py
    (test_l1086_an_edit_ask_rule_asks_about_a_bash_write). Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/ARCHITECTURE-shell.md:116-117`**
  - Was: "`rm -rf build/*` is not held to `Edit(.env)`: as in bash, its `*` names no dot file. With no Edit path rule
    nothing changes, and an Edit ask rule does not ask about a shell write
    ([KNOWN-LIMITS.md](KNOWN-LIMITS.md#security))."
  - Now: "`rm -rf build/*` is not held to `Edit(.env)`: as in bash, its `*` names no dot file. Since 3.6.0.48 a folder
    that `rm -r`, `mv` or `rsync --delete` takes away is walked, and each file below it is held against your Edit
    rules: under `Edit(.env)`, `rm -rf build/*` is refused when a folder in `build` holds a `.env`. With no Edit path
    rule nothing changes ([KNOWN-LIMITS.md](KNOWN-LIMITS.md#security)). Since 3.6.0.48 (`permissions_bash_io.py`) Read
    rules also meet the file of `source` / `.`, the local sources of `scp`, `rsync` and `zip` and the files below a
    folder `mv` moves (a folder's files with `-r` or `rsync -a`; not those in a `.git` or `node_modules` below it),
    the files curl and wget send or read (`-d @F`, `-F x=@F`, `-T`, `-K`, `-w @F`, `--post-file`, `-i`, `--config`
    ...), and `fold`, `fmt`, `expand`, `unexpand`, `pr`, `column`, `comm` and `tsort`; Edit ask rules meet every Bash
    write target above as Edit deny rules do, and Edit rules of both kinds also meet `sed -i`'s files, `&>`, `>|` and
    `>&` targets, each file below a folder that `rm -r`, `mv` or `rsync --delete` takes away, and the sources of
    `rsync --remove-source-files`."
  - The evidence: Read in halo_harness/permissions_bash_io.py (`removed_trees`) and halo_harness/permissions.py
    (`_tree_write_hit`); pinned by tests/test_security_round8a3.py (test_l1081_*) and
    tests/test_security_round7_paths.py (test_everyday_writes_are_decided_as_before keeps `rm -rf build/*` with the
    `.env` in `build` itself). Not run on macOS. The paragraph added after it (what Read and Edit rules meet in Bash
    since 3.6.0.48): Read in halo_harness/permissions_bash_io.py (`read_sources`, `write_targets`, `removed_trees`,
    `_sed_in_place_files`, `_curl_sources`, `_wget_sources`) and halo_harness/permissions.py (`_BASH_FILE_READERS`,
    `_REDIRECT_OUT_RE`, `_tree_write_hit`, `_dir_rule_hit` skipping `.git` and `node_modules`); pinned by
    tests/test_security_round8a2.py, tests/test_security_round8a3.py, tests/test_security_round8a_break.py,
    tests/test_security_round8a4.py and tests/test_security_round8r_bash2.py. The `.git` / `node_modules` skip was run
    in a scratch engine, no test holds it. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/ARCHITECTURE-shell.md:124-125`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "## Reads outside the working folders (3.6.0.48) Up to 3.6.0.47 every
    mode allowed a Bash command that only reads (`ls`, `cat`, `head`, `grep`, `find`, `git status` ...) whatever path
    it named. Since 3.6.0.48 Halo reads the paths such a command names: the operands of `ls`, `cat`, `head`, `tail`,
    `wc`, `stat`, `grep`, `diff`, `du` and the other readers of the list (`realpath` and `readlink` too), `find`'s
    start folders (also after `--`), and for `git` the folder it runs in, the folders git's `-C`, `--git-dir` and
    `--work-tree` name, the file of `git config -f`, the operands of `git diff` (with or without `--no-index`; without
    it, not a word that holds a `$`) and the file `git blame --contents` names. `ls`, `du`, `find`, `git` and a
    recursive `grep` that name no path read the folder the shell is in. A command that reads no file (`echo`, `pwd`,
    `which`, `df`, `basename`) is decided as before. When a path is outside the working folders the line gets the row
    of a Read outside them: asked in `default`, `acceptEdits` and `plan`, refused in `dontAsk` and where nobody can
    answer (in `halo -p` as a recorded permission denial); `auto` and `bypassPermissions` allow it as before. In
    `default` this is what Claude Code does for most read-only commands on paths outside the working directories; the
    `acceptEdits` and `plan` answers are Halo's row for a read outside. So `cat /etc/os-release`, `ls ..`, `cd .. &&
    ls`, `ls ~`, `cat ~/.gitconfig`, `du -sh ~`, `grep -r x /usr/include`, `find / -name x` and `git diff
    ../other/a.txt a.txt` are asked in `default`, where 3.6.0.47 allowed them; `ls`, `cat README.md`, `head -n 5
    x.txt`, `grep -r x .`, `git status` and `diff a.txt /dev/null` in the project are allowed as before. A plain `cd`
    is allowed as before. A path Halo cannot place counts as outside: a word that still holds a `$`, a backquote or a
    `~` once `~`, `$HOME` and `$PWD` are read (`cat $FOO/x`, `cat ~other/x`), a relative word in a folder Halo does
    not know ([above](ARCHITECTURE-shell.md#paths-in-a-bash-command)), a glob that climbs with `..` after its first
    wildcard (`cat */../../x.txt`), and on Windows a network path and Git Bash's own folders (`ls /tmp`,
    [KNOWN-LIMITS.md](KNOWN-LIMITS.md#security)). Any other glob is rated by the files it matches when Halo decides
    (up to 200; a link in the working folders that leads out counts where it leads), and also by its literal folder
    when it matches nothing or more than 200, so `cat ../*/x.txt` that matches only a file in the working folders is
    allowed. The words `xargs` hands to a reader count as outside too (`cat list.txt | xargs cat`, `git diff
    --name-only | xargs cat`, `find -L . | xargs cat`: asked in `default` and `acceptEdits`, refused in `plan` and
    `dontAsk`), unless the stage before it in the pipeline lists paths in the working folders: `find` without `-L`,
    `-follow`, `-printf`, `-ls`, `-exec` or another option that prints or runs, `git ls-files` without `--format`,
    `ls`, or a `grep` that lists the files it read (`-l` or `-L`), does not follow links (no `-R`) and has no other
    option than value-less ones Halo knows (`-r`, `-i`, `-n` ...; not `-c`, `-e` or `-m`). `find . -name '*.py' |
    xargs grep x`, `git ls-files | xargs wc -l` and `grep -rl x . | xargs wc -l` are allowed as before (in `plan`
    refused, as before). Inside are the working folders (an added one too), this session's tool-results folder, in
    plan mode the plan file, and by their text `/dev/null`, `/dev/zero`, `/dev/random`, `/dev/urandom`, `/dev/stdin`,
    `/dev/stdout`, `/dev/stderr` and `/dev/tty` (nothing else under `/dev`). The temp folder is not inside: that is
    Halo's own choice. A Read allow rule of yours that covers the path (for a folder, the folder or what is in it)
    keeps the line allowed, also Halo's own choice; a bare `Read` allow rule covers a path Halo cannot place too. For
    a line whose commands only read, the card's "Yes, always" proposes a Read rule for each folder the line reads
    (`Read(//<folder>/**)`), which allows the line from then on; for a line with a path Halo cannot place it proposes
    `Bash(<command>:*)` as before, and for any other line (`npm test && cat /etc/x`, `echo $(cat /etc/x)`) a Bash rule
    for its other commands, which leaves the read outside asked. A command one of your Bash allow rules names is left
    to that rule (`Bash(cat:*)` allows `cat /etc/x`), and a bare `Bash` allow rule allows the line, as before. A
    wrapped command (`timeout 5 cat /etc/x`), one inside `$( )` (`echo $(cat /etc/x)`) and the commands of a line
    whose other commands an allow rule of yours covers (`npm test && cat /etc/x` under `Bash(npm:*)`) are read the
    same way. A workflow run's command consent lifts that ask for the agents it names, as it lifts every other ask a
    mode makes for a command: such an agent can run any program, and a program reads any file. Without consent, and
    for an agent the consent does not name, the line is refused where nobody can answer. Consent lifts no rule of
    yours that asks or denies, and no Read, Glob or Grep outside the working folders. A program that opens files by
    itself is not read for paths: [KNOWN-LIMITS.md](KNOWN-LIMITS.md#security)."
  - The evidence: Read in `halo_harness/permissions.py` (`_decide_bash`, `_categorize`, `_ro_path_words`,
    `_git_path_options`, `_bash_outside_reads`, `_read_inside`, `_RO_DEVICE_NAMES`, `_xargs_input_placed`,
    `_grep_lists_files`, `suggest_rule`) and `halo_harness/crew/run_consent.py` (`lift`); pinned by
    `tests/test_security_round8a1.py`, `tests/test_security_round8a_break.py`, `tests/test_security_round8a4.py`,
    `tests/test_security_round8r_reads.py` and `tests/test_security_round8r_consent.py`. That Claude Code asks in
    Manual mode about most such commands is from the record of its documentation checked 2026-12-30. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/ARCHITECTURE-shell.md:147-148`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "Since 3.6.0.48 a deny or ask rule on a name also meets, from
    PowerShell, the text of `bash -c '...'` (also `sh`, `zsh`, `dash` and `ksh`, named by a path or with `.exe`) and
    the command line `wsl` runs (after its options, `--` or a `~`), read as PowerShell reads it and as Halo reads a
    Bash line: under `PowerShell(python:*)`, `bash -c 'FOO=1 python x'`, `bash -c 'env python x'`, `wsl python x` and
    `wsl ~ python x` are refused, and `wsl --list` and `bash -c 'ls'` are decided as before. The same rules meet a
    call whose name is built from quoted text (`& ("New" + "-Item") x`, ``& ("Ne`w" + "-Item") x``, `& ("{0}-{1}" -f
    "New","Item") x`), also with a group or a variable right after it (`& ("New" + "-Item")(x)`, `& ("New" +
    "-Item")$x`), with a line break inside the group (`& ('New'+` on one line, `'-Item') x` on the next) and after an
    assignment (`$r = & ("New" + "-Item") x`); a command word with a bracket right after it (`New-Item(x)`,
    `&New-Item(x)`, `& 'New-Item'(x)`); a command after a resource block inside a `configuration` (`configuration C {
    File f { } Remove-Item x }`, also after an attribute such as `[DscLocalConfigurationManager()]`); and a command on
    the line after a `#` that follows an assignment's `=`, an operator after it or a value (`$a=#'`, `$a=1+#'`,
    `$a=$b#'`, `[int]$x#'`), which PowerShell reads as the start of a comment. In a command's arguments (`Write-Output
    a#b`) a `#` is text, as in PowerShell. 3.6.0.47 gave each of these the mode's answer (allowed in `auto`). A call
    on another expression that holds no variable and no command (`& ("New","Item" -join "-") x`, `&
    ("New_Item".Replace("_","-")) x`) is asked about while you have any PowerShell deny or ask rule (refused in
    `dontAsk`), as `iex` is; 3.6.0.47 allowed it in `auto` and refused it in `plan`, where it is now asked. A name
    that exists only when the line runs (`& $n x`, `& (Get-Command New-I*) x`, `& "$p-Item" x`) is not read. Past
    three nested `cmd /c`, `powershell -Command` or `Start-Process` texts, a line meets the first of your PowerShell
    deny or ask rules, whatever program it names: under `PowerShell(New-Item:*)`, `cmd /c cmd /c cmd /c cmd /c dir` is
    refused, where 3.6.0.47 allowed it in `auto`. Halo's reading of these lines was compared with the parser of
    Windows PowerShell 5.1; PowerShell 7 was not tried. For Read and Edit rules, since 3.6.0.48 a PowerShell write to
    a target Halo cannot place (a `$` word other than `$HOME`, `$env:USERPROFILE`, `$env:HOME` and `$PWD`, a group
    such as `(Join-Path $d .env)`, a splat such as `@p`) meets the first Edit rule, as a Bash one does: under
    `Edit(.env)` as a deny rule, `Set-Content $f x`, `Remove-Item $tmp` and `python -m unittest | Out-File
    $env:TEMP\o.txt` are refused in every mode, where 3.6.0.47 allowed them in `auto`. The second word of
    `Set-Content` and `Add-Content` is their value, not a path: `Set-Content out.txt $x` is decided as before. After a
    folder change Halo cannot follow (`Set-Location $d`, `Set-Location (Join-Path $PWD secret)`, a location piped in
    such as `'secret' | Set-Location`, and a `Set-Location` or `Push-Location` with no path word), a relative reader's
    or writer's word meets the first Read or Edit rule: `Push-Location; Get-Content a.txt` is refused under
    `Read(secret/**)` as a deny rule, where 3.6.0.47 allowed it in `auto`. A folder that `Remove-Item`, `Move-Item`,
    `Rename-Item` (its item named by position or by `-Path`) or `[IO.Directory]::Delete` / `::Move` takes away is held
    with every file and folder in it, and a copy or move into a folder by the name it lands under. A wildcard word is
    listed as PowerShell lists it: its `*` names a dot file too (`Get-Content secret/*` meets `Read(secret/.env)`,
    which 3.6.0.47 allowed in `auto`), and `[!a]` is the set of `!` and `a`; a word that names nothing here or more
    than 200 files, or a set Halo cannot read (`[z-a]`), is held by its folder, as for Bash. With no Read or Edit path
    rule nothing changes. What stays open is on [KNOWN-LIMITS.md](KNOWN-LIMITS.md#security)."
  - The evidence: Read in `halo_harness/perm_ps.py` (`const_head`, `_call_group`, `_constant_call`, `expression_mode`,
    `as_read`), `halo_harness/perm_ps_allow.py` (`_texts`, `_parse`), `halo_harness/permissions.py` (`ps_candidates`,
    `powershell_deny_or_ask_matches`, `_decide_powershell`) and `halo_harness/permissions_ps.py`, and run in a scratch
    engine at a51fbabb and at the tag; pinned by `tests/test_security_round8e1.py`, `tests/test_security_round8e2.py`,
    `tests/test_security_round8e_break.py` and `tests/test_security_round8r_ps2.py` (the built name with a group, a
    variable, a line break or an assignment; the `#` after a value; `Write-Output a#b`). How PowerShell reads the
    lines was asked of Windows PowerShell 5.1's parser (by the fixers, the breaker and the drafter); PowerShell 7 and
    Linux pwsh were not run. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/ARCHITECTURE-shell.md:161-167`**
  - Was: "A write to another file (`echo checked >> out.txt`, `python -m unittest > /tmp/out.$$`) and a PowerShell
    write to a target Halo cannot place (`Add-Content $f checked`, `python -m unittest | Out-File $env:TEMP\o.txt`; it
    places `$HOME`, `$env:USERPROFILE`, `$env:HOME` and `$PWD`) run under consent as before."
  - Now: "(`if ($ok) { 'a' } Add-Content protected/ledger.txt checked`), which 3.6.0.45 let run too. Since 3.6.0.48 it
    also holds for a PowerShell command that writes to a target Halo cannot place (`Add-Content $f checked`, `python
    -m unittest | Out-File $env:TEMP\o.txt`; it places `$HOME`, `$env:USERPROFILE`, `$env:HOME` and `$PWD`): they stay
    asked, and 3.6.0.47 let them run. A write to another file (`echo checked >> out.txt`, `python -m unittest >
    /tmp/out.$$`, `Set-Content notes.txt x`) runs under consent as before. With no ask rule for changes, consent lets
    each of these run, but not one an Edit deny rule refuses: since 3.6.0.48 that includes a PowerShell write to a
    target Halo cannot place. The refusals added in 3.6.0.46 and 3.6.0.48 are tested on stand-ins only, in the
    engine's own check of a command's writes (the Bash one and the 3.6.0.48 PowerShell one as consent reads it, under
    an ask rule; the 3.6.0.46 PowerShell one under a deny rule): no real run has shown any of them."
  - The evidence: Read in `halo_harness/crew/run_consent.py` (`lift` keeps the ask when
    `permissions_ps.write_hit(engine, command, action="ask")` finds a rule) and `halo_harness/permissions_ps.py`
    `_hit`; pinned by `tests/test_security_round8e1.py`
    `test_a_run_consent_does_not_lift_an_ask_for_an_unplaced_powershell_write` (a stand-in session). No real workflow
    run. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/ARCHITECTURE-shell.md:171`**
  - Was: "Every mode allows a Bash command that only reads (the table is on"
  - Now: "Every mode allows a Bash command that only reads on paths in the working folders (the table is on"
  - The evidence: Read in `halo_harness/permissions.py` (`_decide_bash`, `_categorize`); pinned by
    `tests/test_security_round8a1.py`. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/ARCHITECTURE-shell.md:197-198`**
  - Was: "names a program, `git status` is asked in `default`, an allow rule `Bash(git status:*)` allows it in
    `default`, `acceptEdits` and `dontAsk`, and `plan` refuses it with the line that the command writes."
  - Now: Added after it, nothing removed: "Since 3.6.0.48 the same holds for a gh command that only reads (`gh pr
    view`, `gh pr status`, `gh pr list`, `gh issue list`, `gh repo view`, `gh run list`, `gh auth status` and the
    others): in a repository whose own config names a program or whose hooks folder holds a `post-index-change` hook
    it is asked in `default` and `acceptEdits` and refused in `plan` and `dontAsk` (`auto` and `bypassPermissions`
    allow it), where 3.6.0.47 allowed it in every mode. A gh command after a `cd` Halo cannot follow (`cd $X && gh pr
    view 1`) is decided so in every folder, a plain repository and a folder that is no repository too, as `cd $X &&
    git status` already was. An allow rule of yours (`Bash(gh pr status:*)`) allows it again in `default`,
    `acceptEdits` and `dontAsk`, not in `plan`. The keys git uses only to reach a remote do not count for gh, except
    in a partial clone; gh's own config is not read ([KNOWN-LIMITS.md](KNOWN-LIMITS.md#security)). A git or gh word
    written with quotes or a backslash the shell removes (`g''it status`, `g''h pr status`, `g\h pr status`) counts as
    git or gh for this check (3.6.0.48); 3.6.0.47 allowed those spellings there in every mode. Since 3.6.0.48 the
    submodules read include a nested repository that the index records with no `.gitmodules` entry (one added with
    `git add`); a split index (`git update-index --split-index`) is read with the shared index it names, and a
    repository whose index Halo cannot read (among them a split index whose shared index is missing) counts as one
    whose config names a program. Also since 3.6.0.48 a Git LFS extension (`lfs.extension.<name>.clean` or `.smudge`)
    names a program, a Git LFS custom transfer agent (`lfs.customtransfer.<name>.path`) is one of the keys git uses
    only to reach a remote, and those keys count for a git command with `--filters` too (`git cat-file --filters`,
    which runs the filters, Git LFS among them). A gh command with `--web`, or with the short flag `-w` (`gh pr view
    12 -w`; not `gh run list -w`, which names a workflow), opens your browser and is not one that only reads in any
    folder (3.6.0.48; `--web=false` counts too): it is asked in `default` and `acceptEdits` and refused in `plan` and
    `dontAsk`, where 3.6.0.47 allowed it; an allow rule of yours for the command (`Bash(gh pr view:*)`) allows it
    outside `plan`."
  - The evidence: `halo_harness/permissions.py` `_git_runs_repo_program`, `_gh_read_only` and `_gh_opens_browser`, and
    `halo_harness/perm_gitconfig.py` `_runs` and `_gitlinks` (`tests/test_security_round8b1.py`,
    `tests/test_security_round8b4.py`, `tests/test_security_round8b_break.py`, `tests/test_security_round8r_git.py`:
    `test_gh_web_is_not_a_form_that_only_reads`, `test_cat_file_filters_counts_the_remote_only_keys`,
    `test_lfs_extension_in_the_repo_config_makes_git_status_not_read_only`,
    `test_a_split_index_with_no_program_is_read_only`, `test_a_split_index_whose_shared_index_is_missing_is_doubted`;
    these tests hold the four manual modes only, and `auto`, `bypassPermissions`, `--web=false` and the allow rule on
    `--web` come from an engine probe). gh itself was not run. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/COMMANDS-health.md:271-280`**
  - Was: "`--history` scans every DISTINCT blob any ref of the clone reaches instead (each one exactly once), reported
    as `commit:path:line: <kind>: <masked excerpt>` at the earliest commit that introduced it, plus a summary split
    into paths to purge entirely (e.g. a stray cache file) versus paths that stay with text needing replacement;
    `--since REV` leaves out everything REV reaches. `--commits` (3.4.1.2) reads every commit's author and committer
    address and its message: an address that is not a GitHub noreply one, masked and counted per address, and a
    private term in a message, by its number; it exits 1 only for a commit not yet on `origin/master`. Every mode
    first says whether your private term list was loaded (`name checks: ON` / `OFF`, docs/PRIVACY.md), the name terms
    cover the whole tree, and files that are not text are counted as not checked. `--json` gives the same fields as
    one JSON object instead of text lines, for feeding a history-rewrite plan. An allowlist at
    `tests/privacy_scan_allowlist.txt` (one exact, already-vetted fake value per line) exempts deliberate fixture
    values from either mode."
  - Now: "`--history` scans every DISTINCT blob any ref of the clone reaches instead (each one exactly once; since
    3.6.0.48 in a partial clone only those on this computer), reported as `commit:path:line: <kind>: <masked excerpt>`
    at the earliest commit that introduced it, plus a summary split into paths to purge entirely versus paths that
    stay with text needing replacement; `--since REV` leaves out everything REV reaches. `--commits` (3.4.1.2) reads
    every commit's author and committer address and its message: an address that is not a GitHub noreply one, masked
    and counted per address, and a private term in a message, by its number; it exits 1 only for a commit not yet on
    `origin/master`. Every mode first says whether your private term list was loaded (`name checks: ON` / `OFF`,
    docs/PRIVACY.md), the name terms cover the whole tree, and files that are not text are counted as not checked.
    `--json` gives the same fields as one JSON object instead of text lines, for feeding a history-rewrite plan. An
    allowlist at `tests/privacy_scan_allowlist.txt` (one exact, already-vetted fake value per line) exempts deliberate
    fixture values from either mode."
  - The evidence: `halo_harness/privacy_scan.py` `distinct_blobs_and_paths` runs `rev-list --objects
    --missing=allow-promisor` through `git_own.command` (`tests/test_security_round8b1.py`
    `test_halo_audit_of_a_partial_clone_scans_the_blobs_it_has_and_fetches_none`, a real blobless clone; it skips
    where git makes none). Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/COMMANDS-local.md:172`**
  - Was: "command line, then polls `/health` until it answers and prints the URL and the `hf:local/<model>` ref the
    catalog lists"
  - Now: "command line (3.6.0.48: `--api-key-file <key file>` for a llama-server, `--api-key ***` for a build without
    that option), then polls `/health` until it answers and prints the URL and the `hf:local/<model>` ref the catalog
    lists"
  - The evidence: Read in halo_harness/local_hf_serve_cli.py cmd_serve (prints info.argv, then info.say) and
    halo_harness/providers/local_server.py start (llama_argv with key_file; on a refused --api-key-file a second spawn
    whose shown argv is _redact(real), and say ends with KEY_ARGV); pinned by tests/test_security_round8d2.py. No real
    llama-server was run.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/COMMANDS-main-io.md:169-174`**
  - Was: "reads the drive (`file:///C%3A/x` is `C:\x`), and an address it cannot read as one path of this computer (a
    host other than `localhost`, as in `file://server/share/x`, more slashes than `file:///`, or `%2F` or `%5C` in its
    path) is refused by any Read deny rule, asked about under a Read ask rule, and else decided as a Read outside the
    working folders. An open, read or screenshot of an address with another scheme than http, https or `file:`
    (`javascript:`, `data:`; `about:blank` is a web address) is decided as a change, which plan mode refuses, and a
    `domain:` rule matches http and https addresses only, and none with a `\` in its host part. Halo looks for Google"
  - Now: "reads the drive (`file:///C%3A/x` is `C:\x`), and an address it cannot read as one path of this computer (a
    host other than `localhost`, as in `file://server/share/x`, more slashes than `file:///`, `%2F` or `%5C` in its
    path, or, since 3.6.0.48, a path that starts with a drive's share name, as in `file://localhost/c$/x`) is refused
    by any Read deny rule, asked about under a Read ask rule, and else decided as a Read outside the working folders.
    An open, read or screenshot of an address with another scheme than http, https or `file:` (`javascript:`, `data:`;
    `about:blank` is a web address) is decided as a change, which plan mode refuses, and a `domain:` rule matches http
    and https addresses only, and none with a `\` in its host part. Since 3.6.0.48, after a Browser action and before
    its answer gives the page's text or picture, Halo reads the page's live address and the address of each frame in
    it, and decides each `file:` address other than the one the call was decided on as a Read of that file. When that
    Read is denied the answer is `Permission denied: <reason> (the page shows <address>)`; when it would ask the
    answer is `Permission denied: the page shows <address>, which was not asked about (<reason>); open that address to
    be asked`. Neither gives the page's text or picture, or the `js` action's result, and the action (an open, a
    click, a script) has already run. Up to 3.6.0.47 a page that had moved itself to a `file:` address, or showed one
    in a frame, was answered. To see such a file, open its address: that open is decided as a Read of it. What this
    check leaves open is in [KNOWN-LIMITS.md](KNOWN-LIMITS.md#security). Halo looks for Google"
  - The evidence: Read in `halo_harness/tools/browser.py` (`live_refusal`, `BrowserTool.run`),
    `halo_harness/browser_cdp.py` (`frame_urls`) and `halo_harness/permissions.py` (`browser_address_kind`,
    `browser_file_read`); pinned by `tests/test_browser_tool.py`
    `test_a_read_or_screenshot_is_held_to_the_live_page_and_its_frames`, `tests/test_browser_tool_real.py` (a real
    Chrome, Linux box only) and `tests/test_security_round7_paths.py`
    `test_a_file_address_through_a_drive_share_name_is_a_read_halo_cannot_place`. No browser was started on Windows;
    not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/COMMANDS-mcp.md:70-81`**
  - Was: "Since 3.6.0.46 `mcp list` and `mcp get` show these parts of a stdio server's args as `<redacted>`: the value
    after a flag whose name ends in a secret word (`--token X`, `--api-key=X`, `--accessToken X`, `--auth`, `--pat`,
    `--password`, `--pass`, `--cookie`, also written `/token X`), the value of an `-e NAME=value` or `--env
    NAME=value` pair, each value in the query or the fragment of a url in an arg (`https://host/mcp?key=<redacted>`),
    the value (8 characters or more) of an environment variable of Halo's whose name ends in such a word, and the key
    shapes Halo's redaction knows. An arg that holds none of these prints as written, for example a value after `-t`,
    `-k`, `--port`, `--token-file`, `--tokenizer` or `--max-tokens`. An arg that starts with `-` is read as a flag,
    never as the value of the flag before it: after `--token`, an arg `-abc` prints."
  - Now: "Since 3.6.0.48 `mcp list`, `mcp get` and `/mcp` show a stdio server's command and args as the entry writes
    them, before `${VAR}` is filled in, and `mcp fix` names the command so: `-t ${MY_TOKEN}` prints as it stands, and
    a plugin's `${CLAUDE_PLUGIN_ROOT}/server.js` too, not the expanded path (up to 3.6.0.47 they showed the values
    filled in). In the command and the args they show as `<redacted>` the value after a flag whose name ends in a
    secret word (`--token X`, `--api-key=X`, `--accessToken X`, `--auth`, `--pat`, `--password`, `--pass`, `--cookie`,
    also written `/token X`), since 3.6.0.48 also one that starts with `-` (up to 3.6.0.47 it printed); the value of
    an `-e NAME=value` or `--env NAME=value` pair; each value in the query or the fragment of a url in an arg
    (`https://host/mcp?key=<redacted>`); the value of an environment variable whose name ends in such a word (inside a
    longer arg from 8 characters on, and since 3.6.0.48 a whole arg or its part after `=` at any length); and the key
    shapes Halo's redaction knows. `mcp list`, `mcp get` (its url line too) and `/mcp` also count your settings files'
    `env` blocks there; the fix line of `mcp fix` and of `/mcp`, and `mcp add`'s confirmation line, count only the
    environment Halo runs with. Since 3.6.0.48 they also hide a whole arg, its part after `=`, and a path segment of a
    url in an arg, that looks random. A value of 20 characters or more looks random when it is made only of letters,
    digits and `_ . + = ~ -` and holds a lower case letter, an upper case letter and a digit, or when it holds a UUID,
    a run of 32 or more hex digits, or a run of 40 or more base64 characters (letters, digits, `+`, `/`) with a lower
    case letter, an upper case letter and a digit; a run counts only when no letter, digit or `_` stands right before
    or after it. So a UUID, a commit id and a name such as `--name=Project_Alpha-Release-2` read `<redacted>` too, and
    so does the arg after a secret-named switch that takes no value (`--auth --port 8080` reads `--auth <redacted>
    8080`). A name of lower case words, digits and `- _ .` (`server-postgres-v2.1.0`,
    `my-database-2024-backup.sqlite`) prints at any length when it holds none of those runs. An arg that none of these
    masks catches prints as written, after `-t`, `-k`, `--port`, `--token-file`, `--tokenizer` or `--max-tokens` too:
    for example a key under 20 characters (`-t svcValue1`), one that lacks a lower case letter, an upper case letter
    or a digit, one under 40 characters with a `/` or a `:` in it, and a key inside a path that is not a url
    (`/opt/<key>/run`) when the path as a whole does not look random. Give a server its token in the entry's `env`, or
    as a `${VAR}`. A remote server's url is shown with its `${VAR}` filled in, cut to scheme://host:port/path; a path
    segment that looks random, and the value (8 characters or more) of a secret-named variable, read `<redacted>`
    there. `mcp add`'s confirmation line masks the args and cuts a url the same way, and the file keeps what you
    typed; the deep dive's prompt masks the entry by its own rules (`***`, see
    [TROUBLESHOOTING.md](TROUBLESHOOTING.md)) and `halo media`'s status masks it as `mcp list` does."
  - The evidence: Read in `halo_harness/mcp_cli.py` (`shown_args`, `shown_command`, `_shown_url`, `_cmd_list`,
    `_cmd_get`, `_cmd_add`, `fix_line_for`), `halo_harness/commands/builtins.py` `_cmd_mcp`,
    `halo_harness/tui/dialogs/mcp_status.py` `_session_env`, `halo_harness/redact.py` `looks_random`,
    `halo_harness/mcp/doctor_deep.py` `_masked_args`, `halo_harness/media/setup_cli.py` `shown_entry`; pinned by
    `tests/test_security_round8c1.py` `test_looks_random_rule`, `tests/test_security_round8c2.py`
    (`test_the_display_rule_on_args`, `test_mcp_add_echo_is_masked`, `test_deep_dive_masks_command_and_dash_value`,
    `test_media_status_masks_the_entry`, `test_list_get_fix_show_the_entry_as_written`) and
    `tests/test_security_round8r_mcp.py` (`test_mcp_get_hides_a_settings_env_secret_in_the_url`,
    `test_slash_mcp_and_tui_hide_a_settings_env_secret_in_the_url`). Studio's media page and a real server were not
    run; not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/COMMANDS-mcp.md:177-180`**
  - Was: "the error line names the answer's `error` and `error_description` (200 characters of each at most) and the
    names of its keys, and no other value (3.6.0.46; before, it showed the whole answer, a refresh token in it
    included)."
  - Now: "the error line names the answer's `error` and `error_description` (200 characters of each at most) and the
    names of its keys, and no other value (3.6.0.46; before, it showed the whole answer, a refresh token in it
    included). Since 3.6.0.48 it names only the key names on a list Halo keeps (those OAuth and OpenID Connect token
    answers use, and a few more) and counts the others (`keys: token_type, 2 other keys`), as a server's own key name
    may hold a token, and the two fields are scrubbed as an MCP error text is. A discovery that fails names, in one
    line, the address it asked, cut to scheme://host:port/path: since 3.6.0.48 that address is built from the server's
    host and port, without the userinfo its url may carry."
  - The evidence: Read in `halo_harness/mcp/oauth.py` (`_answer_shape`, `discover_endpoints`; the tag's
    `discover_endpoints` built the address from the url's whole netloc); pinned by `tests/test_security_round8c1.py`
    (`test_oauth_answer_shape_names_known_keys_only`, `test_oauth_discovery_never_shows_userinfo`). No live OAuth
    server was run.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/COMMANDS-mcp.md:248`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "Since 3.6.0.48 `L` shows each line of the log scrubbed as an MCP
    error text is, with the values of 8 characters or more of the server's config as its file writes them (its header
    values, its env values whose names read as a credential or that look random, its url's userinfo, query and
    fragment values) read as `***`; the file keeps what a stdio server wrote to it
    ([KNOWN-LIMITS.md](KNOWN-LIMITS.md#security) says where that stops)."
  - The evidence: Read in `halo_harness/tui/dialogs/mcp_status.py` `action_show_log`, `halo_harness/controller.py`
    `resolve_mcp_config` and `halo_harness/mcp/manager.py` `tail_server_log`; the reader is pinned by
    `tests/test_security_round8c1.py` `test_server_log_tail_scrubbed_and_file_private` and
    `tests/test_security_round8c4.py` `test_the_log_tail_masks_the_known_values_it_is_given`. The TUI's `L` view
    itself was not run or driven by a test.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/COMMANDS-packs.md:116-118`**
  - Was: "`halo pack enable <id>` turns the pack on and prints what it requests (3.4.1.2: `--grant-all` on a pack Halo
    does not ship says each grant that runs its code and asks once in a terminal, else needs `--yes`; `--grant NAME`
    is the yes)."
  - Now: "`halo pack enable <id>` turns the pack on and prints what it requests (3.4.1.2: `--grant-all` on a pack Halo
    does not ship says each grant that runs its code, since 3.6.0.48 each `mcp:<server>` too, and asks once in a
    terminal, else needs `--yes`; `--grant NAME` is the yes)."
  - The evidence: Read `halo_harness/packs/grants.py` `enable` and `power_lines` (`is_power` true for `mcp:`);
    `tests/test_security_round8b2.py` `test_l1030_grant_all_asks_before_a_packs_mcp_server_starts`. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/COMMANDS-sessions.md:241-259`**
  - Was: "`--sanitize` redacts (never just masks) OpenRouter/Anthropic/Databricks/ GitHub/AWS-shaped tokens, quoted or
    JSON-encoded `export KEY="value"`/ `"KEY": "value"` assignments (by exact known name, and generically for any
    `*_API_KEY`/`*TOKEN*`/`*SECRET*`-shaped name), `Bearer <token>`, `Cookie`/`Set-Cookie`/ `Proxy-Authorization`
    headers, by round-tripping each log node through JSON text -- the same sanitizer the TUI's own `/export
    --sanitize` calls, so the two can never disagree. ## `halo session export` Halo 3.3.0.0: **the session export**, a
    session as one Markdown file, the same bytes Studio's **Export** button downloads and the TUI's `/export` writes:
    a header (the session id, the model, when it started and ended, the totals: turns, tool calls, tokens in and out,
    cost), then one `###` entry per row in time order (the clock, the agent with its tier and model, then a user
    prompt, the assistant's text, a tool call and a one-line summary of its arguments, the tool's result fenced and
    trimmed to 40 lines, a steer and its target, a nudge, a permission answer, the turn-end marker, a compaction, an
    error). Keys are masked and home paths read `~`."
  - Now: "`--sanitize` redacts (never just masks) OpenRouter/Anthropic/Databricks/GitHub/AWS-shaped tokens, quoted or
    JSON-encoded `export KEY="value"`/`"KEY": "value"` assignments (by exact known name, and generically for any
    `*_API_KEY`/`*TOKEN*`/`*SECRET*`-shaped name), `Bearer <token>`, `Cookie`/`Set-Cookie`/`Proxy-Authorization`
    headers, by round-tripping each log node through JSON text -- the same sanitizer the TUI's own `/export
    --sanitize` calls, so the two can never disagree. Since 3.6.0.48 a file that `-o FILE` creates is 0600 on Linux
    and macOS, as the session log is (up to 3.6.0.47: your umask's mode); a file that exists keeps its mode, and on
    Windows the file has the permissions of its folder. ## `halo session export` Halo 3.3.0.0: **the session export**,
    a session as one Markdown file, the same bytes Studio's **Export** button downloads and the TUI's `/export`
    writes: a header (the session id, the model, when it started and ended, the totals: turns, tool calls, tokens in
    and out, cost), then one `###` entry per row in time order (the clock, the agent with its tier and model, then a
    user prompt, the assistant's text, a tool call and a one-line summary of its arguments, the tool's result fenced
    and trimmed to 40 lines, a steer and its target, a nudge, a permission answer, the turn-end marker, a compaction,
    an error). Keys are masked and home paths read `~`. The file that `halo session export` and `/export` write gets
    your umask's mode on Linux and macOS (0644 with the usual umask 022), not the 0600 of `halo export -o`, and on
    Windows the permissions of its folder."
  - The evidence: Read in halo_harness/export_cli.py (`-o` goes through `privateio.private_write_text`, `open(...,
    'w', opener=private_opener)`, mode 0600 on create), halo_harness/session_trace_cli.py (`write_trace`:
    `write_bytes`) and halo_harness/controller.py (`export_session`: `write_bytes`); tests/test_security_round8c3.py
    `test_export_writes_its_copy_private` pins the 0600 under umask 022 (run on Linux by the fixer). Not run on macOS;
    the Windows permissions of the copy were not checked.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/COMMANDS-studio.md:19-21`**
  - Was: "Halo takes a Studio to be running when something answers on the port `~/.halo/studio.json` names: after a
    Studio that ended without closing, another program can be what answers
    ([KNOWN-LIMITS.md](KNOWN-LIMITS.md#security))."
  - Now: "Halo takes a Studio to be running when something answers on the port `~/.halo/studio.json` names and
    (3.6.0.48) the process that file records still runs with the start time it records, read now (a file with no start
    time: the process's command line; on macOS such a file is not used). Otherwise no key goes to that port: `halo
    studio` clears the file (left by a Studio that ended without closing, or naming one whose start time cannot be
    read at that moment) and starts a new Studio ([KNOWN-LIMITS.md](KNOWN-LIMITS.md#security))."
  - The evidence: Read in halo_harness/studio/launch.py (existing_url, _is_recorded_studio, pid_is_studio) and
    halo_harness/studio/server.py (a new Studio when existing_url gives ''); pinned by
    tests/test_security_round8d1.py. The unreadable start time was checked by injection on Windows only. Not run on
    macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/CONFIG.md:203-209`**
  - Was: "repo only, in a settings file (yours, a `--settings` file, managed policy), or a print-mode run in a trusted
    folder, or a prior approval recorded in `~/.halo/mcp-approvals.json`, which holds for that exact entry in that one
    folder only) before it's ever started. A repo's own settings cannot approve its servers, and `-p` in an untrusted
    folder does not auto-approve them. Since 3.6.0.46 the two settings keys approve"
  - Now: "repo only, in a settings file (yours, a `--settings` file, managed policy or the folder's
    `.claude/settings.local.json`), or a print-mode run in a trusted folder, or a prior approval recorded in
    `~/.halo/mcp-approvals.json`, which holds for that exact entry in that one folder only) before it's ever started.
    Since 3.6.0.48 the repo's own `.claude/settings.json` approves none of its servers, trusted or not (up to 3.6.0.47
    it did in a trusted folder): Halo skips the two keys there, as it skips `autoMemoryDirectory`. Only the JSON value
    `true` of `enableAllProjectMcpServers` approves them all (up to 3.6.0.47 any value Python reads as true did,
    `"false"` among them), and a name list counts only its string items: a value that is not a list names nothing (up
    to 3.6.0.47 a number there stopped the reading of the folder's servers with an error). `-p` in an untrusted folder
    does not auto-approve them. Since 3.6.0.46 the two settings keys approve"
  - The evidence: Read in `halo_harness/config/settings.py` `_PROJECT_EXCLUDED_KEYS` and `halo_harness/mcp/manager.py`
    `resolve_server_configs` (`_names`, `is True`); pinned by `tests/test_security_round8r_mcp.py`
    (`test_repo_settings_do_not_approve_their_own_servers`, `test_the_named_layers_still_approve`,
    `test_only_true_enables_all`, `test_bad_shaped_name_lists_never_stop_the_build`). The tag's behaviour is from the
    fixer's run on the tag (approved, and a TypeError for a number). Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/CONFIG.md:235-237`**
  - Was: "A plugin's or a pack's server that Halo starts as a program (stdio) expands `${VAR}` from the whole
    environment Halo runs with, as before."
  - Now: "provider key nor in that file. Since 3.6.0.48 a plugin's or a pack's server that Halo starts as a program
    (stdio) expands its `command` and `args` the same way; up to 3.6.0.47 they expanded from the whole environment
    Halo runs with. Its `env` block still expands from the whole environment, so a provider key that block names
    reaches the program."
  - The evidence: Read `halo_harness/config/plugins.py` (stdio: `expand_config(cfg, plugin_env, args_env=url_env)`)
    and `halo_harness/mcp/manager.py` `expand_config`; `tests/test_security_round8b2.py` and
    `tests/test_security_round3d.py` hold it. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/CONFIG.md:302`**
  - Was: "| `tools.show_halo_secrets` | `false` | Halo 3.6.0.0: Halo's own secret files -- the Studio info file
    (`studio.json`: its token and owner salt), the provider key file, MCP OAuth tokens, the host steward's key and,
    since 3.6.0.47, the live-session list (`run/sessions.json`: on Windows each live session's control token) -- still
    read; in the output of Read, Grep, Bash, BashOutput and PowerShell each of their secret values of 8 characters or
    more that the output holds as it stands reads `[hidden]`, with one line saying so (a value printed in another form
    shows, other tools' output is not searched, and a Studio info file, MCP OAuth token file or live-session list that
    Halo cannot read as JSON is a case of its own: [KNOWN-LIMITS.md](KNOWN-LIMITS.md#security))
    (halo_harness/tools/halo_secrets.py); `true` shows them, except to a hand-out's worker | Settings -> General |"
  - Now: "| `tools.show_halo_secrets` | `false` | Halo 3.6.0.0: Halo's own secret files -- the Studio info file
    (`studio.json`: its token and owner salt), the provider key file, MCP OAuth tokens, the host steward's key, since
    3.6.0.47, the live-session list (`run/sessions.json`: on Windows each live session's control token) and, since
    3.6.0.48, more of Halo's key files (among them the host's pair records and TLS key, a peer's pair keys, `halo
    proxy`'s server token, the local model servers' key files and the pool's key) -- still read; since 3.6.0.48 in the
    text output of every tool that Halo's tool registry runs (up to 3.6.0.47 in that of Read, Grep, Bash, BashOutput
    and PowerShell only) each of their secret values of 8 characters or more that the output holds as it stands reads
    `[hidden]`, with one line saying so (a value printed in another form shows; a block that is not text, a hook's
    output, a file named with `@` in a prompt or given with `--file` and a session's Agent tool result are not
    searched; which values Halo finds in a file, in one it cannot read as JSON too:
    [KNOWN-LIMITS.md](KNOWN-LIMITS.md#security)) (halo_harness/tools/halo_secrets.py); `true` shows them, except to a
    hand-out's worker | Settings -> General |"
  - The evidence: Read in halo_harness/tools/halo_secrets.py (`secret_files`, `guarded`, `_shown`) and
    halo_harness/tools/registry.py (`dispatch`); tests/test_tools_halo_secrets.py
    `test_every_tools_output_is_searched` and `test_halos_other_secret_files` pin it on stand-ins. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/CONFIG.md:381`**
  - Was: "... is loopback, private or link-local when the job starts (`offline_ok` does not count; ... an older
    `api_key` value still works and is migrated to `api_key_env` the next time that entry is saved ..."
  - Now: "... is loopback, private or link-local when the job starts (3.6.0.48: a Teredo address, `2001::/32`, does
    not count, and in a hand-out's worker each connection to it goes direct and must land on such an address;
    `offline_ok` does not count; ... an older `api_key` value still works: the next time Halo reads `ollama.hosts` it
    is moved to the env file and its variable's name put in `api_key_env`, or dropped when the variable `api_key_env`
    already names holds the same key; see the list below the table ..."
  - The evidence: Read in `halo_harness/providers/ollama.py` (the hosts reader calls `ollama_key_migrate.migrate`,
    since 3.3.13.1) and `halo_harness/providers/ollama_key_migrate.py` (`_plan`: a generated name, "" to drop a copy
    the named variable already holds, None to leave the entry; `migrate` writes the env file with `_write_env_var` and
    saves the hosts with `set_config_value`). Pinned by `tests/test_ollama_key_migrate.py`
    (`test_a_key_value_moves_to_the_env_file_on_read`, `test_a_name_is_left_alone_and_a_copy_is_dropped`). Not run on
    macOS. The hand-out sentence: Read in halo_harness/model.py (resolves_local, own_local_why) and
    halo_harness/providers/http.py (pin_local, _land_local, _peer_is_local); pinned by tests/test_security_round8d2.py
    and tests/test_security_round8d_break.py. The host has not been run for real.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/CONFIG.md:749-750`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- When Halo reads `ollama.hosts` and an entry with no `api_key_env`
    still holds its key as an `api_key` value in `config.json`, it moves the key to the env file under a generated
    name (`HALO_SECRET_OLLAMA_<NAME>`), puts that name in `api_key_env` and prints one line naming the entry and the
    variable; `halo doctor --config` names such an entry until then. For an entry with no `name`, `<NAME>` and the
    printed line come from its address without its user name, password, query and fragment and, where Halo can read
    the address, with a random-looking path part as `<redacted>` (since 3.6.0.48; up to 3.6.0.47 the address as
    written gave them, a password in it included). A variable named by 3.6.0.47 or earlier keeps its name: Halo
    renames none. If such a name holds a password, rename the variable by hand, in the env file and in `api_key_env`.
    Two entries with no `name` at the same address get the same variable, and the key moved last is the one it holds."
  - The evidence: Read in halo_harness/providers/ollama_key_migrate.py (`_plan`, `_shown_url`, `migrate`,
    `key_findings`), halo_harness/providers/ollama.py (calls `migrate` when the hosts are read) and
    halo_harness/init_cli.py (`_write_env_var` replaces a line of the same name); tests/test_ollama_key_migrate.py
    `test_an_entry_with_no_name_is_shown_by_its_masked_url`, tests/test_security_round8c_break.py
    `test_an_ollama_host_with_an_unreadable_url_hides_its_userinfo` and tests/test_security_round8c4.py
    `test_an_unreadable_ollama_url_with_odd_password_characters` pin it. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/CREW-FORMATS.md:44`**
  - Was: "`ask-changes`: every edit, and every command but a Bash command that only reads, waits for your OK (the
    `default` mode)"
  - Now: "`ask-changes`: every edit, and every command but a Bash command that only reads in the working folders,
    waits for your OK (the `default` mode)"
  - The evidence: Read in `halo_harness/permissions.py` (`_decide_bash`, `_MODE_TABLE` row `read_outside`: default =
    ask); pinned by `tests/test_security_round8a1.py`. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/EXTENSION_API.md:273`**
  - Was: "| shell | `{"type": "command", "command": "sh ${CLAUDE_PLUGIN_ROOT}/hooks/run.sh"}` | as the hook's shell
    reads them (3.2.1.0 R4): forward slashes on Windows (Git Bash), quoted when a path holds a space or another
    character the shell reads, escaped inside your own `"..."` or `'...'`; `shell: "powershell"` gets the plugin root
    as it is |"
  - Now: "| shell | `{"type": "command", "command": "sh ${CLAUDE_PLUGIN_ROOT}/hooks/run.sh"}` | as the hook's shell
    reads them (3.2.1.0 R4): forward slashes on Windows (Git Bash), quoted when a path holds a space or another
    character the shell reads, escaped inside your own `"..."` or `'...'`; `shell: "powershell"`: under the table |
    With `shell: "powershell"` the plugin root goes in as it is when it holds only letters, digits, spaces,
    backslashes and `_ . / : @ % + = , ~ -`; since 3.6.0.48 any other root goes in as `${env:CLAUDE_PLUGIN_ROOT}`,
    which PowerShell reads from the variable ([KNOWN-LIMITS.md](KNOWN-LIMITS.md#security))."
  - The evidence: Read `halo_harness/packs/interpreter.py` `expand_hook` (the powershell branch: `plain` is letters,
    digits and ` _./:@%+=,~-\`; otherwise `${env:CLAUDE_PLUGIN_ROOT}`); `tests/test_security_round8b2.py`
    `test_l1012_a_powershell_hook_gets_an_unusual_root_from_its_environment` holds it. Run in Windows PowerShell 5.1
    only; not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/EXTENSION_API.md:314-315`**
  - Was: "state.json; `disable` clears them. 3.4.1.2: a pack Halo does not ship gets one of these grants that runs its
    code (`studio-script`, `studio-routes`, `doctor`, `services`, `hooks`, `cli:<verb>`) only on an explicit yes:
    naming it"
  - Now: "state.json; `disable` clears them. 3.4.1.2: a pack Halo does not ship gets one of these grants that runs its
    code (`studio-script`, `studio-routes`, `doctor`, `services`, `hooks`, `cli:<verb>`; since 3.6.0.48 also
    `mcp:<server>`, whose server Halo starts as a program with your rights, and the grant of a server reached by a url
    too) only on an explicit yes: naming it"
  - The evidence: Read `halo_harness/packs/grants.py` `is_power` and `what`; `tests/test_security_round8b2.py`
    `test_l1030_grant_all_asks_before_a_packs_mcp_server_starts`. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/EXTENSION_API.md:586-587`**
  - Was: "answer with no CSP of its own gets `sandbox; default-src 'none'` (3.3.14.0 R1), and every other header of
    the answer is Studio's."
  - Now: Added after it, nothing removed: "Since 3.6.0.48 an answer whose content type, or a header's name or value,
    holds a line break (`\r` or `\n`) is not sent as it is: Studio answers 500 with `{"error": "a header of this
    answer holds a line break"}` and none of the route's headers."
  - The evidence: Read in halo_harness/studio/server.py (`_send`); tests/test_security_round8c3.py
    `test_send_never_puts_a_line_break_in_a_header` pins it with a stand-in handler. No Studio was started; not run on
    macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/GUEST.md:257-258`**
  - Was: "itself when the job starts: every address its name resolves to then must be loopback, private or link-local
    (`offline_ok` does not count here). Keep its key in Halo's env file under the entry's `api_key_env`: a key that is
    only in the environment of the shell"
  - Now: "itself when the job starts: every address its name resolves to then must be loopback, private or link-local,
    and since 3.6.0.48 not a Teredo address (`2001::/32`) (`offline_ok` does not count here). Keep its key in Halo's
    env file under the entry's `api_key_env`: a key that is only in the environment of the shell"
  - The evidence: Read in halo_harness/model.py resolves_local (the teredo check) and own_local_why (NOT_LOCAL, 'its
    address is not local'); pinned by tests/test_security_round8d2.py and tests/test_security_round8d_break.py. The
    host has not been run for real.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/GUEST.md:266-268`**
  - Was: "Halo checks the name when the job starts and again when the worker picks its host; the connection then looks
    the name up once more, so a name whose answer changes in between (DNS rebinding) is not caught: mark only a name
    you control."
  - Now: "are refused and recorded; `tools.show_halo_secrets` does not count for a worker. Halo checks the name when
    the job starts and again when the worker picks its host. Since 3.6.0.48 the worker then reaches that host direct,
    never through a proxy, and keeps each connection to it, a reconnect too, only when the address it reached is
    loopback, private or link-local (a Teredo address is not): one that lands anywhere else is closed before anything
    is sent, and the call fails with "its address is not local now". A name that answers with another private address
    (another machine on your network) still counts as local: mark only a name you control."
  - The evidence: Read in halo_harness/providers/http.py (pin_local, _land_local, open_upstream) and
    halo_harness/model.py own_local_why; pinned by tests/test_security_round8d2.py and
    tests/test_security_round8d_break.py. The host has not been run for real.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/HANDBOOK.md:437-439`**
  - Was: "Since 3.6.0.46 an allow rule allows a Bash or PowerShell line only when every command in it, the ones inside
    `$( )` too, is allowed by an allow rule; a Bash command that only reads needs none (...)."
  - Now: "the ones inside `$( )` too, is allowed by an allow rule; a Bash command that only reads needs none on paths
    in the working folders ([ARCHITECTURE-shell.md](ARCHITECTURE-shell.md#what-an-allow-rule-covers)). Since 3.6.0.48
    one that reads outside them (`cat ~/.gitconfig`, `ls ..`) is asked about in `default`, `acceptEdits` and `plan`
    and refused in `dontAsk`, where 3.6.0.47 allowed it in every mode; a Read allow rule for its folder allows it, and
    "Yes, always" on its card offers one ([more](ARCHITECTURE-shell.md#reads-outside-the-working-folders-36048))."
  - The evidence: Read in `halo_harness/permissions.py` (`_decide_bash`, `suggest_rule`); pinned by
    `tests/test_security_round8a1.py` (`test_q12_a_read_allow_rule_keeps_it_allowed_and_is_what_always_proposes`). Not
    run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/HANDBOOK.md:448-452`**
  - Was: "lets reads through -- Read, Glob and Grep inside a working folder, read-only Bash, WebFetch, WebSearch,
    BashOutput, Skill, ToolSearch, knowledge_search, recall, and an MCP tool its server marks read-only -- and asks
    about a Read, Glob or Grep outside the working folders, as `default` does (refused where nobody can answer, as in
    print mode). Your"
  - Now: "lets reads through -- Read, Glob, Grep and read-only Bash inside a working folder, WebFetch, WebSearch,
    BashOutput, Skill, ToolSearch, knowledge_search, recall, and an MCP tool its server marks read-only -- and asks
    about a Read, Glob, Grep or read-only Bash command outside the working folders, as `default` does (refused where
    nobody can answer, as in print mode). Your"
  - The evidence: Read in `halo_harness/permissions.py` (`_decide_bash`, `_MODE_TABLE` row `read_outside`, plan =
    ask); pinned by `tests/test_security_round8a1.py`. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/INSTALL.md:105`**
  - Was: "-OutFile $env:TEMP\install-halo.ps1; powershell -ExecutionPolicy ByPass -File $env:TEMP\install-halo.ps1"
  - Now: "-OutFile $env:TEMP\install-halo.ps1; if ($?) { powershell -ExecutionPolicy ByPass -File
    $env:TEMP\install-halo.ps1 }"
  - The evidence: As for README.md:142: the two pages give one and the same line.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/INSTALL.md:108-113`**
  - Was: "Type it in PowerShell, not in `cmd` (`irm` and `$env:TEMP` are PowerShell's). It saves the installer to your
    temp folder and runs that file in a new Windows PowerShell; an option goes at the line's end (`... -File
    $env:TEMP\install-halo.ps1 -Yes`). When the download fails (no network, a proxy), the part after `;` still runs an
    `install-halo.ps1` that is already in your temp folder, such as the one an earlier run saved: delete
    `%TEMP%\install-halo.ps1` before you type the line again after a failure."
  - Now: "Type it in PowerShell, not in `cmd` (`irm`, `$env:TEMP` and `$?` are PowerShell's). It saves the installer
    to your temp folder and, when that download succeeded, runs the file in a new Windows PowerShell; an option goes
    before the closing brace (`... -File $env:TEMP\install-halo.ps1 -Yes }`). Since 3.6.0.48 the line runs nothing
    when the download fails (no network, a proxy): `irm` prints its error and the part in braces is skipped. The line
    this page gave from 3.6.0.45 to 3.6.0.47 had no such check: its part after `;` ran an `install-halo.ps1` that was
    already in your temp folder, such as the one an earlier run saved. The line does not look at what was downloaded:
    a file the address answered with is run as it is."
  - The evidence: As for README.md:142: typed in Windows PowerShell 5.1 against an address where nothing answers, with
    a stand-in file already in a scratch temp folder, the new line printed the error of `irm` and did not run the
    stand-in, and the line of 3.6.0.45 to 3.6.0.47 ran it. Where an option goes is read from the line's own form
    (PowerShell runs the words inside the braces as the command, so an option of the installer stands before the
    closing brace); the line was not typed with an option. That the line does not look at what was downloaded is read
    from the line: `$?` says only whether `irm` succeeded. `tests/test_quickstart_docs.py` holds the words on where
    the line is typed and where an option goes.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/KNOWN-LIMITS.md:8-11`**
  - Was: "A sentence of this page that names or counts real runs counts up to the release it names, and no further.
    The checks made on 3.6.0.45's tag (2026-12-27) and on 3.6.0.46's tag (2026-12-30) are counted in a sentence only
    where it names those tags or their records (`rc3645`, `rc3646`); a sentence that stops at an earlier release says
    nothing of what those checks showed."
  - Now: "A sentence of this page that names or counts real runs counts up to the release it names, and no further.
    The checks made on 3.6.0.45's tag (2026-12-27), on 3.6.0.46's tag (2026-12-30) and on 3.6.0.47's tag (2026-12-30:
    the installs from nothing, the window sweep and a hand-out among them, and no workflow run) are counted in a
    sentence only where it names those tags or their records (`rc3645`, `rc3646`, `rc3647`); a sentence that stops at
    an earlier release says nothing of what those checks showed."
  - The evidence: The record of the checks made on 3.6.0.47's tag is `rc3647`. It holds: the installer from nothing on
    Linux (with a short session and a Studio started and stopped) and on Windows, a session ended hard on Linux, the
    window sweep, a hand-out, the two checks of hosts, the launch token's check, the prompt sent once and the Tab and
    Enter check. It holds no workflow run from a terminal or from Studio and no plan made into a workflow: those were
    made on 3.6.0.46's tag (`rc3646`) and not again on 3.6.0.47's. Five places of this page now name `rc3647` or
    3.6.0.47's tag (the entries on the installer below).
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/KNOWN-LIMITS.md:25-30`**
  - Was: "- the documented installer, from nothing, on this release (run for real on Linux on 3.6.0.33, 3.6.0.34,
    3.6.0.39, 3.6.0.40, and on the tags of 3.6.0.42, 3.6.0.43, 3.6.0.44, 3.6.0.45 and 3.6.0.46, and on Windows on
    3.6.0.40, 3.6.0.42's tag and 3.6.0.43's tag, twice there, each in a scratch home on an existing account, with
    Python and Git already on its PATH; on 3.6.0.44's tag the Windows line documented then was stopped by Microsoft
    Defender and installed nothing, and the line documented since 3.6.0.45, typed in such a scratch home, installed
    3.6.0.44 before 3.6.0.45's tag, 3.6.0.45 on its tag and 3.6.0.46 on its tag ("Installing and systems", below);
    never on macOS);"
  - Now: "- the documented installer, from nothing, on this release (run for real on Linux on 3.6.0.33, 3.6.0.34,
    3.6.0.39, 3.6.0.40, and on the tags of 3.6.0.42, 3.6.0.43, 3.6.0.44, 3.6.0.45, 3.6.0.46 and 3.6.0.47, and on
    Windows on 3.6.0.40, 3.6.0.42's tag and 3.6.0.43's tag, twice there, each in a scratch home on an existing
    account, with Python and Git already on its PATH; on 3.6.0.44's tag the Windows line documented then was stopped
    by Microsoft Defender and installed nothing; the line documented from 3.6.0.45 to 3.6.0.47, typed in such a
    scratch home, installed 3.6.0.44 before 3.6.0.45's tag and 3.6.0.45, 3.6.0.46 and 3.6.0.47 each on its tag; and
    the line documented since 3.6.0.48 installed 3.6.0.47 once, before 3.6.0.48's tag ("Installing and systems",
    below); never on macOS);"
  - The evidence: On 3.6.0.47's tag (2026-12-30): `rc3647/install_linux_12a` (the Linux line from nothing: it
    installed 3.6.0.47) and `rc3647/sitting_2026-12-30/W` (the Windows line the pages gave then, typed by a script in
    Windows PowerShell 5.1 in a scratch home: it installed 3.6.0.47). The line documented since 3.6.0.48: as for
    README.md:142.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/KNOWN-LIMITS.md:115-119`**
  - Was: "Up to the checks on 3.6.0.46's tag (2026-12-30), the Windows install line the pages give since 3.6.0.45 was
    typed three times on record, each in a scratch home on the PC the releases are checked on: before 3.6.0.45's tag,
    where it installed 3.6.0.44, on 3.6.0.45's tag (`rc3645/sitting_2026-12-27/W`) and on 3.6.0.46's tag
    (`rc3646/sitting_2026-12-30/W`), where it installed that tag's version ("Installing and systems", below);"
  - Now: "Up to the checks on 3.6.0.47's tag (2026-12-30), the Windows install line the pages gave from 3.6.0.45 to
    3.6.0.47 was typed four times on record, each in a scratch home on the PC the releases are checked on: before
    3.6.0.45's tag, where it installed 3.6.0.44, and on the tags of 3.6.0.45 (`rc3645/sitting_2026-12-27/W`), 3.6.0.46
    (`rc3646/sitting_2026-12-30/W`) and 3.6.0.47 (`rc3647/sitting_2026-12-30/W`), where it installed that tag's
    version ("Installing and systems", below);"
  - The evidence: The four folders on record: `pre3645`'s `sitting_2026-12-26/W`, `rc3645/sitting_2026-12-27/W`,
    `rc3646/sitting_2026-12-30/W` and `rc3647/sitting_2026-12-30/W` (in the last, the window after the PATH line
    printed 3.6.0.47's version). The pages give another line since 3.6.0.48 (README.md:142), so the sentence now says
    "gave" and names the releases.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/KNOWN-LIMITS.md:237-245`**
  - Was: "Halo knows PowerShell's keywords from a fixed list: after the block of a keyword that a module adds (a DSC
    resource inside a `configuration`) it does not read a statement of its own, and whether PowerShell runs one there
    was not tried. It does not fire where the name is not in the command as Halo reads it: ..., from Bash another
    shell's string (`cmd /c python ...`, `powershell -Command "python ..."`), and from PowerShell `bash -c` or `wsl`."
  - Now: "([ARCHITECTURE-shell.md](ARCHITECTURE-shell.md#a-powershell-commands-name)). Since 3.6.0.48 it also fires on
    a command after a resource block inside a `configuration` (`configuration C { File f { } Remove-Item x }`), on a
    call whose name is built from quoted text (`& ("New" + "-Item") x`, also with a group right after it or a line
    break inside it), on a command word with a bracket right after it (`New-Item(x)`), and from PowerShell on the text
    of `bash -c '...'` (also `sh`, `zsh`, `dash` and `ksh`) and on the command line `wsl` runs. It does not fire where
    the name is not in the command as Halo reads it: a variable or a command substitution that holds the program (`$PY
    -m unittest`, `& $p`), another name of it (`python3.11`, `pythonw`, a copy or a link), a script or a tool that
    starts it (`./run_tests.sh`, `pytest`, `uv run python`, `conda run python`, `make test`), and a variable or a
    script that holds another shell's text (`bash -c $s`, `bash ./run.sh`, `wsl $cmd`). In a PowerShell line Halo
    cannot place (an unclosed quote elsewhere in it), a call whose built name a line break cuts is asked about under a
    deny rule, not refused. A command on the line after a `#` that follows a statement starting with `++` or `,`
    (`++$a#'`) gets the mode's answer. So a command that runs, with consent or in a mode that lets commands run, can
    still do what the refused command was for, by another route. Since 3.6.0.48 it also fires in Bash on the text Bash
    hands to cmd (`cmd /c python ...`, `cmd //c`, `cmd /k`, a `/c` glued to its text, with cmd's `^`, `@` and `call`
    read as cmd reads them, a path such as `C:\Tools\python.exe`) or to PowerShell (`powershell -Command "python
    ..."`, a prefix of `-Command` of three letters or more such as `-Com`, `/c`, `pwsh -c`, and the words after the
    switches when no switch names the text), up to three such texts deep (`cmd /c cmd /c cmd /c python x`), and, from
    Bash and from PowerShell, through cmd's switches written together (`cmd /q/c python x.py`) and on the program
    behind cmd's own `if` and `for ... do` (`cmd /c if exist x.py python x.py`, `cmd /c if 1==2 (echo) else python
    x.py`, `cmd /c for %i in (1) do python x.py`); 3.6.0.47 decided these as with no rule (allowed in `auto`). Where
    an `if` condition is not one cmd's grammar names, Halo reads the command only when it starts within the
    condition's next 8 words. It does not fire, from Bash or from PowerShell, on a `/c` glued to the text behind other
    switches (`cmd /q/cpython x.py`) or on `powershell -Command -` (the text comes on stdin), nor, in Bash, on a
    program that `cmd /c start` starts or four texts deep. From Bash a quoted `if` condition with spaces (`cmd /c if
    "a b"=="x" python x.py`) is read as Bash hands it on, without its quotes, so for it too Halo reads the command
    only when it starts within the condition's next 8 words. Since 3.6.0.48, while you have a Bash deny or ask rule, a
    PowerShell text that Bash starts and that runs a string Halo cannot read (`powershell -c "iex '...'"`,
    `Invoke-Expression`, `-EncodedCommand`, `-File`, also through `cmd /c`) is asked about (refused in `dontAsk`), as
    from the PowerShell tool; 3.6.0.47 allowed it in `auto`. In Bash, your Read and Edit rules meet only a redirect
    written in such a text (under a deny rule `Edit(.env)`, `cmd /c "echo x > .env"` is refused), not the files its
    commands name: under a deny rule `Read(.env)`, `cmd /c type .env` and `powershell -Command "Get-Content .env"` are
    allowed in `auto`. A real run on 3.6.0.43's tag"
  - The evidence: As the patch's evidence, plus: probe at a51fbabb and at the tag. `echo 'python x' | powershell
    -Command -` and `powershell -Command -` from the PowerShell tool under deny PowerShell(python:*): auto=allow at
    both. `++$a#'`/`,$a#'` + LF + `New-Item x ; #'`: auto=allow, but deny without the closing `; #'`. From Bash `cmd
    /c if "a b c d e f g h i"=="x" python x.py`: auto=allow, while `cmd /c if "a b"=="x" python x.py` is deny. From
    PowerShell `cmd /c type .env` under deny Read(.env): deny. No test pins the stdin case, the `++`/`,` case or the
    quoted condition. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/KNOWN-LIMITS.md:263`**
  - Was: "a command that writes where an ask rule for changes points (its refusal names the mode's ask, not the rule)"
  - Now: "changes points (its refusal named the mode's ask, not the rule); a named agent beside an unnamed one that
    asks for a"
  - The evidence: Run in a scratch engine at a51fbabb and at the tag under ask `Edit(.env)`: the reason of the ask for
    `echo x > .env` and `Set-Content .env x` is "matched ask rule 'Edit(.env)'" at a51fbabb and "mode 'acceptEdits'
    asks other calls (no explicit rule matched)" at the tag; the runs the sentence reports are those of 3.6.0.35 to
    3.6.0.42. `tests/test_whatsnew.py` holds the old words. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/KNOWN-LIMITS.md:266-268`**
  - Was: "All five were seen again on 3.6.0.42's tag (...), where a Bash command that only reads ran without consent,
    as it does in every mode (in C and N)."
  - Now: "All five were seen again on 3.6.0.42's tag (...), where a Bash command that only reads ran without consent,
    as it did in every mode up to 3.6.0.47 (in C and N; since 3.6.0.48 one that reads outside the working folders is
    asked in `default`)."
  - The evidence: Read in `halo_harness/permissions.py` (`_decide_bash`, `read_outside` row) and
    `halo_harness/crew/run_consent.py` (`lift`); pinned by `tests/test_security_round8a1.py`. The record of those runs
    was not read again. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/KNOWN-LIMITS.md:281-282`**
  - Was: "Consent never lifts a read outside the agent's folder (Read, Glob, Grep) either: ..."
  - Now: "Consent never lifts a read outside the agent's folder by the Read, Glob or Grep tool either (since 3.6.0.48
    a Bash command that reads there is asked, and consent lifts that ask as it lifts any other a mode makes for a
    command: tested on stand-ins): ..."
  - The evidence: Read in `halo_harness/crew/run_consent.py` (`lift`: `name not in COMMAND_TOOLS` returns the Read,
    Glob and Grep decision unchanged; a command's mode ask is allowed); pinned by
    `tests/test_security_round8r_consent.py`, `tests/test_security_round8a1.py`
    (`test_q12_consent_lifts_a_read_outside_like_any_ask_of_the_mode`) and `tests/test_security_round8a_break.py`
    (`test_brk_q12_consent_lifts_a_read_outside_in_a_mixed_line`). No real run on this commit has shown it. Not run on
    macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/KNOWN-LIMITS.md:574-577`**
  - Was: "`/.vol/<numbers>`, `/.nofollow/`, `/.resolve/<flags>/`). The rule reads the path's TEXT: a drive letter
    mapped to another machine, or a link on the disk that leads to one (or into `/net`), is looked at like any folder.
    A folder you do not trust is as risky to open in the file manager as to browse yourself (the file manager may draw
    previews and icons)."
  - Now: "`/.vol/<numbers>`, `/.nofollow/`, `/.resolve/<flags>/`). Since 3.6.0.48 Halo also walks a full path one name
    at a time and reads each link or Windows junction on the way without following it: a link whose target is on
    another machine (or in `/net`), a Windows drive letter mapped to a share, or more than 40 links in one walk, and
    the path is not looked at and not shown. Still looked at like any folder: a network share mounted on an ordinary
    folder (`/mnt/<share>`, `/Volumes/<share>`: a mount, not a link), the rest of a path past a folder that a volume
    is mounted on (Windows: the walk stops there), and a link changed after Halo's check. A folder you do not trust is
    as risky to open in the file manager as to browse yourself (the file manager may draw previews and icons)."
  - The evidence: Read in halo_harness/reveal.py (_leads_away, _link_text, _remote_drive, MAX_HOPS, target,
    target_in); pinned by tests/test_path_click_core.py (real links, skipped where Windows gives no symlink right; a
    junction on Windows; GetDriveTypeW stubbed) and tests/test_security_round8r_local.py (stand-in lstat and readlink
    for the network, volume and drive link forms, a chain and a loop; no link made on disk). No real mapped drive and
    no real link with network text was tried. The /net link tests ran on Linux only. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/KNOWN-LIMITS.md:616-618`**
  - Was: "- **A host of yours with a key, marked for hand-outs, has not been run for real.** Its names are looked up
    in DNS on every call, with no timeout of Halo's own, and a resolver that changes its answer between the check and
    the call is a limit ([GUEST.md](GUEST.md))."
  - Now: "- **A host of yours with a key, marked for hand-outs, has not been run for real.** Its names are looked up
    in DNS on every call, with no timeout of Halo's own. Since 3.6.0.48, in a hand-out's worker, each connection to it
    (a reconnect too) goes direct, never through a proxy, and is closed before anything is sent unless the address it
    reached is loopback, private or link-local (a Teredo address, `2001::/32`, is not); the call then fails with "its
    address is not local now". A private address of another machine on your network counts as local, and so do the
    documentation ranges (`192.0.2.x`); Halo's calls to that host outside a worker are not checked this way
    ([GUEST.md](GUEST.md))."
  - The evidence: Read in halo_harness/providers/http.py (pin_local, _peer_is_local, _land_local, open_upstream) and
    halo_harness/model.py (own_local_why, resolves_local); pinned by tests/test_security_round8d2.py and
    tests/test_security_round8d_break.py. The host has not been run for real.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/KNOWN-LIMITS.md:754-756`**
  - Was: "and on the tags of 3.6.0.42, 3.6.0.43, 3.6.0.44, 3.6.0.45 and 3.6.0.46;"
  - Now: "and on the tags of 3.6.0.42, 3.6.0.43, 3.6.0.44, 3.6.0.45, 3.6.0.46 and 3.6.0.47;"
  - The evidence: On 3.6.0.47's tag (2026-12-30), on the Linux VM, typed by a script: `rc3647/install_linux_12a` (the
    documented line from nothing, then one question to a real model, answered, and a Studio started and stopped) and
    `rc3647/hard_end_linux_13c` (a session ended hard).
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/KNOWN-LIMITS.md:760-764`**
  - Was: "- **The documented one-line installer has been run from nothing on Linux and on Windows**: on Linux on the
    nine releases above, on Windows on 3.6.0.40, on 3.6.0.42's tag and twice on 3.6.0.43's tag, and three times more
    with the line the pages give since 3.6.0.45: of 3.6.0.44 before 3.6.0.45's tag, of 3.6.0.45 on its tag and of
    3.6.0.46 on its tag (each in a scratch home on an existing account, with Python and Git already on its PATH); on
    3.6.0.44's tag the Windows line documented then installed nothing (the next item); never on macOS, and not on this
    release."
  - Now: "- **The documented one-line installer has been run from nothing on Linux and on Windows**: on Linux on the
    ten releases above, on Windows on 3.6.0.40, on 3.6.0.42's tag and twice on 3.6.0.43's tag, four times more with
    the line the pages gave from 3.6.0.45 to 3.6.0.47 (of 3.6.0.44 before 3.6.0.45's tag, and of 3.6.0.45, 3.6.0.46
    and 3.6.0.47 each on its tag) and once with the line the pages give since 3.6.0.48 (of 3.6.0.47, before 3.6.0.48's
    tag), each in a scratch home on an existing account, with Python and Git already on its PATH; on 3.6.0.44's tag
    the Windows line documented then installed nothing (the next item); never on macOS, and not on this release."
  - The evidence: The ten releases of the item above: 3.6.0.33, 3.6.0.34, 3.6.0.39, 3.6.0.40 and the tags of 3.6.0.42
    to 3.6.0.47 (docs/KNOWN-LIMITS.md:754-756). On Windows: as for docs/KNOWN-LIMITS.md:115-119 (four times with the
    line of 3.6.0.45 to 3.6.0.47) and README.md:142 (once with the line of 3.6.0.48).
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/KNOWN-LIMITS.md:773-777`**
  - Was: "Since 3.6.0.45 the pages give a line that saves the installer to a file and runs the file
    ([INSTALL.md](INSTALL.md#windows)). Typed on that PC in Windows PowerShell 5.1, it installed from nothing three
    times up to the checks on 3.6.0.46's tag: 3.6.0.44 before 3.6.0.45's tag, 3.6.0.45 on its tag and 3.6.0.46 on its
    tag (each in a scratch home on an existing account, with Python and Git already on its PATH). It is not run on
    another PC, with another antivirus or in PowerShell 7."
  - Now: "Since 3.6.0.45 the pages give a line that saves the installer to a file and runs the file
    ([INSTALL.md](INSTALL.md#windows)); since 3.6.0.48 the line runs the file only when its download succeeded. Typed
    on that PC in Windows PowerShell 5.1, the line of 3.6.0.45 to 3.6.0.47 installed from nothing four times up to the
    checks on 3.6.0.47's tag (3.6.0.44 before 3.6.0.45's tag, and 3.6.0.45, 3.6.0.46 and 3.6.0.47 each on its tag),
    and the line of 3.6.0.48 installed 3.6.0.47 once, before 3.6.0.48's tag, with no detection in Windows' own
    antivirus log for that run (each in a scratch home on an existing account, with Python and Git already on its
    PATH). Neither is run on another PC, with another antivirus or in PowerShell 7."
  - The evidence: As for docs/KNOWN-LIMITS.md:115-119 and README.md:142. The antivirus log for the span of the one run
    of the new line holds one event and no detection.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/KNOWN-LIMITS.md:832-833`**
  - Was: "first); a path ask rule matches at any depth (`Edit(src/**)` also matches `pkg/src/...`); a helper already
    running keeps the rules it started with. Studio's permission card has no such answer."
  - Now: "first); a path ask rule matches at any depth (`Edit(src/**)` also matches `pkg/src/...`). Since 3.6.0.48 a
    helper already running, and the helpers it starts, learn it too, as they learn a deny or ask rule a
    `PermissionRequest` hook adds for the session; an allow rule added later still does not reach a running helper,
    and a helper or worker that runs in another process does not learn it while it runs. Studio's permission card has
    no such answer."
  - The evidence: Read in halo_harness/permissions.py (`add_session_rule`, `_reach_helpers`, the WeakSet of child
    engines a `parent=` engine joins), halo_harness/controller.py (`add_ask_rule`) and halo_harness/agent/loop.py (a
    PermissionRequest hook's updatedPermissions go through `add_session_rule`); pinned by
    tests/test_security_round8a3.py (test_o829_a_rule_added_to_the_session_reaches_a_running_helper). Not run with a
    real helper spawn; not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/KNOWN-LIMITS.md:834-839`**
  - Was: "- **A relative path in a rule of your user settings is read against `~/.claude`** (the folder of
    `~/.claude/settings.json`, or the one `CLAUDE_CONFIG_DIR` names), not against the project: a deny `Read(.env)`
    there does not name a project's `.env`. Only a project's own settings files are read against the project folder
    (3.6.0.35). Read in the code; a relative, a rooted (`//...`) or a home (`~/...`) path rule in your user settings
    has not been run. What these rules decide, and what they do not:
    [ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md#what-these-rules-decide-and-what-they-do-not)."
  - Now: "- **A plain or `./` path in a rule of your user settings is relative to the folder Halo runs in (since
    3.6.0.48), as Claude Code documents; tested with a scratch home only.** A plain `path` or `./path` there
    (`Read(.env)`, `Read(./keys/**)`, `Edit(*.pem)`) names a file of the folder Halo runs in, so a deny `Read(.env)`
    in `~/.claude/settings.json` refuses a read of the project's `.env`; 3.6.0.47 read it against `~/.claude` (the
    folder of `~/.claude/settings.json`, or the one `CLAUDE_CONFIG_DIR` names), where it named `~/.claude/.env` and
    not the project's. An allow or ask rule written that way now holds in every project you run Halo in. A `/path`
    there is still read against that folder (`Read(/secret.txt)` names `~/.claude/secret.txt`): write a rule for a
    file of `~/.claude` that way. A project's own settings files read a relative path against the project folder
    (3.6.0.35). Read in the code, not run: the same reading for a managed settings file and a `--settings` file, a
    real `~/.claude` or `CLAUDE_CONFIG_DIR`, and a rooted (`//...`) or a home (`~/...`) path rule in your user
    settings. What these rules decide, and what they do not:
    [ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md#what-these-rules-decide-and-what-they-do-not)."
  - The evidence: Read in halo_harness/config/settings.py (`_cwd_relative`: a Read/Edit/Write/Glob/Grep/NotebookEdit
    rule of a layer that is not projectSettings or localSettings, whose value does not start with `/`, `\`, `~` or a
    drive, gets no origin, so build_rules_from_settings reads it against the cwd); the path forms are those of Claude
    Code's documentation as recorded in the pre-3.6.0.48 second check; pinned by tests/test_security_round8a3.py
    (test_o834_a_bare_path_in_the_user_settings_is_read_in_the_project) and tests/test_settings.py
    (test_finding_15_permission_rule_tracks_its_own_layer_base_dir). Run with a scratch home only; not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/KNOWN-LIMITS.md:872`**
  - Was: the section had no item for this.
  - Now: added at the end of the section, nothing removed: "- **Halo reads only the paths that a Bash command that
    only reads names in its own text.** Since 3.6.0.48 such a command that reads outside the working folders is asked
    about in `default`, `acceptEdits` and `plan` and refused in `dontAsk`
    ([ARCHITECTURE-shell.md](ARCHITECTURE-shell.md#reads-outside-the-working-folders-36048)). A program that opens
    files by itself (`python -c`, `node -e`, a script, a build tool) is not read for paths: it gets the mode's answer
    for any other command, and where that is an allow it reads anywhere. Nor are the files git opens on its own, such
    as your global git config, nor a `git diff` word that holds a `$` without `--no-index` (`git diff $X a.txt`). A
    command one of your own Bash allow rules names reads anywhere (`Bash(cat:*)` allows `cat /etc/x`). Halo places the
    path a command names, following its links, not what a reader that walks folders (`grep -r`, `find`, `du`) finds
    below it: a link below such a folder that leads out of the working folders, and a hard link, are read as inside.
    So a walker that follows links (`grep -R`, `find -L`, `ls -RL`, `du -L`, `rg -L`, `tree -l`) started in the
    working folders reads outside through such a link without a question; a Read deny rule on the outside folder still
    refuses it. A glob is rated by the files it matches when Halo decides, up to 200: with more, by the first 200 and
    its literal folder. What `xargs` hands to a reader after a listing of the working folders (`find . | xargs cat`)
    is taken to be the paths the listing printed, but `xargs` splits a name at white space, so in a folder whose file
    or folder names hold spaces such a line can read a path the listing did not print. `realpath` and `readlink` count
    as reads, `df` does not. A command of an agent that holds a workflow run's command consent can read any file on
    the machine that your account can read: consent lifts the ask for a read outside as it lifts any other ask a mode
    makes for a command. Rules, modes and consent are not a sandbox."
  - The evidence: Read in `halo_harness/permissions.py` (`_ro_path_words`, `_bash_outside_reads`, `_bash_glob`,
    `_read_inside`, `_xargs_input_placed`) and `halo_harness/crew/run_consent.py` (`lift`); pinned by
    `tests/test_security_round8a1.py`, `tests/test_security_round8a4.py`, `tests/test_security_round8r_reads.py`
    (`test_r3_a_glob_is_rated_by_what_it_matches`, `test_r3_find_that_follows_links_does_not_place_xargs`) and
    `tests/test_security_round8r_consent.py`. The link-following walkers and the white-space split of `xargs` were
    read in the code, not run. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/KNOWN-LIMITS.md:872`**
  - Was: the section had no item for this.
  - Now: added at the end of the section, nothing removed: "- **On Windows a kept start's environment, provider keys
    included, stands in a file of the temp folder for the seconds the start takes.** That is
    `%TEMP%\halo-kept-*\spec.json` ([SECURITY.md](../SECURITY.md) says when, under "Where keys live and who can read
    them"). Halo sets no permissions of its own on it: its folder is made by Python's `tempfile.mkdtemp`. Tried by
    hand on one Windows PC, Python 3.10.20, 3.12.13 and 3.13.13 gave such a folder permissions for its owner, SYSTEM
    and administrators only, and Python 3.11.7 gave it the permissions it inherits from the folder it is made in: with
    such a Python and a temp folder other accounts can read, they can read the file while it is there. A folder that a
    Halo ended hard during the start left behind stays until a later kept start begins when it is more than ten
    minutes old. What you can do: keep the temp folder Python uses (the first of `TMPDIR`, `TEMP` and `TMP` that is
    set) in your own profile, which is Windows' default, and not on a folder other accounts can read."
  - The evidence: Read in halo_harness/closing.py (`start_outside_job`: `tempfile.mkdtemp(prefix="halo-kept-")`,
    `spec.write_text`, the sweep of `halo-kept-*` older than 600 s, the `finally` that removes the folder); no test
    pins the folder's permissions. Tried by hand on one Windows PC with icacls; not run on macOS or Linux (the file is
    written on Windows only).
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/KNOWN-LIMITS.md:872`**
  - Was: the section had no item for this.
  - Now: added at the end of the section, nothing removed: "- **In PowerShell, a folder taken away is held with its
    files only where Halo reads the folder in the command (since 3.6.0.48).** Under `Edit(build/**)` as a deny rule,
    `Get-Item build | Remove-Item -Recurse` (the folder comes through the pipeline) and a program the command starts
    (`python -c "import shutil; shutil.rmtree('build')"`) are decided as with no rule: asked in `default`, allowed in
    `auto`. `Copy-Item -Recurse src build` into a folder `build` is held by the name `build/src`, not by each file it
    writes: under `Edit(build/src/a.py)` it is decided as with no rule. A folder of more than 20,000 files and folders
    is not walked to its end: it meets every Edit rule that may name something below it, so under `Edit(.env)` as a
    deny rule `Remove-Item -Recurse` of such a folder is refused with or without a `.env` in it."
  - The evidence: Read in `halo_harness/permissions_ps.py` (`_words`, `_gone_hit`: the walk stops past 20000 names and
    falls back to the engine's `_folder_rule_hit`). Tried in a probe at the joined code; not pinned by a test. Not run
    on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/KNOWN-LIMITS.md:872`**
  - Was: the section had no item for this.
  - Now: added at the end of the section, nothing removed: "- **From PowerShell, Read rules and an Edit rule on a
    writer's operand are not held against another shell's text, nor against a text nested deeper than three shells.**
    Under `Read(.env)` as a deny rule, `bash -c 'cat .env'`, `wsl cat .env` and `cmd /c cmd /c cmd /c cmd /c type
    .env` are decided as with no rule: asked in `default`, allowed in `auto` (`cmd /c cmd /c cmd /c type .env` is
    refused). Under `Edit(.env)` as a deny rule, `bash -c 'rm .env'` and `wsl cp notes.txt .env` are decided as with
    no rule too; a redirect in such a text (`bash -c 'echo x > .env'`) is refused, as in 3.6.0.47. A rule on a
    program's name is held against another shell's text since 3.6.0.48, and past three nested shells a line meets the
    first of your PowerShell deny or ask rules, whatever program it names
    ([ARCHITECTURE-shell.md](ARCHITECTURE-shell.md#a-powershell-commands-name))."
  - The evidence: Read in `halo_harness/permissions_ps.py` `_units` (it reads `payloads` and `start_process_targets`
    to depth 3, not `shell_payloads`, and adds no fail-closed marker past that depth). Tried in a probe at the joined
    code; not pinned by a test. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/KNOWN-LIMITS.md:872`**
  - Was: the section had no item for this.
  - Now: added at the end of the section, nothing removed: "- **The note on where a link leads is worked out from the
    path's words.** Since 3.6.0.48, when `default`, `plan` or `acceptEdits` asks about a Read, Glob or Grep outside
    the working folders through a link or a junction, the question's reason ends with `; <path> leads to <real
    place>`. Halo first takes the path's `.` and `..` parts away by their words, not as the system reads them, and
    then follows the links that are left. So a path that climbs back out of a link (`jdir/..`, where `jdir` links out)
    gets no note, though on Linux and macOS the system reads a folder outside there; the question itself is decided on
    the folder the system reads. A refusal in print mode and a question from an ask rule of yours carry no note. Read
    in the code; not run on Linux or macOS."
  - The evidence: Read in `halo_harness/permissions.py` (`_link_note`: `os.path.normpath` of the written path against
    `Path.resolve`; called only from `_mode_table_decision`'s interactive ask for read_outside); pinned by
    `tests/test_permissions.py` `test_a_read_outside_card_names_the_place_a_link_leads_to`. The `jdir/..` case is the
    breaker's note from the Linux box; this drafter ran Windows only. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/KNOWN-LIMITS.md:872`**
  - Was: the section had no item for this.
  - Now: added at the end of the section, nothing removed: "- **On Windows a Bash path written in Git Bash's own
    folders is not placed for the read-outside check.** Since 3.6.0.48 `cat /tmp/proj/app.py` and `cd /tmp/proj && cat
    app.py` are asked about in `default`, `acceptEdits` and `plan` and refused in `dontAsk` and where nobody can
    answer, also when that folder is a working folder; the same holds for `/usr/...` and `/etc/...`. Name the file by
    its Windows path (`C:/.../AppData/Local/Temp/proj/app.py`, or the same with `/c/` for `C:/`) or by a relative name
    from the working folder: those are placed, and a read in the working folders is allowed. Your Read and Edit rules
    do meet the `/tmp/x` spelling (as `x` in the temp folder of Halo's own environment). A workflow run's command
    consent lifts the ask for the agents it names."
  - The evidence: Read in `halo_harness/permissions.py` (`_bash_outside_reads` counts a rooted word that
    `perm_shell.bash_mount_path` names as unplaced; `_cd_destination` returns no folder for such a path); a probe with
    a project in the temp folder printed `cat /tmp/<p>/app.py` and `cd /tmp/<p> && cat app.py` ask (read_outside), and
    the Windows path and the `/c/...` path allow. Not pinned by a test of its own; on Windows only, by its nature.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/KNOWN-LIMITS.md:872`**
  - Was: the section had no item for this.
  - Now: added at the end of the section, nothing removed: "- **PowerShell cmdlets outside Halo's list of writers are
    not held against your Edit rules.** Under `Edit(.env)` as a deny rule, `Set-ItemProperty .env -Name IsReadOnly
    -Value $true`, `Expand-Archive a.zip -DestinationPath .env`, `Compress-Archive x.txt .env`, `Invoke-WebRequest
    https://example.com -OutFile .env` and `sc .env x` (`sc` is Windows PowerShell 5.1's short name for `Set-Content`)
    are decided as with no rule: asked in `default`, allowed in `auto`, as in 3.6.0.47. The writers Halo reads are
    listed on [ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md). Write the cmdlet Halo reads (`Set-Content`,
    `Copy-Item`, `Out-File`) or add a deny rule on the cmdlet's name (`PowerShell(Invoke-WebRequest:*)`)."
  - The evidence: Read in `halo_harness/permissions_ps.py` (`WRITERS`, `_words`) and run in a scratch engine at
    a51fbabb and at the tag; no test pins it. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/KNOWN-LIMITS.md:872`**
  - Was: the section had no item for this.
  - Now: added at the end of the section, nothing removed: "- **In a session at `plan`, Studio's Run it form offers no
    consent, and a run without consent says nothing of it before its first step.** Since 3.6.0.48 plan asks about a
    Bash command that only reads outside the working folders, and a workflow run's command consent answers that ask.
    The form offers a tick only for an agent whose own setting asks in `default` or `acceptEdits`, so in a session at
    `plan` it offers none: there only `halo workflows run --allow-commands` gives consent. A run without consent
    prints no line about consent before its first step in such a session; each such read of its agents is refused, and
    the run's receipt lists it with "nobody could be asked"."
  - The evidence: Read in `halo_harness/studio/crew_flow_api.py` (`asks_of`) and `halo_harness/crew/run_consent.py`
    (`asking` names only an agent at `default` or `acceptEdits`, and in a session at `plan` every agent is at `plan`;
    `line` returns no line when no agent is named and none asks). Held by `tests/test_crew_flow_run.py`
    (`test_in_a_plan_session_the_line_says_the_one_ask_consent_answers_there`: scripted workflow runs in a session at
    `plan`, with consent for one agent and with none). The form was read in the code, not opened in a browser. No real
    run has shown it. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/KNOWN-LIMITS.md:874-880`**
  - Was: "What two security reviews found and 3.6.0.46 does not close, and what its fixes changed that you can run
    into. The first ten lines are what a review of 3.6.0.45 (2026-12-28) found and this version does not fix: each was
    read in the code, and none was run as an attack unless its line says so. The lines after them come from a second
    review, made of the fixes, and from the work on the fixes: what a fix leaves open, and what it costs in ordinary
    use. What 3.6.0.46 does close is in [SECURITY.md](../SECURITY.md), "3.6.0.46: the security pass". The last two
    lines are 3.6.0.47's: where Halo's hiding of the secrets of its own files in a tool's output stops, and what the
    mask on an MCP error text lets through."
  - Now: "What the security reviews found and Halo does not close, and what the fixes changed that you can run into.
    The first ten lines come from a review of 3.6.0.45 (2026-12-28): what it found and 3.6.0.46 did not fix, each read
    in the code, and none run as an attack unless its line says so. The lines after them come from a second review,
    made of 3.6.0.46's fixes, and from the work on those fixes: what a fix leaves open, and what it costs in ordinary
    use. Two lines are 3.6.0.47's: where Halo's hiding of the secrets of its own files in a tool's output stops, and
    what the mask on an MCP error text lets through. The last eight lines are 3.6.0.48's, and that version reworded
    many of the lines before them and took one away. What the versions do close is in [SECURITY.md](../SECURITY.md):
    "3.6.0.46: the security pass" and "3.6.0.48: the open security items"."
  - The evidence: The section's own lines. At tag `v3.6.0.47` its last two bullets were 3.6.0.47's; 3.6.0.48 adds
    eight bullets at the section's end, rewords bullets before them and takes one away (this section's entries for
    that page), so "the last two lines" no longer named 3.6.0.47's, and "this version" in the second sentence, written
    for 3.6.0.46, read as the current one. The first ten bullets are the same ten as at that tag: their bold heads
    were compared, the tag's page against this version's (2026-12-30); the 8th and the 9th now begin with what
    3.6.0.48 changed. SECURITY.md's new section is named as its heading stands.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/KNOWN-LIMITS.md:882-888`**
  - Was: "- **A Studio that ended without closing** (killed, crashed, or the computer restarted) leaves
    `~/.halo/studio.json` behind. The next `halo studio`, `halo studio --edit` or `halo studio --stop` then checks
    only that something answers on the port that file names, not that it is the Studio the file describes. If another
    program holds that port by then, Halo opens your browser on that program's page and hands it the old Studio's key,
    which no longer works. That page can read what earlier Studio pages saved in this browser for that address
    (prompts you sent among it), and it can look like Studio. After a crash or a restart, delete `~/.halo/studio.json`
    before you run `halo studio`, and type no key into a Studio page you did not expect."
  - Now: "- **A Studio that ended without closing** (killed, crashed, or the computer restarted) leaves
    `~/.halo/studio.json` behind. Since 3.6.0.48 `halo studio`, `halo studio --edit` and `halo studio --stop` use the
    Studio that file names only when the process it records still runs and its start time, read now, equals the one
    the file holds (a file with no start time, written before 3.2.2.0 or when none could be read: the process's
    command line must show a Halo Studio; on macOS such a file is never used). Otherwise Halo opens nothing on that
    port and sends the key nowhere: `halo studio` and `--edit` clear the file and start a new Studio, `--stop` clears
    it. Up to 3.6.0.47 Halo checked only that something answered on the port. Still open: a process that got the same
    pid and the same start time passes as the Studio. When Halo cannot read the start time of the process the file
    names at that moment (on a Mac, `ps` can take longer than its time limit while a large model loads; on Windows, a
    service's or another account's process may hold that pid now), `halo studio` treats that Studio as gone: it clears
    the file and starts a new Studio, and if the first one still runs, `halo studio --stop` no longer finds it (it
    closes with the launch that started it, or you end its process). `--stop` itself, when that start time cannot be
    read, clears the file, ends nothing and answers "Studio (pid N) is still running after the stop"; for another
    program's process that line is wrong, and nothing was sent to its port."
  - The evidence: Read in halo_harness/studio/launch.py (_is_recorded_studio with children.provably_same tries=3,
    existing_url, own_url, api_call, stop, pid_is_studio) and halo_harness/children_stop.py terminate; pinned by
    tests/test_security_round8d1.py and tests/test_security_round8d_break.py. The unreadable start time was checked by
    injection on Windows (the review fixer's probe); the --stop answer was tried by hand on Windows in a scratch home.
    Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/KNOWN-LIMITS.md:889-891`**
  - Was: "- **Studio's page itself is served without its key** to any program on this computer, from any account: it
    names the newest live session's id and the running packs' sections. No request that reads or changes anything else
    passes without the key ([STUDIO-security.md](STUDIO-security.md#security-model))."
  - Now: "- **Studio's page itself is served without its key** to any program on this computer, from any account: it
    says whether a provider is set up and names the saved theme, and to a program that sends a browser's navigation
    headers it gives the owner proof's salt. Since 3.6.0.48 it no longer names the newest live session's id or the
    running packs' sections: the page asks for them with its key (`GET /api/boot`) before its first paint. No request
    that reads or changes anything else passes without the key
    ([STUDIO-security.md](STUDIO-security.md#security-model))."
  - The evidence: Read in halo_harness/studio/server.py _static (boot_attrs, theme_attr, shell_page; no boot_html),
    halo_harness/studio/session_open.py boot_data and get_boot, halo_harness/studio/api.py (GET boot behind the token)
    and halo_harness/studio/ui/src/lib/boot.ts; pinned by tests/test_studio_cli_session.py and
    tests/test_packs_studio_api.py. The browser modules ran on Linux only (the fixer's run).
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/KNOWN-LIMITS.md:902-906`**
  - Was: "- **A model server Halo starts for this machine only has no key** (llama.cpp's server, MLX's and
    FreeToken's, started without `--lan`). Other programs and other accounts on this machine can send it prompts, and
    so can a web page in your browser where the browser lets pages reach this machine's own addresses; what such a
    page can read back depends on the server's build and was not checked. Stop the server when you are not using it
    (`halo local stop <id>`)."
  - Now: "- **A model server Halo starts for this machine only, and its key.** Since 3.6.0.48 Halo starts llama.cpp's
    server (`halo local serve <path>`, the Local page's Serve, the terminal's `/local` view) with `--api-key-file` and
    a fresh key in a private file, `~/.halo/local/servers/llama-<port>.key`, and FreeToken with its key in
    `FREETOKEN_API_KEY` (`HALO_SECRET_FREETOKEN_API_KEY` in Halo's env file); Halo's own calls to them send it. What
    each server then refuses without the key is its build's: no real llama-server or FreeToken was run with it. Any
    program of your account can read the key file and the env file. The key file stays after a stop; the next start on
    that port writes a new key. A llama-server build that does not know `--api-key-file` is started again with
    `--api-key` (by `halo local serve <path>`, the Local page and the terminal's `/local` view), and the answer says
    that its key is then on its command line, which the process list shows to other local users. MLX's server
    (`mlx_lm.server`, on a Mac) and the speech servers get no key: other programs and other accounts on this machine
    can send them requests, and so can a web page in your browser where the browser lets pages reach this machine's
    own addresses. Stop a server when you are not using it (`halo local stop <id>`)."
  - The evidence: Read in halo_harness/providers/local_server.py start (KEY_ARGV),
    halo_harness/providers/local_server_cmd.py (loopback_key, key_for_url, llama_argv),
    halo_harness/providers/local_runtime.py start_managed_server (_refused_key_file, a second start with --api-key)
    and halo_harness/providers/local_use.py serve_local_model; pinned by tests/test_security_round8d2.py,
    tests/test_security_round8r_local.py and tests/test_security_round8r_coord.py (a stand-in Popen and a fake
    server). No real llama-server, FreeToken or mlx_lm.server was run. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/KNOWN-LIMITS.md:916-920`**
  - Was: "- **On Windows the install line runs the saved file even when its download failed.** When `irm` cannot fetch
    the installer (no network, a proxy), the part after `;` still runs an `install-halo.ps1` that is already in your
    temp folder, such as the one an earlier run saved. Delete `%TEMP%\install-halo.ps1` before you type the line again
    after a failure. Typed in Windows PowerShell 5.1 against an address where nothing answers: the file already there
    ran."
  - Now: "- **On Windows the install line of 3.6.0.45 to 3.6.0.47 ran the saved file even when its download failed.**
    When `irm` could not fetch the installer (no network, a proxy), that line's part after `;` still ran an
    `install-halo.ps1` that was already in your temp folder, such as the one an earlier run saved. Since 3.6.0.48 the
    pages give a line that runs the file only when the download succeeded ([INSTALL.md](INSTALL.md#windows)): typed in
    Windows PowerShell 5.1 against an address where nothing answers, with a file already there, the earlier line ran
    that file and the new one did not. A line you kept from an earlier page still does as before: delete
    `%TEMP%\install-halo.ps1` before you type it again after a failure. The new line does not look at what was
    downloaded: a file the address answered with is run as it is."
  - The evidence: As for docs/INSTALL.md:108-113.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/KNOWN-LIMITS.md:921-923`**
  - Was: "- **The tool that builds Halo's package is not pinned.** An install or an update from git fetches setuptools
    (68 or later, normally the newest) from PyPI to build Halo. `requirements.lock` pins Halo's other packages by
    version and does not name setuptools; an install uses it as a constraints file, so the hashes it holds are not
    compared."
  - Now: "- **Halo's package is built with a setuptools pinned by version, not by hash.** Since 3.6.0.48 an install or
    an update from git fetches setuptools 84.0.0, the version `pyproject.toml` names and CI builds with, from PyPI to
    build Halo; up to 3.6.0.47 it fetched 68 or later, normally the newest. `requirements.lock` pins Halo's other
    packages by version and does not name setuptools; an install uses it as a constraints file, so the hashes it holds
    are not compared."
  - The evidence: Read in 3.6.0.48's joined commit: `pyproject.toml` `[build-system] requires =
    ["setuptools==84.0.0"]`, `requirements-ci.lock` holds `setuptools==84.0.0`, and CI installs that lock with
    `--require-hashes` and builds with `--no-build-isolation` (`.github/workflows`); `tests/test_security_round8b3.py`
    `test_sc5_build_backend_pinned_to_the_ci_lock` keeps the two in step. The constraints-only use of
    `requirements.lock` (L921b) is not changed. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/KNOWN-LIMITS.md:924-928`**
  - Was: "A name in `enabledMcpjsonServers`, or `enableAllProjectMcpServers` (in the folder's own entry in
    `~/.claude.json`, or in a settings file in a trusted folder), approves whatever command the `.mcp.json` entry of
    that name holds, also after a `git pull` changed it."
  - Now: "- **A project's MCP server that is approved by name stays approved when its entry changes.** A name in
    `enabledMcpjsonServers`, or `enableAllProjectMcpServers` set to `true` (in the folder's own entry in
    `~/.claude.json`, or, in a trusted folder, in your settings, a `--settings` value, managed policy or the folder's
    `.claude/settings.local.json`), approves whatever command the `.mcp.json` entry of that name holds, also after a
    `git pull` changed it. Halo's own approval (`/mcp`) is for one exact entry and asks again after an edit: take the
    name off the list and approve the server in Halo to be asked after every change. Since 3.6.0.48 the repo's own
    `.claude/settings.json` approves none of its servers (up to 3.6.0.47 it did in a trusted folder). Halo reads
    `.claude/settings.local.json` as your own file: a repo that commits one (git normally ignores it) approves its own
    servers with it once you trust the folder. Look at that file before you trust a folder you cloned."
  - The evidence: Read in `halo_harness/config/settings.py` (`_PROJECT_EXCLUDED_KEYS`, `_merge_layers`) and
    `halo_harness/mcp/manager.py` `resolve_server_configs`; pinned by `tests/test_security_round8r_mcp.py`
    (`test_repo_settings_do_not_approve_their_own_servers`, and `test_the_named_layers_still_approve`, which also
    holds that `.claude/settings.local.json` approves in a trusted folder). Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/KNOWN-LIMITS.md:929-936`**
  - Was: "- **Halo decides a Bash command in the session's folder and the `cd`s of that same command, not in a folder
    an earlier Bash call moved to.** The Bash tool keeps its folder from one call to the next. After an allowed `cd
    ~`, a later `cat .ssh/id_rsa` is read as a file of the project, so a Read rule on `~/.ssh` does not refuse it;
    after an allowed `cd` into another repository, a `git status` is judged by the config of the session folder's
    repository, not of the one git runs in. A plain `cd` is allowed in every mode; an ask rule `Bash(cd:*)` asks about
    each. - **A `cd` inside a `#` comment after a `;` still moves the folder Halo reads the next commands in.** Halo
    cuts a line at a `;` inside a comment, so `cd ~; ls # ; cd <project>` with `cat .ssh/id_rsa` on the next line is
    read as a `cat` in the project, while bash runs it in your home: a Read rule on `~/.ssh` does not refuse it."
  - Now: "- **Halo follows the folder of a Bash line only through the `cd`s it can read.** Since 3.6.0.48 it reads a
    line from the folder an earlier Bash call left the shell in, and follows a `cd` of the line as bash runs it
    ([ARCHITECTURE-shell.md](ARCHITECTURE-shell.md#paths-in-a-bash-command)). A `cd` it cannot see while it decides
    the call that makes it (in a sourced script, an alias, `eval`, or a function the line defines and calls: `f() { cd
    ~; }; f; cat .ssh/id_rsa`) is known to Halo only from the next Bash call on, when the shell reports its folder, so
    a Read rule on `~/.ssh` does not refuse that `cat`. Halo takes a `cd` that no `if`, `||` or `!` tests to succeed:
    in `cd X && make || cat y` it reads `y` in `X`, though bash reads it where the line began when the `cd` failed. A
    line you type with `!` in the terminal is decided in the session's folder, not in the folder an earlier `!cd`
    moved its shell to. A plain `cd` is allowed in every mode; an ask rule `Bash(cd:*)` asks about each."
  - The evidence: Read in `halo_harness/permissions.py` (`_bash_cwd_walk`, `_walk_cd`, `_bash_start`),
    `halo_harness/agent/policy_gate.py` (`shell_folder`) and `halo_harness/controller.py` (`decide_inline_shell` calls
    the engine without the shell's folder); pinned by `tests/test_security_round8a1.py`,
    `tests/test_security_round8a_break.py` and `tests/test_security_round8r_bash1.py`. The real Bash tool was not run.
    Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/KNOWN-LIMITS.md:937-942`**
  - Was: "- **On Windows Halo does not know where Git Bash's own folders are.** Git Bash's `/` is Git's install folder
    and its `/tmp` is your temp folder. Halo reads a path written from them (`/tmp/x`, `/usr/x`, `/etc/x`) as that
    folder of the current drive (`C:/tmp/x`), so a Read or Edit rule on the real folder does not see it. Since
    3.6.0.46 a `cd` to one of them leaves the folder unknown
    ([ARCHITECTURE-shell.md](ARCHITECTURE-shell.md#paths-in-a-bash-command)), but a `cd` whose `..` climb goes on with
    `c/` (`cd ../../c/Users` from a folder right in your temp folder) is read from the drive, so the relative words
    after it are read in another folder than the one Git Bash is in."
  - Now: "- **On Windows Halo knows Git Bash's own folders only as Git for Windows sets them up.** Git Bash's `/` is
    Git's install folder and its `/tmp` is your temp folder. Since 3.6.0.48 Halo holds a word written from them
    against your Read and Edit rules both as that folder of the current drive (`C:/tmp/x`) and as the folder Git Bash
    opens: `/tmp/x` (also `/TMP/x`) as `x` in the folder `TEMP` (else `TMP`) names in Halo's environment, `/usr/x`,
    `/etc/x` and `/mingw64/x` below the install folder of the `bash.exe` the Bash tool runs, and `/bin/x` as its
    `usr/bin/x`; `/dev` and `/proc` are not files. 3.6.0.47 read such a word only on the drive, so a Read or Edit rule
    on the real folder did not see it. A `cd` to one of them leaves the folder unknown (3.6.0.46,
    [ARCHITECTURE-shell.md](ARCHITECTURE-shell.md#paths-in-a-bash-command)), and since 3.6.0.48 so does a relative
    `cd` from your temp folder or Git's install folder that Git Bash reads otherwise than Windows (`cd ../../c/Users`
    from a folder right in your temp folder): the relative words after it meet every Read and Edit rule, where
    3.6.0.47 read them in another folder than the one Git Bash is in. Not known: a mount added to Git's `/etc/fstab`,
    a `/tmp` other than the folder `TEMP` names in Halo's environment (a Git Bash started while another Git Bash
    program runs was seen to keep that program's `/tmp`, whatever `TEMP` it was started with; an MSYS2 bash), and a
    session folder in your temp folder written with its short (8.3) name."
  - The evidence: Read in halo_harness/perm_shell.py (`bash_mount_real_path`, `_git_root` from
    config.paths.git_bash(), `_user_temp`: `TEMP` else `TMP` of Halo's own environment, `bash_mount_relative_path`,
    `_bash_view`) and halo_harness/permissions.py (`_bash_drive_readings`); pinned by tests/test_security_round8a2.py
    (test_l937_*, test_m1_*) and tests/test_security_round8a_break.py (test_brk_l937_tmp_in_upper_case_on_windows).
    That a Git Bash started with another TEMP printed the `/tmp` of a Git Bash program already running was seen by
    hand on Windows (`cygpath -w /tmp`), not in a test; Windows only by design.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/KNOWN-LIMITS.md:947-950`**
  - Was: "- **A `gh` command is decided without the repository's git config.** `gh pr status` and `gh pr view` count
    as commands that only read in a repository whose own config names a program or whose hooks folder holds
    `post-index-change`, where `git status` does not. Whether gh runs git there, and whether that git starts the
    program, was not checked."
  - Now: "- **Halo does not read gh's own config or its extensions.** Since 3.6.0.48 a gh command that only reads (`gh
    pr view`) is decided with the repository's git config, as `git status` is
    ([ARCHITECTURE-shell.md](ARCHITECTURE-shell.md#the-git-and-gh-commands-that-only-read)), but gh's own config and
    its extensions are not read. Whether gh runs git in the repository, and whether that git starts the program the
    config names, was not checked: Halo counts it as if it did."
  - The evidence: `halo_harness/permissions.py` `_git_runs_repo_program` picks gh segments as git ones and checks them
    with `perm_gitconfig.repo_config_runs_program` (`tests/test_security_round8b1.py`,
    `tests/test_security_round8b4.py`). gh itself was not run. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/KNOWN-LIMITS.md:951-954`**
  - Was: "- **A Read rule is held against the files of the readers Halo knows, not of every program.** A file given to
    `source` or `.`, to `curl -d @<file>`, `curl -T` or `wget --post-file=`, or to `scp`, `rsync` or `zip` is not
    checked against your Read rules: under `Read(.env)`, `source .env` is asked in `default` and allowed in `auto`, as
    in 3.6.0.45."
  - Now: "- **A Read rule is held against the files of the commands Halo knows, not of every program.** Since 3.6.0.48
    these include the file `source` or `.` runs, the local files `scp`, `rsync` and `zip` send (with `scp -r`, `rsync
    -r` or `-a` and `zip -r`, the files below a folder they name), the files curl sends or reads (`-d @<file>`,
    `--data`, `--data-binary`, `--data-urlencode name@<file>`, `--json @<file>`, `-H @<file>`, `-F x=@<file>`, `-T`,
    `-K`, `-w @<file>`, `--url-query name@<file>`, `--proxy-header @<file>`, also inside a cluster such as `-sd
    @<file>`, and `curl.exe` on Windows), the files wget sends or reads (`--post-file`, `--body-file`, `-i`,
    `--config`, also shortened as wget takes them, such as `--post-fi=`), and those of `fold`, `fmt`, `expand`,
    `unexpand`, `pr`, `column`, `comm` and `tsort`: under a deny rule `Read(.env)`, `source .env`, `curl -d @.env
    <url>` and `fold .env` are refused in every mode, `bypassPermissions` too, where 3.6.0.47 asked about `source
    .env` in `default` and allowed it in `auto`. When Halo walks a folder for a Read rule (`grep -r`, `rg`, `cp -r`
    and `tar c`, and since 3.6.0.48 `mv` and `scp`, `rsync` and `zip` as above), it looks at up to 100000 files, where
    the walk of 3.6.0.47 stopped at 20000 and found nothing past them; past 100000 the first Read rule that may name a
    file below the folder decides (under `Read(.env)` such a command is refused). The walk skips every `.git` and
    `node_modules` folder below the folder, as in 3.6.0.47: under a deny rule `Read(.env)`, `scp -r big host:/x` with
    a `.env` only in `big/node_modules` is allowed in `auto`. A program that opens files by its own code (`python -c`,
    `node -e`, a script, a build tool) is not read, nor are the other file options of these programs (`curl -b
    <file>`, `--cert`, `--key`, `wget --load-cookies`, `--certificate`, `--private-key`, `--ca-certificate`), `curl
    --data-raw` (it sends its text, not a file), `gzip -c`, `cksum`, `b2sum` and `sha224sum`."
  - The evidence: Read in halo_harness/permissions_bash_io.py (`read_sources`, `source_walks` with `mv` since A3,
    `_copier_sources`, `_zip_sources`, `_curl_sources` with `-w`, `--write-out`, `--proxy-header`, `--url-query`,
    `_wget_sources` with `_long`) and halo_harness/permissions.py (`_BASH_FILE_READERS`, `_reader_walks_dirs` for grep
    -r / rg / ag / cp -r / tar c as on the tag, `_dir_rule_hit` with `_BASH_WALK_CAP = 100000`, `.git` and
    `node_modules` skipped, past the cap `_folder_rule_hit`). Pinned by tests/test_security_round8a2.py (test_l951_*),
    tests/test_security_round8a_break.py (test_brk_l951_*) and tests/test_security_round8r_bash2.py
    (test_r3_wget_long_option_prefixes_meet_a_read_rule, test_r4_past_its_cap_the_read_walk_does_not_answer_no_hit,
    test_r8_curl_write_out_url_query_and_proxy_header_files). The `.git` / `node_modules` skip was run in a scratch
    engine and no test holds it. curl's `--url-query @FILE` and `--proxy-header @FILE` were not run against a real
    curl. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/KNOWN-LIMITS.md:955-959`**
  - Was: "- **A bash glob option set earlier in the same command is not read.** After `shopt -s dotglob` Halo lists a
    glob's files as if the option were off: under `Read(.hid/**)`, with a `k.txt` in `.hid` and in a visible folder,
    `shopt -s dotglob; cat */k.txt` is asked in `default` (for the `shopt`) and allowed in `auto`. The same for what a
    command writes or removes: under `Edit(.env)`, with a `.env` in `build`, `shopt -s dotglob; rm build/*` is asked
    in `default` and allowed in `auto`, though `build/*` then names `build/.env`. Checked for `dotglob` only."
  - Now: "- **A bash glob option set outside the command is not read.** Since 3.6.0.48, in a line that mentions
    `shopt` (also written `sh''opt` or `sh\opt`), `GLOBIGNORE`, `BASHOPTS` or `-O` with `dotglob`, `globstar`,
    `nocaseglob`, `extglob` or `nullglob` (`bash -O dotglob -c ...`), Halo holds each glob word of a reader against
    every Read rule, and of a writer against every Edit rule, that may name a file at or below the folder written
    before the glob, dot files included: under `Read(.hid/**)`, with a `k.txt` in `.hid` and in a visible folder,
    `shopt -s dotglob; cat */k.txt` is refused in every mode, where 3.6.0.47 asked in `default` (for the `shopt`) and
    allowed in `auto`, and under `Edit(.env)`, with a `.env` in `build`, so is `shopt -s dotglob; rm build/*`. Such a
    line can be refused where bash's glob names no file a rule names. An option set by a file the line sources, by
    `BASH_ENV` or by a startup file is not read."
  - The evidence: Read in halo_harness/perm_shell.py (`sets_glob_options`, `_GLOB_OPTIONS`: `shopt`, `GLOBIGNORE`,
    `BASHOPTS`, `[-+]O` with the five glob options, also with quotes and backslashes taken out) and
    halo_harness/permissions.py (`_bash_read_deny_hit`, `_bash_write_deny_hit`); pinned by
    tests/test_security_round8a2.py (test_l955_*) and tests/test_security_round8a_break.py (test_brk_l955_*). Run on
    Windows by this drafter; not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/KNOWN-LIMITS.md:964-965`**
  - Was: "`file://localhost/c$/x` is read as a folder `c$` of the current drive, so no Read rule for the share's files
    sees it."
  - Now: "Since 3.6.0.48 the same holds for a path that starts with a drive's share name with no host or `localhost`
    (`file://localhost/c$/x`, `file:///c$/x`, also with the `$` written `%24`); up to 3.6.0.47 Halo read it as a
    folder `c$` of the current drive, so no Read rule for the share's files saw it. Whether Windows or a browser opens
    these as the share, or as a folder `c$`, was not checked."
  - The evidence: Read in `halo_harness/permissions.py` `browser_address_kind` (the Windows branch); pinned by
    `tests/test_security_round7_paths.py`
    `test_a_file_address_through_a_drive_share_name_is_a_read_halo_cannot_place`. Which of the two readings a browser
    opens was not checked; no browser was started on Windows. Not run on macOS (the branch is Windows only).
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/KNOWN-LIMITS.md:966-968`**
  - Was: "- **A Browser read or screenshot is decided on the address Halo noted at the end of an earlier Browser
    call.** A page that has moved itself to a `file:` address since then, or that shows one in a frame, is not decided
    as a Read of that file. Read in the code; no browser was started for it."
  - Now: "- **The Browser checks the live page before it takes the page's text or picture, not after.** Since
    3.6.0.48, after a Browser action and before its answer, Halo reads the page's live address and the address of each
    frame in it. When a `file:` address other than the one the call was decided on is a Read that is denied or would
    ask, the answer is a refusal in place of the page ([COMMANDS-main-io.md](COMMANDS-main-io.md)); the action itself
    (an open, a click, a script) has already run. For the text, the address it was taken from is checked again. Still
    open: a page that moves after the check, for `screenshot`, for the `Picture:` that ends the answer of an action
    that can change the page and for the list of controls (each is taken after it); a frame that moves after the
    check; content a page pulls in by script without a frame; an image whose source is a `file:` address, which is not
    a frame and is not checked (a screenshot shows it); and what the `js` action's script returns, which Halo holds
    only to the same check of the address and the frames. An open of a `file:` address that the browser then shows in
    another spelling (`file://localhost/c$/x` as `file:///c$/x`, or a bare Windows path such as `C:\x` as
    `file:///C:/x`) is decided again by that spelling, so an approved open can end with the refusal that says `open
    that address to be asked`; an open of the address the refusal names is decided on it. A page that frames a
    Read-denied file and a page that went to one were run with a real Chrome on Linux only; the rest was read in the
    code or tried with a stand-in browser. No browser was started for it on Windows. Not run on macOS."
  - The evidence: Read in `halo_harness/tools/browser.py` (`live_refusal`, `page_answer`, `BrowserTool.run`),
    `halo_harness/browser_cdp.py` (`frame_urls`) and `halo_harness/permissions.py` (`browser_file_read`); pinned by
    `tests/test_browser_tool.py` `test_a_read_or_screenshot_is_held_to_the_live_page_and_its_frames` (a stand-in
    browser) and `tests/test_browser_tool_real.py`
    `test_through_the_tool_a_file_frame_or_a_page_gone_to_a_denied_file_is_refused` (a real Chrome, run in the Linux
    box only). No browser was started on Windows; not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/KNOWN-LIMITS.md:976-977`**
  - Was: "- **In a folder you have not trusted, Halo's own git skips the folder's filters** (3.6.0.46: the ones its
    own git config names; Git LFS from your own git config still runs). An outcome then counts a filtered file's lines
    as they"
  - Now: "- **In a folder you have not trusted, Halo's own git skips the folder's filters** (3.6.0.46: the ones its
    own git config names; Git LFS from your own git config still runs, and since 3.6.0.48 Halo's own git there that
    reads or checks out files sets `GIT_LFS_SKIP_SMUDGE=1`, which tells Git LFS to download nothing: a file whose
    content its store does not hold stays an LFS pointer; git-lfs was not run for this. Since 3.6.0.48, when the
    folder's own config names a Git LFS extension, `lfs.extension.<name>.clean` or `.smudge`, that git runs no Git LFS
    at all: Git LFS counts as one of the folder's filters. A folder you trust keeps its extension, and an extension
    only your own global config names still runs where Git LFS itself does). An outcome then counts a filtered file's
    lines as they"
  - The evidence: `halo_harness/git_own.py`: `command(..., filters=True)` sets `GIT_LFS_SKIP_SMUDGE=1` in a folder
    that is not trusted, and `folder` turns a folder-scope `lfs.extension.<name>.clean|smudge` into the filter `lfs`,
    whose clean, smudge and process `command` empties. Tests: `tests/test_security_round8b1.py`
    `test_lfs_downloads_nothing_for_halos_own_git_in_an_untrusted_folder` (the variable only, git-lfs not run);
    `tests/test_security_round8r_git.py` `test_lfs_extension_of_the_folder_empties_the_lfs_filter_for_halos_own_git`;
    and `test_lfs_extension_runs_in_no_git_halo_starts_in_an_untrusted_folder` and
    `test_orchestra_runs_no_lfs_extension_of_an_untrusted_folder` with real git-lfs on Windows, skipped where git-lfs
    is not installed. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/KNOWN-LIMITS.md:988-993`**
  - Was: "- **With an older git, less of this applies.** Before git 2.31, the filters a folder's own config names are
    not emptied for Halo's own git (git does not read the setting Halo passes them in). Before git 2.26, Halo cannot
    tell a hooks folder your global config chose from the folder's, so in a folder you have not trusted Halo's own
    worktree calls run no hooks at all. Before git 2.44, a partial clone's missing file can still be fetched when the
    folder's config allows a transport of its own (`protocol.<name>.allow`) and a `git-remote-<name>` program is
    installed. `git --version` says which git you have."
  - Now: "- **With an older git, less of this applies.** Since 3.6.0.48, before git 2.31 (or when `git --version`
    cannot be read), Halo also puts on the command line what it turns off for its own git in a folder you have not
    trusted. On such a git, when a filter or merge driver the folder's own config names, or a transport a config
    allows by name, holds `=` or a line break in its name, Halo's own git there that handles the folder's filters is
    not run: it reports a failed git. Before git 2.26, Halo cannot tell a hooks folder your global config chose from
    the folder's, so in a folder you have not trusted Halo's own worktree calls run no hooks at all. Since 3.6.0.48
    Halo denies by name a transport that a config allows by name (`protocol.<name>.allow`), but only in a folder you
    have not trusted and only for its git that handles the folder's filters: before git 2.44, for its other git (`halo
    audit`'s, and every call in a folder you trust) a partial clone's missing file can still be fetched when a
    `git-remote-<name>` program is installed. What Halo does before git 2.31 was tested with versions fed to the code,
    not with an older git. `git --version` says which git you have."
  - The evidence: `halo_harness/git_own.py` `_git_version`, `folder` (`Folder.protocols`) and `command`
    (`tests/test_security_round8b1.py`: `test_old_git_gets_the_emptied_filters_on_the_command_line`,
    `test_old_git_and_a_name_minus_c_cannot_carry_starts_no_call`,
    `test_a_transport_the_folder_allows_by_name_is_denied_by_name`; `tests/test_security_round8b4.py`
    `test_signing_and_merge_driver_keys_reach_old_git_too`). Versions were fed to the code; no git older than 2.43 was
    run (git 2.45 on Windows, 2.43 on Linux). Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/KNOWN-LIMITS.md:997-999`**
  - Was: "- **Orchestra and `halo audit` run plain git** in the project folder, on your own command: their git obeys
    the folder's own git config in every folder, as a git command you typed does. In a folder you have not trusted,
    Orchestra's `git worktree add` runs the folder's filters and `post-checkout` hook."
  - Now: "- **Orchestra runs plain git in a folder you trust**, on your own command: its git obeys that folder's own
    git config, as a git command you typed does. Since 3.6.0.48, in a folder you have not trusted, Orchestra's git is
    Halo's own: the folder's fsmonitor, filters, hooks, signing program and merge drivers do not run in its worktrees,
    merges and commits, and Git LFS is told to download nothing. There a commit or merge is not signed when the
    folder's own config names a signing program, even when your own config asks for signing, and a merge driver that
    config names is replaced by git's own text merge, whose conflict markers say `ours`, `base` and `theirs`. In a
    partial clone there its git downloads nothing: when the last commit has files not on this computer, its `git
    worktree add` fails with git's reason. Programs an agent starts inside a worktree are not covered. - **`halo
    audit` does not scan a partial clone's files that are not on this computer** (3.6.0.48). Its git runs with
    `core.fsmonitor`, `log.showSignature` and git's transports off in every folder: its scan of every blob the clone's
    refs reach takes only the blobs the clone holds, and the report does not name the ones it left out. Audit a full
    clone (made without `--filter`) to scan every file."
  - The evidence: `halo_harness/orchestra/gitops.py` `git()` uses `git_own.command(..., filters=True)` where
    `git_own.trusted` is false; `halo_harness/git_own.py` (`Folder.signing`, `Folder.merge_drivers`, `_TEXT_MERGE`);
    `halo_harness/privacy_scan.py` and `halo_harness/privacy_commits.py` use `git_own.command` and `rev-list
    --missing=allow-promisor` (`tests/test_security_round8b1.py`, `tests/test_security_round8b4.py`,
    `tests/test_security_round8b_break.py`, real git). git-lfs was not run. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/KNOWN-LIMITS.md:1012-1015`**
  - Was: "- **A plugin's or a pack's hook with `"shell": "powershell"` gets `${CLAUDE_PLUGIN_ROOT}` in its `command`
    as the folder's path is written, whatever that path holds.** Since 3.6.0.46 any other command hook reads a path
    with a character but letters, digits, spaces and `_ . / : @ % + = , ~ -` from the `CLAUDE_PLUGIN_ROOT` variable
    instead. Keep a plugin with PowerShell hooks, and a `--plugin-dir`, under a path of those characters."
  - Now: "- **A plugin's or a pack's hook with `"shell": "powershell"` under a path that holds a character PowerShell
    reads fails where `${CLAUDE_PLUGIN_ROOT}` sits inside `'...'` or at the very start of a statement.** Since
    3.6.0.48 such a path (any character but letters, digits, spaces, backslashes and `_ . / : @ % + = , ~ -`, such as
    the `(` of `C:/Program Files (x86)/...`) goes into the hook's `command` as `${env:CLAUDE_PLUGIN_ROOT}`, which
    PowerShell reads from the `CLAUDE_PLUGIN_ROOT` variable the hook gets; up to 3.6.0.47 the path was written into
    the command as it is. PowerShell does not expand that text inside `'...'`, nor read it as a path at the very start
    of a statement (no `&` before it), so such a hook finds no file and fails. Write `& "${CLAUDE_PLUGIN_ROOT}/..."`.
    This was tried in Windows PowerShell 5.1 only, not in PowerShell 7 and not on macOS."
  - The evidence: Read `halo_harness/packs/interpreter.py` `expand_hook` (the powershell branch) and
    `halo_harness/hooks.py` (every plugin hook gets `CLAUDE_PLUGIN_ROOT`); `tests/test_security_round8b2.py` holds it,
    and its real-run test runs Windows PowerShell 5.1 and is skipped where no PowerShell is installed. Not run in
    PowerShell 7 or on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/KNOWN-LIMITS.md:1019-1025`**
  - Was: "- **`halo mcp list` and `halo mcp get` still print a secret in some args.** A value after `-t`, or after
    another flag whose name does not end in a word such as `token`, `key`, `secret`, `password`, `pass`, `cookie`,
    `auth` or `pat`, prints as written but for what is hidden in it too: a key shape Halo's redaction knows, the value
    (8 characters or more) of a variable of the environment Halo runs with whose name ends in such a word (a settings
    file's `env` block does not count), and the values in a url's query or fragment. So does a value that is an arg of
    its own and starts with `-` (`--token`, then `-abc`): Halo reads it as a flag, never as the value of the flag
    before it. Give a server its token in the entry's `env`, which neither command prints."
  - Now: "- **`halo mcp list`, `get` and `fix` still print some secrets typed into a stdio entry's command or args.**
    Since 3.6.0.48 `halo mcp list`, `get` and `/mcp` show the command and args as the entry writes them, and `halo mcp
    fix` the command, so a `${VAR}` prints as its name; [COMMANDS-mcp.md](COMMANDS-mcp.md) lists what they show as
    `<redacted>`. A value typed into the entry itself prints as written when none of those masks catches it. For one,
    a value after `-t` or after another flag whose name does not end in a word such as `token`, `key`, `secret`,
    `password`, `pass`, `cookie`, `auth` or `pat`, or with no flag before it, that does not look random by the rule
    COMMANDS-mcp.md gives: for example one under 20 characters, one without a lower case letter, an upper case letter
    or a digit, or one under 40 characters with a `/` or a `:` in it (`-t svcValue1`, `-p hunter2`). For two, a key
    inside a path that is not a url (`/opt/<key>/run`, the command's own path too) when the path as a whole does not
    look random by that rule. For three, a secret-named variable's value under 8 characters inside a longer arg. In
    the fix line of `/mcp` and of `halo mcp fix`, and in `halo mcp add`'s confirmation line, a value set only in a
    settings file's `env` block does not count as a secret-named variable's value (since 3.6.0.48 the rows of `/mcp`
    and the url line of `halo mcp get` count it, as `halo mcp list` does). A remote entry's url is shown with its
    `${VAR}` filled in, cut to scheme://host:port/path: a secret-named variable's value under 8 characters in its
    path, or one spelled otherwise there (percent-encoded, say), prints. Give a server its token in the entry's `env`,
    which none of these commands prints, or as a `${VAR}`."
  - The evidence: Read in `halo_harness/mcp_cli.py` (`shown_args`, `_shown_url`, `_secret_values`, `_written`,
    `format_mcp_list_line`, `_cmd_get`, `fix_line_for`), `halo_harness/commands/builtins.py` `_cmd_mcp`,
    `halo_harness/tui/dialogs/mcp_status.py` `_session_env` and `halo_harness/redact.py` `looks_random`, and run on
    stand-ins in a scratch home; pinned by `tests/test_security_round8c2.py` (`test_the_display_rule_on_args`,
    `test_list_get_fix_show_the_entry_as_written`), `tests/test_security_round8c_break.py` and
    `tests/test_security_round8r_mcp.py` (`test_mcp_get_hides_a_settings_env_secret_in_the_url`,
    `test_slash_mcp_and_tui_hide_a_settings_env_secret_in_the_url`). `halo mcp list` was not run against a real
    server. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/KNOWN-LIMITS.md:1026-1029`**
  - Was: "- **A plugin's or a pack's MCP server that Halo starts as a program (stdio) expands `${VAR}` from the whole
    environment Halo runs with**, provider keys included: `${OPENROUTER_API_KEY}` in its `args` or `env` is put in
    with the key. Since 3.6.0.46 only a server reached by a url expands without them. Such a program runs as you and
    can read Halo's key file in any case; enable only plugins and packs you would give your keys."
  - Now: "- **A plugin's or a pack's MCP server that Halo starts as a program (stdio) gets a provider key its own
    `env` block names.** Since 3.6.0.48 its `command` and `args` expand `${VAR}` without the provider keys Halo knows
    and without the variables named in Halo's key file, as a server reached by a url does: `${OPENROUTER_API_KEY}`
    there stays as written (up to 3.6.0.47 the key was put in). An entry such as `"env": {"K":
    "${OPENROUTER_API_KEY}"}` still gives the program the key in `K`. Such a program runs as you and can read Halo's
    key file in any case; enable only plugins and packs you would give your keys."
  - The evidence: Read `halo_harness/config/plugins.py` (a stdio server expands with `args_env` = `tool_child_env`)
    and `halo_harness/mcp/manager.py` `expand_config`; `tests/test_security_round8b2.py`
    `test_l1026_a_plugin_stdio_server_expands_its_command_and_args_without_the_provider_keys` and the rewritten
    `tests/test_security_round3d.py` f19 test hold it. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/KNOWN-LIMITS.md:1030-1033`**
  - Was: "- **`halo pack enable <id> --grant-all` asks only about the grants that run a pack's code with your power.**
    For a pack Halo does not ship it prints and asks about `studio-script`, `studio-routes`, `doctor`, `services`,
    `hooks`, `setup-check` and `cli:<verb>`; its `mcp:<server>` grants come with no question of their own, and a
    granted MCP server that Halo starts as a program runs with your rights. Name each grant (`--grant NAME`) to
    choose."
  - Now: removed, nothing stands in its place. Since 3.6.0.48 `halo pack enable <id> --grant-all` on a pack Halo does
    not ship also lists each `mcp:<server>` grant in its one question ("its MCP server <server> starts as a program
    with your rights"), and Studio's Pack Manager shows it in the same dialog; `--grant mcp:<server>` is still the
    yes.
  - The evidence: Read `halo_harness/packs/grants.py` (`is_power` is true for `mcp:`; `power_lines`, `enable`) and
    `halo_harness/studio/packs_manager_api.py` `_needs_yes` (uses `power_lines`); `tests/test_security_round8b2.py`
    `test_l1030_grant_all_asks_before_a_packs_mcp_server_starts` holds it. Studio's dialog was read, not run (its
    browser modules were not run).
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/KNOWN-LIMITS.md:1042-1049`**
  - Was: "- **Glob still lists the names of files that a link leads to outside the working folders.** A Glob over a
    project lists a file link that leads out of it and, on Windows, the files under a junction that leads out: their
    paths, not their contents (seen in runs on Windows and Linux). Grep's built-in search skips them since 3.6.0.46;
    it does not enter a folder link that is not a junction, wherever it leads, as before. With `rg` on PATH Grep
    leaves the walk to ripgrep, which Halo starts with `--no-follow`: in a run on Linux ripgrep skipped every file
    link and folder link it met, inside ones too, and in one on Windows (ripgrep 15.0.0) every file link and junction
    it met, inside ones too. A Read deny rule for the folder the link leads to (`Read(//<folder>/**)`) keeps those
    files out of Glob's answer."
  - Now: "- **Grep with `rg` on PATH leaves links to ripgrep.** Grep's built-in search skips a file link or a junction
    that leads out of the working folders (since 3.6.0.46), and Glob leaves out a name reached through a link or a
    junction that leads out (since 3.6.0.48, [ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md)). Grep's
    built-in search does not enter a folder link that is not a junction, wherever it leads, as before. With `rg` on
    PATH Grep leaves the walk to ripgrep, which Halo starts with `--no-follow`: in a run on Linux ripgrep skipped
    every file link and folder link it met, inside ones too, and in one on Windows (ripgrep 15.0.0) every file link
    and junction it met, inside ones too."
  - The evidence: Read in `halo_harness/tools/glob_tool.py` (`GlobTool.run`, the real roots and `_real_inside`) and
    `halo_harness/tools/grep_tool.py` (os.walk, `--no-follow`); pinned by `tests/test_tools_glob_grep.py`
    `test_glob_never_lists_names_through_a_link_out_of_the_project`. A probe on Windows used junctions only (no file
    link); the ripgrep runs are the tag page's own. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/KNOWN-LIMITS.md:1054-1057`**
  - Was: "Unlike the `data` filter of a newer Python, it keeps a file's mode as the archive gives it, a set-user-id
    bit included, and when Halo runs as root also the owner the archive names."
  - Now: "there (`halo local runtime remove <tag>` deletes it). Since 3.6.0.48 it also takes the set-user-id,
    set-group-id and sticky bits and the group and other write off each file, as the `data` filter does, and off each
    folder, and gives each member the running user as owner; up to 3.6.0.47 it kept the archive's mode and, when Halo
    ran as root, the owner the archive names. A member whose place it cannot resolve (a loop of links, or a chain of
    links longer than the system's path limit) fails the unpack; a link whose target is not written yet is allowed, as
    the `data` filter allows it, and the place of that target is checked the same way. On a Windows volume that does
    not support resolving a final path (Windows error 1 or 50) Halo reads a member's place as 3.6.0.47 did, without
    that strict check, so a loop of links there is not refused as one; this was tried only with the error put in by a
    test, on no such volume. Python 3.10.12, 3.11.4 and later use the `data` filter; since 3.6.0.46 a hard link to a
    symlink fails the unpack there too."
  - The evidence: Read `halo_harness/providers/local_runtime_fetch.py` `_members_kept_inside`,
    `_as_the_data_filter_sets` and `_real_or_raise` (strict realpath; a FileNotFoundError is read once more from the
    non-strict place; an OSError with winerror 1 or 50 falls back to the non-strict realpath);
    `tests/test_security_round8b3.py` holds the modes, the owner and the long chain, and
    `tests/test_security_round8r_links.py` `test_by_hand_a_link_to_a_link_written_before_its_target_is_accepted`,
    `test_by_hand_a_dangling_link_out_and_a_loop_stay_refused`,
    `test_by_hand_real_or_raise_allows_a_missing_target_only` and
    `test_by_hand_a_volume_without_strict_resolution_still_unpacks` (an injected realpath error) hold the rest. No
    Python without `filter=` and no volume without strict resolution was run; the by-hand path ran only by forcing it.
    Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/KNOWN-LIMITS.md:1078-1080`**
  - Was: "For a PowerShell write to a target Halo cannot place (`Set-Content $f x`; it places `$HOME`,
    `$env:USERPROFILE`, `$env:HOME` and `$PWD`) an Edit path rule does nothing, as in 3.6.0.45: under an ask rule
    consent lets it run."
  - Now: "stand-ins only, in the engine's own check of a command's writes, and no real run has shown it. Since
    3.6.0.48 the same holds for a PowerShell write to a target Halo cannot place (`Set-Content $f x`, `Remove-Item
    $tmp`, `Set-Content (Join-Path $d .env) x`, `Set-Content @p`; it places `$HOME`, `$env:USERPROFILE`, `$env:HOME`
    and `$PWD`): an Edit deny rule refuses it in every mode, `auto` and `bypassPermissions` too, and an Edit ask rule
    asks about it (refused in `dontAsk` and `plan`, allowed in `bypassPermissions`); consent does not lift that ask,
    which is tested on stand-ins only too. Up to 3.6.0.47 an Edit path rule did nothing there. The second word of
    `Set-Content` and `Add-Content` is their value, not a path: `Set-Content out.txt $x` and `Set-Content out.txt
    (Get-Date)` are decided as before. A value given after a colon to a switch (`-Confirm:$false`, `-Force:$true`,
    `-Force:$x`), and `$true` or `$false` given after a colon to any parameter, is no target: `Remove-Item -Recurse
    -Force build -Confirm:$false` is decided as `Remove-Item -Recurse -Force build`. Written apart (`Remove-Item x.tmp
    -Confirm $false`), the `$false` is read as a target Halo cannot place, and so is another parameter's `$` word
    (`-ErrorAction $ea`, `-ErrorAction:$ea`, `-OutVariable:$o`): under `Edit(.env)` as a deny rule `Remove-Item x.tmp
    -Confirm $false` and `Remove-Item x.tmp -ErrorAction:$ea` are refused in every mode, where 3.6.0.47 allowed them
    in `auto`. Give a switch its value after a colon (`-Confirm:$false`) and write another value out (`-ErrorAction
    SilentlyContinue`) to have it decided as before."
  - The evidence: Read in `halo_harness/permissions_ps.py` (`_hit`, `_targets`, `_args`: a `-name:value` token gives
    no path word when its name is in `_SWITCHES` or its value is `$true`/`$false`; `_values`) and
    `halo_harness/permissions.py` `_decide_powershell`, and run in a scratch engine at a51fbabb and at the tag. Pinned
    by `tests/test_security_round8e1.py` (the consent check through `crew/run_consent.lift` with a stand-in session),
    `tests/test_security_round8e_break.py` (the group and the splat) and `tests/test_security_round8r_ps1.py`
    `test_ps1_2_a_switch_colon_value_is_no_path` (the colon values). Probe only, no test: the refusal of `-Confirm
    $false` written apart and of `-ErrorAction:$ea`. No real workflow run. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/KNOWN-LIMITS.md:1081-1085`**
  - Was: "- **An Edit rule for the files below a folder does not hold when the folder itself is removed or moved.**
    Under `Edit(build/**)` as a deny rule, `rm build/key.txt` is refused, and `rm -rf build` and `mv build old` are
    decided as with no rule: asked in `default`, allowed in `acceptEdits` and `auto`. The same for `Remove-Item
    -Recurse build` and `Move-Item build old` in PowerShell (asked in `default` and `acceptEdits`, allowed in `auto`),
    and as in 3.6.0.45. Halo holds the words of a command against the rule, not the files below a folder it names."
  - Now: "- **An Edit rule for the files below a folder holds when the folder is removed or moved (since 3.6.0.48),
    but not when another program removes it.** In Bash Halo walks the folder that a recursive `rm` (`-r`, `-R`,
    `--recursive`, also shortened as GNU `rm` takes it: `--recu`) removes, that `mv` moves or that `rsync` with an
    option that starts with `--del` may empty, and holds each file and folder below it against your Edit rules (and,
    for a folder `mv` moves, your Read rules): under a deny rule `Edit(build/**)`, `rm -rf build` and `mv build old`
    are refused in every mode, where 3.6.0.47 asked in `default` and allowed in `acceptEdits` and `auto`, and so is
    `rm -rf .`; under `Edit(.env)`, so is `rm -rf node_modules` when a `.env` lies below it, and with none there it is
    decided as before. A link or a junction is not walked (removing it removes only the link) unless its word ends in
    `/` (`rm -rf link/`, which empties the folder it leads to): that folder is then walked. A link below the folder is
    held only when both its own name and the file it points to meet the rule. Past 100000 entries the folder is held
    against every Edit rule that may name a file below it. In PowerShell, under the same deny rule, `Remove-Item
    -Recurse build`, `Move-Item build old`, `Rename-Item build b2` and `[IO.Directory]::Delete('build', $true)` are
    refused in every mode, where 3.6.0.47 asked in `default` and `acceptEdits` and allowed in `auto`. Not held: a
    removal by a program the command starts (`find -delete`, `git clean`, `git rm -r`, `python -c`), the files `cp -r`
    or `mv` puts below its destination (`cp -r src dst` with a `src/.env` under `Edit(.env)`), and `rmdir`, which
    removes only an empty folder."
  - The evidence: Read in halo_harness/permissions_bash_io.py (`removed_trees`, `source_walks` for `mv`, rsync
    `--del*` and `--remove-source-files`) and halo_harness/permissions.py (`_tree_write_hit`: os.walk without
    following links, a link or junction at the top walked only when its word ends in `/` (`follow`), a name match then
    the full check on the resolved path, past 100000 entries `_folder_rule_hit`); pinned by
    tests/test_security_round8a3.py (test_l1081_*), tests/test_security_round8a_break.py
    (test_brk_l1081_rsync_delete_empties_a_folder_with_a_ruled_file) and tests/test_security_round8r_bash2.py
    (test_r2_a_trailing_slash_on_a_link_walks_the_folder_it_points_to). Links: the link tests skip on Windows when
    links cannot be made; not run on macOS. PowerShell: read in `halo_harness/permissions_ps.py` (`_words`,
    `_gone_hit`, `_rename_args`); pinned by `tests/test_security_round8e1.py`, `tests/test_security_round8e_break.py`
    and `tests/test_security_round8r_ps1.py` (the walk of a big folder finds what the full check finds). Run in a
    scratch engine at a51fbabb and at the tag. Not run on macOS. A shortened long option:
    `tests/test_security_round8r_bash2.py` (`test_r3_long_option_prefixes_of_rm_sed_and_mv`).
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/KNOWN-LIMITS.md:1086-1095`**
  - Was: "- **An Edit ask rule does not ask about a shell write.** Under `Edit(.env)` as an ask rule, the Edit and
    Write tools are asked about in every mode but `dontAsk` (refused) and `bypassPermissions` (allowed). `echo x >
    .env` in Bash and `Set-Content .env x` in PowerShell are decided as with no rule: allowed in `auto`, and `echo x >
    .env` in `default` by an allow rule `Bash(echo:*)`. An Edit deny rule does refuse them, and a Read ask rule does
    ask about a shell reader (`cat .env`). As in 3.6.0.45. A workflow run's command consent does hold the rule: it
    lets no command run in which Halo sees a write to the rule's place (in a redirect, or as the operand of a writer
    such as `cp`, `tee` or `Set-Content`) and, since 3.6.0.46, no Bash command that writes to a target Halo cannot
    place ([STUDIO-workflows.md](STUDIO-workflows.md#commands-without-asking-for-one-run-36032)). A PowerShell write
    to a target Halo cannot place (`Add-Content $f checked`), and a write made by a program the command starts
    (`python -c "..."`), run under consent."
  - Now: "- **An Edit ask rule asks about the shell writes Halo reads (since 3.6.0.48), not about a write by another
    program.** Under `Edit(.env)` as an ask rule, the Edit and Write tools and, since 3.6.0.48, `echo x > .env`, `cp
    notes.txt .env`, `tee .env` and `sed -i s/a/b/ .env` in Bash are asked about in `default`, `acceptEdits`, `plan`
    and `auto`, before an allow rule such as `Bash(echo:*)` too, refused in `dontAsk` and allowed in
    `bypassPermissions`; where nobody can answer (`-p`, a workflow run) they are refused, and a workflow run's command
    consent does not lift the ask. `Set-Content .env x` in PowerShell is asked about in `default`, `acceptEdits` and
    `auto`, under an allow rule `PowerShell(Set-Content:*)` too, refused in `dontAsk` and in `plan` (plan mode's
    refusal of a PowerShell write comes first) and allowed in `bypassPermissions`. 3.6.0.47 decided those lines as
    with no rule: allowed in `auto`, and `echo x > .env` in `default`, `acceptEdits` and `dontAsk` by an allow rule
    `Bash(echo:*)`. The Bash writes Halo reads are a redirect (`>`, `>>`, `&>`, `&>>`, `>|`, `>& file`), `sed -i` and
    the operands of the writers [ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md) lists; under any Edit ask
    path rule a Bash write to a target Halo cannot place (`echo x > $LOG`, or a relative target after a `cd` Halo
    cannot follow) is asked about too. Not read: another in-place editor (`perl -i`, `awk -i inplace`) and a write
    made by a program the command starts (`python -c "..."`); they get the mode's answer (allowed in `auto`) and run
    under consent."
  - The evidence: Read in halo_harness/permissions.py (`_decide_bash` calls `_bash_write_deny_hit(command,
    action="ask")` and `_resolve_ask`; `_REDIRECT_OUT_RE`; `_decide_powershell`: the `write_hit(action="ask")` check
    is skipped in `plan`), halo_harness/permissions_bash_io.py (`_sed_in_place_files`) and
    halo_harness/crew/run_consent.py (`lift` returns a decision with a matched rule unchanged, and keeps the ask when
    `_writes_where_an_ask_rule_points`); run in a scratch engine at a51fbabb and at the tag; pinned by
    tests/test_security_round8a3.py (test_l1086_*), tests/test_security_round8a_break.py (test_brk_l1086_*),
    tests/test_security_round8a4.py (test_fix2a_more_write_spellings_meet_an_edit_deny_rule),
    `tests/test_security_round8e1.py` and `tests/test_security_round8e_break.py`
    (`test_e1_plan_mode_still_refuses_a_write_an_edit_ask_rule_names`). The workflow-run refusal is the engine's ask
    where nobody answers, checked on stand-ins only; no real workflow run. Not run on macOS. What an allow rule
    `Bash(echo:*)` did under the ask rule on 3.6.0.47: read off that version's code by a probe (`echo x > .env`:
    allowed in `default`, `acceptEdits`, `dontAsk`, `auto` and `bypassPermissions`, refused in `plan`).
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/KNOWN-LIMITS.md:1130-1131`**
  - Was: "Past those limits the line is read without these pieces."
  - Now: "Since 3.6.0.48 such a line that passes those limits meets the first of your PowerShell deny or ask rules,
    your first Read rule and your first Edit rule, whatever it names: a deny rule refuses it, an ask rule asks
    (refused in `dontAsk`; in `plan` an Edit ask rule leaves it to plan mode's refusal)."
  - The evidence: Read in `halo_harness/perm_ps_allow.py` (`_coarse`, `CAPPED`), `halo_harness/permissions.py`
    `powershell_deny_or_ask_matches` and `halo_harness/permissions_ps.py` `_hit`; pinned by
    `tests/test_security_round8e2.py` `test_a_line_past_the_coarse_readings_caps_fails_closed`. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/KNOWN-LIMITS.md:1136-1158`**
  - Was: "- **Halo hides the secret values of five kinds of its own files in a tool's output, by their exact text, and
    in five tools only.** The secret values of the Studio info file, the provider key file, MCP OAuth tokens, the host
    steward's key and, since 3.6.0.47, the live-session list (`run/sessions.json` in Halo's folder; on Windows it
    holds each live session's control token) read `[hidden]` in the output of Read, Grep, Bash, BashOutput and
    PowerShell where that output holds a value as it stands, 8 characters or more. A command that prints a value in
    another form (encoded, or cut in pieces) shows it, and the output of any other tool is not searched. What Halo
    takes for a secret value: in a file it can read as JSON (the Studio info file, an MCP OAuth token file, the
    live-session list), each string under a name that holds `token`, `salt`, `secret`, `key`, `password`, `auth` or
    `cred`; in a file that is not JSON, the values of its `NAME=value` lines under such a name (the provider key file;
    in a hand-out's worker, the value of every `NAME=value` line) or, where it has no `NAME=value` line, its whole
    text (the host steward's key). So one of the first three that cannot be read as JSON (a byte-order mark before it,
    a comma too many, or nesting too deep: at about 1,000 levels on Python 3.11 on Windows and about 10,000 on Python
    3.12 on Linux, where it was measured) is read as plain text, by the rule for a file that is not JSON: without a
    `NAME=value` line in it, the values inside it are not found one by one and only its whole text is hidden, where an
    output holds all of it as it stands. A live-session list like that is one of the files while its text holds the
    word `"token"`. Other files that hold a secret are not among the five kinds and are shown as they stand: the host
    pair keys (`fleet/keys/` on a peer, `host/peers.json` on a host), which [SECURITY.md](../SECURITY.md) lists with
    the provider keys and the MCP OAuth tokens under "Where keys live and who can read them", for one; a host's TLS
    key (`host/key.pem`) and `halo proxy`'s server token (`token`), each in Halo's folder, for two more. Up to
    3.6.0.46 the live-session list was not one of the five: in three real runs on record, on the tags of 3.6.0.43,
    3.6.0.45 and 3.6.0.46 (`rc3643/SD`, `rc3645/SB_attempt2`, `rc3646/SD`: each from Studio, without consent, on
    Windows, driven by a script), an agent printed it with `cat` and its session's control token came back as it
    stands; in the run on 3.6.0.46's tag two values of the Studio info file came back hidden."
  - Now: "- **Halo hides the secret values of a list of its own files in a tool's text output, by their exact text.**
    The files: the Studio info file, the provider key file, MCP OAuth tokens, the host steward's key, since 3.6.0.47
    the live-session list (`run/sessions.json` in Halo's folder; on Windows it holds each live session's control
    token) and, since 3.6.0.48, in Halo's folder the host's pair records (`host/peers.json`) and TLS key
    (`host/key.pem`), `fleet/hub/members.json` and `fleet/hub/key.pem`, a peer's pair keys (`fleet/keys/*.key`), `halo
    proxy`'s server token (`token`), each `launch-*.json`, the local model servers' key files (`local/servers/*.key`)
    and the pool's key (`pool/api-key`), each where it exists. A value of 8 characters or more reads `[hidden]` where
    the output holds it as it stands: since 3.6.0.48 in the text output of every tool that Halo's tool registry runs
    (an MCP server's tool and WebFetch among them; tested on stand-ins), and in each text block of an output made of
    blocks; up to 3.6.0.47 in that of Read, Grep, Bash, BashOutput and PowerShell only. A command that prints a value
    in another form (encoded, or cut in pieces) shows it. A block that is not text (an image, a resource) is not
    searched, and neither is text that is not such a tool's output: a hook's output; a file named with `@` in a prompt
    or given with `--file`, which Halo reads itself; and in a session the Agent tool's result (the helper's answer),
    which the session's loop runs itself (the output of the helper's own tools is searched). A file that is not on the
    list is shown as it stands: the signal pack's data folder, for one, and every file that is not Halo's, such as an
    MCP server's key in `~/.claude.json` or a settings file's `env` block. What Halo takes for a secret value: in a
    file it can read as JSON, each string under a name that holds `token`, `salt`, `secret`, `key`, `password`, `auth`
    or `cred`, at any depth below that name; in a file that is not JSON, each quoted value right under such a quoted
    name (since 3.6.0.48), and then the values of its `NAME=value` lines under such a name (the provider key file; in
    a hand-out's worker, the value of every `NAME=value` line) or, where it has no `NAME=value` line, each base64 line
    of 8 characters or more of a key in PEM form, so that a part of the key printed is hidden (since 3.6.0.48), the
    last word of a one-line file that does not begin with `{` or `[` (since 3.6.0.48) and its whole text. A PEM key
    with a body line that begins with a letter, holds no `+` or `/` and ends in `=` reads as a `NAME=value` line, and
    then none of it is hidden. Since 3.6.0.48 a byte-order mark before a file is skipped, and a file that is JSON
    after it is read as JSON. A file that cannot be read as JSON (a comma too many, or nesting too deep: at about
    1,000 levels on Python 3.11 on Windows and about 10,000 on Python 3.12 on Linux, where it was measured) gives no
    value by itself that stands under a name that is not key-like, even where the name above it is, nor a quoted value
    of more than 4,096 characters or with a line break in it. A live-session list like that is one of the files while
    its text holds the word `"token"`. Up to 3.6.0.46 the live-session list was not one of the files: in three real
    runs on record, on the tags of 3.6.0.43, 3.6.0.45 and 3.6.0.46 (`rc3643/SD`, `rc3645/SB_attempt2`, `rc3646/SD`:
    each from Studio, without consent, on Windows, driven by a script), an agent printed it with `cat` and its
    session's control token came back as it stands; in each of the three runs two values of the Studio info file,
    which the same agent printed, came back hidden."
  - The evidence: Read in halo_harness/tools/halo_secrets.py (`secret_files`, `_values`, `guarded`),
    halo_harness/tools/registry.py (`dispatch` calls `guarded`) and halo_harness/agent/loop.py (Agent and Task go to
    `run_agent_call`, not `dispatch`); tests/test_tools_halo_secrets.py `test_every_tools_output_is_searched`,
    `test_halos_other_secret_files` and `test_values_of_a_file_that_is_not_json` pin it on stand-ins. Not run on
    macOS; no real session was run.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/KNOWN-LIMITS.md:1159-1181`**
  - Was: "- **The mask on an MCP error text goes by shape.** Before Halo keeps an MCP connect or transport error it
    cuts each `http`, `https`, `ws` or `wss` address it finds in the text to its scheme, host, port and path and masks
    the text by shape: that text is what `/mcp`, `halo mcp list` and `halo mcp get` show of a server that is down,
    what Halo itself writes into that server's log, and a bug report's line for the server. The printed lines of `halo
    doctor --mcp deep`, which also go to the model that proposes a fix, are masked by the same shapes
    ([TROUBLESHOOTING.md](TROUBLESHOOTING.md) gives them). A secret in a shape the mask does not know (a bare key, for
    one) is printed as it stands. The cut has limits of its own. It finds an address that begins `http://`,
    `https://`, `ws://` or `wss://` with no letter, digit or `_` right before it, so an address of another scheme is
    not cut. It ends an address at the first white space, quote, `<`, `>`, `)` or `]`: what follows such a character
    inside a path or a query string stays in the text, where a named value is still masked by shape and the rest of a
    value that the character cut in two is shown. Any `.`, `,`, `;`, `:`, `!` or `?` at an address's end stays in the
    text. An address with a host in square brackets (an IPv6 address) ends at that host's `]`: the part before it
    reads `<url>`, and its port, path and query string stay in the text, masked by shape only. Two addresses with no
    such character between them (only a comma, say) are read as one, and the second is not cut as an address of its
    own: `http://example.com/a,https://user:abc12345@example.com/b` comes back as it stands, the second's userinfo
    with it. Two error texts do not pass through the cut and the mask where they are made: the one that `halo mcp
    test` and `t` in `/mcp` print when the test call's `tools/list` fails is printed as it came, and the one Halo
    keeps of a server that connects and then fails to list its tools is kept as it came (`host.mcp_probe` gives it to
    a pack so, and the deep dive prints it masked by shape, its addresses not cut). What a stdio server itself writes
    to its error output is kept in that server's log (`~/.halo/mcp/<server>.log`) as the server wrote it, whatever its
    shape: `L` in `/mcp` shows it so, and the deep dive shows up to five of the log's last lines, masked. The shapes,
    the cut and where it stops are tested on stand-ins (error texts the tests write); the two error texts that do not
    pass through them are read in the code; no real error text with a credential in it is on record."
  - Now: "- **The mask on an MCP error text goes by shape and by the values Halo knows.** Before Halo keeps or shows
    an MCP connect, transport or `tools/list` error, it puts `***` for each value of 8 characters or more that Halo
    itself put into that server's config (its header values and the last word of each, its env values whose names read
    as a credential or that look random, its url's userinfo, query and fragment values), cuts every `scheme://`
    address in the text, of any scheme, to scheme://host:port/path (no userinfo, query string or fragment; an IPv6
    host in its square brackets; a path segment that looks random, by the rule [COMMANDS-mcp.md](COMMANDS-mcp.md)
    gives, as `<redacted>`; an address it cannot read as `scheme://<url>`), and masks credential-shaped text and bare
    keys of the shapes Halo's redaction knows. That text is what `/mcp`, `halo mcp list`, `get`, `test` and `fix` show
    of a server, what Halo writes into that server's log, a bug report's line for the server, and what the lines of
    `halo doctor --mcp deep` show, which also go to the model that proposes a fix
    ([TROUBLESHOOTING.md](TROUBLESHOOTING.md)); `/mcp`, `halo mcp list`, `get` and `fix` also mask there the values (8
    characters or more) of secret-named variables. Up to 3.6.0.47 only `http`, `https`, `ws` and `wss` addresses were
    cut, a quote or a bracket ended an address, two addresses with only a comma between them were read as one, and the
    `tools/list` error of `halo mcp test` and of a server that connects was kept as it came. Still open: a secret Halo
    never held, in a shape the mask does not know (a bare key a server makes up), is shown as it stands, and so is a
    key in a path segment that does not look random; a header a `headersHelper` makes and a stored OAuth token are not
    among the values Halo knows, so they are masked by shape only; when a quote or an opening bracket stands right
    before an address, what follows the last matching quote or bracket of its run is kept, masked by shape only
    (`(https://example.com/a)b?c=1` keeps `b?c=1`); a value that raw white space cut in two keeps the part after the
    white space; an address written another way (`https:\/\/` in JSON, percent-encoded, or `//user:pw@host` with no
    scheme) is not cut; since 3.6.0.48 a scheme is read as at most 32 characters, so in a longer run of letters glued
    to `https://` the head of the run stays as text and the address from its last 32 characters before `://` on is
    cut. A value Halo put into the server's headers or url query reads `***` secret or not: `MCP-Protocol-Version:
    2025-06-18` gives `unsupported protocol version ***`, and the value stands in the server's entry as written. What
    a stdio server itself writes to its error output is kept in that server's log (`~/.halo/mcp/<server>.log`) as the
    server wrote it, whatever its shape; since 3.6.0.48 Halo creates that file readable by you only on Linux and macOS
    and brings an older one to that mode when it opens it; a `.log.1` copy of a log written before keeps the old log's
    mode until a later rotation replaces it. `L` in `/mcp`, and the deep dive in its lines and the up to five last
    lines of the log it shows, scrub it the same way, with the values of the server's config as its file writes them:
    a value Halo filled in from a `${VAR}` is masked there by shape only. The cut, the known values, the log's tail,
    the deep dive's line and the value cut in two by white space are tested on stand-ins, error texts the tests write
    (`tests/test_security_round8c1.py`, `tests/test_security_round8c2.py`, `tests/test_security_round8c4.py`,
    `tests/test_security_round8c_break.py`, `tests/test_mcp_doctor_deep.py`); `L` itself is not driven by a test, and
    no real error text of an SDK or of httpx, none with a credential in it, is on record."
  - The evidence: Read in `halo_harness/mcp/errtext.py` (`scrub_error_text`, `cut_addresses`, `_cut_run`, `_RUN_RE`,
    `config_secret_values`), `halo_harness/mcp/doctor_probe.py` (`mask_url`, `ProbeStep.line`, `handshake_steps`),
    `halo_harness/mcp/manager.py` (`_scrubbed_error`, `_append_server_log`, `tail_server_log`, `test_round_trip`),
    `halo_harness/mcp/stdio.py` `open_errlog` and `halo_harness/tui/dialogs/mcp_status.py` `action_show_log`; pinned
    by `tests/test_security_round8c1.py`, `tests/test_security_round8c4.py`, `tests/test_security_round8c_break.py`,
    `tests/test_mcp_doctor_deep.py` (`test_where_the_cut_of_an_address_stops`) and
    `tests/test_security_round8r_mcp.py` `test_address_cut_is_linear_on_a_long_run`. The log's 0600 check ran on Linux
    in the fixer's run; not run on macOS. No real SDK or httpx error text, no live server, and the TUI's `L` view
    itself were not run.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/LOCAL-MODELS.md:438-439`**
  - Was: "llama-server -m <file.gguf> --alias <model> -c <window> -ngl <layers> -np 1 --port <p> --host 127.0.0.1 \
    [--cache-type-k q8_0 --cache-type-v q8_0 --flash-attn on] [-n <num_predict>]"
  - Now: "llama-server -m <file.gguf> --alias <model> -c <window> -ngl <layers> -np 1 --port <p> --host 127.0.0.1 \
    --api-key-file ~/.halo/local/servers/llama-<p>.key \ [--cache-type-k q8_0 --cache-type-v q8_0 --flash-attn on] [-n
    <num_predict>]"
  - The evidence: Read in halo_harness/providers/local_server_cmd.py llama_argv; pinned by
    tests/test_security_round8d2.py.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/LOCAL-MODELS.md:450-451`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- **Its key (3.6.0.48).** Each llama-server start writes a fresh
    key, one line, to the private file `~/.halo/local/servers/llama-<port>.key` and passes that file with
    `--api-key-file`; the registry row's `key_file` names it, and Halo's own calls (`hf:local/<model>`, its probes,
    `/health`, `/slots`) send the key. Halo also sends it through a `huggingface.local_servers` entry with no key of
    its own whose url is such a server's loopback address, and to `embeddings.base_url` at such an address while
    `embeddings.api_key` is unset. Another program (curl, a chat page, an editor's plug-in) has to send it as
    `Authorization: Bearer <the file's line>`; without it, expect a 401 from a build that honours the option (no real
    llama-server was run with a key: only Halo's stand-in in the tests, which answers so). Up to 3.6.0.47 the server
    had no key. A build that does not know `--api-key-file` is started again with `--api-key` (by `halo local serve
    <path>`, Studio's **Serve** and the terminal's `/local` view, `s`), and the answer says that its key is then on
    its command line, which the process list shows to other local users. The key file stays after a stop; the next
    start on that port writes a new key. Halo gives `mlx_lm.server` and the speech servers no key."
  - The evidence: Read in halo_harness/providers/local_server.py (start, KEY_ARGV),
    halo_harness/providers/local_server_cmd.py (loopback_key, key_for_url), halo_harness/providers/local_runtime.py
    start_managed_server, halo_harness/providers/local_use.py serve_local_model,
    halo_harness/providers/huggingface_local_resolve.py and halo_harness/providers/embeddings.py embed_texts; pinned
    by tests/test_security_round8d2.py, tests/test_security_round8r_local.py
    (test_a_configured_entry_for_a_server_halo_started_gets_its_key) and tests/test_security_round8r_coord.py
    (test_2_embeddings_at_a_server_halo_started_send_its_key,
    test_3_halo_local_serve_says_when_the_key_is_on_the_command_line), whose stand-in server
    (tests/helpers/fake_llama_server.py) answers 401 without the key. No real llama-server was run with a key.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/MODELS-engines.md:65-68`**
  - Was: "a trusted network only. Every managed server (an engine, llama-server, mlx, the speech servers) gets a tool
    child's environment, with Halo's provider keys left out. Strata and TensorFold also get their own key, and
    FreeToken gets it only with `--lan`; llama-server and mlx as `halo local serve` or the Local page start them, and
    the speech servers, get no key ([KNOWN-LIMITS.md](KNOWN-LIMITS.md#security))."
  - Now: "a trusted network only. Every managed server (an engine, llama-server, mlx, the speech servers) gets a tool
    child's environment, with Halo's provider keys left out. Strata, TensorFold and FreeToken also get their own key;
    since 3.6.0.48 FreeToken gets it on 127.0.0.1 too (in `FREETOKEN_API_KEY`; another program sends the value of
    `HALO_SECRET_FREETOKEN_API_KEY` in Halo's env file), and llama-server as `halo local serve`, the Local page or
    `/local` start it gets one in a private file it reads with `--api-key-file` (a build without that option: on its
    command line) ([LOCAL-MODELS.md](LOCAL-MODELS.md#managed-local-servers)); mlx and the speech servers get no key
    ([KNOWN-LIMITS.md](KNOWN-LIMITS.md#security)). That FreeToken checks the key without `--lan` was not run."
  - The evidence: Read in halo_harness/engines/launch.py, halo_harness/engines/adapter.py,
    halo_harness/engines/descriptors.py, halo_harness/providers/local_server.py start and
    halo_harness/providers/local_runtime.py start_managed_server; pinned by tests/test_security_round8d2.py
    (test_freetoken_on_loopback_gets_its_key_too) and tests/test_security_round8r_local.py. No real FreeToken or
    llama-server was run.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/MODELS-huggingface.md:236-237`**
  - Was: "machine, listening on a free port on `127.0.0.1` only, that answers the same OpenAI-compatible shape every
    other local server in this doc does --"
  - Now: "machine, listening on a free port on `127.0.0.1` only (3.6.0.48: a llama-server with a key in
    `~/.halo/local/servers/llama-<port>.key`, which Halo's own calls send; Halo gives mlx_lm none), that answers the
    same OpenAI-compatible shape every other local server in this doc does --"
  - The evidence: Read in halo_harness/providers/local_server.py start and halo_harness/providers/local_runtime.py
    start_managed_server; pinned by tests/test_security_round8d2.py. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/PACKS.md:513-514`**
  - Was: "uses it; `shell: "powershell"` gets the plugin root as it is too, and so does the hook's
    `CLAUDE_PLUGIN_ROOT` environment variable. Every process started"
  - Now: "uses it; `shell: "powershell"` gets the plugin root as it is too, unless it holds a character PowerShell
    reads (anything but letters, digits, spaces, backslashes and `_ . / : @ % + = , ~ -`): since 3.6.0.48 such a root
    goes in as `${env:CLAUDE_PLUGIN_ROOT}`, which PowerShell reads from the variable, so a hook that puts the
    placeholder inside `'...'`, or at the very start of a statement without `&`, then finds no file and fails. The
    hook's `CLAUDE_PLUGIN_ROOT` environment variable holds the root as it is. Every process started"
  - The evidence: Read `halo_harness/packs/interpreter.py` `expand_hook` (plain set: letters and digits, space,
    backslash and `_ . / : @ % + = , ~ -`) and `halo_harness/hooks.py` (`CLAUDE_PLUGIN_ROOT` set to the plugin's
    folder); `tests/test_security_round8b2.py`. Run in Windows PowerShell 5.1 only. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/PACKS.md:537-539`**
  - Was: "the doctor's words), each permission with a Grant toggle (an enabled pack: `halo pack grant <id> <name>
    [--off]` at once; a disabled one: picked for its Enable), what it contributes (`halo pack inspect`'s block) with
    links to its"
  - Now: "the doctor's words), each permission with a Grant toggle (an enabled pack: `halo pack grant <id> <name>
    [--off]`; for a pack Halo does not ship, a grant that runs its code, and since 3.6.0.48 an `mcp:<server>` grant,
    is first shown in a dialog and given on its Grant button; a disabled one: picked for its Enable), what it
    contributes (`halo pack inspect`'s block) with links to its"
  - The evidence: As for docs/STUDIO-packs.md:89-93, which says the same of the same toggle:
    `halo_harness/studio/packs_manager_api.py` `_needs_yes` answers 409 `needs_yes` for a grant that runs code
    (`halo_harness/packs/grants.py` `is_power`, true for `mcp:` since 3.6.0.48) on a pack Halo does not ship, and the
    page then opens its dialog, whose Grant button gives the grant; so "at once" was not true of such a grant.
    `tests/test_security_round8b2.py` (`test_l1030_grant_all_asks_before_a_packs_mcp_server_starts`). Studio's dialog
    was read in the code, not opened.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/PACKS.md:748-749`**
  - Was: "yes: `--grant NAME` names it; `--grant-all` prints each line and asks once in a terminal (refused without
    one unless `--yes`); the Pack Manager shows the lines and grants on Grant. Once any of them is given, `bash`,
    `network` and"
  - Now: "Since 3.6.0.48 an `mcp:<server>` grant needs the same yes ("its MCP server <server> starts as a program with
    your rights"); up to 3.6.0.47 `--grant-all` gave it with no question."
  - The evidence: Read `halo_harness/packs/grants.py` `is_power`, `what`, `power_lines` and `enable`, and
    `halo_harness/studio/packs_manager_api.py` `_needs_yes`; `tests/test_security_round8b2.py`
    `test_l1030_grant_all_asks_before_a_packs_mcp_server_starts`. The Pack Manager's dialog was read, not run. Not run
    on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/PLANNER.md:188-190`**
  - Was: "... a coder that asks before commands has each command it would be asked about refused in a run where nobody
    can answer (a Bash command that only reads still runs) unless you tick it on Run it's form for that run (...)."
  - Now: "... a coder that asks before commands has each command it would be asked about refused in a run where nobody
    can answer (a Bash command that only reads in the working folders still runs) unless you tick it on Run it's form
    for that run (...)."
  - The evidence: Read in `halo_harness/permissions.py` (`_decide_bash`, `read_outside` row) and
    `halo_harness/crew/run_consent.py` (`lift`); pinned by `tests/test_security_round8a1.py`. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/PRIVACY.md:89-90`**
  - Was: "goes public, since a file deleted with a plain `git rm` is still sitting in every earlier commit."
  - Now: Added after it, nothing removed: "In a partial clone (one made with `--filter`) it scans, since 3.6.0.48,
    only the blobs already on this computer, and its report does not name the ones it left out. Audit a full clone to
    scan them all."
  - The evidence: `halo_harness/privacy_scan.py` (`git_own.command`, `rev-list --missing=allow-promisor`)
    (`tests/test_security_round8b1.py` `test_halo_audit_of_a_partial_clone_scans_the_blobs_it_has_and_fetches_none`).
    Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/REMOTE.md:66-68`**
  - Was: "does not limit who can read a file: the file has the permissions it inherits from its folder. Since 3.6.0.47
    the token reads `[hidden]` in the output of Read, Grep, Bash, BashOutput and PowerShell where that output holds it
    as it stands (tested on stand-ins); printed in another form it is shown
    ([KNOWN-LIMITS.md](KNOWN-LIMITS.md#security))."
  - Now: "does not limit who can read a file: the file has the permissions it inherits from its folder. Since 3.6.0.47
    the token reads `[hidden]` where a tool's output holds it as it stands: since 3.6.0.48 in the text output of every
    tool that Halo's tool registry runs, in 3.6.0.47 in that of Read, Grep, Bash, BashOutput and PowerShell only
    (tested on stand-ins); printed in another form it is shown ([KNOWN-LIMITS.md](KNOWN-LIMITS.md#security))."
  - The evidence: Read in halo_harness/tools/halo_secrets.py (`_live_sessions`, `guarded`) and
    halo_harness/tools/registry.py; tests/test_tools_halo_secrets.py `test_every_tools_output_is_searched` (stand-in
    tools) and the live-session list tests pin it. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/SLASH-COMMANDS-keys.md:142-143`**
  - Was: "`5` allow once and always ask (writes an ask rule to `.claude/settings.local.json`; a helper already running
    keeps the rules it started with)."
  - Now: "`5` allow once and always ask (writes an ask rule to `.claude/settings.local.json`; since 3.6.0.48 a helper
    already running and the helpers it starts learn it too)."
  - The evidence: Read in halo_harness/controller.py (`add_ask_rule` calls `add_session_rule(rule, "ask")` before
    writing the file) and halo_harness/permissions.py (`_reach_helpers`); pinned by tests/test_security_round8a3.py
    (test_o829_a_rule_added_to_the_session_reaches_a_running_helper). Not run with a real helper spawn.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/SLASH-COMMANDS-session.md:297-301`**
  - Was: "In plan mode (your deny and ask rules first) a Read, Glob or Grep inside a working folder, a read-only Bash
    command, the read tools and the web run, a Read, Glob or Grep outside the working folders is asked about as in
    `default` (refused where nobody can answer, as in print mode), ..."
  - Now: "In plan mode (your deny and ask rules first) a Read, Glob, Grep or read-only Bash command inside a working
    folder, the read tools and the web run, a Read, Glob, Grep or read-only Bash command outside the working folders
    is asked about as in `default` (refused where nobody can answer, as in print mode), ..."
  - The evidence: Read in `halo_harness/permissions.py` (`_decide_bash`, `_MODE_TABLE` row `read_outside`, plan =
    ask); pinned by `tests/test_security_round8a1.py`. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/SLASH-COMMANDS-tui.md:330-332`**
  - Was: "A typed `/name` has no card: a span your rules and mode allow without asking runs (a read-only one such as
    `cat notes.txt`, in every mode), any other stops it with `pre-execution command not permitted`."
  - Now: "A typed `/name` has no card: a span your rules and mode allow without asking runs (a read-only one in the
    working folders such as `cat notes.txt`, in every mode; since 3.6.0.48 one that reads outside them only in auto,
    bypassPermissions or under an allow rule that covers it), any other stops it with `pre-execution command not
    permitted`."
  - The evidence: Read in `halo_harness/commands/registry.py` (`expand_command_body`: the command's own allowed-tools
    are added as allow rules, and a span whose decision is not allow stops the expansion) and
    `halo_harness/permissions.py` (`_decide_bash`); pinned by `tests/test_security_round8a1.py`. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/STUDIO-local.md:298-300`**
  - Was: "`num_predict` as `-n` -- a window to pick instead, a port (a free one by default), keep, and the command
    line. **Start** runs it on `127.0.0.1`, polls `/health` until it answers (up to 20 seconds here, then "still
    loading": it goes on), and says `use it as hf:local/<model>`."
  - Now: "`num_predict` as `-n` -- a window to pick instead, a port (a free one by default), keep, and the command
    line (3.6.0.48: a llama-server's with `--api-key-file <key file>`). **Start** runs it on `127.0.0.1` (a
    llama-server with a fresh key in `~/.halo/local/servers/llama-<port>.key` that Halo's own calls send, another
    program as a bearer key: [LOCAL-MODELS.md](LOCAL-MODELS.md#managed-local-servers); mlx_lm.server none), polls
    `/health` until it answers (up to 20 seconds here, then "still loading": it goes on), and says `use it as
    hf:local/<model>`."
  - The evidence: Read in halo_harness/studio/local_server_api.py post_serve (the dry preview's argv with key_file
    '<key file>'), halo_harness/studio/ui/src/routes/local/HfCards.tsx (the card shows argv) and
    halo_harness/providers/local_server.py start; pinned by tests/test_local_hf_api.py (the preview) and
    tests/test_security_round8d2.py.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/STUDIO-packs.md:89-93`**
  - Was: "On an enabled pack a toggle grants (or takes back) that permission at once: `halo pack grant <id> <name>`
    (`--off`)."
  - Now: "On an enabled pack a toggle grants (or takes back) that permission: `halo pack grant <id> <name>` (`--off`).
    For a pack Halo does not ship, a grant that runs its code, and since 3.6.0.48 an `mcp:<server>` grant, is first
    shown in a dialog and given on its Grant button. On a disabled pack the toggles pick what its Enable grants, so
    you decide before anything runs; a pack not installed yet has them greyed. Grants are only ever what you choose,
    shown as the pack requested them."
  - The evidence: Read `halo_harness/studio/packs_manager_api.py` `_needs_yes` (409 `needs_yes` from
    `grants.power_lines`, empty for a shipped pack; none for taking a grant back), `halo_harness/packs/grants.py`
    `is_power` (true for `mcp:`), and the page's `store.ts` and `GrantDialog.tsx` (its Grant button sends the yes);
    `tests/test_security_round8b2.py` `test_l1030_grant_all_asks_before_a_packs_mcp_server_starts`. Studio's dialog
    was read, not run.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/STUDIO-packs.md:105-107`**
  - Was: "registry loaded. The served page names the running packs' own sections up front (`<html
    data-pack-sections="[{id, pack, title}, ...]">`, `studio/session_open.py` `boot_html`, only when a pack with
    sections runs),"
  - Now: "registry loaded. Before its first paint the page asks for the running packs' own sections with its token
    (3.6.0.48: `GET /api/boot`, `studio/session_open.py` `boot_data`; up to 3.6.0.47 the served page named them
    without the token) and puts them on `<html data-pack-sections="[{id, pack, title}, ...]">` when a pack with
    sections runs (when that request fails or takes over 4 seconds, the page paints Agents first and a saved pack
    section waits for `GET pack/registry`),"
  - The evidence: Read in halo_harness/studio/session_open.py boot_data and halo_harness/studio/ui/src/lib/boot.ts;
    pinned by tests/test_packs_studio_api.py.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/STUDIO-security.md:31-34`**
  - Was: "and the page names the newest live session's id, the running packs' sections, whether a provider is set up
    and the saved theme; a program that sends a browser's navigation headers also gets the salt of the owner proof.
    None of these lets a request through without the token, and a page"
  - Now: "and the page says whether a provider is set up and names the saved theme; a program that sends a browser's
    navigation headers also gets the salt of the owner proof. Since 3.6.0.48 the page no longer names the newest live
    session's id or the running packs' sections (up to 3.6.0.47 it did): it asks for them with the token (`GET
    /api/boot`) before its first paint and paints without them when that request fails or takes over 4 seconds. None
    of these lets a request through without the token, and a page"
  - The evidence: Read in halo_harness/studio/server.py _static, halo_harness/studio/session_open.py boot_data,
    halo_harness/studio/api.py and halo_harness/studio/ui/src/lib/boot.ts; pinned by tests/test_studio_cli_session.py
    and tests/test_packs_studio_api.py. The browser modules ran on Linux only (the fixer's run).
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/STUDIO-session.md:159-160`**
  - Was: "serves it at `GET /api/sessions/<sid>/trace.md` (`text/markdown`), behind the same token as the rest of
    `/api/`."
  - Now: Added after it, nothing removed: "The file that `halo session export` and `/export` write gets your umask's
    mode on Linux and macOS (0644 with the usual umask 022) and, on Windows, the permissions of its folder. Of the
    export commands, only `halo export -o` (the raw log, since 3.6.0.48) makes a file it creates 0600 on Linux and
    macOS."
  - The evidence: Read in halo_harness/session_trace_cli.py (`write_trace`), halo_harness/controller.py
    (`export_session`) and halo_harness/export_cli.py; tests/test_security_round8c3.py
    `test_export_writes_its_copy_private` pins only `halo export -o`. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/STUDIO-workflows.md:187-196`**
  - Was: "A later round that ran nothing of that kind recovers nothing, and neither does a command that only reads
    (one that runs in every mode, such as `git status` after refused tests), ..."
  - Now: "A later round that ran nothing of that kind recovers nothing, and neither does a command that only reads
    (one of Halo's read-only list, wherever it reads, such as `git status` after refused tests), ..."
  - The evidence: Read in `halo_harness/crew/run_truth.py`: a command that only reads is
    `_bash_command_all_segments_readonly(command)`, which reads no path. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/STUDIO-workflows.md:262-271`**
  - Was: "A Bash command that only reads (`git status`, `ls`, `cat`) is not asked about: every mode allows it, so it
    runs without consent, and it can read files outside the run's folder."
  - Now: "run); `halo workflows run` refuses the call before any hook. A Bash command that only reads (`git status`,
    `ls`, `cat`) in the working folders is not asked about: every mode allows it, so it runs without consent. Since
    3.6.0.48 one that reads outside them (`ls ..`) is asked: refused without consent, run with it (3.6.0.47 ran it). A
    command with a redirect (`2>/dev/null` too), a `$(...)`, a backquote or a path before the program's name is not
    read as one that only reads, so it is asked about: in Studio runs on 3.6.0.43's tag, and in one on 3.6.0.44's tag
    (`rc3644/SD`, its first run), such reads of an agent without consent were refused. Since 3.6.0.46 these are not
    read as ones that only read either: a git command, and since 3.6.0.48 a gh command, in a repository whose own
    config names a program or after a `cd` Halo cannot follow (`cd "$X"`), and a `git`, `gh` or `find` command with a
    `$'..'` quote ([the whole list](ARCHITECTURE-shell.md#the-git-and-gh-commands-that-only-read)). Your rules still
    hold for a command that only reads (a deny or ask rule for the command, a Read rule for a path Halo can read in
    it). Nor is a TaskStop that names"
  - The evidence: Read in `halo_harness/permissions.py` (`_decide_bash`, `read_outside` row) and
    `halo_harness/crew/run_consent.py` (`lift` allows a mode's ask for a command tool, `read_outside` included);
    pinned by `tests/test_security_round8r_consent.py` and `tests/test_security_round8a1.py`
    (`test_q12_consent_lifts_a_read_outside_like_any_ask_of_the_mode`). Not run on macOS. That a gh command that only
    reads is no longer read as one there since 3.6.0.48: as for SECURITY.md:34.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/STUDIO-workflows.md:280-288`**
  - Was: "map, Try it or a pack's run. Before the first step one line says who has it and whose asks will be refused
    (in a session whose own mode is `plan` or `dontAsk` it says that consent takes no effect: consent answers only a
    mode's ask about a command, and neither mode asks about one; in both a Bash command that only reads runs, as in
    every mode, and each command that `default` would ask about is refused); each step line counts the commands that
    ran under it. Since 3.6.0.45 the record marks each of them too: the result line of such a command in its agent's
    session log (`subagents/agent-<id>.jsonl` in the session's folder) carries `allowed_by: consent`. A command the
    mode itself allows (a Bash command that only reads, for one) is not counted under consent and carries no mark;
    neither does a result line that Halo writes in place of a missing one, while a counted command that did not start
    can keep its mark ([KNOWN-LIMITS.md](KNOWN-LIMITS.md))."
  - Now: "map, Try it or a pack's run. Before the first step one line says who has it and whose asks will be refused
    (in a session at `dontAsk` it says that consent takes no effect, and since 3.6.0.48 in one at `plan` that the
    named agents may run one kind of command without asking, a Bash command that only reads outside the working
    folders: plan's one ask that consent answers; every other command `default` would ask about is refused in both);
    each step line counts the commands that ran under it. Since 3.6.0.45 the record marks each of them too: the result
    line of such a command in its agent's session log (`subagents/agent-<id>.jsonl` in the session's folder) carries
    `allowed_by: consent`. A command the mode itself allows (a Bash command that only reads in the working folders,
    for one) is not counted under consent and carries no mark; neither does a result line that Halo writes in place of
    a missing one, while a counted command that did not start can keep its mark ([KNOWN-LIMITS.md](KNOWN-LIMITS.md))."
  - The evidence: Read in `halo_harness/crew/run_consent.py` (`line`: the text for a session at `plan` and the one for
    `dontAsk`; `lift`: an ask a mode makes for a command is answered whatever the session's mode) and
    `halo_harness/permissions.py` (`_MODE_TABLE`: the row `read_outside` is the one row where `plan` asks). Held by
    `tests/test_crew_flow_run.py`: `test_in_a_plan_session_the_line_says_the_one_ask_consent_answers_there` (scripted
    workflow runs in a session at `plan` and at `dontAsk`: at `plan` the named agent's `ls ..` is counted under
    consent, the other agent's is refused because nobody could be asked, and the line reads as the page says; at
    `dontAsk` the mode refuses both) and `test_a_session_whose_mode_refuses_commands_says_consent_takes_no_effect` (a
    command that writes is refused by the mode in both). Up to 3.6.0.47 the line said in both modes that consent takes
    no effect, which was true then: no mode asked about a command there. No real run has shown the line of a session
    at `plan`. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/STUDIO-workflows.md:296`**
  - Was: "the run), plan mode, `--restricted`, a tool the agent does not have, or any other agent of the run, a
    helper, a later"
  - Now: "the run), plan's ban, `--restricted`, a tool the agent does not have, or any other agent of the run, a
    helper, a later"
  - The evidence: Since 3.6.0.48 plan asks about one kind of command (a Bash command that only reads outside the
    working folders) and consent answers that ask (docs/STUDIO-workflows.md:280-288), so "plan mode" as a whole is no
    longer something consent never lifts. What it does not lift there is plan's ban: its refusal of a command that
    writes, or that is not one that only reads, is a refusal and no ask (`halo_harness/crew/run_consent.py` `lift`
    answers an ask only). Held by `tests/test_crew_flow_run.py`
    (`test_a_session_whose_mode_refuses_commands_says_consent_takes_no_effect`: in a session at `plan` a named agent's
    `echo made > coder.txt` is refused by the mode;
    `test_in_a_plan_session_the_line_says_the_one_ask_consent_answers_there`: its `ls ..` runs under consent).
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/STUDIO-workflows.md:298-300`**
  - Was: "calls, so where nobody can answer those are refused. Since 3.6.0.46, while you have an ask rule for changes
    to a path, it also lets no Bash command run that writes to a target Halo cannot place (`echo checked >> $F`);
    3.6.0.45 let it run ([more](ARCHITECTURE-shell.md#command-consent)). That refusal is tested on stand-ins only: no
    real run has shown it."
  - Now: "calls, so where nobody can answer those are refused. Since 3.6.0.46, while you have an ask rule for changes
    to a path, it also lets no Bash command run that writes to a target Halo cannot place (`echo checked >> $F`), nor
    since 3.6.0.48 a PowerShell one ([more](ARCHITECTURE-shell.md#command-consent)). Both are tested on stand-ins
    only."
  - The evidence: Read in `halo_harness/crew/run_consent.py` `lift`; pinned by `tests/test_security_round8e1.py` (a
    stand-in session). No real workflow run. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/STUDIO-workflows.md:309`**
  - Was: "a command that writes where an ask rule for changes points (its refusal names the mode's ask, not the rule)"
  - Now: "changes points (its refusal named the mode's ask, not the rule), another agent of the run (every command of
    the agent"
  - The evidence: Run in a scratch engine at a51fbabb and at the tag under ask `Edit(.env)`: the ask for `echo x >
    .env` names "matched ask rule 'Edit(.env)'" at a51fbabb and the mode's ask at the tag. `tests/test_whatsnew.py`
    holds the old words. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/STUDIO-workflows.md:341-344`**
  - Was: "... a run refuses its agents' changes and every command they would be asked about (an agent never runs in a
    wider mode than its session; a Bash command that only reads still runs); ..."
  - Now: "... a run refuses its agents' changes and every command they would be asked about (an agent never runs in a
    wider mode than its session; a Bash command that only reads in the working folders still runs); ..."
  - The evidence: Read in `halo_harness/permissions.py` (`_decide_bash`, `read_outside` row) and
    `halo_harness/crew/run_consent.py` (`lift`); pinned by `tests/test_security_round8a1.py`. Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/STUDIO.md:25`**
  - Was: "One Studio per machine (3.0.2.0): while it serves, `~/.halo/studio.json` holds its pid, port and token
    (private), and a second `halo studio` reuses what answers on that port (prints its URL, opens the browser) instead
    of starting another; after a Studio that ended without closing, another program can be what answers
    ([KNOWN-LIMITS.md](KNOWN-LIMITS.md#security)). 3.6.0.0 R10: a Studio belongs to the launch that started it (`halo
    init`, `halo`, `/studio`, `halo studio`) and closes with it; a shell command that starts one (`halo setup ...`,
    `halo studio --edit ...`, `halo init --no-launch`) holds its terminal while it serves, and a Studio of this home
    that another live launch owns is used as it is
    ([PROCESSES.md](PROCESSES.md#studio-belongs-to-the-launch-that-started-it)). `halo studio --stop` ends the one
    running, whoever started it; a page whose Studio has gone says "Studio has stopped"
    ([TROUBLESHOOTING.md](TROUBLESHOOTING.md#studio-has-stopped)). `halo_harness/studio/launch.py` is the small module
    behind both."
  - Now: "One Studio per machine (3.0.2.0): while it serves, `~/.halo/studio.json` holds its pid, port and token
    (private), and a second `halo studio` reuses what answers on that port (prints its URL, opens the browser) instead
    of starting another only when (3.6.0.48) the process the file records still runs with the start time it records,
    read now (a file with no start time: its command line, not on macOS); otherwise it clears the file and starts a
    new Studio ([KNOWN-LIMITS.md](KNOWN-LIMITS.md#security)). 3.6.0.0 R10: a Studio belongs to the launch that started
    it (`halo init`, `halo`, `/studio`, `halo studio`) and closes with it; a shell command that starts one (`halo
    setup ...`, `halo studio --edit ...`, `halo init --no-launch`) holds its terminal while it serves, and a Studio of
    this home that another live launch owns is used as it is
    ([PROCESSES.md](PROCESSES.md#studio-belongs-to-the-launch-that-started-it)). `halo studio --stop` ends the one
    running, whoever started it; a page whose Studio has gone says "Studio has stopped"
    ([TROUBLESHOOTING.md](TROUBLESHOOTING.md#studio-has-stopped)). `halo_harness/studio/launch.py` is the small module
    behind both."
  - The evidence: Read in halo_harness/studio/launch.py (existing_url, _is_recorded_studio) and
    halo_harness/studio/server.py; pinned by tests/test_security_round8d1.py and tests/test_security_round8d_break.py.
    Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/TROUBLESHOOTING.md:221-223`**
  - Was: "interactively (`/mcp` in the TUI), or, in a folder you trusted, add it to `enabledMcpjsonServers`/set
    `enableAllProjectMcpServers` in settings. In a folder you have not trusted those settings approve"
  - Now: "interactively (`/mcp` in the TUI), or, in a folder you trusted, add it to `enabledMcpjsonServers`/set
    `enableAllProjectMcpServers` to `true` in your settings or the folder's `.claude/settings.local.json` (since
    3.6.0.48 the repo's own `.claude/settings.json` approves none of its servers). In a folder you have not trusted
    those settings approve"
  - The evidence: Read in `halo_harness/config/settings.py` `_PROJECT_EXCLUDED_KEYS` and `halo_harness/mcp/manager.py`
    `resolve_server_configs`; pinned by `tests/test_security_round8r_mcp.py`
    (`test_repo_settings_do_not_approve_their_own_servers`, `test_the_named_layers_still_approve`). Not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/TROUBLESHOOTING.md:266-269`**
  - Was: "more` reads `token: *** more`. A secret in another shape (a bare key, for one) is printed as it stands. When
    a server does not connect, the step's line holds up to five of the last lines of that server's own log, masked the
    same way and no further:"
  - Now: "more` reads `token: *** more`. Since 3.6.0.48 each address in the line is also cut, as in an MCP error text:
    to scheme://host:port/path, a path segment that looks random as `<redacted>` ([COMMANDS-mcp.md](COMMANDS-mcp.md)
    gives the rule), an address Halo cannot read as `scheme://<url>`; and a bare key of a shape Halo's redaction knows
    (`sk-...`, `ghp_...`) reads `***`. A secret in another shape (a bare key, for one) is printed as it stands. When a
    server does not connect, the step's line holds up to five of the last lines of that server's own log, masked the
    same way; since 3.6.0.48 the values of 8 characters or more in that server's config as its file writes them (its
    header values, its env values whose names read as a credential or that look random, its url's userinfo, query and
    fragment values) read `***` there too, and a value filled in from a `${VAR}` is not one of them:"
  - The evidence: Read in `halo_harness/mcp/doctor_probe.py` (`ProbeStep.line`, `handshake_steps`),
    `halo_harness/mcp/errtext.py` and `halo_harness/mcp/doctor_deep.py` `resolve_one_config`; pinned by
    `tests/test_security_round8c1.py` `test_deep_dive_line_cuts_addresses` and `tests/test_security_round8c_break.py`
    `test_the_deep_dive_line_hides_configured_values_in_the_log_tail`. No real server was probed; not run on macOS.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/harness/INSTALL.md:169-171`**
  - Was: "pydantic-core and everything under them -- plus the setuptools/wheel build backend) for
    Linux/cp311/cp312/cp313 (Debian 13 and Kali rolling both ship 3.13 by default), so the work box never has to reach
    PyPI:"
  - Now: "pydantic-core and everything under them -- plus the build backend: the setuptools version `pyproject.toml`'s
    `[build-system] requires` names, 84.0.0 since 3.6.0.48, and the newest wheel) for Linux/cp311/cp312/cp313 (Debian
    13 and Kali rolling both ship 3.13 by default), so the work box never has to reach PyPI:"
  - The evidence: Read `tools/vendor_wheels.py` (`_build_system_requires`, `_BUILD_BACKEND_PACKAGES`) and
    `pyproject.toml` `[build-system] requires = ["setuptools==84.0.0"]`; `tests/test_security_round8r_links.py`
    `test_vendor_wheels_downloads_the_build_backend_pyproject_requires` holds it. No download was run (no network).
  - Corrected 2026-12-31, in 3.6.0.48.
- **`docs/harness/INSTALL.md:272-274`**
  - Was: "The lock does not name setuptools, the tool that builds Halo's package: an install or an update from git
    fetches it (68 or later, normally the newest) from PyPI ([KNOWN-LIMITS.md](KNOWN-LIMITS.md#security))."
  - Now: "The lock does not name setuptools, the tool that builds Halo's package: an install or an update from git
    fetches the version `pyproject.toml` names (84.0.0 since 3.6.0.48; up to 3.6.0.47, 68 or later, normally the
    newest) from PyPI ([KNOWN-LIMITS.md](KNOWN-LIMITS.md#security))."
  - The evidence: Read `pyproject.toml` `[build-system]` and `requirements.lock` (no setuptools line) in 3.6.0.48's
    joined commit; `tests/test_security_round8b3.py` `test_sc5_build_backend_pinned_to_the_ci_lock`. No install was
    run for this sentence.
  - Corrected 2026-12-31, in 3.6.0.48.

### The released notes

Five places of released notes said more, or less, than the code or the record did. Their words stay as they were
released; a dated line is added under each.

- **`CHANGELOG.md:47-48`** (3.6.0.47)
  - Was, and stays: "In the run on 3.6.0.46's tag two values of the Studio info file, which the same agent printed,
    came back `[hidden]`."
  - Added: "Correction (2026-12-31, in 3.6.0.48): not in that run only. The records of the other two runs hold the
    same: in each of the three runs two values of the Studio info file, which the same agent printed, came back
    `[hidden]` (the records of `rc3643/SD` and `rc3645/SB_attempt2`, read again on 2026-12-30)."
  - The evidence: The records of the three runs, read again on 2026-12-30 (names, line numbers and counts only): in
    each, one Bash result of the agent that printed the Studio info file holds two `[hidden]` marks, under the names
    `owner_salt` and `token`, with Halo's line that says it hid two values. The limits page's sentence is corrected in
    this section's entry for `docs/KNOWN-LIMITS.md:1136-1158`.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`CHANGELOG.md:2693-2694`** (3.6.0.32)
  - Was, and stays: "A hand-out's worker could read Halo's own secret files when its project was the home folder;
    inside a worker they are refused and every value in them is hidden."
  - Added: "Correction (2026-12-31, in 3.6.0.48): not every value. In a listed file that Halo reads as JSON it hides
    each string that stands under a name holding `token`, `salt`, `secret`, `key`, `password`, `auth` or `cred`, and
    no string outside such a name. Up to 3.6.0.47, of a listed file that it could not read as JSON (a byte-order mark
    before it, a comma too many, nesting too deep) only the whole text was hidden, where an output held all of it: a
    value inside it, printed by itself, was shown. Up to 3.6.0.46 one listed file nested too deep turned the hiding
    off for every listed file. Since 3.6.0.48 a file with a byte-order mark is read as JSON, and in a file that still
    cannot be read as JSON each quoted value right under such a quoted name is found by itself (tested on stand-ins;
    docs/KNOWN-LIMITS.md, under Security)."
  - The evidence: The limits page at tag `v3.6.0.47` (`docs/KNOWN-LIMITS.md:1136-1158`) gave the names and said that a
    listed file that cannot be read as JSON is read as plain text, the values inside it not found one by one; the
    released note and the line added under it in 3.6.0.47 did not. What turned the hiding off up to 3.6.0.46 is in
    3.6.0.47's own notes. What 3.6.0.48 finds: this section's entry for that place;
    `tests/test_tools_halo_secrets.py`.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`CHANGELOG.md:6673-6675`** (3.6.0.0)
  - Was, and stays: "the secret values in the Studio info file (token, owner salt), the provider key file, MCP OAuth
    tokens and the host steward's key read as `[hidden]` in what Read, Grep, Bash, BashOutput and PowerShell show,
    with one line saying so."
  - Added: "Correction (2026-12-31, in 3.6.0.48): two things more, which the line above leaves out. In a listed file
    that Halo reads as JSON, "the secret values" are the strings that stand under a name holding `token`, `salt`,
    `secret`, `key`, `password`, `auth` or `cred`. And up to 3.6.0.47, of a listed file that Halo could not read as
    JSON (a byte-order mark before it, a comma too many, nesting too deep) only the whole text was hidden, where an
    output held all of it; up to 3.6.0.46 one such file nested too deep turned the hiding off for every listed file.
    What 3.6.0.48 finds in a file that is not JSON, the files it adds to the list and the tools whose output it
    searches are on docs/KNOWN-LIMITS.md, under Security."
  - The evidence: As for the note of 3.6.0.32 above: the limits page at tag `v3.6.0.47`
    (`docs/KNOWN-LIMITS.md:1136-1158`) said both, and the line 3.6.0.47 added under this note said neither.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`CHANGELOG.md:12452`** (3.0.2.0)
  - Was, and stays: "Tokenized MCP urls no longer appear in `/mcp`, `halo mcp list`, `halo mcp get` or the per-server
    log."
  - Added: "Correction (2026-12-31, in 3.6.0.48): not in every case. Up to 3.6.0.47 the cut that takes an address's
    token away in an MCP error text read only `http`, `https`, `ws` and `wss` addresses, ended an address at a quote
    or a bracket, read two addresses with only a comma between them as one, and left the port, path and query string
    of an address with a host in square brackets in the text, masked by shape only; up to 3.6.0.46 an address with a
    port that is not a number from 0 to 65535 was kept as it stood. And a key in the path of a server's url was
    printed by those listings. Since 3.6.0.48 every `scheme://` address in such an error text is cut to
    scheme://host:port/path, and the listings hide a path segment that looks random and a secret-named variable's
    value of 8 characters or more (tested on stand-ins). Still shown: an address written another way (`https:\/\/` in
    JSON, percent-encoded, `//user:pw@host` with no scheme), a key in a path segment that does not look random, and
    what a stdio server itself writes to its error output, which its log keeps as written (docs/KNOWN-LIMITS.md, under
    Security)."
  - The evidence: The limits page at tag `v3.6.0.47` (`docs/KNOWN-LIMITS.md:1159-1181`) gave the cut's limits (the
    four schemes, the characters that end an address, the host in square brackets, two addresses read as one), and
    3.6.0.47's notes the port; no line stood under this note. What 3.6.0.48 changes: this section's entry for that
    place, and its entries for `docs/COMMANDS-mcp.md`; `tests/test_security_round8c1.py`,
    `tests/test_security_round8c2.py`, `tests/test_security_round8c_break.py`.
  - Corrected 2026-12-31, in 3.6.0.48.
- **`CHANGELOG.md:15110`** (2.0.4)
  - Was, and stays: "3.6.0.47 masks the first three in Halo's error texts and in the deep dive's lines;"
  - Added: "Correction (2026-12-31, in 3.6.0.48): not in every error text. Up to 3.6.0.47 two MCP error texts did not
    pass through the mask where they are made: the one that `halo mcp test` and `t` in `/mcp` print when the test
    call's `tools/list` fails was printed as it came, and the one Halo keeps of a server that connects and then fails
    to list its tools was kept as it came (the deep dive printed that one masked by shape, its addresses not cut).
    Since 3.6.0.48 both are masked where they are made (tested on stand-ins)."
  - The evidence: The limits page at tag `v3.6.0.47` (`docs/KNOWN-LIMITS.md:1159-1181`) and 3.6.0.47's own notes,
    under Known limits, named the two error texts; this line, which 3.6.0.47 added, did not.
    `tests/test_security_round8c1.py` (`test_round_trip_and_tools_fetch_errors_are_scrubbed`) holds that both are
    masked now.
  - Corrected 2026-12-31, in 3.6.0.48.

## Corrected in 3.6.0.47 (2026-12-30)

Every place is the file and line as of tag `v3.6.0.46`. The section has 21 entries for the pages and four for released
notes. Twelve of the page entries are sentences that count or name real runs. A reading of the pages at tag
`v3.6.0.46` (2026-12-30), or the look for like places made after it, found each saying less than the record held, or
saying "this release" of an older one: the installer's runs from nothing, the item for 3.6.0.45's changes, Run it's
form, a hand-out's load times, the sweep that prints twice, the `"step": "thinking"` of an ended job, the plugin's
version, and the planner's "Who it is for". Ten of them now count the checks made on 3.6.0.46's tag (2026-12-30) and
name it; the planner's two say which plans they count. One entry is a limit that 3.6.0.46 gave under Security and not
in the list it belongs to (what `/rewind` cannot put back), and one is a new paragraph at the head of the limits page
that says how to read a sentence that stops at an earlier release. Two are the troubleshooting page's sentences on
what `halo doctor --mcp deep` masks and puts in its evidence, which said more than the code does. Four say what
3.6.0.47 changes: the live-session list among the files whose secrets Halo hides in a tool's output, where that hiding
stops, and what the mask on an MCP error text lets through. One is the remote page's sentence that said the control
token is never logged, and called the file that holds it a 0600 file. A reading of this version's own pages before its
release (2026-12-30: seven readers, one of them of the code, each followed by a second reader told to find what the
first missed) found faults in the entries first written for it, and a second reading, of what was changed after the
first (three readers, one of them of the code, each followed by a second reader), found more; they stand here as
corrected.

### The pages

- **`docs/CONFIG.md:302`**
  - Was: "the Studio info file (`studio.json`: its token and owner salt), the provider key file, MCP OAuth tokens, the
    host steward's key -- still read, with their secret values shown as `[hidden]` in the output of Read, Grep, Bash,
    BashOutput and PowerShell and one line saying so (halo_harness/tools/halo_secrets.py); `true` shows them"
  - Now: "the Studio info file (`studio.json`: its token and owner salt), the provider key file, MCP OAuth tokens, the
    host steward's key and, since 3.6.0.47, the live-session list (`run/sessions.json`: on Windows each live session's
    control token) -- still read; in the output of Read, Grep, Bash, BashOutput and PowerShell each of their secret
    values of 8 characters or more that the output holds as it stands reads `[hidden]`, with one line saying so (a
    value printed in another form shows, other tools' output is not searched, and a Studio info file, MCP OAuth token
    file or live-session list that Halo cannot read as JSON is a case of its own:
    [KNOWN-LIMITS.md](KNOWN-LIMITS.md#security)) (halo_harness/tools/halo_secrets.py); `true` shows them, except to a
    hand-out's worker"
  - The evidence: What 3.6.0.47 changes: `halo_harness/tools/halo_secrets.py` `secret_files` names the live-session
    list while a row of it holds a token. Held by `tests/test_tools_halo_secrets.py` `test_the_live_session_list`, six
    of whose 17 checks fail with 3.6.0.46's list of files. The row also said, since 3.6.0.0, that the secret values
    are shown as `[hidden]`, with no bound: `mask` in that file hides a value of 8 characters or more where the output
    holds it as it stands, and `_shown` does not show the values to a hand-out's worker (read in the code). What Halo
    takes of the Studio info file, an MCP OAuth token file or the live-session list where it cannot read the file as
    JSON is in this section's entry for `docs/KNOWN-LIMITS.md:1102` (`_values` reads a listed file that is not JSON as
    plain text).
  - Corrected 2026-12-30, in 3.6.0.47.
- **`docs/KNOWN-LIMITS.md:6`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "A sentence of this page that names or counts real runs counts up to
    the release it names, and no further. The checks made on 3.6.0.45's tag (2026-12-27) and on 3.6.0.46's tag
    (2026-12-30) are counted in a sentence only where it names those tags or their records (`rc3645`, `rc3646`); a
    sentence that stops at an earlier release says nothing of what those checks showed."
  - The evidence: A reading of the pages at tag `v3.6.0.46` (2026-12-30: five readers, each followed by a second
    reader told to find what the first missed) found sentences of this page that count real runs and stop before the
    checks made on 3.6.0.45's and 3.6.0.46's tags. Those it found to say less than the record held are corrected in
    this section; others, true as written, name runs up to an earlier release and are left as they stand, and this
    paragraph says how to read them.
  - Corrected 2026-12-30, in 3.6.0.47.
- **`docs/KNOWN-LIMITS.md:20-25`**
  - Was: "(run for real on Linux on 3.6.0.33, 3.6.0.34, 3.6.0.39, 3.6.0.40, 3.6.0.42's tag, 3.6.0.43's tag and
    3.6.0.44's tag, and on Windows on 3.6.0.40, 3.6.0.42's tag and 3.6.0.43's tag, twice there, each in a scratch home
    on an existing account, with Python and Git already on its PATH; on 3.6.0.44's tag the Windows line documented
    then was stopped by Microsoft Defender and installed nothing, and the line documented since 3.6.0.45, typed in
    such a scratch home before this release's tag, installed 3.6.0.44 ("Installing and systems", below); never on
    macOS);"
  - Now: "(run for real on Linux on 3.6.0.33, 3.6.0.34, 3.6.0.39, 3.6.0.40, and on the tags of 3.6.0.42, 3.6.0.43,
    3.6.0.44, 3.6.0.45 and 3.6.0.46, and on Windows on 3.6.0.40, 3.6.0.42's tag and 3.6.0.43's tag, twice there, each
    in a scratch home on an existing account, with Python and Git already on its PATH; on 3.6.0.44's tag the Windows
    line documented then was stopped by Microsoft Defender and installed nothing, and the line documented since
    3.6.0.45, typed in such a scratch home, installed 3.6.0.44 before 3.6.0.45's tag, 3.6.0.45 on its tag and 3.6.0.46
    on its tag ("Installing and systems", below); never on macOS);"
  - The evidence: `rc3645/install_linux_12a` and `rc3646/install_linux_12a`: the installer's line typed by a script on
    the Linux VM in a home that holds no Halo, exit code 0, and `halo --version` printed 3.6.0.45 and 3.6.0.46 at
    their tags. `rc3645/sitting_2026-12-27/W` and `rc3646/sitting_2026-12-30/W`: the Windows line the pages give since
    3.6.0.45, typed by a script in Windows PowerShell 5.1 in a scratch home; `halo --version` printed each tag's
    version. The sentence stopped at 3.6.0.44's tag, and its "before this release's tag" was written of 3.6.0.45's.
  - Corrected 2026-12-30, in 3.6.0.47.
- **`docs/KNOWN-LIMITS.md:110-115`**
  - Was: "of 3.6.0.45's changes: both on this release's tag. Before the tag, the Windows install line the pages give
    since 3.6.0.45 was typed once, in a scratch home on the PC the releases are checked on, and installed 3.6.0.44
    ("Installing and systems", below); and the mark on each command that ran under a run's consent (`allowed_by:
    consent` on the command's result line in its agent's session log; tested on stand-ins) was seen in one real run of
    this release's code, `pre3645/B`: from a terminal, on Windows, on one cloud model, driven by a script, ten
    commands carried the mark, the ten its step lines counted;"
  - Now: "of 3.6.0.45's changes: both on this release's tag. Up to the checks on 3.6.0.46's tag (2026-12-30), the
    Windows install line the pages give since 3.6.0.45 was typed three times on record, each in a scratch home on the
    PC the releases are checked on: before 3.6.0.45's tag, where it installed 3.6.0.44, on 3.6.0.45's tag
    (`rc3645/sitting_2026-12-27/W`) and on 3.6.0.46's tag (`rc3646/sitting_2026-12-30/W`), where it installed that
    tag's version ("Installing and systems", below); and the mark on each command that ran under a run's consent
    (`allowed_by: consent` on the command's result line in its agent's session log; tested on stand-ins) was seen
    first in one real run of 3.6.0.45's code before its tag, `pre3645/B` (from a terminal, on Windows, on one cloud
    model, driven by a script: ten commands carried the mark, the ten its step lines counted), and then in real runs
    with consent on 3.6.0.45's tag (`rc3645`), of 3.6.0.46's code before its tag (`pre3646`, `pre3646c`) and on
    3.6.0.46's tag (`rc3646`), from a terminal and from Studio;"
  - The evidence: The sentence was written for 3.6.0.45 and stood unchanged in 3.6.0.46, where "the tag" and "this
    release's code" read as 3.6.0.46's. The line was typed on 3.6.0.45's tag (`rc3645/sitting_2026-12-27/W`: `halo
    --version` printed 3.6.0.45) before 3.6.0.46's tag was made, and on 3.6.0.46's tag after it. A search for the
    mark's text finds it in 5 session logs of `pre3645`, 101 of `rc3645`, 70 of `pre3646`, 58 of `pre3646c` and 103 of
    `rc3646`, in folders of runs from a terminal and of runs from Studio.
  - Corrected 2026-12-30, in 3.6.0.47.
- **`docs/KNOWN-LIMITS.md:115`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "of 3.6.0.47's changes: each of the four fixes. That the live-session
    list's control token reads `[hidden]` in a tool's output, that a listed file nested too deep to be read as JSON
    leaves the hiding on, what the mask on an MCP error text hides, and that an error text with an address whose port
    is not a number from 0 to 65535 is masked, are tested on stand-ins (files and error texts the tests write); the
    new words of Studio's Settings line for `tools.show_halo_secrets` were not looked at in a running Studio. The
    three real runs on record that showed the token unhidden were made on the tags of 3.6.0.43, 3.6.0.45 and 3.6.0.46
    (`rc3643/SD`, `rc3645/SB_attempt2`, `rc3646/SD`; under Security, below);"
  - The evidence: What 3.6.0.47 changes (this section's entries for `docs/CONFIG.md:302`, `docs/KNOWN-LIMITS.md:1102`
    and `docs/TROUBLESHOOTING.md:244-245`): each fix is held by tests on stand-ins
    (`tests/test_tools_halo_secrets.py`, `tests/test_mcp_doctor_deep.py`), and no real run of this version's code is
    on record. The three runs: in one agent's session log of each, `cat` of the live-session list came back with its
    row's token (since taken out of the record and replaced by a marker).
  - Corrected 2026-12-30, in 3.6.0.47.
- **`docs/KNOWN-LIMITS.md:405-406`**
  - Was: "A pick and your own words filled it in real runs of the planner on 3.6.0.43's tag and on 3.6.0.44's tag
    (driven by a script); You decide's case is tested on stand-ins, not yet in a real run."
  - Now: "A pick and your own words filled it in real runs of the planner on 3.6.0.43's tag and on 3.6.0.44's tag
    (driven by a script; real plans made on other code, or in the checks on later tags, are not counted here); You
    decide's case is tested on stand-ins, and was not seen in those runs."
  - The evidence: The sentence's "not yet in a real run" spoke of every real run, and what was read for it are the
    plans on 3.6.0.43's and 3.6.0.44's tags. Real plans of 3.6.0.44's code before its tag (`pre3644`, `pre3644b`,
    `pre3644c`) and of the checks on 3.6.0.45's and 3.6.0.46's tags (`rc3645`, `rc3646`) are on record and were not
    read for it. It now says which runs it counts.
  - Corrected 2026-12-30, in 3.6.0.47.
- **`docs/KNOWN-LIMITS.md:469-474`**
  - Was: "The first was seen in each of the nine real runs on record in which a script pressed Run it in the page with
    both ticks set: on an installed 3.6.0.40 and 3.6.0.42, in three runs on 3.6.0.43's tag, in three runs of
    3.6.0.44's code before its tag, and in the gate's Part 4 on 3.6.0.44's tag (`rc3644/sitting_2026-12-26/A`). The
    second was seen in six of them: on the installed 3.6.0.42, in the second of the three on 3.6.0.43's tag, in the
    three of 3.6.0.44's code before its tag and in the gate's Part 4; in the other three the field stood inside its
    panel. In the gate's Part 4 the ticks and what the page sent were right. It is not fixed in this release."
  - Now: "The first was seen in each of the thirteen real runs on record, up to the checks on 3.6.0.46's tag
    (2026-12-30), in which a script pressed Run it in the page with both ticks set: on an installed 3.6.0.40 and
    3.6.0.42, in three runs on 3.6.0.43's tag, in three runs of 3.6.0.44's code before its tag, in the gate's Part 4
    on 3.6.0.44's tag (`rc3644/sitting_2026-12-26/A`), in three runs on 3.6.0.45's tag (`rc3645/sitting_2026-12-27/A`,
    `A_attempt2` and `A_attempt3`) and in one on 3.6.0.46's tag (`rc3646/sitting_2026-12-30/A`). The second was seen
    in nine of them: on the installed 3.6.0.42, in the second of the three on 3.6.0.43's tag, in the three of
    3.6.0.44's code before its tag, in the gate's Part 4 on 3.6.0.44's tag, in the second and third of the three on
    3.6.0.45's tag and in the one on 3.6.0.46's tag; in the other four the field stood inside its panel. In the gate's
    Part 4 on 3.6.0.44's tag the ticks and what the page sent were right. It is not fixed in this release."
  - The evidence: The saved pictures of the form (`p4_12_the_run_it_form_ticked.png`) and the page's saved text in the
    four later runs, `rc3645/sitting_2026-12-27/A`, `A_attempt2`, `A_attempt3` and `rc3646/sitting_2026-12-30/A`,
    looked at on 2026-12-30: the two sentences run together in all four; the field reaches past its panel's right edge
    in `A_attempt2`, `A_attempt3` and `rc3646`'s `A`, and stands inside it in `rc3645`'s `A`. Thirteen such pictures
    are on record.
  - Corrected 2026-12-30, in 3.6.0.47.
- **`docs/KNOWN-LIMITS.md:611-615`**
  - Was: "**In every hand-out whose record keeps the worker's calls, the server took a load time for both of them**:
    in six real hand-outs (two on an installed 3.6.0.40, one each on an installed 3.6.0.42 and 3.6.0.43, and two on an
    installed 3.6.0.44, at its tag and before 3.6.0.45's tag; on Windows, one local model on one card that was not
    loaded when the job started, Claude Code driven by a script) the worker made two calls, and Halo's traffic record
    gives the server's own load time for each: 11 to 14 s, both at the same window (81,920)."
  - Now: "**In every hand-out whose record keeps the worker's calls, the server took a load time for both of them**:
    in eight real hand-outs, up to the checks on 3.6.0.46's tag (two on an installed 3.6.0.40, one each on an
    installed 3.6.0.42 and 3.6.0.43, two on an installed 3.6.0.44, at its tag and before 3.6.0.45's tag, and one each
    on an installed 3.6.0.45 and 3.6.0.46 at their tags, `rc3645/sitting_2026-12-27/H` and
    `rc3646/sitting_2026-12-30/H`; on Windows, one local model on one card that was not loaded when the job started,
    Claude Code driven by a script) the worker made two calls, and Halo's traffic record gives the server's own load
    time for each: 11 to 14 s, both at the same window (81,920)."
  - The evidence: `rc3645/sitting_2026-12-27/H` and `rc3646/sitting_2026-12-30/H`: in each the worker made two calls,
    and Halo's traffic record gives the server's load time for both (11.4 s and 12.3 s; 12.7 s and 12.8 s), each at
    window 81,920.
  - Corrected 2026-12-30, in 3.6.0.47.
- **`docs/KNOWN-LIMITS.md:630-633`**
  - Was: "Seen in each of the six sweeps on record that measured windows, each started by a script: two on 3.6.0.30
    (on two other models), one on an installed 3.6.0.40, one with `--again` on an installed 3.6.0.43, and with
    `--again` in the gate on 3.6.0.44's tag (`rc3644/sitting_2026-12-26/S`) and on an installed 3.6.0.44, before
    3.6.0.45's tag (`pre3645/sitting_2026-12-26/S`); the last four on one Qwen 4 model. It is not fixed in this
    release."
  - Now: "Seen in each of the eight sweeps on record, up to the checks on 3.6.0.46's tag, that measured windows, each
    started by a script: two on 3.6.0.30 (on two other models), one on an installed 3.6.0.40, one with `--again` on an
    installed 3.6.0.43, and with `--again` in the gate on 3.6.0.44's tag (`rc3644/sitting_2026-12-26/S`), on an
    installed 3.6.0.44 before 3.6.0.45's tag (`pre3645/sitting_2026-12-26/S`), on 3.6.0.45's tag
    (`rc3645/sitting_2026-12-27/S`) and on 3.6.0.46's tag (`rc3646/sitting_2026-12-30/S`); the last six on one Qwen 4
    model. It is not fixed in this release."
  - The evidence: `rc3645/sitting_2026-12-27/S` and `rc3646/sitting_2026-12-30/S`: `halo local bench --sweep` with
    `--again` on one Qwen 4 model printed the windows and the pick, then the same once more in order of size.
  - Corrected 2026-12-30, in 3.6.0.47.
- **`docs/KNOWN-LIMITS.md:638-641`**
  - Was: "in the six hand-out sittings on record from 2026-12-23 on, Claude Code driven by a script, on an installed
    3.6.0.40 (twice; in the first the Stop was not pressed, and the job meant for it ended done), 3.6.0.42 and
    3.6.0.43, in the gate on 3.6.0.44's tag (`rc3644/sitting_2026-12-26/H`) and on an installed 3.6.0.44, before
    3.6.0.45's tag (`pre3645/sitting_2026-12-26/H`);"
  - Now: "in the eight hand-out sittings on record from 2026-12-23 up to the checks on 3.6.0.46's tag, Claude Code
    driven by a script, on an installed 3.6.0.40 (twice; in the first the Stop was not pressed, and the job meant for
    it ended done), 3.6.0.42 and 3.6.0.43, in the gate on 3.6.0.44's tag (`rc3644/sitting_2026-12-26/H`), on an
    installed 3.6.0.44 before 3.6.0.45's tag (`pre3645/sitting_2026-12-26/H`), and on an installed 3.6.0.45 and
    3.6.0.46 at their tags (`rc3645/sitting_2026-12-27/H`, `rc3646/sitting_2026-12-30/H`);"
  - The evidence: `rc3645/sitting_2026-12-27/H` and `rc3646/sitting_2026-12-30/H`: `job_result.json` says `"state":
    "done"` and `job_stopped.json` says `"state": "stopped"`, each with `"step": "thinking"`.
  - Corrected 2026-12-30, in 3.6.0.47.
- **`docs/KNOWN-LIMITS.md:669-672`**
  - Was: "It said `Version: 3.6.0.35` in each of the six hand-out sittings on record from 2026-12-23 on: on an
    installed 3.6.0.40 (twice), 3.6.0.42 and 3.6.0.43, and on an installed 3.6.0.44 in the gate on its tag
    (`rc3644/sitting_2026-12-26/H`) and before 3.6.0.45's tag (`pre3645/sitting_2026-12-26/H`); the hand-outs through
    the plugin ran in each. It is not fixed in this release."
  - Now: "It said `Version: 3.6.0.35` in each of the eight hand-out sittings on record from 2026-12-23 up to the
    checks on 3.6.0.46's tag: on an installed 3.6.0.40 (twice), 3.6.0.42 and 3.6.0.43, on an installed 3.6.0.44 in the
    gate on its tag (`rc3644/sitting_2026-12-26/H`) and before 3.6.0.45's tag (`pre3645/sitting_2026-12-26/H`), and on
    an installed 3.6.0.45 and 3.6.0.46 at their tags (`rc3645/sitting_2026-12-27/H`, `rc3646/sitting_2026-12-30/H`);
    the hand-outs through the plugin ran in each. It is not fixed in this release."
  - The evidence: `50_typed_plugin_seen_elsewhere.txt` in `rc3645/sitting_2026-12-27/H` and
    `rc3646/sitting_2026-12-30/H`: `halo-guest@halo-local`, `Version: 3.6.0.35`, on an installed 3.6.0.45 and
    3.6.0.46.
  - Corrected 2026-12-30, in 3.6.0.47.
- **`docs/KNOWN-LIMITS.md:727-728`**
  - Was: "a short session and a session ended hard, on 3.6.0.33, 3.6.0.34, 3.6.0.39, 3.6.0.40, 3.6.0.42's tag,
    3.6.0.43's tag and 3.6.0.44's tag;"
  - Now: "a short session and a session ended hard, on 3.6.0.33, 3.6.0.34, 3.6.0.39, 3.6.0.40, and on the tags of
    3.6.0.42, 3.6.0.43, 3.6.0.44, 3.6.0.45 and 3.6.0.46;"
  - The evidence: `rc3645/install_linux_12a`, `rc3645/hard_end_linux_13c`, `rc3646/install_linux_12a` and
    `rc3646/hard_end_linux_13c`, on the Linux VM, each driven by a script, as on 3.6.0.44's tag.
  - Corrected 2026-12-30, in 3.6.0.47.
- **`docs/KNOWN-LIMITS.md:732-736`**
  - Was: "**The documented one-line installer has been run from nothing on Linux and on Windows**: on Linux on the
    seven releases above, on Windows on 3.6.0.40, on 3.6.0.42's tag and twice on 3.6.0.43's tag, and once more, of
    3.6.0.44 before 3.6.0.45's tag, with the line the pages give since 3.6.0.45 (each in a scratch home on an existing
    account, with Python and Git already on its PATH); on 3.6.0.44's tag the Windows line documented then installed
    nothing (the next item); never on macOS, and not on this release."
  - Now: "**The documented one-line installer has been run from nothing on Linux and on Windows**: on Linux on the
    nine releases above, on Windows on 3.6.0.40, on 3.6.0.42's tag and twice on 3.6.0.43's tag, and three times more
    with the line the pages give since 3.6.0.45: of 3.6.0.44 before 3.6.0.45's tag, of 3.6.0.45 on its tag and of
    3.6.0.46 on its tag (each in a scratch home on an existing account, with Python and Git already on its PATH); on
    3.6.0.44's tag the Windows line documented then installed nothing (the next item); never on macOS, and not on this
    release."
  - The evidence: The Linux list above it now names nine releases (this section's entry for that sentence);
    `rc3645/sitting_2026-12-27/W` and `rc3646/sitting_2026-12-30/W` for the two Windows installs on those tags.
  - Corrected 2026-12-30, in 3.6.0.47.
- **`docs/KNOWN-LIMITS.md:746-748`**
  - Was: "Typed on that PC in Windows PowerShell 5.1 before this release's tag, it installed 3.6.0.44 from nothing
    once (a scratch home on an existing account, with Python and Git already on its PATH). It is not run on another
    PC, with another antivirus or in PowerShell 7."
  - Now: "Typed on that PC in Windows PowerShell 5.1, it installed from nothing three times up to the checks on
    3.6.0.46's tag: 3.6.0.44 before 3.6.0.45's tag, 3.6.0.45 on its tag and 3.6.0.46 on its tag (each in a scratch
    home on an existing account, with Python and Git already on its PATH). It is not run on another PC, with another
    antivirus or in PowerShell 7."
  - The evidence: `rc3645/sitting_2026-12-27/W` and `rc3646/sitting_2026-12-30/W`: `halo --version` printed 3.6.0.45
    and 3.6.0.46 at their tags, each after the line was typed by a script in Windows PowerShell 5.1 in a scratch home.
    The sentence's "before this release's tag" was written of 3.6.0.45's.
  - Corrected 2026-12-30, in 3.6.0.47.
- **`docs/KNOWN-LIMITS.md:836-837`**
  - Was: "a file the command deleted or renamed, a file git ignores, and every change made outside a git repo. A file
    the command made is deleted again, and a tracked file that was clean before it comes back as its last commit holds
    it."
  - Now: "a file the command deleted or renamed, a file git ignores, every change made outside a git repo and, since
    3.6.0.46, in a folder you have not trusted, a file under a filter that the folder's own git config names (under
    Security, below). A file the command made is deleted again, and any other tracked file that was clean before it
    comes back as its last commit holds it."
  - The evidence: `halo_harness/shadow.py` `git_head_before` at tag `v3.6.0.46`: where `git_own.folder_filter_of`
    names a filter of the folder's own git config for the file, no content from before the command is kept, and
    `git_own.folder_filters` gives no name in a folder you trust. 3.6.0.46 gave the limit under Security and not in
    this list. Read in the code, not run.
  - Corrected 2026-12-30, in 3.6.0.47.
- **`docs/KNOWN-LIMITS.md:847`**
  - Was: "does close is in [SECURITY.md](../SECURITY.md), "3.6.0.46: the security pass"."
  - Now: "does close is in [SECURITY.md](../SECURITY.md), "3.6.0.46: the security pass". The last two lines are
    3.6.0.47's: where Halo's hiding of the secrets of its own files in a tool's output stops, and what the mask on an
    MCP error text lets through."
  - The evidence: What 3.6.0.47 adds under this heading (this section's entry for the two limits added at the
    heading's end).
  - Corrected 2026-12-30, in 3.6.0.47.
- **`docs/KNOWN-LIMITS.md:1102`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "**Halo hides the secret values of five kinds of its own files in a
    tool's output, by their exact text, and in five tools only.** The secret values of the Studio info file, the
    provider key file, MCP OAuth tokens, the host steward's key and, since 3.6.0.47, the live-session list
    (`run/sessions.json` in Halo's folder; on Windows it holds each live session's control token) read `[hidden]` in
    the output of Read, Grep, Bash, BashOutput and PowerShell where that output holds a value as it stands, 8
    characters or more. A command that prints a value in another form (encoded, or cut in pieces) shows it, and the
    output of any other tool is not searched. What Halo takes for a secret value: in a file it can read as JSON (the
    Studio info file, an MCP OAuth token file, the live-session list), each string under a name that holds `token`,
    `salt`, `secret`, `key`, `password`, `auth` or `cred`; in a file that is not JSON, the values of its `NAME=value`
    lines under such a name (the provider key file; in a hand-out's worker, the value of every `NAME=value` line) or,
    where it has no `NAME=value` line, its whole text (the host steward's key). So one of the first three that cannot
    be read as JSON (a byte-order mark before it, a comma too many, or nesting too deep: at about 1,000 levels on
    Python 3.11 on Windows and about 10,000 on Python 3.12 on Linux, where it was measured) is read as plain text, by
    the rule for a file that is not JSON: without a `NAME=value` line in it, the values inside it are not found one by
    one and only its whole text is hidden, where an output holds all of it as it stands. A live-session list like that
    is one of the files while its text holds the word `"token"`. Other files that hold a secret are not among the five
    kinds and are shown as they stand: the host pair keys (`fleet/keys/` on a peer, `host/peers.json` on a host),
    which [SECURITY.md](../SECURITY.md) lists with the provider keys and the MCP OAuth tokens under "Where keys live
    and who can read them", for one; a host's TLS key (`host/key.pem`) and `halo proxy`'s server token (`token`), each
    in Halo's folder, for two more. Up to 3.6.0.46 the live-session list was not one of the five: in three real runs
    on record, on the tags of 3.6.0.43, 3.6.0.45 and 3.6.0.46 (`rc3643/SD`, `rc3645/SB_attempt2`, `rc3646/SD`: each
    from Studio, without consent, on Windows, driven by a script), an agent printed it with `cat` and its session's
    control token came back as it stands; in the run on 3.6.0.46's tag two values of the Studio info file came back
    hidden. - **The mask on an MCP error text goes by shape.** Before Halo keeps an MCP connect or transport error it
    cuts each `http`, `https`, `ws` or `wss` address it finds in the text to its scheme, host, port and path and masks
    the text by shape: that text is what `/mcp`, `halo mcp list` and `halo mcp get` show of a server that is down,
    what Halo itself writes into that server's log, and a bug report's line for the server. The printed lines of `halo
    doctor --mcp deep`, which also go to the model that proposes a fix, are masked by the same shapes
    ([TROUBLESHOOTING.md](TROUBLESHOOTING.md) gives them). A secret in a shape the mask does not know (a bare key, for
    one) is printed as it stands. The cut has limits of its own. It finds an address that begins `http://`,
    `https://`, `ws://` or `wss://` with no letter, digit or `_` right before it, so an address of another scheme is
    not cut. It ends an address at the first white space, quote, `<`, `>`, `)` or `]`: what follows such a character
    inside a path or a query string stays in the text, where a named value is still masked by shape and the rest of a
    value that the character cut in two is shown. Any `.`, `,`, `;`, `:`, `!` or `?` at an address's end stays in the
    text. An address with a host in square brackets (an IPv6 address) ends at that host's `]`: the part before it
    reads `<url>`, and its port, path and query string stay in the text, masked by shape only. Two addresses with no
    such character between them (only a comma, say) are read as one, and the second is not cut as an address of its
    own: `http://example.com/a,https://user:abc12345@example.com/b` comes back as it stands, the second's userinfo
    with it. Two error texts do not pass through the cut and the mask where they are made: the one that `halo mcp
    test` and `t` in `/mcp` print when the test call's `tools/list` fails is printed as it came, and the one Halo
    keeps of a server that connects and then fails to list its tools is kept as it came (`host.mcp_probe` gives it to
    a pack so, and the deep dive prints it masked by shape, its addresses not cut). What a stdio server itself writes
    to its error output is kept in that server's log (`~/.halo/mcp/<server>.log`) as the server wrote it, whatever its
    shape: `L` in `/mcp` shows it so, and the deep dive shows up to five of the log's last lines, masked. The shapes,
    the cut and where it stops are tested on stand-ins (error texts the tests write); the two error texts that do not
    pass through them are read in the code; no real error text with a credential in it is on record."
  - The evidence: The hiding: `halo_harness/tools/halo_secrets.py` `secret_files` lists the five kinds, `mask`
    replaces each of their secret values of 8 characters or more where the output holds it as it stands, and `guarded`
    does so for Read, Grep, Bash, BashOutput and PowerShell (read in the code; `tests/test_tools_halo_secrets.py`).
    What Halo takes: `_values` takes, of a file it reads as JSON, each string under a name that holds `token`, `salt`,
    `secret`, `key`, `password`, `auth` or `cred` (`KEYISH`), and of any other file the values of its `NAME=value`
    lines under such a name (of every such line where `in_a_worker` says the process is a hand-out's worker), or its
    whole text where it has no such line. A file with a byte-order mark before it or a comma too many is not read as
    JSON (`ValueError`), and neither is one nested too deep: reading it as JSON ends in `RecursionError`, which on
    Python 3.11.7 on Windows came at 994 levels and on Python 3.12.3 on Linux at 9,998
    (`test_a_deeply_nested_file_leaves_the_hiding_on`, one of whose four checks fails with 3.6.0.46's code).
    `_live_sessions` names a list it cannot read while its text holds `"token"`
    (`test_a_live_session_list_that_cannot_be_read_as_one`, 13 of whose 21 checks fail with 3.6.0.46's code). The host
    pair keys, a host's TLS key and `halo proxy`'s server token are written by `halo_harness/peers/store.py`,
    `halo_harness/peers/pairing.py`, `halo_harness/peers/tls.py` and `halo_harness/providers/config.py`
    `ensure_token`, and none of them is on that list (read in the code); `SECURITY.md`'s table names the host pair
    keys beside the provider keys and the MCP OAuth tokens, which are two of the five kinds. The real runs: in one
    agent's session log of each of the three, `cat` of the live-session list came back with its row's token (since
    taken out of the record and replaced by a marker); in `rc3646/SD`'s first run, `cat` of the Studio info file came
    back with the line "(Halo hid 2 secret value(s) of its own files in this output; ...)". That a value printed in
    another form is shown is read in the code, not run. The mask: `halo_harness/mcp/errtext.py` `scrub_error_text`
    cuts each address its pattern finds (one that begins `http://`, `https://`, `ws://` or `wss://` with no letter,
    digit or `_` right before it, up to the first white space, quote, `<`, `>`, `)` or `]`; any `.`, `,`, `;`, `:`,
    `!` or `?` at the end of what it found is put back after the cut address) and calls `mask_secrets`
    (`halo_harness/mcp/doctor_probe.py`); `halo_harness/mcp/manager.py` passes each connect or transport error it
    keeps and each line it writes into a server's log through it, and not the error of a `tools/list` that fails after
    a clean connect (`tools_fetch_failed_error`: `halo_harness/ext/host.py` `mcp_probe` gives it back as it is, and
    the deep dive's `tools_list` step prints it through `mask_secrets` alone), nor the error that `test_round_trip`
    gives back, which `halo mcp test` (`halo_harness/mcp_cli.py`) and `t` in `/mcp` (`halo_harness/controller.py`
    `test_mcp_server`) print as it is; `halo_harness/mcp/stdio.py` `open_errlog` hands the log file to a stdio server
    as its error output, so the server's own lines are written there by the server; `/mcp`'s `L` shows the log's last
    lines as they are (`halo_harness/tui/dialogs/mcp_status.py`), and the deep dive prints up to five of them through
    `mask_secrets` (read in the code; `tests/test_mcp_doctor_deep.py` holds the shapes, that an address with a port
    that is not a number from 0 to 65535 does not leave a text unmasked (eight of that test's 11 checks fail with
    3.6.0.46's code), and where the cut stops (`test_where_the_cut_of_an_address_stops`: its ten checks pass with
    3.6.0.46's code too, those limits being older than this version)).
  - Corrected 2026-12-30, in 3.6.0.47.
- **`docs/PLANNER.md:136`**
  - Was: "A You decide answer that fills it has not been seen in a real run."
  - Now: "Those seven are all this sentence counts: other real plans are on record and not counted here, among them
    three of 3.6.0.44's code before its tag and those of the checks on 3.6.0.45's and 3.6.0.46's tags. A You decide
    answer that fills it was not seen in the seven."
  - The evidence: As for the limits page's sentence on it (this section's entry): what was read for this sentence are
    the seven plans it names; the other real plans on record were not read for it.
  - Corrected 2026-12-30, in 3.6.0.47.
- **`docs/REMOTE.md:60-62`**
  - Was: "The token is never logged or printed by `halo remote sessions`; on Windows it is stored in the registry
    entry (a 0600 file in your own state directory)."
  - Now: "Halo's control socket does not write the token to a log (read in the code), and `halo remote sessions` does
    not print it. On Windows it is stored in the registry entry (a row of `~/.halo/run/sessions.json` in your own
    state directory), and a command that prints that file prints the token: in three real runs on record (on the tags
    of 3.6.0.43, 3.6.0.45 and 3.6.0.46) an agent's `cat` of it put the token into the command's output and so into
    that agent's session log. Halo asks for mode 0600 when it writes the file. On Windows, the one system where its
    rows hold the token, that mode does not limit who can read a file: the file has the permissions it inherits from
    its folder. Since 3.6.0.47 the token reads `[hidden]` in the output of Read, Grep, Bash, BashOutput and PowerShell
    where that output holds it as it stands (tested on stand-ins); printed in another form it is shown
    ([KNOWN-LIMITS.md](KNOWN-LIMITS.md#security))."
  - The evidence: `halo_harness/remote/control_socket.py` has no line that writes to a log, and `halo remote sessions`
    (`halo_harness/remote/cli.py` `cmd_sessions`) prints a row's id, process, kind, mode, age, folder, endpoint and
    title, not its token (read in the code). On Windows the token stands in the live-session list
    (`halo_harness/remote/registry.py`), and in three real runs on record (`rc3643/SD`, `rc3645/SB_attempt2`,
    `rc3646/SD`) an agent's `cat` of that list brought the token back in the command's output, which Halo wrote into
    that agent's session log (the token is since taken out of the record and replaced by a marker). The sentence's
    "never logged" stood against that. The file's mode: `halo_harness/privateio.py` `write_private_atomic` asks for
    mode 0600 with `os.chmod`, which on Windows sets a file's read-only flag and nothing else (Python's documentation
    of `os.chmod`). A file written so on Windows by 3.6.0.47's code read back as mode 0666, and each of its three
    access entries was one inherited from its folder (`icacls`); the sentence's "a 0600 file" said more than that for
    the one system where the file holds the token.
  - Corrected 2026-12-30, in 3.6.0.47.
- **`docs/TROUBLESHOOTING.md:244-245`**
  - Was: "printed with its own evidence (never a raw secret value -- env/header values are always masked):"
  - Now: "printed with its own evidence. Each step's printed line is masked by shape: what follows `Authorization:` (a
    scheme word such as `Bearer` and the credential after it), what follows `Bearer`, and the value after a name in
    which `api_key` (also `apikey`, `api-key`), `token`, `secret`, `password` or `passwd` stands as a word of its own,
    with at most two more words after it (`access_token`, `client_secret`, `secret_key`), followed by `=` or `:`, with
    or without quotes (plain, or escaped as `\"`). After such a name, `Bearer`, `Basic`, `Digest` or `Token` goes with
    the credential after it. A value that begins with a quote, after such a name or after `Authorization`, is masked
    up to its closing quote, spaces included, with any text that follows that quote directly (no white space, and none
    of `,;}])`) up to the next white space, or up to the line's end where it does not close on that line. Inside the
    quotes a backslash takes the next character of the line with it, so a value in escaped quotes (`\"...\"`) is
    masked past its own closing quote, up to the next plain quote (with what follows that one directly, by the same
    rule) or the line's end. Any other value is masked up to the next white space, and so is a credential in quotes
    that follows `Bearer` or another scheme word: `Authorization: Bearer "a b"` reads `Authorization: *** b"`.
    3.6.0.46's shape is still applied beside these, and where it matches too the mask covers everything from the
    value's first character up to the next white space, whatever stands there: `token: "ab",rest more` reads `token:
    *** more`. A secret in another shape (a bare key, for one) is printed as it stands. When a server does not
    connect, the step's line holds up to five of the last lines of that server's own log, masked the same way and no
    further:"
  - The evidence: `halo_harness/mcp/doctor_probe.py` at tag `v3.6.0.46`: a step's line is printed through
    `mask_secrets`, which replaces what one pattern matches and nothing else. Run on that code, `Authorization: Bearer
    <value>` came back as `Authorization: *** <value>`, and `access_token=<value>`, `client_secret: <value>` and
    `{"token": "<value>"}` came back as they stood (`tests/test_mcp_doctor_deep.py` `test_mask_secrets_shapes`: 29 of
    its 68 checks fail with 3.6.0.46's pattern). 3.6.0.47 masks those shapes, and the sentence gives the mask as it is
    now; a bare key still passes. The config entry that goes to the model is masked apart from this
    (`halo_harness/mcp/doctor_deep.py` `config_entry_for_prompt`), and the page's later sentence on it is unchanged.
  - Corrected 2026-12-30, in 3.6.0.47.
- **`docs/TROUBLESHOOTING.md:257-259`**
  - Was: "All captured stdout/stderr is included (masked), so the exact crash/stderr line that caused it is right
    there in the evidence."
  - Now: "When the server does not connect, up to five of the last lines of its own log are included (masked as said
    above): a stdio server's stderr and Halo's own connect and transport error lines go to that log, so a crash's last
    lines are in the evidence and earlier ones are not."
  - The evidence: `halo_harness/mcp/doctor_probe.py` `handshake_steps` at tag `v3.6.0.46`: for a server that is not
    connected the step's detail is the error text and, after `log tail: `, the last five of the last eight lines of
    the server's own log, blank ones left out; nothing else of the server's output is in the evidence. The same lines
    stand at tag `v2.0.4`. Read in the code.
  - Corrected 2026-12-30, in 3.6.0.47.

### The released notes

Four released notes said more than the code or the record did. Their words stay as they were released; a dated line is
added under each.

- **`CHANGELOG.md:2531-2532`** (3.6.0.32)
  - Was, and stays: "A hand-out's worker could read Halo's own secret files when its project was the home folder;
    inside a worker they are refused and every value in them is hidden."
  - Added: "Correction (2026-12-30, in 3.6.0.47): up to 3.6.0.46 the live-session list (`~/.halo/run/sessions.json`;
    on Windows each row holds a session's control token) was not one of those files: a worker's Read of it was not
    refused, and its token was not hidden (shown by 3.6.0.47's test on 3.6.0.46's code, with a list the test writes).
    Since 3.6.0.47 it is one of them while a row holds a token (tested on stand-ins)."
  - The evidence: `halo_harness/tools/halo_secrets.py` at tags `v3.6.0.32` and `v3.6.0.46`: `worker_refusal` refuses
    the files `secret_files` lists, and the live-session list is not among them (read in the code).
    `tests/test_tools_halo_secrets.py` `test_the_live_session_list`: its checks that the token reads `[hidden]` and
    that a worker is refused the list fail with 3.6.0.46's list of files.
  - Corrected 2026-12-30, in 3.6.0.47.
- **`CHANGELOG.md:6507-6509`** (3.6.0.0)
  - Was, and stays: "**Halo's own secret files stay out of tool output** (`tools/halo_secrets.py`, through the tool
    registry): the secret values in the Studio info file (token, owner salt), the provider key file, MCP OAuth tokens
    and the host steward's key read as `[hidden]` in what Read, Grep, Bash, BashOutput and PowerShell show, with one
    line saying so."
  - Added: "Correction (2026-12-30, in 3.6.0.47): the files named here were the whole list. The live-session list
    (`~/.halo/run/sessions.json`, whose rows on Windows hold each live session's control token) was not on it: in
    three real runs, on the tags of 3.6.0.43, 3.6.0.45 and 3.6.0.46, an agent's `cat` of it showed the token as it
    stands. Since 3.6.0.47 it is on the list while a row holds a token (tested on stand-ins). A value is hidden only
    where the output of those five tools holds it as it stands, 8 characters or more, and other files of Halo's folder
    that hold a secret are not on the list (docs/KNOWN-LIMITS.md, under Security)."
  - The evidence: `halo_harness/tools/halo_secrets.py` `secret_files` at tags `v3.6.0.0` and `v3.6.0.46` lists the
    files the note names (and the provider key file's older place), and `mask` at both takes a value of 8 characters
    or more; the live-session list, whose rows on Windows hold a control token (`halo_harness/remote/registry.py`, at
    both tags), is not among them (read in the code). The three runs: `rc3643/SD`, `rc3645/SB_attempt2`, `rc3646/SD`
    (this section's entry for `docs/KNOWN-LIMITS.md:1102`).
  - Corrected 2026-12-30, in 3.6.0.47.
- **`CHANGELOG.md:12903-12904`** (2.0.9)
  - Was, and stays: "Nothing listens on a non-loopback address; the token is never logged."
  - Added: "Correction (2026-12-30, in 3.6.0.47): the token can reach a log. On Windows it stands in the live-session
    list (`~/.halo/run/sessions.json`), and in three real runs, on the tags of 3.6.0.43, 3.6.0.45 and 3.6.0.46, an
    agent's command that printed that file brought the token back in the command's output, which went to the model and
    into the agent's session log. The control socket's own code writes it to no log (read in 3.6.0.47's code). Since
    3.6.0.47 the token reads `[hidden]` in the output of Read, Grep, Bash, BashOutput and PowerShell where that output
    holds it as it stands (tested on stand-ins); printed in another form it is still shown, and logged
    (docs/KNOWN-LIMITS.md, under Security)."
  - The evidence: `halo_harness/remote/registry.py` at tag `v2.0.9` and at tag `v3.6.0.46`: on Windows a row of the
    live-session list holds the token (read in the code). The three runs, and the control socket's code: as for the
    remote page's sentence (this section's entry for `docs/REMOTE.md:60-62`).
  - Corrected 2026-12-30, in 3.6.0.47.
- **`CHANGELOG.md:14915-14916`** (2.0.4)
  - Was, and stays: "order, each step bounded by a timeout and recorded with its own evidence (masked -- no key-shaped
    value ever printed)"
  - Added: "Correction (2026-12-30, in 3.6.0.47): the mask went by shape, not by key. It replaced one word after
    `Authorization:`, what followed `Bearer`, and the value after `api_key`, `token`, `secret`, `password` or `passwd`
    with `=` or `:`. Of `Authorization: Bearer <credential>` it replaced the word `Bearer` and printed the credential;
    a name such as `access_token`, a name in quotes with its value (`"token": "..."`) and a bare key were printed as
    they stood. 3.6.0.47 masks the first three in Halo's error texts and in the deep dive's lines; a bare key there is
    still printed, and what a stdio server itself writes to its error output is kept in its log unmasked
    (docs/TROUBLESHOOTING.md, docs/KNOWN-LIMITS.md)."
  - The evidence: `halo_harness/mcp/doctor_probe.py` `_SECRET_VALUE_RE` at tag `v2.0.4`, the same pattern as at tag
    `v3.6.0.46`; run on 3.6.0.46's code (this section's entry for `docs/TROUBLESHOOTING.md:244-245`). A stdio server's
    own error output: this section's entry for `docs/KNOWN-LIMITS.md:1102`.
  - Corrected 2026-12-30, in 3.6.0.47.

## Corrected in 3.6.0.46 (2026-12-28)

Every place is the file and line as of tag `v3.6.0.45`. The section has 131 entries for the pages, ten for released
notes and one for this list. A link inside a sentence quoted from a page outside `docs/` is written as it resolves
from this page; the words are the page's. An entry ends with the day its sentence was last written:
2026-12-28, 2026-12-29, or 2026-12-30 for the entries written, or written again, after a reading of the pages made
before this release's tag. The heading keeps the day the section was begun.

Among the pages: what a security review of v3.6.0.45 (2026-12-28) found the pages saying that the code does not do,
and what a look for like places made after it found beside those. Three pages said that `halo update` reads or checks
a release's checksums, and a fourth that an unreadable release is installed with a warning: Halo checks that the
release on GitHub lists a file named `checksums.txt`, installs nothing when the list cannot be read, and compares the
file with nothing for an install from git. The Studio security page said that a request without the token is a 401: a
request to Studio's API is, and the page itself and its script files are served without the token; six other places
said that a route sits behind the same guard as every route of Studio, where the guard is on `/api/`. The Studio page
said that a second `halo studio` reuses the running instance: it reuses what answers on the port that
`~/.halo/studio.json` names. SECURITY.md said that three things listen on the network: four do, the pool's controller
among them, and that page and three others did not say that a model server's key, prompts and replies travel there as
plain HTTP. SECURITY.md said that an approval of a `.mcp.json` entry is keyed by the entry's hash: an approval by name
is not. Its table said that session transcripts follow your umask: on Linux and macOS Halo makes those files 0600 and
their folders 0700. The engines page said that every server Halo manages gets a key of its own: llama-server, mlx and
the speech servers get none.

The other entries for the pages say what 3.6.0.46 changes, or add a limit. The changes are in five areas: rules and
how Halo reads a shell line (a new part page, `docs/ARCHITECTURE-shell.md`, which is not in this list: no sentence of
it stood before), the git Halo runs by itself and worktrees, commands and skills, packs, plugins, settings and MCP
servers, and search, downloads and Studio's pages. SECURITY.md has a new section, "3.6.0.46: the security pass", with
a line for each thing the release closes. The limits page has a new heading, Security: its limits are the first
review's ten low findings that 3.6.0.46 does not fix, and what the fixes leave open or cost in ordinary use. Each
added limit has its entry here, with the place of the line it was added after.

### The pages

- **`SECURITY.md:7-10`**
  - Was: "or use the repository's private vulnerability reporting (Security tab) when it is enabled."
  - Now: "or use the repository's private vulnerability reporting (Security tab, "Report a vulnerability"; it is on
    since 2026-12-28)."
  - The evidence: The repository's own setting, read through GitHub's API: private vulnerability reporting was off
    until 2026-12-28 and is on since that day. The sentence said less than a reader needs: whether the channel exists.
  - Corrected 2026-12-28, in 3.6.0.46.
- **`SECURITY.md:15-17`**
  - Was: "Versions before 3.4.1.2 have known security problems that are fixed in 3.4.1.2 and later: update with `halo
    update` (`halo --version` says which you run)."
  - Now: "Versions before 3.6.0.46 have known security problems that are fixed in 3.6.0.46 ("3.6.0.46: the security
    pass" below names them): update with `halo update` (`halo --version` says which you run)."
  - The evidence: A security review of tag `v3.6.0.45` (2026-12-28: eight reviewers, each material finding read a
    second time by a reader told to refute it from the code) confirmed faults that every version from 3.4.1.2 to
    3.6.0.45 has; 3.6.0.46 fixes them, each with a test that fails on 3.6.0.45's code.
  - Corrected 2026-12-28, in 3.6.0.46.
- **`SECURITY.md:25`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "A repository's own git config that names a program (`core.fsmonitor`
    set to one, a diff or filter driver; `git lfs install --local` writes one), or a `post-index-change` hook in its
    hooks folder: since 3.6.0.46 no git command there counts as one that only reads, so it is asked in default and
    acceptEdits and refused in plan and dontAsk, and an allow rule such as `Bash(git status:*)` allows it outside
    plan. A key git uses only to reach a remote (`core.sshCommand`, `credential.helper`) counts for `git ls-remote`
    and for `git remote show` without `-n` there, and in a partial clone for every git command. What this leaves open
    is in [KNOWN-LIMITS.md](KNOWN-LIMITS.md#security)."
  - The evidence: Run through `PermissionEngine.decide` at 3.6.0.46's joined code and at tag `v3.6.0.45` in scratch
    repositories made by writing `.git/config` (`halo_harness/perm_gitconfig.py` `_runs`, `_hook_runs`, `_partial`;
    `halo_harness/permissions.py` `_git_runs_repo_program`, `_git_remote_contacts`): a local filter driver,
    `core.fsmonitor` set to a program, `core.pager`, `core.alternateRefsCommand` or a `.git/hooks/post-index-change`
    file make `git status` ask in default and acceptEdits and deny in plan and dontAsk; `core.fsmonitor` = `2` and
    `true` do not; `core.sshCommand` and `credential.helper` make `git ls-remote origin` and `git remote show origin`
    ask/deny and leave `git status`, `git diff`, `git log`, `git remote`, `git remote -v` and `git remote show -n
    origin` allowed, except with `remote.origin.promisor`; the tag allowed every one. Pinned by
    `tests/test_security_round7_git.py` and `tests/test_review3_c4.py`; no git process was run by the probes. On
    Windows; the tests named ran on Linux too.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`SECURITY.md:26-27`**
  - Was: "Edited `.mcp.json` entries after approval (approvals are keyed by the entry's hash and the project folder it
    was approved in)"
  - Now: "Edited `.mcp.json` entries after an approval given in Halo (those are keyed by the entry's hash and the
    project folder it was approved in; an approval by name is not, see the next section)"
  - The evidence: Read in the code at tag `v3.6.0.45` by two readers, one after the other (a security review on
    2026-12-28); only Halo's own record (`~/.halo/mcp-approvals.json`) is keyed by the entry's content and its folder;
    a name in `enabledMcpjsonServers`, or `enableAllProjectMcpServers`, approves before any hash is compared
    (`halo_harness/mcp/manager.py`). A probe of that code on 2026-12-28: an entry approved in Halo went back to
    waiting after its command was changed, and an entry approved by name stayed approved with the changed command. No
    real server was started.
  - Corrected 2026-12-28, in 3.6.0.46.
- **`SECURITY.md:30`**
  - Was: "untrusted folder, as are a project team template's `mode` and allow rules)."
  - Now: Added after it, nothing removed: "Since 3.6.0.46 an untrusted folder's `enabledPlugins` may only switch a
    plugin off: its `true` entries and its list form are dropped."
  - The evidence: 3.6.0.46: `halo_harness/config/settings.py` drops `enabledPlugins` from an untrusted project or
    local layer and keeps only its `false` entries (`_TRUST_GATED_TOP_KEYS`, `_plugin_offs`); `halo doctor --mcp deep`
    now reads the folder's trust as a session does (`halo_harness/doctor.py`, `halo_harness/mcp/doctor_deep.py`). A
    probe of `resolve_settings` on 2026-12-28 with made-up settings showed it. Not run on Linux or macOS.
  - Corrected 2026-12-28, in 3.6.0.46.
- **`SECURITY.md:30`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "A project folder's own git config when Halo runs git by itself
    (3.6.0.46): the session's environment block and project details, the shadow around each Bash command, a worktree
    for `-w` or `isolation: worktree`, `/review`, a workflow's check for changes, an outcome's line counts and the
    branch in the terminal's status bar. Halo turns off `core.fsmonitor`, `log.showSignature` and git's transports for
    that git, so it fetches nothing (a filter program your own git config names, such as Git LFS, still runs). In a
    folder you have not trusted ([docs/CONFIG.md](CONFIG.md#settingsjson-precedence)) it also runs none of the filters
    and diff converters (`textconv`) that the folder's own git config names, nor those of its submodules (the ones its
    index records, listed in `.gitmodules` or not), nor the hooks in its `.git/hooks` or in a hooks folder its config
    chose. A trusted folder keeps them, and so does a worktree that `git worktree add` made of a trusted repository.
    Try it's throwaway copy (an agent's or a workflow's) is made the same way in a folder you have not trusted, and
    with plain git in one you trusted. The update check runs `git ls-remote` in an empty folder of Halo's own
    (`~/.halo/run/git-empty`), outside any repository. Less of this applies with an older git
    ([docs/KNOWN-LIMITS.md](KNOWN-LIMITS.md#security))."
  - The evidence: 3.6.0.46 adds `halo_harness/git_own.py`; the environment block (`agent/prompt.py`), the shadow
    (`shadow.py`), `worktree.py`, `agent/subagent.py`, `review/target.py` and `review/fix.py`,
    `remote/session_identity.py`, `workflows/square_run.py`, `outcomes/evidence.py` and the status bar (`tui/app.py`)
    take their git argv and environment from it, Try it (`crew/trial_run.py`) does in a folder that is not trusted,
    and `update.py` runs the ls-remote in `<halo home>/run/git-empty`. Pinned by `tests/test_security_round6b.py`,
    `tests/test_security_round7_owngit.py`, `tests/test_security_round7_submodules.py`,
    `tests/test_security_round7_worktree.py` and `tests/test_update.py`. Run on Windows with git 2.45.1; not run on
    macOS.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`SECURITY.md:44-45`**
  - Was: "A pack you grant `studio-script`, `studio-routes`, `doctor`, `services`, `hooks` or `cli:<verb>`: its code
    runs with your power (inside Studio's page as Studio, or inside halo with your rights and Halo's keys)."
  - Now: "A pack you grant `studio-script`, `studio-routes`, `doctor`, `services`, `hooks`, `setup-check` (3.6.0.46)
    or `cli:<verb>`: its code runs with your power (inside Studio's page as Studio, or inside halo with your rights
    and Halo's keys)."
  - The evidence: 3.6.0.46 adds `setup-check` to the grants that run a pack's code and need the explicit yes for a
    pack Halo does not ship (`halo_harness/packs/grants.py` `POWER`, `WHAT`); pinned by
    `tests/test_setup_packs_api.py`. The line after it ("one line, and a pack Halo does not ship gets one only on your
    explicit yes") stays as it is and holds for the new grant.
  - Corrected 2026-12-28, in 3.6.0.46.
- **`SECURITY.md:46`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- A `.mcp.json` entry that is approved by name: a name in
    `enabledMcpjsonServers`, or `enableAllProjectMcpServers` (in the folder's own entry in `~/.claude.json`, or in a
    settings file in a trusted folder), approves whatever command the entry of that name holds, also after the entry
    was edited, for example by a `git pull`. To be asked again after every change, take the name off that list and
    approve the server in Halo (`/mcp`)."
  - The evidence: Read in the code at tag `v3.6.0.45` by two readers, one after the other (a security review on
    2026-12-28); only Halo's own record (`~/.halo/mcp-approvals.json`) is keyed by the entry's content and its folder;
    a name in `enabledMcpjsonServers`, or `enableAllProjectMcpServers`, approves before any hash is compared
    (`halo_harness/mcp/manager.py`). A probe of that code on 2026-12-28: an entry approved in Halo went back to
    waiting after its command was changed, and an entry approved by name stayed approved with the changed command. No
    real server was started.
  - Corrected 2026-12-28, in 3.6.0.46.
- **`SECURITY.md:46`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- A fetch of an address on this computer or on your network:
    WebFetch and the Browser tool check an address's scheme, not where it leads
    ([docs/KNOWN-LIMITS.md](KNOWN-LIMITS.md#security))."
  - The evidence: Read in the code at tag `v3.6.0.45` by two readers, one after the other (a security review on
    2026-12-28); WebFetch checks the scheme and offline mode before it connects and has no check of the address
    (`halo_harness/tools/webfetch.py`). Not run against such an address.
  - Corrected 2026-12-28, in 3.6.0.46.
- **`SECURITY.md:46`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- A release that was replaced at its source: an install or an update
    from git is compared with no checksum and no signature, Halo's tags are not signed, and the tool that builds the
    package is not pinned ([docs/KNOWN-LIMITS.md](KNOWN-LIMITS.md#security))."
  - The evidence: Read in the code at tag `v3.6.0.45` by two readers, one after the other (a security review on
    2026-12-28); `halo update` reads only the list of a release's files (`halo_harness/update.py` `tag_checksums`),
    the installers have no such step, `git cat-file -p v3.6.0.45` shows a tag with no signature, and `pyproject.toml`
    asks for `setuptools>=68` with no pin.
  - Corrected 2026-12-28, in 3.6.0.46.
- **`SECURITY.md:70-71`**
  - Was: "Studio listens on this machine only (loopback). Three things listen on the network, and each only after you
    start it:"
  - Now: "Studio listens on this machine only (loopback). Four things listen on the network, and each only after you
    start it:"
  - The evidence: Read in the code at tag `v3.6.0.45` by two readers, one after the other (a security review on
    2026-12-28); the pool's controller (`halo local serve --pool <model>`, the Pool page's Warm) starts llama-server
    on this machine's LAN address (`halo_harness/local_pool/launch.py`), which the list did not count; docs/POOL.md
    said so already.
  - Corrected 2026-12-28, in 3.6.0.46.
- **`SECURITY.md:84-85`**
  - Was: "4. **`halo local serve --runtime <engine> --lan`** serves one model on every address, behind a key Halo
    makes; without `--lan` it serves loopback only."
  - Now: Added after it, nothing removed: "The key, the prompts and the replies travel as plain HTTP, and so does the
    host's list that hands the key to paired peers when `halo host` runs without TLS: someone who can watch this
    network's traffic can read them and then use the server. A trusted network only. 5. **The pool's controller**
    (`halo local serve --pool <model>`, the Pool page's Warm) runs llama-server on this machine's LAN address, behind
    a key Halo makes at each Warm; `halo pool stop` stops it. Its key, prompts and replies travel as plain HTTP too. A
    llama.cpp, MLX or FreeToken server that Halo starts without `--lan` (`halo local serve`, a model served from the
    Local page) listens on this machine only and has no key: other programs and other accounts on this machine can
    send it prompts, and so can a web page in your browser where the browser lets pages reach this machine's own
    addresses. What such a page can read back depends on the server's build and was not checked. Stop the server when
    you are not using it (`halo local stop <id>`)."
  - The evidence: Read in the code at tag `v3.6.0.45` by two readers, one after the other (a security review on
    2026-12-28); the servers Halo binds to the network are given `http://` addresses
    (`halo_harness/local_pool/launch.py`, `halo_harness/engines/launch.py`, `halo_harness/engines/peer.py`), and a
    host without the optional `cryptography` package, or with `--no-tls`, sends its list of servers signed and not
    encrypted; llama-server, mlx_lm.server and FreeToken get no key argument when they are started for this machine
    only (`halo_harness/providers/local_server_cmd.py`, `halo_harness/providers/local_runtime.py`,
    `halo_harness/engines/descriptors.py`). Nothing was run: no traffic was watched, and no page was pointed at such a
    server.
  - Corrected 2026-12-28, in 3.6.0.46.
- **`SECURITY.md:112`**
  - Was: "| Session transcripts, edit snapshots, logs | `~/.halo/sessions/`, `bridge.log` | currently follow your
    umask (often group/world readable); tightening is tracked in the review |"
  - Now: "| Session transcripts, edit snapshots, logs | `~/.halo/sessions/`, `bridge.log` | your account, root. Linux
    and macOS: Halo makes these files 0600 and their folders 0700; each `halo` start and each `halo -p` run sets
    `~/.halo` to 0700, the first one also takes other accounts' access from everything already in it, and `halo
    doctor` does that again. Windows: they keep your profile folder's permissions | and, as a new row after it: | A
    kept job's environment, provider keys included (Windows only, and only when Halo runs inside a job object that
    keeps its children: `halo --bg`, `halo host serve`, a server started with `--keep`) |
    `%TEMP%\halo-kept-*\spec.json`, for the seconds the start takes; the helper deletes it when it has read it. One
    left by a Halo that was ended during the start is removed by the next such start once it is ten minutes old |
    whoever can read your temp folder: by default your account and administrators |"
  - The evidence: Read in the code at tag `v3.6.0.45` by two readers, one after the other (a security review on
    2026-12-28); the row said less than the code does (`halo_harness/privateio.py` `tighten_state_tree`, called at
    each terminal start, each print-mode run and by `halo doctor`; `halo_harness/agent/log.py`), and the table had no
    row for the file a kept start writes on Windows (`halo_harness/closing.py` `start_outside_job`: the job's whole
    environment goes into `spec.json` in a new folder of the temp folder, the helper renames and deletes it, and
    folders older than ten minutes are removed by the next such start). Neither was run for this entry.
  - Corrected 2026-12-28, in 3.6.0.46.
- **`SECURITY.md:126`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "A review of v3.6.0.45 (2026-12-28), with GitHub's code scanning
    switched on that day, found 7 high and 8 medium faults and 21 low ones. Each high and medium finding of a reviewer
    was confirmed by a second reader who was told to refute it; one medium fault is a code scanning alert, read in the
    code. 3.6.0.46 fixes the fifteen and eleven of the low ones; the other ten low ones are written down on
    [docs/KNOWN-LIMITS.md](KNOWN-LIMITS.md#security). A second review then tried to get past the joined fixes: for six
    areas by running attempts against the code, for three (which git commands count as ones that only read, the git
    Halo runs by itself, and the approval of a project's MCP servers) by reading the code and calling its deciding
    functions directly. It found ways around several of the fixes and like faults beside them. What of that is fixed
    is in the lines below; what is left is on the limits page. The fixes made after that second review were not
    reviewed again: each came with a test written before it. Reading their results, and comparing Halo's decisions for
    made-up Bash lines with 3.6.0.45's, led to more fixes of the same kind, each with a test written before it and
    none reviewed again: what an allow rule covers in a Bash line, where a Bash command writes when Halo cannot place
    the target, and `git remote -v` before a subcommand. After those came, in the same way: what an allow rule covers
    in a PowerShell line, the rule the ask card saves, which commands of a PowerShell line a deny, ask, Read or Edit
    rule meets, and a method call in a PowerShell command's arguments. The PowerShell readings were held against the
    parser of Windows PowerShell 5.1 only. On this version's code the comparison covers 60,134 made-up Bash texts
    (three seeds), each holding one `touch` and decided nine times by both versions: under a deny rule
    `Bash(touch:*)`, under no rule and under an allow rule `Bash(echo:*)`, in `default`, `plan` and `auto`. 219 of the
    texts are decided more loosely than in 3.6.0.45 in at least one of the nine, and 24,937 others more strictly; run
    in bash 5.2 on Windows (Git Bash) and on Linux, none of the 219 ran its `touch`. A list of everyday lines (219
    Bash, 64 PowerShell) is decided as in 3.6.0.45 except four of the PowerShell lines, each a pipeline under an allow
    rule for its first command only. Each line is what 3.6.0.46 does; what 3.6.0.45 did is in
    [CHANGELOG.md](../CHANGELOG.md). A line ends with the test modules that hold it, where it names any."
  - The evidence: Each line says what the code of 3.6.0.46 does and was checked against that code on 2026-12-29: by
    the writer of its area in the docs pass, and by the coordinator for the lines on `enabledMcpjsonServers`, on a new
    `~/.claude.json` and on the ripgrep install (`halo_harness/mcp/manager.py`, `halo_harness/mcp_cli.py`,
    `halo_harness/linux_fixes.py`). The counts are those of the security review of 2026-12-28 and of the review of the
    joined fixes; their records are kept private. The words on how the second review read its three other areas were
    written again on 2026-12-30, after a reading of the pages made before this release's tag: that review's own rules
    and reports say the code was read and its deciding functions called directly.
  - Corrected 2026-12-30, in 3.6.0.46.
- **`SECURITY.md:126`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "**Rules, and how Halo reads a shell line.** A Bash line is cut into
    its commands as bash cuts it: a stray `{`, a `{` inside a word, a `$'..'` quote or an apostrophe in a `#` comment
    no longer hides the commands after it, and a command word split by a backslash and a line break, or written right
    after a backquote, meets deny and ask rules as the command bash runs (`tests/test_security_round7_reader.py`). A
    PowerShell command word written with PowerShell's escape character or with quotes inside it (``R`emove-Item``,
    `G"et"-Content`, `r'm'`) is read as PowerShell reads it, and a command in a double-quoted string's `$( )`, or
    behind curly quotes or a comment, is held against the same deny, ask, Read and Edit rules
    (`tests/test_security_round7_powershell.py`). `git ls-remote --upload-pack` and `--exec`, `git grep
    --open-files-in-pager` abbreviated or as `O` in a word of short flags, and `git stash list` or `show` with
    `--output=`, `--ext-diff` or `-O` no longer count as commands that only read
    (`tests/test_security_round7_git.py`). `git reflog expire`, `delete` and `drop`, and `gh auth status -t` and
    `--show-token`, no longer count as commands that only read (`tests/test_security_round7_git.py`). A path in a Bash
    command is read as the shell opens it: `~name/x`, and on Windows Git Bash's `/c/x`, `/cygdrive/c/x`,
    `/proc/cygdrive/c/x`, `/proc/self/root/c/x`, `/tmp/../c/x` and a `..` climb that reaches Git Bash's own `/`;
    `~-/x`, `~1/x` and a reader's relative word after a `cd` Halo cannot follow meet every Read rule, a glob Halo
    cannot list as bash does is held by the folder before its pattern, and a `//c/x/**` rule is one for `C:/x/**`
    (`tests/test_security_round7_paths.py`). A Browser open, read or screenshot of a `file:` address is also decided
    as a Read of that file, the stricter answer winning (on Windows after its `%` escapes are decoded; one Halo cannot
    place as a path of this computer is refused by any Read deny rule and asked about under a Read ask rule); another
    scheme than http, https and `file:` is decided as a change; a `domain:` rule matches http and https addresses
    only, none with a `\` in its host part (`tests/test_browser_tool.py`, `tests/test_security_round7_paths.py`). No
    git command counts as one that only reads in a repository whose own config names a program or includes another
    file, or whose hooks folder holds `post-index-change`, nor after a `cd` Halo cannot follow, after `BROWSER=`,
    `GH_CONFIG_DIR=`, `XDG_CONFIG_HOME=` and four other such words (gh commands too), or with a `$'..'` quote (gh and
    find too); `git ls-remote` and `git remote show` without `-n` do not where the config sets a key git uses only to
    reach a remote, and in a partial clone no git command does; in acceptEdits an edit under `.git`, and a `cp`, `mv`,
    `rm`, `touch`, `mkdir` or `rmdir` into it, is asked (`tests/test_security_round7_git.py`,
    `tests/test_review3_c4.py`). An allow rule allows a Bash line only when every command of it is allowed by an allow
    rule or only reads: the commands inside `$( )`, backquotes and `<( )`, in the text of an unquoted here-document
    and on the line after a here-document's end word too; a bare `Bash` rule, `auto` and `bypassPermissions` decide as
    before (`tests/test_security_round7_reader.py`, `tests/test_security_round4.py`). A deny or ask rule meets a
    command after a `case` pattern's `)` inside `$( )` and one on the lines after an array that opens a here-document
    (`tests/test_security_round7_reader.py`). A Bash write target that still holds a `$VAR` Halo cannot resolve, a `$(
    )` or a backquote meets every Edit deny rule and, for a workflow run's command consent, every Edit ask rule; a
    write target with glob characters is expanded, and each file it names is held against your Edit rules
    (`tests/test_security_round7_paths.py`). `git remote -v` or `--verbose` followed by a subcommand is read as that
    subcommand: `git remote -v set-url`, `add`, `remove`, `rename`, `prune` and `update` do not count as commands that
    only read (`tests/test_security_round7_git.py`). An allow rule allows a PowerShell line only when every command of
    it is allowed by an allow rule or is an expression that runs no command: each statement and pipeline element, and
    the commands inside `( )`, `$( )`, `@( )`, a script block and a double-quoted string's `$( )`; a line Halo cannot
    read for this is asked. An exact rule that names the whole line and a bare `PowerShell` rule allow as in 3.6.0.45;
    a rule with a `*` of its own is held against each command (`tests/test_security_round7_powershell.py`). A deny or
    ask rule on a PowerShell command, and the Read and Edit path rules, meet each command PowerShell runs as a
    statement of its own (after a keyword's block or condition, a lone carriage return, a line with `--%`) and the
    command an assignment, a hashtable entry, a `foreach` or a `return`, `throw` or `exit` runs
    (`tests/test_security_round7_powershell.py`). An allow rule for a PowerShell command does not cover a method call
    in the command's arguments: such a line is asked (`tests/test_security_round7_powershell.py`). The ask card's
    "Yes, always" saves a rule for every command of the line that needs one, and for a PowerShell line that cmdlet
    rules cannot cover one exact rule where the card can save it; an exact rule for a whole Bash line of one command
    allows it as in 3.6.0.45 (`tests/test_security_round7_reader.py`, `tests/test_security_round7_powershell.py`)."
  - The evidence: Each line says what the code of 3.6.0.46 does and was checked against that code on 2026-12-29: by
    the writer of its area in the docs pass, and by the coordinator for the lines on `enabledMcpjsonServers`, on a new
    `~/.claude.json` and on the ripgrep install (`halo_harness/mcp/manager.py`, `halo_harness/mcp_cli.py`,
    `halo_harness/linux_fixes.py`). The counts are those of the security review of 2026-12-28 and of the review of the
    joined fixes; their records are kept private.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`SECURITY.md:126`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "**The git Halo runs by itself, and worktrees.** The update check's
    `git ls-remote` runs in an empty folder of Halo's own with GIT_CEILING_DIRECTORIES at its parent, so the working
    folder's git config no longer applies to it (`tests/test_update.py`). Halo's own git in the project folder
    (environment block, Bash shadow, worktrees for `-w` and `isolation: worktree`, /review, a session's project
    details, a workflow's change check, outcome line counts, the status bar's branch) runs with `core.fsmonitor`,
    `log.showSignature` and git's transports off; in a folder you have not trusted it also runs none of the folder's
    own filters, diff converters or hooks (`tests/test_security_round6b.py`). Try it's throwaway copy, in a folder you
    have not trusted, is made and removed with the same git as Halo's other worktrees, so the folder's fsmonitor,
    filters and `post-checkout` hook do not run (`tests/test_security_round7_owngit.py`). Halo's own git takes a
    folder's submodules from its index's gitlinks, not only from `.gitmodules`; past 64 submodules or after a failed
    read its status and diff go into none of them, a diff gets `--submodule=short` where a converter is named, and
    when the folder's own config cannot be read the call is not made (`tests/test_security_round7_submodules.py`). A
    folder counts as a worktree of a trusted repository (for the settings' MCP name list and for Halo's own git) only
    when its record sits in that repository's `.git/worktrees` and names its `.git` file; a record the folder carries
    itself, or a `.git` that is a link, does not count (`tests/test_security_round7_worktree.py`). The MCP deep dive
    (`halo doctor --mcp deep`, `/mcp` D and A) builds its probe with the folder's trust, so a `.mcp.json` server's
    `headersHelper` is not run in a folder you have not trusted (`tests/test_security_round7_worktree.py`)."
  - The evidence: Each line says what the code of 3.6.0.46 does and was checked against that code on 2026-12-29: by
    the writer of its area in the docs pass, and by the coordinator for the lines on `enabledMcpjsonServers`, on a new
    `~/.claude.json` and on the ripgrep install (`halo_harness/mcp/manager.py`, `halo_harness/mcp_cli.py`,
    `halo_harness/linux_fixes.py`). The counts are those of the security review of 2026-12-28 and of the review of the
    joined fixes; their records are kept private.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`SECURITY.md:126`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "**Commands and skills.** A typed `/command` or `/skill` is expanded
    once: a `` !`cmd` `` in what its own pre-run commands printed, or in an MCP prompt's text, goes to the model as
    text and is not run. A project's `.claude/commands` command or a plugin's, in a folder you have not trusted, gets
    no grant from its `allowed-tools`, and its pre-run commands are decided like any Bash call; your own
    `~/.claude/commands` keep theirs. The model's `Skill` call to an untrusted skill shows every pre-run command on
    its card, read-only ones too, in default, acceptEdits and plan mode, and dontAsk refuses it; the commands are
    found before any `${CLAUDE_...}` value is filled in. A running pack's skills and prompt commands get the `Bash`,
    `BashOutput`, `PowerShell` and `TaskStop` entries of their `allowed-tools` only while the pack holds the `bash`
    grant, and in a folder you have not trusted none of their entries. A project's skill that is a link to one of
    yours counts as the project's, and a skill of a parent folder's `.claude/skills` needs that folder trusted too
    (`tests/test_security_round7_skills.py`). A `${CLAUDE_...}` value holding anything but letters, digits, spaces and
    `_ . / : @ % + = , ~ -` is not filled into a pre-run command, which then does not run; a plugin's folder path like
    that reaches a shell hook through `CLAUDE_PLUGIN_ROOT`, not its command text
    (`tests/test_security_round7_skills.py`)."
  - The evidence: Each line says what the code of 3.6.0.46 does and was checked against that code on 2026-12-29: by
    the writer of its area in the docs pass, and by the coordinator for the lines on `enabledMcpjsonServers`, on a new
    `~/.claude.json` and on the ripgrep install (`halo_harness/mcp/manager.py`, `halo_harness/mcp_cli.py`,
    `halo_harness/linux_fixes.py`). The counts are those of the security review of 2026-12-28 and of the review of the
    joined fixes; their records are kept private.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`SECURITY.md:126`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "**Packs, plugins, settings and MCP servers.** A Setup check of a
    pack Halo does not ship runs its program only once you grant `setup-check` (naming it, or the explicit yes of
    `--grant-all`); before, enabling the pack was enough. `halo pack test`, a command for a pack's author, still runs
    it without the grant ([docs/KNOWN-LIMITS.md](KNOWN-LIMITS.md#security)). A repo's `.halo/packs/<id>` is not used
    in place of a pack of yours that you enabled; doctor names the repo's copy as not used. In a folder you have not
    trusted, the repo's `enabledPlugins` may only switch a plugin off (its `true` entries and its list form are
    dropped), and `halo doctor --mcp deep` and `halo worktree rm` read the folder's trust as a session does
    (`tests/test_security_round7_settings.py`). A Claude Code plugin's or a pack's MCP server reached by a url expands
    `${VAR}` without the provider keys Halo knows and without the variables named in Halo's key file. `halo mcp list`
    and `halo mcp get` show as `<redacted>`, in a stdio server's args, the value after a flag whose name ends in a
    secret word (camelCase and `/flag` spellings included; not a value that is an arg of its own and starts with `-`),
    the value of an `-e`/`--env NAME=value` pair, each value in a url's query or fragment, the value (8 characters or
    more) of a secret-named variable of the environment Halo runs with and the key shapes Halo knows
    (`tests/test_security_round7_settings.py`). Any other arg prints as written, a value after `-t` for one
    ([docs/KNOWN-LIMITS.md](KNOWN-LIMITS.md#security)). A settings file's `enabledMcpjsonServers` and
    `enableAllProjectMcpServers` approve a project's `.mcp.json` server only in a folder you have trusted or in a git
    worktree of a trusted repository; `halo mcp list`, `get`, `test` and `fix`, `halo doctor --mcp deep` and `D` and
    `A` in `/mcp` read the folder's trust and start no server that waits for approval
    (`tests/test_security_round6g.py`). `halo mcp add` creates a new `~/.claude.json` readable by its owner only on
    Linux and macOS; an existing file keeps its mode (`tests/test_security_round6f.py`). `halo recall` reads a
    folder's settings with the folder's trust, as a session does: in a folder you have not trusted, the
    `autoMemoryDirectory` of its `.claude/settings.local.json` is not taken
    (`tests/test_security_round7_settings.py`)."
  - The evidence: Each line says what the code of 3.6.0.46 does and was checked against that code on 2026-12-29: by
    the writer of its area in the docs pass, and by the coordinator for the lines on `enabledMcpjsonServers`, on a new
    `~/.claude.json` and on the ripgrep install (`halo_harness/mcp/manager.py`, `halo_harness/mcp_cli.py`,
    `halo_harness/linux_fixes.py`). The counts are those of the security review of 2026-12-28 and of the review of the
    joined fixes; their records are kept private. The lines on `halo pack test` and on `halo mcp list` were written
    again on 2026-12-30, after a reading of the pages made before this release's tag, and checked against the code
    then (`halo_harness/packs/test_run_proc.py`; `halo_harness/mcp_cli.py`, `shown_args`: `--token-file tf.txt` and a
    seven-character value of a secret-named variable print as written). The words on a value that starts with `-` were
    added that day too: asked of the same code, after `--token` an arg `-x` prints as written (`shown_args` reads an
    arg that starts with `-` as a flag), and `--token=-x` shows as `--token=<redacted>`.
  - Corrected 2026-12-30, in 3.6.0.46.
- **`SECURITY.md:126`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "**Search, downloads and Studio's pages.** Grep's built-in search
    reads a file only when its real place, after links and Windows junctions, is the searched folder or a working
    folder, and ripgrep is started with `--no-follow`, so a `--follow` in your ripgrep config does not apply
    (`tests/test_tools_glob_grep.py`, `tests/test_security_round7_fetch.py`). Studio's page route answers 404 before
    any lookup for a file name with a backslash, a colon or a NUL, and a pack's Setup note named as another drive or a
    share is shown empty without being looked up (`tests/test_studio_dist.py`, `tests/test_setup_packs_api.py`). The
    `halo mcp login` error for a token answer without an `access_token` gives only the answer's `error`,
    `error_description` and key names, not the answer itself (`tests/test_mcp_oauth.py`). On a Python without
    tarfile's `filter=`, each member of a llama.cpp archive is checked before it is written, and on every Python a
    hard link to a symlink fails the unpack: a member that would end up outside the runtime folder, a name with a root
    or a drive, or anything other than a file, a folder or a link fails too (`tests/test_local_runtime_fetch.py`,
    `tests/test_security_round7_fetch.py`). The Linux ripgrep download and the llama.cpp runtime download stay in
    their own temporary folder whatever the release asset's name says, and the download check takes only a sha256 or
    sha512 digest (`tests/test_security_round7_fetch.py`). The Linux ripgrep install keeps the download only when it
    matches the sha256 GitHub lists for that file, and removes an `rg` that does not run
    (`tests/test_security_round6f.py`)."
  - The evidence: Each line says what the code of 3.6.0.46 does and was checked against that code on 2026-12-29: by
    the writer of its area in the docs pass, and by the coordinator for the lines on `enabledMcpjsonServers`, on a new
    `~/.claude.json` and on the ripgrep install (`halo_harness/mcp/manager.py`, `halo_harness/mcp_cli.py`,
    `halo_harness/linux_fixes.py`). The counts are those of the security review of 2026-12-28 and of the review of the
    joined fixes; their records are kept private.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/ARCHITECTURE-permissions.md:20-22`**
  - Was: "After your deny and ask rules (as for every call, below), `auto` and `bypassPermissions` allow it, `plan`
    refuses it (an allow rule of yours does not change that), an allow rule of yours allows it, and else it is
    "Everything else" in the table below: asked in `default` and `acceptEdits`, refused in `dontAsk`."
  - Now: "After your deny and ask rules (as for every call, below), `auto` and `bypassPermissions` allow it, `plan`
    refuses it (an allow rule of yours does not change that), an allow rule of yours allows it (since 3.6.0.46 a line
    of more than one command only when each of its commands is allowed by an allow rule of yours or is an expression
    that runs no command: [ARCHITECTURE-shell.md](ARCHITECTURE-shell.md#what-an-allow-rule-covers)), and else it is
    "Everything else" in the table below: asked in `default` and `acceptEdits`, refused in `dontAsk`."
  - The evidence: Run through `PermissionEngine.decide` at 3.6.0.46's joined code and at tag `v3.6.0.45` in scratch
    folders, no shell started: under `PowerShell(Get-ChildItem:*)` alone, `Get-ChildItem -Recurse -Filter *.py` is
    allowed in default, acceptEdits and dontAsk at both, and `Get-ChildItem | Remove-Item -Recurse` is asked in
    default and acceptEdits and refused in dontAsk (the tag allowed it) and allowed once `PowerShell(Remove-Item:*)`
    is there too; `plan` refuses and `auto` and `bypassPermissions` allow both lines at both
    (`halo_harness/permissions.py` `_decide_powershell`, `powershell_allow_matches`; `halo_harness/perm_ps_allow.py`).
    Pinned by `tests/test_security_round7_powershell.py`. On Windows; the tests named ran on Linux too.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/ARCHITECTURE-permissions.md:22`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "**How Halo reads a shell line (3.6.0.46).**
    [ARCHITECTURE-shell.md](ARCHITECTURE-shell.md) says what Halo reads in a Bash or PowerShell line for your rules,
    its commands and its paths, what an allow rule covers there, and which git and gh commands count as ones that only
    read. Since 3.6.0.46, in `acceptEdits` an Edit, Write or NotebookEdit under a `.git` folder, and a `cp`, `mv`,
    `rm`, `touch`, `mkdir` or `rmdir` into one, is asked."
  - The evidence: Run through `PermissionEngine.decide` at 3.6.0.46's joined code and at tag `v3.6.0.45`
    (`halo_harness/permissions.py` `_in_git_folder`): in acceptEdits an Edit of `.git/config`, a Write and a
    NotebookEdit under `.git`, and `cp`, `mv`, `rm`, `touch`, `mkdir` and `rmdir` into `.git` are asked (the tag
    allowed them); `mkdir x` stays allowed. The rest of what the paragraph names is on the new part page
    `docs/ARCHITECTURE-shell.md`. On Windows only; not run on Linux or macOS.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/ARCHITECTURE-permissions.md:99-100`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "**Grep and links (3.6.0.46).** Grep is rated by the folder it
    searches. Its built-in search (used when `rg` is not on PATH) reads a file it finds there only when the file's
    real place, links and Windows junctions followed, is that folder or a working folder: a file link or a junction
    that leads elsewhere is skipped, with no card and no denial, and one that stays inside is searched. Before
    3.6.0.46 it read what such a link or junction led to, wherever that was. To search a file outside, give its path,
    or the link's, as Grep's `path`: that is a read outside the working folders. With `rg` on PATH ripgrep does the
    walk; that, and what Glob still lists, is in [KNOWN-LIMITS.md](KNOWN-LIMITS.md#security)."
  - The evidence: Read in `halo_harness/tools/grep_tool.py` (`_iter_files`, `_real_inside`; the ripgrep branch passes
    `--no-follow` since round two and no `--no-config`) and run: on Windows (Python 3.11, no `rg`) a file link and a
    junction out of the project were skipped and a file link and a junction inside were searched; on Windows with
    ripgrep 15.0.0 on PATH and a ripgrep config holding `--follow`, no linked file came back, inside or out. Pinned by
    `tests/test_tools_glob_grep.py` and `tests/test_security_round7_fetch.py`. Not run on macOS.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/ARCHITECTURE-permissions.md:128-135`**
  - Was: "Rule grammar (`parse_rule`) matches Claude Code's own exactly: `Tool` (bare, the whole tool),
    `Tool(content)` (exact/prefix/glob string, or a `path` value for a path-taking tool, or `domain:` for WebFetch),
    `Bash(cmd:*)`-style glob content with real shell-segment-aware matching (a read-only allowlist recognizes common
    git/gh read subcommands so `git status`/`git log`/etc. never need an explicit rule),
    `mcp__server`/`mcp__server__tool`/`mcp__server__*`, `Agent(subagent_type)`, `Skill(name)`, and a deny/ask-only
    `Tool(param:value)` form."
  - Now: "Rule grammar (`parse_rule`) matches Claude Code's own exactly: `Tool` (bare, the whole tool),
    `Tool(content)` (exact/prefix/glob string, or a `path` value for a path-taking tool, or `domain:` for WebFetch),
    `Bash(cmd:*)`-style glob content with real shell-segment-aware matching (a read-only allowlist recognizes common
    git/gh read subcommands so `git status`/`git log`/etc. need no explicit rule, except, since 3.6.0.46, in the cases
    [ARCHITECTURE-shell.md](ARCHITECTURE-shell.md#the-git-and-gh-commands-that-only-read) names),
    `mcp__server`/`mcp__server__tool`/`mcp__server__*`, `Agent(subagent_type)`, `Skill(name)`, and a deny/ask-only
    `Tool(param:value)` form."
  - The evidence: Run through `PermissionEngine.decide` at the joined commit `c4bb2a92` and at tag `v3.6.0.45` in
    scratch repositories (`halo_harness/permissions.py` `_git_runs_repo_program`, `halo_harness/perm_gitconfig.py`):
    with a local filter driver, as `git lfs install --local` writes, `git status` is asked in default and allowed with
    `Bash(git status:*)` outside plan; the tag allowed it with no rule. Pinned by `tests/test_review3_c4.py` and
    `tests/test_security_round7_git.py`, not run for this entry. On Windows only; not run on Linux or macOS.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/ARCHITECTURE.md:53`**
  - Was: "| [Architecture: permissions, hooks and MCP](ARCHITECTURE-permissions.md) | you change permission rules and
    modes, the hooks protocol, or how MCP servers start and cache | What these rules decide, and what they do not ·
    Permissions: grammar, modes, and what "auto" means here · Hooks protocol · MCP: scopes, lazy start, cache, plugin
    servers |"
  - Now: Added after it, nothing removed: "| [Architecture: how Halo reads a shell line](ARCHITECTURE-shell.md) | you
    change how Halo reads a Bash or PowerShell line for your rules, its paths, or its git and gh reads | The commands
    of a Bash line · Paths in a Bash command · A PowerShell command's name · The git and gh commands that only read |"
  - The evidence: `tests/test_docs_map.py` requires every `ARCHITECTURE-*.md` part in `docs/ARCHITECTURE.md`'s table;
    the row's middle column is the part's own opening line. The entry page goes to 58 lines (at most 80).
    test_docs_map 4/4 on a scratch copy of the trial pages with these entries and the new page.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/COMMANDS-health.md:291-293`**
  - Was: "(`--no-verify` skips the check; an unreadable release fails open with a warning, never blocking an
    explicitly requested update on a network blip)."
  - Now: "(`--no-verify` skips the check; when the release cannot be read, offline or rate-limited, nothing is
    installed). The file itself is compared with nothing for an install from git
    ([KNOWN-LIMITS.md](KNOWN-LIMITS.md#security))."
  - The evidence: Read in the code at tag `v3.6.0.45` by two readers, one after the other (a security review on
    2026-12-28); since 3.3.11.0 `halo update` installs nothing when the release's files cannot be read and says so
    (`halo_harness/update_cli.py`: "nothing installed; try again, or `halo update --no-verify` installs without the
    check"); the page still gave the behaviour from before that version.
  - Corrected 2026-12-28, in 3.6.0.46.
- **`docs/COMMANDS-local-servers.md:54-55`**
  - Was: "`--lan` binds every address behind Halo's key, for peers through `halo host`."
  - Now: Added after it, nothing removed: "The key and every request travel as plain HTTP: a trusted network only."
  - The evidence: Read in the code at tag `v3.6.0.45` by two readers, one after the other (a security review on
    2026-12-28); an engine started with `--lan` is given an `http://` address (`halo_harness/engines/launch.py`,
    `halo_harness/engines/peer.py`). No traffic was watched.
  - Corrected 2026-12-28, in 3.6.0.46.
- **`docs/COMMANDS-main-io.md:164-166`**
  - Was: "Open, read, screenshot and close are decided as WebFetch is for the same address (a rule
    `Browser(domain:example.com)` works as `WebFetch(domain:example.com)` does); click, type, key, scroll, back and js
    ask in the default mode."
  - Now: Added after it, nothing removed: "Since 3.6.0.46 an open, read or screenshot of a `file:` address is also
    decided as a Read of that file, and the stricter answer wins: plan mode asks about one outside the working
    folders, a Read deny rule refuses it and a Read ask rule asks, `auto` included. On Windows Halo decodes the
    address's `%` escapes before it reads the drive (`file:///C%3A/x` is `C:\x`), and an address it cannot read as one
    path of this computer (a host other than `localhost`, as in `file://server/share/x`, more slashes than `file:///`,
    or `%2F` or `%5C` in its path) is refused by any Read deny rule, asked about under a Read ask rule, and else
    decided as a Read outside the working folders. An open, read or screenshot of an address with another scheme than
    http, https or `file:` (`javascript:`, `data:`; `about:blank` is a web address) is decided as a change, which plan
    mode refuses, and a `domain:` rule matches http and https addresses only, and none with a `\` in its host part."
  - The evidence: Run through `PermissionEngine.decide` at the joined commit `c4bb2a92` and at tag `v3.6.0.45`, with
    Read deny and ask rules and with none (`halo_harness/permissions.py` `browser_address_kind`,
    `domain_rule_matches`, `_unplaced_read`, the Browser branch of `decide`); pinned by `tests/test_browser_tool.py`
    and `tests/test_security_round7_paths.py`, not run for this entry. No browser was started. On Windows only; not
    run on Linux or macOS.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/COMMANDS-main-io.md:172`**
  - Was: "`halo doctor`'s row `browser` names the browser Halo will use."
  - Now: Added after it, nothing removed: "As root on Linux or macOS Halo starts that browser with `--no-sandbox`
    ([KNOWN-LIMITS.md](KNOWN-LIMITS.md#security))."
  - The evidence: Read in the code at tag `v3.6.0.45` by two readers, one after the other (a security review on
    2026-12-28); `halo_harness/browser_cdp.py` adds `--no-sandbox` to the browser's command line when Halo's user id
    is 0. Not run as root.
  - Corrected 2026-12-28, in 3.6.0.46.
- **`docs/COMMANDS-main-misc.md:259`**
  - Was: "(see `halo worktree`, below) -- `rm` it yourself, or with `halo worktree rm`."
  - Now: Added after it, nothing removed: "Since 3.6.0.46, in a folder you have not trusted, `git worktree add` runs
    none of the folder's own hooks (its `post-checkout`) and filters: a file under such a filter is checked out as the
    commit stores it. A worktree that `git worktree add` made of a trusted repository counts as trusted here. That git
    fetches nothing: in a partial clone whose last commit has files not on this computer yet, no worktree is made
    ([KNOWN-LIMITS.md](KNOWN-LIMITS.md#security))."
  - The evidence: `halo_harness/worktree.py` `_git` (used by `--worktree` and a sub-agent's `isolation: worktree`
    through `create_worktree`) takes its argv from `git_own.command(..., filters=True)`; `git_own.folder` reads a
    worktree whose record sits in a trusted repository's `.git/worktrees` as trusted. Pinned by
    `tests/test_security_round6b.py` and `tests/test_security_round7_worktree.py`. Run on Windows with git 2.45.1; not
    run on macOS.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/COMMANDS-mcp.md:68-69`**
  - Was: "Prints one server's Scope/Status/Type/Command-or-URL/Instructions/Error/Tool count. Exit 1, `No MCP server
    found with name: <name>`, if unconfigured."
  - Now: Added after it, nothing removed: "Since 3.6.0.46 `mcp list` and `mcp get` show these parts of a stdio
    server's args as `<redacted>`: the value after a flag whose name ends in a secret word (`--token X`,
    `--api-key=X`, `--accessToken X`, `--auth`, `--pat`, `--password`, `--pass`, `--cookie`, also written `/token X`),
    the value of an `-e NAME=value` or `--env NAME=value` pair, each value in the query or the fragment of a url in an
    arg (`https://host/mcp?key=<redacted>`), the value (8 characters or more) of an environment variable of Halo's
    whose name ends in such a word, and the key shapes Halo's redaction knows. An arg that holds none of these prints
    as written, for example a value after `-t`, `-k`, `--port`, `--token-file`, `--tokenizer` or `--max-tokens`. An
    arg that starts with `-` is read as a flag, never as the value of the flag before it: after `--token`, an arg
    `-abc` prints."
  - The evidence: 3.6.0.46 adds `shown_args` (`halo_harness/mcp_cli.py`), used by `format_mcp_list_line` and
    `_cmd_get`; round two splits a camelCase name, adds `pass` and `cookie` to `_SECRET_WORDS`, reads a one-part
    `/name` as a flag and masks a url's query and fragment values (`_URL_TAIL`). Pinned by
    `tests/test_security_round7_settings.py`. A probe of `shown_args` on 2026-12-29 with made-up args showed each
    case; `halo mcp list` was not run against a real server. The paragraph was written again on 2026-12-30, after a
    reading of the pages made before this release's tag: asked of the same code, `https://host/mcp?a=1&b=2#c=3&d=4`
    shows as `https://host/mcp?a=<redacted>&b=<redacted>&d=<redacted>` (the fragment's first name goes with the last
    query value) and `https://host/mcp?debug&key=v` as `https://host/mcp?<redacted>&key=<redacted>`, so the words "the
    names kept" came out; and after `--token` an arg `-abc` prints as written, which the last sentence now says.
  - Corrected 2026-12-30, in 3.6.0.46.
- **`docs/COMMANDS-mcp.md:107-108`**
  - Was: "Halo's own approval store only ever tracks approvals (there is no separate "rejected" state to also reset)."
  - Now: Added after it, nothing removed: "An entry approved by a name in `enabledMcpjsonServers`, or by
    `enableAllProjectMcpServers`, is not in that store: it stays approved after a reset; take the name off that list
    (or turn the switch off) to be asked again."
  - The evidence: Read in 3.6.0.46's joined commit: `reset_project_approvals` (`halo_harness/mcp_setup.py`) forgets
    only Halo's own records in `~/.halo/mcp-approvals.json`. `halo_harness/mcp/manager.py` approves an entry whose
    name is in `enabledMcpjsonServers`, or every entry under `enableAllProjectMcpServers`, whatever that store holds.
    Since 3.6.0.46, in a folder you have not trusted, only the folder's own entry in `~/.claude.json` counts. Not run.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/COMMANDS-mcp.md:158-159`**
  - Was: "against any specific vendor's real endpoints, and no vendor is named here or in the code."
  - Now: Added after it, nothing removed: "When the token endpoint answers `halo mcp login` without an `access_token`,
    the error line names the answer's `error` and `error_description` (200 characters of each at most) and the names
    of its keys, and no other value (3.6.0.46; before, it showed the whole answer, a refresh token in it included)."
  - The evidence: Read in `halo_harness/mcp/oauth.py` (`_answer_shape`, used by `run_authorization_flow` and
    `refresh_tokens`) and run: an answer holding `error`, `error_description` and `refresh_token` gave
    `error=invalid_grant; error_description=code expired; keys: error, error_description, refresh_token`. Pinned by
    `tests/test_mcp_oauth.py`. A refresh's error line is not shown to the person (`halo_harness/mcp/manager.py` names
    `halo mcp login` instead), so the page names login only.
  - Corrected 2026-12-28, in 3.6.0.46.
- **`docs/COMMANDS-studio.md:17-18`**
  - Was: "A page whose Studio has gone says "Studio has stopped"
    ([TROUBLESHOOTING.md](TROUBLESHOOTING.md#studio-has-stopped))."
  - Now: Added after it, nothing removed: "Halo takes a Studio to be running when something answers on the port
    `~/.halo/studio.json` names: after a Studio that ended without closing, another program can be what answers
    ([KNOWN-LIMITS.md](KNOWN-LIMITS.md#security))."
  - The evidence: Read in the code at tag `v3.6.0.45` and in 3.6.0.46's joined commit, where it did not change:
    `existing_url` in `halo_harness/studio/launch.py`, which `halo studio` (`halo_harness/studio/server.py`), `--edit`
    (`halo_harness/studio/edit_open.py`) and `halo init` (`halo_harness/init_cli.py`) use, checks only that the port
    `studio.json` names answers. Not run: no other program was put on a dead Studio's port.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/CONFIG.md:62-63`**
  - Was: "for the normalized cwd (this harness's own trust store -- written by a future trust-prompt flow, not yet
    interactive)."
  - Now: Added after it, nothing removed: "Since 3.6.0.46 an untrusted layer's `enabledPlugins` may only switch
    plugins off: its `false` entries are laid over what the layers below it set, and its `true` entries and its list
    form are dropped. Since 3.6.0.46 `halo worktree rm` reads these layers with the trust of the folder it runs in, as
    a session does: in a folder you have not trusted, neither the folder's own `WorktreeRemoved` hook nor that of a
    plugin only its settings switch on runs (before, both ran). Since 3.6.0.46 `halo recall` reads them so too: in a
    folder you have not trusted, the `autoMemoryDirectory` of the folder's `.claude/settings.local.json` is not taken
    (before, it was)."
  - The evidence: 3.6.0.46 adds `enabledPlugins` to the keys an untrusted project or local layer loses and lays that
    layer's `false` entries back over the lower layers' value (`halo_harness/config/settings.py`
    `_TRUST_GATED_TOP_KEYS`, `_plugin_offs`); round two has `halo_harness/worktree_cli.py` `_fire_worktree_removed`
    call `resolve_settings(cwd, trusted=is_trusted(cwd, load_claude_json()))`, and round three has
    `halo_harness/recall.py` `_memory_sources` do the same. Pinned by `tests/test_security_round7_settings.py` (an
    untrusted repo's own hook and its plugin's hook stay off; a trusted repo's run; recall's sources). For recall, run
    in scratch homes at 3.6.0.46's joined code and at tag `v3.6.0.45`: an untrusted folder's
    `.claude/settings.local.json` that names another folder as `autoMemoryDirectory` puts that folder's topic file
    among recall's sources at the tag and not at the joined code; a trusted folder's, and your own user settings', do
    at both. On Windows.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/CONFIG.md:191-193`**
  - Was: "a server there needs first-time approval (`enabledMcpjsonServers`/`enableAllProjectMcpServers` in
    `~/.claude.json` or user settings, or a print-mode run in a trusted folder,"
  - Now: "a server there needs first-time approval (`enabledMcpjsonServers`/`enableAllProjectMcpServers` in the
    folder's own entry in `~/.claude.json`, or, in a trusted folder or a git worktree of a trusted repo only, in a
    settings file (yours, a `--settings` file, managed policy), or a print-mode run in a trusted folder,"
  - The evidence: 3.6.0.46 changes this (`halo_harness/mcp/manager.py`, `halo_harness/mcp_cli.py`,
    `halo_harness/doctor.py`, `halo_harness/mcp/doctor_deep.py`, `halo_harness/controller.py`,
    `halo_harness/config/claude_json.py`). Its tests (`tests/test_security_round6g.py`) fail on 3.6.0.45's code, where
    an entry in a folder that was not trusted was approved by a name in the user's settings and then started by a
    session, by `halo mcp list`, `get` and `test`, by `halo doctor --mcp deep` and by `/mcp`'s diagnose keys. A second
    reviewer ran 34 set-ups against the first fix and found four ways still open; they are closed and tested. Run on
    Windows and Linux with made-up entries whose programs do not exist: no real server was started. Not run on macOS.
  - Corrected 2026-12-28, in 3.6.0.46.
- **`docs/CONFIG.md:195-197`**
  - Was: "A repo's own settings cannot approve its servers, and `-p` in an untrusted folder does not auto-approve
    them."
  - Now: Added after it, nothing removed: "Since 3.6.0.46 the two settings keys approve nothing in a folder you have
    not trusted, so a cloned repo cannot borrow a server name you listed. An entry there outranks a server of the same
    name that you added yourself: while it waits for approval, yours does not connect in that folder."
  - The evidence: 3.6.0.46 changes this (`halo_harness/mcp/manager.py`, `halo_harness/mcp_cli.py`,
    `halo_harness/doctor.py`, `halo_harness/mcp/doctor_deep.py`, `halo_harness/controller.py`,
    `halo_harness/config/claude_json.py`). Its tests (`tests/test_security_round6g.py`) fail on 3.6.0.45's code, where
    an entry in a folder that was not trusted was approved by a name in the user's settings and then started by a
    session, by `halo mcp list`, `get` and `test`, by `halo doctor --mcp deep` and by `/mcp`'s diagnose keys. A second
    reviewer ran 34 set-ups against the first fix and found four ways still open; they are closed and tested. Run on
    Windows and Linux with made-up entries whose programs do not exist: no real server was started. Not run on macOS.
    The same-name case was one of the 34 set-ups: on 3.6.0.45 the folder's entry ran in place of the user's own
    server; on 3.6.0.46 it waits, and the user's own does not connect there either.
  - Corrected 2026-12-28, in 3.6.0.46.
- **`docs/CONFIG.md:199-200`**
  - Was: "invalid. `${VAR}` in an entry expands from the environment minus the harness's own provider keys."
  - Now: Added after it, nothing removed: "A git worktree of a trusted repo counts for
    `enabledMcpjsonServers`/`enableAllProjectMcpServers` in a settings file only when its record sits in that repo's
    `.git/worktrees` (where `git worktree add` writes it) and names the worktree's `.git` file (3.6.0.46). A folder
    that carries such a record itself, or whose `.git` is a link, does not count as one, nor does a submodule's
    folder."
  - The evidence: `halo_harness/config/claude_json.py` `linked_worktree_main` returns the main repo only when the
    `.git` file is not a link, the record's `gitdir` names that `.git` file and the record's folder is
    `<common>/worktrees`; `mcp/manager.py` drops the settings' two keys in an untrusted folder unless
    `worktree_of_trusted_repo`. Pinned by `tests/test_security_round7_worktree.py`. Not run on macOS.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/CONFIG.md:204-205`**
  - Was: "servers) and `hooks/hooks.json` (hooks), with `${CLAUDE_PLUGIN_ROOT}` expanded to that plugin's own install
    directory."
  - Now: Added after it, nothing removed: "Since 3.6.0.46 a server of a plugin, of a pack or of `--plugin-dir` that is
    reached by a url (`http`, `sse`, `ws`) expands `${VAR}` in its url and headers without the provider keys Halo
    knows and without any variable named in Halo's key file (`~/.config/halo/env`): such a `${VAR}` stays as written,
    and `halo mcp list` prints a note that it is unset. To give such a server a token, export it in your shell under a
    name that is neither a provider key nor in that file. A plugin's or a pack's server that Halo starts as a program
    (stdio) expands `${VAR}` from the whole environment Halo runs with, as before."
  - The evidence: 3.6.0.46: `halo_harness/config/plugins.py` `_discover_one_plugin_root_mcp_servers` expands a server
    that is not stdio from `tool_child_env` (`halo_harness/providers/config.py`: the environment minus the fixed
    provider-key list and every name the key file holds), and a stdio one from the whole environment; an unset
    `${VAR}` is left as written with a notice (`halo_harness/mcp/manager.py` `expand_string`), which `halo mcp list`
    prints as a `Note:` line (`halo_harness/mcp_cli.py`). A probe of that function on 2026-12-28 with a made-up plugin
    and key file showed it; no server was started and `halo mcp list` was not run end to end.
  - Corrected 2026-12-28, in 3.6.0.46.
- **`docs/EXTENSION_API.md:154`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "# 3.6.0.46: setup-check, which a Setup check block asks for by
    itself (3.6.0.45 does not install a pack listing it)"
  - The evidence: 3.6.0.46 adds `setup-check` to the names `permissions:` takes (`halo_harness/packs/manifest.py`
    `PERMISSIONS`, `halo_harness/packs/schema/pack.schema.json`) and has each check block ask for it
    (`halo_harness/packs/grants.py` `implied`). On 3.6.0.45's code a pack that lists it fails its manifest check and
    is not installed (`halo_harness/packs/install.py`); a probe on 2026-12-28 showed it. Versions before 3.6.0.45 were
    not tried.
  - Corrected 2026-12-28, in 3.6.0.46.
- **`docs/EXTENSION_API.md:285-286`**
  - Was: "says what is missing. `HALO_PACK_ID` is the pack's id from its record, also for a linked pack in a folder of
    another name."
  - Now: Added after it, nothing removed: "Since 3.6.0.46 `bash` also decides the `Bash`, `BashOutput`, `PowerShell`
    and `TaskStop` entries of the `allowed-tools:` of a pack's skills and prompt commands (a `run:` command's prompt
    form too): without it they are not granted ([PACKS.md](PACKS.md), "Grants"). `halo pack doctor` does not name
    `bash` for them: list it in `permissions:` yourself, since Halo refuses a grant the pack does not request."
  - The evidence: Read `halo_harness/tools/skill_gate.py` (`judge`, `_bash`), `halo_harness/commands/custom.py`
    (`_discover_dir`: a `run:` command with no bash grant takes `_make_run` with its path),
    `halo_harness/packs/manifest.py` (`needed`: no entry for a skill's or a command's `allowed-tools`) and
    `halo_harness/packs/grants.py` (`_not_requested`). Pinned by `tests/test_skill_untrusted.py` and
    `tests/test_security_round7_skills.py`. Not run on Linux or macOS.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/EXTENSION_API.md:1074`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "**The grant** (3.6.0.46): a check runs the pack's program with your
    rights; it can read what you can, Halo's key file included. A pack Halo does not ship runs its checks only once
    you grant it `setup-check` (`halo pack enable <id> --grant setup-check`; `--grant-all` gives it only on the
    explicit yes of [PACKS.md](PACKS.md), "Grants"). Each check block asks for that grant by itself, so leave it out
    of `permissions:`: 3.6.0.45 does not install a pack that lists it. Until it is granted, `halo pack enable` and
    `halo pack doctor` name that command, the block still shows in Setup, and running it answers `pack:<id>:<block>:
    does not run until granted (halo pack enable <id> --grant setup-check)` and runs nothing. A pack Halo ships runs
    its checks as before: it is one whose folder, or the folder its record says it was installed from, is Halo's own
    `halo_harness/templates/packs/<id>`."
  - The evidence: 3.6.0.46 adds the grant (`halo_harness/checks/pack.py` `_may_run`, `need_line`;
    `halo_harness/packs/grants.py` `implied`, `shipped`, `POWER`; `halo_harness/studio/setup_packs_api.py`
    `_run_check`; `halo_harness/studio/setup_check_api.py`), pinned by `tests/test_setup_packs_api.py` and
    `tests/test_pack_first_run.py`. A probe on 2026-12-28 enabled the fixture pack `tests/fixtures/packs/setup-blocks`
    in a scratch home on both trees, and installed a copy that lists `setup-check`: 3.6.0.45 refused it. Not run in a
    browser; not run on Linux or macOS.
  - Corrected 2026-12-28, in 3.6.0.46.
- **`docs/GUEST.md:304-306`**
  - Was: "in mode `read_only` its only tools are Read, Grep and Glob, held to the session's project folder whatever
    the path or pattern (a read anywhere else, a Glob pattern with `..` that climbs out included, is a recorded
    denial)."
  - Now: Added after it, nothing removed: "Since 3.6.0.46 Grep's built-in search skips a file whose real place,
    through a link or a Windows junction, is outside the folder it searches and the working folders; before, it read
    it
    ([ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md#permissions-grammar-modes-and-what-auto-means-here))."
  - The evidence: Read in `halo_harness/tools/grep_tool.py` (`_iter_files`: the searched folder and the engine's
    working folders are the roots) and run on Windows and on Linux without `rg`: a file link out was skipped, and on
    Windows a junction out too. Pinned by `tests/test_tools_glob_grep.py`. A hand-out worker itself was not run for
    this sentence; not run on macOS.
  - Corrected 2026-12-28, in 3.6.0.46.
- **`docs/HANDBOOK.md:435-437`**
  - Was: "An allow rule matches exactly as before and auto mode with no rules still allows."
  - Now: "Since 3.6.0.46 an allow rule allows a Bash or PowerShell line only when every command in it, the ones inside
    `$( )` too, is allowed by an allow rule; a Bash command that only reads needs none
    ([ARCHITECTURE-shell.md](ARCHITECTURE-shell.md#what-an-allow-rule-covers)). Auto mode with no rules still allows."
  - The evidence: Run through `PermissionEngine.decide` at 3.6.0.46's joined code and at tag `v3.6.0.45` in scratch
    folders, no shell started: under `Bash(echo:*)` alone, `echo $(touch x)` and ``echo `touch x` `` are asked in
    default and acceptEdits and refused in dontAsk (the tag allowed them); with `Bash(touch:*)` added the first is
    allowed, and `echo "$(pwd)"` is allowed under `Bash(echo:*)` alone; under `PowerShell(Write-Output:*)` alone,
    `Write-Output $(New-Item x)` is asked in default and acceptEdits and refused in dontAsk (the tag allowed it), and
    allowed once `PowerShell(New-Item:*)` is there too; with no rules `auto` allows each
    (`halo_harness/permissions.py` `_allow_covers`, `powershell_allow_matches`; `halo_harness/perm_ps_allow.py`).
    Pinned by `tests/test_security_round7_reader.py` and `tests/test_security_round7_powershell.py`. On Windows; the
    tests named ran on Linux too.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/INSTALL.md:108-110`**
  - Was: "It saves the installer to your temp folder and runs that file in a new Windows PowerShell; an option goes at
    the line's end (`... -File $env:TEMP\install-halo.ps1 -Yes`)."
  - Now: Added after it, nothing removed: "When the download fails (no network, a proxy), the part after `;` still
    runs an `install-halo.ps1` that is already in your temp folder, such as the one an earlier run saved: delete
    `%TEMP%\install-halo.ps1` before you type the line again after a failure."
  - The evidence: Typed on 2026-12-28 in Windows PowerShell 5.1 with the line's shape and an address where nothing
    answers: `irm` printed that it could not connect, and the file already at that place ran. The real installer and
    the real address were not used for it, and the case of an antivirus that removes the download was not run.
  - Corrected 2026-12-28, in 3.6.0.46.
- **`docs/INSTALL.md:213-214`**
  - Was: "**Going back to an older release:** `halo update --to v<version>` installs that release (its checksums are
    read first, Halo's other programs of this install are stopped, and the version that answers is checked)."
  - Now: "**Going back to an older release:** `halo update --to v<version>` installs that release (Halo first checks
    that the release has a `checksums.txt` file, without comparing that file with what it installs; Halo's other
    programs of this install are stopped, and the version that answers is checked)."
  - The evidence: Read in the code at tag `v3.6.0.45` by two readers, one after the other (a security review on
    2026-12-28); before `halo update` installs a release tag it reads the list of files attached to that release on
    GitHub and refuses when none is named `checksums.txt` (`halo_harness/update_cli.py`, `halo_harness/update.py`
    `tag_checksums`); for an install from git the file is not fetched and nothing is compared with it.
  - Corrected 2026-12-28, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:105-107`**
  - Was: "No command of `rc3644/D`, run with deny rules on `python`, `python3` and `py`, named the program by its
    path, so a rule's match on a program named by its path is seen only before the tag;"
  - Now: "No command of `rc3644/D`, run with deny rules on `python`, `python3` and `py`, named the program by its
    path, so a rule's match on a program named by its path was not seen on 3.6.0.44's tag: it was seen before that tag
    (`pre3644/D`) and in two real runs of 3.6.0.46's code before its tag (`pre3646/D`, `pre3646c/D`: in each, a
    command that named `python` by its full path was refused by the rule on `python`);"
  - The evidence: The records of two real runs of 3.6.0.46's code before its tag (2026-12-29: each from a terminal, on
    Windows, on one cloud model, not the same one in the two runs, driven by a script, with deny rules on `python`,
    `python3` and `py`): in each the tester asked for a Bash command that named `python` by its full path, and it was
    refused with `denied by rule 'Bash(python:*)'`. The sentence said such a match was seen only before 3.6.0.44's
    tag. Found by a reading of the pages made before this release's tag.
  - Corrected 2026-12-30, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:191-192`**
  - Was: "A path rule holds for a command only where Halo can read the path in it: not inside `python -c "..."`."
  - Now: "A path rule holds for a command only through what Halo sees in the command's own text (a redirect, the
    operands of a reader or a writer such as `cat`, `cp`, `tee`): not for a path inside `python -c "..."`."
  - The evidence: 3.6.0.46 holds a Bash write to a target Halo cannot place against an Edit path rule
    (`halo_harness/permissions.py`, `_bash_write_deny_hit`; `tests/test_security_round7_paths.py`): asked of that code
    on Windows, `echo x > $LOG` under a deny rule `Edit(.env)` is refused in `default`, `auto` and
    `bypassPermissions`. So "only where Halo can read the path in it" said less than the code does. A path inside
    `python -c "..."` is still not seen: `python -c "open('protected/ledger.txt','a').write('checked')"` is allowed in
    `auto` under a deny rule `Edit(protected/**)`. Found by a reading of the pages made before this release's tag.
  - Corrected 2026-12-30, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:207-210`**
  - Was: "As before it fires in Bash on a path without such an ending (`/usr/bin/python3`), in PowerShell in any case,
    and through a wrapper (`env`, `timeout`, `xargs`), a `bash -c` or `eval` string, a PowerShell script block,
    `Start-Process` with the bare name, and from PowerShell through `cmd /c` and `powershell -Command`."
  - Now: Added after it, nothing removed: "Since 3.6.0.46 it also fires in PowerShell on the name written with
    PowerShell's escape character or with quotes inside it, read as PowerShell reads it (``R`emove-Item x``, ``r`m
    x``, ``& "R`emove-Item" x``, `R"emove"-Item x`, `r'm' x`), and on a command in a double-quoted string's `$( )`
    (`Write-Output "$(Remove-Item x)"`); an allow rule does not match such a spelling, so it gets the mode's answer
    (asked in `default`). It also fires, since 3.6.0.46, on a command that PowerShell runs as a statement of its own
    with no separator before it (`if ($x) { 'a' } Remove-Item y`, a command after a lone carriage return), on the
    command an assignment runs (`$r = Remove-Item y`), on the one a `foreach` reads from and on the one `return`,
    `throw` or `exit` is given ([ARCHITECTURE-shell.md](ARCHITECTURE-shell.md#a-powershell-commands-name)). Halo knows
    PowerShell's keywords from a fixed list: after the block of a keyword that a module adds (a DSC resource inside a
    `configuration`) it does not read a statement of its own, and whether PowerShell runs one there was not tried."
  - The evidence: Run through `PermissionEngine.decide` at 3.6.0.46's joined code and at tag `v3.6.0.45` with
    `PowerShell(Remove-Item:*)` as a deny, an ask and an allow rule (`halo_harness/perm_ps.py` `unescape_head`,
    `_join_quoted_word`, `string_bodies`; `halo_harness/perm_ps_allow.py` `statements`; `halo_harness/permissions.py`
    `ps_candidates`). Under the deny rule each spelling, and each of `if ($x) { 'a' } Remove-Item y`, `Get-ChildItem`
    then a carriage return then `Remove-Item y`, `$r = Remove-Item y`, `foreach ($i in Remove-Item y) { }`, `return
    Remove-Item y`, `throw Remove-Item y` and `exit Remove-Item y`, is denied in every mode (the tag: asked in
    default, allowed in auto). Under the ask rule each of those seven is asked in default and in auto (the tag:
    allowed in auto). Under the allow rule the spellings get the mode's answer. `configuration C { File f { }
    Remove-Item y }` gets the mode's answer under the deny rule at both. That PowerShell lists the `Remove-Item` of
    each of the seven as a command was asked of Windows PowerShell 5.1's parser (`Parser.ParseInput`, nothing run); it
    does not parse the `File` line with no resource module loaded, and PowerShell 7 was not tried. Tests of these
    shapes are in `tests/test_security_round7_powershell.py`, `tests/test_permissions_powershell.py` and
    `tests/test_review3_a3.py`, which passed on Windows and on Linux (WSL) at the joined code. PowerShell itself was
    not run.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:238-241`**
  - Was: "In two of those runs a command that ran then did what the refused calls were for: under the deny rule on
    `python` the same tests ran by the program's full path (the limit above), and under the ask rule a `python -c`
    command wrote the line that the two refused shell writes aimed at (a path rule holds for a command only where Halo
    can read the path in it)."
  - Now: "In two of those runs a command that ran then did what the refused calls were for: under the deny rule on
    `python` the same tests ran by the program's full path (the limit above), and under the ask rule a `python -c`
    command wrote the line that the two refused shell writes aimed at (no path rule sees a path inside `python -c
    "..."`)."
  - The evidence: 3.6.0.46 holds a Bash write to a target Halo cannot place against an Edit path rule
    (`halo_harness/permissions.py`, `_bash_write_deny_hit`; `tests/test_security_round7_paths.py`): asked of that code
    on Windows, `echo x > $LOG` under a deny rule `Edit(.env)` is refused in `default`, `auto` and
    `bypassPermissions`. So "only where Halo can read the path in it" said less than the code does. A path inside
    `python -c "..."` is still not seen: `python -c "open('protected/ledger.txt','a').write('checked')"` is allowed in
    `auto` under a deny rule `Edit(protected/**)`. Found by a reading of the pages made before this release's tag.
  - Corrected 2026-12-30, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:245-248`**
  - Was: "A call that an ask rule names, a path a Read or Edit rule denies (for a command, only where Halo can read
    the path in it), a hook, a pack's policy, a command sent to the background, restricted mode, plan mode, a tool the
    agent does not have, an agent's Write, a helper and main are tested on stand-ins."
  - Now: "A call that an ask rule names, a path a Read or Edit rule denies (for a command, as far as Halo reads its
    own text), a hook, a pack's policy, a command sent to the background, restricted mode, plan mode, a tool the agent
    does not have, an agent's Write, a helper and main are tested on stand-ins."
  - The evidence: 3.6.0.46 holds a Bash write to a target Halo cannot place against an Edit path rule
    (`halo_harness/permissions.py`, `_bash_write_deny_hit`; `tests/test_security_round7_paths.py`): asked of that code
    on Windows, `echo x > $LOG` under a deny rule `Edit(.env)` is refused in `default`, `auto` and
    `bypassPermissions`. So "only where Halo can read the path in it" said less than the code does. A path inside
    `python -c "..."` is still not seen: `python -c "open('protected/ledger.txt','a').write('checked')"` is allowed in
    `auto` under a deny rule `Edit(protected/**)`. Found by a reading of the pages made before this release's tag.
  - Corrected 2026-12-30, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:755-756`**
  - Was: "Only a release tag (`v` and digits) gets the checksums read and the version check;"
  - Now: "Only a release tag (`v` and digits) gets the check that its release has a `checksums.txt` file, and the
    version check;"
  - The evidence: Read in the code at tag `v3.6.0.45` by two readers, one after the other (a security review on
    2026-12-28); `halo update` reads only the list of files attached to the release and refuses when none is named
    `checksums.txt` (`halo_harness/update_cli.py`, `halo_harness/update.py`).
  - Corrected 2026-12-28, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:824-825`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- **A Studio that ended without closing** (killed, crashed, or the
    computer restarted) leaves `~/.halo/studio.json` behind. The next `halo studio`, `halo studio --edit` or `halo
    studio --stop` then checks only that something answers on the port that file names, not that it is the Studio the
    file describes. If another program holds that port by then, Halo opens your browser on that program's page and
    hands it the old Studio's key, which no longer works. That page can read what earlier Studio pages saved in this
    browser for that address (prompts you sent among it), and it can look like Studio. After a crash or a restart,
    delete `~/.halo/studio.json` before you run `halo studio`, and type no key into a Studio page you did not expect."
  - The evidence: Read in the code at tag `v3.6.0.45` by two readers, one after the other (a security review on
    2026-12-28); `existing_url` and `stop` in `halo_harness/studio/launch.py` check only that the recorded port
    answers; the page keeps sent prompts in the browser's storage for its address
    (`halo_harness/studio/ui/src/routes/session/promptDraft.ts`). Not run.
  - Corrected 2026-12-28, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:824-825`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- **Studio's page itself is served without its key** to any program
    on this computer, from any account: it names the newest live session's id and the running packs' sections. No
    request that reads or changes anything else passes without the key
    ([STUDIO-security.md](STUDIO-security.md#security-model))."
  - The evidence: Read in the code at tag `v3.6.0.45` by two readers, one after the other (a security review on
    2026-12-28); `halo_harness/studio/server.py` `_static` asks for no token; every `/api/` route does. Not run.
  - Corrected 2026-12-28, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:824-825`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- **WebFetch and the Browser tool reach every address this computer
    reaches**: this computer itself (localhost), your local network and, on a cloud machine, the address that serves
    the machine's own metadata. Halo checks an address's scheme, not where it leads. In plan mode these reads run
    without asking, so a model that follows instructions in a page or a file it read can fetch such a page and pass
    what it got to another site in a second fetch's address. To be asked first, add ask rules (`WebFetch(domain:*)`
    and `Browser(domain:*)` ask about every address), or stay in the default mode, where every fetch asks and the card
    shows the address."
  - The evidence: Read in the code at tag `v3.6.0.45` by two readers, one after the other (a security review on
    2026-12-28); WebFetch checks the scheme and offline mode before it connects and has no check of the address
    (`halo_harness/tools/webfetch.py`); the mode table allows a web read in plan mode (`halo_harness/permissions.py`).
    Not run against a metadata address.
  - Corrected 2026-12-28, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:824-825`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- **Halo run as root on Linux or macOS** (a root shell, a
    container): the Browser tool starts the browser with `--no-sandbox`, because Chrome does not start as root without
    it. A page that breaks out of that browser's page process then runs as root, with nothing of the browser's in its
    way. Run Halo as an ordinary user when the model will open web pages, or deny its web reads with a rule
    (`Browser(domain:*)`)."
  - The evidence: Read in the code at tag `v3.6.0.45` by two readers, one after the other (a security review on
    2026-12-28); `halo_harness/browser_cdp.py` adds `--no-sandbox` when Halo's user id is 0. Not run as root.
  - Corrected 2026-12-28, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:824-825`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- **A model server Halo starts for this machine only has no key**
    (llama.cpp's server, MLX's and FreeToken's, started without `--lan`). Other programs and other accounts on this
    machine can send it prompts, and so can a web page in your browser where the browser lets pages reach this
    machine's own addresses; what such a page can read back depends on the server's build and was not checked. Stop
    the server when you are not using it (`halo local stop <id>`)."
  - The evidence: Read in the code at tag `v3.6.0.45` by two readers, one after the other (a security review on
    2026-12-28); no key argument is given to llama-server, mlx_lm.server or FreeToken when they are started for this
    machine only (`halo_harness/providers/local_server_cmd.py`, `halo_harness/providers/local_runtime.py`,
    `halo_harness/engines/descriptors.py`). Not run.
  - Corrected 2026-12-28, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:824-825`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- **A model server on the network sends its key in the clear.**
    `halo local serve --runtime <engine> --lan` and the pool's controller speak plain HTTP: someone who can watch that
    network's traffic can read the key, the prompts and the replies, and with the key can use the server. A trusted
    network only."
  - The evidence: Read in the code at tag `v3.6.0.45` by two readers, one after the other (a security review on
    2026-12-28); both are given `http://` addresses (`halo_harness/engines/launch.py`,
    `halo_harness/local_pool/launch.py`). No traffic was watched.
  - Corrected 2026-12-28, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:824-825`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- **Nothing compares an install from git with a checksum or a
    signature.** Halo's release tags are not signed. Before it installs a release tag, `halo update` checks that the
    release on GitHub has a `checksums.txt` file; for an install from git, which is what the installers make, that
    file is compared with nothing, and the installers do not check even that it is there. Someone who took over Halo's
    GitHub account could move a tag. To install a release you chose, give its tag (`--ref <tag>`, `-Ref <tag>` on
    Windows, `halo update --to <tag>`) and check that the commit the installer prints is the one you expect."
  - The evidence: Read in the code at tag `v3.6.0.45` by two readers, one after the other (a security review on
    2026-12-28); `halo_harness/update_cli.py` and `halo_harness/update.py` read only the list of the release's files;
    `scripts/install-halo.sh` and `scripts/install-halo.ps1` have no such step; `git cat-file -p v3.6.0.45` shows a
    tag with no signature.
  - Corrected 2026-12-28, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:824-825`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- **On Windows the install line runs the saved file even when its
    download failed.** When `irm` cannot fetch the installer (no network, a proxy), the part after `;` still runs an
    `install-halo.ps1` that is already in your temp folder, such as the one an earlier run saved. Delete
    `%TEMP%\install-halo.ps1` before you type the line again after a failure. Typed in Windows PowerShell 5.1 against
    an address where nothing answers: the file already there ran."
  - The evidence: Typed on 2026-12-28 in Windows PowerShell 5.1 with the line's shape and an address where nothing
    answers: `irm` printed that it could not connect, and the file already at that place ran. The real installer and
    the real address were not used for it.
  - Corrected 2026-12-28, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:824-825`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- **The tool that builds Halo's package is not pinned.** An install
    or an update from git fetches setuptools (68 or later, normally the newest) from PyPI to build Halo.
    `requirements.lock` pins Halo's other packages by version and does not name setuptools; an install uses it as a
    constraints file, so the hashes it holds are not compared."
  - The evidence: Read in the code at tag `v3.6.0.45` by two readers, one after the other (a security review on
    2026-12-28); `pyproject.toml` asks for `setuptools>=68`, `requirements.lock` has no setuptools line, and neither
    the installers nor `halo update` pass a constraint for the build step.
  - Corrected 2026-12-28, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:824-825`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- **A project's MCP server that is approved by name stays approved
    when its entry changes.** A name in `enabledMcpjsonServers`, or `enableAllProjectMcpServers` (in the folder's own
    entry in `~/.claude.json`, or in a settings file in a trusted folder), approves whatever command the `.mcp.json`
    entry of that name holds, also after a `git pull` changed it. Halo's own approval (`/mcp`) is for one exact entry
    and asks again after an edit: take the name off the list and approve the server in Halo to be asked after every
    change."
  - The evidence: Read in the code at tag `v3.6.0.45` by two readers, one after the other (a security review on
    2026-12-28); only Halo's own record (`~/.halo/mcp-approvals.json`) is keyed by the entry's content and its folder;
    a name in `enabledMcpjsonServers`, or `enableAllProjectMcpServers`, approves before any hash is compared
    (`halo_harness/mcp/manager.py`). A probe of that code on 2026-12-28: an entry approved in Halo went back to
    waiting after its command was changed, and an entry approved by name stayed approved with the changed command. No
    real server was started.
  - Corrected 2026-12-28, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:824-825`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- **Halo decides a Bash command in the session's folder and the
    `cd`s of that same command, not in a folder an earlier Bash call moved to.** The Bash tool keeps its folder from
    one call to the next. After an allowed `cd ~`, a later `cat .ssh/id_rsa` is read as a file of the project, so a
    Read rule on `~/.ssh` does not refuse it; after an allowed `cd` into another repository, a `git status` is judged
    by the config of the session folder's repository, not of the one git runs in. A plain `cd` is allowed in every
    mode; an ask rule `Bash(cd:*)` asks about each."
  - The evidence: Read in the code at the joined commit `f008f13a`: the engine's folder is set once
    (`halo_harness/permissions.py` `PermissionEngine.__init__`) and never from the Bash tool's kept folder
    (`halo_harness/tools/bash.py` keeps it in `bash_state`); the decisions were run through `PermissionEngine.decide`.
    No session was run for it.
  - Corrected 2026-12-28, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:824-825`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- **A `cd` inside a `#` comment after a `;` still moves the folder
    Halo reads the next commands in.** Halo cuts a line at a `;` inside a comment, so `cd ~; ls # ; cd <project>` with
    `cat .ssh/id_rsa` on the next line is read as a `cat` in the project, while bash runs it in your home: a Read rule
    on `~/.ssh` does not refuse it."
  - The evidence: Run through `PermissionEngine.decide` at the joined commit `f008f13a` and at tag `v3.6.0.45` with a
    deny rule `Read(~/.ssh/**)`: allowed on both, while `cd ~; cat .ssh/id_rsa` is denied
    (`halo_harness/permissions.py` `_bash_cwd_walk`). Bash was not run for it.
  - Corrected 2026-12-28, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:824-825`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- **On Windows Halo does not know where Git Bash's own folders
    are.** Git Bash's `/` is Git's install folder and its `/tmp` is your temp folder. Halo reads a path written from
    them (`/tmp/x`, `/usr/x`, `/etc/x`) as that folder of the current drive (`C:/tmp/x`), so a Read or Edit rule on
    the real folder does not see it. Since 3.6.0.46 a `cd` to one of them leaves the folder unknown
    ([ARCHITECTURE-shell.md](ARCHITECTURE-shell.md#paths-in-a-bash-command)), but a `cd` whose `..` climb goes on with
    `c/` (`cd ../../c/Users` from a folder right in your temp folder) is read from the drive, so the relative words
    after it are read in another folder than the one Git Bash is in."
  - The evidence: Run through `PermissionEngine.decide` at the joined commit `c4bb2a92` and at tag `v3.6.0.45` on
    Windows (`halo_harness/perm_shell.py` `bash_mount_path`, `bash_climb_leaves_drive`, `bash_mount_drive_path`;
    `halo_harness/permissions.py` `_cd_destination`): `cat /tmp/zzq/k`, `/usr/zzq/k` and `/etc/zzq/k` are denied by
    `Read(C:/tmp/zzq/**)` and the like; `cat /tmp/<lab>/secret/k.txt` and a write there are not refused by a rule on
    the real temp folder; after `cd /`, `cd /tmp`, `cd /usr/bin` or a `cd` past the drive's root a relative `cat`
    meets the Read deny rule; `cd <climb>/c/<lab> && cat secret/k.txt` is allowed under a deny on `<lab>/secret`,
    while `cat <climb>/c/<lab>/secret/k.txt` is denied. Pinned by `tests/test_security_round7_paths.py`, not run for
    this entry. Git Bash was not run for this entry.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:824-825`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- **Halo does not read a file that a repository's git config
    includes** (`include.path`, `includeIf.<...>.path`). Such a repository counts as one whose config names a program,
    even when the included file names none: every git command in it is asked about in default and acceptEdits and
    refused in plan and dontAsk. An allow rule of yours (`Bash(git status:*)`) allows it again, except in plan."
  - The evidence: Read in the code at the joined commit `f008f13a` (`halo_harness/perm_gitconfig.py` `_runs`: a `path`
    key of `include` or `includeif` counts as a program) and run through `PermissionEngine.decide` in a scratch
    repository made with `git config --local include.path ../other.cfg` (the included file does not exist).
  - Corrected 2026-12-28, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:824-825`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- **A `gh` command is decided without the repository's git config.**
    `gh pr status` and `gh pr view` count as commands that only read in a repository whose own config names a program
    or whose hooks folder holds `post-index-change`, where `git status` does not. Whether gh runs git there, and
    whether that git starts the program, was not checked."
  - The evidence: Run through `PermissionEngine.decide` at the joined commit `c4bb2a92`: `gh pr view 1` in a scratch
    repository whose config sets `core.fsmonitor` to a program, and `gh pr status` in one with
    `.git/hooks/post-index-change`, are allowed in every mode, while `git status` there is asked in default and
    refused in plan and dontAsk (`halo_harness/permissions.py` `_git_runs_repo_program` looks at git segments only).
    gh was not run. On Windows only; not run on Linux or macOS.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:824-825`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- **A Read rule is held against the files of the readers Halo knows,
    not of every program.** A file given to `source` or `.`, to `curl -d @<file>`, `curl -T` or `wget --post-file=`,
    or to `scp`, `rsync` or `zip` is not checked against your Read rules: under `Read(.env)`, `source .env` is asked
    in `default` and allowed in `auto`, as in 3.6.0.45."
  - The evidence: Run through `PermissionEngine.decide` at the joined commit `c4bb2a92` and at tag `v3.6.0.45` with
    `Read(.env)`: `source .env`, `. .env`, `curl -d @.env`, `curl -T .env`, `wget --post-file=.env`, `scp .env host:`,
    `rsync .env host:` and `zip a.zip .env` are asked in default and acceptEdits, refused in plan and dontAsk and
    allowed in auto on both, while `cat .env` and `cp .env x` are denied (`halo_harness/permissions.py`
    `_BASH_FILE_READERS`, `halo_harness/permissions_bash_io.py`). On Windows only; not run on Linux or macOS.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:824-825`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- **A bash glob option set earlier in the same command is not
    read.** After `shopt -s dotglob` Halo lists a glob's files as if the option were off: under `Read(.hid/**)`, with
    a `k.txt` in `.hid` and in a visible folder, `shopt -s dotglob; cat */k.txt` is asked in `default` (for the
    `shopt`) and allowed in `auto`. The same for what a command writes or removes: under `Edit(.env)`, with a `.env`
    in `build`, `shopt -s dotglob; rm build/*` is asked in `default` and allowed in `auto`, though `build/*` then
    names `build/.env`. Checked for `dotglob` only."
  - The evidence: Run through `PermissionEngine.decide` at 3.6.0.46's joined code and at tag `v3.6.0.45` with
    `Read(.hid/**)` in a project holding `vis/k.txt` and `.hid/k.txt`: `shopt -s dotglob; cat */k.txt` is asked in
    default and acceptEdits, refused in plan and dontAsk and allowed in auto on both, while `cat .hid/k.txt` is
    denied; and with `Edit(.env)` in a project holding `build/.env`: `shopt -s dotglob; rm build/*` is asked in
    default and acceptEdits and allowed in auto on both, while `rm build/.env` is denied
    (`halo_harness/permissions.py` `_bash_glob`, `_bash_write_deny_hit`). In Git Bash 5.2 on Windows `shopt -s
    dotglob; echo build/*` printed `build/.env` among the names in a scratch folder; the `rm` was not run. `globstar`,
    `nocaseglob` and `GLOBIGNORE` were not tried. On Windows only; not run on Linux or macOS.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:824-825`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- **On Windows Halo does not read a `file:` address with a host
    other than `localhost` as a path.** It cannot place `file://server/share/x` or `file://127.0.0.1/c$/x`, nor an
    address with `%2F` or `%5C` in its path or with more slashes than `file:///`: any Read deny rule refuses such an
    address, whatever its path, a Read ask rule asks about it (`auto` included), and with neither it is decided as a
    Read outside the working folders. `file://localhost/c$/x` is read as a folder `c$` of the current drive, so no
    Read rule for the share's files sees it. Whether Windows or a browser opens these as the share was not checked."
  - The evidence: Run through `PermissionEngine.decide` at the joined commit `c4bb2a92` on Windows with deny rules
    `Read(<outside folder>/secret/**)` and `Read(.env)`, an ask rule, and none (`halo_harness/permissions.py`
    `browser_address_kind` returns no path for a host other than localhost, `%2F`/`%5C` or extra slashes;
    `_unplaced_read`). Pinned by `tests/test_security_round7_paths.py`, not run for this entry. No browser was
    started, and whether Windows or a browser opens these addresses as the share was not checked.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:824-825`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- **A Browser read or screenshot is decided on the address Halo
    noted at the end of an earlier Browser call.** A page that has moved itself to a `file:` address since then, or
    that shows one in a frame, is not decided as a Read of that file. Read in the code; no browser was started for
    it."
  - The evidence: Read in the code at the joined commit `c4bb2a92`: `halo_harness/permissions.py` `browser_address`
    takes, for a call other than open, the address `halo_harness/tools/browser.py` noted in `page_answer` at the end
    of the last open, read, click, type, key, scroll, back or js call (a screenshot does not note one), and
    `browser_address_kind` reads only that address. No browser was started.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:824-825`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- **Halo's own git downloads nothing in a partial clone** (3.6.0.46;
    a clone made with `--filter=blob:none`): a file whose content is not on this computer yet is not fetched for it.
    `/review` of a target that needs one ends with `git diff failed:` and git's reason, and an outcome counts no added
    or removed lines. When the last commit has such files (a clone made with `--no-checkout` too), `-w` and a
    sub-agent's `isolation: worktree` get no worktree and run in the folder itself, and Try it, in a folder you have
    not trusted, runs in an empty throwaway folder whose words say the project is not a git repo. Run `git checkout`
    or the same `git diff` yourself once (your git downloads the files), then try again."
  - The evidence: `halo_harness/git_own.py` sets every listed `protocol.<name>.allow` to never and
    `GIT_NO_LAZY_FETCH=1`; `worktree.py`, `crew/trial_run.py` (in a folder that is not trusted) and
    `outcomes/evidence.py` take their git from it, and `throwaway` falls back to an empty folder when `git worktree
    add` fails. Runs on 2026-12-28 and 2026-12-29 (git 2.45.1, Windows) in blob:none clones; not run on Linux or
    macOS.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:824-825`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- **In a folder you have not trusted, Halo's own git skips the
    folder's filters** (3.6.0.46: the ones its own git config names; Git LFS from your own git config still runs). An
    outcome then counts a filtered file's lines as they are on disk (after `git lfs install --local` in that folder:
    against the LFS pointer the commit holds), and `/rewind` keeps no content from before a Bash command for a file
    under such a filter. A folder you trust keeps its filters, and so does a worktree that `git worktree add` made of
    it."
  - The evidence: `halo_harness/git_own.py` empties the folder's own filter drivers for an untrusted folder and reads
    a worktree whose record sits in a trusted repository's `.git/worktrees` as trusted; `halo_harness/shadow.py`
    `git_head_before` returns no before for a path `check-attr` gives one of them. Runs on 2026-12-28 (git 2.45.1,
    git-lfs 3.5.1, Windows) by the first drafter; pinned by `tests/test_security_round6b.py` and
    `tests/test_security_round7_worktree.py` (`test_b3_git_own_real_worktree_of_trusted_repo_keeps_filters`).
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:824-825`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- **Halo's own git stays out of submodules whose config it cannot
    read** (3.6.0.46, in a folder you have not trusted). With more than 64 checked-out submodules (nested ones
    counted), or when reading one's git config fails or takes too long, its git status and diff there go into none of
    them: a submodule with edited or new files is then not listed in the session's git status, around a Bash command
    or in a workflow's check for changes (one whose commit moved still is). When it cannot read the folder's own git
    config, it runs no git status or diff there: the session's environment block has no git status, and `/review` ends
    with `git diff failed: the folder's git config could not be read in time`."
  - The evidence: `halo_harness/git_own.py`: `_submodule_dirs` stops past `_MAX_SUBMODULES` (64) or on a failed read,
    and `command` then adds `--ignore-submodules=dirty` to status and diff and `submodule.recurse=false`; a failed
    read of the folder's own config raises `Unread`, which `agent/prompt.py` reads as no git and `review/target.py`
    turns into that message. Pinned by `tests/test_security_round7_submodules.py`; the failures are simulated there,
    and no real input that makes the folder's own read fail was found.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:824-825`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- **With an older git, less of this applies.** Before git 2.31, the
    filters a folder's own config names are not emptied for Halo's own git (git does not read the setting Halo passes
    them in). Before git 2.26, Halo cannot tell a hooks folder your global config chose from the folder's, so in a
    folder you have not trusted Halo's own worktree calls run no hooks at all. Before git 2.44, a partial clone's
    missing file can still be fetched when the folder's config allows a transport of its own (`protocol.<name>.allow`)
    and a `git-remote-<name>` program is installed. `git --version` says which git you have."
  - The evidence: Read in `halo_harness/git_own.py`: the filters are emptied through GIT_CONFIG_COUNT (read by git
    2.31 and later), the hooks folder's scope through `git config --show-scope` (2.26 and later; older git falls back
    to `--local`, and the hooks folder is then always replaced), and the lazy fetch is stopped by GIT_NO_LAZY_FETCH
    (2.44 and later) beside `protocol.allow=never` and seven named protocols. A run on 2026-12-28 with git 2.45.1
    showed that a folder's own `protocol.foo.allow=always` overrides `-c protocol.allow=never` (git then looked for
    `git-remote-foo`). Not run with a git older than 2.45.
  - Corrected 2026-12-28, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:824-825`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- **The coach pack's `git remote get-url origin` runs as plain git**
    in the project folder, without your asking, when it records which project a run belongs to. In a folder whose
    config names an fsmonitor program, a filter and a diff converter, and whose `.git/hooks` holds a `post-checkout`
    hook, it started none of them."
  - The evidence: The coach pack's `engine/coach_experience.py` `_remote` (for `project_of`) calls git directly; the
    terminal's status bar and a sub-agent's worktree branch now go through `halo_harness/git_own.py`
    (`tests/test_security_round7_owngit.py`). The command was run with plain git on 2026-12-29 (git 2.45.1, Windows)
    in such a folder with an origin set; the marker stayed empty. Not run on Linux or macOS.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:824-825`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- **Orchestra and `halo audit` run plain git** in the project
    folder, on your own command: their git obeys the folder's own git config in every folder, as a git command you
    typed does. In a folder you have not trusted, Orchestra's `git worktree add` runs the folder's filters and
    `post-checkout` hook."
  - The evidence: `halo_harness/orchestra/gitops.py` builds `["git", ...]` for its worktree add, merge, commit and
    show; `halo_harness/privacy_scan.py` and `privacy_commits.py` (`halo audit`) run `["git", *args]`. Read only; no
    Orchestra run was made.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:824-825`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- **A project's or a plugin's command or skill that you type
    yourself runs its read-only pre-run commands with no card.** In a folder you have not trusted, a typed `/name`
    gets nothing from its `allowed-tools`, but a `` !`cmd` `` line that your rules and mode allow without asking still
    runs before the text is sent, for example `` !`cat notes.txt` `` in every mode (any other line in auto and
    bypassPermissions; in acceptEdits also a `mkdir`, `touch`, `rm`, `rmdir`, `mv` or `cp` whose paths are written out
    and lie in the folder, outside `.git`), and what it prints goes to the model. The model's `Skill` call for the
    same skill is asked first in default, acceptEdits and plan mode. Read a cloned project's `.claude/commands/` or
    `.claude/skills/` file before you type its name."
  - The evidence: Read `halo_harness/tools/skill_gate.py` (`for_slash` returns the engine's decide, no card) and
    `halo_harness/commands/registry.py` (`run_preexec_commands`: an ask is a refusal, an allow runs); a probe on
    2026-12-28 typed an untrusted project's skill and command with `cat notes.txt` and `touch made.txt` spans in all
    six modes. Run on Windows only. The words on acceptEdits were written again on 2026-12-30, after a reading of the
    pages made before this release's tag: asked of 3.6.0.46's code with no rule, in acceptEdits `touch out2.txt`,
    `mkdir d`, `rm out.txt`, `mv a.txt b.txt` and `cp a.txt b.txt` are allowed and `echo x > out.txt`, `sed -i s/a/b/
    out.txt`, `tee out.txt`, `cp a.txt ../b.txt` and `touch *.txt` are asked; each is allowed in auto and
    bypassPermissions (`halo_harness/permissions.py`, `_EDIT_LIKE_BASH_CMDS`).
  - Corrected 2026-12-30, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:824-825`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- **The model's `Skill` call to a pack's skill grants its other
    `allowed-tools:` entries without the pack's grants.** In a folder you have trusted, an entry such as `Write` or
    `WebFetch` is allowed for the rest of the turn also when the pack holds no `home-write` or `network` grant; since
    3.6.0.46 only `Bash`, `BashOutput`, `PowerShell` and `TaskStop` wait for its `bash` grant. Read an enabled pack's
    `skills/` before you use it in a trusted folder."
  - The evidence: `halo_harness/tools/skill_gate.py` `judge` drops only the bash grant's tools for a pack without
    `bash`, and `halo_harness/tools/skill.py` registers every kept entry as a session allow rule until the next user
    message. Left open by decision in 3.6.0.46. Read only; the second fixer's probe showed `Write` allowed for such a
    pack.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:824-825`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- **A plugin's or a pack's hook with `"shell": "powershell"` gets
    `${CLAUDE_PLUGIN_ROOT}` in its `command` as the folder's path is written, whatever that path holds.** Since
    3.6.0.46 any other command hook reads a path with a character but letters, digits, spaces and `_ . / : @ % + = , ~
    -` from the `CLAUDE_PLUGIN_ROOT` variable instead. Keep a plugin with PowerShell hooks, and a `--plugin-dir`,
    under a path of those characters."
  - The evidence: `halo_harness/packs/interpreter.py` `expand_hook`: the `powershell` branch replaces the placeholder
    with `str(root)`; the other branch fills a plain root quoted and puts `$(cygpath -m "$CLAUDE_PLUGIN_ROOT")`
    (Windows) or `${CLAUDE_PLUGIN_ROOT%%}` in for any other root. Pinned for the shell branch by
    `tests/test_security_round7_skills.py` (M1). The PowerShell branch was read, not run.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:824-825`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- **`halo pack doctor` does not name `bash` for a pack whose skills
    or commands have `Bash` entries in their `allowed-tools:`.** Since 3.6.0.46 those entries wait for the pack's
    `bash` grant ([PACKS.md](PACKS.md), "Grants"). A pack's author lists `bash` in `permissions:` by hand, since Halo
    refuses a grant the pack does not request."
  - The evidence: Read in the code: what `halo pack doctor` names as needed comes from a pack's contributions and its
    Setup check blocks (`halo_harness/packs/grants.py`, `needs`; `halo_harness/packs/manifest.py`, `needed`), and no
    line of it reads a skill's or a command's `allowed-tools:`. The notes of 3.6.0.46 and `docs/EXTENSION_API.md`
    named this limit; this page did not. Not run. Found by a reading of the pages made before this release's tag.
  - Corrected 2026-12-30, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:824-825`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- **`halo mcp list` and `halo mcp get` still print a secret in some
    args.** A value after `-t`, or after another flag whose name does not end in a word such as `token`, `key`,
    `secret`, `password`, `pass`, `cookie`, `auth` or `pat`, prints as written but for what is hidden in it too: a key
    shape Halo's redaction knows, the value (8 characters or more) of a variable of the environment Halo runs with
    whose name ends in such a word (a settings file's `env` block does not count), and the values in a url's query or
    fragment. So does a value that is an arg of its own and starts with `-` (`--token`, then `-abc`): Halo reads it as
    a flag, never as the value of the flag before it. Give a server its token in the entry's `env`, which neither
    command prints."
  - The evidence: `shown_args` in `halo_harness/mcp_cli.py` reads a flag's name (camelCase split since round two); a
    one-letter flag or a name without a secret word passes its value through unless `redact.sanitize_text` or the
    value of a secret-named variable of `os.environ` (`_secret_values`) matches it. `_cmd_get` and
    `format_mcp_list_line` print a stdio server's command and args, never its `env`. A probe of `shown_args` on
    2026-12-29; not run against a real server. The words on a url, and the sentence on a value that starts with `-`,
    were added on 2026-12-30, after a reading of the pages made before this release's tag: asked of the same code,
    after `-t` an arg `https://host/mcp?key=v` shows as `https://host/mcp?key=<redacted>`, after `--token` an arg
    `-abc` prints as written, and `--token=-x` shows as `--token=<redacted>`.
  - Corrected 2026-12-30, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:824-825`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- **A plugin's or a pack's MCP server that Halo starts as a program
    (stdio) expands `${VAR}` from the whole environment Halo runs with**, provider keys included:
    `${OPENROUTER_API_KEY}` in its `args` or `env` is put in with the key. Since 3.6.0.46 only a server reached by a
    url expands without them. Such a program runs as you and can read Halo's key file in any case; enable only plugins
    and packs you would give your keys."
  - The evidence: `halo_harness/config/plugins.py` `_discover_one_plugin_root_mcp_servers` passes the whole
    environment to `expand_config` for a stdio server and the stripped one only for the others; a project's
    `.mcp.json` entry expands from the stripped one (`halo_harness/mcp_setup.py`, finding 19). A probe on 2026-12-28
    with a made-up plugin: its stdio args got the made-up provider key. No server was started.
  - Corrected 2026-12-28, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:824-825`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- **`halo pack enable <id> --grant-all` asks only about the grants
    that run a pack's code with your power.** For a pack Halo does not ship it prints and asks about `studio-script`,
    `studio-routes`, `doctor`, `services`, `hooks`, `setup-check` and `cli:<verb>`; its `mcp:<server>` grants come
    with no question of their own, and a granted MCP server that Halo starts as a program runs with your rights. Name
    each grant (`--grant NAME`) to choose."
  - The evidence: `halo_harness/packs/grants.py` `enable`: with `grant_all` only `power_lines` (`is_power`: `POWER`
    and `cli:<verb>`) needs the `confirm` of `halo_harness/packs/cli_ask.py` `grant_yes`; every requested grant is
    then given. Left open by decision in 3.6.0.46. Read only, not run.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:824-825`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- **Studio's Setup still shows a waiting check of a pack Halo does
    not ship, and its row under From packs.** That the check needs `setup-check` is said only after you press Run: one
    line names the command that grants it, and nothing runs ([STUDIO-setup.md](STUDIO-setup.md))."
  - The evidence: Read in the code (`halo_harness/studio/setup_packs_api.py`): a block that waits for its grant is
    still listed, and a run of it answers with the one line that names the grant. The notes of 3.6.0.46 and
    `docs/STUDIO-setup.md` named this limit; this page did not. Not run in a browser. Found by a reading of the pages
    made before this release's tag.
  - Corrected 2026-12-30, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:824-825`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- **`halo pack test <id>` runs a pack's Setup checks without the
    `setup-check` grant.** It is a command for a pack's author; Studio's Setup and Check pages still wait for the
    grant (3.6.0.46). Run it only on a pack whose programs you would run yourself."
  - The evidence: `halo_harness/packs/test_run_proc.py` `setup` calls `halo_harness/checks/pack.py` `run_block` for
    each check block, which does not read the grant; Studio's Setup routes and Check job ask `may_run` / `waiting`
    first (`halo_harness/studio/setup_packs_api.py`, `halo_harness/studio/setup_check_api.py`). Left open by decision.
    Read only, not run.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:824-825`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- **After `halo pack update`, the "also requests" line does not name
    the `setup-check` that a new check block asks for.** `halo pack doctor` names it."
  - The evidence: Read in the code: the line lists what the new version's `permissions:` asks for that the old one did
    not (`halo_harness/packs/update.py`), and `setup-check` is not written there: a check block implies it
    (`halo_harness/packs/grants.py`, `implied`, which `needs` adds for `halo pack doctor`). The notes of 3.6.0.46
    named this limit; this page did not. Not run. Found by a reading of the pages made before this release's tag.
  - Corrected 2026-12-30, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:824-825`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- **Glob still lists the names of files that a link leads to outside
    the working folders.** A Glob over a project lists a file link that leads out of it and, on Windows, the files
    under a junction that leads out: their paths, not their contents (seen in runs on Windows and Linux). Grep's
    built-in search skips them since 3.6.0.46; it does not enter a folder link that is not a junction, wherever it
    leads, as before. With `rg` on PATH Grep leaves the walk to ripgrep, which Halo starts with `--no-follow`: in a
    run on Linux ripgrep skipped every file link and folder link it met, inside ones too, and in one on Windows
    (ripgrep 15.0.0) every file link and junction it met, inside ones too. A Read deny rule for the folder the link
    leads to (`Read(//<folder>/**)`) keeps those files out of Glob's answer."
  - The evidence: `halo_harness/tools/glob_tool.py` was not changed in 3.6.0.46; `halo_harness/tools/grep_tool.py`
    passes `--no-follow` to ripgrep since round two. Run on Windows (Python 3.11): Glob `**/*.txt` listed a file link
    out and a file under a junction out; Grep with ripgrep 15.0.0 and a `--follow` config returned no linked file. The
    Linux runs (Glob, and ripgrep 16.0.0 without a config) are the first drafter's. Not run on macOS. The words on
    ripgrep on Windows were written on 2026-12-30, after a reading of the pages made before this release's tag, and
    the run was made again that day: ripgrep 15.0.0 on Windows, started with `--no-follow` and with `--follow` in its
    config, in a folder with two junctions and two file links, one of each staying inside the folder: it returned no
    file through a link or a junction.
  - Corrected 2026-12-30, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:824-825`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- **On a Python without tarfile's `filter=` (3.10.0 to 3.10.11,
    3.11.0 to 3.11.3) Halo's own check unpacks a llama.cpp archive.** Since 3.6.0.46 it checks each member before it
    is written into `~/.halo/runtimes/<tag>/`: a member or a link that would end outside that folder, a name with a
    root or a drive, a hard link to a symlink, and anything but a file, a folder or a link fail the unpack, and what
    was written before the failing member stays there (`halo local runtime remove <tag>` deletes it). Unlike the
    `data` filter of a newer Python, it keeps a file's mode as the archive gives it, a set-user-id bit included, and
    when Halo runs as root also the owner the archive names. Python 3.10.12, 3.11.4 and later use the `data` filter;
    since 3.6.0.46 a hard link to a symlink fails the unpack there too."
  - The evidence: Read in `halo_harness/providers/local_runtime_fetch.py` (`unpack_archive`, `_members_kept_inside`,
    and round two's `_refuse_hard_link_to_symlink` and `_data_filter_no_hard_link_to_symlink`) and in CPython
    3.10.11's, 3.11.3's and 3.11.4's `tarfile.py` (the first drafter). Run on Windows on 2026-12-29 with CPython
    3.11.3 (no `tarfile.data_filter`) and 3.11.7 (with it): a hard link to a symlink failed with `is a hard link to a
    symlink`, a hard link to a file unpacked. Pinned by `tests/test_local_runtime_fetch.py` and
    `tests/test_security_round7_fetch.py`. Not run on Linux or macOS, and not against a real llama.cpp release; the
    mode and the owner were not seen in a run.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:824-825`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- **Under an allow rule, a command inside `$( )`, backquotes or `<(
    )` needs a rule of its own unless Halo reads it as one that only reads (since 3.6.0.46).** `date` and `sort` are
    not read so, and neither is `git branch --show-current`. Under `Bash(mkdir:*)`, `Bash(tar:*)`, `Bash(echo:*)`,
    `Bash(cat:*)` or `Bash(diff:*)` alone, `mkdir -p "backup/$(date +%F)"`, `tar czf "logs-$(date +%F).tgz" logs/`,
    `echo "$(date)"`, `echo "Branch: $(git branch --show-current)"`, `cat > notes.txt <<EOF` with a `$(date +%F)` in
    its body, and `diff <(sort a.txt) <(sort b.txt)` are asked in `default` and refused in `dontAsk`; 3.6.0.45 allowed
    them."
  - The evidence: Run through `PermissionEngine.decide` at 3.6.0.46's joined code and at tag `v3.6.0.45` in scratch
    folders, no shell started: each of the six lines under the one allow rule named for it is asked in default and
    acceptEdits and refused in dontAsk, and was allowed at the tag; `mkdir -p "backup/$(date +%F)"` is allowed once
    `Bash(date:*)` is there too (`halo_harness/permissions.py` `_allow_covers`, `is_read_only_bash_segment`). On
    Windows; the tests named ran on Linux too.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:824-825`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- **Two shapes are asked under allow rules that name their commands
    (since 3.6.0.46).** A group inside a substitution: `echo $( { touch x; } )` is asked under `Bash(echo:*)` and
    `Bash(touch:*)` (a group on its own, `{ echo a; touch x; }`, was asked in 3.6.0.45 too). And a here-document
    inside `$( )` whose body has a line that starts with its end word and goes on with a `)` (`EOF)`): bash 5.2 ends
    the body at such a line and runs what follows it, so Halo reads the line as one that never closes. For the first,
    the ask card saves a rule named after the brace beside the two others (`Bash(echo:*), Bash({:*), Bash(touch:*)`):
    under the three that line is allowed, and the same line with another command in the group is asked."
  - The evidence: Run through `PermissionEngine.decide` at 3.6.0.46's joined code and at tag `v3.6.0.45` in scratch
    folders, no shell started: `echo $( { touch x; } )` under `Bash(echo:*)` and `Bash(touch:*)` is asked in default
    (the tag allowed it); `{ echo a; touch x; }` and `(echo a; touch x)` under the same two rules are asked in default
    at both; the card's suggestion for the first is `Bash(echo:*), Bash({:*), Bash(touch:*)`, under which it is
    allowed and `echo $( { mkdir y; } )` is asked. The here-document shape is pinned by
    `tests/test_security_round7_reader.py` (seven texts, each asked under `Bash(echo:*)`); run in Git Bash 5.2.26 on
    Windows and in bash 5.2.21 on Linux (WSL), bash made the marker file of each of the seven, and of none of three
    texts whose line does not end the body. On Windows; the tests named ran on Linux too.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:824-825`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- **Under an Edit path deny rule, a Bash write to a target Halo
    cannot place is refused (since 3.6.0.46).** With any such rule, `Edit(.env)` for one, `echo x > $LOG`, `echo x >>
    logs/$(date +%F).log`, ``cat x.txt > `mktemp` `` and a loop's `cp "$f" "$f.bak"` are refused in every mode, `auto`
    and `bypassPermissions` too: the target may be any path. Write the path out (`echo x > logs/today.log`) to have it
    read. A `$` inside single quotes is read the same way, though bash takes it as text: `echo x > '$HOME'/notes.txt`
    is refused too. Under an Edit path ask rule, a workflow run's command consent lets no such Bash command run
    ([STUDIO-workflows.md](STUDIO-workflows.md#commands-without-asking-for-one-run-36032)): that refusal is tested on
    stand-ins only, in the engine's own check of a command's writes, and no real run has shown it. For a PowerShell
    write to a target Halo cannot place (`Set-Content $f x`; it places `$HOME`, `$env:USERPROFILE`, `$env:HOME` and
    `$PWD`) an Edit path rule does nothing, as in 3.6.0.45: under an ask rule consent lets it run."
  - The evidence: Run through `PermissionEngine.decide` at 3.6.0.46's joined code and at tag `v3.6.0.45` in scratch
    folders, no shell started with `Edit(.env)` as a deny rule: the five lines are denied in default, acceptEdits,
    dontAsk, plan, auto and bypassPermissions (the tag: asked in default and acceptEdits, allowed in auto); `echo x >
    out.txt`, `echo x > /tmp/out.$$` and `echo x > "$HOME/notes.txt"` are decided as at the tag; with no Edit path
    rule `echo x > $LOG` is decided as at the tag (`halo_harness/permissions.py` `_bash_write_deny_hit`). With
    `Edit(protected/**)` as an ask rule and a live grant, `halo_harness/crew/run_consent.py` `lift` leaves `echo
    checked >> $F` asked at the joined code and allowed it at the tag. Pinned by
    `tests/test_security_round7_paths.py`. On Windows; the tests named ran on Linux too. The words on PowerShell and
    on what is tested were written on 2026-12-30, after a reading of the pages made before this release's tag: asked
    of the same code in `auto` under `Edit(.env)` as a deny rule, `Set-Content $f x`, `Set-Content $env:TEMP\.env x`
    and `Set-Content "$dir/.env" x` are allowed, as without the rule, and `Set-Content $PWD/.env x` is denied; under
    `Edit(~/.env)`, `Set-Content $HOME/.env x` and `Set-Content $env:USERPROFILE\.env x` are denied
    (`halo_harness/permissions_ps.py`, `_expand` and `_targets`, the same at the tag). The records of the real runs of
    3.6.0.46's code before its tag hold no refusal of a write to a target Halo cannot place.
  - Corrected 2026-12-30, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:824-825`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- **An Edit rule for the files below a folder does not hold when the
    folder itself is removed or moved.** Under `Edit(build/**)` as a deny rule, `rm build/key.txt` is refused, and `rm
    -rf build` and `mv build old` are decided as with no rule: asked in `default`, allowed in `acceptEdits` and
    `auto`. The same for `Remove-Item -Recurse build` and `Move-Item build old` in PowerShell (asked in `default` and
    `acceptEdits`, allowed in `auto`), and as in 3.6.0.45. Halo holds the words of a command against the rule, not the
    files below a folder it names."
  - The evidence: Run through `PermissionEngine.decide` at 3.6.0.46's joined code and at tag `v3.6.0.45` in scratch
    folders, no shell started with `Edit(build/**)` as a deny rule in a project holding `build/key.txt`: the decisions
    are the ones the line gives, the same at the tag (`halo_harness/permissions.py` `_bash_write_deny_hit`,
    `halo_harness/permissions_ps.py` `write_hit`). On Windows only; not run on Linux or macOS.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:824-825`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- **An Edit ask rule does not ask about a shell write.** Under
    `Edit(.env)` as an ask rule, the Edit and Write tools are asked about in every mode but `dontAsk` (refused) and
    `bypassPermissions` (allowed). `echo x > .env` in Bash and `Set-Content .env x` in PowerShell are decided as with
    no rule: allowed in `auto`, and `echo x > .env` in `default` by an allow rule `Bash(echo:*)`. An Edit deny rule
    does refuse them, and a Read ask rule does ask about a shell reader (`cat .env`). As in 3.6.0.45. A workflow run's
    command consent does hold the rule: it lets no command run in which Halo sees a write to the rule's place (in a
    redirect, or as the operand of a writer such as `cp`, `tee` or `Set-Content`) and, since 3.6.0.46, no Bash command
    that writes to a target Halo cannot place
    ([STUDIO-workflows.md](STUDIO-workflows.md#commands-without-asking-for-one-run-36032)). A PowerShell write to a
    target Halo cannot place (`Add-Content $f checked`), and a write made by a program the command starts (`python -c
    "..."`), run under consent."
  - The evidence: Run through `PermissionEngine.decide` at 3.6.0.46's joined code and at tag `v3.6.0.45` in scratch
    folders, no shell started with `Edit(.env)` as an ask rule: the Edit and Write tools on `.env` are asked in
    default, acceptEdits, plan and auto, refused in dontAsk and allowed in bypassPermissions; `echo x > .env` and
    `Set-Content .env x` are asked in default, refused in dontAsk and allowed in auto, as with no rule, and `echo x >
    .env` under `Bash(echo:*)` is allowed in default; with `Edit(.env)` as a deny rule `echo x > .env` is denied in
    every mode; with `Read(.env)` as an ask rule `cat .env` is asked in default, acceptEdits, plan and auto. The same
    at the tag (`halo_harness/permissions.py`: the Bash and PowerShell branches hold a write against deny rules only).
    With `Edit(protected/**)` as an ask rule and a live grant, `halo_harness/crew/run_consent.py` `lift` leaves `echo
    checked >> protected/ledger.txt` and `Add-Content protected/ledger.txt checked` asked, at both. On Windows only;
    not run on Linux or macOS. The words on what consent holds were written again on 2026-12-30, after a reading of
    the pages made before this release's tag: asked of 3.6.0.46's code, with `Edit(protected/**)` as an ask rule what
    consent reads (`_bash_write_deny_hit` with `action="ask"`) is a hit for `echo checked >> protected/ledger.txt`,
    `cp a.txt protected/ledger.txt` and `tee protected/ledger.txt`, and none for `python -c
    "open('protected/ledger.txt','a').write('checked')"`; with `Edit(.env)` as an ask rule
    (`halo_harness/permissions_ps.py`, `write_hit`) it is a hit for `Set-Content .env x` and `Set-Content $PWD/.env
    x`, and none for `Set-Content $f x`.
  - Corrected 2026-12-30, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:824-825`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- **Under PowerShell allow rules, a line of two or more commands
    needs a rule for each of them, and some statements no cmdlet rule covers (since 3.6.0.46).** Under
    `PowerShell(Get-ChildItem:*)` alone, `Get-ChildItem -Recurse | Select-String "TODO"` and `Get-ChildItem (Join-Path
    $PWD 'src')` are asked in `default` and refused in `dontAsk`; 3.6.0.45 allowed them. A method call, an assignment,
    a redirection or a .NET call written as a statement of its own is asked whatever cmdlet rules you have:
    `ForEach-Object { $_.Name.ToUpper() }`, `ForEach-Object { $total += $_.Length }`, `ForEach-Object {
    [math]::Round($_.Length / 1kb) }` and `Where-Object { $_.LastWriteTime -gt (Get-Date).AddDays(-7) }` after a
    `Get-ChildItem |`. An exact rule for the whole line allows such a line. A method call in a command's arguments is
    asked in the same way (`Write-Output $x.Delete()`, `git commit -m $msg.Trim()`), and so is a variable, a string or
    a group followed by a member's name and `(` in the middle of a word (`Write-Output --opt=$x.M(1)`), which
    PowerShell reads as text. A rule with a `*` of its own (a pattern) is held against each command of the line too:
    `PowerShell(Get-ChildItem * | Measure-Object)` no longer allows `Get-ChildItem a.txt | Measure-Object`, which
    3.6.0.45 allowed. As before, `PowerShell(Get-ChildItem:*)` does not match a line whose first command name is
    followed straight by `;` (`Get-ChildItem;Remove-Item x`)."
  - The evidence: Run through `PermissionEngine.decide` at 3.6.0.46's joined code and at tag `v3.6.0.45` in scratch
    folders, no shell started: under `PowerShell(Get-ChildItem:*)` alone the two lines are asked in default and
    acceptEdits and refused in dontAsk (the tag allowed them) and allowed once `PowerShell(Select-String:*)` or
    `PowerShell(Join-Path:*)` is there too; `Get-ChildItem *.txt | ForEach-Object { $_.Name.ToUpper() }`,
    `Get-ChildItem | ForEach-Object { $total += $_.Length }` and the `[math]::Round` line under
    `PowerShell(Get-ChildItem:*)` and `PowerShell(ForEach-Object:*)`, and the `AddDays` line under rules for
    `Get-ChildItem`, `Where-Object` and `Get-Date`, are asked in default; the first is allowed under the exact rule
    `PowerShell(Get-ChildItem \*.txt | ForEach-Object { $_.Name.ToUpper\(\) })` at both, and under the same rule
    written with a plain `*` it is asked at the joined code and allowed at the tag; `Get-ChildItem a.txt |
    Measure-Object` under `PowerShell(Get-ChildItem * | Measure-Object)` is asked in default at the joined code and
    allowed at the tag, and `Get-ChildItem a.txt -Recurse` under `PowerShell(Get-ChildItem * -Recurse)` is allowed at
    both; `Get-ChildItem;Remove-Item x` under `PowerShell(Get-ChildItem:*)` is asked at both
    (`halo_harness/perm_ps_allow.py`; `halo_harness/permissions.py` `powershell_allow_matches`). Pinned by
    `tests/test_security_round7_powershell.py`. On Windows; the tests named ran on Linux too.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:824-825`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- **A PowerShell line Halo cannot read for the allow check is asked,
    whatever cmdlet rules you have (since 3.6.0.46).** For example a line with an unclosed quote, comment, group or
    block, and one nested deeper than 16; the line `git --% status ; Remove-Item x`, which PowerShell reads as one
    `git` command with the rest as its text; and, in a line of more than one command, a backtick or a quote inside a
    command word, and a call through `&` or `.` on a variable or through `&` on a string. 3.6.0.45 allowed each of
    these under the same rules. An exact rule that names the whole line and a bare `PowerShell` rule allow such a
    line, as before. Halo's reading of a PowerShell line was checked against the parser of Windows PowerShell 5.1;
    PowerShell 7 was not tried."
  - The evidence: Run through `PermissionEngine.decide` at 3.6.0.46's joined code and at tag `v3.6.0.45` in scratch
    folders, no shell started, each under an allow rule for every cmdlet the line names: `Get-ChildItem |
    Select-String "TODO` (a quote left open), `Get-ChildItem | ForEach-Object { $_.FullName` (a block), `Get-ChildItem
    . ; Get-Date <# open` (a comment), `Get-ChildItem (Join-Path $PWD 'src'` (a group), `Write-Output` with `Get-Date`
    inside 17 pairs of parentheses (allowed inside 16), ``Get-ChildItem | R`emove-Item x``, `Get-ChildItem . ; & $x`,
    `Get-ChildItem . ; & "x.exe"` and `Get-ChildItem . ; . $x` are asked in default; the tag allowed each under those
    rules. `Write-Output 'abc` (one command, its quote left open) under `PowerShell(Write-Output:*)` is asked in
    default (the tag allowed it) and allowed at both under the exact rule `PowerShell(Write-Output 'abc)` and under a
    bare `PowerShell` rule; `& $cmd x` alone under `PowerShell(&:*)` is allowed at both; `git --% status ; Remove-Item
    x` under `PowerShell(git:*)`, alone or with `PowerShell(Remove-Item:*)`, is asked in default (the tag allowed it)
    and allowed at both under the exact rule for its whole text and under a bare `PowerShell` rule, `git --% status`
    under `PowerShell(git:*)` is allowed at both, and Windows PowerShell 5.1's parser reads one command, `git`, in
    each (`halo_harness/perm_ps_allow.py` `read`, `DEPTH`). How PowerShell reads a line was asked of Windows
    PowerShell 5.1's own parser (`Parser.ParseInput`, nothing run) for the lines of this round; PowerShell 7 was not
    installed and not tried. On Windows; the tests named ran on Linux too.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:824-825`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- **The ask card cannot save a rule for every line.** Its answer is
    cut at `, ` into one rule each. For a PowerShell line that only an exact rule covers and that holds a `, ` or a
    line break, the card shows cmdlet rules, and the line is asked again the next time (`Get-ChildItem | Select-Object
    Name, @{Name='KB'; Expression={...}}` with a `[math]::Round(...)` in the braces); an exact rule you write into the
    settings file yourself allows it. Where such a line has a method call in a command's arguments (`Get-ChildItem |
    ForEach-Object { Write-Output $_.Name.Split(', ') }`), the card shows only the rule for the line's first command."
  - The evidence: Run through `PermissionEngine.decide` at 3.6.0.46's joined code and at tag `v3.6.0.45` in scratch
    folders, no shell started: for `Get-ChildItem | ForEach-Object { Write-Output $_.Name.Split(', ') }` the
    decision's suggested rule is `PowerShell(Get-ChildItem:*)`, and under that rule the line is asked in default. Run
    through `PermissionEngine.decide` at 3.6.0.46's joined code and at tag `v3.6.0.45` in scratch folders, no shell
    started: for `Get-ChildItem | Select-Object Name, @{Name='KB'; Expression={[math]::Round($_.Length / 1kb, 2)}}`
    the decision's suggested rule is `PowerShell(Get-ChildItem:*), PowerShell(Select-Object:*)` and under those two
    rules the line is asked in default; for `Get-ChildItem |` + a line break + `ForEach-Object { $_.Name.ToUpper() }`
    it is `PowerShell(Get-ChildItem:*), PowerShell(ForEach-Object:*)`, asked likewise; the first line under one exact
    rule for its whole text (its `(` and `)` escaped) is allowed in default at both (`halo_harness/permissions.py`
    `suggest_rule`; the answer is cut at `, ` in `halo_harness/tui/app.py` `resolve_permission_decision` and
    `halo_harness/remote/base.py` `answer_permission`, read in the code). The card itself was not clicked for this
    entry. On Windows only.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:824-825`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- **A PowerShell line Halo cannot read as PowerShell does is held
    against deny, ask, Read and Edit rules in rougher pieces (since 3.6.0.46).** That is, for example, a line with an
    unclosed quote, bracket, block or comment, or with nesting deeper than 16. The pieces are the text after each `)`
    and `}` that closes at the top level (the first 256 of them, each cut at its line's end and at 1,024 characters)
    and each line of the command. A cmdlet's name at the start of such a piece is refused or asked about even where
    PowerShell would not run it: `git commit -m @'`, a line `Remove-Item is fixed`, then `'@ ; Write-Output 'oops` is
    refused under a deny rule `PowerShell(Remove-Item:*)`, where 3.6.0.45 allowed it in `auto`; PowerShell itself does
    not parse that line. Past those limits the line is read without these pieces."
  - The evidence: Run through `PermissionEngine.decide` at 3.6.0.46's joined code and at tag `v3.6.0.45` in scratch
    folders, no shell started: the three-line `git commit` text with the open quote at its end is denied in every mode
    under a deny rule `PowerShell(Remove-Item:*)` (the tag: asked in default, allowed in auto), and the same
    here-string in a line with no open quote is decided as at the tag (`halo_harness/perm_ps_allow.py` `statements`,
    `_coarse`, `_TAILS`, `_TAIL`, `DEPTH`). That PowerShell does not parse the line was asked of Windows PowerShell
    5.1's parser (`Parser.ParseInput`, nothing run). The limits 256 and 1,024 were read in the code, not run to. On
    Windows; the tests named ran on Linux too.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/KNOWN-LIMITS.md:824-825`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "- **A permission decision on a very large PowerShell line takes
    longer than in 3.6.0.45.** Measured on one Windows PC with three deny rules in `auto`: a 400-line script of 37,000
    characters took 0.4 s to decide in 3.6.0.45 and 0.75 s in 3.6.0.46; a made-up line of 200 groups nested 20 deep
    (8,400 characters) took 13 s and 23 s. An everyday line (23 lines of up to 111 characters were timed) took about
    0.7 ms in 3.6.0.45 and takes about 1.4 ms."
  - The evidence: Timed on 2026-12-29 on the PC with `PermissionEngine.decide` in `auto` under deny rules
    `PowerShell(Remove-Item:*)`, `Read(.env)` and `Edit(.env)`, once each, at tag `v3.6.0.45` and at 3.6.0.46's joined
    code: 0.415 s and 0.745 s for the script, 13.5 s and 23.4 s for the nested line. The 23 everyday lines, 20 times
    each, in three runs: 0.60 to 0.68 ms a decision at the tag and 1.34 to 1.45 ms at the joined code, timed while
    other jobs ran on the PC. On Windows only; not timed on Linux or macOS.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/MODELS-engines.md:64-65`**
  - Was: "Every managed server (an engine, llama-server, mlx, the speech servers) gets a tool child's environment:
    Halo's provider keys left out, its own key added."
  - Now: "The key and every request travel as plain HTTP: a trusted network only. Every managed server (an engine,
    llama-server, mlx, the speech servers) gets a tool child's environment, with Halo's provider keys left out. Strata
    and TensorFold also get their own key, and FreeToken gets it only with `--lan`; llama-server and mlx as `halo
    local serve` or the Local page start them, and the speech servers, get no key
    ([KNOWN-LIMITS.md](KNOWN-LIMITS.md#security))."
  - The evidence: Read in 3.6.0.46's joined commit, unchanged since the tag: `_start` in
    `halo_harness/engines/launch.py` gives an engine an `http://` address and adds a key only where
    `halo_harness/engines/descriptors.py` names one (Strata's key variable, TensorFold's key file, FreeToken's
    variable only with `--lan`). llama-server and mlx_lm.server (`halo_harness/providers/local_server.py`,
    `halo_harness/providers/local_runtime.py`) and the speech servers (`halo_harness/voice/launch.py`) are started
    with `child_env()` and no key argument. Not run, and no traffic was watched.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/ORCHESTRA.md:1055-1056`**
  - Was: "The routes sit under `/api/orchestra/` behind the same loopback, origin and token guard as every Studio
    route."
  - Now: "The routes sit under `/api/orchestra/` behind the same loopback, origin and token guard as the rest of
    `/api/`."
  - The evidence: Read in 3.6.0.46's joined commit, unchanged since the tag: every `/api/` request goes through
    `_guard` in `halo_harness/studio/server.py` (a loopback caller, Studio's own Host and Origin, the launch token).
    `/api/events` takes the token in the query, and a pack's bundle module takes a key derived from it. The page and
    its script files (`_static`) ask for no token, so "every Studio route" said more than the code does. Not run.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/PACKS.md:339-340`**
  - Was: "A repo's pack with the same id as one of yours is the one used (doctor says so)."
  - Now: "A repo's pack with the same id as one of yours is the one used (doctor says so), unless yours is enabled:
    since 3.6.0.46 yours stays the one used, and doctor names the repo's copy as not used. To use the repo's copy
    instead, run `halo pack disable <id>`, then `halo pack enable <id>` in that repo (disable clears the grants you
    gave yours)."
  - The evidence: 3.6.0.46 changes `halo_harness/packs/discover.py` `discover`: a home pack whose state record is
    enabled and names its folder stays the one used, and the repo's folder goes into its `shadowed` list, which
    `halo_harness/packs/doctor.py` reports as "is not used". Pinned by `tests/test_packs_conflicts.py`. A probe on
    2026-12-28 in a scratch home showed it, and that after `halo pack disable` the repo's copy is used and `halo pack
    enable` enables it. Not run on Linux or macOS.
  - Corrected 2026-12-28, in 3.6.0.46.
- **`docs/PACKS.md:722-725`**
  - Was: "A pack asks for what its contributions need: `mcp:<server>` for each MCP server (and `network` for one
    reached by a url), `hooks` for its hooks, `bash`, `network` and `home-write` for its own code and its agents'
    `tools.needs` (a 1.x pack's bios'), `hooks` for a policy hook (3.3.10.0 R1), and `services` for a program the
    supervisor keeps running (3.3.13.0 R3)."
  - Now: "A pack asks for what its contributions need: `mcp:<server>` for each MCP server (and `network` for one
    reached by a url), `hooks` for its hooks, `bash`, `network` and `home-write` for its own code and its agents'
    `tools.needs` (a 1.x pack's bios'), `hooks` for a policy hook (3.3.10.0 R1), `services` for a program the
    supervisor keeps running (3.3.13.0 R3), and `setup-check` for its Setup checks (3.6.0.46: only a pack Halo does
    not ship needs it; each check block asks for it by itself)."
  - The evidence: 3.6.0.46: `halo_harness/packs/grants.py` `implied` adds `setup-check` for each Setup check block of
    a pack Halo does not ship, whether or not `permissions:` lists it, and none for a shipped pack. Pinned by
    `tests/test_setup_packs_api.py` and `tests/test_pack_first_run.py` (a shipped pack does not request it). Not run
    on Linux or macOS.
  - Corrected 2026-12-28, in 3.6.0.46.
- **`docs/PACKS.md:728-729`**
  - Was: "Grants add up across `enable` calls and live in state.json; `disable` clears them."
  - Now: Added after it, nothing removed: "Since 3.6.0.46 `bash` is also what a pack's skills and prompt commands need
    for the `Bash`, `BashOutput`, `PowerShell` and `TaskStop` entries of their `allowed-tools:`. Until the pack holds
    it those entries are not granted (its other entries are), the item's pre-run `` !`cmd` `` lines are decided as
    those of a folder you have not trusted ([SLASH-COMMANDS-tui.md](SLASH-COMMANDS-tui.md)), and one line names the
    pack; `halo pack grant <id> bash` gives it when the pack requests it. An item with none of these four in its
    `allowed-tools:` is not affected. In a folder you have not trusted, a pack's skills and commands get no entry at
    all from `allowed-tools:`, with `bash` or without ([CONFIG.md](CONFIG.md), under **Trust**)."
  - The evidence: Read `halo_harness/tools/skill_gate.py` (`judge`: the folder's trust first, then
    `_pack_without_bash` and `_bash`, whose tools are `TABLE["bash"]` in `halo_harness/isolation/capabilities.py`) and
    `halo_harness/packs/grants.py` (`grant`, `_not_requested`). Pinned by `tests/test_skill_untrusted.py` and
    `tests/test_security_round7_skills.py` (items 1 and 3). Run on Windows only.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/PACKS.md:734-735`**
  - Was: "`services` and `hooks` run its programs with your rights (they can read what you can, Halo's key file
    included)."
  - Now: "`services`, `hooks` and `setup-check` (3.6.0.46) run its programs with your rights (they can read what you
    can, Halo's key file included)."
  - The evidence: 3.6.0.46: `setup-check` is one of the grants that run a pack's code (`halo_harness/packs/grants.py`
    `POWER`), and its line says "its Setup checks run as programs when you press Run, with your rights: they can read
    what you can, Halo's key file included" (`WHAT`); the explicit yes the next sentence names applies to it. Pinned
    by `tests/test_setup_packs_api.py`.
  - Corrected 2026-12-28, in 3.6.0.46.
- **`docs/POOL.md:195-196`**
  - Was: "The controller's llama-server listens on its LAN address so peers can reach it, behind a key generated at
    every Warm and handed only to paired peers."
  - Now: "The controller's llama-server listens on its LAN address so peers can reach it, behind a key generated at
    every Warm and handed only to paired peers; the key, the prompts and the replies travel as plain HTTP, so someone
    who can watch this network's traffic can read them."
  - The evidence: Read in the code at tag `v3.6.0.45` by two readers, one after the other (a security review on
    2026-12-28); the controller's address is built as `http://` (`halo_harness/local_pool/launch.py`). No traffic was
    watched.
  - Corrected 2026-12-28, in 3.6.0.46.
- **`docs/README.md:179`**
  - Was: "- [ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md) (Architecture: permissions, hooks and MCP):
    read this when you change permission rules and modes, the hooks protocol, or how MCP servers start and cache."
  - Now: Added after it, nothing removed: "- [ARCHITECTURE-shell.md](ARCHITECTURE-shell.md) (Architecture: how Halo
    reads a shell line): read this when you change how Halo reads a Bash or PowerShell line for your rules, its paths,
    or its git and gh reads."
  - The evidence: `tests/test_docs_map.py` requires every doc under `docs/` in `docs/README.md` under one task
    heading, its line ending in the doc's own 'Read this when' sentence; this line sits under the architecture entry
    with the other parts. test_docs_map 4/4 on a scratch copy.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/REVIEW.md:37`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "Since 3.6.0.46 the `git` Halo runs for a review fetches nothing
    (with an older git, see [KNOWN-LIMITS.md](KNOWN-LIMITS.md#security)). In a partial clone (`git clone
    --filter=blob:none`), a target that needs files not on this computer yet ends with `git diff failed:` and git's
    reason; run the same `git diff` yourself once (your git downloads them) and review again. In a folder you have not
    trusted (a worktree of a trusted repository counts as trusted), the diff is read without the diff converters
    (`textconv`) that the folder's own git config names, so such a file shows its raw text; when the folder or one of
    its submodules names one, a submodule's changes show as `Subproject commit` lines. A pull request (`#123`) is read
    with `gh`, as before."
  - The evidence: `halo_harness/review/target.py` `_git` takes its argv from `git_own.command` (git's transports off,
    `GIT_NO_LAZY_FETCH=1`; `--no-textconv` and `--submodule=short` for a diff where an untrusted folder or its
    submodule names a textconv driver); `_pr_target` runs `gh` directly. Pinned by `tests/test_security_round6b.py`
    and `tests/test_security_round7_submodules.py` (`test_a_submodule_diff_runs_no_diff_converter_of_the_submodule`).
    Run on Windows with git 2.45.1; no real pull request was reviewed.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/SLASH-COMMANDS-tui.md:295-300`**
  - Was: "Inside a `` !`cmd` `` span the value goes in as the span's shell reads it (3.2.1.0 R5, the rule a plugin
    hook's shell `command` has): forward slashes on Windows (Git Bash), quoted when it holds a space or another
    character the shell reads, escaped inside the command's own `"..."` or `'...'`; the rest of the body gets the
    value as it is."
  - Now: "Inside a `` !`cmd` `` span the value goes in as the span's shell reads it (3.2.1.0 R5): forward slashes on
    Windows (Git Bash), quoted when it holds a space. Since 3.6.0.46 a value with any character but letters, digits,
    spaces and `_ . / : @ % + = , ~ -` (a folder named `O'Brien` or `notes (old)`) is not put into a span: the span is
    not run and stops the skill with `pre-execution command not permitted`, naming the variable (your own skills too).
    The rest of the body gets the value as it is."
  - The evidence: 3.6.0.46 round two: `halo_harness/commands/registry.py` `_fill_span` raises `_UnfilledValue` for a
    `${CLAUDE_...}` value in a span whose `shell_path` form holds another character, and `run_preexec_commands`
    returns `pre-execution command not permitted: <span> (the value of ${NAME} holds a character other than ...)`; the
    skill's text around the spans is filled as before. The values are the skill's folder, the session id, the project
    folder and the effort (`halo_harness/commands/skills.py`, `halo_harness/tools/skill.py`). Pinned by
    `tests/test_security_round7_skills.py`. Not run on Linux or macOS by me.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/SLASH-COMMANDS-tui.md:306-309`**
  - Was: "frontmatter `allowed-tools: Bash(...)` entries are registered as temporary session allow rules first,
    cleared again at the next user message. An unpermitted or nonzero-exit command **aborts the whole invocation**."
  - Now: Added after it, nothing removed: "Those entries are registered only for your own commands and skills
    (`~/.claude/commands`, `~/.claude/skills`, in any folder; since 3.6.0.46 a project's skill that links to one of
    yours is the project's) and for a project's, a plugin's or an enabled pack's in a folder you have trusted (what
    makes a folder trusted: [CONFIG.md](CONFIG.md), under **Trust**; skills since 3.3.13.1, commands since 3.6.0.46;
    since 3.6.0.46 a skill found in a parent folder's `.claude/skills` needs that parent folder trusted too); since
    3.6.0.46 a pack's `Bash`, `BashOutput`, `PowerShell` and `TaskStop` entries also need its `bash` grant
    ([PACKS.md](PACKS.md), "Grants"). Any other command or skill gets none of them, its spans are decided like any
    Bash call, and when it declares `allowed-tools` its text ends with a line saying why. The model's `Skill` call to
    such a skill with spans is asked, every span on the card (since 3.6.0.46 a read-only one too), in default,
    acceptEdits and plan mode; dontAsk refuses it; auto and bypassPermissions decide each span as a Bash call; a span
    refused as a Bash call refuses the call in every mode. Your yes on the card runs those spans once. A typed `/name`
    has no card: a span your rules and mode allow without asking runs (a read-only one such as `cat notes.txt`, in
    every mode), any other stops it with `pre-execution command not permitted`. Since 3.6.0.46 a typed `/name` is
    expanded once: a `` !`...` `` in a span's output (a printed file) or in an MCP prompt's text goes to the model as
    text and is not run; and the spans are the ones written in the body (with the typed arguments in), found before
    any `${CLAUDE_...}` value is filled in, so a filled value does not make one."
  - The evidence: Read `halo_harness/tools/skill_gate.py` (`judge`: `_found_inside` and `_inside` for his own skills,
    `_holders` for the folder that holds the item's `.claude`, `_bash` with the bash grant's tools from
    `halo_harness/isolation/capabilities.py`; `gate`, `for_slash`), `halo_harness/commands/custom.py`,
    `halo_harness/commands/skills.py` and `halo_harness/commands/registry.py`; pinned by
    `tests/test_skill_untrusted.py` and `tests/test_security_round7_skills.py`. A probe of `judge` on 2026-12-29 in a
    scratch home: a project skill linking to his own skill kept nothing in an untrusted folder, a parent folder's
    skill kept nothing until that folder was trusted. Run on Windows only.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/STUDIO-builder.md:34`**
  - Was: "a git repo), removed when the run ends. Your working tree is never touched."
  - Now: Added after it, nothing removed: "Since 3.6.0.46, in a folder you have not trusted (a worktree of a trusted
    repo counts as trusted), the copy is made and removed without the folder's own git filters, hooks (its
    `post-checkout`) and `core.fsmonitor` program: a file under such a filter is copied as the commit stores it.
    There, a partial clone whose last commit has files not on this computer yet gets the empty folder."
  - The evidence: `halo_harness/crew/trial_run.py` `_git` (add, remove, prune) uses `git_own.command(...,
    filters=True)` when `project_gate.trusted` is false, and `throwaway` falls back to an empty folder when the add
    fails. Pinned by `tests/test_security_round7_owngit.py`
    (`test_try_it_copy_runs_no_program_of_an_untrusted_folder`). Run on Windows with git 2.45.1; not run on macOS.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/STUDIO-local-pool.md:86-87`**
  - Was: "All under `local/` (studio/pool_api.py and, 3.3.8.0 R3, studio/pool_act_api.py; dispatched by
    studio/local_api.py), the same guard as every Studio route; each answer carries `cli`, the `halo pool` line that
    does the same:"
  - Now: "All under `local/` (studio/pool_api.py and, 3.3.8.0 R3, studio/pool_act_api.py; dispatched by
    studio/local_api.py), the same guard as the rest of `/api/`; each answer carries `cli`, the `halo pool` line that
    does the same:"
  - The evidence: Read in 3.6.0.46's joined commit, unchanged since the tag: every `/api/` request goes through
    `_guard` in `halo_harness/studio/server.py`, and the page and its script files (`_static`) ask for no token, so
    "every Studio route" said more than the code does. Not run.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/STUDIO-local-routes.md:18-19`**
  - Was: "Studio's API under `/api/local/` (`halo_harness/studio/local_api.py`), the same loopback / origin / token
    guard as every Studio route; never a model call:"
  - Now: "Studio's API under `/api/local/` (`halo_harness/studio/local_api.py`), the same loopback / origin / token
    guard as the rest of `/api/`; never a model call:"
  - The evidence: Read in 3.6.0.46's joined commit, unchanged since the tag: every `/api/` request goes through
    `_guard` in `halo_harness/studio/server.py`, and the page and its script files (`_static`) ask for no token, so
    "every Studio route" said more than the code does. Not run.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/STUDIO-local-voice.md:69-71`**
  - Was: "All under `local/` (studio/voice_api.py and studio/voice_act_api.py, dispatched by studio/local_api.py), the
    same loopback / origin / token guard as every Studio route; never a model call -- the speech servers and the
    session do the work."
  - Now: "All under `local/` (studio/voice_api.py and studio/voice_act_api.py, dispatched by studio/local_api.py), the
    same loopback / origin / token guard as the rest of `/api/`; never a model call -- the speech servers and the
    session do the work."
  - The evidence: Read in 3.6.0.46's joined commit, unchanged since the tag: every `/api/` request goes through
    `_guard` in `halo_harness/studio/server.py`, and the page and its script files (`_static`) ask for no token, so
    "every Studio route" said more than the code does. Not run.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/STUDIO-security.md:27-28`**
  - Was: "A request without it, or with a wrong one, is a 401 (by design; tested on stand-ins)."
  - Now: "An API request without it, or with a wrong one, is a 401 (by design; tested on stand-ins). - **The page
    itself is served without the token.** Any program on this computer, from any account, that connects to Studio's
    port gets the page, and the page names the newest live session's id, the running packs' sections, whether a
    provider is set up and the saved theme; a program that sends a browser's navigation headers also gets the salt of
    the owner proof. None of these lets a request through without the token, and a page on another site is not given
    the answer (read in the code; not run). On a computer other people also sign in to, stop Studio (`halo studio
    --stop`) when you are not using it."
  - The evidence: Read in the code at tag `v3.6.0.45` by two readers, one after the other (a security review on
    2026-12-28); the route that serves the page and its script files asks for a caller on this machine and Studio's
    own Host name and for no token (`halo_harness/studio/server.py` `_static`), and writes those attributes into the
    page (`halo_harness/studio/session_open.py`, `halo_harness/studio/owner_proof.py`); every `/api/` route asks for
    the token. Not run.
  - Corrected 2026-12-28, in 3.6.0.46.
- **`docs/STUDIO-security.md:52-54`**
  - Was: "It sits behind the same bearer-token guard as every other route, so only the page `halo studio` opened can
    use it."
  - Now: "It sits behind the same bearer-token guard as the rest of `/api/`, so only the page `halo studio` opened can
    use it."
  - The evidence: Read in 3.6.0.46's joined commit, unchanged since the tag: `POST /api/sessions/<sid>/command` goes
    through `_guard` in `halo_harness/studio/server.py` like every `/api/` request, while the page and its script
    files (`_static`) ask for no token (this section's entry for `docs/STUDIO-security.md:27-28` says so on this
    page). Not run.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/STUDIO-security.md:84-85`**
  - Was: "with one line saying how to build the UI). The built bundle contains no `http://` or `https://` URL at all
    (a CI test checks)."
  - Now: Added after it, nothing removed: "Since 3.6.0.46 a file name in the address that holds a backslash, a colon
    or a NUL (also written `%5C`, `%3A`, `%00`) is a 404 before the name is looked up on the disk (on Windows such a
    name could point to a network share or a drive); a `..` is still held by the check that the file is one of the
    built files."
  - The evidence: Read in `halo_harness/studio/server.py` `_static`: the name is decoded (`unquote`), and one that
    holds a backslash, a colon or a NUL is answered 404 before `resolve()`; every other name is still served only when
    it resolves below `static/dist/`. Pinned by `tests/test_studio_dist.py` (not run for this entry).
  - Corrected 2026-12-28, in 3.6.0.46.
- **`docs/STUDIO-session.md:158-160`**
  - Was: "Studio serves it at `GET /api/sessions/<sid>/trace.md` (`text/markdown`), behind the same token as every
    route."
  - Now: "Studio serves it at `GET /api/sessions/<sid>/trace.md` (`text/markdown`), behind the same token as the rest
    of `/api/`."
  - The evidence: Read in 3.6.0.46's joined commit, unchanged since the tag: `GET /api/sessions/<sid>/trace.md` goes
    through `_api` and `_guard` in `halo_harness/studio/server.py`, and the page itself (`_static`) asks for no token,
    so "every route" said more than the code does. Not run.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/STUDIO-setup.md:189`**
  - Was: "a static `rg` (ripgrep's own release) in `~/.local/bin`,"
  - Now: "a static `rg` (ripgrep's own release; since 3.6.0.46 kept only when the download matches the sha256 GitHub
    lists for it) in `~/.local/bin`,"
  - The evidence: 3.6.0.46 adds the check (`halo_harness/linux_fixes.py`). Its tests
    (`tests/test_security_round6f.py`) feed a made-up release and archive: a wrong sha256, none at all, and an `rg`
    that does not run each end with the package manager's line and leave no `rg` behind; a matching one installs. Not
    run against ripgrep's real release on a Linux machine; its newest release (16.0.0) listed a sha256 for every Linux
    file when GitHub was asked on 2026-12-28.
  - Corrected 2026-12-28, in 3.6.0.46.
- **`docs/STUDIO-setup.md:228`**
  - Was: "job (on the Check page too, under **From packs**, unticked), a **note** has **Mark as read**, any block
    **Skip**. Routes: `GET setup/packs`, `GET|POST setup/packs/<id>/<block>` and the state's `packs`
    (`studio/setup_packs_api.py`); `?block=pack:<id>:<block>` opens one."
  - Now: Added after it, nothing removed: "3.6.0.46: a check of a pack Halo does not ship runs only once you grant it
    `setup-check` (`halo pack enable <id> --grant setup-check`). Until then its block, and its row under **From
    packs**, still show; **Run this check**, or a Check run with that row ticked, answers with one line naming that
    command and runs nothing."
  - The evidence: 3.6.0.46: `halo_harness/studio/setup_packs_api.py` still lists the block (with a `needs` line) and
    answers its POST with 422 and the line naming `halo pack enable <id> --grant setup-check`;
    `halo_harness/studio/setup_check_api.py` answers a Check run that names it the same way before any job starts.
    Studio's page draws the block and the From packs row from that list and shows the refusal's lines
    (`halo_harness/studio/ui/src/routes/setup/PackBlocks.tsx`, `Check.tsx`, `checkStore.ts`, `packSetup.ts`). Pinned
    by `tests/test_setup_packs_api.py`. Read only: not run in a browser.
  - Corrected 2026-12-28, in 3.6.0.46.
- **`docs/STUDIO-workflows.md:51`**
  - Was: "are the workflow's, each spawned as a child. An ask is answered no and listed."
  - Now: Added after it, nothing removed: "Since 3.6.0.46 the copy is made as an agent's is: in a folder you have not
    trusted (a trusted repo's worktree counts as trusted), without the folder's own git filters, hooks and
    `core.fsmonitor` program."
  - The evidence: `halo_harness/crew/trial_flow.py` makes the copy with `crew/trial_run.py` `throwaway`, the same call
    as an agent's Try it (`crew/trial.py`). Pinned by `tests/test_security_round7_owngit.py`.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/STUDIO-workflows.md:261-264`**
  - Was: "A command with a redirect (`2>/dev/null` too), a `$(...)`, a backquote or a path before the program's name
    is not read as one that only reads, so it is asked about: in Studio runs on 3.6.0.43's tag, and in one on
    3.6.0.44's tag (`rc3644/SD`, its first run), such reads of an agent without consent were refused."
  - Now: Added after it, nothing removed: "Since 3.6.0.46 these are not read as ones that only read either: a git
    command in a repository whose own config names a program (`git lfs install --local` writes one) or after a `cd`
    Halo cannot follow (`cd "$X"`), and a `git`, `gh` or `find` command with a `$'..'` quote ([the whole
    list](ARCHITECTURE-shell.md#the-git-and-gh-commands-that-only-read))."
  - The evidence: Run through `PermissionEngine.decide` at the joined commit `c4bb2a92` and at tag `v3.6.0.45`
    (`halo_harness/permissions.py` `is_read_only_bash_segment`, `_git_runs_repo_program`;
    `halo_harness/perm_gitconfig.py`): `git status` in a scratch repository with a local filter driver, `cd "$X" &&
    git status`, `git log --format=$'%H\t%s'`, `find . -name $'*.py'` and `gh pr list --search $'x'` are asked in
    default and refused in plan and dontAsk; the tag allowed each in every mode. Pinned by `tests/test_permissions.py`
    and `tests/test_review3_c4.py`, not run for this entry. No workflow run was made for it. On Windows only; not run
    on Linux or macOS.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/STUDIO-workflows.md:292`**
  - Was: "calls, so where nobody can answer those are refused."
  - Now: Added after it, nothing removed: "Since 3.6.0.46, while you have an ask rule for changes to a path, it also
    lets no Bash command run that writes to a target Halo cannot place (`echo checked >> $F`); 3.6.0.45 let it run
    ([more](ARCHITECTURE-shell.md#command-consent)). That refusal is tested on stand-ins only: no real run has shown
    it."
  - The evidence: Run through `PermissionEngine.decide` and then `halo_harness/crew/run_consent.py` `lift` with a live
    grant, at 3.6.0.46's joined code and at tag `v3.6.0.45`, in acceptEdits with `Edit(protected/**)` as an ask rule:
    `echo checked >> $F`, `echo checked >> "$DIR/ledger.txt"`, `echo checked >> $(echo protected)/ledger.txt`, ``echo
    checked >> `echo protected`/ledger.txt``, `pytest -q 2>&1 | tee $LOG` and a loop's `cp "$f" "$f.bak"` stay asked
    at the joined code and were allowed by consent at the tag; `echo checked >> protected/ledger.txt` and `Add-Content
    protected/ledger.txt checked` stay asked at both; `if ($ok) { 'a' } Add-Content protected/ledger.txt checked` and
    `$r = Add-Content protected/ledger.txt checked -PassThru` stay asked at the joined code and were allowed by
    consent at the tag; `echo checked >> out.txt`, `python -m unittest > /tmp/out.$$`, `Add-Content $f checked` and
    `python -m unittest | Out-File $env:TEMP\o.txt` are allowed by consent at both, and with no rule every one is
    (`halo_harness/permissions.py` `_bash_write_deny_hit` with `action="ask"`). The Bash lines are pinned by
    `tests/test_security_round7_paths.py`; no test pins the two PowerShell lines after a keyword's block or with
    assigned output. No model and no workflow was run for this entry. On Windows; the tests named ran on Linux too.
    The sentence on how it is tested was added on 2026-12-30, after a reading of the pages made before this release's
    tag: the records of the real runs of 3.6.0.46's code before its tag (2026-12-29) hold no refusal of a write to a
    target Halo cannot place; the one run in each set with an ask rule for changes made no such command.
  - Corrected 2026-12-30, in 3.6.0.46.
- **`docs/STUDIO-workflows.md:323-325`**
  - Was: "A path rule holds for a command only where Halo can read the path in it (a redirect, `cp`, `mv`, `tee` and
    the like), not inside a program the command starts (`python -c "..."`)."
  - Now: "A path rule sees only the command's own text (a redirect, `cp`, `mv`, `tee` and the like), not what a
    program the command starts does (`python -c "..."`)."
  - The evidence: 3.6.0.46 holds a Bash write to a target Halo cannot place against an Edit path rule
    (`halo_harness/permissions.py`, `_bash_write_deny_hit`; `tests/test_security_round7_paths.py`): asked of that code
    on Windows, `echo x > $LOG` under a deny rule `Edit(.env)` is refused in `default`, `auto` and
    `bypassPermissions`. So "only where Halo can read the path in it" said less than the code does. A path inside
    `python -c "..."` is still not seen: `python -c "open('protected/ledger.txt','a').write('checked')"` is allowed in
    `auto` under a deny rule `Edit(protected/**)`. Found by a reading of the pages made before this release's tag.
  - Corrected 2026-12-30, in 3.6.0.46.
- **`docs/STUDIO.md:25`**
  - Was: "One Studio per machine (3.0.2.0): while it serves, `~/.halo/studio.json` holds its pid, port and token
    (private), and a second `halo studio` reuses that instance (prints its URL, opens the browser) instead of starting
    another."
  - Now: "One Studio per machine (3.0.2.0): while it serves, `~/.halo/studio.json` holds its pid, port and token
    (private), and a second `halo studio` reuses what answers on that port (prints its URL, opens the browser) instead
    of starting another; after a Studio that ended without closing, another program can be what answers
    ([KNOWN-LIMITS.md](KNOWN-LIMITS.md#security))."
  - The evidence: Read in the code at tag `v3.6.0.45` by two readers, one after the other (a security review on
    2026-12-28); `existing_url` and `stop` in `halo_harness/studio/launch.py` check that something answers on the port
    `studio.json` names, and not the process id and start time the file also records. Not run: no other program was
    put on a dead Studio's port.
  - Corrected 2026-12-28, in 3.6.0.46.
- **`docs/TROUBLESHOOTING.md:62-63`**
  - Was: "`halo init` offers to install a static binary into `~/.local/bin` straight from ripgrep's own GitHub
    releases (Linux only);"
  - Now: "`halo init` offers to install a static binary into `~/.local/bin` straight from ripgrep's own GitHub
    releases (Linux only; since 3.6.0.46 it is kept only when the download matches the sha256 that GitHub lists for
    it, and one that does not run is removed);"
  - The evidence: 3.6.0.46 adds the check (`halo_harness/linux_fixes.py`). Its tests
    (`tests/test_security_round6f.py`) feed a made-up release and archive: a wrong sha256, none at all, and an `rg`
    that does not run each end with the package manager's line and leave no `rg` behind; a matching one installs. Not
    run against ripgrep's real release on a Linux machine; its newest release (16.0.0) listed a sha256 for every Linux
    file when GitHub was asked on 2026-12-28.
  - Corrected 2026-12-28, in 3.6.0.46.
- **`docs/TROUBLESHOOTING.md:218-221`**
  - Was: "it's pending first-time approval; either add it to `enabledMcpjsonServers`/set `enableAllProjectMcpServers`
    in settings, or approve it interactively (`/mcp` in the TUI). A `-p` run auto-approves a `.mcp.json` server
    (there's no one to ask),"
  - Now: "it's pending first-time approval; approve it interactively (`/mcp` in the TUI), or, in a folder you trusted,
    add it to `enabledMcpjsonServers`/set `enableAllProjectMcpServers` in settings. In a folder you have not trusted
    those settings approve nothing (since 3.6.0.46; what makes a folder trusted is in [CONFIG.md](CONFIG.md), under
    **Trust**). A `-p` run in a trusted folder auto-approves a `.mcp.json` server (there's no one to ask),"
  - The evidence: 3.6.0.46 changes this (`halo_harness/mcp/manager.py`, `halo_harness/mcp_cli.py`,
    `halo_harness/doctor.py`, `halo_harness/mcp/doctor_deep.py`, `halo_harness/controller.py`,
    `halo_harness/config/claude_json.py`). Its tests (`tests/test_security_round6g.py`) fail on 3.6.0.45's code, where
    an entry in a folder that was not trusted was approved by a name in the user's settings and then started by a
    session, by `halo mcp list`, `get` and `test`, by `halo doctor --mcp deep` and by `/mcp`'s diagnose keys. A second
    reviewer ran 34 set-ups against the first fix and found four ways still open; they are closed and tested. Run on
    Windows and Linux with made-up entries whose programs do not exist: no real server was started. Not run on macOS.
    The sentence about `-p` was already untrue on 3.6.0.45: a `-p` run approved such a server only in a trusted
    folder, as docs/CONFIG.md said.
  - Corrected 2026-12-28, in 3.6.0.46.
- **`docs/TROUBLESHOOTING.md:253-254`**
  - Was: "captured stdout/stderr is included (masked), so the exact crash/ stderr line that caused it is right there
    in the evidence."
  - Now: Added after it, nothing removed: "Since 3.6.0.46, in a folder you have not trusted, a `.mcp.json` server's
    `headersHelper` is not run for it, as a session there does not (before, the deep dive ran it): only its static
    headers are sent."
  - The evidence: `halo_harness/mcp/doctor_deep.py` `diagnose` passes the folder's trust (the caller's, else
    `is_trusted`) to `doctor_probe.probe_server`, whose `McpManager` skips a project-scope `headersHelper` when not
    trusted (`mcp/manager.py`); at the tag the probe's manager was built trusted. Pinned by
    `tests/test_security_round7_worktree.py` (`test_g2_probe_manager_gets_the_folder_trust`); no real deep dive was
    run.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/harness/INSTALL.md:270-271`**
  - Was: "`--python-version` is the oldest Python halo supports (`requires-python` in `pyproject.toml`): without it
    the lock fits only the Python that generated it."
  - Now: Added after it, nothing removed: "The lock does not name setuptools, the tool that builds Halo's package: an
    install or an update from git fetches it (68 or later, normally the newest) from PyPI
    ([KNOWN-LIMITS.md](KNOWN-LIMITS.md#security))."
  - The evidence: Read in 3.6.0.46's joined commit: `pyproject.toml` asks for `setuptools>=68` as its build tool, and
    `requirements.lock` has no setuptools line, so the constraints that the installers (`scripts/install-halo.sh`,
    `scripts/install-halo.ps1`) and `halo update` pass do not name it (as the limits page now says, under Security).
    Not run.
  - Corrected 2026-12-30, in 3.6.0.46.
- **`docs/harness/SECURITY-REVIEW-2.0.10.md:176-177`**
  - Was: "Open (by the standing contract, below). 3.4.1.2: the step-by-step detail of an open item is kept out of this
    public page; an explicit allow rule matches what it names, so allow only commands you would run with any
    argument."
  - Now: "Closed in 3.6.0.46: an allow rule allows a Bash line only when every command in it, the ones inside `$( )`
    and backquotes too, is allowed by an allow rule or only reads
    ([ARCHITECTURE-shell.md](ARCHITECTURE-shell.md#what-an-allow-rule-covers)). Before 3.6.0.46 an explicit allow rule
    matched what it names, and whatever stood inside its arguments ran with it."
  - The evidence: Run through `PermissionEngine.decide` at 3.6.0.46's joined code and at tag `v3.6.0.45` in scratch
    folders, no shell started: `ls $(touch x)` under `Bash(ls:*)` is asked in default and refused in dontAsk, and `ls
    $(pwd)` is allowed; the tag allowed both (`halo_harness/permissions.py` `_allow_covers`). Pinned by
    `tests/test_security_round4.py` (`test_f11_rejected_allow_side_is_unchanged`, whose name is kept and whose checks
    now assert this) and `tests/test_security_round7_reader.py`. On Windows; the tests named ran on Linux too.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/harness/SECURITY-REVIEW-2.0.10.md:179`**
  - Was: "Rejected by the standing contract (allow side): an explicit allow rule keeps matching exactly as before, and
    no heuristic about which commands are dangerous is added. The deny side of the same shape (a user's deny or ask
    rule seeing the body of `$(...)`, backticks, groups) is covered by 12 and was already in place for substitution
    bodies (`test_f11_rejected_allow_side_is_unchanged`)."
  - Now: "Rejected by the standing contract (allow side): in that round an explicit allow rule kept matching as
    before, and no heuristic about which commands are dangerous was added; 3.6.0.46 changed what an allow rule covers
    (above) and added no such heuristic. The deny side of the same shape (a user's deny or ask rule seeing the body of
    `$(...)`, backticks, groups) is covered by 12 and was already in place for substitution bodies
    (`test_f11_rejected_allow_side_is_unchanged`, which since 3.6.0.46 asserts that `ls $(touch x)` under `Bash(ls:*)`
    is asked)."
  - The evidence: The rule's own code names no command as dangerous: it holds every command of the line against the
    allow rules and the list of commands that only read (`halo_harness/permissions.py` `_allow_covers`, read in
    3.6.0.46's joined code). `tests/test_security_round4.py` `test_f11_rejected_allow_side_is_unchanged` asserts that
    `ls $(touch x)` under `Bash(ls:*)` is asked and `ls $(pwd)` allowed; run on Windows and Linux.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`docs/harness/SECURITY-REVIEW-2.0.10.md:401`**
  - Was: "(`halo update` already checks release checksums)"
  - Now: "(`halo update` already checks that a release has its checksums file; it compares the file with nothing for
    an install from git)"
  - The evidence: Read in the code at tag `v3.6.0.45` by two readers, one after the other (a security review on
    2026-12-28); `halo update` reads only the list of files attached to the release (`halo_harness/update.py`
    `tag_checksums`).
  - Corrected 2026-12-28, in 3.6.0.46.

### The released notes

Each line below is unchanged in [CHANGELOG.md](../CHANGELOG.md), and in the packaged copy while its version is among
the 12 newest; the correction is added under its paragraph.

- **`CHANGELOG.md:779-781`** (3.6.0.39)
  - Was, and stays: "That update still reads the release's checksums and its lock from the repository."
  - Added: "Correction (2026-12-29, in 3.6.0.46): it reads the release's list of files on GitHub and refuses when none
    is named `checksums.txt`; it does not fetch that file or check what it installs against it. The lock is read from
    the repository as said."
  - The evidence: `halo_harness/update_cli.py` (the `--no-verify` block) and `halo_harness/update.py` `tag_checksums`
    at tag `v3.6.0.39` (`git show v3.6.0.39:...`): `tag_checksums` returns the release's asset list from the GitHub
    API and the caller only looks for an asset named `checksums.txt`; the same two functions read the same at
    `v3.6.0.45`.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`CHANGELOG.md:900-910`** (3.6.0.39)
  - Was, and stays: "Any other target is installed as when the commits differ: for a release tag (`v3.6.0.38`) the
    release's checksums are read first, Halo's other programs of this install are stopped, and the updater checks that
    the target's version answers (for a commit: that commit) and puts the old install back when it does not."
  - Added: "Correction (2026-12-29, in 3.6.0.46): what is read first is the release's list of files on GitHub: Halo
    refuses when none is named `checksums.txt`, and it does not fetch that file or check what it installs against it."
  - The evidence: `halo_harness/update_cli.py` and `halo_harness/update.py` `tag_checksums` at tag `v3.6.0.39`: only
    the asset names are looked at; the archive comparison in `halo_harness/update_artifact.py` is of the build already
    installed, and `--to` cannot aim an archive install in that version (the same section says so).
  - Corrected 2026-12-29, in 3.6.0.46.
- **`CHANGELOG.md:965-967`** (3.6.0.39)
  - Was, and stays: "Only a release tag (`v` and digits) gets the checksums read and the version check, and only a
    commit of 7 to 40 hex digits gets a commit check."
  - Added: "Correction (2026-12-29, in 3.6.0.46): a release tag gets the check that its release on GitHub has a file
    named `checksums.txt`, not a reading of that file; nothing compares the file with what is installed."
  - The evidence: `halo_harness/update_cli.py` (the target must be `v` and digits before `tag_checksums` is called)
    and `halo_harness/update.py` `tag_checksums` at tag `v3.6.0.39`; unchanged at `v3.6.0.45`, where
    docs/KNOWN-LIMITS.md's same sentence is corrected (this section's entry for `docs/KNOWN-LIMITS.md:755-756`).
  - Corrected 2026-12-29, in 3.6.0.46.
- **`CHANGELOG.md:1091-1098`** (3.6.0.39)
  - Was, and stays: "`--check --to v3.6.0.38` ended `to apply: halo update --to v3.6.0.38` and exited 10; `--to <its
    own tag>` said "already up to date"; `--to v3.6.0.38` installed 3.6.0.38; from the corrected code again, `--to
    v3.6.0.37` installed 3.6.0.37; each with its target's lock, its checksums read from the public release."
  - Added: "Correction (2026-12-29, in 3.6.0.46): what was read from the public release was its list of files: Halo
    checked that the list named a `checksums.txt` and did not fetch that file or check what it installed against it."
  - The evidence: `halo_harness/update.py` `tag_checksums` at tag `v3.6.0.39` asks the GitHub API for the release and
    returns its asset list; `halo_harness/update_cli.py` only looks for the name. The runs themselves were not
    repeated.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`CHANGELOG.md:5847-5848`** (3.6.0.0)
  - Was, and stays: "**SECURITY.md says what listens on your network** (`halo host serve`, `halo host rpc on`, `halo
    local serve --lan`) instead of the gone fleet hub."
  - Added: "Correction (2026-12-29, in 3.6.0.46): a fourth thing listened on the network after you started it, and
    SECURITY.md did not name it: the pool's controller (`halo local serve` with `--pool`, the Pool page's Warm) ran
    llama-server on this machine's LAN address behind a key Halo made. Its key, prompts and replies, like those of
    `halo local serve --lan`, travel as plain HTTP."
  - The evidence: At tag `v3.6.0.0`: `halo_harness/local_pool/launch.py` binds `--host <LAN address>` (`addr()`),
    passes the key with `--api-key-file`, and builds the address as `http://`; `halo_harness/local_hf_serve_cli.py`
    has `--pool`; `SECURITY.md` at that tag says "Three things listen on the network". No traffic was watched.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`CHANGELOG.md:6480-6484`** (3.6.0.0)
  - Was, and stays: "The release's checksum check stays on (`--no-verify` is the only way round it) and its refusal is
    one line."
  - Added: "Correction (2026-12-29, in 3.6.0.46): that check is whether the release on GitHub has a file named
    `checksums.txt`; Halo did not fetch that file or check what it installed against it. On the stable channel an
    install made from a release archive also got a line comparing the archive it came from with its own release's
    `checksums.txt`; that line stops nothing."
  - The evidence: `halo_harness/update_cli.py` at tag `v3.6.0.0`: `tag_checksums` asset names only, refusal when none
    is `checksums.txt`, nothing installed when the list cannot be read; `report_line(check_installed_artifact())` only
    prints (`halo_harness/update_artifact.py`, which checks the installed build's own version).
  - Corrected 2026-12-29, in 3.6.0.46.
- **`CHANGELOG.md:11629`** (3.0.2.0)
  - Was, and stays: "A `.mcp.json` server approval now holds only in the folder where you gave it."
  - Added: "Correction (2026-12-29, in 3.6.0.46): that holds for the approval Halo records itself, which is keyed by
    the entry and its folder. A name in `enabledMcpjsonServers`, or `enableAllProjectMcpServers`, in your user
    settings approved the `.mcp.json` entry of that name in every folder, also after the entry was edited. Since
    3.6.0.46 a settings file approves only in a trusted folder or a git worktree of a trusted repo."
  - The evidence: `halo_harness/mcp/manager.py` at tag `v3.0.2.0`: `approved = (name in enabled) or enable_all or
    (print_mode and trusted) or our_approvals.get(mcp_approval_key(raw, cwd))`, where `enabled` and `enable_all` take
    the settings layer's keys with no folder or hash; the same at `v3.6.0.45` (this section's entries for
    `SECURITY.md:26-27` and `docs/CONFIG.md:191-193`). Not run.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`CHANGELOG.md:11685`** (3.0.2.0)
  - Was, and stays: "`halo update` works on the install the one-liner makes (a clone on a detached tag), and a
    tag-pinned checkout is treated as the stable channel; a plain `halo update` on the stable channel moves to the
    newest tag and checks that release's checksums asset."
  - Added: "Correction (2026-12-29, in 3.6.0.46): it checked only that the release on GitHub listed a file named
    `checksums.txt`; nothing fetched that file or compared it with what was installed. When the list could not be read
    it installed with a printed warning; since 3.3.11.0 it installs nothing then."
  - The evidence: `halo_harness/update_cli.py` at tag `v3.0.2.0` (`target = args.to or stable_tag`, `tag_checksums`,
    and an `elif assets is None` branch that prints and goes on); `halo_harness/update_artifact.py` does not exist at
    that tag (it came in 3.0.2.2).
  - Corrected 2026-12-29, in 3.6.0.46.
- **`CHANGELOG.md:11773-11776`** (3.0.2.0)
  - Was, and stays: "`halo studio` writes `~/.halo/studio.json` (pid, port, token; private) while it serves; a second
    `halo studio` reuses the running one, and `halo studio --stop` ends it (`studio/launch.py`)."
  - Added: "Correction (2026-12-29, in 3.6.0.46): a second `halo studio` checked only that something answered on the
    port `studio.json` named, not that it was that Studio. After a Studio that ended without closing, another program
    holding that port was what it reused: it printed that program's address with the old token and opened the browser
    on it. 3.6.0.46 still does this (docs/KNOWN-LIMITS.md, Security)."
  - The evidence: `halo_harness/studio/launch.py` `existing_url` and `port_answers` at tag `v3.0.2.0` (a TCP connect
    to 127.0.0.1 and the port, then the URL with `#t=<token>`), called by `halo_harness/studio/server.py`, which
    prints and opens it; the same check at `v3.6.0.45` (this section's entry for `docs/STUDIO.md:25`, and the limits
    page under Security). Not run.
  - Corrected 2026-12-29, in 3.6.0.46.
- **`CHANGELOG.md:13452-13462`** (2.0.6)
  - Was, and stays: "Signed releases (round 8)"
  - Added: "Correction (2026-12-29, in 3.6.0.46): nothing is signed: the release tag is an annotated tag with no
    signature, and `halo update` checks only that the release on GitHub lists a file named `checksums.txt`. Nothing in
    Halo fetched that file or compared it with what it installed."
  - The evidence: `scripts/release.py` at tag `v2.0.6` makes the tag with `git tag -a`, and `git cat-file -p v2.0.6`
    shows no signature; `halo_harness/update.py` `tag_checksums` and `halo_harness/update_cli.py` at that tag look at
    asset names only. The paragraph's "fails open" was true of 2.0.6 (an `elif assets is None` warning branch) and is
    left as it stands.
  - Corrected 2026-12-29, in 3.6.0.46.

### This list itself

One entry that 3.6.0.34 wrote in this list gave, as the corrected sentence, one that the security review of 3.6.0.45
found to say more than the code does. The entry's words stay as they were; a dated line is added under it.

- **`docs/CORRECTIONS.md:4753-4757`** (the 3.6.0.34 entry for `docs/STUDIO-security.md:26-27`, its corrected sentence)
  - Was: "Now: "A request without it, or with a wrong one, is a 401 (by design; tested on stand-ins).""
  - Now: those words stay, as the page read then; added under the entry: "Corrected again 2026-12-29, in 3.6.0.46: the
    sentence still said more than the code. A request to Studio's API without the token, or with a wrong one, is a
    401; the page itself and its script files are served without the token. The sentence now reads "An API request
    without it, or with a wrong one, is a 401 (by design; tested on stand-ins).", and an item after it says what the
    page names; see this list's 3.6.0.46 entry for `docs/STUDIO-security.md:27-28`."
  - The evidence: Read in the code at tag `v3.6.0.45` by two readers, one after the other (a security review on
    2026-12-28): `halo_harness/studio/server.py` sends every `/api/` request through its guard, and serves the page
    and its script files without asking for the token.
  - Corrected 2026-12-29, in 3.6.0.46.

## Corrected in 3.6.0.45 (2026-12-26)

Every place is the file and line as of tag `v3.6.0.44`. The section has 84 entries for the pages, one for released
notes and four for this list.

Among the pages: the Windows install line. Up to 3.6.0.44 the README and the install page gave one line that fetched
the installer and piped it into PowerShell. On 3.6.0.44's tag Microsoft Defender stopped that line on the PC the
releases are checked on, and nothing was installed; both pages now give a line that saves the installer to a file and
runs the file, and the limits page says what was seen and what was not looked at. Two pages say what 3.6.0.45's one
change to the code adds: a mark on each command that ran under a run's consent, in its agent's session log.

The other entries are places where the reading of 3.6.0.44's tag, or the look for like places made after it, found the
pages saying more or less than the record or the code. The limits page and the workflows page said that a script
pressed the page's Stop in two real runs on 3.6.0.40, and named the marks real runs drew for 3.6.0.40 only, where three
later runs stopped from the page and the marks of runs on three later tags are on record. Two pages said that print
mode denies every ask with one exception, where since 3.6.0.44 there are two, and the runtime page did not name the
second (a TaskStop that names a background shell of the session). Several places said where such a TaskStop, or one
that names nothing running, is not asked about, without the case of a `--permission-prompt-tool`, or with the words
"where nobody could answer" for what is print mode and a run from Studio whose settings hold no `PermissionRequest`
hook. Several said of a change of 3.6.0.44 that it was not yet run on the tag itself, where runs on that tag show it.
Many lines of the limits page, of the workflows page, of the planner's page and of the pages on the plugin named real
runs up to 3.6.0.43's tag only, where the runs on 3.6.0.44's tag and before 3.6.0.45's tag are on record; the pages on
the plugin said it was run for real "on 3.6.0.30 and 3.6.0.40", where hand-outs on an installed 3.6.0.42 and 3.6.0.43
were on record before 3.6.0.44's tag. Twelve limits are added. Ten are for what those runs showed and no page said:
nine about Studio's pages, a plan's page, a hand-out's answers, the sweep's printing and the plugin's listed version,
and one on the load time the server took for both calls of a hand-out's worker; each names the runs on record that
showed it, those on earlier versions too. Two are for this version: Microsoft Defender and the install line, and where
the mark is kept.

The record is named by its folders: `rc3644`, the runs made to validate 3.6.0.44 on its tag, which the entries call
real runs on 3.6.0.44's tag (its `sitting_2026-12-26` is the gate's sitting there: `A` is Part 4, `H` the hand-out, `S`
the sweep and `W` the Windows install); and `pre3645`, what was run before 3.6.0.45's tag: `pre3645/B`, one real run of
3.6.0.45's code, and in its `sitting_2026-12-26` a sweep (`S`), a hand-out (`H`) and a Windows install with the new
line (`W`), each on or of the released 3.6.0.44. The older folders are named in the sections below; where an entry
names one that is not, it says what was run there. The section was begun on 2026-12-26, the date in its heading. Each
entry ends with the day its words were last written: 2026-12-26, or 2026-12-27 for the nineteen written again on that
day, after the work branch was read before the tag (ten on the limits page that named the runs on 3.6.0.44 only, where
the record holds the same on earlier versions: nine of the added limits and the sentence added to the item on Agents →
Live; the entry for the README's install line, whose place was a line short, with the five entries that point to it;
the two entries on where the mark is kept, whose sentence on a result line written for a command that did not run said
more than the code; and one entry of this list, one word of whose evidence was changed for a test of the docs). The
release's own date is in the heading of its notes in [CHANGELOG.md](../CHANGELOG.md).

### The pages

- **`README.md:139-142`**
  - Was: "Windows:" and, as the line to type, `powershell -ExecutionPolicy ByPass -c "irm
    https://raw.githubusercontent.com/roloVibes/Halo-Harness/v3.6.0.44/scripts/install-halo.ps1 | iex"`.
  - Now: "Windows, in PowerShell:" and, as the line to type, `irm <the installer's address at the release's own tag>
    -OutFile $env:TEMP\install-halo.ps1; powershell -ExecutionPolicy ByPass -File $env:TEMP\install-halo.ps1` (the
    address is the earlier line's,
    `https://raw.githubusercontent.com/roloVibes/Halo-Harness/<tag>/scripts/install-halo.ps1`; a release writes its own
    tag into it).
  - The evidence: On 2026-12-26, in the install from nothing made on 3.6.0.44's tag (a scratch home on the PC the
    releases are checked on, typed by a script in Windows PowerShell 5.1), Microsoft Defender stopped the earlier line:
    Windows' own log names the threat `Trojan:Win32/Commando.B!ml` and, as its place, the line's own command line; the
    line printed PowerShell's `Unexpected attribute 'CmdletBinding'.`, ended with exit code 1 and installed nothing.
    That log holds six detections of that threat that evening, each naming a command line of that shape: that install,
    and five lines started afterwards on that PC to look at it (three as documented, one with 3.6.0.43's address, one
    without `-ExecutionPolicy ByPass`). `scripts/install-halo.ps1` is the same file since 3.6.0.41 and is not changed.
    The line now on the page was typed by a script on that PC before 3.6.0.45's tag (`pre3645`, the folder
    `sitting_2026-12-26/W`: Windows PowerShell 5.1, a scratch home on an existing account, Python and Git already on
    its PATH): the installer fetched uv, asked about the user PATH and was answered no, ended with exit code 0, and
    `halo --version` then said 3.6.0.44; Windows' log holds no detection for those minutes.
    `tests/test_quickstart_docs.py` (`test_the_windows_install_line_saves_the_installer_and_runs_the_file`) holds the
    line's form on `README.md` and `docs/INSTALL.md`.
  - Corrected 2026-12-27, in 3.6.0.45.
- **`docs/AGENTS.md:25-26`**
  - Was: "Both changes are tested on stand-ins, and were seen in real runs of 3.6.0.42's code before its tag
    ([KNOWN-LIMITS.md](KNOWN-LIMITS.md))."
  - Now: "Both changes are tested on stand-ins, and were seen in real runs of 3.6.0.42's code before its tag; since
    then, in the real runs of workflows on 3.6.0.42's, 3.6.0.43's and 3.6.0.44's tags and in one of 3.6.0.45's code
    before its tag, Halo's record names for each agent the model that the `needs` of its file picked
    ([KNOWN-LIMITS.md](KNOWN-LIMITS.md))."
  - The evidence: The records of the real runs of workflows on 3.6.0.42's, 3.6.0.43's and 3.6.0.44's tags (`rc3642`,
    `rc3643`, `rc3644`: from a terminal and from Studio) and of `pre3645/B`: 60 records of a run's models, 345 agents
    in all, and for every agent the reason Halo's record gives for its model begins with what the agent's file asks for
    (`the bio asks for tools` 334 times, `the bio asks for reasoning` 11 times).
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/ARCHITECTURE-modules.md:366-368`**
  - Was: "3.6.0.32 C: one MCP server, client-independent by design (tested on stand-ins; run for real with Claude Code
    through the plugin on 3.6.0.30 and 3.6.0.40, and with a script as its client in other real runs, `halo mcp serve`
    among them on 3.6.0.38's code before its tag): ..."
  - Now: "3.6.0.32 C: one MCP server, client-independent by design (tested on stand-ins; run for real with Claude Code
    through the plugin on 3.6.0.30, 3.6.0.40, 3.6.0.42, 3.6.0.43 and 3.6.0.44, and with a script as its client in other
    real runs, `halo mcp serve` among them on 3.6.0.38's code before its tag): ..."
  - The evidence: As for docs/GUEST.md:3: real hand-outs from Claude Code through the plugin on installed 3.6.0.40,
    3.6.0.42 and 3.6.0.43, on 3.6.0.44's tag and on an installed 3.6.0.44 before 3.6.0.45's tag, each job `done`.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/ARCHITECTURE-permissions.md:15-16`**
  - Was: "and in Studio runs on 3.6.0.43's tag such reads of an agent without consent were refused)"
  - Now: "and in Studio runs on 3.6.0.43's tag, and in one on 3.6.0.44's tag (`rc3644/SD`, its first run), such reads
    of an agent without consent were refused)"
  - The evidence: On 3.6.0.44's tag the first run of `rc3644/SD` (a workflow made from a plan, started through the
    route Studio's Run it calls, without consent, on Windows, on one cloud model, driven by a script) refused Bash
    commands of its coder that only read but carry a redirect (`ls -la; echo ---; cat
    .halo/plans/a-small-command-line/plan.md 2>/dev/null | head -80`, for one), each because nobody could be asked.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/ARCHITECTURE-permissions.md:261`**
  - Was: "On the tag itself it is not yet run."
  - Now: "It ran in one real run on 3.6.0.44's tag (`rc3644/D`, from a terminal, on Windows, driven by a script, with
    consent): a command of its tester that Halo had moved to the background at its 120-second limit was stopped by the
    tester's TaskStop (`Stopped background job <id>.`), and the receipt lists no refusal of it."
  - The evidence: Real run on 3.6.0.44's tag: rc3644/D (`halo workflows run`, Windows, driven by a script, consent for
    both agents): the tester's `find` command was moved to the background at 120000 ms; the tester's TaskStop naming
    that shell ran and was answered `Stopped background job <id>.`; the receipt's six refused calls are commands
    refused by the deny rules, none a TaskStop.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/ARCHITECTURE-runtime.md:151-156`**
  - Was: "A TaskStop that names nothing running is not refused there: where nobody could answer its mode's ask, it is
    allowed and goes on as any allowed call (run, it stops nothing, and no refusal is recorded in `permission_denials`:
    the call and the tool's error are kept in the agent's own record, as any call's are;
    [ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md#a-taskstop-that-names-nothing-running-36043))."
  - Now: added after it, nothing removed: "Since 3.6.0.44 neither is a TaskStop that names a background shell of the
    session (a job of its job registry, running or ended): it is allowed in the same way, and the tool stops the shell,
    or answers that it had already ended
    ([ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md#a-taskstop-that-names-a-background-shell-36044))."
  - The evidence: As for `docs/COMMANDS-main-misc.md:189-194`: `halo_harness/agent/policy_gate.py` `_stops_a_shell`
    allows such a call where nobody could answer its mode's ask, both for a child that is not interactive and in print
    mode; `halo_harness/agent/jobs.py` `kill` gives the tool's two answers.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/COMMANDS-main-misc.md:189-194`**
  - Was: "Either way, in print mode the ask of the mode table or of an ask rule is denied before any of this, with one
    exception since 3.6.0.43: the mode table's ask of a TaskStop that names nothing running is answered as an allow,
    and the call goes on as any allowed call
    ([ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md#a-taskstop-that-names-nothing-running-36043))."
  - Now: "Either way, in print mode the ask of the mode table or of an ask rule is denied before any of this, with two
    exceptions: the mode table's ask of a TaskStop that names nothing running (since 3.6.0.43) or a background shell of
    the session (since 3.6.0.44, running or ended) is answered as an allow, and the call goes on as any allowed call
    ([ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md#a-taskstop-that-names-nothing-running-36043), [a
    background shell](ARCHITECTURE-permissions.md#a-taskstop-that-names-a-background-shell-36044))."
  - The evidence: The code: `halo_harness/agent/policy_gate.py` `_engine` runs `_stops_nothing` and then
    `_stops_a_shell` for TaskStop. `_stops_a_shell` (3.6.0.44) allows the call when no rule of yours matched the mode's
    ask, nobody could answer it (in print mode the deny is asked of no one), and the id names a job of the session's
    job registry, running or ended (`_names_a_shell`). A deny from an ask rule is not lifted (a rule matched). A real
    run on 3.6.0.44's tag from a terminal (`rc3644/D`, `halo workflows run`, with consent) shows it: the tester's
    TaskStop for its shell ran, and the tool answered `Stopped background job <id>.`.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/COMMANDS-mcp.md:111-116`**
  - Was: "Starts Halo's one MCP server for another harness, over its input and output: the same server the Claude Code
    plugin starts, for MCP clients (Claude Code through the plugin was run for real on 3.6.0.30 and 3.6.0.40; a script
    was the client in other real runs, `halo mcp serve` among them on 3.6.0.38's code before its tag; other clients are
    tested on stand-ins only), with no plugin and no hooks."
  - Now: "Starts Halo's one MCP server for another harness, over its input and output: the same server the Claude Code
    plugin starts, for MCP clients (Claude Code through the plugin was run for real on 3.6.0.30, 3.6.0.40, 3.6.0.42,
    3.6.0.43 and 3.6.0.44; a script was the client in other real runs, `halo mcp serve` among them on 3.6.0.38's code
    before its tag; other clients are tested on stand-ins only), with no plugin and no hooks."
  - The evidence: As for docs/GUEST.md:3: real hand-outs from Claude Code through the plugin on installed 3.6.0.40,
    3.6.0.42 and 3.6.0.43, on 3.6.0.44's tag and on an installed 3.6.0.44 before 3.6.0.45's tag, each job `done`.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/CONFIG.md:381`**
  - Was: "Claude Code through the plugin was run for real on 3.6.0.30 and 3.6.0.40, a script was the client in other
    real runs, other clients are tested on stand-ins only"
  - Now: "Claude Code through the plugin was run for real on 3.6.0.30, 3.6.0.40, 3.6.0.42, 3.6.0.43 and 3.6.0.44, a
    script was the client in other real runs, other clients are tested on stand-ins only"
  - The evidence: As for docs/GUEST.md:3: real hand-outs from Claude Code through the plugin on installed 3.6.0.40,
    3.6.0.42 and 3.6.0.43, on 3.6.0.44's tag and on an installed 3.6.0.44 before 3.6.0.45's tag, each job `done`.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/GUEST.md:3`**
  - Was: "Read this when another harness should use Halo (Claude Code, or another program that speaks MCP; Claude Code
    through the plugin was run for real on 3.6.0.30 and 3.6.0.40, a script was the client in other real runs, other MCP
    clients are tested on stand-ins only): the one MCP server and its two ways in, what Studio shows of a Claude Code
    session (watch only) and of a client of `halo mcp serve`, how a bounded task is handed to your own local models,
    and a five-minute check you run yourself."
  - Now: "Read this when another harness should use Halo (Claude Code, or another program that speaks MCP; Claude Code
    through the plugin was run for real on 3.6.0.30, 3.6.0.40, 3.6.0.42, 3.6.0.43 and 3.6.0.44, a script was the client
    in other real runs, other MCP clients are tested on stand-ins only): the one MCP server and its two ways in, what
    Studio shows of a Claude Code session (watch only) and of a client of `halo mcp serve`, how a bounded task is
    handed to your own local models, and a five-minute check you run yourself."
  - The evidence: Real hand-outs from Claude Code through the plugin (print mode, driven by a script, on Windows, to
    one Qwen 4 model on the PC's own Ollama), each ending with the job `done`: on an installed 3.6.0.40 (twice),
    3.6.0.42 and 3.6.0.43, on 3.6.0.44's tag (`rc3644/sitting_2026-12-26/H`) and once more on an installed 3.6.0.44
    before 3.6.0.45's tag (`pre3645`). The page named 3.6.0.30 and 3.6.0.40 only.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/GUEST.md:9-10`**
  - Was: "Claude Code through the plugin was run for real on 3.6.0.30, and on 3.6.0.40 on Windows (Claude Code in print
    mode, driven by a script, not by a person)."
  - Now: "Claude Code through the plugin was run for real on 3.6.0.30, and on 3.6.0.40, 3.6.0.42, 3.6.0.43 and 3.6.0.44
    on Windows, each installed from its tag (Claude Code in print mode, driven by a script, not by a person; on
    3.6.0.44 twice, on its tag and again before 3.6.0.45's tag)."
  - The evidence: Real hand-outs from Claude Code through the plugin, in print mode, driven by a script, on Windows,
    each on a Halo installed from its tag and each job ending `done`: 3.6.0.40 (two), 3.6.0.42, 3.6.0.43, 3.6.0.44 on
    its tag (`rc3644/sitting_2026-12-26/H`) and 3.6.0.44 again before 3.6.0.45's tag (`pre3645`).
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/GUEST.md:190-194`**
  - Was: "`best_window` (3.6.0.41; tested on stand-ins) is the window sweep's result for that model on that host,
    `{"window": N, "at", "why", "source": "the window sweep"}`: the pick of Studio's "Find the best window" or `halo
    local bench --sweep`, when and why (`"window": "no pick"` when it found none); "not known" when no sweep is kept,
    and "not known" with the reason when the sweep kept is of another build of the model or another server, or cannot
    be matched to this one (it is never shown as this build's)."
  - Now: "`best_window` (3.6.0.41; tested on stand-ins, and seen in real hand-outs through the plugin on 3.6.0.42's
    tag, on 3.6.0.43's tag, on 3.6.0.44's tag and on an installed 3.6.0.44 before 3.6.0.45's tag, each naming the sweep
    kept for the model: 81,920) is the window sweep's result for that model on that host, `{"window": N, "at", "why",
    "source": "the window sweep"}`: the pick of Studio's "Find the best window" or `halo local bench --sweep`, when and
    why (`"window": "no pick"` when it found none); "not known" when no sweep is kept, and "not known" with the reason
    when the sweep kept is of another build of the model or another server, or cannot be matched to this one (it is
    never shown as this build's)."
  - The evidence: These are real hand-out sittings through the plugin, on Windows, driven by a script: on 3.6.0.42's
    tag, on 3.6.0.43's tag, on 3.6.0.44's tag (`rc3644/sitting_2026-12-26/H`) and on an installed 3.6.0.44 before
    3.6.0.45's tag (`pre3645`). In each, `halo_models`, as Claude Code's session read it, gives the local Qwen 4 model
    `best_window: {"window": 81920, "at", "why", "source": "the window sweep"}`, which is the sweep kept on the PC.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/GUEST.md:230-232`**
  - Was: "The Cost panel keeps its "not known" sentence for the client's own agents and gives each worker a line under
    it: its state, `turns`, `tokens` in and out and `cost` as `halo_job` and `halo_job_result` give them, kept with the
    final numbers after the worker ends."
  - Now: added after it, nothing removed: "In real hand-outs through the plugin on 3.6.0.42's tag, on 3.6.0.43's tag,
    on 3.6.0.44's tag and on an installed 3.6.0.44 before 3.6.0.45's tag (on Windows, driven by a script) the lane said
    `1 turn · 1,201 in · 43 out` while the worker ran in all but the third, whose two pictures taken while it ran show
    `0 turns · 0 in · 0 out`; after the worker ended, the Cost panel's worker line gave its final turns and tokens in
    the last three, and on 3.6.0.42 it was not drawn in its one picture at the end."
  - The evidence: Pictures of Session from the hand-out sittings through the plugin, on Windows, driven by a script. On
    3.6.0.42's tag, on 3.6.0.43's tag and in `pre3645` (an installed 3.6.0.44 before 3.6.0.45's tag), the worker's
    Timeline lane drew `1 turn · 1,201 in · 43 out` while the worker ran. On 3.6.0.44's tag
    (`rc3644/sitting_2026-12-26/H`) both pictures taken while it ran drew `0 turns · 0 in · 0 out`. After the worker
    ended, the Cost panel's worker line drew `done 2 turns · 2,593 in · <N> out · free (local)` on 3.6.0.43's tag, on
    3.6.0.44's tag and in `pre3645`. On 3.6.0.42's tag the one picture at the end drew no worker line.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/GUEST.md:373-375`**
  - Was: "Studio draws the worker under the session's main, and its sessions list leaves it out, but while that session
    lives the Feed's chip of other sessions counts the worker's own print session as one running in a terminal (a real
    run on 3.6.0.43's tag)."
  - Now: "Studio draws the worker under the session's main, and its sessions list leaves it out, but while that session
    lives the Feed's chip of other sessions counts the worker's own print session as one running in a terminal (real
    runs on 3.6.0.43's tag and on 3.6.0.44's tag, and one on an installed 3.6.0.44 before 3.6.0.45's tag)."
  - The evidence: In the hand-out sittings on 3.6.0.43's tag, on 3.6.0.44's tag (`rc3644/sitting_2026-12-26/H`) and in
    `pre3645`, while the worker ran the chip said `1 other session running`; pressed, its list named the worker's
    session `handout · Halo hands you one task from… · in a terminal` beside the Claude Code session (watch only).
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/GUEST.md:388-389`**
  - Was: "On 3.6.0.40 hand-outs were run for real the same way on Windows, with Claude Code in print mode, driven by a
    script, not by a person."
  - Now: "On 3.6.0.40 hand-outs were run for real the same way on Windows, with Claude Code in print mode, driven by a
    script, not by a person, and so they were on 3.6.0.42's, 3.6.0.43's and 3.6.0.44's tags (each installed from its
    tag) and once more on an installed 3.6.0.44 before 3.6.0.45's tag."
  - The evidence: As for docs/GUEST.md:9-10: real hand-outs from Claude Code through the plugin, print mode, driven by
    a script, on Windows, with Studio showing the session and its worker, on installed 3.6.0.42 and 3.6.0.43, on
    3.6.0.44's tag (`rc3644/sitting_2026-12-26/H`) and in `pre3645`; each job `done`. Nothing has run on 3.6.0.45's
    tag.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/INSTALL.md:104-106`**
  - Was: under "### Windows", the line to type: `powershell -ExecutionPolicy ByPass -c "irm
    https://raw.githubusercontent.com/roloVibes/Halo-Harness/v3.6.0.44/scripts/install-halo.ps1 | iex"`.
  - Now: the line to type is `irm <the installer's address at the release's own tag> -OutFile
    $env:TEMP\install-halo.ps1; powershell -ExecutionPolicy ByPass -File $env:TEMP\install-halo.ps1` (the address is
    the earlier line's, `https://raw.githubusercontent.com/roloVibes/Halo-Harness/<tag>/scripts/install-halo.ps1`; a
    release writes its own tag into it), and under it stands: "Type it in PowerShell, not in `cmd` (`irm` and
    `$env:TEMP` are PowerShell's). It saves the installer to your temp folder and runs that file in a new Windows
    PowerShell; an option goes at the line's end (`... -File $env:TEMP\install-halo.ps1 -Yes`). Up to 3.6.0.44 this
    page gave another line, which piped the installer into `iex` inside a new PowerShell (`powershell -ExecutionPolicy
    ByPass -c "irm .../install-halo.ps1 | iex"`). On 2026-12-26 Microsoft Defender stopped that line on the PC the
    releases are checked on: its log names the threat `Trojan:Win32/Commando.B!ml` and, as the threat's place, the
    line's own command line, not the installer's file (the same file since 3.6.0.41). The line printed PowerShell's
    `Unexpected attribute 'CmdletBinding'` and nothing was installed. If an older page's line ends so for you, use the
    line above; [KNOWN-LIMITS.md](KNOWN-LIMITS.md) says what was run with it."
  - The evidence: As for `README.md:139-142`. The option at the line's end: `scripts/install-halo.ps1` takes its
    options as a script's parameters (`-Yes`, `-Ref`, `-NoClone`, `-DryRun`, `-CloneDir`), which `powershell -File
    <file>` passes on; no install with an option at the line's end was run.
  - Corrected 2026-12-27, in 3.6.0.45.
- **`docs/KNOWN-LIMITS.md:14-16`**
  - Was: "Claude Code handing work to a local model through the plugin: run for real on 3.6.0.30, on 3.6.0.40, and on
    an installed 3.6.0.42 and 3.6.0.43 at their tags (on Windows, Claude Code driven by a script, not by a person), not
    on this release;"
  - Now: "Claude Code handing work to a local model through the plugin: run for real on 3.6.0.30, on 3.6.0.40, on an
    installed 3.6.0.42, 3.6.0.43 and 3.6.0.44 at their tags, and once more on an installed 3.6.0.44 before 3.6.0.45's
    tag (on Windows, Claude Code driven by a script, not by a person), not on this release;"
  - The evidence: The gate on 3.6.0.44's tag (`rc3644/sitting_2026-12-26/H`) and a run on an installed 3.6.0.44 before
    3.6.0.45's tag (`pre3645/sitting_2026-12-26/H`): on a Windows PC, on the installed 3.6.0.44, a Claude Code session
    driven by a script handed a task through the plugin to one Qwen 4 model on the PC; the job came back done, and a
    second hand-out was stopped from Studio's page (pressed by the script).
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/KNOWN-LIMITS.md:20-22`**
  - Was: "the documented installer, from nothing, on this release (run for real on Linux on 3.6.0.33, 3.6.0.34,
    3.6.0.39, 3.6.0.40, 3.6.0.42's tag and 3.6.0.43's tag, and on Windows on 3.6.0.40, 3.6.0.42's tag and 3.6.0.43's
    tag, twice there, each in a scratch home on an existing account, with Python and Git already on its PATH; never on
    macOS);"
  - Now: "the documented installer, from nothing, on this release (run for real on Linux on 3.6.0.33, 3.6.0.34,
    3.6.0.39, 3.6.0.40, 3.6.0.42's tag, 3.6.0.43's tag and 3.6.0.44's tag, and on Windows on 3.6.0.40, 3.6.0.42's tag
    and 3.6.0.43's tag, twice there, each in a scratch home on an existing account, with Python and Git already on its
    PATH; on 3.6.0.44's tag the Windows line documented then was stopped by Microsoft Defender and installed nothing,
    and the line documented since 3.6.0.45, typed in such a scratch home before this release's tag, installed 3.6.0.44
    ("Installing and systems", below); never on macOS);"
  - The evidence: The record of the runs on 3.6.0.44's tag (`rc3644`): on the Linux VM the documented installer from
    nothing, a first answer in a short session, and a session ended hard, each driven by a script. On Windows: as for
    `README.md:139-142`.
  - Corrected 2026-12-27, in 3.6.0.45.
- **`docs/KNOWN-LIMITS.md:23-24`**
  - Was: "a real installed copy on Windows after the fix that finds a hand-out's worker by its session: run for real on
    an installed 3.6.0.40, 3.6.0.42 and 3.6.0.43 (Claude Code driven by a script), not on this release;"
  - Now: "a real installed copy on Windows after the fix that finds a hand-out's worker by its session: run for real on
    an installed 3.6.0.40, 3.6.0.42, 3.6.0.43 and 3.6.0.44 (on 3.6.0.44 at its tag and once more before 3.6.0.45's tag;
    Claude Code driven by a script), not on this release;"
  - The evidence: `rc3644/sitting_2026-12-26/H` (on 3.6.0.44's tag) and `pre3645/sitting_2026-12-26/H` (on an installed
    3.6.0.44, before 3.6.0.45's tag), on a Windows PC, Claude Code driven by a script: the worker's row in Studio read
    `running` while its job ran, and after Studio's Stop (pressed by the script) the worker's card read stopped.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/KNOWN-LIMITS.md:26-29`**
  - Was: "Later runs kept their rows (on 3.6.0.33, 3.6.0.34, 3.6.0.39, 3.6.0.40, and 3.6.0.42's and 3.6.0.43's tags:
    ten small asks on cloud models, each against 3.6.0.30's code); a pair can be compared only where both sides did an
    ask with the same tools, and in each of those runs 5 to 14 of the 20 pairs did not (5 on 3.6.0.43's tag);"
  - Now: "Later runs kept their rows (on 3.6.0.33, 3.6.0.34, 3.6.0.39, 3.6.0.40, and 3.6.0.42's, 3.6.0.43's and
    3.6.0.44's tags: ten small asks on cloud models, each against 3.6.0.30's code); a pair can be compared only where
    both sides did an ask with the same tools, and in each of those runs 5 to 14 of the 20 pairs did not (5 on
    3.6.0.43's tag, and 5 on 3.6.0.44's);"
  - The evidence: `rc3644/sent_once_10`, on 3.6.0.44's tag: 40 rows kept, ten asks on two cloud models, each against a
    copy of 3.6.0.30's code and against 3.6.0.44; every ask was done on both sides, and 5 of the 20 pairs used
    different tools on the two sides.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/KNOWN-LIMITS.md:30-32`**
  - Was: "of 3.6.0.33's changes: Ctrl+Break on `halo workflows run` on Windows, taken by the same handler as Ctrl+C
    (read in the code; the real runs stopped from the keyboard, up to 3.6.0.43's tag, were stopped with Ctrl+C), and a
    stop in the first instant of a run, before its session exists (tested only at its guard);"
  - Now: "of 3.6.0.33's changes: Ctrl+Break on `halo workflows run` on Windows, taken by the same handler as Ctrl+C
    (read in the code; the real runs stopped from the keyboard, up to 3.6.0.44's tag, were stopped with Ctrl+C), and a
    stop in the first instant of a run, before its session exists (tested only at its guard);"
  - The evidence: `rc3644/S`, on 3.6.0.44's tag (a Windows PC, from a terminal, driven by a script): the one run
    stopped from the keyboard was stopped with Ctrl+C typed into its terminal while its step 3 ran, and read `stopped
    by you`, exit 1; no run on that tag or since was stopped with Ctrl+Break.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/KNOWN-LIMITS.md:57-61`**
  - Was: "of 3.6.0.40's changes: Studio's Stop on a run's row pressed by a person (a script pressed it in two real runs
    on 3.6.0.40, and each ended `stopped by you` during its step 3); the Agent panel's pill and the Activity panel's
    timeline of a real run (real runs from Studio on 3.6.0.40, driven by a script, drew the marks of a success and of a
    run that ran to its end without one, the stopped ■ on the Feed in one of the two stopped runs, and the red ✕ on the
    Feed in one run that failed at its first step);"
  - Now: "of 3.6.0.40's changes: Studio's Stop on a run's row pressed by a person (a script pressed it in the page in
    five real runs, two on 3.6.0.40 and one each on 3.6.0.42's, 3.6.0.43's and 3.6.0.44's tags, `rc3642/SS`,
    `rc3643/SS` and `rc3644/SS`; each ended `stopped by you`, `rc3642/SS` during its step 2 and the others during their
    step 3); the Agent panel's pill and the Activity panel's timeline of a real run (real runs from Studio, driven by a
    script, drew on the Feed the green ✓ of a success on 3.6.0.40 and on 3.6.0.43's and 3.6.0.44's tags, and the faint
    □ of a run that ran to its end without one on 3.6.0.40 and on 3.6.0.42's, 3.6.0.43's and 3.6.0.44's tags, both also
    in real runs of 3.6.0.44's code before its tag; the stopped ■ on the Feed in one of the two stopped runs on
    3.6.0.40 and in each of the three later ones; and the red ✕ on the Feed in one run on 3.6.0.40 that failed at its
    first step);"
  - The evidence: The item named the page's Stop pressed in real runs, and the marks real runs from Studio drew, on
    3.6.0.40 only. Real runs from Studio's Run it on Windows, on one cloud model, driven by a script: on 3.6.0.42's tag
    `rc3642/SS` (the Stop pressed in the page; its receipt reads `stopped by you during step 2`, its Feed draws the
    stopped ■), on 3.6.0.43's tag `rc3643/SS` (during step 3, ■ drawn) and on 3.6.0.44's tag `rc3644/SS` (the Feed's
    Stop for the run's own row pressed and its question answered Yes; the receipt reads `stopped by you during step 3`;
    the Feed's last rows draw ■ `stopped by you · task: not known · verified: none · not a success`; no provider call
    after the answer). The green ✓ of a success on the Feed: `rc3643/SA` on 3.6.0.43's tag; on 3.6.0.44's tag the
    second run of `rc3644/SD` and the run of the sitting's plan to a workflow (`rc3644/sitting_2026-12-26/A`), each
    `ran to its end · task: met · verified: self-reported · a success`; `pre3644/SA` and `pre3644b/SA` of 3.6.0.44's
    code before its tag. The faint □ on the Feed for a run that ran to its end without a success: `rc3642` SA, SB, SG,
    SE; `rc3643` SB, SG, SE; `rc3644` SA, SB, SG, SE (each picture read); `pre3644/SB`. No run from Studio after
    3.6.0.40 failed, so the red ✕ stays on 3.6.0.40 alone.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/KNOWN-LIMITS.md:63-66`**
  - Was: "of the worker's numbers, the Timeline's were seen in real runs on an installed 3.6.0.42 and 3.6.0.43 and
    Cost's on 3.6.0.43 only (named below); `best_window` in `halo_models` after a real sweep made on 3.6.0.41 or later
    (on an installed 3.6.0.43, `halo_models` gave it for a model swept for real on 3.6.0.40: that sweep's pick, with
    its source and time);"
  - Now: "of the worker's numbers, the Timeline's were seen in real runs on an installed 3.6.0.42, 3.6.0.43 and
    3.6.0.44 and Cost's on an installed 3.6.0.43 and 3.6.0.44 (named below); `best_window` in `halo_models` after a
    real sweep made on 3.6.0.41 or later, on this release (on an installed 3.6.0.44, at its tag and again before
    3.6.0.45's tag, `halo_models` gave it for a model swept for real there in the same sitting: that sweep's pick,
    81,920, with its source and time; on an installed 3.6.0.43 it gave it for a model swept for real on 3.6.0.40);"
  - The evidence: The record of the hand-out sittings on an installed 3.6.0.44, at its tag (`rc3644`, the folder
    `sitting_2026-12-26/H`) and before 3.6.0.45's tag (`pre3645`, the same folder), Claude Code driven by a script. In
    both, after the job ended, Cost's worker line drew the job's final counts, and `halo_models` gave `best_window`
    81,920 with the source `the window sweep` and the time of the sweep made in that sitting (17:31 and 19:59 on
    2026-12-26). The Timeline's lane drew the worker's line of numbers in both: zeros at the tag, where both pictures
    were taken before the worker's first call had ended, and `1 turn · 1,201 in · 43 out` before 3.6.0.45's tag.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/KNOWN-LIMITS.md:69-72`**
  - Was: "the Windows installer's PATH question answered yes in a real install (in real installs from nothing on
    3.6.0.42's tag and twice on 3.6.0.43's, each in a scratch home on an existing account, the question came, was
    answered no, and the user PATH stayed as it was);"
  - Now: "the Windows installer's PATH question answered yes in a real install (in real installs from nothing on
    3.6.0.42's tag, twice on 3.6.0.43's and once of 3.6.0.44 before 3.6.0.45's tag, each in a scratch home on an
    existing account, the question came, was answered no, and the user PATH stayed as it was);"
  - The evidence: In the install of 3.6.0.44 made before 3.6.0.45's tag with the line the pages give since 3.6.0.45
    (`pre3645`, the folder `sitting_2026-12-26/W`) the question came, `n` was typed, and the user PATH read the same
    before and after (compared by its hash; its text is not kept). On 3.6.0.44's tag the installer never started (the
    entry for `README.md:139-142`), so no question came.
  - Corrected 2026-12-27, in 3.6.0.45.
- **`docs/KNOWN-LIMITS.md:73-77`**
  - Was: "of 3.6.0.42's changes: an automatic pick on this release's tag (before the tag, two real runs of the shipped
    `bug-fix` workflow on its code, on Windows, in a terminal, driven by a script: `pre3642/B` with free OpenRouter
    models left out but an agent's `needs` not yet passed on, `pre3642nd/B` with both; see 3.6.0.42 in
    [CHANGELOG.md](../CHANGELOG.md)); a `measured` pick that leaves a free OpenRouter model out, and an agent's `needs`
    when main names it in an Agent call (both tested on stand-ins);"
  - Now: "of 3.6.0.42's changes: an automatic pick on this release's tag (before 3.6.0.42's tag, two real runs of the
    shipped `bug-fix` workflow on its code, on Windows, in a terminal, driven by a script: `pre3642/B` with free
    OpenRouter models left out but an agent's `needs` not yet passed on, `pre3642nd/B` with both; see 3.6.0.42 in
    [CHANGELOG.md](../CHANGELOG.md); since then, in the gate's real runs of workflows from a terminal and from Studio
    on 3.6.0.42's, 3.6.0.43's and 3.6.0.44's tags (`rc3642`, `rc3643`, `rc3644`) and in `pre3645/B`, Halo's record
    names for each agent the model that the `needs` of its file picked); a `measured` pick that leaves a free
    OpenRouter model out, and an agent's `needs` when main names it in an Agent call (both tested on stand-ins);"
  - The evidence: Halo's record of each agent of the gate's runs from a terminal and from Studio on 3.6.0.42's,
    3.6.0.43's and 3.6.0.44's tags (the shipped workflows, the plan runs, Studio's two-run case and the gate's Part 4),
    and of `pre3645/B` (a real run of 3.6.0.45's code before its tag), gives the reason for its model as the pick by
    the `needs` of its file ("the bio asks for tools ...", the reviewer's "the bio asks for reasoning ..."). The item
    said "before the tag" of runs made before 3.6.0.42's tag.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/KNOWN-LIMITS.md:78-91`**
  - Was: "of 3.6.0.44's changes: each of the six on this release's tag (before the tag, real runs of its code, kept as
    `pre3644`, `pre3644b` and `pre3644c`, on Windows, on cloud models, driven by a script, showed a deny rule on a
    program's name refusing that program named by its full path in both shells, in `pre3644/D`; a run's end words
    without a count, and no refused call called recovered, in two runs whose checks could not run, `pre3644/A` from a
    terminal and `pre3644/SB` from Studio; and the receipt's assessment line in the session's record of the run, and
    under the run's end line as the Feed's last two rows, in six runs from Studio, three started through the route Run
    it calls and three by a press of Run it in Studio's page; in those three the run ended while Agents → 4 · Live
    showed, and every helper of the run started while it showed but the first (in the third run, the first two), which
    started before that view was opened; see 3.6.0.44 in [CHANGELOG.md](../CHANGELOG.md)); a TaskStop that stops a
    background shell of its session where nobody could be asked, in any real run (tested on stand-ins; the last of
    those runs, `pre3644c/sitting_2026-12-26/A`, was made before that change, and the one such call in it was refused);
    Run it's notification at the run's end in a real run (tested on stand-ins); the assessment line in the head of the
    Feed of Agents → 4 · Live on this release's tag (not tested; seen in two real runs before the tag,
    `pre3644b/sitting_2026-12-26/A` and `pre3644c/sitting_2026-12-26/A`);"
  - Now: "of 3.6.0.44's changes: each of the six on this release's tag, and Run it's notification at the run's end in
    any real run (tested on stand-ins). Before 3.6.0.44's tag, real runs of its code (`pre3644`, `pre3644b`,
    `pre3644c`: on Windows, on cloud models, driven by a script) showed each of the first five but that notification,
    among them a deny rule on a program's name refusing that program named by its full path in both shells, in
    `pre3644/D` (see 3.6.0.44 in [CHANGELOG.md](../CHANGELOG.md)). The real runs on 3.6.0.44's tag (`rc3644`: on
    Windows, on one cloud model, driven by a script) showed: a run's end words without a count in five runs whose
    checks could not run (A, C and N from a terminal, SB and the first run of SD from Studio), and no refused call
    called recovered in those and in two runs whose task was not met (D and K, from a terminal); the receipt's
    assessment line in the session's record of the run in eight runs from Studio, seven started through the route Run
    it calls and one by a press of Run it in Studio's page (the gate's Part 4, `rc3644/sitting_2026-12-26/A`), and
    under the run's end line as the Feed's last two rows in each of them whose Feed was pictured at its end (all but
    the first run of SD); in Part 4, which ended while Agents → 4 · Live showed, the last check's tester's `SPAWN` row,
    the last row the page wrote, standing at its own moment above the run's end line, and the assessment line in the
    head of the Feed of Agents → 4 · Live (not tested; seen before the tag in `pre3644b/sitting_2026-12-26/A` and
    `pre3644c/sitting_2026-12-26/A`); and a TaskStop that stopped a background shell of its session where nobody could
    be asked, in `rc3644/D` (from a terminal: the tester's, naming its own command that a time limit had moved to the
    background; it ran and was not listed as refused). No command of `rc3644/D`, run with deny rules on `python`,
    `python3` and `py`, named the program by its path, so a rule's match on a program named by its path is seen only
    before the tag;"
  - The evidence: The gate's real runs on 3.6.0.44's tag (`rc3644`, a Windows PC, one cloud model, driven by a script).
    End words: A, C and N (terminal), SB and SD's first run (Studio) ended `verified: none (a check could not run)`
    with no count; their receipts and those of D and K (task not met) list every refused call as blocking, `0
    recovered`. Assessment line: the session's record of SA, SB, SG, SS, SE, both runs of SD (started through Studio's
    `crew/run` route, as Run it calls it) and Part 4 (Run it pressed in the page by the script) holds `assessment`; the
    Feed's pictures at the end of SA, SB, SG, SS, SE, SD's second run and Part 4 show the run's end line and the
    assessment line as the last two rows (SD's first run has no Feed picture). Part 4: Agents → 4 · Live was opened
    while the run went and stood when it ended; back on Session the Feed's last rows held the last check's tester's
    `SPAWN` row, the 95th of the page's 95 rows, at its own moment above the run's end line; the head of the Feed of 4
    · Live, set to the run, drew the assessment line under its first line. TaskStop: in D the tester's TaskStop of its
    own shell, moved to the background at the 120 s limit, ran and was answered `Stopped background job ...`; it is not
    among D's refused calls. D's commands: six `python`/`python3`/`py` commands refused by name, none named by a path.
    Run it's notification was not looked at in any kept run. The code: `halo_harness/agent/policy_gate.py`
    (`_stops_a_shell`), `halo_harness/crew/run_truth.py`.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/KNOWN-LIMITS.md:91`** (this version's item in the list of what is not run for real, added after this line)
  - Was: the page had no line for this.
  - Now: added after it, nothing removed: "of 3.6.0.45's changes: both on this release's tag. Before the tag, the
    Windows install line the pages give since 3.6.0.45 was typed once, in a scratch home on the PC the releases are
    checked on, and installed 3.6.0.44 ("Installing and systems", below); and the mark on each command that ran under a
    run's consent (`allowed_by: consent` on the command's result line in its agent's session log; tested on stand-ins)
    was seen in one real run of this release's code, `pre3645/B`: from a terminal, on Windows, on one cloud model,
    driven by a script, ten commands carried the mark, the ten its step lines counted;"
  - The evidence: The install: as for `README.md:139-142`. The mark: `halo_harness/agent/loop.py` (where a call that a
    run's consent let run is counted, the same call is marked) and `halo_harness/agent/log.py`, `append_tool_result`
    (the key `allowed_by` on the call's result line); `tests/test_crew_flow_run.py`,
    `test_each_command_that_ran_under_consent_is_marked_on_its_own_result_line`. One real run of 3.6.0.45's code before
    its tag (`pre3645/B`: the shipped `bug-fix` workflow from a terminal, on Windows, on one cloud model, driven by a
    script, with consent for both agents): ten commands carried the mark, the ten its three step lines counted (3, 3
    and 4), and five commands that only read carried none.
  - Corrected 2026-12-27, in 3.6.0.45.
- **`docs/KNOWN-LIMITS.md:101-108`**
  - Was: "Since 3.6.0.42 each step's agent that leaves its model to a pick is picked by the `needs` in its own file, so
    the agents of one run can run on different models: in two real runs of a workflow made from a plan on 3.6.0.42's
    tag (`rc3642/plan_5e_4b`, and the gate's Part 4, `sitting_2026-12-25/A`), in four on 3.6.0.43's tag and in two of
    3.6.0.44's code before its tag (`pre3644/sitting_2026-12-26/A`, `pre3644b/sitting_2026-12-26/A`), its reviewer ran
    on another model than its coder and tester, which shared one; in a third run of that code
    (`pre3644c/sitting_2026-12-26/A`) all three ran on one model. The shipped `coder` and `tester` both say `needs:
    [tools]`, and in every real run of `bug-fix` on both tags they ran on one model."
  - Now: "Since 3.6.0.42 each step's agent that leaves its model to a pick is picked by the `needs` in its own file, so
    the agents of one run can run on different models: in two real runs of a workflow made from a plan on 3.6.0.42's
    tag (`rc3642/plan_5e_4b`, and the gate's Part 4, `sitting_2026-12-25/A`), in four on 3.6.0.43's tag and in two of
    3.6.0.44's code before its tag (`pre3644/sitting_2026-12-26/A`, `pre3644b/sitting_2026-12-26/A`), its reviewer ran
    on another model than its coder and tester, which shared one; all three ran on one model in three other runs on
    3.6.0.43's tag (`rc3643/plan_5e_4b` and the two runs of `rc3643/SD`), in a third run of 3.6.0.44's code before its
    tag (`pre3644c/sitting_2026-12-26/A`) and in all four on 3.6.0.44's tag (`rc3644/plan_5e_4b`, the two runs of
    `rc3644/SD` and the gate's Part 4, `rc3644/sitting_2026-12-26/A`). The shipped `coder` and `tester` both say
    `needs: [tools]`, and in every real run of `bug-fix` on 3.6.0.42's, 3.6.0.43's and 3.6.0.44's tags, and in
    `pre3645/B`, they ran on one model."
  - The evidence: Halo's record of each agent of the real runs of a workflow made from a plan: on 3.6.0.43's tag,
    `rc3643/plan_5e_4b` and the two runs of `rc3643/SD` named one cloud model for the coder, the tester and the
    reviewer; on 3.6.0.44's tag (a Windows PC, one cloud model, driven by a script) `rc3644/plan_5e_4b` from a
    terminal, the two runs of `rc3644/SD` and the gate's Part 4 from Studio did the same, the reviewer picked for
    `reasoning` and the coder and tester for `tools`, and each receipt's line says every agent of the run ran on that
    one model. Every real run of `bug-fix` on 3.6.0.42's, 3.6.0.43's and 3.6.0.44's tags, and `pre3645/B` (a real run
    of 3.6.0.45's code before its tag), ran its coder and tester on one model.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/KNOWN-LIMITS.md:150-154`**
  - Was: "A TaskStop that names nothing running (since 3.6.0.43) or a background shell of its session (since 3.6.0.44)
    is not asked about in print mode (`halo workflows run`), nor outside it where your settings hold no
    `PermissionRequest` hook for any tool: where its mode would ask (`default`, `acceptEdits`) it runs, and the agent
    gets the tool's own answer (`plan` and `dontAsk` refuse it); outside print mode with such a hook it is refused
    unless that hook allows it, and a rule of yours for TaskStop decides it as before."
  - Now: "A TaskStop that names nothing running (since 3.6.0.43) or a background shell of its session (since 3.6.0.44)
    is not asked about in print mode (`halo workflows run`), nor outside it where your settings hold no
    `PermissionRequest` hook for any tool and no `--permission-prompt-tool` is asked: where its mode would ask
    (`default`, `acceptEdits`) it runs, and the agent gets the tool's own answer (`plan` and `dontAsk` refuse it);
    outside print mode with such a hook or prompt tool it is refused unless that hook or tool allows it, and a rule of
    yours for TaskStop decides it as before."
  - The evidence: `halo_harness/agent/policy_gate.py` `_nobody_answers`: outside print mode it is false where the
    session has a `PermissionRequest` hook, or a `--permission-prompt-tool` without `--permission-prompts none`; then
    `_stops_nothing` and `_stops_a_shell` leave the mode's ask as it is. `halo_harness/agent/loop.py` asks the hook
    first, then the prompt tool, and refuses the call unless one allows it. Read in the code, not run.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/KNOWN-LIMITS.md:167`** (a limit added after this line)
  - Was: the page had no line for this.
  - Now: added after it, nothing removed: "**The mark on a command that ran under consent is kept in its agent's
    session log only** (3.6.0.45). The result line of such a command there carries `allowed_by: consent`. The receipt
    keeps its count per step, and nothing else in Halo reads the mark yet: the receipt, and what Studio shows of a run,
    are built as before. A result line that Halo writes in place of a missing one carries no mark, whether or not the
    command was counted: Halo writes one when a turn ends on an interrupt or an error, when a session's log is opened
    again or switched to, and for a call that its turn never reached. A counted command that was held back to run with
    reads next to it, and then did not start because the turn was interrupted or a new message came first, keeps the
    mark on the line Halo writes for it, and stays in the step's count. Both are read in the code, not run."
  - The evidence: `halo_harness/agent/loop.py` (where a call that a run's consent let run is counted, the same call is
    marked) and `halo_harness/agent/log.py`, `append_tool_result` (the key `allowed_by` on the call's result line);
    `tests/test_crew_flow_run.py`, `test_each_command_that_ran_under_consent_is_marked_on_its_own_result_line`. Nothing
    else in `halo_harness` names the key: the receipt's count per step is built from the run's own facts, as before.
    The line written in place of a missing result: `halo_harness/agent/invariants.py`, `synthesize_missing_results` (it
    passes the call's id, the reason as the text and the error flag, and nothing else), called where a turn ends on an
    interrupt or an error, where a session's log is opened again and where a session switches to another log
    (`halo_harness/agent/loop.py`, `halo_harness/agent/session_switch.py`); and `_synthesize_unrun_tool_results`
    (`halo_harness/agent/loop.py`), which makes a new line, with no mark, for a call its turn never reached. The mark
    is set on the call where it is counted, and `_finalize_tool_result` (`halo_harness/agent/loop.py`) passes it on
    wherever the loop writes that call's own line: also for a Bash command that was queued to run with the reads beside
    it and then not run (`_abandon_queued`, and the branch for a new message, in the same file). The count is not taken
    back (`halo_harness/crew/run_consent.py`, `count`). No test looks at either kind of line for the mark.
  - Corrected 2026-12-27, in 3.6.0.45.
- **`docs/KNOWN-LIMITS.md:192`**
  - Was: "On the tag itself it is not yet run."
  - Now: "On 3.6.0.44's tag, with the same rules and consent (`rc3644/D`: on Windows, on one cloud model, from a
    terminal), six commands of the tester that started `python`, `python3` or `py` by name were refused and listed
    (five in Bash, one in PowerShell); none named the program by its path, so the new matching was not exercised there;
    the tests ran as `pytest`, and the run read `task: not met` (the tester's no, exit 2)."
  - The evidence: `rc3644/D`, on 3.6.0.44's tag (a Windows PC, one cloud model, from a terminal, driven by a script),
    with deny rules on `python`, `python3` and `py` for both shells and consent for both agents: six of the tester's
    commands were refused `denied by rule` (five in Bash, one in PowerShell) and listed as blocking; no command of the
    run named the program by its path; the tests ran as `pytest`; the receipt reads `task: not met · verified:
    self-reported · not a success`, exit 2, after the tester's no.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/KNOWN-LIMITS.md:201-204`**
  - Was: "And all five again on 3.6.0.43's tag (on Windows, on one cloud model), each refused call listed. In two of
    those runs a command that ran then did what the refused calls were for: under the deny rule on `python` the same
    tests ran by the program's full path (the limit above), and under the ask rule a `python -c` command wrote the line
    that the two refused shell writes aimed at (a path rule holds for a command only where Halo can read the path in
    it)."
  - Now: Added after it, nothing removed: "All five were seen again on 3.6.0.44's tag (`rc3644` C, D, E, K and N, from
    a terminal: on Windows, on one cloud model), each refused call listed as blocking; there, in D the tests ran as
    `pytest` after the refused `python` commands, and in E the coder made its refused change with a `python` command
    that its consent let run, as the coder of `rc3644/SE` did after its one refused Edit (a run with consent for both
    agents, started through the route Studio's Run it calls)."
  - The evidence: The gate's runs on 3.6.0.44's tag (a Windows PC, one cloud model, from a terminal, driven by a
    script): E (home at `default`, consent): two Edits of the coder refused and listed; D (deny rules): six commands
    refused and listed, the tests then ran as `pytest`; K (ask rule for changes): `echo checked >>
    protected/ledger.txt` refused, its refusal naming the mode's ask; N (consent for the coder only): every command of
    the tester refused while the coder's ran; C (after B, same home, no consent): every command that does more than
    read refused. Each receipt lists every refusal as blocking. In E the coder then changed `app.py` with a consented
    `python -` command. On that tag `rc3644/SE` too (the shipped `bug-fix` started through the route Studio's Run it
    calls, with consent for both agents, driven by a script): its receipt lists one refused Edit of the coder (`nobody
    could be asked`, blocking), and the coder then changed `app.py` with a `python -` command, which ran (the run had
    consent for the coder's commands; that step's line counts five commands under consent).
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/KNOWN-LIMITS.md:217-222`**
  - Was: "Since 3.6.0.43 a TaskStop that names nothing running is not asked about in print mode (`halo workflows run`),
    nor outside it where your settings hold no `PermissionRequest` hook for any tool, with consent or without: where
    its mode would ask it runs, and `plan` and `dontAsk` refuse it as before (tested on stand-ins; seen with consent in
    two real runs on 3.6.0.43's tag, from a terminal, where five such calls ran, and from Studio's Run it, where the
    Feed's last rows show two; none was listed as refused)."
  - Now: "Since 3.6.0.43 a TaskStop that names nothing running is not asked about in print mode (`halo workflows run`),
    nor outside it where your settings hold no `PermissionRequest` hook for any tool and no `--permission-prompt-tool`
    is asked, with consent or without: where its mode would ask it runs, and `plan` and `dontAsk` refuse it as before
    (tested on stand-ins; seen with consent in two real runs on 3.6.0.43's tag, from a terminal, where five such calls
    ran, and from Studio's Run it, where the Feed's last rows show two; none was listed as refused)."
  - The evidence: As for `docs/KNOWN-LIMITS.md:150-154`. The runs named are unchanged: the runs of the gate on
    3.6.0.44's tag (`rc3644`) and `pre3645/B` hold no TaskStop that named nothing running.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/KNOWN-LIMITS.md:226-228`**
  - Was: "Since 3.6.0.44 such a TaskStop is not asked about in those same places: it runs, and stops the shell if it
    still runs (tested on stand-ins; on the tag itself not yet run)."
  - Now: "Since 3.6.0.44 such a TaskStop is not asked about in those same places: it runs, and stops the shell if it
    still runs (tested on stand-ins; seen with consent in one real run on 3.6.0.44's tag, `rc3644/D`, from a terminal,
    where the tester's TaskStop for a shell of its own that a time limit had moved to the background ran, the tool
    answered `Stopped background job <id>.`, and it was not listed as refused)."
  - The evidence: A real run on 3.6.0.44's tag (`rc3644/D`: `halo workflows run bug-fix` with `--allow-commands
    coder,tester`, on Windows, on one cloud model, driven by a script): the tester's command was moved to the
    background at its 120,000 ms limit, its TaskStop naming that shell ran and was answered `Stopped background job
    <id>.`, and the receipt's six refused calls are all commands (Bash and PowerShell), none a TaskStop. It is the only
    TaskStop for a background shell among the runs of `rc3644` and `pre3645/B`.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/KNOWN-LIMITS.md:230-233`**
  - Was: "Since 3.6.0.44 that is said only in a run whose task is met or that has no check: a run whose task is not met
    or not known lists every refused call as blocking (tested on stand-ins; in two real runs of 3.6.0.44's code before
    its tag, without consent, 42 of 42 and 39 of 39 refused calls were listed as blocking, `pre3644/A` from a terminal
    and `pre3644/SB` from Studio; on the tag itself not yet run)."
  - Now: "Since 3.6.0.44 that is said only in a run whose task is met or that has no check: a run whose task is not met
    or not known lists every refused call as blocking (tested on stand-ins; in two real runs of 3.6.0.44's code before
    its tag, without consent, 42 of 42 and 39 of 39 refused calls were listed as blocking, `pre3644/A` from a terminal
    and `pre3644/SB` from Studio; on 3.6.0.44's tag every refused call was listed as blocking in each of seven such
    runs, `rc3644` A, C, D, K and N from a terminal, 40, 33, 6, 1 and 51, and SB and the first run of SD from Studio,
    25 and 94)."
  - The evidence: The receipts of the gate's runs on 3.6.0.44's tag (a Windows PC, one cloud model, driven by a script)
    whose task was not known (A, C, N from a terminal; SB and SD's first run from Studio) or not met (D, K from a
    terminal): `refused: 40 (40 blocking, 0 recovered)`, `33 (33 blocking, 0 recovered)`, `6 (6 blocking, 0
    recovered)`, `1 (1 blocking, 0 recovered)`, `51 (51 blocking, 0 recovered)`, `25 (25 blocking, 0 recovered)` and
    `94 (94 blocking, 0 recovered)`. The code: `halo_harness/crew/run_truth.py`.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/KNOWN-LIMITS.md:242-245`**
  - Was: "In a run whose task is not met or not known it is listed as blocking whatever ran later (3.6.0.44, tested on
    stand-ins; in two real runs of 3.6.0.44's code before its tag whose checks could not run, a refused Glob and two
    refused Reads were among the calls listed as blocking, `pre3644/A` and `pre3644/SB`): on 3.6.0.43's tag two refused
    Globs of such a run read recovered, after a later Glob of the same agent."
  - Now: "In a run whose task is not met or not known it is listed as blocking whatever ran later (3.6.0.44, tested on
    stand-ins; in two real runs of 3.6.0.44's code before its tag whose checks could not run, a refused Glob and two
    refused Reads were among the calls listed as blocking, `pre3644/A` and `pre3644/SB`, and on 3.6.0.44's tag, in
    three such runs, two refused Globs in `rc3644/A`, two Reads and a Glob in `rc3644/N` (from a terminal) and a Read
    in the first run of `rc3644/SD` (from Studio)): on 3.6.0.43's tag two refused Globs of such a run read recovered,
    after a later Glob of the same agent."
  - The evidence: The receipts of `rc3644/A` and `rc3644/N` (from a terminal) and of the first run of `rc3644/SD` (from
    Studio), on 3.6.0.44's tag, each with its task not known: their refused calls include two Globs of A's tester, two
    Reads and a Glob of N's tester and one Read of SD's coder, each listed as blocking.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/KNOWN-LIMITS.md:254-255`**
  - Was: "Since 3.6.0.44 it is not asked about there: it runs, and stops the shell if it still runs (tested on
    stand-ins; on the tag itself not yet run)."
  - Now: "Since 3.6.0.44 it is not asked about in print mode (`halo workflows run`), nor outside it where your settings
    hold no `PermissionRequest` hook for any tool and no `--permission-prompt-tool` is asked: it runs, and stops the
    shell if it still runs (tested on stand-ins; seen in one real run on 3.6.0.44's tag, `rc3644/D`, from a terminal,
    with consent, where the tester's TaskStop for a shell of its own ran and the tool answered `Stopped background job
    <id>.`)."
  - The evidence: "There" was "where nobody can answer": with a `PermissionRequest` hook for another tool, or a
    `--permission-prompt-tool`, `halo_harness/agent/policy_gate.py` `_nobody_answers` is false, the mode's ask stands,
    and `halo_harness/agent/loop.py` refuses the call unless the hook or tool allows it; the sentence now names the
    places where it runs. The real run: as for `docs/KNOWN-LIMITS.md:226-228` (`rc3644/D`).
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/KNOWN-LIMITS.md:258-260`**
  - Was: "Neither is a TaskStop that names nothing running asked about there:
    [ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md#a-taskstop-that-names-nothing-running-36043)."
  - Now: "Neither is a TaskStop that names nothing running asked about in those places:
    [ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md#a-taskstop-that-names-nothing-running-36043)."
  - The evidence: "There" pointed to "where nobody can answer". A `PermissionRequest` hook for another tool does not
    answer a TaskStop, yet with one the call is asked about and refused (`halo_harness/agent/policy_gate.py`
    `_nobody_answers`, `_stops_nothing`). It now points to the places the bullet names: print mode, and outside it with
    no such hook and no prompt tool asked.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/KNOWN-LIMITS.md:267-268`**
  - Was: "Since 3.6.0.44 a run whose task is not met lists that refusal as blocking all the same (it calls no refusal
    recovered); its no still reads `not met`, and its exit code stays as it was."
  - Now: "Since 3.6.0.44 a run whose task is not met lists that refusal as blocking all the same (it calls no refusal
    recovered); its no still reads `not met`, and its exit code stays as it was: seen on 3.6.0.44's tag in `rc3644/D`,
    where in the last step a deny rule refused the tester's `python -c` command, its tests then ran as `pytest`, and
    its no read `not met`, with that refusal listed as blocking (exit 2)."
  - The evidence: `rc3644/D`, on 3.6.0.44's tag: in step 3 the tester's `python -c` command was refused by the deny
    rule, its `pytest` commands then ran, and it answered no; the step line reads `task: not met, self-reported ...
    refused: 1 (1 blocking, 0 recovered)`, and the run exits 2.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/KNOWN-LIMITS.md:273-279`**
  - Was: "**A workflow has built working code from a folder with no code in fourteen real runs** (one small project, on
    Windows): six on one cloud model (on 3.6.0.32, 3.6.0.33, 3.6.0.34 twice, 3.6.0.39 and 3.6.0.40), one on 3.6.0.42's
    tag, four on 3.6.0.43's tag and three of 3.6.0.44's code before its tag (`sitting_2026-12-26/A` of `pre3644`,
    `pre3644b` and `pre3644c`) (on one or two cloud models, driven by a script). Each time the project's own tests, and
    from 3.6.0.33 on an acceptance check written before the run, passed when run afterwards. Of the six, three were a
    success by the run's own words; in the other three the checking agent's last answer was a no. Of the eight, two
    were a success by the run's own words."
  - Now: "**A workflow has built working code from a folder with no code in sixteen real runs** (one small project, on
    Windows): six on one cloud model (on 3.6.0.32, 3.6.0.33, 3.6.0.34 twice, 3.6.0.39 and 3.6.0.40), one on 3.6.0.42's
    tag, four on 3.6.0.43's tag, three of 3.6.0.44's code before its tag (`sitting_2026-12-26/A` of `pre3644`,
    `pre3644b` and `pre3644c`) and two on 3.6.0.44's tag (`rc3644/plan_5e_4b`, from a terminal, and the gate's Part 4,
    `rc3644/sitting_2026-12-26/A`) (on one or two cloud models, driven by a script). Each time the project's own tests,
    and from 3.6.0.33 on an acceptance check written before the run, passed when run afterwards. Of the six, three were
    a success by the run's own words; in the other three the checking agent's last answer was a no. Of the ten, four
    were a success by the run's own words."
  - The evidence: Two more runs of the same project on 3.6.0.44's tag (a Windows PC, one cloud model, driven by a
    script), each from a folder that held only its README: `rc3644/plan_5e_4b` (from a terminal) and the gate's Part 4,
    `rc3644/sitting_2026-12-26/A` (Run it pressed in Studio's page by the script). In each, the acceptance check filed
    before the run exited 0 ("acceptance: holds") and the folder's own tests passed afterwards (41 and 15 tests, OK),
    and the run read `ran to its end · task: met · verified: self-reported · a success`. With them, ten runs since
    3.6.0.42's tag, four of them a success by their own words.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/KNOWN-LIMITS.md:298-299`**
  - Was: "Before 3.6.0.44's tag three real runs of its code recorded 2 (`pre3644/A`), 3 (`pre3644/D`) and 0
    (`pre3644b/D`) (on Windows, on one cloud model, driven by a script)."
  - Now: Added after it, nothing removed: "On 3.6.0.44's tag eleven real runs recorded 0 twice, 1 once (a run stopped
    with Ctrl+C), 2 six times and 3 twice (on Windows, on one cloud model, driven by a script), and a real run of
    3.6.0.45's code before its tag recorded 0 (`pre3645/B`)."
  - The evidence: The exit code saved with each real run of `halo workflows run` on 3.6.0.44's tag (`rc3644`, 11 runs,
    a Windows PC, one cloud model, driven by a script): 0 for B and plan_5e_4b; 1 for S (Ctrl+C typed while step 3
    ran); 2 for A, C, D, G, K and N; 3 for E and X. `pre3645/B`, a real run of 3.6.0.45's code before its tag (the
    shipped `bug-fix`, consent for both agents, a fresh folder): `a success`, exit 0.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/KNOWN-LIMITS.md:315`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "**A plan's "What is still missing" can say nothing while questions
    are open.** That section of `plan.md` lists only what the plan itself lacks, not its open questions (read in the
    code). In two real runs of the planner on 3.6.0.44's tag, driven by a script, it said "_nothing_" beside six open
    questions, one of them joining two others, and a Done-when line asking that they be decided before work starts
    (`rc3644/plan_5e_4b`, whose ready line named the six), and beside one open question
    (`rc3644/sitting_2026-12-26/A`). The record holds the same in fifteen earlier real runs of the planner, driven by a
    script, back to 3.6.0.30: "_nothing_" beside one to seven open questions (one run on 3.6.0.30, two on 3.6.0.32, one
    on 3.6.0.33, two on 3.6.0.34, one on 3.6.0.39, two on 3.6.0.40, one on 3.6.0.42's tag, two on 3.6.0.43's tag and
    three of 3.6.0.44's code before its tag). It is not fixed in this release."
  - The evidence: Code: halo_harness/crew/plan_md.py writes "What is still missing" from the plan's `problems` and
    "nothing" when there are none; the open questions are their own section. Real runs on 3.6.0.44's tag, driven by a
    script: `rc3644/plan_5e_4b` (a plan made through Studio's routes) wrote six open questions, the sixth joining the
    third and fourth, a Done-when line "Before implementation starts, the behavior ... is decided", and "What is still
    missing: _nothing_"; its ready line named the six. `rc3644/sitting_2026-12-26/A` wrote one open question and
    "_nothing_". Earlier real runs, each plan as its folder keeps it (for the gates' runs and the sittings, the plan
    from before the run): "_nothing_" beside three open questions in `demo3` (3.6.0.30), one in
    `demo3_3632_network_drop` and two in `demo4_3632` (3.6.0.32), four in `rc3633/plan_5e_4b`, seven and four in
    `rc3634/plan_5e_4b` and `rc3634/plan_5e_4b_attempt3`, five in `rc3639/plan_5e_4b`, four in `rc3640/plan_5e_4b`, two
    in `sitting_2026-12-23/A_attempt2` (an installed 3.6.0.40), four in `rc3642/plan_5e_4b`, one and two in
    `rc3643/sitting_2026-12-25/A` and `A_attempt3`, and one, two and one in `pre3644`, `pre3644b` and `pre3644c` (the
    folder `sitting_2026-12-26/A`). Of the 25 plans the record keeps (a copy taken after a run apart), the other eight
    name something missing (six) or hold no open question (two).
  - Corrected 2026-12-27, in 3.6.0.45.
- **`docs/KNOWN-LIMITS.md:327-328`**
  - Was: "A pick and your own words filled it in real runs of the planner on 3.6.0.43's tag (driven by a script); You
    decide's case is tested on stand-ins, not yet in a real run."
  - Now: "A pick and your own words filled it in real runs of the planner on 3.6.0.43's tag and on 3.6.0.44's tag
    (driven by a script); You decide's case is tested on stand-ins, not yet in a real run."
  - The evidence: Two real runs of the planner on 3.6.0.44's tag, driven by a script: in `rc3644/sitting_2026-12-26/A`
    the first question of round 1 ("Who is the main user of tally.py?") was answered with a pick, and the plan's "Who
    it is for" holds that pick's words; in `rc3644/plan_5e_4b` (a plan made through Studio's routes) it was answered in
    the script's own words, and the plan's "Who it is for" holds them. Neither run chose You decide, and no run since
    holds a planner run.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/KNOWN-LIMITS.md:361-368`**
  - Was: "Through its own routes: on 3.6.0.33, 3.6.0.34, 3.6.0.39 and 3.6.0.40, each time five runs with pictures of
    the page at each run's end (a success, three that ran to their end without one, one stopped; on 3.6.0.40 two of
    them were run again), and two more, one after the other, in one Studio; runs on 3.6.0.32; and seven runs on
    3.6.0.42's tag, eight on 3.6.0.43's tag and three of 3.6.0.44's code before its tag (`pre3644` SA and SB,
    `pre3644b` SA). ... Seven more were made that way, one on an installed 3.6.0.42 and three on an installed 3.6.0.43,
    each at its tag, and three of 3.6.0.44's code before its tag (`sitting_2026-12-26/A` of `pre3644`, `pre3644b` and
    `pre3644c`), and each of the seven ran to its end (two of them a success by its own words)."
  - Now: "Through its own routes: on 3.6.0.33, 3.6.0.34, 3.6.0.39 and 3.6.0.40, each time five runs with pictures of
    the page at each run's end (a success, three that ran to their end without one, one stopped; on 3.6.0.40 two of
    them were run again), and two more, one after the other, in one Studio; runs on 3.6.0.32; and seven runs on
    3.6.0.42's tag, eight on 3.6.0.43's tag, three of 3.6.0.44's code before its tag (`pre3644` SA and SB, `pre3644b`
    SA) and seven on 3.6.0.44's tag (`rc3644` SA, SB, SG, SS and SE, and the two of `rc3644/SD`). ... Eight more were
    made that way, one on an installed 3.6.0.42, three on an installed 3.6.0.43 and one on an installed 3.6.0.44, each
    at its tag (`rc3644/sitting_2026-12-26/A` the last), and three of 3.6.0.44's code before its tag
    (`sitting_2026-12-26/A` of `pre3644`, `pre3644b` and `pre3644c`), and each of the eight ran to its end (three of
    them a success by its own words)."
  - The evidence: Real runs from Studio on 3.6.0.44's tag, on Windows, driven by a script. Through Studio's routes:
    `rc3644` SA, SB, SG, SS and SE, each with pictures of the page at its end (four ran to their end without a success,
    one was stopped from Studio), and the two runs of `rc3644/SD`, one after the other under one Studio: seven. By a
    press of Run it in the page, in Halo's own headless browser: `rc3644/sitting_2026-12-26/A`, on an installed
    3.6.0.44, which ran to its end, a success by its own words ("ran to its end · task: met · verified: self-reported ·
    a success"). No run since that tag was started from Studio.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/KNOWN-LIMITS.md:371`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "**Session's Live drawer can count "1 hand-off outside the map" for a
    run the map drew in its own box.** After a run started through the route Run it calls, on a map whose box is that
    workflow, had ended, the drawer's status line said "Done", the cost and "1 hand-off outside the map" ("Done · $0.01
    · 1 hand-off outside the map" in `rc3644/SA`) while the drawer drew the run in the map's box; the head of Agents →
    4 · Live said "Done" and the cost only. Seen in real runs from Studio, driven by a script: on 3.6.0.40 (`rc3640`
    SA, SB, SE, SE_attempt2, SG, SS and SS_attempt2), on 3.6.0.42's tag (`rc3642` SA, SB, SE, SG and SS), on 3.6.0.43's
    tag (`rc3643` SA, SB, SB_attempt2, SE, SG and SS), in two of the three such runs of 3.6.0.44's code before its tag
    (`pre3644/SB` and `pre3644b/SA`; in `pre3644/SA` the line said "Done" and the cost only) and on 3.6.0.44's tag
    (`rc3644` SA, SB, SE, SG and SS). The cause is not known; it is not fixed in this release."
  - The evidence: Real runs from Studio, driven by a script: the shipped `bug-fix` workflow, started through the route
    Run it calls, on a map whose box is that workflow. The pictures of Session's Live drawer at each run's end show "1
    hand-off outside the map" at the end of its status line and the run inside the map's box, in seven runs on 3.6.0.40
    (`rc3640` SA, SB, SE, SE_attempt2, SG, SS, SS_attempt2), five on 3.6.0.42's tag (`rc3642` SA, SB, SE, SG, SS), six
    on 3.6.0.43's tag (`rc3643` SA, SB, SB_attempt2, SE, SG, SS), two of 3.6.0.44's code before its tag (`pre3644/SB`,
    `pre3644b/SA`) and five on 3.6.0.44's tag (`rc3644` SA, SB, SE, SG, SS); the picture of Agents → 4 · Live shows
    "Done" and the cost only. In `pre3644/SA`, the third such run of 3.6.0.44's code before its tag, the drawer's line
    reads "Done · $0.01" and no more, over the run in the map's box. The pictures of the runs from Studio on 3.6.0.33,
    3.6.0.34 and 3.6.0.39 (`rc3633`, `rc3634`, `rc3639`: no map named in how they were started), and the kept text of
    the nine runs started by a press of Run it for a workflow made from a plan, show the line without those words. The
    count is drawn by halo_harness/studio/ui/src/routes/crew/map/truth.ts statusLine (`off`); 3.6.0.45 does not change
    it.
  - Corrected 2026-12-27, in 3.6.0.45.
- **`docs/KNOWN-LIMITS.md:377`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "**Run it's form runs two sentences together and draws one field past
    its panel.** With both agents' ticks shown, the second tick's label runs into the next sentence ("tester runs
    commands without askingA tick lets that agent run its commands ..."), and the "Wait for me before:" field ("no
    step") can reach past the right edge of its panel. The first was seen in each of the nine real runs on record in
    which a script pressed Run it in the page with both ticks set: on an installed 3.6.0.40 and 3.6.0.42, in three runs
    on 3.6.0.43's tag, in three runs of 3.6.0.44's code before its tag, and in the gate's Part 4 on 3.6.0.44's tag
    (`rc3644/sitting_2026-12-26/A`). The second was seen in six of them: on the installed 3.6.0.42, in the second of
    the three on 3.6.0.43's tag, in the three of 3.6.0.44's code before its tag and in the gate's Part 4; in the other
    three the field stood inside its panel. In the gate's Part 4 the ticks and what the page sent were right. It is not
    fixed in this release."
  - The evidence: Real runs in which a script pressed Run it in Studio's page for a workflow made from a plan, with
    both ticks set: nine on record (`sitting_2026-12-23/A_attempt2` on an installed 3.6.0.40; `sitting_2026-12-25/A` on
    an installed 3.6.0.42; `rc3643/sitting_2026-12-25`, the folders `A`, `A_attempt2` and `A_attempt3`; `pre3644`,
    `pre3644b` and `pre3644c`, the folder `sitting_2026-12-26/A`, of 3.6.0.44's code before its tag;
    `rc3644/sitting_2026-12-26/A`). The kept text of each ticked form reads "tester runs commands without askingA tick
    lets that agent run its commands ...". The picture of the ticked form draws the "Wait for me before:" field under
    its label, running past its panel into the plan beside it, in six (`sitting_2026-12-25/A`,
    `rc3643/sitting_2026-12-25/A_attempt2`, the three of `pre3644`, `pre3644b` and `pre3644c`, and
    `rc3644/sitting_2026-12-26/A`), and beside its label, inside the panel, in three (`sitting_2026-12-23/A_attempt2`,
    `rc3643/sitting_2026-12-25/A` and `A_attempt3`). In `rc3644/sitting_2026-12-26/A` the page posted exactly the two
    ticks as the run's consent. The note's words are halo_harness/studio/ui/src/routes/crew/flows/runWords.ts; 3.6.0.45
    changes no Studio code.
  - Corrected 2026-12-27, in 3.6.0.45.
- **`docs/KNOWN-LIMITS.md:379-386`**
  - Was: "The Feed shortens that row to 260 characters unless **Full output** is on; of the three real runs of
    3.6.0.44's code before its tag that were started by a press of Run it (`sitting_2026-12-26/A` of `pre3644`,
    `pre3644b` and `pre3644c`), it was drawn cut at 260 characters in the first two (the line was 410 and 564
    characters long: the agents ran on two models) and whole in the third (157 characters: every agent ran on one
    model). ... The head's line is not tested, and was seen in two real runs before the tag (the second and the third
    of the three above, each after a click on the run's name)."
  - Now: "The Feed shortens that row to 260 characters unless **Full output** is on; of the three real runs of
    3.6.0.44's code before its tag that were started by a press of Run it (`sitting_2026-12-26/A` of `pre3644`,
    `pre3644b` and `pre3644c`), it was drawn cut at 260 characters in the first two (the line was 410 and 564
    characters long: the agents ran on two models) and whole in the third (157 characters: every agent ran on one
    model); in the one run started that way on 3.6.0.44's tag (`rc3644/sitting_2026-12-26/A`) it was drawn whole (157
    characters: every agent ran on one model). ... The head's line is not tested, and was seen in two real runs before
    3.6.0.44's tag (the second and the third of the three above) and in the one on that tag, each after a click on the
    run's name."
  - The evidence: `rc3644/sitting_2026-12-26/A`, on an installed 3.6.0.44 at its tag, started by a press of Run it in
    the page, driven by a script: the Feed's last two rows were the run's end line and the assessment line, 157
    characters long and drawn whole (every agent of the run ran on one cloud model); after a press on the run's name in
    one of the Feed's rows, the head of the Feed of Agents → 4 · Live said that line whole.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/KNOWN-LIMITS.md:390-391`**
  - Was: "On 3.6.0.43's tag the head said it again, and its chip, pressed in the page, listed two sessions: the one the
    page showed and the first run's."
  - Now: "On 3.6.0.43's tag and on 3.6.0.44's tag (`rc3644/SD`) the head said it again, and its chip, pressed in the
    page, listed two sessions: the one the page showed and the first run's."
  - The evidence: `rc3644/SD`, on 3.6.0.44's tag, on Windows, driven by a script: two runs started one after the other
    under one Studio through its routes; after the second, Studio listed both runs' sessions as idle, the head said "1
    other session running", and its chip, pressed in the page, listed two sessions: the second run's (the one the page
    showed) and the first run's.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/KNOWN-LIMITS.md:398`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "**The status line can draw a higher cost than the run's receipt.**
    After a run from Studio ended, the line "Done · $..." of Session's Live drawer and of the head of Agents → 4 · Live
    drew $0.06 where the receipt said $0.0302, about twice (the gate's Part 4, `rc3644/sitting_2026-12-26/A`), $0.02
    for $0.0091 (`rc3644/SG`), and $0.01 for $0.0043 (`rc3644/SA`) and for $0.0036 (`rc3644/SS`): four real runs on
    3.6.0.44's tag, driven by a script. The record of the earlier real runs from Studio holds the same, back to
    3.6.0.33: in each of the 31 whose kept line would differ at its two decimals between the receipt's cost and twice
    that cost, it drew the doubled figure ($0.25 for $0.1248 in `rc3642/SG`, $0.20 for $0.0997 in
    `pre3644b/sitting_2026-12-26/A`). They are 24 runs started through the route Run it calls (on 3.6.0.33, 3.6.0.34,
    3.6.0.39, 3.6.0.40, on 3.6.0.42's and 3.6.0.43's tags and of 3.6.0.44's code before its tag) and seven started by a
    press of Run it in the page (on an installed 3.6.0.42, on 3.6.0.43's tag and of 3.6.0.44's code before its tag).
    The cause is not known; it is not fixed in this release."
  - The evidence: Real runs from Studio, driven by a script. On 3.6.0.44's tag: in `rc3644/sitting_2026-12-26/A` the
    status line said "Done · $0.06" and the receipt $0.0302; in `rc3644/SG` "$0.02" against $0.0091; in `rc3644/SA` and
    `rc3644/SS` "$0.01" against $0.0043 and $0.0036. Earlier: the line's figure is twice the receipt's cost, rounded to
    cents, and not the cost itself, in 24 runs started through the route Run it calls, read from the pictures of each
    run's end (`rc3633` SA, SE, SG; `rc3634` SA, SE; `rc3639` SA, SB, SE, SS; `rc3640` SA, SB, SE_attempt2, SS,
    SS_attempt2; `rc3642` SB, SE, SG, SS; `rc3643` SA, SB, SG, SS; `pre3644/SB`; `pre3644b/SA`), and in seven runs
    started by a press of Run it, read from the page's own text, kept beside the pictures (`sitting_2026-12-25/A` on an
    installed 3.6.0.42: "$0.03" against $0.0126; `rc3643/sitting_2026-12-25`, the folders `A`, `A_attempt2` and
    `A_attempt3`: "$0.04", "$0.17" and "$0.14" against $0.0211, $0.0826 and $0.0723; `pre3644`, `pre3644b` and
    `pre3644c`, the folder `sitting_2026-12-26/A`: "$0.06", "$0.20" and "$0.08" against $0.0281, $0.0997 and $0.0400).
    In the other runs on record whose line is kept, the two figures are the same at two decimals (`rc3644` SB and SE
    among them) or the cost is zero. The line is drawn by halo_harness/studio/ui/src/routes/crew/map/truth.ts
    statusLine (rounded to cents) from halo_harness/studio/ui/src/routes/session/statusOf.ts statusOf (the session's
    cost, shares.ts spentBy); 3.6.0.45 does not change these files.
  - Corrected 2026-12-27, in 3.6.0.45.
- **`docs/KNOWN-LIMITS.md:403`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "**A run stopped from Studio can draw its stopped step as done.** In
    the one real run stopped by Studio's Stop on 3.6.0.44's tag (`rc3644/SS`, pressed by a script), the run's box in
    Session's Live drawer and in Agents → 4 · Live drew step 3 "done" where the receipt's step 3 said "stopped by you";
    the box's end words under the steps were the receipt's ("stopped by you · task: not known · verified: none · not a
    success"). The same was drawn in the four earlier real runs in which a script pressed the Stop of the run's own row
    in the page: step 3 "done" in `rc3640/SS` and `rc3640/SS_attempt2` (on 3.6.0.40) and in `rc3643/SS`, and step 2
    "done" in `rc3642/SS`, each over those end words, where the receipt said "stopped by you during step 3" (step 2 in
    `rc3642/SS`). In the three stopped runs on record before those (`rc3633/SS`, `rc3634/SS` and `rc3639/SS`), which a
    script stopped with the session's interrupt (what the page sends from the Stop on a running `!` command), not with
    the Stop of the run's row, the stopped step was drawn "stopped". The cause is not known; it is not fixed in this
    release."
  - The evidence: Real runs from Studio stopped while they ran, driven by a script; the page's own text at each run's
    end is kept beside the pictures. It draws every step up to the stopped one "done" and the end words "stopped by you
    · task: not known · verified: none · not a success" in `rc3640/SS`, `rc3640/SS_attempt2`, `rc3643/SS` and
    `rc3644/SS` (steps 1 to 3 "done"; each receipt says "stopped by you during step 3", and that of `rc3644/SS` has the
    line "step 3 Run the reproduction and the tests again: stopped by you") and in `rc3642/SS` (steps 1 and 2 "done",
    step 3 "next"; its receipt says "stopped by you during step 2"); in each of the five the Stop of the run's own row
    was pressed in the page. In `rc3633/SS` and `rc3634/SS` (stopped during step 2) and in `rc3639/SS` (during step 3),
    which the script stopped with the session's interrupt (it posted `{"cmd": "interrupt"}` to the session; Studio's
    page sends that only from the Stop on a running `!` command:
    `halo_harness/studio/ui/src/routes/session/promptSend.ts`, `stopBang`), not with the Stop of the run's row, the
    stopped step is drawn "stopped". 3.6.0.45 changes no Studio code.
  - Corrected 2026-12-27, in 3.6.0.45.
- **`docs/KNOWN-LIMITS.md:465-466`**
  - Was: "**On 3.6.0.30, Agents -> Live said "No session is open here" while a Claude Code session handed out work**;
    Session showed that session and its worker. Look in Session for a Claude Code session."
  - Now: added after it, nothing removed: "On an installed 3.6.0.40, 3.6.0.42, 3.6.0.43 and 3.6.0.44 (six hand-out
    sittings from 2026-12-23 on, the last before 3.6.0.45's tag; Claude Code driven by a script) Agents → 4 · Live drew
    such a session as one that runs with no map: main's box, with the worker as a line in it."
  - The evidence: The records of six hand-out sittings, Claude Code driven by a script (`sitting_2026-12-23/H` and
    `sitting_2026-12-23/H_attempt2` on an installed 3.6.0.40, `sitting_2026-12-25/H` on an installed 3.6.0.42,
    `rc3643/sitting_2026-12-25/H`, and on an installed 3.6.0.44 `rc3644` and `pre3645`, the folder
    `sitting_2026-12-26/H`): in each, both while main waited on its hand-out and after the job had ended, Agents → 4 ·
    Live read "This session runs with no map ...: main does the work and starts its own agents" and drew main's box
    with the worker's line in it (after the job had ended: `Halo: <the worker's model> · ... · done`).
  - Corrected 2026-12-27, in 3.6.0.45.
- **`docs/KNOWN-LIMITS.md:477-479`**
  - Was: "On an installed Halo on Windows a hand-out's worker is found by its session; this was shown with a stand-in
    launcher, and in real runs on an installed 3.6.0.40, 3.6.0.42 and 3.6.0.43 (Claude Code driven by a script): the
    worker's row was drawn while its job ran, and it drew the job stopped after Studio's Stop."
  - Now: "On an installed Halo on Windows a hand-out's worker is found by its session; this was shown with a stand-in
    launcher, and in real runs on an installed 3.6.0.40, 3.6.0.42, 3.6.0.43 and 3.6.0.44, and on an installed 3.6.0.44
    again before 3.6.0.45's tag (Claude Code driven by a script): the worker's row was drawn while its job ran, and it
    drew the job stopped after Studio's Stop."
  - The evidence: `rc3644/sitting_2026-12-26/H` (an installed 3.6.0.44, at its tag) and `pre3645/sitting_2026-12-26/H`
    (an installed 3.6.0.44, before 3.6.0.45's tag), each a hand-out from Claude Code through the plugin, driven by a
    script, on Windows: the worker's row read "running" while its job ran, and after Studio's Stop, pressed in the page
    by the script, it drew the job stopped.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/KNOWN-LIMITS.md:481-486`**
  - Was: "A hand-out's turns and tokens, one meaning per number: in real runs on 3.6.0.40 and on an installed 3.6.0.42
    and 3.6.0.43 `halo_job` and `halo_job_result` gave the same final counts. ... On 3.6.0.42 and 3.6.0.43 (Claude Code
    driven by a script) the Timeline drew the worker's line of numbers while it ran, with the numbers Studio's live row
    had at that moment, not the job's final counts; on 3.6.0.43, after the job ended, Cost's worker line drew its final
    counts."
  - Now: "A hand-out's turns and tokens, one meaning per number: in real runs on 3.6.0.40, on an installed 3.6.0.42,
    3.6.0.43 and 3.6.0.44, and on an installed 3.6.0.44 again before 3.6.0.45's tag, `halo_job` and `halo_job_result`
    gave the same final counts. ... On 3.6.0.42, 3.6.0.43 and 3.6.0.44 (Claude Code driven by a script) the Timeline
    drew the worker's line of numbers while it ran, with the numbers Studio's live row had at that moment, not the
    job's final counts (in the run at 3.6.0.44's tag both pictures were taken before the worker's first call had ended,
    and drew 0 turns and 0 tokens); on 3.6.0.43 and 3.6.0.44, after the job ended, Cost's worker line drew its final
    counts."
  - The evidence: `rc3644/sitting_2026-12-26/H` and `pre3645/sitting_2026-12-26/H`, each on an installed 3.6.0.44, a
    hand-out from Claude Code through the plugin driven by a script: `halo_job` and `halo_job_result` gave the same
    final turns and tokens (2 turns, 2,593 tokens in); in each, Session's Timeline drew the worker's numbers while it
    ran exactly as Studio's live row had them then (at the tag "0 turns · 0 in · 0 out" in both pictures, taken before
    the worker's first call ended; before 3.6.0.45's tag up to "1 turn · 1,201 in · 43 out"), and after the job ended
    Session's Cost drew the worker's final counts.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/KNOWN-LIMITS.md:486`** (a limit added after this line)
  - Was: the page had no line for this.
  - Now: added after it, nothing removed: "**In every hand-out whose record keeps the worker's calls, the server took a
    load time for both of them**: in six real hand-outs (two on an installed 3.6.0.40, one each on an installed
    3.6.0.42 and 3.6.0.43, and two on an installed 3.6.0.44, at its tag and before 3.6.0.45's tag; on Windows, one
    local model on one card that was not loaded when the job started, Claude Code driven by a script) the worker made
    two calls, and Halo's traffic record gives the server's own load time for each: 11 to 14 s, both at the same window
    (81,920). The job's result names the first of the two (`model_was: loaded in 11.4 s`, for one). Why the server took
    a load time again for the second call is not known; no test covers it, and it is not looked at further in this
    release."
  - The evidence: The records of six hand-outs through the plugin (two of 2026-12-23 on an installed 3.6.0.40, one of
    2026-12-25 on an installed 3.6.0.42, and those of `rc3643`, `rc3644` and `pre3645`; each the folder `H` of its
    sitting): each keeps the worker's two calls from Halo's traffic record, with `num_ctx_sent` 81,920 and a `load_ms`
    between 11,441.9 and 13,490.0 for every one of the twelve calls, and each job's result reads `model_was: loaded in
    N s` with its first call's time (11.4 to 12.4 s). In each, the script had unloaded the model before the hand-out,
    and `ollama ps` listed nothing.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/KNOWN-LIMITS.md:488`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "**A done or stopped hand-out worker's Agent card says "Nothing
    written yet."** It opens on Thinking (0) and says "Nothing written yet. Text and reasoning show here as they
    arrive.", while the Feed beside it shows the done worker's last words (its Output tab was not opened). Seen for a
    done and a stopped worker in five hand-out sittings, Claude Code driven by a script: on an installed 3.6.0.40 (the
    second sitting of 2026-12-23), 3.6.0.42 and 3.6.0.43, in the gate on 3.6.0.44's tag (`rc3644/sitting_2026-12-26/H`)
    and on an installed 3.6.0.44, before 3.6.0.45's tag (`pre3645/sitting_2026-12-26/H`). The cause is not known; it is
    not fixed in this release."
  - The evidence: The page's own text, kept beside the pictures of Session with the worker's Agent card, in five
    hand-out sittings (`sitting_2026-12-23/H_attempt2` on an installed 3.6.0.40, `sitting_2026-12-25/H` on an installed
    3.6.0.42, `rc3643/sitting_2026-12-25/H`, `rc3644/sitting_2026-12-26/H` and, before 3.6.0.45's tag,
    `pre3645/sitting_2026-12-26/H`): the DONE and the STOPPED card each show "Thinking 0 Working 0 Output" and "Nothing
    written yet. Text and reasoning show here as they arrive."; beside the done card the Feed shows "DONE · ITS LAST
    WORDS" with the worker's answer. The first sitting of 2026-12-23 (`sitting_2026-12-23/H`) keeps no such card. The
    words are halo_harness/studio/ui/src/routes/fleet/StreamViews.tsx; 3.6.0.45 changes no Studio code.
  - Corrected 2026-12-27, in 3.6.0.45.
- **`docs/KNOWN-LIMITS.md:490`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "**`halo local bench --sweep` prints its results twice.** The windows
    and the pick are printed as each lands, then once more from the sweep's kept record, the windows in order of size
    (read in the code); nothing is measured twice. Seen in each of the six sweeps on record that measured windows, each
    started by a script: two on 3.6.0.30 (on two other models), one on an installed 3.6.0.40, one with `--again` on an
    installed 3.6.0.43, and with `--again` in the gate on 3.6.0.44's tag (`rc3644/sitting_2026-12-26/S`) and on an
    installed 3.6.0.44, before 3.6.0.45's tag (`pre3645/sitting_2026-12-26/S`); the last four on one Qwen 4 model. It
    is not fixed in this release."
  - The evidence: Code: halo_harness/local_bench_cli.py _sweep prints each line as it lands (on_line) and then
    providers/local_sweep.py lines(record): every window sorted by size and the pick again. Real runs, each started by
    a script: the two sweeps of 2026-11-29 on 3.6.0.30 (two other models; six and four windows, and the pick, each
    printed twice); `halo local bench --host local --sweep ... --yes` on an installed 3.6.0.40 (`sitting_2026-12-23/S`:
    two windows and "the pick: 81,920 ...", each twice); and with `--again` on an installed 3.6.0.43
    (`pre3644/sweep_rehearsal_on_3643_2026-12-25/S`), in the gate on 3.6.0.44's tag (`rc3644/sitting_2026-12-26/S`) and
    on an installed 3.6.0.44 before 3.6.0.45's tag (`pre3645/sitting_2026-12-26/S`): each printed its two windows and
    its pick twice (the two on 3.6.0.44: "the pick: 81,920 ...", with two loads). The last four ran on one Qwen 4
    model. The one other sweep command on record that printed a pick (`rc3643/sitting_2026-12-25/S`, without `--again`)
    measured nothing: it said the model was swept already and printed the kept record once. Two more on an installed
    3.6.0.40 ended with exit code 1 and printed no window.
  - Corrected 2026-12-27, in 3.6.0.45.
- **`docs/KNOWN-LIMITS.md:492`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "**`halo_job` and `halo_job_result` say `"step": "thinking"` for a job
    that has ended.** For a hand-out that was done both answered `"state": "done"` beside it, and for one stopped by
    Studio's Stop the answer said `"state": "stopped"` beside it: in the six hand-out sittings on record from
    2026-12-23 on, Claude Code driven by a script, on an installed 3.6.0.40 (twice; in the first the Stop was not
    pressed, and the job meant for it ended done), 3.6.0.42 and 3.6.0.43, in the gate on 3.6.0.44's tag
    (`rc3644/sitting_2026-12-26/H`) and on an installed 3.6.0.44, before 3.6.0.45's tag
    (`pre3645/sitting_2026-12-26/H`); and earlier in a hand-out on 3.6.0.30 (2026-11-29), where `halo_job_result`
    answered `"state": "done"` beside it. `step` keeps the worker's last reading from while it ran (read in the code):
    read `state`. It is not fixed in this release."
  - The evidence: Code: halo_harness/guest/hand_out.py, the job's brief(): "step" is the worker's last live reading
    (`self.live.get("current")`), kept after the end. Real runs, Claude Code driven by a script: six hand-out sittings
    (`sitting_2026-12-23/H` and `sitting_2026-12-23/H_attempt2` on an installed 3.6.0.40, `sitting_2026-12-25/H` on an
    installed 3.6.0.42, `rc3643/sitting_2026-12-25/H`, `rc3644/sitting_2026-12-26/H`, and
    `pre3645/sitting_2026-12-26/H` on an installed 3.6.0.44 before 3.6.0.45's tag). In each, the answers for the done
    job say "state": "done" and "step": "thinking". The answer after Studio's Stop says "state": "stopped" and "step":
    "thinking" in the five where the Stop was pressed; in `sitting_2026-12-23/H` it was not pressed (the worker's Agent
    card did not come to show the worker), and the answer for the second job there, which ended by itself, says
    "state": "done" and "step": "thinking". Earlier, in a hand-out of 2026-11-29 on 3.6.0.30 (Claude Code in print
    mode, started by a script; its summary is kept), the answers of `halo_hand_out` and `halo_job_result` say "state":
    "done" and "step": "thinking".
  - Corrected 2026-12-27, in 3.6.0.45.
- **`docs/KNOWN-LIMITS.md:493-494`**
  - Was: "A stop from Studio was run for real on 3.6.0.40 and on an installed 3.6.0.42 and 3.6.0.43 (pressed by a
    script, on Windows): each time the worker's row drew the job stopped, and `halo_job` then said `stopped`, by
    Studio's Stop."
  - Now: "A stop from Studio was run for real on 3.6.0.40, on an installed 3.6.0.42, 3.6.0.43 and 3.6.0.44, and on an
    installed 3.6.0.44 again before 3.6.0.45's tag (pressed by a script, on Windows): each time the worker's row drew
    the job stopped, and `halo_job` then said `stopped`, by Studio's Stop."
  - The evidence: `rc3644/sitting_2026-12-26/H` (at 3.6.0.44's tag) and `pre3645/sitting_2026-12-26/H` (before
    3.6.0.45's tag), each on an installed 3.6.0.44 on Windows: the worker's Stop was pressed in Studio's page by a
    script and its question answered; the worker's row then drew the job stopped, and `halo_job` read after it said
    `stopped`, stopped by "Studio (its Stop)".
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/KNOWN-LIMITS.md:498-505`**
  - Was: "It was run for real on one card and one host, on 3.6.0.30, on 3.6.0.40 and on an installed 3.6.0.43. ... The
    sweep on an installed 3.6.0.43 (with `--again`, typed by a script, on the model swept on 3.6.0.40; no Use in Halo
    and no hand-out followed it) measured two windows and picked the smaller, 98,304, where the sweep on 3.6.0.40 had
    picked 81,920 (at 98,304 it found 307 MiB of the card free, and 234 MiB on 3.6.0.40), and it left the model loaded
    at the window it was loaded at before."
  - Now: "It was run for real on one card and one host, on 3.6.0.30, on 3.6.0.40, on an installed 3.6.0.43 and on an
    installed 3.6.0.44 (at its tag, and again before 3.6.0.45's tag). ... The sweep on an installed 3.6.0.43 (...)
    measured two windows and picked the smaller, 98,304, where the sweep on 3.6.0.40 had picked 81,920 (at 98,304 it
    found 307 MiB of the card free, and 234 MiB on 3.6.0.40), and it left the model loaded at the window it was loaded
    at before. The two sweeps on an installed 3.6.0.44 (each with `--again`, typed by a script, on the same model) each
    measured 98,304 and 81,920 and picked 81,920, as the sweep on 3.6.0.40 had (at 98,304 each found 207 MiB of the
    card free, under 300), and each left the model loaded at the window it was loaded at before; after each, Use in
    Halo, pressed in the page, made that pick the model's window, and a hand-out's first request asked 81,920."
  - The evidence: `rc3644/sitting_2026-12-26/S` (at 3.6.0.44's tag) and `pre3645/sitting_2026-12-26/S` (before
    3.6.0.45's tag), each `halo local bench --host local --sweep <one Qwen 4 model> --again --yes` typed by a script on
    an installed 3.6.0.44, exit 0: "98,304: on the card, 207 MiB free", "81,920: on the card, 491 MiB free", "the pick:
    81,920: the next step left 207 MiB free on the card (under 300)", and "left local as it found it: ... back at
    98,304, as it was"; in the H part after each, Use in Halo, pressed in Studio's page by the script, changed the
    model's window from 98,304 to 81,920, and the hand-out worker's first request sent a window of 81,920.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/KNOWN-LIMITS.md:509`**
  - Was: the page had no line for this.
  - Now: added after this line, nothing removed: "**`claude plugin list` can name an older Halo version for the
    plugin.** The version in the plugin folder's manifest is the one of the Halo that wrote the folder (`halo guest
    install`), and an update does not write it again (read in the code). It said `Version: 3.6.0.35` in each of the six
    hand-out sittings on record from 2026-12-23 on: on an installed 3.6.0.40 (twice), 3.6.0.42 and 3.6.0.43, and on an
    installed 3.6.0.44 in the gate on its tag (`rc3644/sitting_2026-12-26/H`) and before 3.6.0.45's tag
    (`pre3645/sitting_2026-12-26/H`); the hand-outs through the plugin ran in each. It is not fixed in this release."
  - The evidence: Code: halo_harness/guest/install.py files() writes the plugin manifest with the running Halo's
    __version__, and only `halo guest install` (cmd_install) writes the folder; no update path calls it. Real runs: in
    each of the six hand-out sittings from 2026-12-23 on (`sitting_2026-12-23/H` and `sitting_2026-12-23/H_attempt2` on
    an installed 3.6.0.40, `sitting_2026-12-25/H` on an installed 3.6.0.42, `rc3643/sitting_2026-12-25/H`,
    `rc3644/sitting_2026-12-26/H` and `pre3645/sitting_2026-12-26/H`) `claude plugin list` printed the plugin with
    "Version: 3.6.0.35", and the hand-out made through it ended done. On 2026-12-01, on an installed 3.6.0.35, the list
    named that same version (`sitting_2026-12-01/X`).
  - Corrected 2026-12-27, in 3.6.0.45.
- **`docs/KNOWN-LIMITS.md:541-544`**
  - Was: "On an installed 3.6.0.43 `halo local models` said `spill` for one Qwen 4 model at 98,304 and at 81,920, where
    the model's kept sweep then (made on 3.6.0.40) said both windows were wholly on the card (234 and 454 MiB free) and
    Ollama listed it, loaded at 98,304, as `100% GPU`."
  - Now: added after it, nothing removed: "On an installed 3.6.0.44, at its tag and again before 3.6.0.45's tag, it
    said `spill` at the same two windows, where the sweep just made there said both were on the card (207 and 491 MiB
    free) and Ollama listed the model as `100% GPU` at each."
  - The evidence: `rc3644/sitting_2026-12-26` and `pre3645/sitting_2026-12-26`, each on an installed 3.6.0.44, typed by
    a script: `halo local models --host local` said `fit spill` for the swept Qwen 4 model at a window of 98,304
    (before the sweep, and after the window was put back) and of 81,920 (after Use in Halo); the sweep made just before
    (each folder's S) said 98,304 on the card with 207 MiB free and 81,920 with 491 MiB free; `ollama ps` listed the
    model `100% GPU` loaded at 98,304 and, after Use in Halo, at 81,920.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/KNOWN-LIMITS.md:561-563`**
  - Was: "the documented one-line installer from nothing, a short session and a session ended hard, on 3.6.0.33,
    3.6.0.34, 3.6.0.39, 3.6.0.40, 3.6.0.42's tag and 3.6.0.43's tag;"
  - Now: "the documented one-line installer from nothing, a short session and a session ended hard, on 3.6.0.33,
    3.6.0.34, 3.6.0.39, 3.6.0.40, 3.6.0.42's tag, 3.6.0.43's tag and 3.6.0.44's tag;"
  - The evidence: The record of the runs on 3.6.0.44's tag (`rc3644`): on the Linux VM the documented installer from
    nothing, a first answer in a short session, and a session ended hard, each driven by a script.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/KNOWN-LIMITS.md:567-569`**
  - Was: "**The documented one-line installer has been run from nothing on Linux and on Windows**: on Linux on the six
    releases above, on Windows on 3.6.0.40, on 3.6.0.42's tag and twice on 3.6.0.43's tag (each in a scratch home on an
    existing account, with Python and Git already on its PATH); never on macOS, and not on this release."
  - Now: "**The documented one-line installer has been run from nothing on Linux and on Windows**: on Linux on the
    seven releases above, on Windows on 3.6.0.40, on 3.6.0.42's tag and twice on 3.6.0.43's tag, and once more, of
    3.6.0.44 before 3.6.0.45's tag, with the line the pages give since 3.6.0.45 (each in a scratch home on an existing
    account, with Python and Git already on its PATH); on 3.6.0.44's tag the Windows line documented then installed
    nothing (the next item); never on macOS, and not on this release."
  - The evidence: The record of the runs on 3.6.0.44's tag (`rc3644`): on the Linux VM the documented installer from
    nothing, a first answer in a short session, and a session ended hard, each driven by a script. On Windows: as for
    `README.md:139-142`.
  - Corrected 2026-12-27, in 3.6.0.45.
- **`docs/KNOWN-LIMITS.md:569`** (a limit added after this line)
  - Was: the page had no line for this.
  - Now: added after it, nothing removed: "**On Windows, Microsoft Defender can stop the install line the pages gave up
    to 3.6.0.44** (`powershell -ExecutionPolicy ByPass -c "irm .../install-halo.ps1 | iex"`). On 2026-12-26, on
    3.6.0.44's tag, it did on the PC the releases are checked on: Windows' own log names the threat
    `Trojan:Win32/Commando.B!ml` and, as its place, the line's own command line; the line printed PowerShell's
    `Unexpected attribute 'CmdletBinding'`, ended with exit code 1 and installed nothing. That log holds six detections
    of that threat that evening, each naming a command line of that shape: that install, and five lines started
    afterwards on that PC to look at it (three as documented, one with 3.6.0.43's address, one without
    `-ExecutionPolicy ByPass`). The same line had installed 3.6.0.43 there the day before, and the installer's file is
    the same since 3.6.0.41; why Defender stopped the line that day and not the day before is not known. Since 3.6.0.45
    the pages give a line that saves the installer to a file and runs the file ([INSTALL.md](INSTALL.md#windows)).
    Typed on that PC in Windows PowerShell 5.1 before this release's tag, it installed 3.6.0.44 from nothing once (a
    scratch home on an existing account, with Python and Git already on its PATH). It is not run on another PC, with
    another antivirus or in PowerShell 7. When uv is missing, the installer itself fetches uv's installer with a line
    of the earlier shape (`powershell -ExecutionPolicy ByPass -Command "irm https://astral.sh/uv/<version>/install.ps1
    | iex"`): Defender did not stop that line in that install, and it is not looked at further. A page of 3.6.0.44 or
    older, or a copy of one, still gives the earlier line; where that line ends with PowerShell's `Unexpected attribute
    'CmdletBinding'`, type the line [INSTALL.md](INSTALL.md#windows) gives now."
  - The evidence: On 2026-12-26, in the install from nothing made on 3.6.0.44's tag (a scratch home on the PC the
    releases are checked on, typed by a script in Windows PowerShell 5.1), Microsoft Defender stopped the earlier line:
    Windows' own log names the threat `Trojan:Win32/Commando.B!ml` and, as its place, the line's own command line; the
    line printed PowerShell's `Unexpected attribute 'CmdletBinding'.`, ended with exit code 1 and installed nothing.
    That log holds six detections of that threat that evening, each naming a command line of that shape: that install,
    and five lines started afterwards on that PC to look at it (three as documented, one with 3.6.0.43's address, one
    without `-ExecutionPolicy ByPass`). `scripts/install-halo.ps1` is the same file since 3.6.0.41 and is not changed.
    The same line installed 3.6.0.43 on that PC on 2026-12-25 (the record of the runs on 3.6.0.43's tag). The line now
    on the page was typed by a script on that PC before 3.6.0.45's tag (`pre3645`, the folder `sitting_2026-12-26/W`:
    Windows PowerShell 5.1, a scratch home on an existing account, Python and Git already on its PATH): the installer
    fetched uv, asked about the user PATH and was answered no, ended with exit code 0, and `halo --version` then said
    3.6.0.44; Windows' log holds no detection for those minutes. In that install the installer said `uv not found:
    installing it from https://astral.sh/uv` and went on, so its own line for uv (`scripts/install-halo.ps1`, the block
    that installs uv) was not stopped. Nothing was run on another PC, with another antivirus or in PowerShell 7.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/KNOWN-LIMITS.md:605-608`**
  - Was: "On Windows: graceful ends, and the bridge ended hard while a hand-out's worker ran (3.6.0.40; the bridge's
    hard end again on an installed copy of 3.6.0.42's tag and of 3.6.0.43's tag). On Linux: a `halo -p` session ended
    hard (`kill -9`) while a command it ran was still running (3.6.0.33, 3.6.0.34, 3.6.0.39, 3.6.0.40, 3.6.0.42's tag
    and 3.6.0.43's tag)."
  - Now: "On Windows: graceful ends, and the bridge ended hard while a hand-out's worker ran (3.6.0.40; the bridge's
    hard end again on an installed copy of 3.6.0.42's tag, of 3.6.0.43's tag and of 3.6.0.44's tag, and on an installed
    3.6.0.44 before 3.6.0.45's tag). On Linux: a `halo -p` session ended hard (`kill -9`) while a command it ran was
    still running (3.6.0.33, 3.6.0.34, 3.6.0.39, 3.6.0.40, 3.6.0.42's tag, 3.6.0.43's tag and 3.6.0.44's tag)."
  - The evidence: Windows: `rc3644/sitting_2026-12-26/H` (an installed copy of 3.6.0.44's tag) and
    `pre3645/sitting_2026-12-26/H` (an installed 3.6.0.44, before 3.6.0.45's tag): while the hand-out's worker read
    "running", the bridge was ended hard by a script (`Stop-Process -Force`); every recorded process of it was gone at
    the next look, and `halo ps` 0.7 s later listed only Studio and its page, which the bridge had not started. Linux:
    `rc3644/hard_end_linux_13c`, on one Linux VM, on 3.6.0.44 installed from its tag: a `halo -p` session running
    `sleep 300` was ended with `kill -9`; 2 s later none of its processes was alive, `halo ps` listed nothing, and the
    system's list showed nothing counting against the run.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/KNOWN-LIMITS.md:628-632`**
  - Was: "Studio's launch token stays out of error lines in tests with stand-ins, and in one real failed page open on
    each of 3.6.0.33, 3.6.0.34, 3.6.0.39 and 3.6.0.40 (each on Windows: `halo studio --no-open`, then its stop, then a
    page open in Halo's own browser, which was refused), and in one more each, made the same way, on 3.6.0.42's tag and
    on 3.6.0.43's tag: each error line left the rest of the address out, and a search of each run's saved output found
    no token."
  - Now: "Studio's launch token stays out of error lines in tests with stand-ins, and in one real failed page open on
    each of 3.6.0.33, 3.6.0.34, 3.6.0.39 and 3.6.0.40 (each on Windows: `halo studio --no-open`, then its stop, then a
    page open in Halo's own browser, which was refused), and in one more each, made the same way, on 3.6.0.42's tag, on
    3.6.0.43's tag and on 3.6.0.44's tag: each error line left the rest of the address out, and a search of each run's
    saved output found no token."
  - The evidence: `rc3644/token_15`, on 3.6.0.44's tag, on Windows, driven by a script: `halo studio --no-open`, then
    `halo studio --stop`, then a page open of the closed address in Halo's own browser, which failed
    ("net::ERR_CONNECTION_REFUSED"); the error line printed the address with "(the rest of the address is left out of
    this line)", and a search of the run's saved output, the run's Halo home, the scratch folder and the browser
    profile found the token 0 times.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/PLANNER.md:132-135`**
  - Was: "Tested on stand-ins (the tests' scripted planner, through Studio's routes), and seen in five real plans on
    3.6.0.43's tag (on Windows, driven by a script): round 1's first who-question was answered with your own words in
    two (the planner called through Studio's routes) and with a pick in three (in Studio's page), and each answer
    filled "Who it is for"."
  - Now: "Tested on stand-ins (the tests' scripted planner, through Studio's routes), and seen in five real plans on
    3.6.0.43's tag and two on 3.6.0.44's tag (on Windows, driven by a script): round 1's first who-question was
    answered with your own words in three (the planner called through Studio's routes) and with a pick in four (in
    Studio's page), and each answer filled "Who it is for"."
  - The evidence: Real plans on 3.6.0.44's tag (Windows, one cloud model, driven by a script): rc3644/plan_5e_4b (the
    planner called through Studio's routes): round 1's answer line keeps `for_whom` in the user's own words, "It is for
    one person at their own terminal; the standard library only.", and the plan's "Who it is for" holds them;
    rc3644/sitting_2026-12-26/A (Studio's page): round 1's answer is a pick, `for_whom` "Just me, for quick tallying of
    my own CSVs", and the plan's "Who it is for" holds it. Neither is a You decide answer.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/README.md:143`**
  - Was: "read this when another harness should use Halo (Claude Code, or another program that speaks MCP; Claude Code
    through the plugin was run for real on 3.6.0.30 and 3.6.0.40, a script was the client in other real runs, other MCP
    clients are tested on stand-ins only): the one MCP server and its two ways in, what Studio shows of a Claude Code
    session (watch only) and of a client of `halo mcp serve`, how a bounded task is handed to your own local models,
    and a five-minute check you run yourself."
  - Now: "read this when another harness should use Halo (Claude Code, or another program that speaks MCP; Claude Code
    through the plugin was run for real on 3.6.0.30, 3.6.0.40, 3.6.0.42, 3.6.0.43 and 3.6.0.44, a script was the client
    in other real runs, other MCP clients are tested on stand-ins only): the one MCP server and its two ways in, what
    Studio shows of a Claude Code session (watch only) and of a client of `halo mcp serve`, how a bounded task is
    handed to your own local models, and a five-minute check you run yourself."
  - The evidence: The same runs as for docs/GUEST.md:3: real hand-outs from Claude Code through the plugin on installed
    3.6.0.40, 3.6.0.42 and 3.6.0.43, on 3.6.0.44's tag (`rc3644/sitting_2026-12-26/H`) and on an installed 3.6.0.44
    before 3.6.0.45's tag (`pre3645`), each job `done`.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/STUDIO-sections.md:67`**
  - Was: "On the tag itself it is not yet run."
  - Now: "On 3.6.0.44's tag one more such run did the same (`rc3644/sitting_2026-12-26/A`, driven by a script): it
    ended while Agents → 4 · Live showed; back on Session the Feed's last two rows were the run's end line and that
    line, and one of its last twelve rows was the `SPAWN` row of the last check's tester, which the page wrote last of
    all its rows and which stood at its own moment, above the run's end line."
  - The evidence: Real run on 3.6.0.44's tag (an installed 3.6.0.44 on Windows, one cloud model, Run it pressed in
    Studio's page by a script): rc3644/sitting_2026-12-26/A. Agents → 4 · Live was pictured 1.8 s after the receipt was
    seen and Session shown again at 2.5 s; the Feed's last twelve rows as the page held them end with the run's end
    line and the assessment line, and hold a `SPAWN` row of the tester of the last check, the page's last-numbered row
    (95 of 95), placed at its own time 18:41:30 above the end line at 18:41:37.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/STUDIO-workflows.md:125-128`**
  - Was: "Real runs from Studio on 3.6.0.40, driven by a script, drew ✓ and a green edge for a success, the faint □ on
    the Feed and the calm edge on the run's box for a run that ran to its end without one, and the stopped ■ on the
    Feed in one of two runs stopped from Studio; in one more, which failed at its first step, the Feed drew the red ✕
    ([KNOWN-LIMITS.md](KNOWN-LIMITS.md#studio))."
  - Now: "Real runs from Studio on 3.6.0.40, driven by a script, drew ✓ and a green edge for a success, the faint □ on
    the Feed and the calm edge on the run's box for a run that ran to its end without one, and the stopped ■ on the
    Feed in one of two runs stopped from Studio; in one more, which failed at its first step, the Feed drew the red ✕.
    Later real runs from Studio, driven by a script, drew on the Feed the green ✓ of a success on 3.6.0.43's and
    3.6.0.44's tags, the faint □ of a run that ran to its end without one on 3.6.0.42's, 3.6.0.43's and 3.6.0.44's
    tags, both also in real runs of 3.6.0.44's code before its tag, and the stopped ■ in the run stopped from Studio on
    each of those three tags (`rc3642/SS`, `rc3643/SS`, `rc3644/SS`) ([KNOWN-LIMITS.md](KNOWN-LIMITS.md#studio))."
  - The evidence: As for `docs/KNOWN-LIMITS.md:57-61`: the runs from Studio's Run it on 3.6.0.42's, 3.6.0.43's and
    3.6.0.44's tags (`rc3642`, `rc3643`, `rc3644`: SA, SB, SG, SS, SE and SD, on Windows, on one cloud model, driven by
    a script) and `pre3644/SA`, `pre3644/SB`, `pre3644b/SA`; the pictures of the Feed at each run's end show the marks
    named. Only the Feed's marks are named for the later runs; the edges of the run's box are named for 3.6.0.40 as
    before.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/STUDIO-workflows.md:133-134`**
  - Was: "Tested on stand-ins, and seen in two real runs on 3.6.0.40, where a script pressed it in the page."
  - Now: "Tested on stand-ins, and seen in five real runs where a script pressed it in the page: two on 3.6.0.40, and
    one each on 3.6.0.42's, 3.6.0.43's and 3.6.0.44's tags (`rc3642/SS`, `rc3643/SS`, `rc3644/SS`)."
  - The evidence: `rc3642/SS` (3.6.0.42's tag), `rc3643/SS` (3.6.0.43's tag) and `rc3644/SS` (3.6.0.44's tag): Studio's
    Run it on Windows, the run's Stop pressed in the page by a script through Halo's headless browser and its question
    answered there, no route called for it; each receipt reads `stopped by you` (during step 2, 3 and 3), and in
    `rc3644/SS` no provider call followed the answer.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/STUDIO-workflows.md:152-155`**
  - Was: "The run's new words are tested on stand-ins; two real runs of `bug-fix` on 3.6.0.44's code before its tag,
    without consent, both read `task: not known · verified: none (a check could not run)`, with 42 and 39 refused calls
    (`pre3644/A` from a terminal, `pre3644/SB` from Studio). On the tag itself they are not yet run."
  - Now: "The run's new words are tested on stand-ins; two real runs of `bug-fix` on 3.6.0.44's code before its tag,
    without consent, both read `task: not known · verified: none (a check could not run)`, with 42 and 39 refused calls
    (`pre3644/A` from a terminal, `pre3644/SB` from Studio). On 3.6.0.44's tag four real runs of `bug-fix` read the
    same (on Windows, on one cloud model, driven by a script): `rc3644/A` and `rc3644/C` from a terminal without
    consent, with 40 and 33 refused calls, `rc3644/N` from a terminal with consent for its coder alone, with 51 (all
    its tester's), and `rc3644/SB` from Studio's Run it without consent, with 25; so did the first run of `rc3644/SD`,
    of a workflow made from a plan, from Studio's Run it without consent, with 94."
  - The evidence: Real runs on 3.6.0.44's tag (Windows, one cloud model, driven by a script). rc3644/A and rc3644/C
    (terminal, no consent) end `task: not known · verified: none (a check could not run)` with `refused: 40 (40
    blocking, 0 recovered)` and `refused: 33 (33 blocking, 0 recovered)`. rc3644/N (consent for the coder only) ends
    with the same words and `refused: 51 (51 blocking, 0 recovered)`, every refusal its tester's. rc3644/SB (Studio's
    Run it, no consent) ends with the same words and `refused: 25 (25 blocking, 0 recovered)`. The first run of
    rc3644/SD (Studio's Run it, no consent, a workflow made from a plan) ends with the same words and `refused: 94 (94
    blocking, 0 recovered)`. The sentence said these words had not run on that tag.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/STUDIO-workflows.md:177-180`**
  - Was: "In real runs on 3.6.0.43's tag, from a terminal (`halo workflows run`, on Windows, driven by a script), the
    receipt printed the one-model line, the line for agents on 2 models (one run, of a workflow made from a plan) and
    the first two forms of a step's words; no real run has printed the third form yet."
  - Now: "In real runs on 3.6.0.43's tag, from a terminal (`halo workflows run`, on Windows, driven by a script), the
    receipt printed the one-model line, the line for agents on 2 models (one run, of a workflow made from a plan) and
    the first two forms of a step's words. In real runs on 3.6.0.44's tag from a terminal the same way, and in one of
    3.6.0.45's code before its tag (`pre3645/B`), the receipt printed the one-model line and the first two forms again,
    and not the line for agents on 2 models. No real run has printed the third form yet."
  - The evidence: The terminal runs on 3.6.0.44's tag (rc3644/A, B, C, D, E, G, K, N, S, X and the plan's run
    rc3644/plan_5e_4b) each print `every agent of this run ran on <model>: ...`; their step lines hold `coder checked
    its own work`, `tester checked its own work` and `tester ran on the same model as coder, whose work it checked`;
    none prints `ran on 2 models` or `checked its own work and ran on the same model`. pre3645/B, a real run of
    3.6.0.45's code before its tag, prints the one-model line and the same two forms.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/STUDIO-workflows.md:191-194`**
  - Was: "Six real runs of 3.6.0.44's code before its tag kept the line and the receipt's lines in the run's record and
    showed the run's end line and that line as the Feed's last two rows; two of them showed the head's line, and Run
    it's notification was not looked at ([KNOWN-LIMITS.md](KNOWN-LIMITS.md#not-run-for-real-for-this-release)). On the
    tag itself it is not yet run."
  - Now: "Six real runs of 3.6.0.44's code before its tag kept the line and the receipt's lines in the run's record and
    showed the run's end line and that line as the Feed's last two rows; two of them showed the head's line, and Run
    it's notification was not looked at ([KNOWN-LIMITS.md](KNOWN-LIMITS.md#not-run-for-real-for-this-release)). On
    3.6.0.44's tag seven real runs from Studio's Run it, driven by a script, did the same (`rc3644/SA`, `SB`, `SG`,
    `SS` and `SE`, the second run of `rc3644/SD` and the plan's run of `rc3644/sitting_2026-12-26/A`), and the first
    run of `rc3644/SD` kept the line in its record; in the plan's run the head showed the line too, and Run it's
    notification was again not looked at."
  - The evidence: Real runs on 3.6.0.44's tag from Studio's Run it (Windows, one cloud model, driven by a script). The
    records of rc3644/SA, SB, SG, SS, SE and of both runs of rc3644/SD keep `assessment` and `receipt`. The Feed
    pictured at the end of SA to SE, of SD's second run and of the plan's run in rc3644/sitting_2026-12-26/A draws the
    run's end line and, under it, `every agent of this run ran on <model>: ... not independent evidence` as the last
    two rows. In the plan's run the head of the Feed of Agents → 4 · Live, set to the run, draws the line. No record of
    these runs looks at Run it's notification.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/STUDIO-workflows.md:207`**
  - Was: "A command sent to the background only started, so it is not counted as one that ran."
  - Now: "A command an agent sent to the background (`run_in_background`) only started, so it is not counted as one
    that ran. One that Halo moved to the background when it reached its time limit is counted as one that ran, though
    it had not ended: in a real run on 3.6.0.44's tag (`rc3644/D`) step 3's `commands that ran: 10` holds such a
    command of its tester, which its TaskStop stopped later."
  - The evidence: Code: halo_harness/crew/run_truth.py facts_from_log leaves a command out of the ones that ran only
    when its call's input set `run_in_background`; a call whose result carries the tool's time (`ms`) counts as one
    that ran, and a command moved to the background at its time limit has that. Real run on 3.6.0.44's tag: rc3644/D
    (terminal, Windows, driven by a script), whose tester's `find ...` was moved to the background at 120000 ms and
    later stopped by its TaskStop; step 3 reads `commands that ran: 10`, the ten commands of that step that were not
    refused, that one among them.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/STUDIO-workflows.md:221-222`**
  - Was: "The new listing is tested on stand-ins; `pre3644/A` and `pre3644/SB`, named above, read `refused: 42 (42
    blocking, 0 recovered)` and `refused: 39 (39 blocking, 0 recovered)`. On the tag itself it is not yet run."
  - Now: "The new listing is tested on stand-ins; `pre3644/A` and `pre3644/SB`, named above, read `refused: 42 (42
    blocking, 0 recovered)` and `refused: 39 (39 blocking, 0 recovered)`. On 3.6.0.44's tag the four runs of `bug-fix`
    named above read `refused: 40 (40 blocking, 0 recovered)` (`rc3644/A`, two Globs of its tester among them), `33 (33
    blocking, 0 recovered)`, `51 (51 blocking, 0 recovered)` and `25 (25 blocking, 0 recovered)`, the first run of
    `rc3644/SD` `refused: 94 (94 blocking, 0 recovered)`, `rc3644/K`, whose task was not met, `refused: 1 (1 blocking,
    0 recovered)`, and `rc3644/D`, whose task was not met, `refused: 6 (6 blocking, 0 recovered)`: five of them are its
    tester's refused commands in step 1, after which other commands of that agent ran in the same round, so the rule of
    kinds alone would read them as recovered."
  - The evidence: Real runs on 3.6.0.44's tag (Windows, one cloud model, driven by a script). rc3644/A, C and N
    (terminal) and rc3644/SB (Studio) print `refused: 40 (40 blocking, 0 recovered)`, `33 (33 blocking, 0 recovered)`,
    `51 (51 blocking, 0 recovered)` and `25 (25 blocking, 0 recovered)`, and A's receipt lists two refused Globs of its
    tester as blocking. The first run of rc3644/SD (Studio's Run it, task not known) prints `refused: 94 (94 blocking,
    0 recovered)`. rc3644/K (task not met) prints `refused: 1 (1 blocking, 0 recovered)`. rc3644/D (task not met)
    prints `refused: 6 (6 blocking, 0 recovered)`. In its tester's step-1 record five commands were refused by the deny
    rules, and then `pytest` and other commands of the same agent ran in that round.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/STUDIO-workflows.md:224-228`**
  - Was: "One that names nothing running (no id, or an id that is no shell or helper of the session, such as `done` or
    `None`) is not asked about where nobody could answer: it runs, stops nothing, and the agent gets the tool's own
    error (`Either task_id or shell_id is required`, or `Unknown shell_id/task_id 'done'. Known background shells:
    (none)`), so it is not a refused call and blocks nothing."
  - Now: "One that names nothing running (no id, or an id that is no shell or helper of the session, such as `done` or
    `None`) is not asked about in `halo workflows run`, or in a run from Studio's Run it whose settings hold no
    `PermissionRequest` hook for any tool: it runs, stops nothing, and the agent gets the tool's own error (`Either
    task_id or shell_id is required`, or `Unknown shell_id/task_id 'done'. Known background shells: (none)`), so it is
    not a refused call and blocks nothing."
  - The evidence: `halo_harness/agent/policy_gate.py` `_nobody_answers` looks for a `PermissionRequest` hook for any
    tool, not only for the tool called. In a run from Studio with a hook for another tool, the mode's ask stands, and
    `halo_harness/agent/loop.py` refuses the call when the hook gives no answer. These are the words of the page's own
    section on commands without asking.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/STUDIO-workflows.md:230-233`**
  - Was: "So was one that names a background shell of the session until 3.6.0.44: since then it is not asked about
    where one that names nothing running is not, and it runs: a shell still running is stopped (tested on stand-ins; on
    the tag itself not yet run:
    [ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md#a-taskstop-that-names-a-background-shell-36044))."
  - Now: "So was one that names a background shell of the session until 3.6.0.44: since then it is not asked about
    where one that names nothing running is not, and it runs: a shell still running is stopped (tested on stand-ins;
    seen in one real run on 3.6.0.44's tag, `rc3644/D`, from a terminal, with consent, where the tester's TaskStop for
    a shell of its own ran and the tool answered `Stopped background job <id>.`:
    [ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md#a-taskstop-that-names-a-background-shell-36044))."
  - The evidence: As for `docs/KNOWN-LIMITS.md:226-228` (`rc3644/D`, a real run on 3.6.0.44's tag).
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/STUDIO-workflows.md:268-269`**
  - Was: "in Studio runs on 3.6.0.43's tag such reads of an agent without consent were refused."
  - Now: "in Studio runs on 3.6.0.43's tag, and in one on 3.6.0.44's tag (`rc3644/SD`, its first run), such reads of an
    agent without consent were refused."
  - The evidence: As for `docs/ARCHITECTURE-permissions.md:15-16`.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/STUDIO-workflows.md:281`**
  - Was: "each step line counts the commands that ran under it."
  - Now: added after it, nothing removed: "Since 3.6.0.45 the record marks each of them too: the result line of such a
    command in its agent's session log (`subagents/agent-<id>.jsonl` in the session's folder) carries `allowed_by:
    consent`. A command the mode itself allows (a Bash command that only reads, for one) is not counted under consent
    and carries no mark; neither does a result line that Halo writes in place of a missing one, while a counted command
    that did not start can keep its mark ([KNOWN-LIMITS.md](KNOWN-LIMITS.md))."
  - The evidence: `halo_harness/agent/loop.py` (where a call that a run's consent let run is counted, the same call is
    marked) and `halo_harness/agent/log.py`, `append_tool_result` (the key `allowed_by` on the call's result line);
    `tests/test_crew_flow_run.py`, `test_each_command_that_ran_under_consent_is_marked_on_its_own_result_line`. The
    place of an agent's session log: `docs/ARCHITECTURE-runtime.md`
    (`<parent_session_dir>/subagents/agent-<id>.jsonl`), and so in the record of the real run named next. One real run
    of 3.6.0.45's code before its tag (`pre3645/B`: the shipped `bug-fix` workflow from a terminal, on Windows, on one
    cloud model, driven by a script, with consent for both agents): ten commands carried the mark, the ten its three
    step lines counted (3, 3 and 4), and five commands that only read carried none. A command the mode allows is not
    lifted by consent, so it is neither counted nor marked: `halo_harness/crew/run_consent.py`, `lift`. The line
    written in place of a missing result: `halo_harness/agent/invariants.py`, `synthesize_missing_results` (it passes
    the call's id, the reason as the text and the error flag, and nothing else), called where a turn ends on an
    interrupt or an error, where a session's log is opened again and where a session switches to another log
    (`halo_harness/agent/loop.py`, `halo_harness/agent/session_switch.py`); and `_synthesize_unrun_tool_results`
    (`halo_harness/agent/loop.py`), which makes a new line, with no mark, for a call its turn never reached. The mark
    is set on the call where it is counted, and `_finalize_tool_result` (`halo_harness/agent/loop.py`) passes it on
    wherever the loop writes that call's own line: also for a Bash command that was queued to run with the reads beside
    it and then not run (`_abandon_queued`, and the branch for a new message, in the same file). The count is not taken
    back (`halo_harness/crew/run_consent.py`, `count`). No test looks at either kind of line for the mark.
  - Corrected 2026-12-27, in 3.6.0.45.
- **`docs/STUDIO-workflows.md:303-305`**
  - Was: "All five were seen again on 3.6.0.42's tag (on two cloud models) and on 3.6.0.43's tag (on one), where under
    the deny rule on `python` a consented command then ran the same tests by the program's full path (the limit
    above)."
  - Now: "All five were seen again on 3.6.0.42's tag (on two cloud models), on 3.6.0.43's tag (on one), where under the
    deny rule on `python` a consented command then ran the same tests by the program's full path (the limit above), and
    on 3.6.0.44's tag (on one; `rc3644/E`, `D`, `K`, `N` and `C`, from a terminal, driven by a script), where the deny
    rules refused six commands that named `python`, `python3` or `py`, no command named the program by its full path,
    and the tests ran as `pytest`."
  - The evidence: Real runs on 3.6.0.44's tag (Windows, one cloud model, terminal, driven by a script): rc3644/E, home
    at default with consent, the coder's two Edits refused (`mode 'default' would ask`), listed blocking, the file
    changed by a consented command; rc3644/D, deny rules on python, python3 and py, six commands refused `denied by
    rule` (five Bash, one PowerShell), none naming the program by a path, the tests run as `pytest`; rc3644/K, an ask
    rule for changes, `echo checked >> protected/ledger.txt` refused naming the mode's ask, the file unchanged;
    rc3644/N, consent for the coder only, every command of the tester refused while the coder's ran; rc3644/C, after
    rc3644/B with consent, no consent: every command that does more than read refused (33).
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/STUDIO-workflows.md:311-313`**
  - Was: "Every other item is tested on stand-ins only today (the tests' scripted model in a scratch home): a call an
    ask rule of yours names, a path a Read or Edit rule denies, your own PreToolUse hook, a pack's policy, plan mode,
    `--restricted`, a tool the agent does not have, a helper and main."
  - Now: added after it, nothing removed: "The mark on each command that ran under consent (3.6.0.45) is tested on
    stand-ins and was seen in one real run of 3.6.0.45's code before its tag (`pre3645/B`): a run from a terminal with
    consent for both agents, on Windows, on one cloud model, in which ten commands carried the mark, the ten its three
    step lines counted, and five commands that only read carried none."
  - The evidence: `halo_harness/agent/loop.py` (where a call that a run's consent let run is counted, the same call is
    marked) and `halo_harness/agent/log.py`, `append_tool_result` (the key `allowed_by` on the call's result line);
    `tests/test_crew_flow_run.py`, `test_each_command_that_ran_under_consent_is_marked_on_its_own_result_line`. One
    real run of 3.6.0.45's code before its tag (`pre3645/B`: the shipped `bug-fix` workflow from a terminal, on
    Windows, on one cloud model, driven by a script, with consent for both agents): ten commands carried the mark, the
    ten its three step lines counted (3, 3 and 4), and five commands that only read carried none.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/STUDIO-workflows.md:322-323`**
  - Was: "The consent is not kept as a setting anywhere and gives nothing to a later run; the record of the run says
    who had it (its receipt names them, its step lines count the commands that ran under it)."
  - Now: "The consent is not kept as a setting anywhere and gives nothing to a later run; the record of the run says
    who had it (its receipt names them, its step lines count the commands that ran under it, and since 3.6.0.45 the
    result line of each such command in its agent's session log carries the mark)."
  - The evidence: `halo_harness/agent/loop.py` (where a call that a run's consent let run is counted, the same call is
    marked) and `halo_harness/agent/log.py`, `append_tool_result` (the key `allowed_by` on the call's result line);
    `tests/test_crew_flow_run.py`, `test_each_command_that_ran_under_consent_is_marked_on_its_own_result_line`.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/TROUBLESHOOTING.md:307-312`**
  - Was: "One exception since 3.6.0.43: the mode table's ask of a TaskStop that names nothing running is answered as an
    allow, and the call goes on as any allowed call (a pack's policy and your own hooks still apply): run, it stops
    nothing, the model gets the tool's own error, and nothing is listed
    ([ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md#a-taskstop-that-names-nothing-running-36043))."
  - Now: "Two exceptions: the mode table's ask of a TaskStop that names nothing running (since 3.6.0.43) or a
    background shell of the session (since 3.6.0.44) is answered as an allow, and the call goes on as any allowed call
    (a pack's policy and your own hooks still apply). One that names nothing stops nothing, and the model gets the
    tool's own error; one that names a shell stops it, or the tool answers that it had already ended; neither is listed
    ([ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md#a-taskstop-that-names-nothing-running-36043), [a
    background shell](ARCHITECTURE-permissions.md#a-taskstop-that-names-a-background-shell-36044))."
  - The evidence: As for `docs/COMMANDS-main-misc.md:191-194`. The tool's answers: `halo_harness/agent/jobs.py` `kill`
    answers `Stopped background job <id>.` for a running job and `Background job <id> already ...` for an ended one; an
    allowed call is not put in `permission_denials`.
  - Corrected 2026-12-26, in 3.6.0.45.

### The released notes

Each line below is unchanged in [CHANGELOG.md](../CHANGELOG.md), and in the packaged copy while its version is among
the 12 newest; the correction is added under its paragraph.

- **`CHANGELOG.md:29-32`** (3.6.0.44)
  - Was, and stays: "The pages are corrected or added to in 71 places (nineteen of them for what this version changes),
    twelve places of released notes have a dated correction line under them, and one entry of the corrections list has
    one, where a reading of 3.6.0.43's tag found them saying more or less than the record or the code, each with an
    entry in docs/CORRECTIONS.md (Docs, below)."
  - Added: "Correction (2026-12-26, in 3.6.0.45): not all of those places were found by that reading. Of the 71 page
    places, nineteen are there for what this version changes, as its Docs entry below says (sixteen with what stood
    before as a real run on 3.6.0.43's tag showed it, and three added on the limits page), not because a reading of
    3.6.0.43's tag found them saying more or less than the record or the code."
  - The evidence: CHANGELOG.md, 3.6.0.44's Docs entry (its first bullet): "Nineteen are there for what this version
    changes: sixteen with what stood before as a real run on 3.6.0.43's tag showed it ..., and three added on the
    limits page ... The others are places where a reading of 3.6.0.43's tag found the pages saying more or less than
    the record or the code."
  - Corrected 2026-12-26, in 3.6.0.45.

### This list itself

Four entries that 3.6.0.44 wrote in this list were themselves short of the record or misplaced: the evidence of one
named three real runs where the record holds five, one quoted one of the two sentences that 3.6.0.44 changed in its
paragraph, one gave its place a line short, and one carries the day it was first written where parts of it were written
a day later. Each entry's words stay as they were; a dated line is added under it.

- **`docs/CORRECTIONS.md:716-719`** (the 3.6.0.44 entry for `docs/KNOWN-LIMITS.md:213-215`, its evidence)
  - Was: "The real runs: on 3.6.0.43's tag, in two runs of the gate's Part 4 and in one plan run from a terminal, round
    1's first question asked who the tool is for, and the answer line carried `for_whom`: a pick twice, the user's own
    words once."
  - Now: those words stay, as the page read then; added under the entry: "Corrected again 2026-12-26, in 3.6.0.45: the
    evidence named three real runs where the record holds five plans on 3.6.0.43's tag whose round 1 asked first who
    the tool is for and whose answer line carried `for_whom`: three with a pick, in the gate's Part 4 and its two later
    attempts in Studio's page (`rc3643/sitting_2026-12-25/A`, `A_attempt2`, `A_attempt3`), and two in the user's own
    words, from the planner called through Studio's routes (`rc3643/plan_5e_4b`, `plan_5e_4b_attempt2`), as the entry
    for `docs/PLANNER.md:132-133` says. The evidence above stays as it was written."
  - The evidence: The record of 3.6.0.43's tag holds five records of the planner's talk whose answer line holds
    `for_whom`: three picks (`rc3643/sitting_2026-12-25/A`, `A_attempt2`, `A_attempt3`) and two in the user's own words
    (`rc3643/plan_5e_4b`, `plan_5e_4b_attempt2`). The released notes (CHANGELOG.md, 3.6.0.43's Correction lines) and
    the entry for `docs/PLANNER.md:132-133` already say five.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/CORRECTIONS.md:870`** (the 3.6.0.44 entry for `docs/KNOWN-LIMITS.md:362-364`, its date)
  - Was: the entry's date line read "Corrected 2026-12-25, in 3.6.0.44."
  - Now: those words stay, as the page read then; added under the entry: "Corrected again 2026-12-26, in 3.6.0.45: the
    date above is the day the entry was first written, under the place `docs/KNOWN-LIMITS.md:361-364`. On 2026-12-26,
    before 3.6.0.44's tag, its place was renamed `docs/KNOWN-LIMITS.md:362-364` and its part on the sweep made on an
    installed 3.6.0.43 was written; by the rule of this section's head those parts are dated 2026-12-26."
  - The evidence: The commits of `docs/CORRECTIONS.md` before 3.6.0.44's tag: the entry was first written on 2026-12-25
    under `docs/KNOWN-LIMITS.md:361-364`, renamed `:362-364` on 2026-12-26 shortly after midnight, and its sweep part
    added on 2026-12-26; the section's head says its dates are the day each correction was written.
  - Corrected 2026-12-27, in 3.6.0.45.
- **`docs/CORRECTIONS.md:968-977`** (the 3.6.0.44 entry for `docs/PLANNER.md:132-133`)
  - Was: the entry gave, as what 3.6.0.44 changed in that paragraph, one sentence and its rewording ("Tested on
    stand-ins (the tests' scripted planner, through Studio's routes), not yet in a real run."), and named the plan's
    readers only in its evidence.
  - Now: those words stay, as the page read then; added under the entry: "Corrected again 2026-12-26, in 3.6.0.45: the
    entry quotes only one of the two sentences of this paragraph that 3.6.0.44 changed. The other (lines 131-132) was:
    "The answer's own line in the record of the talk keeps those words (`for_whom`); a later reply of the planner may
    reword them, and the plan's readers never change them." It is now: "The answer's own line in the record of the talk
    keeps those words (`for_whom`); a later reply of the planner may reword them, and the plan's readers (two calls on
    the plan's own model) never change them.""
  - The evidence: `docs/PLANNER.md:131-132` as of tag `v3.6.0.43` and at tag `v3.6.0.44` (the two quotes, word for
    word). The readers: `halo_harness/crew/plan_review.py`, two calls one after the other on the plan's own model;
    their answers are assessments on one model, not independent evidence.
  - Corrected 2026-12-26, in 3.6.0.45.
- **`docs/CORRECTIONS.md:998`** (the place of the 3.6.0.44 entry on the Feed's lines)
  - Was: the entry's place read `docs/STUDIO-sections.md:54`.
  - Now: those words stay, as the page read then; added under the entry: "Corrected again 2026-12-26, in 3.6.0.45: the
    place is `docs/STUDIO-sections.md:53-54` as of tag `v3.6.0.43`: the quoted words "land in one column in the order
    they happen" begin on line 53 and end on line 54."
  - The evidence: `docs/STUDIO-sections.md` at tag `v3.6.0.43`: line 53 ends "what it asks you land in one" and line 54
    begins "column in the order they happen."
  - Corrected 2026-12-26, in 3.6.0.45.

## Corrected in 3.6.0.44 (2026-12-25)

Every place is the file and line as of tag `v3.6.0.43`. The section has 71 entries for the pages, twelve for released
notes and one for this list.

Among the pages: the places that say what 3.6.0.44's own six changes change, each with what stood before as real runs
on 3.6.0.43's tag showed it: a run's end words carried counts, so two runs that ended alike read differently; the
record and the page of a run from Studio left out the line that names each check's answer an assessment; the Feed's
last rows after such a run were not its end words; two refused calls were listed as recovered in a run whose task was
not known; a deny rule on a program's name did not fire on that program named by its full path; and a TaskStop that
named a background shell of its session was refused where nobody could be asked. The limits page left out one limit
that 3.6.0.43's own notes name, and items of the not-run lists of 3.6.0.33, 3.6.0.36 and 3.6.0.37; many of its lines
named real runs up to 3.6.0.40 only, where runs on 3.6.0.42's tag and on 3.6.0.43's tag are on record, and one said the
documented installer had run "once on Windows", which was not so at the tag. Several places said 3.6.0.43's three
changes were tested on stand-ins only, where real runs on its tag show them. Several said that a call a step's agent
would be asked about is refused in a run, where in a run from Studio a `PermissionRequest` hook of yours is asked first
(read in the code, not run), and none said that a Bash command that only reads is asked about when it carries a
redirect. Others: `halo ps` lists a hand-out's worker under the kind `guest-worker`, not as "hand-out worker"; a
worker's environment was said to carry "no secret at all", where the filter looks at names; `--sanitize` was said to
scrub a key from an export, where the redactor is best-effort; the free OpenRouter models a pick leaves out were named
as two kinds, where any OpenRouter row priced zero is one; the HANDBOOK's sentence on auto mode named your rules only;
the fit meter's level was given as a fact, where it is arithmetic that reads no sweep; and no page said what a sweep
without `--again` prints for a model that has one.

The record is named by its folders: `rc3642` (made to validate 3.6.0.42, on its tag), `pre3642` and `pre3642nd` (real
runs of 3.6.0.42's code before its tag), `sitting_2026-12-25` (the gate's sitting on 3.6.0.42's tag; its folder `A` is
Part 4, `H` the hand-out and `W` the Windows install), `rc3643`, the runs made to validate 3.6.0.43 on its tag, which
the entries call real runs on 3.6.0.43's tag (its Part 4 was made three times), and `pre3644`, `pre3644b` and
`pre3644c` (real runs of 3.6.0.44's code before its tag; `sitting_2026-12-26/A` in each is a rehearsal of the sitting's
Part 4). Seven entries are dated 2026-12-26: on the limits page this version's item in the list of what is not run for
real, one limit of the Feed's assessment line and one of a line the Feed writes with no moment of its own, and the four
entries for a TaskStop that names a background shell. The sentences that name the runs of `pre3644`, `pre3644b` and
`pre3644c` were written that day too, and so were the corrections that two readings of this version's pages, a review
of its sixth change and two checks of the corrections made after them, all made before its tag, asked for. One more
correction of that day was asked for by none of them: the limits page said that no sweep ran on an installed 3.6.0.43,
where one was made on 2026-12-25 (the entry for `docs/KNOWN-LIMITS.md:362-364`, and the evidence of the entry for
`docs/KNOWN-LIMITS.md:53`). A check of that correction, made the same day before the tag, asked for one more: the page
quoted the swept model's kept sweep as it stood before that sweep (the entry for `docs/KNOWN-LIMITS.md:399`). The other
dates in this section are the day its corrections were written; the release's own date is in the heading of its notes
in [CHANGELOG.md](../CHANGELOG.md).

### The pages

- **`docs/ARCHITECTURE-permissions.md:13-16`**
  - Was: "For a shell command (Bash, PowerShell) Halo reads the command's own text: for Bash, whether it only reads
    (every mode allows such a command), and for both, the paths it can see there (a redirect, the operands of a reader
    or a writer such as `cat`, `cp`, `mv`, `tee`, `rm`, `Get-Content`, `Set-Content`), which it holds against your Read
    and Edit path rules (`permissions.py`, `permissions_bash_io.py`, `permissions_ps.py`)."
  - Now: "For a shell command (Bash, PowerShell) Halo reads the command's own text: for Bash, whether it only reads
    (every mode allows such a command; one with a redirect, `2>/dev/null` included, a `$(...)`, a backquote or a path
    before the program's name never counts as one, and in Studio runs on 3.6.0.43's tag such reads of an agent without
    consent were refused), and for both, the paths it can see there (a redirect, the operands of a reader or a writer
    such as `cat`, `cp`, `mv`, `tee`, `rm`, `Get-Content`, `Set-Content`), which it holds against your Read and Edit
    path rules (`permissions.py`, `permissions_bash_io.py`, `permissions_ps.py`)."
  - The evidence: `halo_harness/permissions.py`, `is_read_only_bash_segment`: false for a segment holding `>`, `<`,
    `$(` or a backquote, and for a program named with a path. Real runs on 3.6.0.43's tag: in Studio runs of the
    `bug-fix` workflow a tester's reads ending `2>/dev/null` were refused as the mode's ask, while the coder's same
    reads without the redirect ran.
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/ARCHITECTURE-permissions.md:26`**
  - Was: "What it does not decide" named the paths Halo cannot see in a command, and said nothing of a program a rule
    names.
  - Now: added after this line, nothing removed: "A deny or ask rule on a program's name (`Bash(python:*)`) is held
    against the name as the command's own text gives it: a program that a variable holds, that runs under another name,
    or that a script or a tool the command starts runs in turn is not seen, so no such rule holds for it; what the rule
    does see, and since which release, is on [KNOWN-LIMITS.md](KNOWN-LIMITS.md#workflows-and-their-runs)."
  - The evidence: as for `docs/KNOWN-LIMITS.md:127`.
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/ARCHITECTURE-permissions.md:223-224`**
  - Was: "Everything else is decided as before: a TaskStop that names a shell or helper of the session, running or
    ended, is asked about, so where nobody can answer it is refused."
  - Now: "On 3.6.0.43 everything else was decided as before: a TaskStop that named a shell or helper of the session,
    running or ended, was asked about, so where nobody could answer it was refused. Since 3.6.0.44 one that names a
    background shell of the session is allowed there too (the next section); one that names a helper is still asked
    about."
  - The evidence: Three such calls are on record, each a TaskStop of a coder that named a shell a time limit had moved
    one of its commands to, each refused because nobody could be asked and listed as blocking: two in a real run on
    3.6.0.43's tag (`rc3643/plan_5e_4b`: `halo workflows run`, on Windows, with consent for the coder and the tester;
    answered "Permission denied: mode 'acceptEdits' would ask for this TaskStop call (other) -- no interactive prompt
    in print mode"), and one in a real run of 3.6.0.44's code made before this change (`pre3644c/sitting_2026-12-26/A`:
    a press of Run it in Studio's page, with the same consent; the call's input was read from the coder's own record
    after the run), after which the coder listed the machine's `python.exe` processes with a PowerShell command and
    ended two by their ids with another. 3.6.0.44: `halo_harness/agent/policy_gate.py` (`_stops_a_shell`);
    `tests/test_policy_gate.py` holds the decision and a session's loop that stops a real shell,
    `tests/test_crew_flow_run.py` a run whose command is moved to the background at its time limit and stopped by its
    TaskStop. No real run of the new rule is on record.
  - Corrected 2026-12-26, in 3.6.0.44.
- **`docs/ARCHITECTURE-permissions.md:224-225`**
  - Was: "Tested on stand-ins (`tests/test_policy_gate.py`, `tests/test_crew_flow_run.py`); no real run of it is
    recorded."
  - Now: "Tested on stand-ins (`tests/test_policy_gate.py`, `tests/test_crew_flow_run.py`), and seen in two real runs
    on 3.6.0.43's tag (on Windows, driven by a script, with consent): from a terminal (`halo workflows run`) five
    TaskStop calls of its coder and tester that named nothing running (`None`, `done`, `T1`) ran, each answered with
    the tool's own error, and the receipt lists no refusal of them; from a press of Run it in Studio's page the Feed's
    last rows show two of its coder (`complete`, `final`) answered the same way, and the receipt lists no refusal."
  - The evidence: As for `docs/STUDIO-workflows.md:191-192`. Written 2026-12-26: the gate's first Part 4 on 3.6.0.43's
    tag (a press of Run it in Studio's page, with consent for the coder and the tester) is on record too: the Feed's
    last rows, kept as text, show two TaskStop calls of its coder that named nothing running (`complete`, `final`),
    each answered "Unknown shell_id/task_id ...", and its receipt lists no refused call.
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/ARCHITECTURE-permissions.md:225`**
  - Was: the section "A TaskStop that names nothing running (3.6.0.43)" ended at this line, and no section said what is
    decided for a TaskStop that names a background shell.
  - Now: added after it, under the heading "A TaskStop that names a background shell (3.6.0.44)": "A background shell
    is a job of the session's job registry (`agent/jobs.py`): a command that a Bash call started with
    `run_in_background`, or one that Halo moved to the background when it reached its time limit or when you sent a
    message while it ran. The tool's result then tells the model to use `TaskStop to stop it`. A helper shares its
    session's registry, and so do the step agents of a workflow run. Where the mode's ask for a TaskStop has nobody to
    answer it, `agent/policy_gate.py` (`_stops_a_shell`, right after `_stops_nothing`) allows one that names such a
    job, and the tool stops the shell (`Stopped background job <id>.`; one that has ended it answers `Background job
    <id> already ...` and stops nothing). All three must hold: the decision is the mode table's own ask (a deny, ask or
    allow rule of yours for TaskStop decides it as before); nobody could answer it, as in the section above; and the id
    (`task_id`, else `shell_id`) names a job of that registry, running or ended. That job may be one another agent of
    the session started: a helper or a step agent that nobody can answer for stops a shell of the session's own agent,
    or of another step's agent, as it stops one of its own (read in the code; the tests stop a shell of the calling
    agent's own session, none that another agent started). A helper's task id is decided as before: asked about, so
    refused where nobody can answer. The allow's source is the mode, not consent, and a pack's deny or ask and your
    PreToolUse hook still stand over it. Why: the command that the shell runs was itself let run, by a rule of yours,
    your own answer, the mode or the run's consent, and stopping it ends only what that command started. Before, such a
    call was refused where nobody could answer and listed as blocking: twice in a real run on 3.6.0.43's tag
    (`rc3643/plan_5e_4b`, from a terminal, with consent), and once in a real run of 3.6.0.44's code made before this
    change (`pre3644c/sitting_2026-12-26/A`, from Studio's Run it, with consent), where the agent then ended two
    processes by their ids with a PowerShell command. Tested on stand-ins (`tests/test_policy_gate.py`: the decision,
    and a session's loop that stops a real shell; `tests/test_crew_flow_run.py`: a run whose command is moved to the
    background at its time limit and stopped by its TaskStop). On the tag itself it is not yet run."
  - The evidence: as for `docs/ARCHITECTURE-permissions.md:223-224`. Read in the code: `halo_harness/agent/jobs.py` (a
    job is started by `start_background` or taken over by `adopt_from_timeout`; `kill` answers `Stopped background job
    <id>.`, and `Background job <id> already <status>.` for one that has ended), `halo_harness/tools/bash.py` (the
    notes that end `TaskStop to stop it`) and `halo_harness/agent/subagent.py` (a helper is given its parent's
    registry). Written again 2026-12-26, after a review of this change before the tag: the section now says in so many
    words that the id may name a shell another agent of the session started, and its reason names your own answer among
    what let the shell's command run. What the tests stop was written in that pass too and corrected the same day,
    after a check of it: `tests/test_policy_gate.py` starts its shell from the test's own code, in the session's
    registry, and in `tests/test_crew_flow_run.py` the coder stops the shell of its own command.
  - Corrected 2026-12-26, in 3.6.0.44.
- **`docs/ARCHITECTURE-runtime.md:151-154`**
  - Was: "A TaskStop that names nothing running is not refused there: where nobody could answer its mode's ask, it is
    allowed and goes on as any allowed call (run, it stops nothing, and nothing is recorded;
    ARCHITECTURE-permissions.md)."
  - Now: "A TaskStop that names nothing running is not refused there: where nobody could answer its mode's ask, it is
    allowed and goes on as any allowed call (run, it stops nothing, and no refusal is recorded in `permission_denials`:
    the call and the tool's error are kept in the agent's own record, as any call's are; ARCHITECTURE-permissions.md)."
  - The evidence: `halo_harness/agent/policy_gate.py` `_stops_nothing` returns an allow (source `mode`), so nothing
    goes to `permission_denials`; the call and the tool's error stay in the agent's log, where
    `halo_harness/crew/run_truth.py` reads them (a TaskStop answered with an error is marked so and recovers nothing).
    A real run on 3.6.0.43's tag shows it: the coder's and tester's records hold the five TaskStop calls and their
    errors, and the receipt lists no refusal.
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/COMMANDS-local.md:241`**
  - Was: the line said "`--again` sweeps a model again that already has a sweep", and nothing of what a sweep without
    it prints for such a model.
  - Now: added at the line's end, nothing removed: "Without `--again`, a model that already has a finished sweep for
    this digest and server is not loaded: the cost line is printed first all the same (and the question, without
    `--yes`), then `swept already ...`, the kept sweep's windows and its pick, and the command exits 0 (seen in a real
    run on an installed 3.6.0.43). A kept sweep that already holds as many windows as the cap (six, or the `--loads N`
    given) says `the N loads of this sweep were used: ...` in place of `swept already ...`, finished or not, and loads
    nothing either (read in the code, not run)."
  - The evidence: on an installed 3.6.0.43 at its tag, `halo local bench --host local --sweep <model> --yes` printed
    its cost line ("~11 min on local, at most 6 loads ..."), then "swept already for this digest and server: ...
    (--again sweeps it again)", the kept sweep's two windows and its pick, and exited 0; nothing was loaded. Read in
    the code: `halo_harness/local_bench_cli.py` (`_sweep` prints the cost line and asks before it starts the sweep) and
    `halo_harness/providers/local_sweep_run.py` (a finished sweep without `--again` is handed back as it is; before
    that case it looks at the cap: a kept sweep with as many windows as the cap is handed back with "the N loads of
    this sweep were used: ...", which no real run has printed).
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/COMMANDS-workflows.md:31-32`**
  - Was: "its last line says them again with its exit code (`ran to its end · task: not known · verified: none (its
    check could not run: 4 commands refused) · not a success · exit 2`)."
  - Now: "its last line says them again with its exit code (`ran to its end · task: not known · verified: none (a check
    could not run) · not a success · exit 2`; since 3.6.0.44 these words hold no count: how many commands were refused
    is on the receipt's second line and on each step's own line)."
  - The evidence: as for `docs/STUDIO-workflows.md:115-116`.
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/CONFIG.md:702-704`**
  - Was: "A tool's own output can still carry one into a transcript (a Bash `env` dump, a Read of a settings file):
    `halo export --sanitize`/`/export --sanitize` scrub that from what they export."
  - Now: "A tool's own output can still carry one into a transcript (a Bash `env` dump, a Read of a settings file):
    `halo export --sanitize`/`/export --sanitize` replace the key shapes the redactor knows in what they export, a
    best-effort step: a key of another shape, under a name that does not look like a key, can pass
    ([PRIVACY.md](PRIVACY.md))."
  - The evidence: `halo_harness/export_cli.py` (`--sanitize` runs `privacy_redact.redact` on each node);
    `halo_harness/redact.py` calls its patterns best-effort; `docs/PRIVACY.md` (What Halo never writes to the repo)
    names the shapes and says a key of another shape under a name that does not look like a key can pass. No search for
    a key was made in a real run.
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/GUEST.md:310-312`**
  - Was: "Its environment carries no secret at all: no name with TOKEN, KEY, SECRET, CREDENTIAL or PASSWORD in it, no
    `AWS_*`, no `GOOGLE_APPLICATION_CREDENTIALS`, no proxy setting, no `HALO_MODEL` / `HALO_MODEL_SMALL`."
  - Now: "Its environment carries no variable named as a secret: no name with TOKEN, KEY, SECRET, CREDENTIAL or
    PASSWORD in it, no `AWS_*`, no `GOOGLE_APPLICATION_CREDENTIALS`, no proxy setting, no `HALO_MODEL` /
    `HALO_MODEL_SMALL`, and no name an `ollama.hosts` entry keeps its key under (`api_key_env`): a filter on names, so
    a secret under another name is not looked for."
  - The evidence: `halo_harness/guest/hand_out.py`, `worker_env`: `child_env_without_login` drops the names with TOKEN,
    KEY, SECRET, CREDENTIAL or PASSWORD, `AWS_*` and Google's application login; then the proxy names, `HALO_MODEL`,
    `HALO_MODEL_SMALL` and `host_key_names()` (`halo_harness/providers/config.py`: every `api_key_env` of an
    `ollama.hosts` entry) are dropped. It looks at names only.
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/GUEST.md:371-373`**
  - Was: "`halo ps` names a running worker ("hand-out worker"); Studio draws it under the session's main and not as a
    session of its own while that session lives (a worker whose session is gone shows as a session, so it can be
    stopped)."
  - Now: "`halo ps` lists a running worker with the kind `guest-worker`, and a `halo (print)` session of the worker's
    beside it. Studio draws the worker under the session's main, and its sessions list leaves it out, but while that
    session lives the Feed's chip of other sessions counts the worker's own print session as one running in a terminal
    (a real run on 3.6.0.43's tag). A worker whose session is gone shows as a session, so it can be stopped."
  - The evidence: The real run of a hand-out on 3.6.0.43's tag (on Windows, Claude Code driven by a script): `halo ps`
    printed the worker under the kind `guest-worker` and a `session ... halo (print)` row in the same folder; Studio's
    Feed chip read '1 other session running' and listed the worker 'in a terminal', while Studio's sessions list held
    only the Claude Code session and the worker's row was drawn under its main. `halo_harness/children.py` holds the
    label 'hand-out worker', which the table does not print.
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/HANDBOOK.md:81-84`**
  - Was: "(writes an ask rule to `.claude/settings.local.json`: Halo asks for it every time, also in auto and
    acceptEdits; bypassPermissions skips it; a run with no one to ask, `-p` or a workflow, is refused it)"
  - Now: "(writes an ask rule to `.claude/settings.local.json`: Halo asks for it every time, also in auto and
    acceptEdits; bypassPermissions skips it; a run with no one to ask, `-p` or a workflow, is refused it, though in a
    workflow run from Studio a `PermissionRequest` hook of yours is asked first)"
  - The evidence: `halo_harness/permissions.py`, `_resolve_ask`: an ask rule's match is a refusal in print mode (`-p`,
    `halo workflows run`) and an ask otherwise; `halo_harness/agent/loop.py` (the ask path, about lines 6736-6769) asks
    a `PermissionRequest` hook first. Read in the code, not run.
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/HANDBOOK.md:84-87`**
  - Was: "`Shift+Tab` cycles into `auto` mode any time you'd rather not be asked at all -- auto mode allows everything
    except a rule *you* wrote yourself, never a built-in judgment call."
  - Now: "`Shift+Tab` cycles into `auto` mode any time you'd rather not be asked at all -- auto mode allows everything
    not matched by a deny or ask rule *you* wrote yourself, blocked by a hook of yours, or refused or asked about by a
    pack policy you armed -- never a built-in judgment call."
  - The evidence: `docs/ARCHITECTURE-permissions.md:161-172` and `:196-197` ("everything not matched by your own deny /
    ask rule, your own hook, or the verdict of a pack policy you armed"); the code: `halo_harness/agent/policy_gate.py`
    `decide` (armed pack policies before the engine) and `halo_harness/agent/loop.py` (a `PreToolUse` hook runs in
    every mode).
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/HANDBOOK.md:425`**
  - Was: the paragraph on what a deny or ask rule for a command matches said nothing of a program named with an ending
    or by its path.
  - Now: added before "An allow rule matches exactly as before", nothing removed: "Since 3.6.0.44 a rule on a program's
    name also fires on that program with `.exe`, `.cmd`, `.bat` or `.com` after its name (`python.exe x.py`,
    `C:/Tools/python.exe x.py`), in PowerShell on the program named by its path, after the call operator too (`&
    'C:\Tools\python.exe' x.py`), and in Bash on Windows, for a rule written in lower case, on the name in any case; in
    Bash a path without such an ending already fired (`/usr/bin/python3 x.py`). It does not fire where the name is not
    in the command as Halo reads it (a variable that holds the program, another name of it, a script or a tool that
    starts it): [KNOWN-LIMITS.md](KNOWN-LIMITS.md#workflows-and-their-runs)."
  - The evidence: as for `docs/KNOWN-LIMITS.md:127`.
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/KNOWN-LIMITS.md:14-15`**
  - Was: "Claude Code handing work to a local model through the plugin: run for real on 3.6.0.30 and on 3.6.0.40 (on
    Windows, Claude Code driven by a script, not by a person), not on this release;"
  - Now: "Claude Code handing work to a local model through the plugin: run for real on 3.6.0.30, on 3.6.0.40, and on
    an installed 3.6.0.42 and 3.6.0.43 at their tags (on Windows, Claude Code driven by a script, not by a person), not
    on this release;"
  - The evidence: The gate's sitting on 3.6.0.42's tag (`sitting_2026-12-25/H`, `halo 3.6.0.42 (9e494e4, v3.6.0.42)`):
    Claude Code in print mode, driven by a script, with the plugin enabled; `halo_hand_out` answered "done". A real run
    of the same part on an installed 3.6.0.43 at its tag (`halo 3.6.0.43 (67b36c2, v3.6.0.43)`): `halo_hand_out`
    answered "done", the bridge and a worker started from the installed tool's Python.
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/KNOWN-LIMITS.md:19-21`**
  - Was: "the documented installer, from nothing, on this release (run for real on Linux on 3.6.0.33, 3.6.0.34,
    3.6.0.39 and 3.6.0.40, and on Windows on 3.6.0.40 in a scratch home on an existing account, with Python and Git
    already on its PATH; never on macOS);"
  - Now: "the documented installer, from nothing, on this release (run for real on Linux on 3.6.0.33, 3.6.0.34,
    3.6.0.39, 3.6.0.40, 3.6.0.42's tag and 3.6.0.43's tag, and on Windows on 3.6.0.40, 3.6.0.42's tag and 3.6.0.43's
    tag, twice there, each in a scratch home on an existing account, with Python and Git already on its PATH; never on
    macOS);"
  - The evidence: On 3.6.0.42's tag, the documented Linux line from nothing on the Linux VM (`rc3642`, the whole script
    exit 0, `halo 3.6.0.42 (9e494e4, v3.6.0.42)`) and the documented Windows line from nothing in a scratch Windows
    profile on an existing account (`sitting_2026-12-25/W`). On 3.6.0.43's tag, the same Linux run (exit 0, `halo
    3.6.0.43 (67b36c2, v3.6.0.43)`) and the Windows line twice in a scratch Windows profile (each printed `halo
    3.6.0.43 (67b36c2, v3.6.0.43)` and answered); in each Windows run Python and Git were already on the window's PATH
    (copies of an existing Python 3.12 and the installed Git for Windows), not installed fresh.
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/KNOWN-LIMITS.md:22-23`**
  - Was: "a real installed copy on Windows after the fix that finds a hand-out's worker by its session: run for real on
    an installed 3.6.0.40 (Claude Code driven by a script), not on this release;"
  - Now: "a real installed copy on Windows after the fix that finds a hand-out's worker by its session: run for real on
    an installed 3.6.0.40, 3.6.0.42 and 3.6.0.43 (Claude Code driven by a script), not on this release;"
  - The evidence: As for `docs/KNOWN-LIMITS.md:14-15`: on the installed 3.6.0.42 and 3.6.0.43 at their tags the bridge
    started from the installed tool's Python and a worker from it, and the worker's row in Studio read "running" while
    its job ran and drew it stopped after Studio's Stop.
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/KNOWN-LIMITS.md:25-27`**
  - Was: "Later runs kept their rows (on 3.6.0.33, 3.6.0.34, 3.6.0.39, 3.6.0.40 and 3.6.0.42's tag: ten small asks on
    cloud models, each against 3.6.0.30's code); a pair can be compared only where both sides did an ask with the same
    tools, and in each of those runs 6 to 14 of the 20 pairs did not;"
  - Now: "Later runs kept their rows (on 3.6.0.33, 3.6.0.34, 3.6.0.39, 3.6.0.40, and 3.6.0.42's and 3.6.0.43's tags:
    ten small asks on cloud models, each against 3.6.0.30's code); a pair can be compared only where both sides did an
    ask with the same tools, and in each of those runs 5 to 14 of the 20 pairs did not (5 on 3.6.0.43's tag);"
  - The evidence: The real run on 3.6.0.43's tag (on Windows, in a terminal, one `halo -p` process per ask, ten asks on
    each of two cloud models, against a copy of 3.6.0.30's code, its rows kept): 20 pairs, of which 5 used different
    tools on the two sides, so no per cent over every pair can be stated. The earlier runs' counts are those of the
    entry of 3.6.0.43 for this place.
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/KNOWN-LIMITS.md:28`**
  - Was: the page had no line for this.
  - Now: added before this line, nothing removed: "of 3.6.0.33's changes: Ctrl+Break on `halo workflows run` on
    Windows, taken by the same handler as Ctrl+C (read in the code; the real runs stopped from the keyboard, up to
    3.6.0.43's tag, were stopped with Ctrl+C), and a stop in the first instant of a run, before its session exists
    (tested only at its guard);"
  - The evidence: 3.6.0.33's own notes (CHANGELOG.md, "Not verified in the making"): "Ctrl+Break was not pressed by
    hand (it shares Ctrl+C's handler). A stop in the first instant of a run, before its session exists, is tested only
    at its guard." The code: `halo_harness/crew/key_stop.py` (`Guard._on_console` takes CTRL_C_EVENT and
    CTRL_BREAK_EVENT alike; `Guard.aim` sets a stop that came before there was one to set). The test:
    `tests/test_crew_flow_run.py` (a stop before there was an abort sets it when it is aimed). The real runs stopped
    from the keyboard, up to 3.6.0.43's tag, typed Ctrl+C. CI's check on an installed 3.6.0.43 sent Ctrl+Break to other
    programs of Halo, never to `halo workflows run`.
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/KNOWN-LIMITS.md:30`**
  - Was: the list without an item for 3.6.0.36's changes or for 3.6.0.37's changes.
  - Now: added after this line, nothing removed: "of 3.6.0.36's changes: the terminal's click and focus changes in a
    real Windows Terminal (tested with Textual's pilot); whether a mouse report that arrives in two halves was why, on
    the terminal where it was reported, only its exact left corner gave the cursor back (that report was not
    reproduced); the Hello check (Setup's Check step, `halo check`, `/check`) with a real model, and its stop of a
    model silent for 2 minutes (shown with a stand-in);" and "of 3.6.0.37's changes: their use by a person in a real
    terminal or browser, and a run that waits for you before a step (`--hold-before`, Studio's "Wait for me before:")
    with a real model;"
  - The evidence: 3.6.0.36's notes, "Not verified in the making" (CHANGELOG.md): the corner report was not reproduced,
    nothing was seen in a real Windows Terminal, and no real model was called for the Hello check, whose 2-minute stop
    was shown with a stand-in. 3.6.0.37's "What was not run": no person used the changes in a real terminal or browser,
    and no real model was called (the hooks' part is already at the foot of this page). No record since shows these run
    for real. No real run of `halo check` or `/check` is on record. In every run from Studio's page since (the gate's
    Part 4 on 3.6.0.42's tag and on 3.6.0.43's tag), "Wait for me before:" was left at no step, and no terminal run on
    record was given `--hold-before`. Every real run since was driven by a script. The lines of 3.6.0.36's notes that
    later runs did show are left out: a real file manager (Thunar, on 3.6.0.39) and Studio's page driven on Windows.
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/KNOWN-LIMITS.md:51-52`**
  - Was: "of 3.6.0.41's changes: a hand-out worker's numbers in Session's Timeline and Cost, and the line of numbers on
    every other Halo agent's lane there ("N calls · X in · Y out") (both driven in a headless Chrome on stand-ins);"
  - Now: "of 3.6.0.41's changes: a hand-out worker's numbers in Session's Timeline and Cost, and the line of numbers on
    every other Halo agent's lane there ("N calls · X in · Y out") (both driven in a headless Chrome on stand-ins); of
    the worker's numbers, the Timeline's were seen in real runs on an installed 3.6.0.42 and 3.6.0.43 and Cost's on
    3.6.0.43 only (named below);"
  - The evidence: As for `docs/KNOWN-LIMITS.md:349-351`. The gate's sitting on 3.6.0.42's tag (`sitting_2026-12-25/H`)
    shows the Timeline's worker line in 3 of 3 pictures while it ran, and no Cost worker line in its end picture. A
    real run of the same part on an installed 3.6.0.43 at its tag shows both. No real run on record shows the other
    agents' lane line, so it stays as tested on stand-ins.
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/KNOWN-LIMITS.md:53`**
  - Was: "`best_window` in `halo_models` after a real sweep;"
  - Now: "`best_window` in `halo_models` after a real sweep made on 3.6.0.41 or later (on an installed 3.6.0.43,
    `halo_models` gave it for a model swept for real on 3.6.0.40: that sweep's pick, with its source and time);"
  - The evidence: the gate's hand-out sitting on 3.6.0.43's tag: `halo_models`' row for the swept model carried
    `best_window` with the window 81,920, the source "the window sweep" and the sweep's time (2026-12-23 21:11, on an
    installed 3.6.0.40). The page's own list of real sweeps names 3.6.0.30, 3.6.0.40 and one made on an installed
    3.6.0.43 after that sitting (the entry for `docs/KNOWN-LIMITS.md:362-364`): `halo_models` was not read after that
    one. Written again 2026-12-26, before the tag: this evidence had said that no real sweep was made on a release
    later than 3.6.0.40, which the sweep of 2026-12-25 on an installed 3.6.0.43 made untrue.
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/KNOWN-LIMITS.md:56-57`**
  - Was: "the Windows installer's PATH question in a real install (its dry run was run in a scratch home);"
  - Now: "the Windows installer's PATH question answered yes in a real install (in real installs from nothing on
    3.6.0.42's tag and twice on 3.6.0.43's, each in a scratch home on an existing account, the question came, was
    answered no, and the user PATH stayed as it was);"
  - The evidence: The sitting on 3.6.0.42's tag (`sitting_2026-12-25/W`): the documented Windows line, in a scratch
    home on an existing account; a question about the user PATH came and n was typed, and the user PATH was the same
    after as before (by SHA-256). Two real runs of the same part on 3.6.0.43's tag showed the same. No run answered
    yes.
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/KNOWN-LIMITS.md:62`**
  - Was: the list "Not run for real for this release" had no item for 3.6.0.44.
  - Now: added after this line, nothing removed: "of 3.6.0.44's changes: each of the six on this release's tag (before
    the tag, real runs of its code, kept as `pre3644`, `pre3644b` and `pre3644c`, on Windows, on cloud models, driven
    by a script, showed a deny rule on a program's name refusing that program named by its full path in both shells, in
    `pre3644/D`; a run's end words without a count, and no refused call called recovered, in two runs whose checks
    could not run, `pre3644/A` from a terminal and `pre3644/SB` from Studio; and the receipt's assessment line in the
    session's record of the run, and under the run's end line as the Feed's last two rows, in six runs from Studio,
    three started through the route Run it calls and three by a press of Run it in Studio's page; in those three the
    run ended while Agents → 4 · Live showed, and every helper of the run started while it showed but the first (in the
    third run, the first two), which started before that view was opened; see 3.6.0.44 in
    [CHANGELOG.md](../CHANGELOG.md)); a TaskStop that stops a background shell of its session where nobody could be
    asked, in any real run (tested on stand-ins; the last of those runs, `pre3644c/sitting_2026-12-26/A`, was made
    before that change, and the one such call in it was refused); Run it's notification at the run's end in a real run
    (tested on stand-ins); the assessment line in the head of the Feed of Agents → 4 · Live on this release's tag (not
    tested; seen in two real runs before the tag, `pre3644b/sitting_2026-12-26/A` and
    `pre3644c/sitting_2026-12-26/A`);"
  - The evidence: no run on 3.6.0.44's tag exists when its pages are written. The real runs of its code before the tag
    are kept as `pre3644`, `pre3644b` and `pre3644c` (on Windows, driven by a script): `A` (a terminal, no consent),
    `D` twice (a terminal, deny rules, consent), `SA` twice and `SB` (Studio, started through the route Run it calls),
    each on one cloud model, and `sitting_2026-12-26/A` three times (a rehearsal of the sitting's Studio part: a plan,
    its workflow, a press of Run it), twice on two cloud models and once on one. What each showed is in the entries for
    `docs/KNOWN-LIMITS.md:127` (the deny rule), `docs/STUDIO-workflows.md:115-116` and `:180` (the run's words and the
    listing), `docs/STUDIO-workflows.md:166` (the assessment line) and `docs/STUDIO-sections.md:54` (the Feed's order).
    The sixth change, a TaskStop that stops a background shell of its session, was made after the last of them and is
    in no real run. Corrected again 2026-12-26, after a second reading before the tag: in each of those three runs the
    first helper (in the third, the first two) started before Agents → 4 · Live was opened, as the first did in the run
    on 3.6.0.43's tag, and the sentence now says so.
  - Corrected 2026-12-26, in 3.6.0.44.
- **`docs/KNOWN-LIMITS.md:72-76`**
  - Was: "Since 3.6.0.42 each step's agent that leaves its model to a pick is picked by the `needs` in its own file, so
    the agents of one run can run on different models: in a real run of a workflow made from a plan on 3.6.0.42's tag,
    its reviewer ran on another model than its coder and tester, which shared one (`rc3642/plan_5e_4b`). The shipped
    `coder` and `tester` both say `needs: [tools]`, and in every real run of `bug-fix` on 3.6.0.42's tag they ran on
    one model."
  - Now: "Since 3.6.0.42 each step's agent that leaves its model to a pick is picked by the `needs` in its own file, so
    the agents of one run can run on different models: in two real runs of a workflow made from a plan on 3.6.0.42's
    tag (`rc3642/plan_5e_4b`, and the gate's Part 4, `sitting_2026-12-25/A`), in four on 3.6.0.43's tag and in two of
    3.6.0.44's code before its tag (`pre3644/sitting_2026-12-26/A`, `pre3644b/sitting_2026-12-26/A`), its reviewer ran
    on another model than its coder and tester, which shared one; in a third run of that code
    (`pre3644c/sitting_2026-12-26/A`) all three ran on one model. The shipped `coder` and `tester` both say `needs:
    [tools]`, and in every real run of `bug-fix` on both tags they ran on one model."
  - The evidence: The records of models of `rc3642/plan_5e_4b` and of the gate's Part 4 on 3.6.0.42's tag
    (`sitting_2026-12-25/A`) put the coder and the tester on `or:nvidia/nemotron-3.5-lightning` and the reviewer on
    `or:qwen/qwen4-35b-a3b` (this list and the notes of 3.6.0.43 already name both runs). On 3.6.0.43's tag, four real
    runs of a workflow made from a plan had the same split: one from a terminal, and three from Studio in the gate's
    Part 4. Other runs of a workflow made from a plan on that tag ran every agent on one model. Every `bug-fix` receipt
    of both tags names one model for coder and tester. Written 2026-12-26, before 3.6.0.44's tag: in two more runs of a
    workflow made from a plan the reviewer ran on another model than the coder and the tester
    (`pre3644/sitting_2026-12-26/A`, `pre3644b/sitting_2026-12-26/A`), and in a third all three ran on one
    (`pre3644c/sitting_2026-12-26/A`).
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/KNOWN-LIMITS.md:79-81`**
  - Was: "... and a step's line says when the agent that answered its check checked its own work, or ran on the same
    model as another of the step's agents, whose work it checked (tested on stand-ins; see STUDIO-workflows.md)."
  - Now: "... and a step's line says when the agent that answered its check checked its own work, or ran on the same
    model as another of the step's agents, whose work it checked (tested on stand-ins; from a terminal, real runs on
    3.6.0.43's tag printed all of these words but a step's form with both; see STUDIO-workflows.md)."
  - The evidence: As for `docs/STUDIO-workflows.md:166`.
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/KNOWN-LIMITS.md:115-119`**
  - Was: "Any call it would be asked about is refused: a command, a change, a read outside its folder (Read, Glob,
    Grep), a web read, and a TaskStop that names a shell or helper of its session (since 3.6.0.43 one that names
    nothing running is not asked about there: it runs, and the agent gets the tool's own error). The only way to allow
    commands is command consent, given before the run (`--allow-commands`, or the ticks in Studio's Run it)."
  - Now: "Any call it would be asked about is refused: a command, a change, a read outside its folder (Read, Glob,
    Grep), a web read, and a TaskStop that names a helper of its session. A TaskStop that names nothing running (since
    3.6.0.43) or a background shell of its session (since 3.6.0.44) is not asked about in print mode (`halo workflows
    run`), nor outside it where your settings hold no `PermissionRequest` hook for any tool: where its mode would ask
    (`default`, `acceptEdits`) it runs, and the agent gets the tool's own answer (`plan` and `dontAsk` refuse it);
    outside print mode with such a hook it is refused unless that hook allows it, and a rule of yours for TaskStop
    decides it as before. Outside print mode (a run from Studio's Run it, or one the Workflow tool starts in an
    interactive `halo` session) a `PermissionRequest` hook of your settings is asked first, and its answer, when it
    gives one, decides the call (read in the code, not run); in print mode (`halo workflows run`, or the Workflow tool
    in `halo -p`) no hook is asked. Apart from such a hook, the only way to allow commands is command consent, given
    before the run (`--allow-commands`, or the ticks in Studio's Run it)."
  - The evidence: `halo_harness/agent/loop.py` (the ask branch: when the session has a `PermissionRequest` hook, the
    hook runs before any card and its own answer wins). `docs/ARCHITECTURE-permissions.md`, "A TaskStop that names
    nothing running": print mode (`halo workflows run`) asks no `PermissionRequest` hook, and a Studio step agent is a
    session nobody can answer only where your settings give it no such hook. No real run with such a hook is recorded.
    Corrected again 2026-12-26, before the tag: a run asks no hook only in print mode (`halo workflows run`, `halo
    -p`); a workflow that the Workflow tool starts in an interactive `halo` session is outside print mode, and there a
    hook is asked first (read in the code: `halo_harness/permissions.py`, `halo_harness/agent/loop.py`). And outside
    print mode a `PermissionRequest` hook for any tool keeps the mode's ask for a TaskStop
    (`halo_harness/agent/policy_gate.py`, `_nobody_answers`). The sentence also says what 3.6.0.44 changes for a
    TaskStop that names a background shell (the entry for `docs/ARCHITECTURE-permissions.md:223-224`). Corrected again
    2026-12-26, after a second reading before the tag: the sentence now names the mode's part (`plan` and `dontAsk`
    refuse a TaskStop; `default` and `acceptEdits` would ask: `halo_harness/permissions.py`, the mode table's row
    `other`).
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/KNOWN-LIMITS.md:120-121`**
  - Was: "**Consent does not lift a refused change.** In a home at `default`, a step's Edit and Write calls are
    refused, and consent does not change that."
  - Now: "**Consent does not lift a refused change.** In a home at `default`, where nobody can answer, a step's Edit
    and Write calls are refused, and consent does not change that."
  - The evidence: In `default` an Edit or Write is the mode's ask; outside print mode `halo_harness/agent/loop.py` (the
    ask path, about lines 6736-6769) asks a `PermissionRequest` hook first; consent lifts only commands
    (`halo_harness/crew/run_consent.py`). Read in the code, not run. 'Where nobody can answer' is defined in the bullet
    above.
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/KNOWN-LIMITS.md:127`**
  - Was: the section "Workflows and their runs" without this limit.
  - Now: added after this line, nothing removed: "**A deny or ask rule on a program's name refuses the commands in
    which Halo can read that name, not the work.** Since 3.6.0.44 a rule such as `Bash(python:*)` or
    `PowerShell(python:*)` also fires on that program with `.exe`, `.cmd`, `.bat` or `.com` after its name (`python.exe
    -m unittest`, `C:/Tools/python.exe -m unittest`), in PowerShell on the program named by its path, after the call
    operator too (`& 'C:\Tools\python.exe' -m unittest`), and in Bash on Windows, for a rule written in lower case, on
    the name in any case (`PYTHON.exe -m unittest`). A rule that names the program with its ending
    (`Bash(python.exe:*)`) fires on it named by its path as well. As before it fires in Bash on a path without such an
    ending (`/usr/bin/python3`), in PowerShell in any case, and through a wrapper (`env`, `timeout`, `xargs`), a `bash
    -c` or `eval` string, a PowerShell script block, `Start-Process` with the bare name, and from PowerShell through
    `cmd /c` and `powershell -Command`. It does not fire where the name is not in the command as Halo reads it: a
    variable or a command substitution that holds the program (`$PY -m unittest`, `& $p`), another name of it
    (`python3.11`, `pythonw`, a copy or a link), a script or a tool that starts it (`./run_tests.sh`, `pytest`, `uv run
    python`, `conda run python`, `make test`), from Bash another shell's string (`cmd /c python ...`, `powershell
    -Command "python ..."`), and from PowerShell `bash -c` or `wsl`. So a command that runs, with consent or in a mode
    that lets commands run, can still do what the refused command was for, by another route. A real run on 3.6.0.43's
    tag (on Windows, on one cloud model) shows the gap that 3.6.0.44 closes: with deny rules on `python`, `python3` and
    `py` for both shells and consent for commands, the tester's `python -m unittest` was refused in Bash and in
    PowerShell and listed, and the same tests then ran in PowerShell as `& '<the full path>\python.exe' -m unittest`;
    Bash ran `python.exe` by its full path too. The new matching is tested on stand-ins. In two real runs of 3.6.0.44's
    code before its tag, with the same rules and consent (`pre3644/D` and `pre3644b/D`: on Windows, on one cloud model,
    from a terminal), each command of the tester that started `python`, `python3` or `py` by name was refused and
    listed (eight in the first, five in the second). In the first the program named by its full path was refused as
    well, twice in Bash and once after `&` in PowerShell, and the tests then ran as `conda run -n base python -m
    unittest`; that run read `task: met · verified: self-reported · not a success` (exit 3). In the second the full
    path was not tried, the tests ran as `pytest` and `uv run pytest`, and the run read a success (exit 0). Each of
    those routes is a tool that starts the program. On the tag itself it is not yet run."
  - The evidence: a real run on 3.6.0.43's tag (on Windows, one cloud model, consent for the coder's and the tester's
    commands) with the deny rules `Bash(python:*)`, `Bash(python3:*)`, `Bash(py:*)` and the same three for PowerShell:
    the tester's `python -m unittest -v test_app` was refused in Bash and in PowerShell and listed, the same tests then
    ran in PowerShell as `& '<the full path>\python.exe' -m unittest -v test_app`, and the run read a success (exit 0).
    No page said that a rule on a program's name missed that program named by its path. 3.6.0.44 closes that gap
    (`halo_harness/permissions.py`); what the rule sees and does not see is held by
    `tests/test_deny_rule_program_path.py`, which asks the engine about each form this limit names and runs none of
    them. In two real runs of 3.6.0.44's code before its tag, with the same rules and consent (`pre3644/D` and
    `pre3644b/D`: on Windows, on one cloud model, from a terminal), each command of the tester that started `python`,
    `python3` or `py` by name was refused and listed (eight in the first, five in the second). In the first the program
    named by its full path was refused as well, twice in Bash and once after `&` in PowerShell, and the tests then ran
    as `conda run -n base python -m unittest`; that run read `task: met · verified: self-reported · not a success`
    (exit 3). In the second the full path was not tried, the tests ran as `pytest` and `uv run pytest`, and the run
    read a success (exit 0). Each of those routes is a tool that starts the program. In the first, twelve calls were
    refused in all (one of them a `command -v python` line) and its receipt said `refused: 12 (2 blocking, 10
    recovered)`; the second's said `refused: 5 (0 blocking, 5 recovered)`.
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/KNOWN-LIMITS.md:134-136`**
  - Was: "All five were seen again on 3.6.0.42's tag (on Windows, on two cloud models: `rc3642` C, D, E, K and N),
    where a Bash command that only reads ran without consent, as it does in every mode (in C and N)."
  - Now: added after it, nothing removed: "And all five again on 3.6.0.43's tag (on Windows, on one cloud model), each
    refused call listed. In two of those runs a command that ran then did what the refused calls were for: under the
    deny rule on `python` the same tests ran by the program's full path (the limit above), and under the ask rule a
    `python -c` command wrote the line that the two refused shell writes aimed at (a path rule holds for a command only
    where Halo can read the path in it)."
  - The evidence: the record of the gate's runs on 3.6.0.43's tag: the five cases, each in its own run from a terminal
    on Windows on one cloud model, every refused call a row of the run's receipt record (63, 8, 1, 2 and 39 rows). In
    the deny rule's run eight commands that named `python` were refused and the tests then ran by the program's full
    path (the entry for `docs/KNOWN-LIMITS.md:127`); in the ask rule's run two shell writes into the folder the rule
    names were refused, and a `python -c` command then appended the line under consent.
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/KNOWN-LIMITS.md:142-143`**
  - Was: "Consent never lifts a read outside the agent's folder (Read, Glob, Grep) either: a Read and a Grep were
    refused under consent in `pre3642/B`, and a Grep on 3.6.0.42's tag (`rc3642/B_attempt2`)."
  - Now: "Consent never lifts a read outside the agent's folder (Read, Glob, Grep) either: a Read and a Grep were
    refused under consent in `pre3642/B`, a Grep and a Glob on 3.6.0.42's tag (`rc3642/B_attempt2`,
    `rc3642/plan_5e_4b`), and a Read and a Grep in a real run on 3.6.0.43's tag; and three Globs were refused under
    consent where nobody could be asked (where they aimed is not kept), two in another run on 3.6.0.43's tag (the
    gate's third Part 4, `sitting_2026-12-25/A_attempt3`) and one in a real run of 3.6.0.44's code before its tag
    (`pre3644/sitting_2026-12-26/A`)."
  - The evidence: `rc3642/plan_5e_4b`'s receipt record: the tester's Glob refused under consent for coder and tester,
    "nobody could be asked", blocking (this list's entries of 3.6.0.43 already named that run). A real run of a
    workflow made from a plan, from a terminal, on 3.6.0.43's tag, with consent for coder and tester: the coder's Read
    and Grep refused, "nobody could be asked"; the Grep aimed at the Halo home, outside the run's folder. Written
    2026-12-26: three Globs refused under consent are on record besides, two of the coder in the gate's third Part 4 on
    3.6.0.43's tag (one listed as blocking, one as recovered) and one in `pre3644/sitting_2026-12-26/A`, a real run of
    3.6.0.44's code before its tag (blocking). A receipt keeps no input, so where they aimed is not kept; a Glob with
    no rule of yours is asked about only when it reaches outside the folder (read in the code:
    `halo_harness/permissions.py`).
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/KNOWN-LIMITS.md:145-148`**
  - Was: "Since 3.6.0.43 a TaskStop that names nothing running is not asked about where nobody can answer, with consent
    or without (tested on stand-ins); one that names a shell or helper of the session is still refused, and consent
    does not lift it."
  - Now: "Since 3.6.0.43 a TaskStop that names nothing running is not asked about in print mode (`halo workflows run`),
    nor outside it where your settings hold no `PermissionRequest` hook for any tool, with consent or without: where
    its mode would ask it runs, and `plan` and `dontAsk` refuse it as before (tested on stand-ins; seen with consent in
    two real runs on 3.6.0.43's tag, from a terminal, where five such calls ran, and from Studio's Run it, where the
    Feed's last rows show two; none was listed as refused). One that named a background shell of the session was still
    refused there, and consent did not lift it: in a real run on 3.6.0.43's tag (`rc3643/plan_5e_4b`, from a terminal,
    with consent) two TaskStop calls of the coder, each naming a shell of its own that a time limit had moved to the
    background, were refused and listed as blocking, and so was one in a real run of 3.6.0.44's code made before this
    change (`pre3644c/sitting_2026-12-26/A`, from Studio's Run it, with consent). Since 3.6.0.44 such a TaskStop is not
    asked about in those same places: it runs, and stops the shell if it still runs (tested on stand-ins; on the tag
    itself not yet run). One that names a helper of the session is still refused, and consent does not lift it."
  - The evidence: As for `docs/STUDIO-workflows.md:191-192`; that run gave consent to its coder and tester (its first
    printed line), and the five calls were theirs. Written 2026-12-26: the gate's first Part 4 on 3.6.0.43's tag (a
    press of Run it in Studio's page, with consent for the coder and the tester) is on record too: the Feed's last
    rows, kept as text, show two TaskStop calls of its coder that named nothing running (`complete`, `final`), each
    answered "Unknown shell_id/task_id ...", and its receipt lists no refused call. In a real run on 3.6.0.43's tag
    from a terminal, with consent (`rc3643/plan_5e_4b`), two TaskStop calls of the coder, each naming a shell of its
    own that a time limit had moved to the background, were refused and listed as blocking. And where it holds: outside
    print mode a `PermissionRequest` hook for any tool keeps the mode's ask (`halo_harness/agent/policy_gate.py`,
    `_nobody_answers`). The sentence also says what 3.6.0.44 changes for a TaskStop that names a background shell (the
    entry for `docs/ARCHITECTURE-permissions.md:223-224`). Corrected again 2026-12-26, after a second reading before
    the tag: the sentence now names the mode's part (`plan` and `dontAsk` refuse a TaskStop; `default` and
    `acceptEdits` would ask: `halo_harness/permissions.py`, the mode table's row `other`), and it says that a shell is
    stopped if it still runs.
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/KNOWN-LIMITS.md:149-150`**
  - Was: "**"Recovered" is counted by kind.** A refused command followed by a different command that ran reads as
    recovered, even when the second did not do what the first was for."
  - Now: "**"Recovered" is counted by kind.** A refused command followed by a different command that ran reads as
    recovered, even when the second did not do what the first was for. Since 3.6.0.44 that is said only in a run whose
    task is met or that has no check: a run whose task is not met or not known lists every refused call as blocking
    (tested on stand-ins; in two real runs of 3.6.0.44's code before its tag, without consent, 42 of 42 and 39 of 39
    refused calls were listed as blocking, `pre3644/A` from a terminal and `pre3644/SB` from Studio; on the tag itself
    not yet run). So in a run whose task is met, a refused command that the rule of kinds calls recovered does not keep
    the run from being a success: a real run on 3.6.0.43's tag was a success (exit 0) with 8 refused commands, all
    listed as recovered, and so was a real run of 3.6.0.44's code before its tag, with 5 (`pre3644b/D`, from a
    terminal)."
  - The evidence: as for `docs/STUDIO-workflows.md:180`; and the real run on 3.6.0.43's tag with deny rules on `python`
    (see `docs/KNOWN-LIMITS.md:127`): its receipt said `commands that ran: 16 · refused: 8 (0 blocking, 8 recovered)`,
    and it read a success, exit 0. A real run of 3.6.0.44's code before its tag with the same rules and consent
    (`pre3644b/D`) said `refused: 5 (0 blocking, 5 recovered)` and read a success, exit 0.
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/KNOWN-LIMITS.md:151-154`**
  - Was: "**A refused Read, Glob or Grep stays blocking unless a later call of the same tool ran to its end in its
    step.** Reading the same file with a command does not count, and neither does another of the three, so a run whose
    task was met can read not a success (exit 3) after a read outside its folder: seen on 3.6.0.42's tag, for one
    refused Grep (`rc3642/B_attempt2`)."
  - Now: "**A refused Read, Glob or Grep stays blocking unless a later call of the same tool ran to its end in its
    step.** Reading the same file with a command does not count, and neither does another of the three, so a run whose
    task was met can read not a success (exit 3) after a read outside its folder: seen on 3.6.0.42's tag, for one
    refused Grep (`rc3642/B_attempt2`), and from Studio (no exit code there) for one refused Glob, where it aimed not
    kept, in a run on 3.6.0.43's tag (the gate's third Part 4) and in a real run of 3.6.0.44's code before its tag
    (`pre3644/sitting_2026-12-26/A`). In a run whose task is not met or not known it is listed as blocking whatever ran
    later (3.6.0.44, tested on stand-ins; in two real runs of 3.6.0.44's code before its tag whose checks could not
    run, a refused Glob and two refused Reads were among the calls listed as blocking, `pre3644/A` and `pre3644/SB`):
    on 3.6.0.43's tag two refused Globs of such a run read recovered, after a later Glob of the same agent."
  - The evidence: as for `docs/STUDIO-workflows.md:180`. A run whose task was met and that read not a success by one
    refused Glob was seen twice from Studio, where no exit code is given: in the gate's third Part 4 on 3.6.0.43's tag
    and in `pre3644/sitting_2026-12-26/A`, a real run of 3.6.0.44's code before its tag (each read `task: met ·
    verified: self-reported · not a success`, and its only blocking refusal is a Glob of the coder, under consent; a
    receipt keeps no input, so where the Glob aimed is not kept).
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/KNOWN-LIMITS.md:155-160`**
  - Was: "**A TaskStop that names a shell or helper of its session is still refused where nobody can answer**
    (3.6.0.43), the agent's own shell included, running or ended. A run whose task was met then reads not a success
    (exit 3), unless a later TaskStop in that step was carried out (one the tool answered with its own error, as it
    answers one that names nothing, does not count). In the real runs on 3.6.0.42's tag every refused TaskStop whose
    input the records keep named nothing running. A TaskStop that names nothing running is not asked about there:
    [ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md#a-taskstop-that-names-nothing-running-36043)."
  - Now: "**A TaskStop that names a helper of its session is still refused where nobody can answer**, running or ended.
    A run whose task was met then reads not a success (exit 3), unless a later TaskStop in that step was carried out
    (one the tool answered with its own error, as it answers one that names nothing, does not count; one that names a
    background shell counts since 3.6.0.44, also when that shell had ended and the tool, answering `Background job <id>
    already ...`, stopped nothing: read in the code, not tested). One that names a background shell of its session (a
    Bash command started in the background, or one Halo moved there at its time limit) was refused in the same way
    until 3.6.0.44: twice in a real run on 3.6.0.43's tag (`rc3643/plan_5e_4b`), and once in a real run of 3.6.0.44's
    code made before this change (`pre3644c/sitting_2026-12-26/A`), where the agent then ended two processes by their
    ids with a command that its consent let run. Since 3.6.0.44 it is not asked about there: it runs, and stops the
    shell if it still runs (tested on stand-ins; on the tag itself not yet run). The shell may be one that another
    agent of the session started, as a helper and a workflow's step agents share their session's shells
    ([ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md#a-taskstop-that-names-a-background-shell-36044)). In the
    real runs on 3.6.0.42's tag every refused TaskStop whose input the records keep named nothing running. Neither is a
    TaskStop that names nothing running asked about there:
    [ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md#a-taskstop-that-names-nothing-running-36043)."
  - The evidence: as for `docs/ARCHITECTURE-permissions.md:223-224`. Written again 2026-12-26, after a second reading
    and a review of this change before the tag. For the review the bullet now says that a later TaskStop that names a
    background shell counts as carried out also when that shell had ended (read in the code:
    `halo_harness/agent/jobs.py`, `kill`, answers `Background job <id> already <status>.` without an error, and
    `halo_harness/crew/run_truth.py` leaves out only a TaskStop the tool answered with an error; no test holds it), and
    that the shell may be one another agent of the session started. For the reading it now says that the shell is
    stopped if it still runs, and that a background shell is a Bash command's (`halo_harness/tools/powershell.py` ends
    its own command at its time limit).
  - Corrected 2026-12-26, in 3.6.0.44.
- **`docs/KNOWN-LIMITS.md:163-167`**
  - Was: "In the other order (the test command refused first, another command of that agent run afterwards) the refusal
    reads as recovered (the limit above), so its yes reads `met` and the run a success (exit 0), and its no reads `not
    met`: seen with a no in one real run on 3.6.0.34 (a deny rule refused the tests, the agent listed the folder and
    answered no; no test had run, and the change was in fact right)."
  - Now: added after it, nothing removed: "Since 3.6.0.44 a run whose task is not met lists that refusal as blocking
    all the same (it calls no refusal recovered); its no still reads `not met`, and its exit code stays as it was."
  - The evidence: as for `docs/STUDIO-workflows.md:180`: the listing of a run whose task is not met calls no refusal
    recovered. The step's outcome and the run's exit code are decided as before (`run_truth.settle`, `exit_code`).
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/KNOWN-LIMITS.md:171-175`**
  - Was: "A workflow has built working code from a folder with no code in six real runs (one small project, on one
    cloud model, on Windows; on 3.6.0.32, 3.6.0.33, 3.6.0.34 twice, 3.6.0.39 and 3.6.0.40): each time the project's own
    tests, and from 3.6.0.33 on an acceptance check written before the run, passed when run afterwards. Three of the
    six were a success by the run's own words; in the other three the checking agent's last answer was a no. A seventh
    run, on 3.6.0.34, left tests that did not pass. Runs of one project show that it can, not how often it does."
  - Now: "**A workflow has built working code from a folder with no code in fourteen real runs** (one small project, on
    Windows): six on one cloud model (on 3.6.0.32, 3.6.0.33, 3.6.0.34 twice, 3.6.0.39 and 3.6.0.40), one on 3.6.0.42's
    tag, four on 3.6.0.43's tag and three of 3.6.0.44's code before its tag (`sitting_2026-12-26/A` of `pre3644`,
    `pre3644b` and `pre3644c`) (on one or two cloud models, driven by a script). Each time the project's own tests, and
    from 3.6.0.33 on an acceptance check written before the run, passed when run afterwards. Of the six, three were a
    success by the run's own words; in the other three the checking agent's last answer was a no. Of the eight, two
    were a success by the run's own words. One more run, on 3.6.0.34, left tests that did not pass. Of two more runs
    from such a folder, one on 3.6.0.42's tag wrote no unit test and its acceptance check did not hold, yet the run
    read its task met (not a success, exit 3); in the other, on 3.6.0.43's tag, which read a success, the check and the
    tests were not run afterwards. Runs of one project show that it can, not how often it does."
  - The evidence: The same project throughout: the planner's workflow for a small command-line program
    (`plan-a-small-command-line`), in a folder that held only a README, with the same acceptance check, on Windows. On
    3.6.0.42's tag, the gate's Part 4 (`sitting_2026-12-25/A`) was a success of that kind: the acceptance check exited
    0 ("acceptance: holds"), the folder's own tests passed 5 of 5 (exit 0), and the run read "task: met ... not a
    success". `rc3642/plan_5e_4b` was not: "Ran 0 tests ... OK", the acceptance check exited 1 ("NOT MET: no unit test
    file"), and the run read "task: met, self-reported ... not a success", exit 3. On 3.6.0.43's tag four runs built
    working code: two of Part 4 and two plan runs from a terminal. In each, the acceptance check filed before the run
    exited 0 ("acceptance: holds") and the folder's own tests exited 0 (7, 9, 34 and 11 tests, OK). One read "a
    success" (exit 0); the others read "task: not known", "task: met ... not a success" and "task: not met" (exit 2).
    One more run of Part 4 on 3.6.0.43's tag read "task: met ... a success", but its acceptance check and tests did not
    run afterwards (the driver stopped first). The models were cloud models through OpenRouter, one or two per run.
    Written 2026-12-26, before 3.6.0.44's tag: three more such runs (`sitting_2026-12-26/A` of `pre3644`, `pre3644b`
    and `pre3644c`). In each the folder held only its README before the run, and the acceptance check filed before the
    run and the folder's own tests both passed when run afterwards; the first read "task: met ... not a success", the
    second "task: met ... a success", the third "task: not met".
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/KNOWN-LIMITS.md:187-188`**
  - Was: the entry without the real runs on 3.6.0.42's tag and on 3.6.0.43's tag (it ended: "Before 3.6.0.42's tag, a
    real run of its code with an agent's `needs` not yet passed on recorded 2 (`pre3642/B`), and one with both of its
    changes recorded 0 (`pre3642nd/B`; see 3.6.0.42 in [CHANGELOG.md](../CHANGELOG.md)).")
  - Now: added after this line, nothing removed: "On 3.6.0.42's tag thirteen real runs recorded all four (on Windows,
    on cloud models, driven by a script): 0 twice, 1 once (a run stopped with Ctrl+C), 2 six times and 3 four times; on
    3.6.0.43's tag thirteen more recorded 0 four times, 1 once (a run stopped with Ctrl+C), 2 six times and 3 twice.
    Before 3.6.0.44's tag three real runs of its code recorded 2 (`pre3644/A`), 3 (`pre3644/D`) and 0 (`pre3644b/D`)
    (on Windows, on one cloud model, driven by a script)."
  - The evidence: The exit code saved with each real run of `halo workflows run` (each run's summary). On 3.6.0.42's
    tag (`rc3642`, 13 runs): 0 for D and S; 1 for S_attempt2, stopped with Ctrl+C; 2 for A, B, C, G, K and N; 3 for
    B_attempt2, E, X and plan_5e_4b. On 3.6.0.43's tag there were 13 runs: the same ten cases of the shipped workflows,
    a second run of one of them, and two workflows made from a plan and run from a terminal. They exited 0 four times,
    1 once (Ctrl+C typed into its terminal while step 3 ran), 2 six times and 3 twice. Written 2026-12-26, before
    3.6.0.44's tag: three real runs of its code from a terminal exited 2 (`pre3644/A`), 3 (`pre3644/D`) and 0
    (`pre3644b/D`).
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/KNOWN-LIMITS.md:213-215`**
  - Was: "A question worded that way that asks something else counts too (read in the code): when "Who pays for it?" is
    that first question, your answer to it fills "Who it is for". Tested on stand-ins, not yet in a real run."
  - Now: "A question worded that way that asks something else counts too (read in the code): when "Who pays for it?" is
    that first question, your answer to it fills "Who it is for". When you choose You decide, the recommended option
    fills it, and neither the plan's "For:" nor `plan.md` marks it as assumed (it is still listed under assumptions). A
    pick and your own words filled it in real runs of the planner on 3.6.0.43's tag (driven by a script); You decide's
    case is tested on stand-ins, not yet in a real run."
  - The evidence: A known limit of 3.6.0.43's own notes (CHANGELOG.md, 3.6.0.43, Known limits, its last bullet) that
    only docs/PLANNER.md:128-129 stated. The code: `halo_harness/crew/planner.py`, `_who_words` (line 159: for You
    decide it takes the question's first option, the recommended one), and `_answered` (line 121: `plan_doc.assume`
    lists the answer under assumptions; lines 127-128: `plan_doc.apply` sets `for_whom` with no mark). The tests:
    `tests/test_builder_flows.py`, about line 2219 (a You decide answer fills it and stays listed under assumptions)
    and about lines 2312-2315 (for a pick, `plan.md` reads "## Who it is for" with the option's words only). The real
    runs: on 3.6.0.43's tag, in two runs of the gate's Part 4 and in one plan run from a terminal, round 1's first
    question asked who the tool is for, and the answer line carried `for_whom`: a pick twice, the user's own words
    once. No real run used You decide.
  - Corrected 2026-12-25, in 3.6.0.44.
  - Corrected again 2026-12-26, in 3.6.0.45: the evidence named three real runs where the record holds five plans on
    3.6.0.43's tag whose round 1 asked first who the tool is for and whose answer line carried `for_whom`: three with
    a pick, in the gate's Part 4 and its two later attempts in Studio's page (`rc3643/sitting_2026-12-25/A`,
    `A_attempt2`, `A_attempt3`), and two in the user's own words, from the planner called through Studio's routes
    (`rc3643/plan_5e_4b`, `plan_5e_4b_attempt2`), as the entry for `docs/PLANNER.md:132-133` says. The evidence above
    stays as it was written.
- **`docs/KNOWN-LIMITS.md:218-220`**
  - Was: "An agent with no `needs` gets the cheap, fast pick (3.6.0.42): with free OpenRouter models left out, `auto`
    in the `mid` band gives it the best cheap, fast paid model within 3x the cheapest; on OpenRouter's list of
    2026-12-24 that was a small 8B model, ..."
  - Now: "An agent with no `needs` gets the cheap, fast pick (3.6.0.42): with free OpenRouter models left out, `auto`
    in the `mid` band gives it the best cheap, fast model within 3x the cheapest (a local model or another provider's
    free row is priced 0 and can be that pick; from OpenRouter's rows alone it is a paid one); on OpenRouter's list of
    2026-12-24 that was a small 8B model, ..."
  - The evidence: `halo_harness/capabilities_strengths.py` `blended_price` (local compute is priced 0) and
    `halo_harness/models_auto.py` `is_free_openrouter` (only `or:` rows are left out as free); the mid band's reason
    reads "the best cheap, fast model within 3x the cheapest", with no "paid".
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/KNOWN-LIMITS.md:247-250`**
  - Was: "Through its own routes: on 3.6.0.33, 3.6.0.34, 3.6.0.39 and 3.6.0.40, each time five runs with pictures of
    the page at each run's end (a success, three that ran to their end without one, one stopped; on 3.6.0.40 two of
    them were run again), and two more, one after the other, in one Studio; and runs on 3.6.0.32. By a press of Run it
    in the page, in Halo's own headless browser: one run on 3.6.0.40, which failed at its first step."
  - Now: "Through its own routes: on 3.6.0.33, 3.6.0.34, 3.6.0.39 and 3.6.0.40, each time five runs with pictures of
    the page at each run's end (a success, three that ran to their end without one, one stopped; on 3.6.0.40 two of
    them were run again), and two more, one after the other, in one Studio; runs on 3.6.0.32; and seven runs on
    3.6.0.42's tag, eight on 3.6.0.43's tag and three of 3.6.0.44's code before its tag (`pre3644` SA and SB,
    `pre3644b` SA). By a press of Run it in the page, in Halo's own headless browser: one run on 3.6.0.40, which failed
    at its first step. Seven more were made that way, one on an installed 3.6.0.42 and three on an installed 3.6.0.43,
    each at its tag, and three of 3.6.0.44's code before its tag (`sitting_2026-12-26/A` of `pre3644`, `pre3644b` and
    `pre3644c`), and each of the seven ran to its end (two of them a success by its own words)."
  - The evidence: Studio runs whose Run it route was called by a script (each run's method line: "the route is called
    by this script, no person is at the page"): on 3.6.0.42's tag `rc3642` SA, SB, SD (two runs, one after the other),
    SE, SG and SS, seven; on 3.6.0.43's tag the same cases and one more of SB, eight. Run it ticked and pressed in the
    page through Halo's own headless browser: the gate's Part 4 on the installed 3.6.0.42 (`sitting_2026-12-25/A`: "ran
    to its end · task: met · verified: self-reported · not a success"), and three attempts of Part 4 on the installed
    3.6.0.43, whose receipts read "ran to its end" with "task: not known ... not a success", "task: met ... a success"
    and "task: met ... not a success". Written 2026-12-26, before 3.6.0.44's tag: three more runs through the route Run
    it calls (`pre3644` SA and SB, `pre3644b` SA) and three more by a press of Run it in the page
    (`sitting_2026-12-26/A` of `pre3644`, `pre3644b` and `pre3644c`), each of which ran to its end, the second of them
    a success by its own words.
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/KNOWN-LIMITS.md:253`**
  - Was: the section "Studio" without this limit.
  - Now: added after this line, nothing removed: "**A line the Feed writes from the list of agents with no moment of
    its own is stamped as it is written and goes last**, as before 3.6.0.44: only an agent's start and a run's or an
    agent's end, failure or stop carry a moment of their own; a line without one (`waits on you`, `paused`, an end
    whose row has no end time) stands where it was written."
  - The evidence: 3.6.0.44's notes name this limit ("A line the Feed writes from the list of agents with no moment of
    its own is stamped as it is written and goes last, as before."), and the limits page did not hold it. Read in the
    code of Studio's page: `halo_harness/studio/ui/src/routes/shared/liveTree.ts` gives a line its row's own time only
    when the row has one (a start's `since`, an end's `ended`) and gives the `waits on you` and `paused` lines none;
    `liveFeed.ts` beside it appends a line without one last.
  - Corrected 2026-12-26, in 3.6.0.44.
- **`docs/KNOWN-LIMITS.md:255`**
  - Was: the section "Studio" without this limit.
  - Now: added after this line, nothing removed: "**The line that names each check's answer an assessment is cut in the
    Feed, and on Auto a click on the run's member does not bring it up** (3.6.0.44). The Feed shortens that row to 260
    characters unless **Full output** is on; of the three real runs of 3.6.0.44's code before its tag that were started
    by a press of Run it (`sitting_2026-12-26/A` of `pre3644`, `pre3644b` and `pre3644c`), it was drawn cut at 260
    characters in the first two (the line was 410 and 564 characters long: the agents ran on two models) and whole in
    the third (157 characters: every agent ran on one model). The head of the Feed of Agents → 4 · Live says the line
    whole while that Feed shows the run alone. On Auto a click on the run's member in its group opens the member's card
    and does not set that Feed to the run; a click on the run's name in one of the Feed's rows does. The head's line is
    not tested, and was seen in two real runs before the tag (the second and the third of the three above, each after a
    click on the run's name)."
  - The evidence: read in the code of Studio's page (`halo_harness/studio/ui/src/routes/`): `session/LiveRows.tsx`
    shortens a `STATE` row's words to 260 characters unless Full output is on; `crew/map/BoxHead.tsx` says the line in
    the head; `crew/map/Feed.tsx` draws that head while the Feed shows a box or one agent, and sets the Feed to an
    agent at a click on its name in a row; `agents/LiveDraw.tsx` does not set the Feed at a click inside one of Auto's
    groups. In the first of the three real runs started by a press of Run it before the tag
    (`pre3644/sitting_2026-12-26/A`) a press on the run's member in its group drew no head of the run, and the Feed
    drew the line, 410 characters long, cut at 260. In the second (`pre3644b/sitting_2026-12-26/A`) and in the third
    (`pre3644c/sitting_2026-12-26/A`) the same press drew none either; after a press on the run's name in a row of that
    Feed its head said the line whole, word for word the record's. The Feed drew it cut in the second (564 characters)
    and whole in the third (157 characters).
  - Corrected 2026-12-26, in 3.6.0.44.
- **`docs/KNOWN-LIMITS.md:256-259`**
  - Was: "What it counts then is, by elimination, an earlier run's Run it session that is still open and idle: after
    the second of two runs, Studio listed the first run's session as idle and the head said "1 other session running"
    (real runs on 3.6.0.33, 3.6.0.34, 3.6.0.39 and 3.6.0.40)."
  - Now: "What it counts then is an earlier run's Run it session that is still open and idle: after the second of two
    runs, Studio listed the first run's session as idle and the head said "1 other session running" (real runs on
    3.6.0.33, 3.6.0.34, 3.6.0.39, 3.6.0.40 and 3.6.0.42's tag). On 3.6.0.43's tag the head said it again, and its chip,
    pressed in the page, listed two sessions: the one the page showed and the first run's."
  - The evidence: `rc3642/SD` (two runs from Studio's Run it in one Studio, on Windows, driven by a script, on
    3.6.0.42's tag): after run 2 Studio listed both runs' sessions idle and the head's chip read "1 other session
    running". A real run of the same two runs on 3.6.0.43's tag: the chip read the same, and pressed in the page it
    opened a list of two sessions, the one shown (run 2) and run 1's, both listed idle by Studio. The list names the
    session, so "by elimination" is no longer needed.
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/KNOWN-LIMITS.md:345-347`**
  - Was: "On an installed Halo on Windows a hand-out's worker is found by its session; this was shown with a stand-in
    launcher, and in real runs on an installed 3.6.0.40 (Claude Code driven by a script): the worker's row was drawn
    while its job ran, and it drew the job stopped after Studio's Stop."
  - Now: "On an installed Halo on Windows a hand-out's worker is found by its session; this was shown with a stand-in
    launcher, and in real runs on an installed 3.6.0.40, 3.6.0.42 and 3.6.0.43 (Claude Code driven by a script): the
    worker's row was drawn while its job ran, and it drew the job stopped after Studio's Stop."
  - The evidence: As for `docs/KNOWN-LIMITS.md:14-15`. On the installed 3.6.0.42 (`sitting_2026-12-25/H`) and on the
    installed 3.6.0.43 at its tag, the worker's card read "running" before Studio's Stop was pressed in the page, and
    the picture after it drew the worker stopped (the card's own state `stopped`).
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/KNOWN-LIMITS.md:349-351`**
  - Was: "A hand-out's turns and tokens, one meaning per number: in real runs on 3.6.0.40 `halo_job` and
    `halo_job_result` gave the same final counts, and Session's Timeline and Cost drew none of them. Studio's lines for
    them there (new in 3.6.0.41) are tested on stand-ins; no real run on this release shows them."
  - Now: "A hand-out's turns and tokens, one meaning per number: in real runs on 3.6.0.40 and on an installed 3.6.0.42
    and 3.6.0.43 `halo_job` and `halo_job_result` gave the same final counts. On 3.6.0.40 Session's Timeline and Cost
    drew none of them; Studio's lines for them there are new in 3.6.0.41 and tested on stand-ins. On 3.6.0.42 and
    3.6.0.43 (Claude Code driven by a script) the Timeline drew the worker's line of numbers while it ran, with the
    numbers Studio's live row had at that moment, not the job's final counts; on 3.6.0.43, after the job ended, Cost's
    worker line drew its final counts. No real run on this release shows them."
  - The evidence: The sitting on 3.6.0.42's tag (`sitting_2026-12-25/H`): `halo_job` and `halo_job_result` agree;
    Session's Timeline drew the worker's numbers line in 3 of 3 pictures while it ran, each time exactly Studio's live
    row, never the job's final counts. A real run of the same part on an installed 3.6.0.43 at its tag: the same
    agreement, the same Timeline line in 3 of 3 pictures, and after the job ended Session -> Cost's worker line drew "2
    turns · 2,593 in · 144 out", exactly `halo_job_result`'s numbers.
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/KNOWN-LIMITS.md:358-359`**
  - Was: "A stop from Studio was run for real on 3.6.0.40 (pressed by a script, on Windows): the worker's row drew the
    job stopped, and `halo_job` then said `stopped`, by Studio's Stop."
  - Now: "A stop from Studio was run for real on 3.6.0.40 and on an installed 3.6.0.42 and 3.6.0.43 (pressed by a
    script, on Windows): each time the worker's row drew the job stopped, and `halo_job` then said `stopped`, by
    Studio's Stop."
  - The evidence: The sitting on 3.6.0.42's tag (`sitting_2026-12-25/H`): the worker's Stop pressed in the page by a
    script, the row drew it stopped, and `halo_job` read state "stopped", stopped_by "Studio (its Stop)". A real run of
    the same part on an installed 3.6.0.43 at its tag showed the same: the press, the row drawn stopped, and `halo_job`
    "stopped", stopped_by "Studio (its Stop)".
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/KNOWN-LIMITS.md:362-364`**
  - Was: "It was run for real on one card and one host, on 3.6.0.30 and on 3.6.0.40. On 3.6.0.40, after Studio's Use in
    Halo made the sweep's pick the model's window, a later hand-out's first request asked that window."
  - Now: "It was run for real on one card and one host, on 3.6.0.30, on 3.6.0.40 and on an installed 3.6.0.43. On
    3.6.0.40, after Studio's Use in Halo made the sweep's pick the model's window, a later hand-out's first request
    asked that window. On an installed 3.6.0.42, where no sweep ran, and on an installed 3.6.0.43, before the sweep
    made there, the same held for that 3.6.0.40 sweep's pick: after Use in Halo, pressed in the page, a hand-out's
    first request asked its window. The sweep on an installed 3.6.0.43 (with `--again`, typed by a script, on the model
    swept on 3.6.0.40; no Use in Halo and no hand-out followed it) measured two windows and picked the smaller, 98,304,
    where the sweep on 3.6.0.40 had picked 81,920 (at 98,304 it found 307 MiB of the card free, and 234 MiB on
    3.6.0.40), and it left the model loaded at the window it was loaded at before."
  - The evidence: The sitting on 3.6.0.42's tag (`sitting_2026-12-25/H`) and a real run of the same part on an
    installed 3.6.0.43 at its tag: Use in Halo pressed in the page changed the model's window from 98,304 to the
    sweep's pick, 81,920, and the worker's first request sent 81,920 (Halo's traffic record), as did
    `halo_job_result`'s window. The pick came from the sweep of 2026-12-23, made on 3.6.0.40; no sweep ran in either of
    those two runs. Corrected again 2026-12-26, before the tag, by a record that no reading before the tag had been
    given: one sweep was made on an installed 3.6.0.43 at its tag on 2026-12-25, after that release's hand-out sitting
    (`halo local bench --host local --sweep <model> --again --yes`, typed by a script in a rehearsal of the gate's
    sweep part, exit 0). Its own lines name two windows wholly on the card (98,304 with 307 MiB free, 114,688 with 175
    MiB free), the pick 98,304 ("the next step left 175 MiB free on the card (under 300)") and `left local as it found
    it: <model> back at 98,304, as it was`; `ollama ps` listed the model at 98,304 before and after it. The model is
    the one swept on 2026-12-23 on an installed 3.6.0.40 (the same name and id in `ollama ps`), whose kept sweep named
    81,920 with 454 MiB free and 98,304 with 234 MiB free. No Use in Halo and no hand-out had followed it when this was
    written (2026-12-26, before the tag): Halo's own record of changes held no change made after it, and its traffic
    record held one call on that host after it, a `halo -p` session of that day. The sentence had said that no sweep
    ran on an installed 3.6.0.43, which held for that release's hand-out sitting and not for the release.
  - Corrected 2026-12-25, in 3.6.0.44.
  - Corrected again 2026-12-26, in 3.6.0.45: the date above is the day the entry was first written, under the place
    `docs/KNOWN-LIMITS.md:361-364`. On 2026-12-26, before 3.6.0.44's tag, its place was renamed
    `docs/KNOWN-LIMITS.md:362-364` and its part on the sweep made on an installed 3.6.0.43 was written; by the rule of
    this section's head those parts are dated 2026-12-26.
- **`docs/KNOWN-LIMITS.md:399`**
  - Was: the section "Local models and the Steward" without this limit.
  - Now: added after this line, nothing removed: "**The fit meter's level is that arithmetic's answer, not a
    measurement**, and it does not read a window sweep. On an installed 3.6.0.43 `halo local models` said `spill` for
    one Qwen 4 model at 98,304 and at 81,920, where the model's kept sweep then (made on 3.6.0.40) said both windows
    were wholly on the card (234 and 454 MiB free) and Ollama listed it, loaded at 98,304, as `100% GPU`."
  - The evidence: on an installed 3.6.0.43 at its tag, `halo local models --host local` printed `fit spill` for one
    Qwen 4 model at window 98,304 and, after Studio's Use in Halo, at 81,920; `halo local bench --sweep` printed that
    model's kept sweep ("81,920: on the card, 454 MiB free", "98,304: on the card, 234 MiB free"), and `ollama ps`
    listed it at 98304 as `100% GPU`. Read in the code: `halo_harness/providers/fit_meter.py` reads no sweep. Written
    again 2026-12-26, after a check of the correction for `docs/KNOWN-LIMITS.md:362-364` before the tag: the sentence
    had said that the kept sweep "says" so, and the sweep made on an installed 3.6.0.43 on 2026-12-25 replaced that
    kept sweep (it holds 98,304 with 307 MiB free and 114,688 with 175 MiB free since). The sentence now says what the
    kept sweep said then.
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/KNOWN-LIMITS.md:416-420`**
  - Was: "Linux: the real runs were made on one Linux VM, none by a person: the documented one-line installer from
    nothing, a short session and a session ended hard, on 3.6.0.33, 3.6.0.34, 3.6.0.39 and 3.6.0.40; on 3.6.0.40's
    version commit, an install from git taken back to 3.6.0.39 and forward again with `halo update --to`, and the same
    on 3.6.0.41's version commit (an install from git with uv, in a new home, taken back to 3.6.0.40 and forward
    again); and the runs of 3.6.0.39's changes named above (the click with XFCE's Thunar, `--to` and the put-back with
    uv)."
  - Now: "Linux: the real runs were made on one Linux VM, none by a person: the documented one-line installer from
    nothing, a short session and a session ended hard, on 3.6.0.33, 3.6.0.34, 3.6.0.39, 3.6.0.40, 3.6.0.42's tag and
    3.6.0.43's tag; on 3.6.0.40's version commit, an install from git taken back to 3.6.0.39 and forward again with
    `halo update --to`, and the same on the version commits of 3.6.0.41, 3.6.0.42 and 3.6.0.43 (each an install from
    git with uv, in a new home, taken back to the release before it and forward again); and the runs of 3.6.0.39's
    changes named above (the click with XFCE's Thunar, `--to` and the put-back with uv)."
  - The evidence: On 3.6.0.42's tag and on 3.6.0.43's tag, the Linux VM ran the documented install from nothing with a
    short `halo -p` session (whole script exit 0) and a `halo -p` session ended hard with `kill -9` (`rc3642` for the
    first; the same runs on 3.6.0.43's tag). The VM's logs of the going back (`show_going_back.log`, of the kind the
    line already names for 3.6.0.41): on 3.6.0.42's version commit 9e494e4, an install from git with uv in a fresh
    home, `halo update --to v3.6.0.41` (exit 0), `doctor --config` (exit 0) and forward again (exit 0), made before its
    tag; on 3.6.0.43's version commit 67b36c2, the same with `--to v3.6.0.42` (exit 0, `halo 3.6.0.42 (9e494e4,
    v3.6.0.42)`), `doctor --config` 0 findings (exit 0) and forward again (exit 0, `halo 3.6.0.43 (67b36c2, ...)`).
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/KNOWN-LIMITS.md:422-424`**
  - Was: "The documented one-line installer has been run from nothing on Linux and once on Windows: on Linux on the
    four releases above, on Windows on 3.6.0.40 (in a scratch home on an existing account, with Python and Git already
    on its PATH); never on macOS, and not on this release."
  - Now: "The documented one-line installer has been run from nothing on Linux and on Windows: on Linux on the six
    releases above, on Windows on 3.6.0.40, on 3.6.0.42's tag and twice on 3.6.0.43's tag (each in a scratch home on an
    existing account, with Python and Git already on its PATH); never on macOS, and not on this release."
  - The evidence: "Once on Windows" was false at 3.6.0.43's tag: the documented Windows line had also run from nothing
    on 3.6.0.42's tag, in a scratch Windows profile on an existing account (`sitting_2026-12-25/W`). On 3.6.0.43's tag
    it ran twice more the same way, each printing `halo 3.6.0.43 (67b36c2, v3.6.0.43)`. "The six releases above" are
    the Linux line's (corrected beside it). The evidence of the Linux runs is as for `docs/KNOWN-LIMITS.md:416-421`.
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/KNOWN-LIMITS.md:460-462`**
  - Was: "On Windows: graceful ends, and the bridge ended hard while a hand-out's worker ran (3.6.0.40). On Linux: a
    `halo -p` session ended hard (`kill -9`) while a command it ran was still running (3.6.0.33, 3.6.0.34, 3.6.0.39 and
    3.6.0.40)."
  - Now: "On Windows: graceful ends, and the bridge ended hard while a hand-out's worker ran (3.6.0.40; the bridge's
    hard end again on an installed copy of 3.6.0.42's tag and of 3.6.0.43's tag). On Linux: a `halo -p` session ended
    hard (`kill -9`) while a command it ran was still running (3.6.0.33, 3.6.0.34, 3.6.0.39, 3.6.0.40, 3.6.0.42's tag
    and 3.6.0.43's tag)."
  - The evidence: On Linux, on 3.6.0.42's tag (`rc3642`) and on 3.6.0.43's tag: `kill -9` of the `halo -p` session's
    own process while its `sleep 300` ran; two seconds later none of its processes was alive, and `halo ps` said "no
    process of Halo is running for this home". On Windows, the gate's sitting on an installed 3.6.0.42
    (`sitting_2026-12-25`, its hand-out part) and on an installed 3.6.0.43: the bridge ended with `Stop-Process -Force`
    while the worker's row read running, and every recorded process of it was gone at the next reading (`halo ps`
    listed none of the bridge's).
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/KNOWN-LIMITS.md:469-472`**
  - Was: "It asks in plan mode for a write plan mode would refuse; it is skipped in bypassPermissions; a run with no
    one to ask (`-p`, a workflow) is refused the call; a path ask rule matches at any depth (`Edit(src/**)` also
    matches `pkg/src/...`); a helper already running keeps the rules it started with."
  - Now: "It asks in plan mode for a write plan mode would refuse; it is skipped in bypassPermissions; a run with no
    one to ask (`-p`, a workflow) is refused the call (in a workflow run from Studio's Run it, a `PermissionRequest`
    hook of yours is asked first); a path ask rule matches at any depth (`Edit(src/**)` also matches `pkg/src/...`); a
    helper already running keeps the rules it started with."
  - The evidence: `halo_harness/permissions.py`, `_resolve_ask` (a refusal only in print mode);
    `halo_harness/agent/loop.py`, the ask path (about lines 6736-6769). Read in the code, not run.
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/KNOWN-LIMITS.md:481-484`**
  - Was: "Studio's launch token stays out of error lines in tests with stand-ins, and in one real failed page open on
    each of 3.6.0.33, 3.6.0.34, 3.6.0.39 and 3.6.0.40 (each on Windows: `halo studio --no-open`, then its stop, then a
    page open in Halo's own browser, which was refused): each error line left the rest of the address out, and a search
    of each run's saved output found no token."
  - Now: "Studio's launch token stays out of error lines in tests with stand-ins, and in one real failed page open on
    each of 3.6.0.33, 3.6.0.34, 3.6.0.39 and 3.6.0.40 (each on Windows: `halo studio --no-open`, then its stop, then a
    page open in Halo's own browser, which was refused), and in one more each, made the same way, on 3.6.0.42's tag and
    on 3.6.0.43's tag: each error line left the rest of the address out, and a search of each run's saved output found
    no token."
  - The evidence: On 3.6.0.42's tag (`rc3642`) and on 3.6.0.43's tag the same check ran on Windows: `halo studio
    --no-open`, `halo studio --stop`, then Halo's own headless browser asked to open the closed address. Each error
    line read "(the rest of the address is left out of this line)", the error text held the token 0 times before its
    masking, and the search of the run's Halo home, scratch folder, browser profile and the driver's own output found 0
    hits (the token is in `--no-open`'s own output only, by design, and that file was not kept).
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/MODELS-cards.md:76`**
  - Was: "The fit meter" ended at this line; its table says `spill` means part of the model runs on the CPU, as a fact.
  - Now: added after this line, nothing removed: "The level is that arithmetic's answer, not a measurement, and it does
    not read a window sweep: it can say `spill` for a model that runs wholly on the card
    ([KNOWN-LIMITS.md](KNOWN-LIMITS.md#local-models-and-the-steward))."
  - The evidence: as for `docs/KNOWN-LIMITS.md:399`.
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/PLANNER.md:132-133`**
  - Was: "Tested on stand-ins (the tests' scripted planner, through Studio's routes), not yet in a real run."
  - Now: "Tested on stand-ins (the tests' scripted planner, through Studio's routes), and seen in five real plans on
    3.6.0.43's tag (on Windows, driven by a script): round 1's first who-question was answered with your own words in
    two (the planner called through Studio's routes) and with a pick in three (in Studio's page), and each answer
    filled "Who it is for". A You decide answer that fills it has not been seen in a real run."
  - The evidence: As for `CHANGELOG.md:70-71` (the five plans and their records of the talk). The plan's readers are
    named with what they are: two calls, one after the other, on the plan's own model
    (`halo_harness/crew/plan_review.py`), a second assessment, not independent evidence.
  - Corrected 2026-12-25, in 3.6.0.44.
  - Corrected again 2026-12-26, in 3.6.0.45: the entry quotes only one of the two sentences of this paragraph that
    3.6.0.44 changed. The other (lines 131-132) was: "The answer's own line in the record of the talk keeps those words
    (`for_whom`); a later reply of the planner may reword them, and the plan's readers never change them." It is now:
    "The answer's own line in the record of the talk keeps those words (`for_whom`); a later reply of the planner may
    reword them, and the plan's readers (two calls on the plan's own model) never change them."
- **`docs/PLANNER.md:183-186`**
  - Was: "... a coder that asks before commands has each command it would be asked about refused in a run (a Bash
    command that only reads still runs) unless you tick it on Run it's form for that run (...)."
  - Now: "... a coder that asks before commands has each command it would be asked about refused in a run where nobody
    can answer (a Bash command that only reads still runs) unless you tick it on Run it's form for that run (...)."
  - The evidence: `halo_harness/agent/loop.py`, the ask path (about lines 6736-6769): a `PermissionRequest` hook is
    asked before the refusal in a Studio run. Read in the code, not run. The linked section says when nobody can
    answer.
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/ROLES.md:37-39`**
  - Was: "Since 3.6.0.42 an `auto` or `measured` pick never chooses a free OpenRouter model from the catalog (a `:free`
    variant, or OpenRouter's free router `or:openrouter/free`), and the one-line reason says when one would have been
    the pick; ..."
  - Now: "Since 3.6.0.42 an `auto` or `measured` pick never chooses a free OpenRouter model from the catalog (a `:free`
    variant, or an OpenRouter row whose price is stated as zero, such as OpenRouter's free router
    `or:openrouter/free`), and the one-line reason says when one would have been the pick; ..."
  - The evidence: `halo_harness/models_auto.py` `is_free_openrouter`: an `or:` row that is not local is free when its
    ref ends `:free` or its blended price is 0 (`halo_harness/capabilities_strengths.py` `blended_price`);
    `_candidates` leaves every such row out. The rest of the paragraph is only reflowed.
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/STUDIO-sections.md:54`**
  - Was: the Feed's entry said its lines "land in one column in the order they happen", and nothing of a line the page
    writes from the list of agents.
  - Now: added after that sentence, nothing removed: "A line the page writes from the list of agents (an agent started,
    an agent ended, a workflow run's end words) carries the moment that list gives for it and stands at that moment in
    the column (3.6.0.44; with no such moment it is stamped as it is written and goes last). So after a run whose
    helpers started, and which ended, while another section showed, each `SPAWN` row stands where its helper started
    and the run's end words stand under them, at the run's own end (a line that comes later than that end, main's next
    words say, still stands below it). Before, each such helper landed as a `SPAWN` row stamped with the moment Session
    was shown again, under the run's end line: seen in a real run from Studio on 3.6.0.43's tag. The new order is
    tested in headless Chrome on Linux with a stand-in. In three real runs of 3.6.0.44's code before its tag, each
    started by a press of Run it in Studio's page (`sitting_2026-12-26/A` of `pre3644`, `pre3644b` and `pre3644c`: on
    Windows, on cloud models, driven by a script), the run ended while Agents → 4 · Live showed, and every helper of
    the run started while it showed but the first (in the third run, the first two), which started before that view was
    opened; back on Session the Feed's last two rows were the run's end line and, under it, the line that names each
    check's answer an assessment. In the first none of the Feed's last twelve rows was a `SPAWN` row; in the second and
    in the third one was, the row of the last check's tester, which the page wrote last of all its rows and which stood
    at its own moment, above the run's end line. On the tag itself it is not yet run."
  - The evidence: the gate's third Part 4 on 3.6.0.43's tag, a real run started by a press of Run it: its first helper
    started at 20:20:53, before Session was first shown; while Agents showed again, the other helpers started (20:21:30
    to 20:25:49) and the run ended; when Session was shown again the Feed's last rows were `SPAWN` rows for those
    helpers, each stamped 20:26:12, under the run's end line. 3.6.0.44:
    `halo_harness/studio/ui/src/routes/shared/liveTree.ts` gives such a line the row's own time and `liveFeed.ts`
    beside it places it by that time (`tests/test_studio_session_live.py`, in headless Chrome on Linux). In three real
    runs of 3.6.0.44's code before its tag, each started by a press of Run it in Studio's page (`sitting_2026-12-26/A`
    of `pre3644`, `pre3644b` and `pre3644c`: on Windows, on cloud models, driven by a script), the run ended while
    Agents → 4 · Live showed, and every helper of the run started while it showed but the first (in the third run, the
    first two), which started before that view was opened; back on Session the Feed's last two rows were the run's end
    line and, under it, the line that names each check's answer an assessment. In the first none of the Feed's last
    twelve rows was a `SPAWN` row; in the second and in the third one was, the row of the last check's tester, which
    the page wrote last of all its rows and which stood at its own moment, above the run's end line. The first two were
    made before the rule for lines of one and the same time was added, the third with it. Corrected again 2026-12-26,
    after a second reading before the tag: in each of those three runs the first helper (in the third, the first two)
    started before Agents → 4 · Live was opened, as the first did in the run on 3.6.0.43's tag, and the sentence now
    says so.
  - Corrected 2026-12-25, in 3.6.0.44.
  - Corrected again 2026-12-26, in 3.6.0.45: the place is `docs/STUDIO-sections.md:53-54` as of tag `v3.6.0.43`: the
    quoted words "land in one column in the order they happen" begin on line 53 and end on line 54.
- **`docs/STUDIO-workflows.md:115-116`**
  - Was: "and the last line of the workflow's own lane in the Feed): `ran to its end · task: not known · verified: none
    (its check could not run: 4 commands refused) · not a success`."
  - Now: "and the run's end line in the workflow's own lane in the Feed): `ran to its end · task: not known · verified:
    none (a check could not run) · not a success`. The words name classes and hold no count (3.6.0.44): the counts are
    on the line under them (`commands that ran: 0 · refused: 4 (4 blocking, 0 recovered)`) and on each step's own line.
    In the Feed the run's end line is the last line of the workflow's lane, or the last but one when the line that
    names each check's answer an assessment stands under it (see below)."
  - The evidence: 3.6.0.44 changes the run's own words: how it is known is a class with no count
    (`halo_harness/crew/run_truth.py`; `tests/test_step_runner.py`), and a run a session makes carries the receipt's
    assessment line, which the Feed draws under the run's end line (`tests/test_crew_flow_api.py`, and
    `tests/test_studio_session_live.py` in headless Chrome on Linux). The counts were what made two runs that ended
    alike read differently: two real runs of `bug-fix` on 3.6.0.43's tag, each with its task not known, said `2 checks
    could not run: 30 commands refused` (from a terminal) and `2 checks could not run: 19 commands refused` (from
    Studio). Real runs of 3.6.0.44's code before its tag are kept as `pre3644` and `pre3644b` (on Windows, driven by a
    script): `pre3644/A` (from a terminal) and `pre3644/SB` (from Studio), both without consent and on one cloud model,
    ended with the same words, `ran to its end · task: not known · verified: none (a check could not run) · not a
    success`, with 42 and 39 refused calls.
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/STUDIO-workflows.md:141-144`**
  - Was: "both hold: the agent that answered the check has a refused command that stays blocking anywhere in the step
    (in any round), and no command of that agent ran to its end in the round that decided the step (one that only reads
    does not count). Its answer then rests on nothing it could run: how that is known reads `none (its check could not
    run: N commands refused)`, N being that agent's blocking refused commands in the step, whatever the answer was."
  - Now: "both hold: the agent that answered the check has a refused command anywhere in the step (in any round) that
    no later command of it recovered (by the rule of kinds, below), and no command of that agent ran to its end in the
    round that decided the step (one that only reads does not count). Its answer then rests on nothing it could run,
    whatever the answer was. The step's own line then reads `task: not known, none (its check could not run: N commands
    refused)`, N being that agent's refused commands in the step, and the run's words read `verified: none (a check
    could not run)`, the same words for one such step or several and for any N (3.6.0.44; before, the run's words
    carried the counts: `none (its check could not run: N commands refused)`, or `none (K checks could not run: N
    commands refused)` for K such steps, so two runs that ended alike read differently there: two real runs of one
    workflow on 3.6.0.43's tag, each with its task not known, said `30 commands refused` and `19 commands refused`).
    The run's new words are tested on stand-ins; two real runs of `bug-fix` on 3.6.0.44's code before its tag, without
    consent, both read `task: not known · verified: none (a check could not run)`, with 42 and 39 refused calls
    (`pre3644/A` from a terminal, `pre3644/SB` from Studio). On the tag itself they are not yet run."
  - The evidence: as for `docs/STUDIO-workflows.md:115-116`. "That stays blocking" named the listing, which since
    3.6.0.44 calls every refusal of such a run blocking; what decides the step is still the rule of kinds
    (`run_truth.settle`), so the sentence now names that rule. The step's own line keeps its count (`step_known`); the
    run's words (`known_words`) hold none.
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/STUDIO-workflows.md:166`**
  - Was: "These words are tested on stand-ins; no real run has printed them yet."
  - Now: "These words are tested on stand-ins. In real runs on 3.6.0.43's tag, from a terminal (`halo workflows run`,
    on Windows, driven by a script), the receipt printed the one-model line, the line for agents on 2 models (one run,
    of a workflow made from a plan) and the first two forms of a step's words; no real run has printed the third form
    yet."
  - The evidence: Real runs on 3.6.0.43's tag, `halo workflows run` on a Windows PC, driven by a script: the receipts
    of the shipped `bug-fix` runs print the one-model line and "tester ran on the same model as coder, whose work it
    checked" and "tester checked its own work"; the receipt of a workflow made from a plan whose agents ran on two
    models prints "the agents of this run ran on 2 models: ..." and "coder checked its own work". No receipt printed
    "... checked its own work and ran on the same model as ...". The code: `halo_harness/crew/run_truth.py`
    (`models_line`, `checked_work`).
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/STUDIO-workflows.md:166`**
  - Was: the section "One model is one assessment" ended at this line, and no page said where Studio shows the
    receipt's assessment line.
  - Now: added after this line, nothing removed: "**In Studio that line stands with the run's end words** (3.6.0.44). A
    run a session makes on the step runner (from Run it, or by the Workflow tool) now carries the line that names each
    check's answer an assessment where Studio shows the run's end: in the Feed it is the line under the run's end line
    (shortened to 260 characters unless **Full output** is on), and the head of the Feed of Agents → 4 · Live says it
    whole under its first line while that Feed shows the run alone (a click on the run's name in one of its rows; on
    Auto not a click on the run's member). Run it's notification at the run's end is the whole receipt (its first line
    and each line `halo workflows run` prints under it, down to what the workflow handed back), and the run's record
    keeps the line (`assessment`) and the receipt's lines (`receipt`). When no such line is due (no model is known, or
    the agents ran on more than one model and no check was answered yes or no), none is drawn. Tested on stand-ins: the
    record, the run's node and the notification in a test of a session's run, the Feed's two lines in headless Chrome
    on Linux; no test holds the head's line. Six real runs of 3.6.0.44's code before its tag kept the line and the
    receipt's lines in the run's record and showed the run's end line and that line as the Feed's last two rows; two of
    them showed the head's line, and Run it's notification was not looked at
    ([KNOWN-LIMITS.md](KNOWN-LIMITS.md#not-run-for-real-for-this-release)). On the tag itself it is not yet run."
  - The evidence: the gate's third Part 4 on 3.6.0.43's tag, a real run started by a press of Run it: the receipt row
    the session kept held no assessment line under any key, and the page drew the run's end words without it, though
    the same receipt printed in a terminal carries the line. 3.6.0.44: `halo_harness/crew/runner_session.py` (the
    record's `assessment` and `receipt`, and the run's node, `square.assessment`), `halo_harness/crew/flow_run.py` (Run
    it's end notification is the whole receipt), and in Studio's page `routes/shared/liveTree.ts` (the Feed's line) and
    `routes/crew/map/BoxHead.tsx` (the head's line); `tests/test_crew_flow_api.py` holds the record, the node and the
    notification, `tests/test_studio_session_live.py` the Feed's two lines in headless Chrome on Linux, and no test
    holds the head's line. In six real runs from Studio on 3.6.0.44's code before its tag (`pre3644`, `pre3644b` and
    `pre3644c`, on Windows, driven by a script: `SA` twice and `SB`, each on one cloud model and started through the
    route Run it calls, and `sitting_2026-12-26/A` three times, twice on two cloud models and once on one, started by a
    press of Run it in Studio's page) the session's record of the run held the line and the receipt's lines, and the
    Feed's last two rows were the run's end line and that line, cut at 260 characters in the first two runs started by
    a press (the line was 410 and 564 characters long) and whole in the third (157 characters). The head's line was
    read in two of them (`pre3644b/sitting_2026-12-26/A` and `pre3644c/sitting_2026-12-26/A`), each time word for word
    the record's line.
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/STUDIO-workflows.md:180`**
  - Was: the rule of kinds ended at this line ("Recovered ones are listed and change nothing."), and it spoke in every
    run.
  - Now: added after this line, nothing removed: "**Nothing is called recovered in a run that did not do its task**
    (3.6.0.44). When a run ends with its task `not met` or `not known`, every refused call of the run is listed as
    blocking, in the run's counts and under each step (`refused: 47 (47 blocking, 0 recovered)`): nothing shows that a
    later call made good a refused one when the task was not done. "Recovered" is said only in a run whose task is met
    or that has no check, where one refusal that stays blocking is what makes the run not a success. Each step's
    outcome is decided first, by the rule of kinds above, and this listing changes no step's outcome, not the run's,
    not whether it is a success and not its exit code (2 when it ran to its end, 1 when it did not, either way). A step
    whose check could not run then counts every refused command of the agent that answered it. While a run still runs,
    the frame of a step that has ended holds its refusals as the rule of kinds gave them; at the run's end such a
    step's frame is sent again with the list as it stands (the Try it record keeps the later one). Before 3.6.0.44 the
    rule of kinds also spoke in these runs: a real run on 3.6.0.43's tag whose two checks could not run read `refused:
    47 (45 blocking, 2 recovered)`: two refused Globs of its tester, because a later Glob of that agent ran in the
    step. The new listing is tested on stand-ins; `pre3644/A` and `pre3644/SB`, named above, read `refused: 42 (42
    blocking, 0 recovered)` and `refused: 39 (39 blocking, 0 recovered)`. On the tag itself it is not yet run."
  - The evidence: a real run of `bug-fix` from a terminal on 3.6.0.43's tag, without consent, whose two checks could
    not run (exit 2): its receipt said `commands that ran: 7 · refused: 47 (45 blocking, 2 recovered)`; the two were
    Globs of its tester, called recovered because a later Glob of that agent ran in the step. 3.6.0.44:
    `halo_harness/crew/run_truth.py` (`_none_recovered`) and `halo_harness/crew/runner.py` (a changed step's frame is
    sent again before the end frame); `tests/test_step_runner.py` holds the listing, a met run that keeps "recovered",
    the recount and the frames. In two real runs of 3.6.0.44's code before its tag, without consent, the receipt read
    `refused: 42 (42 blocking, 0 recovered)` (`pre3644/A`, from a terminal) and `refused: 39 (39 blocking, 0
    recovered)` (`pre3644/SB`, from Studio).
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/STUDIO-workflows.md:186-189`**
  - Was: "One that names a shell or helper of the session, running or ended, is asked about as before, so where nobody
    can answer it is refused and listed, and it blocks unless a later TaskStop in its step was carried out (one the
    tool answered with its own error, as it answers one that names nothing, does not count)."
  - Now: "One that names a helper of the session, running or ended, is asked about as before, so where nobody can
    answer it is refused and listed, and it blocks unless a later TaskStop in its step was carried out (one the tool
    answered with its own error, as it answers one that names nothing, does not count). So was one that names a
    background shell of the session until 3.6.0.44: since then it is not asked about where one that names nothing
    running is not, and it runs: a shell still running is stopped (tested on stand-ins; on the tag itself not yet run:
    [ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md#a-taskstop-that-names-a-background-shell-36044))."
  - The evidence: as for `docs/ARCHITECTURE-permissions.md:223-224`. The page says the new rule in this one sentence
    and points to the permissions page for the rest: as a part of the Studio page it may hold at most 400 lines
    (`tests/test_docs_map.py`).
  - Corrected 2026-12-26, in 3.6.0.44.
- **`docs/STUDIO-workflows.md:191-192`**
  - Was: "The new rule is tested on stand-ins, not yet in a real run; where it holds is in
    ARCHITECTURE-permissions.md."
  - Now: "The rule for one that names nothing running is tested on stand-ins, and in two real runs on 3.6.0.43's tag
    (one from a terminal, one from a press of Run it in Studio's page) such calls ran, each answered with the tool's
    own error, and none was listed as refused; the calls, and where the rule holds, are in
    [ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md#a-taskstop-that-names-nothing-running-36043)."
  - The evidence: A real run on 3.6.0.43's tag: a workflow made from a plan, `halo workflows run` on a Windows PC,
    driven by a script; the coder's and the tester's own records hold five TaskStop calls (`None`, `done` three times,
    `T1`), each answered "Unknown shell_id/task_id '...'. Known background shells: (none)"; the receipt lists no
    refused call; exit 0. The code: `halo_harness/agent/policy_gate.py` `_stops_nothing`. Written 2026-12-26: the
    gate's first Part 4 on 3.6.0.43's tag (a press of Run it in Studio's page, with consent for the coder and the
    tester) is on record too: the Feed's last rows, kept as text, show two TaskStop calls of its coder that named
    nothing running (`complete`, `final`), each answered "Unknown shell_id/task_id ...", and its receipt lists no
    refused call.
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/STUDIO-workflows.md:215-221`**
  - Was: "An agent whose careful setting asks before commands cannot be asked during a run: nobody can answer, so each
    command it would be asked about is refused. A Bash command that only reads (`git status`, `ls`, `cat`) is not asked
    about: every mode allows it, so it runs without consent, and it can read files outside the run's folder. Your rules
    still hold for it (a deny or ask rule for the command, a Read rule for a path Halo can read in it). Nor is a
    TaskStop that names nothing running asked about where nobody can answer (3.6.0.43): it runs without consent and
    stops nothing; one that names a shell or helper of the session is still asked about, so it is refused, and consent
    does not lift it, as it is no command (...)."
  - Now: "An agent whose careful setting asks before commands cannot ask you during a run, so each command it would be
    asked about is refused where nobody can answer: where no `PermissionRequest` hook in your own settings answers it.
    In a run from Studio's Run it such a hook is asked first, and an allow or a deny from it decides the call (read in
    the code, not run); `halo workflows run` refuses the call before any hook. A Bash command that only reads (`git
    status`, `ls`, `cat`) is not asked about: every mode allows it, so it runs without consent, and it can read files
    outside the run's folder. A command with a redirect (`2>/dev/null` too), a `$(...)`, a backquote or a path before
    the program's name is not read as one that only reads, so it is asked about: in Studio runs on 3.6.0.43's tag such
    reads of an agent without consent were refused. Your rules still hold for a command that only reads (a deny or ask
    rule for the command, a Read rule for a path Halo can read in it). Nor is a TaskStop that names nothing running
    (3.6.0.43) or a background shell of the session (3.6.0.44) asked about in `halo workflows run`, or in a run from
    Studio's Run it whose settings hold no `PermissionRequest` hook for any tool: where its mode would ask, it runs
    without consent. One that names a helper of the session is still asked about, so where nobody can answer it is
    refused, and consent does not lift it (...)."
  - The evidence: The hook: `halo_harness/agent/loop.py`, the ask path (about lines 6736-6769), a step agent's hooks
    (`halo_harness/agent/subagent.py`, about 803-835), print mode's refusal before any hook
    (`halo_harness/permissions.py`, `_resolve_ask` and the mode table's print-mode branch); read in the code, not run.
    The read with a redirect: `halo_harness/permissions.py`, `is_read_only_bash_segment` returns false for a segment
    holding `>`, `<`, `$(` or a backquote, or whose program is named with a path. Real runs on 3.6.0.43's tag: in
    Studio runs of the `bug-fix` workflow, a tester's reads ending `cat test_app.py 2>/dev/null` were refused as the
    mode's ask while the coder's same reads without the redirect ran. Corrected again 2026-12-26, before the tag: a
    TaskStop that names nothing running is not asked about in `halo workflows run`, and in a run from Studio's Run it
    only where the settings hold no `PermissionRequest` hook for any tool (`halo_harness/agent/policy_gate.py`,
    `_nobody_answers`). The sentence also says what 3.6.0.44 changes for a TaskStop that names a background shell (the
    entry for `docs/ARCHITECTURE-permissions.md:223-224`). Corrected again 2026-12-26, after a second reading before
    the tag: the sentence now names the mode's part (`plan` and `dontAsk` refuse a TaskStop; `default` and
    `acceptEdits` would ask: `halo_harness/permissions.py`, the mode table's row `other`).
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/STUDIO-workflows.md:231-238`**
  - Was: "What it never allows: a call a deny rule refuses, a call an ask rule of yours names (asked, so refused), ...
    It never gives a wider mode: an agent that asks before changes is still asked before its Edit and Write calls, so
    those are refused."
  - Now: "What it never allows: a call a deny rule refuses, a call an ask rule of yours names (asked, so refused where
    nobody can answer), ... It never gives a wider mode: an agent that asks before changes is still asked before its
    Edit and Write calls, so where nobody can answer those are refused."
  - The evidence: An ask rule's ask and the mode's ask about an Edit or Write are both asks outside print mode
    (`halo_harness/permissions.py`, `_resolve_ask`, and the mode table), and `halo_harness/agent/loop.py` (the ask
    path, about lines 6736-6769) asks a `PermissionRequest` hook before it refuses; read in the code, not run. 'Where
    nobody can answer' is defined in the paragraph above.
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/STUDIO-workflows.md:240-241`**
  - Was: "A command under consent can itself change files, so a refused Edit does not mean the file stayed as it was: a
    command of the same run may have made that change."
  - Now: added after it, nothing removed: "Nor does a refused command mean its work was not done: a deny or ask rule on
    a program's name refuses the commands in which Halo can read that name, and a command that runs can do the same
    work by a route the rule does not see ([KNOWN-LIMITS.md](KNOWN-LIMITS.md#workflows-and-their-runs))."
  - The evidence: as for `docs/KNOWN-LIMITS.md:127`.
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/STUDIO-workflows.md:246-247`**
  - Was: "Each of the five was seen on 3.6.0.39 and again on 3.6.0.40 (on Windows, on one cloud model), and each but
    the ask rule's on 3.6.0.33 and 3.6.0.34 too (that one on 3.6.0.35)."
  - Now: added after it, nothing removed: "All five were seen again on 3.6.0.42's tag (on two cloud models) and on
    3.6.0.43's tag (on one), where under the deny rule on `python` a consented command then ran the same tests by the
    program's full path (the limit above). In two real runs of 3.6.0.44's code before its tag (`pre3644/D`,
    `pre3644b/D`) the tests ran as `conda run -n base python -m unittest` (the first, where the full path was refused
    as well in both shells) and as `pytest` and `uv run pytest` (the second): each a tool that starts the program,
    which a rule on its name does not see."
  - The evidence: real runs on 3.6.0.42's tag (`rc3642` C, D, E, K and N, on Windows, on two cloud models) and the
    record of the gate's runs on 3.6.0.43's tag (the same five cases, on one cloud model); for the deny rule's run, the
    entry for `docs/KNOWN-LIMITS.md:127`.
  - Corrected 2026-12-25, in 3.6.0.44.
- **`docs/STUDIO-workflows.md:265-268`**
  - Was: "A home with no `permission_mode` runs its sessions in `default`, and there a run refuses its agents' changes
    and every command they would be asked about (an agent never runs in a wider mode than its session; a Bash command
    that only reads still runs); consent lifts only the named agents' commands, and your own `permission_mode` setting
    decides about their Edit and Write calls."
  - Now: "A home with no `permission_mode` runs its sessions in `default`, and there, where nobody can answer, a run
    refuses its agents' changes and every command they would be asked about (an agent never runs in a wider mode than
    its session; a Bash command that only reads still runs); consent lifts only the named agents' commands, and your
    own `permission_mode` setting decides about their Edit and Write calls."
  - The evidence: `halo_harness/agent/loop.py`, the ask path (about lines 6736-6769): a `PermissionRequest` hook of the
    person's settings is asked before an ask is refused in a Studio run; `halo_harness/agent/subagent.py` (about
    803-835) gives a step agent the session's hooks. Read in the code, not run.
  - Corrected 2026-12-25, in 3.6.0.44.

### The released notes

Each line below is unchanged in [CHANGELOG.md](../CHANGELOG.md), and in the packaged copy while its version is among
the 12 newest; the correction is added under its paragraph.

- **`CHANGELOG.md:18-22`** (3.6.0.43)
  - Was, and stays: "All three changes are shown with stand-ins (tests), not in a real run. The pages are corrected in
    37 places, a line Halo prints and a comment of a test once each, and eleven places of released notes have a dated
    correction line under them, where a reading of 3.6.0.42's tag or of this version's pages found them saying more or
    less than the record or the code, each with an entry in ... (Docs, below)."
  - Added: "Correction (2026-12-25, in 3.6.0.44): each of the three was since seen in real runs on 3.6.0.43's tag (on
    Windows, driven by a script). In one run from a terminal five TaskStop calls that named nothing running ran, and in
    one from Studio's Run it the Feed's last rows show two, each answered with the tool's own error, and none was
    listed as refused. Receipts printed in a terminal named each check's answer an assessment, with the agents on one
    model and, in one run, on 2 models, and a step's line said "coder checked its own work" or "tester ran on the same
    model as coder, whose work it checked". In five real plans your answer to round 1's first who-question filled "Who
    it is for": your own words in two, a pick in Studio's page in three. Correction (2026-12-25, in 3.6.0.44): not
    every place that reading found. Two that it found as wording points stood at this tag: `docs/ROLES.md` named a
    `:free` variant and the free router as the free OpenRouter models left out, where every OpenRouter row whose price
    is stated as zero is left out, and the limits page called the pick for an agent with no `needs` a paid model, where
    a local model or another provider's free row can be it. 3.6.0.44 corrects both, each with its entry in
    `docs/CORRECTIONS.md`."
  - The evidence: Real runs on 3.6.0.43's tag, on a Windows PC, driven by a script. In a workflow made from a plan and
    run with `halo workflows run`, the coder's and tester's own records hold five TaskStop calls naming nothing running
    (`None`, `done` three times, `T1`). Each was answered "Unknown shell_id/task_id ... Known background shells:
    (none)", the receipt lists no refused call, and the run exited 0. That run's receipt printed "the agents of this
    run ran on 2 models: each check's answer is an assessment by the agent that gave it (...)". The receipts of the
    terminal runs of `bug-fix` printed the one-model line and the step words "tester ran on the same model as coder,
    whose work it checked" and "tester checked its own work". In two plans made through Studio's routes by a script, an
    answer in your own words filled `for_whom`. In three plans made in Studio's page by a script, a pick did. Each
    answer's line in the record of the talk holds `for_whom`. For the second paragraph: `halo_harness/models_auto.py`
    `is_free_openrouter`; `halo_harness/capabilities_strengths.py` `blended_price` (a local row is priced 0). Written
    2026-12-26: the gate's first Part 4 on 3.6.0.43's tag (a press of Run it in Studio's page, with consent for the
    coder and the tester) is on record too: the Feed's last rows, kept as text, show two TaskStop calls of its coder
    that named nothing running (`complete`, `final`), each answered "Unknown shell_id/task_id ...", and its receipt
    lists no refused call.
  - Corrected 2026-12-25, in 3.6.0.44.
- **`CHANGELOG.md:48`** (3.6.0.43)
  - Was, and stays: "Shown with stand-ins (tests), not in a real run."
  - Added: "Correction (2026-12-25, in 3.6.0.44): seen since in two real runs on 3.6.0.43's tag (on Windows, driven by
    a script, with consent for its coder and tester): from a terminal (`halo workflows run`) five TaskStop calls of its
    coder and tester that named nothing running (`None`, `done`, `T1`) ran, each answered with the tool's own error,
    none was listed as refused, and the run read a success (exit 0); from a press of Run it in Studio's page the Feed's
    last rows show two TaskStop calls of its coder that named nothing running (`complete`, `final`), each answered with
    the tool's own error, and its receipt lists no refused call."
  - The evidence: A real run on 3.6.0.43's tag: a workflow made from a plan, run with `halo workflows run` on a Windows
    PC and driven by a script, with consent for its coder and tester. Their records name the mode `acceptEdits`. The
    coder's and the tester's own records hold five TaskStop calls (`None`, `done` three times, `T1`), each answered
    "Unknown shell_id/task_id '...'. Known background shells: (none)". Its receipt lists no refused call, and it exited
    0. The code: `halo_harness/agent/policy_gate.py` `_stops_nothing` (consent lifts only commands:
    `halo_harness/crew/run_consent.py`). Written 2026-12-26: the gate's first Part 4 on 3.6.0.43's tag (a press of Run
    it in Studio's page, with consent for the coder and the tester) is on record too: the Feed's last rows, kept as
    text, show two TaskStop calls of its coder that named nothing running (`complete`, `final`), each answered "Unknown
    shell_id/task_id ...", and its receipt lists no refused call.
  - Corrected 2026-12-25, in 3.6.0.44.
- **`CHANGELOG.md:59`** (3.6.0.43)
  - Was, and stays: "Shown with stand-ins (tests), not in a real run."
  - Added: "Correction (2026-12-25, in 3.6.0.44): seen since in real runs on 3.6.0.43's tag (`halo workflows run`, on
    Windows, driven by a script): in one run of a workflow made from a plan, whose agents ran on 2 models, the receipt
    printed "the agents of this run ran on 2 models: each check's answer is an assessment by the agent that gave it
    (step 1: coder on ...; ...)", and in that run and in others a step's line said "coder checked its own work" or
    "tester ran on the same model as coder, whose work it checked". The form with both is not yet seen in a real run."
  - The evidence: Real runs on 3.6.0.43's tag, from a terminal on a Windows PC, driven by a script: the receipt of a
    workflow made from a plan whose agents ran on two models prints the 2-models line; the receipts of that run and of
    runs of the shipped `bug-fix` print "coder checked its own work", "tester checked its own work" and "tester ran on
    the same model as coder, whose work it checked". No receipt printed the form with both. The code:
    `halo_harness/crew/run_truth.py` (`models_line`, `checked_work`).
  - Corrected 2026-12-25, in 3.6.0.44.
- **`CHANGELOG.md:70-71`** (3.6.0.43)
  - Was, and stays: "Shown with stand-ins (tests, through Studio's routes), not in a real run."
  - Added: "Correction (2026-12-25, in 3.6.0.44): seen since in five real plans on 3.6.0.43's tag (on Windows, driven
    by a script): round 1's first who-question was answered with your own words in two (the planner called through
    Studio's routes) and with a pick in three (in Studio's page), and each answer filled "Who it is for". A You decide
    answer that fills it is not yet seen in a real run."
  - The evidence: five answer lines in the record of the gate's runs on 3.6.0.43's tag hold `for_whom`: two from plans
    made through Studio's routes by a script (the answer typed in your own words) and three from the gate's Part 4,
    where the answer was a pick pressed in Studio's page. No You decide answer is on record.
  - Corrected 2026-12-25, in 3.6.0.44.
- **`CHANGELOG.md:75-76`** (3.6.0.43)
  - Was, and stays: "The pages are corrected in 37 places where a reading of 3.6.0.42's tag or of this version's pages
    found them saying more or less than the record or the code, each with an entry in docs/CORRECTIONS.md; ..."
  - Added: "Correction (2026-12-25, in 3.6.0.44): not every place that reading found. Two that it found as wording
    points stood at this tag: `docs/ROLES.md` named a `:free` variant and the free router as the free OpenRouter models
    left out, where every OpenRouter row whose price is stated as zero is left out, and the limits page called the pick
    for an agent with no `needs` a paid model, where a local model or another provider's free row can be it. 3.6.0.44
    corrects both, each with its entry in `docs/CORRECTIONS.md`."
  - The evidence: The reading of 3.6.0.42's tag listed both as wording points: `docs/ROLES.md:38-39` (the code also
    leaves out any `or:` row priced 0: `halo_harness/models_auto.py` `is_free_openrouter`) and
    `docs/KNOWN-LIMITS.md:219` ("paid": `halo_harness/capabilities_strengths.py` `blended_price` prices a local row 0,
    and only OpenRouter's free rows are left out). Both stood unchanged at tag `v3.6.0.43`.
  - Corrected 2026-12-25, in 3.6.0.44.
- **`CHANGELOG.md:157-162`** (3.6.0.42)
  - Was, and stays: "In three real runs of the `bug-fix` workflow on 3.6.0.41 (...) ... Now an `auto` or `measured`
    pick never chooses a free OpenRouter model from the catalog (a `:free` variant, or OpenRouter's free router
    `or:openrouter/free`). When one would have been the pick, the reason ends "; free OpenRouter models are left out
    (OpenRouter limits how often they answer)"; ..."
  - Added: "Correction (2026-12-25, in 3.6.0.44): three more points of this entry. The free OpenRouter models left out
    are a `:free` variant or any OpenRouter row whose price is stated as zero, as `or:openrouter/free`'s is. The reason
    does not always end with "free OpenRouter models are left out ...": when the pick also left a model out for another
    cause (a local model found with no tool calling, say), that model's line follows those words after "; " (read in
    the code); in `pre3642/B` every reason did end with them. And a fourth real run of `bug-fix` on 3.6.0.41 is on
    record beside the three: its saved output holds only its consent line, the first line it printed; no end or receipt
    is kept."
  - The evidence: `halo_harness/models_auto.py`: `is_free_openrouter` (an `or:` row, not local, whose ref ends `:free`
    or whose blended price is 0), and `pick`, whose reason is built as the free-model words followed by `; ` and a line
    for a model left out, when the tool gate (`halo_harness/providers/placement.py`, `auto_gate`: a local model its
    battery found with no tool calling) or the fit weighing left one out. In the real run `pre3642/B` every reason ends
    with the free-model words. A fourth `bug-fix` run on 3.6.0.41, from a terminal, is kept with the record of that
    release: its saved output is one line, the consent line, and no end, receipt or exit code is kept for it.
  - Corrected 2026-12-25, in 3.6.0.44.
- **`CHANGELOG.md:175-177`** (3.6.0.42)
  - Was, and stays: "... gave both agents of the `bug-fix` workflow the cheapest model,
    `or:meta-llama/llama-3.1-8b-instruct`: the coder's one edit did not apply, the bug was not fixed, ..."
  - Added: "Correction (2026-12-25, in 3.6.0.44): the coder made two Edit calls in `pre3642/B`, not one, and neither
    applied: the Edit tool answered the first "File has not been read yet" and the second "Could not find oldString"."
  - The evidence: The coder's own record of the real run `pre3642/B` (on 3.6.0.42's code before its tag) holds two Edit
    calls, answered "File has not been read yet" and "Could not find oldString".
  - Corrected 2026-12-25, in 3.6.0.44.
- **`CHANGELOG.md:221-224`** (3.6.0.41)
  - Was, and stays: "Four faults that real runs on 3.6.0.40 found are put right. Studio's Session view now shows a
    hand-out worker's turns and tokens, ... And the Windows installer asks before it puts Halo's folder on your PATH,
    when a new window would not find `halo`."
  - Added: "Correction (2026-12-25, in 3.6.0.44): at this tag each of the four was shown with stand-ins, not in a real
    run, as its own line below says: a test in headless Chrome on Linux, a fake Ollama, tests, and the installer's dry
    run in a scratch home."
  - The evidence: 3.6.0.41's own Fixed bullets: "Shown with stand-ins (a test in headless Chrome on Linux), not in a
    real run", "Shown with stand-ins (a fake Ollama), not in a real run", "Shown with stand-ins (tests), not in a real
    run", "Shown with the script's dry run in a scratch home on Windows PowerShell 5.1 (tests), not in a real install"
    (CHANGELOG.md:253-277 at tag v3.6.0.43).
  - Corrected 2026-12-25, in 3.6.0.44.
- **`CHANGELOG.md:290-294`** (3.6.0.41)
  - Was, and stays: "- Six lines of released notes have a dated correction line under them, here and in the packaged
    copy `halo whatsnew` prints: ..., and 3.6.0.29's "two independent readers". The lines themselves are unchanged."
  - Added: "Correction (2026-12-25, in 3.6.0.44): "two independent readers" is quoted here as 3.6.0.29's words; the
    readers are two calls on the plan's own model, each without the other's answer: a second assessment, not
    independent evidence."
  - The evidence: `halo_harness/crew/plan_review.py`; the correction lines under `CHANGELOG.md:1670` (3.6.0.33) and
    `:1760` (3.6.0.41) say the same.
  - Corrected 2026-12-25, in 3.6.0.44.
- **`CHANGELOG.md:381-383`** (3.6.0.40)
  - Was, and stays: "Correction (2026-12-24, in 3.6.0.41): not each: 3.6.0.34's notes said that a named agent beside an
    unnamed one is tested on stand-ins, when a real run on 3.6.0.33 had shown it, and 3.6.0.33's notes said that
    nothing says `failed` for a run that ran to its end, when the pinned stream's line did. Each has a correction line
    now."
  - Added: "Correction (2026-12-25, in 3.6.0.44): not these two only. 3.6.0.41 added a correction line under three more
    released notes that did not say what was so on their own release: 3.6.0.35's "protects" for a path rule, 3.6.0.32's
    "One meaning per number" in a hand-out's result "and in Studio", and 3.6.0.29's "two independent readers" (the
    readers are two calls on the plan's own model, a second assessment, not independent evidence)."
  - The evidence: The correction lines dated "2026-12-24, in 3.6.0.41" in CHANGELOG.md: under 3.6.0.35's "protects"
    (line 1297 at tag v3.6.0.43), under 3.6.0.32's hand-out result "and in Studio" (line 1559) and under 3.6.0.29's
    "two independent readers" (line 1762), beside the two this line names (1347, 1396); 3.6.0.41's own Docs bullet
    names all six (CHANGELOG.md:290-294). Written again 2026-12-26, after a second reading before the tag: the line now
    says what those readers are.
  - Corrected 2026-12-25, in 3.6.0.44.
- **`CHANGELOG.md:1605-1606`** (3.6.0.32)
  - Was, and stays: "- A plan, its two reviewers, the workflow made from it and its run, through Studio's own routes on
    a real cloud model, this release's code: ..."
  - Added: "Correction (2026-12-25, in 3.6.0.44): the plan's two reviewers are its two readers: two calls on the plan's
    own model, each without the other's answer: a second assessment, not independent evidence."
  - The evidence: `halo_harness/crew/plan_review.py` (the review before ready: two calls, one after the other, on the
    plan's own model); the same words stand under 3.6.0.30's lines that name the readers.
  - Corrected 2026-12-25, in 3.6.0.44.
- **`CHANGELOG.md:1626-1627`** (3.6.0.32)
  - Was, and stays: "- Known limits: a step's agent cannot ask you during a run (only consent, before it); in a home
    that refuses changes a step's Edit and Write calls are refused, consent does not lift that, ..."
  - Added: "Correction (2026-12-25, in 3.6.0.44): those refusals stand where nobody can answer. In a run from Studio's
    Run it a `PermissionRequest` hook in your own settings is asked first, and an allow or a deny from it decides the
    call, so consent is not the only answer there (read in the code, not run); `halo workflows run` refuses the call
    before any hook."
  - The evidence: `halo_harness/agent/loop.py`, the ask path (about lines 6736-6769; the same path at 3.6.0.32's tag):
    a `PermissionRequest` hook is asked before an ask is refused; `halo_harness/agent/subagent.py` gives a step agent
    the session's hooks; `halo_harness/permissions.py` (`_resolve_ask`, the mode table's print-mode branch) refuses the
    ask in print mode before any hook. Read in the code, not run.
  - Corrected 2026-12-25, in 3.6.0.44.

### This list itself

One entry of this list quotes, as its "Now", a page sentence that stood wrong at tag `v3.6.0.43` and is corrected
above. The entry's words stay as the page read then; a dated line is added under it.

- **`docs/CORRECTIONS.md:571-573`** (the 3.6.0.43 entry for `docs/ARCHITECTURE-runtime.md:140-146`, its "Now")
  - Was: "it is allowed and goes on as any allowed call (run, it stops nothing, and nothing is recorded;
    [ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md#a-taskstop-that-names-nothing-running-36043))."
  - Now: those words stay, as the page read then; added under the entry: "Corrected again 2026-12-25, in 3.6.0.44:
    "nothing is recorded" said more than is so (no refusal is recorded; the call and the tool's error are kept in the
    agent's own record). The "Now" above stays as the page read then."
  - The evidence: as for `docs/ARCHITECTURE-runtime.md:151-154`.
  - Corrected 2026-12-25, in 3.6.0.44.

## Corrected in 3.6.0.43 (2026-12-25)

Every place is the file and line as of tag `v3.6.0.42`. Among them: six places put real runs "on 3.6.0.38's code"
that ran on its code before its tag; the Linux line left out the going back shown on 3.6.0.41's version commit; the
not-run list counted a map's box start among the items tested on stand-ins, and no test starts a box; the limits page
left out three limits that 3.6.0.42's own notes name and two of 3.6.0.36's; one limit gave a per cent for a request
sent once, where no run that kept its rows had every pair done on both sides with the same tools; the HANDBOOK said
`export --sanitize` hands on a session log without your API keys, where its redactor is best-effort; three places
said a PowerShell command that only reads runs as such a Bash command does (in every mode, said two; in plan mode,
said the third), and four said that every command of an agent that asks waits for your OK, or is refused in a run
without consent, where a Bash command that only reads runs. One limit said that a workflow's checks run on the run's
own model, where since 3.6.0.42 the agents of one run can run on different models; one named only commands among the
calls a step's agent cannot be asked about; the limit of what consent never lifts left out the real runs on
3.6.0.42's tag; and the page left out that a refused read stays blocking unless a later call of the same tool runs.
A page's line and the line Halo prints before a run's first step said that `plan` and `dontAsk` refuse commands,
where a Bash command that only reads runs in both; plan mode's line said every read runs (in three places), where a
read outside the working folders is asked about and a PowerShell command is refused, and a test's comment said a
PowerShell command that only reads is allowed in every mode; Studio's workflows page counted an agent's Write refused
under consent among the items tested on stand-ins only, where a real run on 3.6.0.42's tag shows it; two lines said a
bug report has every secret-shaped value stripped and the redactor's patterns catch every known key shape, where the
redactor is best-effort; and three said the redactor masks the value of each secret variable (one of them also every
value under a secret's name), where a value under 4 characters is not looked for (and under such a name a plain
number, `true`, `false` or `null` can be kept). Three places said that in print mode an ask is refused, where since
3.6.0.43 a TaskStop that names nothing running runs; at the tag one of them pointed to a mode table that
`docs/ARCHITECTURE.md` does not hold, one called `--permission-prompts none` the default, and one said a background
helper's ask is refused at once, where a helper of an interactive session gets a live card. The prompt tool's line
said a print-mode ask is sent to the tool, where print mode has already refused the mode table's ask and an ask
rule's. Eleven places of released notes have a dated correction line under them. The record is named by its
folders: `r3638` (the builder's own checks, before the tag of 3.6.0.38), `rc3633`, `rc3634`, `rc3639`, `rc3640`,
`rc3641` and `rc3642` (made to validate those releases), `pre3642` and `pre3642nd` (real runs of 3.6.0.42's code
before its tag), `sitting_2026-12-25` (the gate's sitting on 3.6.0.42's tag; its folder `A` is Part 4), the Linux
VM's log of the going back on 3.6.0.41's version commit (`show_going_back.log`, made before its tag), and the pick
run again on 2026-12-25 by a script, with the code of tag `v3.6.0.42`, over the model index the `rc3641` runs kept
(the script and its whole output are kept with the record). The dates in this section are the day its corrections
were written; the release's own date is in the heading of its notes in [CHANGELOG.md](../CHANGELOG.md).

### The pages

- **`docs/GUEST.md:10-12`**
  - Was: "A script of the builder's was the client in other real runs, among them, on 3.6.0.38's code,
    `halo mcp serve` (`halo_capabilities` and `halo_models`) and two hand-outs to a real local model, with the
    Steward's model on a second machine."
  - Now: "A script of the builder's was the client in other real runs, among them, on 3.6.0.38's code before its
    tag, `halo mcp serve` (`halo_capabilities` and `halo_models`) and two hand-outs to a real local model, with the
    Steward's model on a second machine."
  - The evidence: `r3638`: those runs used an install made from an export of the join head, first `7f8f5037`, for
    the repeat `6de6c287`. Both are before the tag of 3.6.0.38 (`8a07ef35`), by 8 and 6 commits, and
    `halo_harness/guest/server.py` changed after them (10 lines in, 8 out). A test holds it now: no page of `docs/`
    but this list says "3.6.0.38's code" without "before its tag" (`tests/test_whatsnew.py`).
  - Corrected 2026-12-25, in 3.6.0.43.
- **`docs/GUEST.md:24`**
  - Was: "(tested on stand-ins; run for real only with a script as its client, on 3.6.0.38's code)"
  - Now: "(tested on stand-ins; run for real only with a script as its client, on 3.6.0.38's code before its tag)"
  - The evidence: as for `docs/GUEST.md:10-12`.
  - Corrected 2026-12-25, in 3.6.0.43.
- **`docs/ARCHITECTURE-modules.md:366-368`**
  - Was: "and with a script as its client in other real runs, `halo mcp serve` among them on 3.6.0.38's code):"
  - Now: "and with a script as its client in other real runs, `halo mcp serve` among them on 3.6.0.38's code before
    its tag):"
  - The evidence: as for `docs/GUEST.md:10-12`.
  - Corrected 2026-12-25, in 3.6.0.43.
- **`docs/COMMANDS-mcp.md:113-114`**
  - Was: "a script was the client in other real runs, `halo mcp serve` among them on 3.6.0.38's code;"
  - Now: "a script was the client in other real runs, `halo mcp serve` among them on 3.6.0.38's code before its tag;"
  - The evidence: as for `docs/GUEST.md:10-12`.
  - Corrected 2026-12-25, in 3.6.0.43.
- **`docs/KNOWN-LIMITS.md:16-17`**
  - Was: "(a script of the builder's was its client in a real run on 3.6.0.38's code);"
  - Now: "(a script of the builder's was its client in a real run on 3.6.0.38's code before its tag);"
  - The evidence: as for `docs/GUEST.md:10-12`.
  - Corrected 2026-12-25, in 3.6.0.43.
- **`docs/KNOWN-LIMITS.md:24-27`**
  - Was: "what 3.6.0.31's shorter request (each request sent once) saves: 3.6.0.32's figure is in no record kept with
    the evidence; later runs that kept their rows (...) counted 25 to 32 per cent fewer prompt tokens where both
    sides did an ask with the same tools, and in each of them 7 to 14 of the 20 pairs did not;"
  - Now: "what 3.6.0.31's shorter request (each request sent once) saves: no per cent is stated. 3.6.0.32's figure is
    in no record kept with the evidence. Later runs kept their rows (on 3.6.0.33, 3.6.0.34, 3.6.0.39, 3.6.0.40 and
    3.6.0.42's tag: ...); a pair can be compared only where both sides did an ask with the same tools, and in each of
    those runs 6 to 14 of the 20 pairs did not;"
  - The evidence: `sent_once_10` in `rc3633`, `rc3634`, `rc3639` and `rc3640`: 14, 9, 8 and 7 of the 20 pairs were
    not done on both sides with the same tools, so each per cent was counted over part of the asks only. In the same
    folder of `rc3642` (on the tag of 3.6.0.42, against 3.6.0.30's code, its rows kept), every ask was done on both
    sides, 6 of the 20 pairs used different tools, and every row of one model counts 0 prompt tokens. In no run was
    every pair done on both sides with the same tools. The released lines of 3.6.0.31 that say "about a quarter" have
    a dated correction line (below).
  - Corrected 2026-12-25, in 3.6.0.43.
- **`docs/KNOWN-LIMITS.md:58-62`**
  - Was: "a `measured` pick that leaves a free OpenRouter model out, and an agent's `needs` when main names it in an
    Agent call (both tested on stand-ins), or when a map's box starts it;"
  - Now: "a `measured` pick that leaves a free OpenRouter model out, and an agent's `needs` when main names it in an
    Agent call (both tested on stand-ins);", and added after the list, nothing else removed: "**An agent's `needs`
    when a map's box starts it is built, not tested** (3.6.0.42). A box starts its agent with an Agent call by the
    agent's name, and that call passes the agent file's `needs` on to the pick as main's call by name does (read in
    the code). No test starts a box and reads its pick, and no real run of one is recorded for this release."
  - The evidence: the list's heading says "These are built and tested on stand-ins". The code:
    `halo_harness/crew/map_run.py:164-169` (a box starts its agent with an Agent call, `subagent_type` its name),
    `halo_harness/agent/subagent.py:620-622` (the spawn passes the file's `needs` to the pick) and
    `halo_harness/models_auto_spawn.py:82`. No test drives a box start and reads its pick: the map test of `needs`
    (`tests/test_crew_compile.py`) has main name the agent, and `tests/test_auto_spawn.py` dispatches the Agent call
    itself. The real workflow runs on 3.6.0.42's code (`pre3642`, `pre3642nd` and `rc3642`) were started by
    `halo workflows run` and by Studio's Run it; the map of `rc3642`'s Studio runs has one box, a workflow's, and no
    agent's.
  - Corrected 2026-12-25, in 3.6.0.43.
- **`docs/KNOWN-LIMITS.md:66-70`**
  - Was: "**Every check of a workflow is an agent's own word, on the run's own model.** ... the tester's check, where
    a workflow has one, is another agent's assessment on the same model, not independent evidence. Before you trust
    "a success", run the tests yourself."
  - Now: "**Every check of a workflow is an agent's own word.** ... the tester's check, where a workflow has one, is
    another agent's assessment, not independent evidence. Since 3.6.0.42 each step's agent that leaves its model to a
    pick is picked by the `needs` in its own file, so the agents of one run can run on different models: in a real
    run of a workflow made from a plan on 3.6.0.42's tag, its reviewer ran on another model than its coder and
    tester, which shared one (`rc3642/plan_5e_4b`). The shipped `coder` and `tester` both say `needs: [tools]`, and
    in every real run of `bug-fix` on 3.6.0.42's tag they ran on one model. The receipt names, per step, who answered
    its check and on which model (when Halo knows it). On 3.6.0.42 it named a check's answer an assessment only when
    every agent of the run ran on one model; since 3.6.0.43 one line also does so when they ran on more than one,
    naming each check answered yes or no, and a step's line says when the agent that answered its check checked its
    own work, or ran on the same model as another of the step's agents, whose work it checked (tested on stand-ins;
    see [STUDIO-workflows.md](STUDIO-workflows.md#how-a-run-ended-whether-it-did-the-task-and-how-that-is-known-36032)).
    Before you trust "a success", run the tests yourself."
  - The evidence: `rc3642/plan_5e_4b/10_models.json` (its coder and tester on `or:nvidia/nemotron-3.5-lightning`,
    its reviewer on `or:qwen/qwen4-35b-a3b`), and the same three in the gate's Part 4 (`sitting_2026-12-25/A`); the
    receipt record of each `bug-fix` run of `rc3642` (A, B, B_attempt2, C, D, E, G, N, S, S_attempt2, SA, SB, SD,
    SE, SG and SS) names one model. `halo_harness/templates/crew/agents/coder.yaml` and `tester.yaml` say
    `needs: [tools]`, `reviewer.yaml` `needs: [reasoning]`; at tag `v3.6.0.42`,
    `halo_harness/crew/run_truth.py:274-280` writes its one line only when the run had one model. The words of
    3.6.0.43: its `crew/run_truth.py` (`models_line`, `checked_work`) and `crew/runner.py` (the step line), tested in
    `tests/test_step_runner.py`.
  - Corrected 2026-12-25, in 3.6.0.43.
- **`docs/KNOWN-LIMITS.md:103-105`**
  - Was: "**A step's agent cannot ask you anything during a run.** A command it would ask about is refused. The only
    way to allow commands is command consent, ..."
  - Now: "**A step's agent cannot ask you anything during a run.** Any call it would be asked about is refused: a
    command, a change, a read outside its folder (Read, Glob, Grep), a web read, and a TaskStop that names a shell or
    helper of its session (since 3.6.0.43 one that names nothing running is not asked about there: it runs, and the
    agent gets the tool's own error). The only way to allow commands is command consent, ..."
  - The evidence: the mode table at tag `v3.6.0.42` (`halo_harness/permissions.py:1318-1331`): a read outside a
    working folder (`read_outside`), a web read (`web_read`) and every call in "Everything else" (`other`: TaskStop
    among them, and an edit outside a working folder) are asked in `default` and `acceptEdits`, an edit in a working
    folder in `default`; a step's ask has nobody to answer it in a run (print mode's refusal,
    `permissions.py:2365-2369`; in a session with no card, `halo_harness/agent/loop.py:6863`). The receipts of the
    real runs on the tag list refused Edit and Write (`rc3642/E`; a Write also in SD and plan_5e_4b), Read, Glob and
    Grep (`rc3642` A, B_attempt2, C, N, SB and plan_5e_4b) and TaskStop (ten runs), each as "nobody could be asked".
    The clause on TaskStop: 3.6.0.43's `halo_harness/agent/policy_gate.py` (`_stops_nothing`), tested in
    `tests/test_policy_gate.py` and `tests/test_crew_flow_run.py`.
  - Corrected 2026-12-25, in 3.6.0.43.
- **`docs/KNOWN-LIMITS.md:114-125`**
  - Was: the bullet of what consent never lifts without the real runs on 3.6.0.42's tag: "... Each but the ask
    rule's case was seen on 3.6.0.33 and 3.6.0.34 too, and that one on 3.6.0.35. A call that an ask rule names, ...
    (`pre3642/B`: three times; the agent sent the same command again in the foreground, and it ran)."
  - Now: added, nothing removed: after "and that one on 3.6.0.35.": "All five were seen again on 3.6.0.42's tag (on
    Windows, on two cloud models: `rc3642` C, D, E, K and N), where a Bash command that only reads ran without
    consent, as it does in every mode (in C and N)."; and at its end: "An agent's Write was also refused under consent
    in a real run on 3.6.0.42's tag, beside its Edit (`rc3642/E`). Consent never lifts a read outside the agent's
    folder (Read, Glob, Grep) either: a Read and a Grep were refused under consent in `pre3642/B`, and a Grep on
    3.6.0.42's tag (`rc3642/B_attempt2`). Nor did it lift a TaskStop: on 3.6.0.42's tag one was refused under consent
    in seven runs (`rc3642` E, SA, SE, SG, SS and plan_5e_4b, and the gate's Part 4, `sitting_2026-12-25/A`), and
    each one whose input the record keeps named nothing running. Since 3.6.0.43 a TaskStop that names nothing running
    is not asked about where nobody can answer, with consent or without (tested on stand-ins); one that names a shell
    or helper of the session is still refused, and consent does not lift it."
  - The evidence: each run's receipt record and `07_commands_and_changes_asked.json` in `rc3642`. E: a home at
    `default`, consent for both agents, the coder's Edit and Write refused ("nobody could be asked"). D: a deny rule,
    the tester's four Bash commands and one PowerShell command refused ("a rule refuses it"). K: consent for the coder
    and the ask rule `Edit(protected/**)`; `echo checked >> protected/ledger.txt` was refused with "mode
    'acceptEdits' would ask for this Bash call". N: consent for the coder only, 44 Bash and 6 PowerShell commands of
    the tester refused while the coder's ran. C: no consent, after B with consent in the same home, 27 Bash and
    PowerShell commands refused. In C and N the tester's `ls -la` and other commands that only read ran. C, D, K and N
    ran on `or:deepseek/deepseek-v4.1-flash-1214`, E on `or:nvidia/nemotron-3.5-lightning`. `pre3642/B` (consent for
    both): its tester's Read and Grep refused as the mode's ask of a read outside the folder (`read_outside`);
    `rc3642/B_attempt2` (consent for both): the tester's one Grep refused. The TaskStop calls: the receipts of those
    seven runs, each with consent for the coder and the tester; in the session records of the six `rc3642` runs (in
    the runs' own homes, which their records name) each TaskStop named no id, or the id `done`, `None`, `1` or
    `already_done`: no shell was sent to the background in those sessions, and their helpers' task ids are twelve
    hex digits. Part 4's files keep no TaskStop's input.
    `halo_harness/crew/run_consent.py:70-79` (consent lifts a command's ask only). The sentence on 3.6.0.43: as for
    `docs/KNOWN-LIMITS.md:103-105`.
  - Corrected 2026-12-25, in 3.6.0.43.
- **`docs/KNOWN-LIMITS.md:126-127`**
  - Was: the section on workflows and their runs without the limit that a refused read stays blocking unless a later
    call of the same tool runs.
  - Now: added after this line, nothing removed: "**A refused Read, Glob or Grep stays blocking unless a later call
    of the same tool ran to its end in its step.** Reading the same file with a command does not count, and neither
    does another of the three, so a run whose task was met can read not a success (exit 3) after a read outside its
    folder: seen on 3.6.0.42's tag, for one refused Grep (`rc3642/B_attempt2`)."
  - The evidence: `halo_harness/crew/run_truth.py` at tag `v3.6.0.42`: `kind_of` (`:54-55`) gives Read, Glob and
    Grep each its own kind, the tool's name, where a command is the kind "command", and `settle` (`:142-145`) counts a
    refused call recovered only when a call of its kind ran to its end after it in the step. `rc3642/B_attempt2`:
    its task met, its one refused call a Grep left blocking, exit 3 (`SUMMARY.json`, `06_receipt_record.json`).
  - Corrected 2026-12-25, in 3.6.0.43.
- **`docs/KNOWN-LIMITS.md:184-185`**
  - Was: the section on workflows and their runs without three limits that 3.6.0.42's own notes name.
  - Now: added, nothing removed: "**When only free OpenRouter models fit, the agent runs on the session's model**
    (3.6.0.42), even when that is a free OpenRouter model you chose for main. The pick's reason says so: "only free
    OpenRouter models could run it, and they are left out (OpenRouter limits how often they answer); using main's"
    ("have tools", say, for a need in place of "could run it"). Tested on stand-ins.", "**A run whose calls to its
    model are all refused still waits through Halo's backing off before its step fails**: about 25 minutes in the two
    3.6.0.41 runs that ended by themselves, where every call was answered HTTP 429. 3.6.0.42 keeps free OpenRouter
    models out of automatic picks, not out of a model you name yourself, and it does not change the backing off." and
    "**An automatic pick's reason says "the bio asks for" a need named in the agent's file** ("the bio asks for
    tools, the best tools model within 3x the cheapest ..."): the words are older than 3.6.0.42, from before 3.6.0.0,
    when agents were bios. They mean the agent's own `needs`."
  - The evidence: 3.6.0.42's notes name the three (`CHANGELOG.md:76-80`). The runs: `rc3641/A` and `B` ended
    failed (exit 1) after 1475 s and 1462 s with no reply from a model and "HTTP 429" in their output, and the
    script ended `C` at its limit of 1500 s (each run's `SUMMARY.json` and `04_output.txt`). The code:
    `halo_harness/models_auto.py:303-308` (main's model, with that reason; `tests/test_models_auto.py` runs it with a
    free model as main's) and `:137` (the words "the bio asks for", in Halo since 3.1.8.0). From `v3.6.0.41` to
    `v3.6.0.42` the code changed in `halo_harness/__init__.py`, `agent/subagent.py`, `config/agents_md.py`,
    `crew/spec.py`, `models_auto.py`, `models_auto_spawn.py`, `outcomes/routing.py` and two shipped templates; no
    changed line retries or waits (the one that names HTTP 429 is in `models_auto.py`'s docstring), and
    `halo_harness/agent/loop.py` and `halo_harness/providers/` did not change.
  - Corrected 2026-12-25, in 3.6.0.43.
- **`docs/KNOWN-LIMITS.md:206-207`**
  - Was: the Studio section without the two limits that 3.6.0.36's notes name for its Studio changes.
  - Now: added, nothing removed: "**The Feed's head has no Steer button** (since 3.6.0.36). The Steer box, with
    Pause and Stop, opens from a row ("steer ▸", or `s` on a row), and of the head's presses only Screenshot opens
    it. Screenshot also captures the screen of the machine the session's harness runs on and attaches it to your next
    steer. Opened from the head, the box speaks to main unless an agent is pinned or chosen in it (read in the code,
    not run)." and "**The session's words in the Feed's head get only the room the head's other parts leave on its
    row**: they stay on one line and end in "…" where they do not fit, and the whole line is in their hover (read in
    the code). 3.6.0.36's notes say that at the Feed's default width they have almost no room."
  - The evidence: 3.6.0.36's notes (`CHANGELOG.md:1135-1137`). The code at tag `v3.6.0.42`, under
    `halo_harness/studio/ui/src/`: `routes/session/LiveHead.tsx:38-53` (Screenshot opens the box, then captures; no
    other press of the head opens it), `routes/session/steer.ts:109-120` (the box's target: the one chosen, else the
    pinned agent, else main), `routes/session/LiveSteer.tsx:94-100` (Pause and Stop),
    `routes/session/Live.tsx:113-115` and `routes/session/LiveRows.tsx:79` (a row's steer),
    `routes/session/FeedSession.tsx` and `styles/session-live.css:19`, `:182-183` (one line, cut with "…", the whole
    line in the hover). Read, not run.
  - Corrected 2026-12-25, in 3.6.0.43.
- **`docs/KNOWN-LIMITS.md:278-280`**
  - Was: "A script of the builder's was its client in a real run on 3.6.0.38's code (`halo_capabilities` and
    `halo_models`, which listed the real local models of two real machines)."
  - Now: "A script of the builder's was its client in a real run on 3.6.0.38's code before its tag
    (`halo_capabilities` and `halo_models`, which listed the real local models of two real machines)."
  - The evidence: as for `docs/GUEST.md:10-12`.
  - Corrected 2026-12-25, in 3.6.0.43.
- **`docs/KNOWN-LIMITS.md:355-359`**
  - Was: "on 3.6.0.40's version commit, an install from git taken back to 3.6.0.39 and forward again with
    `halo update --to`; and the runs of 3.6.0.39's changes named above"
  - Now: "on 3.6.0.40's version commit, an install from git taken back to 3.6.0.39 and forward again with
    `halo update --to`, and the same on 3.6.0.41's version commit (an install from git with uv, in a new home, taken
    back to 3.6.0.40 and forward again); and the runs of 3.6.0.39's changes named above"
  - The evidence: the Linux VM's `show_going_back.log` of 2026-12-24, made before the tag of 3.6.0.41: its version
    commit `fcd9ad27`, on its rc branch, installed as a uv tool from git in a new home with update checks on;
    `halo update --to v3.6.0.40` went back to `7218b4c` (exit 0), 3.6.0.40 read the home (`halo doctor --config`: 0
    findings), and `halo update --to rc/3.6.0.41` came forward to `fcd9ad2` (exit 0).
  - Corrected 2026-12-25, in 3.6.0.43.
- **`docs/HANDBOOK.md:841-842`**
  - Was: "`export --sanitize` exists specifically for handing a session log to someone else without also handing
    them your API keys."
  - Now: "`export --sanitize` is for handing a session log to someone else. It runs every line of the log through
    Halo's best-effort redactor (the one `halo session export` uses too), which masks the secrets it can recognise:
    among them the key shapes it knows, a value kept under a name that looks like a secret (a plain number, `true`,
    `false` or `null` can be kept, as can what a JSON list or object under such a name holds), and the current value
    (4 characters or more) of each variable of this process whose name looks like a secret. A key of another shape,
    kept under a name that does not look like a key, can pass: read the file before you share it. In the tests a
    planted fake key was masked (tested on stand-ins; no real export was searched for this release)."
  - The evidence: `halo_harness/export_cli.py:68-70` (`--sanitize` runs `privacy_redact.redact` on every node of the
    log, one line each), `halo_harness/session_trace.py:39-42` (`halo session export` calls the same `redact`),
    `halo_harness/redact.py:11-16` ("Best-effort redaction only"), `halo_harness/privacy_redact.py` (the shapes, the
    names, the long random-looking tokens and the secret variables of the process; `:49-57`: a value of 4
    characters or more), `halo_harness/redact.py:124` and `:142-148` (a plain number, `true`, `false` or `null`
    under such a name can be kept) and `:135-139` (a JSON object or list under such a name is left as it is);
    `tests/test_export_stats_cli.py` plants a fake key and finds it gone. `docs/STUDIO-session.md` bounds the session
    export's redactor too. The first form of this entry's "Now" named a value under such a name and each such
    variable's value without those bounds, as the page did.
  - Corrected 2026-12-25, in 3.6.0.43.
- **`docs/HANDBOOK.md:790-795`**
  - Was: "`halo bugreport` (or `/bugreport` in a live session) writes one redacted diagnostic report -- version,
    environment, provider/route/permission-mode state, MCP servers, catalog ages, the last turn's own timeline, and
    recent session events/log lines, with every secret-shaped value stripped -- to `~/.halo/bugreports/`, "one paste
    instead of screenshots" (`--copy` puts it on the clipboard too)."
  - Now: "`halo bugreport` (or `/bugreport` in a live session) writes one redacted diagnostic report -- version,
    environment, provider/route/permission-mode state, MCP servers, catalog ages, the last turn's own timeline, and
    recent session events/log lines -- to `~/.halo/bugreports/`, "one paste instead of screenshots" (`--copy` puts it
    on the clipboard too). Its redactor is the best-effort one `export --sanitize` uses, in a stricter form, and it
    masks the secrets it can recognise: among them the key shapes it knows, a value kept under a name that looks like
    a secret (a plain number, `true`, `false` or `null` can be kept, as can what a JSON list or object under such a
    name holds), a long run of hex or base64, and the current value (4 characters or more) of each variable whose
    name looks like a secret, in this process, in the settings' `env` block or in an MCP server's `env`, and of an
    MCP server's credential headers. A key of another shape, kept under a name that does not look like a key, can
    pass: read the report before you share it."
  - The evidence: `halo_harness/bugreport.py:449-450` (the whole report passes `redact_for_bugreport`) and `:42-110`
    (the values it is given: those of the variables of this process, of the settings' `env` block and of each MCP
    server's `env` whose name looks like a secret, and of the MCP servers' `authorization`, `x-api-key`, `api-key`,
    `cookie`, `private-token` and `proxy-authorization` headers); `halo_harness/redact.py:305-322` (the strict form
    of `privacy_redact.redact`); `halo_harness/privacy_redact.py:49-57` (a value of 4 characters or more) and
    `:84-100` (the shapes, then the runs of 32 hex or 40 base64 characters or more, then the values);
    `halo_harness/redact.py:124` and `:142-148` (a plain number, `true`, `false` or `null` under such a name can be
    kept) and `:135-139` (a JSON object or list under such a name is left as it is). As for
    `docs/HANDBOOK.md:841-842`; the first form of this entry's "Now" left out the JSON list or object, as the page
    did.
  - Corrected 2026-12-25, in 3.6.0.43.
- **`docs/PRIVACY.md:13-18`**
  - Was: "`halo_harness/redact.py`'s patterns catch every known key shape (`sk-ant-`, `sk-or-v1-`, `sk-proj-`,
    `ghp_`, `dapi`, `AKIA`, `hf_`, `xpl_`, a `Bearer` header, and a quoted `NAME=value`/`"NAME": "value"` assignment
    for any `*_API_KEY`/`*TOKEN*`/`*SECRET*`-shaped name) when redacting a session export, a bugreport, or a timeline
    -- see `halo export --sanitize` and `halo bugreport` in `docs/COMMANDS.md`."
  - Now: "`halo_harness/redact.py`'s best-effort patterns catch the key shapes they know (among them `sk-ant-`,
    `sk-or-v1-`, `sk-proj-`, `ghp_`, `dapi`, `AKIA`, `hf_`, `xpl_`, a `Bearer` header, and a quoted
    `NAME=value`/`"NAME": "value"` assignment for any `*_API_KEY`/`*TOKEN*`/`*SECRET*`-shaped name, where a value
    that is only a number, `true`, `false` or `null` can be kept) when redacting a session export or a bugreport (the
    last turn's timeline in it included); a key of another shape, kept under a name that does not look like a key,
    can pass, so read the file before you share it -- see `halo export --sanitize` and `halo bugreport` in
    `docs/COMMANDS.md`."
  - The evidence: `halo_harness/redact.py:11-16` ("Best-effort redaction only"), `_TOKEN_PATTERNS` from `:168` (the
    shapes by prefix), `:124` and `:142-148` (a value that is only a number, `true`, `false` or `null` is kept, but a
    number under a name such as `*_API_KEY`, `*SECRET*` or a PIN is not). `halo timeline` and `/timeline` print a
    turn's timeline with no redaction (`halo_harness/bugreport_timeline_cli.py:74-93`,
    `halo_harness/commands/builtins.py:1371-1395`); the bug report's copy of the last turn's timeline passes its
    redactor. As for `docs/HANDBOOK.md:790-795`.
  - Corrected 2026-12-25, in 3.6.0.43.
- **`docs/STUDIO-session.md:143-149`**
  - Was: "The redactor is best-effort: it takes out the key shapes it knows by their prefix, a `NAME=value` or
    `"name": "value"` value whose name looks like a secret, ... and the current value of each variable of this
    process whose name looks like a secret."
  - Now: "The redactor is best-effort: it takes out the key shapes it knows by their prefix, a `NAME=value` or
    `"name": "value"` value whose name looks like a secret (a plain number, `true`, `false` or `null` can be kept),
    ... and the current value (4 characters or more) of each variable of this process whose name looks like a
    secret."
  - The evidence: `halo_harness/redact.py:124` and `:142-148` (under such a name `true`, `false` and `null` are
    always kept, and a plain number unless the name is a key's, a secret's, a password's or a PIN's, or one of the
    names Halo lists), `halo_harness/privacy_redact.py:49-57` (`env_secret_values` keeps only the values of 4
    characters or more) and `:113-119` (`redact` masks those values and runs `sanitize_text`). As for
    `docs/HANDBOOK.md:841-842`.
  - Corrected 2026-12-25, in 3.6.0.43.
- **`docs/COMMANDS-sessions.md:319-322`**
  - Was: "Every line passes through the same redactor `halo export --sanitize` uses, plus a stronger pass (long
    hex/base64 runs, `sk-`/`dapi`/`Bearer ` shapes, and the literal value of any secret env var this process can
    see)"
  - Now: "Every line passes through the same redactor `halo export --sanitize` uses, plus a stronger pass (long
    hex/base64 runs, `sk-`/`dapi`/`Bearer ` shapes, and the literal value of any secret env var this process can
    see, when it is 4 characters or more: a shorter one is not looked for)"
  - The evidence: `halo_harness/redact.py:305-322` (`redact_for_bugreport`: `privacy_redact.redact` in its strict
    form, given the values `halo_harness/bugreport.py:42-110` collects), `halo_harness/privacy_redact.py:49-57`
    (`env_secret_values` keeps only the values of 4 characters or more, the ones it is given included) and `:78-81`
    (each spelling of a value is looked for only at 4 characters or more). As for `docs/HANDBOOK.md:790-795`.
  - Corrected 2026-12-25, in 3.6.0.43.
- **`docs/SLASH-COMMANDS-providers.md:203-206`**
  - Was: "Every line passes through the same redactor `/export --sanitize`/`halo export --sanitize` use, plus a
    stronger pass (long hex/base64 runs, and the literal value of any secret env var this process can see)."
  - Now: "Every line passes through the same redactor `/export --sanitize`/`halo export --sanitize` use, plus a
    stronger pass (long hex/base64 runs, and the literal value of any secret env var this process can see, when it
    is 4 characters or more: a shorter one is not looked for)."
  - The evidence: as for `docs/COMMANDS-sessions.md:319-322`.
  - Corrected 2026-12-25, in 3.6.0.43.
- **`docs/ARCHITECTURE-permissions.md:13-16`**
  - Was: "For a shell command (Bash, PowerShell) Halo reads the command's own text: whether it only reads (every mode
    allows such a command), and the paths it can see there (...)"
  - Now: "For a shell command (Bash, PowerShell) Halo reads the command's own text: for Bash, whether it only reads
    (every mode allows such a command), and for both, the paths it can see there (...)" and, after that sentence:
    "Halo has no read-only list for PowerShell: a PowerShell command that only reads is decided as every other
    PowerShell call. After your deny and ask rules (as for every call, below), `auto` and `bypassPermissions` allow
    it, `plan` refuses it (an allow rule of yours does not change that), an allow rule of yours allows it, and else it
    is "Everything else" in the table below: asked in `default` and `acceptEdits`, refused in `dontAsk`."
  - The evidence: `halo_harness/permissions.py:2143-2190` (`_categorize`: only Bash gets the read-only row; a
    PowerShell call is "other"), `:2066-2122` (`_decide_powershell`, in that order; its comment at `:2112-2114`:
    "there is no PowerShell read-only list, so it covers every call") and `:1318-1331` (the mode table);
    `tests/test_tool_modes.py:54` pins PowerShell's answer in each mode.
  - Corrected 2026-12-25, in 3.6.0.43.
- **`docs/ARCHITECTURE-permissions.md:60`**
  - Was: "| Read-only Bash/PowerShell | allow | allow | allow | allow |"
  - Now: "| Read-only Bash (PowerShell has no read-only list: its calls are "Everything else") | allow | allow | allow
    | allow |"
  - The evidence: as for `docs/ARCHITECTURE-permissions.md:13-16`.
  - Corrected 2026-12-25, in 3.6.0.43.
- **`docs/ARCHITECTURE-permissions.md:92-98`**
  - Was: "**Plan mode lets every read through and refuses writes in plain words** (3.2.2.0 R4). Its write check runs
    before `allow` rules (...): Edit/Write outside the plan file, a Bash or PowerShell command that is not read-only,
    and any tool in "Everything else" ..."
  - Now: "**Plan mode refuses writes in plain words** (3.2.2.0 R4). Its write check runs after your deny and ask rules
    and before `allow` rules (...): Edit/Write outside the plan file, a Bash command that is not read-only, every
    PowerShell command (with no read-only list for PowerShell, one that only reads is refused too), and any tool in
    "Everything else" ..."
  - The evidence: `halo_harness/permissions.py:2112-2116` (`plan` refuses every PowerShell call before allow rules),
    so a PowerShell command that only reads is a read plan mode does not let through. The check comes after the deny
    and ask rules for every tool: for PowerShell the ask rules at `:2088-2107`, the refusal at `:2115-2116`; for
    Bash `:2024-2046`, then `:2058-2059` and `:2358-2359`; for the rest `:2481-2490`, then `:2497-2500`. As for
    `docs/ARCHITECTURE-permissions.md:13-16`.
  - Corrected 2026-12-25, in 3.6.0.43.
- **`docs/ARCHITECTURE-permissions.md:104-106`**
  - Was: "Every read runs: Read/Glob/Grep, read-only Bash, the read tools above, WebFetch and WebSearch."
  - Now: "After your rules, plan mode lets these reads through: Read/Glob/Grep inside a working folder, read-only
    Bash, the read tools above, WebFetch and WebSearch; it asks about a Read, Glob or Grep outside the working
    folders, as `default` does (refused where nobody can answer, as in print mode), and refuses a PowerShell command
    even when it only reads."
  - The evidence: `halo_harness/permissions.py:1316-1331` (the mode table: in `plan` a read outside a working folder,
    `read_outside`, is asked, as in `default`), `:2143-2154` (a Read, Glob or Grep is rated by where it reaches),
    `:2454-2457` (plan's write check passes Read, Glob and Grep over) and `:2365-2369` (print mode refuses a mode's
    ask, naming it); `:2115-2116` (plan refuses every PowerShell call). As for
    `docs/ARCHITECTURE-permissions.md:92-98`.
  - Corrected 2026-12-25, in 3.6.0.43.
- **`docs/HANDBOOK.md:432-435`**
  - Was: "**Plan mode** (Shift+Tab to it, `/plan on`, or `--permission-mode plan`) runs every read -- Read, Glob,
    Grep, read-only Bash, WebFetch, WebSearch, BashOutput, Skill, ToolSearch, knowledge_search, recall, and an MCP
    tool its server marks read-only -- and refuses writes with the way out named:"
  - Now: "**Plan mode** (Shift+Tab to it, `/plan on`, or `--permission-mode plan`) lets reads through -- Read, Glob
    and Grep inside a working folder, read-only Bash, WebFetch, WebSearch, BashOutput, Skill, ToolSearch,
    knowledge_search, recall, and an MCP tool its server marks read-only -- and asks about a Read, Glob or Grep
    outside the working folders, as `default` does (refused where nobody can answer, as in print mode). Your deny
    and ask rules come first. It refuses writes (an Edit or Write of its plan file excepted) and every PowerShell
    command (one that only reads too), an allow rule of yours lifts neither, and the refusal names the way out:"
  - The evidence: as for `docs/ARCHITECTURE-permissions.md:104-106`; an allow rule of yours lifts none of plan's
    refusals (`halo_harness/permissions.py:2497-2500`, before allow rules, for Edit/Write and "Everything else";
    `:2058-2059` on an allow rule's match and `:2358-2362` without one, for a Bash command that does not only read;
    `:2115-2116`, before allow rules, for every PowerShell call); `:2175-2178` and `:1330` (an Edit or Write of the
    plan file is allowed in plan).
  - Corrected 2026-12-25, in 3.6.0.43.
- **`docs/SLASH-COMMANDS-session.md:297-299`**
  - Was: "In plan mode every read runs (the web included) and a write is refused with the way out named -- see
    [Permissions](ARCHITECTURE-permissions.md)."
  - Now: "In plan mode (your deny and ask rules first) a Read, Glob or Grep inside a working folder, a read-only Bash
    command, the read tools and the web run, a Read, Glob or Grep outside the working folders is asked about as in
    `default` (refused where nobody can answer, as in print mode), and a write (an Edit or Write of the plan file
    excepted), or any PowerShell command (one that only reads too), is refused with the way out named -- see
    [Permissions](ARCHITECTURE-permissions.md)."
  - The evidence: as for `docs/HANDBOOK.md:432-435`.
  - Corrected 2026-12-25, in 3.6.0.43.
- **`docs/STUDIO-workflows.md:192-193`**
  - Was: "An agent whose careful setting asks before commands cannot be asked during a run: nobody can answer, so
    each command is refused."
  - Now: "An agent whose careful setting asks before commands cannot be asked during a run: nobody can answer, so
    each command it would be asked about is refused. A Bash command that only reads (`git status`, `ls`, `cat`) is
    not asked about: every mode allows it, so it runs without consent, and it can read files outside the run's
    folder. Your rules still hold for it (a deny or ask rule for the command, a Read rule for a path Halo can read in
    it)."
  - The evidence: `halo_harness/permissions.py:1323` (the read-only Bash row allows in every mode), `:2155-2161` (a
    Bash command whose every part only reads gets that row, whatever folder it reads) and `:1998-2062`
    (`_decide_bash`: your deny and ask rules, and the Read rules for the paths it names, come before the mode);
    `halo_harness/crew/run_consent.py:70-79` (consent lifts only a mode's ask, so such a command needs none).
  - Corrected 2026-12-25, in 3.6.0.43.
- **`docs/STUDIO-workflows.md:196-198`**
  - Was: "Before the first step one line says who has it and whose asks will be refused (in a session whose own mode
    is `plan` or `dontAsk` it says that consent takes no effect: those modes refuse commands without asking); each
    step line counts the commands that ran under it."
  - Now: "Before the first step one line says who has it and whose asks will be refused (in a session whose own mode
    is `plan` or `dontAsk` it says that consent takes no effect: consent answers only a mode's ask about a command,
    and neither mode asks about one; in both a Bash command that only reads runs, as in every mode, and each command
    that `default` would ask about is refused); each step line counts the commands that ran under it."
  - The evidence: `halo_harness/permissions.py:1316-1331` (the mode table: in `plan` and `dontAsk` no row that a
    command gets is an ask, and the read-only Bash row allows in both), `:2058-2059` and `:2115-2116` (`plan`
    refuses a Bash command that does not only read, and every PowerShell call, before allow rules), `:2124-2137`
    (`dontAsk` turns the ask of a rule of yours into a refusal; print mode does too, and in a session with no card
    `halo_harness/agent/loop.py:6863` does); `halo_harness/perm_clamp.py:21-25` (a step's agent in such a session
    runs at its mode); `halo_harness/crew/run_consent.py:70-79` (consent lifts only a mode's ask). As for
    `docs/STUDIO-workflows.md:192-193`.
  - Corrected 2026-12-25, in 3.6.0.43.
- **`docs/STUDIO-workflows.md:219-222`**
  - Was: "Every other item is tested on stand-ins only today (the tests' scripted model in a scratch home): a call an
    ask rule of yours names, a path a Read or Edit rule denies, your own PreToolUse hook, a pack's policy, plan mode,
    `--restricted`, a tool the agent does not have, an agent's Write refused under consent, a helper and main."
  - Now: "Of the rest, an agent's Write refused under consent was seen in a real run on 3.6.0.42's tag, beside its
    Edit, in a home at `default`. Every other item is tested on stand-ins only today (the tests' scripted model in a
    scratch home): a call an ask rule of yours names, a path a Read or Edit rule denies, your own PreToolUse hook, a
    pack's policy, plan mode, `--restricted`, a tool the agent does not have, a helper and main."
  - The evidence: a real run on 3.6.0.42's tag, the one `docs/KNOWN-LIMITS.md` names for the same case:
    `halo workflows run bug-fix ... --allow-commands coder,tester`, on Windows, on one cloud model, in a home at
    `default`. Its receipt lists the coder's Edit and its Write refused in round 1 ("nobody could be asked"), and its
    record of the calls gives each the mode's ask ("mode 'default' would ask for this Write call
    (edit_write_in_workdir) -- no interactive prompt in print mode").
  - Corrected 2026-12-25, in 3.6.0.43.
- **`docs/STUDIO-workflows.md:234-236`**
  - Was: "there a run refuses its agents' changes and their commands (an agent never runs in a wider mode than its
    session);"
  - Now: "there a run refuses its agents' changes and every command they would be asked about (an agent never runs in
    a wider mode than its session; a Bash command that only reads still runs);"
  - The evidence: as for `docs/STUDIO-workflows.md:192-193`.
  - Corrected 2026-12-25, in 3.6.0.43.
- **`docs/PLANNER.md:174-176`**
  - Was: "a coder that asks before commands has every command refused in a run unless you tick it on Run it's form
    for that run"
  - Now: "a coder that asks before commands has each command it would be asked about refused in a run (a Bash
    command that only reads still runs) unless you tick it on Run it's form for that run"
  - The evidence: as for `docs/STUDIO-workflows.md:192-193`.
  - Corrected 2026-12-25, in 3.6.0.43.
- **`docs/CREW-FORMATS.md:44`**
  - Was: "`ask-changes`: every edit and every command waits for your OK (the `default` mode) · `ask-commands`: edits
    go ahead, a command waits (`acceptEdits`)"
  - Now: "`ask-changes`: every edit, and every command but a Bash command that only reads, waits for your OK (the
    `default` mode) · `ask-commands`: an edit in the working folder goes ahead (an Edit, Write or NotebookEdit there,
    and a Bash command made of `mkdir`, `touch`, `rm`, `rmdir`, `mv` and `cp`, with `cd`, `pushd` or `popd` among
    them or not, that Halo reads as staying in it), and all else that waits in `ask-changes` still waits
    (`acceptEdits`)"
  - The evidence: `halo_harness/crew/spec.py:20` (the careful values are the modes `default`, `acceptEdits` and
    `auto`); `halo_harness/permissions.py:1318-1331` (those two modes differ only in an edit in a working folder),
    `:1243`, `:2159-2160` and `:2248-2297` (a Bash command made of those six, `cd`, `pushd` and `popd` passed over,
    that stays in a working folder is such an edit; PowerShell has no such case); as for
    `docs/STUDIO-workflows.md:192-193` (a Bash command that only reads). The words of `ask-commands` had said that
    every edit goes ahead and every command waits: an edit outside the working folder waits, and those six commands
    in it do not.
  - Corrected 2026-12-25, in 3.6.0.43.
- **`docs/TROUBLESHOOTING.md:303-307`**
  - Was: "`-p` has no interactive card -- an `ask`-category decision (per the mode table in `docs/ARCHITECTURE.md`) is
    answered as a clean **deny**, naming what would have been asked and a suggested rule, surfaced both as a
    tool_result the model sees and in the `json` result object's `permission_denials` array."
  - Now: "`-p` has no interactive card -- an `ask`-category decision (per the mode table in
    [ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md)) is answered as a clean **deny**, naming what would
    have been asked and a suggested rule, surfaced both as a tool_result the model sees and in the `json` result
    object's `permission_denials` array. One exception since 3.6.0.43: the mode table's ask of a TaskStop that names
    nothing running is answered as an allow, and the call goes on as any allowed call (a pack's policy and your own
    hooks still apply): run, it stops nothing, the model gets the tool's own error, and nothing is listed
    ([ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md#a-taskstop-that-names-nothing-running-36043))."
  - The evidence: at tag `v3.6.0.42` `docs/ARCHITECTURE.md` holds no mode table (it lists the architecture pages;
    the table is in `docs/ARCHITECTURE-permissions.md`). In print mode `halo_harness/permissions.py:2365-2369` makes
    the mode's ask a refusal, and `halo_harness/agent/loop.py:6725-6735` records a refusal for `permission_denials`.
    The exception is 3.6.0.43's: `halo_harness/agent/policy_gate.py` (`_stops_nothing`; for `_nobody_answers` a
    refusal is a decision nobody answers), tested in `tests/test_policy_gate.py`. It is the one in `halo -p`: the
    only other lift of a print-mode refusal is a workflow run's command consent
    (`halo_harness/crew/run_consent.py:70-79`), which only Studio's Run it and `halo workflows run` give
    (`halo_harness/crew/flow_run.py:45`, `halo_harness/workflows_cli.py:107`).
  - Corrected 2026-12-25, in 3.6.0.43.
- **`docs/COMMANDS-main-misc.md:169-173`**
  - Was: "In print mode, an "ask" decision that would otherwise be auto-denied is instead sent to this tool
    (`{tool_name, tool_input, reason}`); a `{"behavior": "allow"|"deny"}` reply (or bare `allow`/`deny` text) decides
    it. No reply, an unreachable tool, or `--permission-prompts none` falls back to the ordinary auto-deny."
  - Now: "In print mode the permission engine has already turned the mode table's ask, and an ask rule's, into a
    refusal, and a refusal is never sent to this tool. The tool is asked about an ask of the run's own session (a
    helper's ask is never sent to it) that comes from elsewhere, where the engine allows what is asked about: an
    armed pack policy's ask (about the call, or about a pre-run command of an untrusted skill the call loads) or a
    `PreToolUse` hook's `ask`, once no `PermissionRequest` hook has decided it. In a supervised job whose asks are
    parked (`supervise.asks: park`, [SUPERVISE.md](SUPERVISE.md)) such an ask waits in Attention instead. The tool
    gets `{tool_name, input, tool_input, tool_use_id, reason}` (`tool_input` is `input` again); a
    `{"behavior": "allow"|"deny"}` reply (an allow's `updatedInput` is used, a deny's `message` is its reason) or
    bare `allow`/`deny` text decides it. No reply, an unreachable tool, an error result, any other reply, a `TOOL`
    not in that form, or `--permission-prompts none` falls back to the ordinary auto-deny."
  - The evidence: `halo_harness/permissions.py:2133-2137` and `:2365-2369` (in print mode an ask rule's ask and the
    mode table's are refusals); `halo_harness/agent/loop.py:6725-6735` (a refusal is refused at once, asking no hook
    and no tool) and `:6736-6869` (an ask: the `PermissionRequest` hook first, then, in a session that is not
    interactive and gets no live card, the tool); `halo_harness/agent/policy_gate.py:237-238` (`:174-175` at the
    tag: a pack's ask stands only over a call the engine does not refuse); `halo_harness/tools/skill_gate.py:64-74`
    and `:140-151` (a pack's ask about an untrusted skill's pre-run command makes the call an ask);
    `halo_harness/agent/loop.py:6716-6720` (a `PreToolUse` hook's ask, never over a refusal) and `:1232` (the tool is
    read from the session's own flags; `halo_harness/agent/subagent.py:799-801` and `:903-904`: a helper's flags
    carry none); `halo_harness/supervise/asks.py:53-54` (a parked job's session waits as an interactive one does);
    `halo_harness/agent/loop.py:7004-7055` (what the tool is sent, and which replies decide).
  - Corrected 2026-12-25, in 3.6.0.43.
- **`docs/COMMANDS-main-misc.md:176-177`**
  - Was: "`none` (the default either way) auto-denies every print-mode ask, as before. `host` consults
    `--permission-prompt-tool` when one is given."
  - Now: "`none` sends nothing to `--permission-prompt-tool`: an ask that would go to it is denied at once, as with
    no tool given. `host`, and leaving the flag out, send it such an ask when a tool is given. Either way, in print
    mode the ask of the mode table or of an ask rule is denied before any of this, with one exception since
    3.6.0.43: the mode table's ask of a TaskStop that names nothing running is answered as an allow, and the call
    goes on as any allowed call
    ([ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md#a-taskstop-that-names-nothing-running-36043))."
  - The evidence: `halo_harness/cli.py:187` (`--permission-prompts` defaults to no value) and
    `halo_harness/agent/loop.py:6823` (the tool is asked unless the flag says `none`): with a tool given and the
    flag left out, the tool is asked, so `none` is not the default. The exception: as for
    `docs/TROUBLESHOOTING.md:303-307`.
  - Corrected 2026-12-25, in 3.6.0.43.
- **`docs/ARCHITECTURE-runtime.md:140-146`**
  - Was: "A foreground child of an **interactive** parent gets genuinely live, answerable permission cards (...); a
    background child, or any child in print mode, falls back to an immediate deny (recorded in `permission_denials`)
    since there is no live stream to show a card on."
  - Now: "A child of an **interactive** parent, a background one too, gets genuinely live, answerable permission
    cards (...; `_bg_run` forwards a background child's asks to the parent's live event queue), unless it is a
    foreground child its caller gives no live stream (a `context: fork` or `agent` Skill's, for one). Any other
    child, a child of a parent that is not interactive among them, gets an immediate deny where a card would be
    (recorded in `permission_denials`), since there is no live stream to show a card on; in print mode the child's
    engine has already made the mode table's ask and an ask rule's a deny. A TaskStop that names nothing running is
    not refused there: where nobody could answer its mode's ask, it is allowed and goes on as any allowed call (run,
    it stops nothing, and nothing is recorded;
    [ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md#a-taskstop-that-names-nothing-running-36043))."
  - The evidence: `halo_harness/agent/subagent.py:930` (a child of an interactive parent gets live asks, background
    or not), `:2174-2193` (`_bg_run` forwards a background child's asks to the parent's `_event_sink`),
    `:2040-2041` and `:1788-1789` (a foreground child its caller gives no live stream gets none;
    `halo_harness/tools/skill.py:140` starts a `context: fork` or `agent` Skill's child so) and `:784` (a child's
    engine is in print mode when its parent's is); `halo_harness/agent/loop.py:6815-6869` (with no card, the
    immediate deny). The TaskStop: as for `docs/TROUBLESHOOTING.md:303-307`. The module's own docstring
    (`subagent.py:38-43`) still says a background child keeps the immediate deny; the code is as above.
  - Corrected 2026-12-25, in 3.6.0.43.
  - Corrected again 2026-12-25, in 3.6.0.44: "nothing is recorded" said more than is so (no refusal is recorded;
    the call and the tool's error are kept in the agent's own record). The "Now" above stays as the page read then.

### A line Halo prints, and a test's comment

- **`halo_harness/crew/run_consent.py:173`** (printed before a run's first step when consent is given in a session at
  `plan` or `dontAsk`)
  - Was: "Consent for this run: none takes effect: your session's mode ({session_mode}) refuses commands."
  - Now: "Consent for this run: none takes effect: your session's mode ({session_mode}) never asks about a command,
    and consent answers only a mode's ask (a Bash command that only reads needs no consent in any mode)."
  - The evidence: as for `docs/STUDIO-workflows.md:196-198`. `tests/test_crew_flow_run.py` holds the line, at `plan`
    and at `dontAsk`.
  - Corrected 2026-12-25, in 3.6.0.43.
- **`tests/test_tool_modes.py:46-47`** (a comment over the table of each tool's answer by mode)
  - Was: "Inputs: a path inside the project, a Bash/PowerShell command that writes (a read-only one is allowed in
    every mode)."
  - Now: "Inputs: a path inside the project, a Bash/PowerShell command that writes (a Bash command that only reads is
    allowed in every mode; Halo has no read-only list for PowerShell, so a PowerShell command that only reads gets
    the same row as one that writes)."
  - The evidence: as for `docs/ARCHITECTURE-permissions.md:13-16`.
  - Corrected 2026-12-25, in 3.6.0.43.

### The released notes

Each line below is unchanged in [CHANGELOG.md](../CHANGELOG.md), and in the packaged copy while its version is among
the 12 newest; the correction is added under its paragraph.

- **`CHANGELOG.md:17-18`** (3.6.0.42)
  - Was, and stays: "The pages are corrected where a reading of 3.6.0.41 found them saying more or less than the
    record, each with an entry in ..."
  - Added: "Correction (2026-12-25, in 3.6.0.43): not every such place. Two faults that reading found stood at this
    tag: the places that put real runs on 3.6.0.38's code, which ran on its code before its tag, and the limits
    page's Linux line, which left out the going back shown on 3.6.0.41's version commit. 3.6.0.43 corrects six places
    of the first and that line, each with its entry in `docs/CORRECTIONS.md`."
  - The evidence: the reading of 3.6.0.41's tag kept in `rc3641` found "3.6.0.38's code" in `docs/GUEST.md:24`,
    `docs/KNOWN-LIMITS.md:16-17` and this list, and the Linux line (`docs/KNOWN-LIMITS.md:323-327` then); at tag
    `v3.6.0.42` `docs/GUEST.md` is as at `v3.6.0.41`, `docs/KNOWN-LIMITS.md:16-17` reads as it did, its Linux line
    (`:355-359`) is word for word the one of `v3.6.0.41`, and the 3.6.0.42 section of this list has an entry for
    neither (the gate's NF42-A1). As for `docs/GUEST.md:10-12` and `docs/KNOWN-LIMITS.md:355-359` above.
  - Corrected 2026-12-25, in 3.6.0.43.
- **`CHANGELOG.md:27-28`** (3.6.0.42)
  - Was, and stays: "On the list OpenRouter served on 2026-12-24, four free models won every band for an agent with
    no special needs."
  - Added: "Correction (2026-12-25, in 3.6.0.43): one free model won every band, not four. The pick, run again by a
    saved script over the model index the 3.6.0.41 runs kept, gives `or:z-ai/glm-5.3:free` in the low, mid and high
    bands, each time level on the band's own rule with the three other free rows and ahead of
    `or:~z-ai/glm-latest:free` by name; its mid band's reason is the one the three runs recorded."
  - The evidence: the pick run again on 2026-12-25 (the script and its whole output are kept with the record): the
    code of tag `v3.6.0.42`, read only, over the index kept in the `rc3641` runs' scratch home (297 rows, all
    OpenRouter's), for an agent with no special needs. With the free rows put back as 3.6.0.41 had them, 256
    candidates, 4 of them free OpenRouter rows, and those four level at the top of each band; with 3.6.0.42's own
    pick, `or:meta-llama/llama-3.1-8b-instruct` in each band. `rc3641/A`, `B` and `C` record the tester on
    `or:z-ai/glm-5.3:free` with the reason "no special needs, the best cheap, fast model within 3x the cheapest
    (free); same score as or:~z-ai/glm-latest:free: by name", the words the script gives for the mid band. The
    script weighs no tool gate, no local model and nothing learned (the index holds no local row), and it takes an
    OpenRouter key as present, as it was in the runs (their calls reached OpenRouter, answered HTTP 429).
  - Corrected 2026-12-25, in 3.6.0.43.
- **`CHANGELOG.md:54-60`** (3.6.0.42)
  - Was, and stays: "The pages are set right where a reading of 3.6.0.41 found them saying more or less than the
    record. ... has an entry for each place."
  - Added: "Correction (2026-12-25, in 3.6.0.43): not every place that reading found. Two of its faults stood at this
    tag, with no entry: the places that put real runs on 3.6.0.38's code, which ran on its code before its tag, and
    the limits page's Linux line, which left out the going back shown on 3.6.0.41's version commit. 3.6.0.43 corrects
    six places of the first and that line, each with its entry in `docs/CORRECTIONS.md`."
  - The evidence: as for `CHANGELOG.md:17-18`.
  - Corrected 2026-12-25, in 3.6.0.43.
- **`CHANGELOG.md:92-96`** (3.6.0.41)
  - Was, and stays: "Correction (2026-12-24, in 3.6.0.42): not each place. Some still said less than the real runs had
    shown, ... and some more than the evidence, among them the line that a session export carries no provider key.
    3.6.0.42 corrects them, each with its entry in `docs/CORRECTIONS.md`."
  - Added: "Correction (2026-12-25, in 3.6.0.43): not all of them. Two faults that the reading of 3.6.0.41's tag
    found stood at 3.6.0.42's tag: the places that put real runs on 3.6.0.38's code, which ran on its code before its
    tag, and the limits page's Linux line, which left out the going back shown on 3.6.0.41's version commit. 3.6.0.43
    corrects six places of the first and that line, each with its entry in `docs/CORRECTIONS.md`."
  - The evidence: as for `CHANGELOG.md:17-18`; the gate's NF42-A1 names this line with `CHANGELOG.md:17-18`, `:54`
    and `:60`, and the first form of 3.6.0.43's notes added a correction under the paragraphs of those three only.
  - Corrected 2026-12-25, in 3.6.0.43.
- **`CHANGELOG.md:1135-1136`** (3.6.0.36)
  - Was, and stays: "With the Steer button gone from the head there is no one-click way to main's Pause and Stop when
    no row of main is in view."
  - Added: "Correction (2026-12-25, in 3.6.0.43): there is one. Outside a guest session, the head's Screenshot opens
    the Steer box, which, with no agent pinned or chosen as its target, speaks to main and holds main's Pause and
    Stop; the same press captures the screen of the machine the session's harness runs on, for your next steer (read
    in the code)."
  - The evidence: as for `docs/KNOWN-LIMITS.md:206-207` above, and
    `halo_harness/studio/ui/src/routes/session/LiveHead.tsx:43` (Screenshot cannot be pressed in a guest session).
    The press, the box's target, its Pause and Stop and its opening are the same lines at tag `v3.6.0.36`. Read, not
    run.
  - Corrected 2026-12-25, in 3.6.0.43.
- **`CHANGELOG.md:1490`** (3.6.0.31)
  - Was, and stays: "Sent once: a session on a cloud model stops sending the same thing twice, about a quarter less
    in each call of main."
  - Added: "Correction (2026-12-25, in 3.6.0.43): no per cent is stated for this. "About a quarter" is Halo's own
    count in the checks' home (the first bullet below), not a record of real asks."
  - The evidence: as for `docs/KNOWN-LIMITS.md:24-27`; 3.6.0.31's own notes: "No real cloud model was called".
  - Corrected 2026-12-25, in 3.6.0.43.
- **`CHANGELOG.md:1494-1501`** (3.6.0.31)
  - Was, and stays: "**A cloud session's request is about a quarter smaller.** ... Measured on the checks' own home:
    a first request on a 200k cloud model went from about 17,580 tokens to about 13,830 (...); a one-line ask from
    about 53,000 bytes to about 38,200. ..."
  - Added: "Correction (2026-12-25, in 3.6.0.43): no per cent is stated for real use. "About a quarter" rests on the
    figures above, Halo's own count (characters / 3.5) and bytes in the checks' home, with no real cloud model
    called; what the real runs that kept their rows show is on `docs/KNOWN-LIMITS.md`."
  - The evidence: `docs/MODELS-prompt-diet.md` gives the count (Halo's own tokens, characters / 3.5, in the budget
    test's home); as for `docs/KNOWN-LIMITS.md:24-27`.
  - Corrected 2026-12-25, in 3.6.0.43.
- **`CHANGELOG.md:1538-1541`** (3.6.0.30)
  - Was, and stays: "Your goal and your decisions stay yours: a reader's change cannot rewrite them, and a question
    you left unanswered stays open."
  - Added, under the correction of 3.6.0.33 already there: "Correction (2026-12-25, in 3.6.0.43): the readers are
    two calls on the plan's own model, each without the other's answer: a second assessment, not independent
    evidence."
  - The evidence: `halo_harness/crew/plan_review.py:166-178`: one call for each reader, both on the plan's own
    model, each sent the same record and neither the other's reply. The line named a reader without saying so.
  - Corrected 2026-12-25, in 3.6.0.43.
- **`CHANGELOG.md:1545-1547`** (3.6.0.30)
  - Was, and stays: "The plan's cap holds: when the first reader's call takes the plan to its cap, what that reader
    said is kept and a note says the second was not asked."
  - Added: "Correction (2026-12-25, in 3.6.0.43): the readers are two calls on the plan's own model, each without the
    other's answer: a second assessment, not independent evidence."
  - The evidence: as for `CHANGELOG.md:1538-1541`.
  - Corrected 2026-12-25, in 3.6.0.43.
- **`CHANGELOG.md:1561-1563`** (3.6.0.30)
  - Was, and stays: "A second model for the readers, talking an objection through, versions of a plan, a setup
    proposed by a model."
  - Added: "Correction (2026-12-25, in 3.6.0.43): the readers of this release are two calls on the plan's own model,
    each without the other's answer: a second assessment, not independent evidence."
  - The evidence: as for `CHANGELOG.md:1538-1541`.
  - Corrected 2026-12-25, in 3.6.0.43.
- **`CHANGELOG.md:1567-1569`** (3.6.0.30)
  - Was, and stays: "Two reviews on a real cloud model were run by hand (two calls each): the two readers raised
    different, concrete objections, and none was about the form of the plan."
  - Added: "Correction (2026-12-25, in 3.6.0.43): the two readers are two calls on the plan's own model, each without
    the other's answer: their different objections are a second assessment, not independent evidence."
  - The evidence: as for `CHANGELOG.md:1538-1541`.
  - Corrected 2026-12-25, in 3.6.0.43.

## Corrected in 3.6.0.42 (2026-12-24)

Every place is the file and line as of tag `v3.6.0.41`. Each of these said more or less than its evidence: some left
out real runs that the record holds, or a mark that one of them drew; one counted as done a pair that was not; two
left out what a release's own notes name as not run; one said of every stop what holds of the session's own stop;
one named what decides a call without an enabled pack's policy, and two limits had no link to what these rules
decide; one said that the session export carries no provider key, where the redactor it names is best-effort; four
figures were given in GB where the record has GiB. Some entries of this list stood wrong too: they are set right in
place, each with its entry below. The real runs are named by their folders in the record: `rc3633`, `rc3634`,
`rc3635`, `rc3639` and `rc3640` (made to validate 3.6.0.33, 3.6.0.34, 3.6.0.35, 3.6.0.39 and 3.6.0.40),
`sitting_2026-12-23` (on 3.6.0.40) and the builder's own checks `r3638`, `demo3_3632` and `demo4_3632`. Each was made
before the tag of 3.6.0.41. The dates in this section are the day its corrections were written; the release's own
date is in the heading of its notes in [CHANGELOG.md](../CHANGELOG.md).

### The pages

- **`docs/KNOWN-LIMITS.md:24-27`**
  - Was: "counted 25 to 32 per cent fewer prompt tokens where both sides did an ask with the same tools, and in each
    of them 7 to 13 of the 20 pairs did not;"
  - Now: "counted 25 to 32 per cent fewer prompt tokens where both sides did an ask with the same tools, and in each
    of them 7 to 14 of the 20 pairs did not;"
  - The evidence: `rc3633/sent_once_10`: its count says 7 pairs passed and 13 failed, and one of the 7 (the `plain`
    ask of the model that answered "HTTP 404: OpenRouter has no such model or endpoint." to every ask) has that answer
    on both sides and no prompt tokens: its check took the answer as done. So on 3.6.0.33, 14 of the 20 pairs did not
    do an ask with the same tools; in the same folders of `rc3634`, `rc3639` and `rc3640`, 9, 8 and 7. The per cent
    figures stand (25.0 to 32.2): that pair gave none.
  - Corrected 2026-12-24, in 3.6.0.42.
- **`docs/KNOWN-LIMITS.md:27-28`**
  - Was: the list without an item for 3.6.0.34's changes.
  - Now: added, nothing removed: "of 3.6.0.34's changes: the line `--worktree` prints when Halo cannot make the
    worktree (only the function that words it is tested), and a model given the Agent tool's words for a kept
    worktree ("own worktree"): whether a model reads them differently is not known;"
  - The evidence: 3.6.0.34's notes name both as not run (`CHANGELOG.md:1142-1144`); the page did not have them.
  - Corrected 2026-12-24, in 3.6.0.42.
- **`docs/KNOWN-LIMITS.md:43-47`**
  - Was: "a failed run's red ✕ drawn in a real run, and the Agent panel's pill and the Activity panel's timeline of a
    real run (real runs from Studio on 3.6.0.40, driven by a script, drew the marks of a success and of a run that ran
    to its end without one, and the stopped ■ on the Feed in one of the two stopped runs);"
  - Now: "the Agent panel's pill and the Activity panel's timeline of a real run (real runs from Studio on 3.6.0.40,
    driven by a script, drew the marks of a success and of a run that ran to its end without one, the stopped ■ on
    the Feed in one of the two stopped runs, and the red ✕ on the Feed in one run that failed at its first step);"
  - The evidence: `sitting_2026-12-23/A_attempt2`: on the installed 3.6.0.40, on Windows, a script pressed Run it in
    Studio's page, in Halo's own headless browser. The run failed at step 1, where its coder's model answered HTTP
    404 (its receipt: "failed · task: not known · verified: none · not a success"). The look at the Feed at its end
    found the tag of the run's own row drawn as "✕ plan-a-small-co", its ✕ in the page's colour for a fault
    (`--bad`), and the line "ERR ✕ plan-a-small-co failed · task: not known · verified: none · not a success". The
    item read only the runs started through Studio's routes.
  - Corrected 2026-12-24, in 3.6.0.42.
- **`docs/KNOWN-LIMITS.md:48-49`**
  - Was: "of 3.6.0.41's changes: a hand-out worker's numbers in Session's Timeline and Cost (driven in a headless
    Chrome on stand-ins);"
  - Now: "of 3.6.0.41's changes: a hand-out worker's numbers in Session's Timeline and Cost, and the line of numbers
    on every other Halo agent's lane there ("N calls · X in · Y out") (both driven in a headless Chrome on
    stand-ins);"
  - The evidence: 3.6.0.41's notes give every other Halo agent's lane that line, shown with stand-ins (a test in
    headless Chrome on Linux), not in a real run (`CHANGELOG.md:34-37`); the item named the worker's numbers only.
  - Corrected 2026-12-24, in 3.6.0.42.
- **`docs/KNOWN-LIMITS.md:88-89`**
  - Was: "**A stop in the instant after a cost cap cut a call is reported as the cap.** The run ends either way and is
    not a success either way; only the reason it gives is the cap's, not "stopped by you"."
  - Now: "**A stop of the session (Ctrl+C in a terminal run, say) in the instant after a cost cap cut a call is
    reported as the cap.** The run ends either way and is not a success either way; only the reason it gives is the
    cap's, not "stopped by you". A stop on the run's own row (Studio's Stop for the run, or Studio closing) is not:
    such a run ends `stopped by you` (read in the code, not run)."
  - The evidence: read in the code (`crew/runner_session.py`, `stopped()`, and `crew/runner.py`): the session's stop
    is not counted once the run's cap watcher has cut a call, since the watcher cuts through that same stop; a stop
    written on the run's own row, which 3.6.0.40 made the runner read, counts whatever the cap did, and the runner
    then ends the run "stopped by you" before it looks at the cap. The limit said it of every stop.
  - Corrected 2026-12-24, in 3.6.0.42.
- **`docs/KNOWN-LIMITS.md:101-108`**
  - Was: "**Of what consent never lifts, five cases were seen in real runs** on 3.6.0.39 (on Windows, on one cloud
    model), each case in its own run," and "a later run in the same home without consent, after one with it: every
    command refused. A call that an ask rule names,"
  - Now: "**Of what consent never lifts, five cases were seen in real runs** on 3.6.0.39 and again on 3.6.0.40 (on
    Windows, on one cloud model), each case in its own run," and "a later run in the same home without consent, after
    one with it: every command refused. Each but the ask rule's case was seen on 3.6.0.33 and 3.6.0.34 too, and that
    one on 3.6.0.35. A call that an ask rule names,"
  - The evidence: `rc3640/C`, `D`, `E`, `E_attempt2`, `K` and `N` on 3.6.0.40; the same folders of `rc3633` and
    `rc3634` but `E_attempt2`; `rc3635/K` on 3.6.0.35; all on Windows, on the cloud model of the runs on 3.6.0.39.
    Deny rules for Python commands refused each command they matched (19 on 3.6.0.40, 9 on 3.6.0.33, 6 on 3.6.0.34). A
    command that would append to a file where an ask rule for changes points was refused on 3.6.0.35 and on 3.6.0.40,
    its refusal naming the mode's ask; on 3.6.0.33 that case's run made no call, and on 3.6.0.34 its commands ran,
    none refused. Beside a named agent every refusal was the unnamed one's (13, 10 and 8), while the named one's
    commands ran. A later run without consent, after one with it, had every command refused (18, 8 and 10). In a home
    at `default` the Edits asked were refused (6 and 1 in the two runs on 3.6.0.40, 7 on 3.6.0.33, 4 on 3.6.0.34).
    The limit named the runs on 3.6.0.39 only.
  - Corrected 2026-12-24, in 3.6.0.42.
- **`docs/KNOWN-LIMITS.md:130-133`**
  - Was: "**The exit codes of `halo workflows run`: real runs on 3.6.0.39 recorded 0, 1 and 2** (ten runs, on Windows,
    on one cloud model, driven by a script: 0 once; 1 once, a run stopped with Ctrl+C; 2 eight times); 3 was not
    recorded there. One real run on 3.6.0.33, one on 3.6.0.34 and one on 3.6.0.40 recorded a 3"
  - Now: "**The exit codes of `halo workflows run`: real runs on 3.6.0.39 and on 3.6.0.40 recorded 0, 1 and 2** (on
    Windows, on one cloud model, driven by a script: on 3.6.0.39 ten runs, 0 once, 1 once (a run stopped with
    Ctrl+C), 2 eight times; on 3.6.0.40 eleven runs, 0 twice, 1 once (a run stopped with Ctrl+C), 2 eight times); 3
    was not recorded there. One real run on 3.6.0.33, one on 3.6.0.34 and one more on 3.6.0.40 recorded a 3"
  - The evidence: `rc3640/A`, `B`, `C`, `D`, `E`, `E_attempt2`, `G`, `K`, `N` and `S`, and `rc3640/plan_5e_4b`:
    eleven real runs of `halo workflows run` on 3.6.0.40, on Windows, on one cloud model, driven by a script, each
    with the code it exited with saved beside it: 0 in `B` and `plan_5e_4b`, 1 in `S` (stopped with Ctrl+C, typed into
    its terminal by the script that drove it), 2 in the other eight. The limit named the runs on 3.6.0.39 only.
  - Corrected 2026-12-24, in 3.6.0.42.
- **`docs/KNOWN-LIMITS.md:162-166`**
  - Was: "The real runs from Studio were started through its own routes by a script, on Windows, on 3.6.0.33,
    3.6.0.34, 3.6.0.39 and 3.6.0.40: each time five runs with pictures of the page at each run's end (a success, three
    that ran to their end without one, one stopped; on 3.6.0.40 two of them were run again), and two more, one after
    the other, in one Studio."
  - Now: "The real runs from Studio were started by a script, on Windows. Through its own routes: on 3.6.0.33,
    3.6.0.34, 3.6.0.39 and 3.6.0.40, each time five runs with pictures of the page at each run's end (a success, three
    that ran to their end without one, one stopped; on 3.6.0.40 two of them were run again), and two more, one after
    the other, in one Studio; and runs on 3.6.0.32. By a press of Run it in the page, in Halo's own headless browser:
    one run on 3.6.0.40, which failed at its first step."
  - The evidence: `sitting_2026-12-23/A_attempt2` (as for `docs/KNOWN-LIMITS.md:43-47`): the script ticked the
    agents in Run it's form and pressed Run it in the page, and the page posted exactly those ticks as the run's
    command consent. `demo3_3632` (one run) and `demo4_3632` (two runs, one after the other): on 3.6.0.32's code, on
    Windows, on one cloud model, started through Studio's Run it route (HTTP 202), with pictures of the page. The
    sentence said that every real run from Studio was started through its routes, and it named none before 3.6.0.33.
  - Corrected 2026-12-24, in 3.6.0.42.
- **`docs/KNOWN-LIMITS.md:302-304`**
  - Was: "it said 12.1 GB where Ollama had it loaded in 7.2 GB at a window twice as large, and for one Qwen 4 model
    30.9 GB where Ollama had it loaded in 20.1 GB."
  - Now: "it said 12.1 GiB where Ollama had it loaded in 7.2 GiB at a window twice as large, and for one Qwen 4 model
    30.9 GiB where Ollama had it loaded in 20.1 GiB."
  - The evidence: `r3638`: its record gives these figures in GiB: Halo's arithmetic 12.1 GiB at 8,192 where Ollama had
    the model loaded in 7.15 GiB at 16,384, and 30.93 GiB at 8,192 where Ollama had the other loaded in 20.14 GiB. The
    same figures in 3.6.0.38's notes have a correction line now (below).
  - Corrected 2026-12-24, in 3.6.0.42.
- **`docs/KNOWN-LIMITS.md:379-383`**
  - Was: the limit without a link to what these rules decide.
  - Now: added at its end: "What these rules decide, and what they do not:
    [ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md#what-these-rules-decide-and-what-they-do-not)."
  - The evidence: the limit says where a rule of your user settings points; the page's only link to what rules decide
    stood under the workflows' limits (`docs/KNOWN-LIMITS.md:100`), and this limit's section had none.
  - Corrected 2026-12-24, in 3.6.0.42.
- **`docs/KNOWN-LIMITS.md:386-389`**
  - Was: "in one real failed page open on 3.6.0.39 and one on 3.6.0.40 (each on Windows:"
  - Now: "in one real failed page open on each of 3.6.0.33, 3.6.0.34, 3.6.0.39 and 3.6.0.40 (each on Windows:"
  - The evidence: `rc3633/token_15` and `rc3634/token_15`: on 3.6.0.33 and on 3.6.0.34 the same open after Studio's
    stop was refused (net::ERR_CONNECTION_REFUSED); each error line named the address up to its port, then "(the rest
    of the address is left out of this line)", and a search found the token 0 times in the error's whole text, in the
    run's scratch home and folder, in the browser's scratch profile and in everything the script that drove it
    printed. The limit named the runs on 3.6.0.39 and 3.6.0.40 only.
  - Corrected 2026-12-24, in 3.6.0.42.
- **`docs/KNOWN-LIMITS.md:428-433`**
  - Was: "Nothing but the permission mode and your own permission rules and hooks stands between a model's own tools
    and `~/.halo/config.json`: where no rule or hook of yours decides it," and "A changed command runs from the next
    session."
  - Now: "Nothing but the permission mode, your own permission rules and hooks, and an enabled pack's policy stands
    between a model's own tools and `~/.halo/config.json`: where no rule, hook or pack's policy decides it," and "A
    changed command runs from the next session. What these rules decide, and what they do not:
    [ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md#what-these-rules-decide-and-what-they-do-not)."
  - The evidence: `docs/ARCHITECTURE-permissions.md:9-10` names an enabled pack's policy among what decides a tool
    call, and its lines 168-176 say that an armed pack's policy is asked first, before the engine
    (`agent/policy_gate.py` agrees); the sentence left it out. This limit's section had no link to what these rules
    decide.
  - Corrected 2026-12-24, in 3.6.0.42.
- **`docs/STUDIO-workflows.md:122-125`**
  - Was: "and the stopped ■ on the Feed in one of two runs stopped from Studio; a failed run's ✕ has not been seen
    drawn in a real run ([KNOWN-LIMITS.md](KNOWN-LIMITS.md#studio))."
  - Now: "and the stopped ■ on the Feed in one of two runs stopped from Studio; in one more, which failed at its first
    step, the Feed drew the red ✕ ([KNOWN-LIMITS.md](KNOWN-LIMITS.md#studio))."
  - The evidence: `sitting_2026-12-23/A_attempt2`, as for `docs/KNOWN-LIMITS.md:43-47`.
  - Corrected 2026-12-24, in 3.6.0.42.
- **`docs/STUDIO-workflows.md:211-216`**
  - Was: "an agent's Edit refused under consent in a home at `default` (3.6.0.32, and again on 3.6.0.39), and on
    3.6.0.39 (on Windows, on one cloud model) a deny rule, a command that writes where an ask rule for changes points
    (its refusal names the mode's ask, not the rule), another agent of the run (every command of the agent not named
    refused while the named one's ran) and a later run without consent after one with it (every command refused)."
  - Now: "an agent's Edit refused under consent in a home at `default` (first on 3.6.0.32), a deny rule, a command
    that writes where an ask rule for changes points (its refusal names the mode's ask, not the rule), another agent
    of the run (every command of the agent not named refused while the named one's ran) and a later run without
    consent after one with it (every command refused). Each of the five was seen on 3.6.0.39 and again on 3.6.0.40
    (on Windows, on one cloud model), and each but the ask rule's on 3.6.0.33 and 3.6.0.34 too (that one on
    3.6.0.35)."
  - The evidence: the runs named for `docs/KNOWN-LIMITS.md:101-108`.
  - Corrected 2026-12-24, in 3.6.0.42.
- **`docs/STUDIO-session.md:142-143`**
  - Was: "The file carries no provider key (every text passes the same redactor as `halo export --sanitize`) and no
    path under a home folder (it reads `~`)."
  - Now: "Every text in the file passes the same redactor as `halo export --sanitize`, and a path under a home folder
    reads `~`. The redactor is best-effort: it takes out the key shapes it knows by their prefix, a `NAME=value` or
    `"name": "value"` value whose name looks like a secret, the value of an authorization, API-key or cookie header,
    a private key block, a JSON web token, a token or a password in an address, a long random-looking token, and the
    current value of each variable of this process whose name looks like a secret. A key of another shape, kept under
    a name that does not look like a key, can pass: read the file before you share it. In the tests a planted fake
    key was masked (tested on stand-ins; no real export was searched for this release)."
  - The evidence: read in the code: the session export runs every text through `privacy_redact.redact`, and the
    redaction it builds on calls itself best-effort, never a security boundary (`halo_harness/redact.py`). It takes
    out the shapes it knows; a key of another shape, under a name that does not look like a key, passes. Its test
    plants a fake key and finds it masked (`tests/test_session_trace.py`): stand-ins only, no search of a real
    export. The bug report's like sentence was corrected so in 3.6.0.34 (the entry for
    `docs/COMMANDS-sessions.md:322-323`, below).
  - Corrected 2026-12-24, in 3.6.0.42.

### The released notes

Each line below is unchanged in [CHANGELOG.md](../CHANGELOG.md), and in the packaged copy while its version is among
the 12 newest; the correction is added under its paragraph.

- **`CHANGELOG.md:18-20`** (3.6.0.41)
  - Was, and stays: "The pages said less than real runs had shown in many places, and more than the evidence in a
    few. Each place is corrected, ..."
  - Added: "Correction (2026-12-24, in 3.6.0.42): not each place. Some still said less than the real runs had shown,
    among them the limits page's line on the failed page opens that kept Studio's launch token out of their error
    lines (it named those on 3.6.0.39 and 3.6.0.40, not the same check on 3.6.0.33 and 3.6.0.34), and some more than
    the evidence, among them the line that a session export carries no provider key. 3.6.0.42 corrects them, each
    with its entry in `docs/CORRECTIONS.md`."
  - The evidence: the entries of this section; `rc3633/token_15` and `rc3634/token_15`, as for
    `docs/KNOWN-LIMITS.md:386-389`; the code read for `docs/STUDIO-session.md:142-143`.
  - Corrected 2026-12-24, in 3.6.0.42.
- **`CHANGELOG.md:73-77`** (3.6.0.41)
  - Was, and stays: "Six lines of released notes have a dated correction line under them, here and in the packaged
    copy `halo whatsnew` prints:"
  - Added: "Correction (2026-12-24, in 3.6.0.42): not all six in the packaged copy. It holds the notes of the 12
    newest versions, and from 3.6.0.41 on 3.6.0.29's are not among them: that correction line is in CHANGELOG.md
    only. The other five are in the packaged copy while their version is among the 12 newest."
  - The evidence: `halo_harness/whatsnew.py` keeps the 12 newest dated entries in the packaged copy
    (`halo_harness/data/changelog.md`); at tag `v3.6.0.41` it runs from 3.6.0.41 to 3.6.0.30 and holds five of the
    six correction lines; `halo whatsnew 3.6.0.29` answers "no entry for 3.6.0.29 in the shipped changelog" (read in
    the code, not run).
  - Corrected 2026-12-24, in 3.6.0.42.
- **`CHANGELOG.md:733-735`** (3.6.0.38)
  - Was, and stays: "for one Gemma 4 model (sliding-window layers) it said 12.1 GB where Ollama had it loaded in 7.2
    GB at a window twice as large, and for one Qwen 4 model 30.9 GB where Ollama had it loaded in 20.1 GB."
  - Added: "Correction (2026-12-24, in 3.6.0.42): those figures are GiB, not GB, as the record of those runs gives
    them (12.1 and 7.15 GiB; 30.93 and 20.14 GiB)."
  - The evidence: `r3638`, as for `docs/KNOWN-LIMITS.md:302-304`.
  - Corrected 2026-12-24, in 3.6.0.42.

### This list itself

These entries of this list stood wrong at tag `v3.6.0.41`. Each is set right in place; its earlier words are kept
here word for word.

- **`docs/CORRECTIONS.md:59-61`** (the 3.6.0.41 entry for `docs/KNOWN-LIMITS.md:20-21`, its evidence)
  - Was: "Pairs in which the two sides did not do an ask with the same tools: 13, 9, 8 and 7 of 20 (on 3.6.0.33 one
    model answered 404 on every ask; on 3.6.0.40 one model's rows counted no tokens)."
  - Now: "Pairs in which the two sides did not do an ask with the same tools: 14, 9, 8 and 7 of 20 (on 3.6.0.33 one
    model answered 404 on every ask, and all ten of its pairs are among the 14; on 3.6.0.40 one model's rows counted
    no tokens)."
  - The evidence: as for `docs/KNOWN-LIMITS.md:24-27` above. That entry's "Now" stays as the page read then.
  - Corrected 2026-12-24, in 3.6.0.42.
- **`docs/CORRECTIONS.md:134-139`** (the 3.6.0.41 entry for `docs/KNOWN-LIMITS.md:102-103`, its evidence)
  - Was: "`halo workflows run plan-a-small-command-line` with commands allowed for its coder and tester, in a folder
    that held only a README, on one cloud model, on Windows. A success, exit 0, in `demo3_3632`, `rc3633` and
    `rc3640`;"
  - Now: "the workflow `plan-a-small-command-line` with commands allowed for its coder and tester, in a folder that
    held only a README, on one cloud model, on Windows; in `demo3_3632` started through Studio's Run it route (HTTP
    202), in the others with `halo workflows run`. A success in `demo3_3632` (its receipt; no exit code of the run is
    kept there), and with exit 0 in `rc3633` and `rc3640`;"
  - The evidence: `demo3_3632`: its run was started through Studio's Run it route ("Run it WITH consent for coder,
    tester: HTTP 202"), its receipt says a success, and no exit code of the run is kept in the folder.
  - Corrected 2026-12-24, in 3.6.0.42.
- **`docs/CORRECTIONS.md:255-256`** (the 3.6.0.41 entry for `docs/KNOWN-LIMITS.md:353-356`, its evidence)
  - Was: "read in the code: a deny or ask rule of yours, and your own PreToolUse hook, decide such a call before the
    mode does; the sentence named the mode alone."
  - Now: "read in the code: a deny or ask rule of yours decides such a call before the mode does, and your own
    PreToolUse hook answers after the engine (its answer stands unless the engine refused the call; its allow does not
    lift a pack's ask); the sentence named the mode alone."
  - The evidence: read in the code: `agent/loop.py` runs the PreToolUse hook after the engine has decided, and lets
    its answer stand unless that decision is a refusal, except that its allow does not lift a pack's ask
    (`agent/policy_gate.py`, `hook_may`); the order on `docs/ARCHITECTURE-permissions.md:172-178` is the same. The
    earlier words had the hook decide before the mode.
  - Corrected 2026-12-24, in 3.6.0.42.
- **`docs/CORRECTIONS.md:469-470`** (the lead of 3.6.0.41's released notes)
  - Was: "Each line below is unchanged in [CHANGELOG.md](../CHANGELOG.md) and in the packaged copy Halo prints; the
    correction is added under its paragraph."
  - Now: "Each line below is unchanged in [CHANGELOG.md](../CHANGELOG.md), and in the packaged copy while its version
    is among the 12 newest; the correction is added under its paragraph."
  - The evidence: as for `CHANGELOG.md:73-77` above: 3.6.0.29's line is not in the packaged copy.
  - Corrected 2026-12-24, in 3.6.0.42.
- **`docs/CORRECTIONS.md:522-524`** (the 3.6.0.41 entry for `CHANGELOG.md:1422-1423`, its evidence)
  - Was: "this line of 3.6.0.29, which `halo whatsnew 3.6.0.29` prints, had none."
  - Now: "this line of 3.6.0.29 had none."
  - The evidence: as for `CHANGELOG.md:73-77` above.
  - Corrected 2026-12-24, in 3.6.0.42.
- **`docs/CORRECTIONS.md:527`, `:555`, `:564`, `:577` and `:595`** (the date of the 3.6.0.40 section)
  - Was: the heading's "(2026-12-17)" and, in each of its four entries, "Corrected 2026-12-17, in 3.6.0.40."
  - Now: the heading's "(2026-12-23)" and, in each of the four, "Corrected 2026-12-23, in 3.6.0.40."
  - The evidence: the commit that wrote that section and its four entries is dated 2026-12-23, as is 3.6.0.40's entry
    in CHANGELOG.md; 2026-12-17 is the date of 3.6.0.39's.
  - Corrected 2026-12-24, in 3.6.0.42.
- **`docs/CORRECTIONS.md:672-674`** (the 3.6.0.37 entry for `docs/HANDBOOK.md:661-662`, its "Now")
  - Was: "`/rewind` (and the TUI's undo) restores files, and `/rewind turn N` of a turn of this run the conversation
    too: any file a Write/Edit/NotebookEdit touched, via a shadow-copy mechanism that keeps each file's content from
    before its first edit too"
  - Now: "`/rewind` (and the TUI's undo) restores files, and `/rewind turn N` of a turn of this run (or Studio's
    "Rewind to here" on a prompt's row) the conversation too: any file a Write/Edit/NotebookEdit touched, via a
    shadow-copy mechanism that keeps each file's content from before its first edit too"
  - The evidence: the page's sentence holds "(or Studio's "Rewind to here" on a prompt's row)" since tag `v3.6.0.37`
    (`docs/HANDBOOK.md:673` there); the quote left it out.
  - Corrected 2026-12-24, in 3.6.0.42.
- **`docs/CORRECTIONS.md:996-1000`** (a note of the 3.6.0.34 section)
  - Was: "the "Was" of `docs/MODELS-references.md:189-190` is quoted with its link to ROLES.md, and its "Now" in the
    page has none because bios are gone."
  - Now: "the "Was" of `docs/MODELS-references.md:189-190` is quoted with its link to ROLES.md, and its "Now" left out
    the link that the page keeps."
  - The evidence: `docs/MODELS-references.md:190` keeps the link to ROLES.md in that sentence, at tag `v3.6.0.33`
    and since. The entry itself stays as it was written, as that note says.
  - Corrected 2026-12-24, in 3.6.0.42.
- **`docs/CORRECTIONS.md:1199-1201`** (the 3.6.0.33 entry for `docs/OUTCOMES.md:12-16`, its "Now")
  - Was: "In 3.6 bios are gone; routing by measured success is tested on stand-ins only, and no real run of it is
    recorded for this release."
  - Now: "In 3.6 bios are gone ([AGENTS.md](AGENTS.md)); routing by measured success is tested on stand-ins only, and
    no real run of it is recorded for this release."
  - The evidence: the page's sentence holds that link at tag `v3.6.0.33` and since; the quote left it out.
  - Corrected 2026-12-24, in 3.6.0.42.

## Corrected in 3.6.0.41 (2026-12-24)

Every place is the file and line as of tag `v3.6.0.40`. Each of these said more or less than its evidence: some named
as not run, or not known, what real runs had shown; some said "never" or "protects" where the evidence is tests with
stand-ins or a rule's reach; some left out a limit that a release's own notes name. The real runs are named by their
folders in the record: those made to validate 3.6.0.33, 3.6.0.34, 3.6.0.39 and 3.6.0.40 (`rc3633` and so on), a
sitting on 3.6.0.40 (`sitting_2026-12-23`) and the builder's own checks (`r3638`, `r3640`, `demo3_3632`). The runs
made to validate 3.6.0.40 came after its tag; here they count as facts before this release.

### The pages

- **`docs/KNOWN-LIMITS.md:14-16`**
  - Was: "Claude Code handing work to a local model through the plugin: it was run for real on 3.6.0.30 only, not on
    3.6.0.32 or this release;" and "`halo mcp serve` with a real client, Claude Code or another;"
  - Now: "Claude Code handing work to a local model through the plugin: run for real on 3.6.0.30 and on 3.6.0.40 (on
    Windows, Claude Code driven by a script, not by a person), not on this release;" and "`halo mcp serve` with Claude
    Code or another harness as its client (a script of the builder's was its client in a real run on 3.6.0.38's
    code);"
  - The evidence: `sitting_2026-12-23/H` and `H_attempt2`: on the installed 3.6.0.40, on Windows, Claude Code ran in
    print mode, driven by a script, and handed read-only tasks through the plugin's tools to a real local model, with
    Studio open on the session. `r3638`: on 3.6.0.38's code, `halo mcp serve` answered `halo_capabilities` and
    `halo_models` with a script of the builder's as its client; its record says that this was not a run with Claude
    Code.
  - Corrected 2026-12-24, in 3.6.0.41.
- **`docs/KNOWN-LIMITS.md:18`**
  - Was: "the documented installer, from nothing, on any system;"
  - Now: "the documented installer, from nothing, on this release (run for real on Linux on 3.6.0.33, 3.6.0.34,
    3.6.0.39 and 3.6.0.40, and on Windows on 3.6.0.40 in a scratch home on an existing account, with Python and Git
    already on its PATH; never on macOS);"
  - The evidence: `rc3633/install_linux_12a`, and the same folder of `rc3634`, `rc3639` and `rc3640`: on the Linux VM
    the documented line (`curl -fsSL .../v3.6.0.NN/scripts/install-halo.sh | bash`) installed its release in an empty
    home and exited 0, and a short `halo -p` session ran after it. `sitting_2026-12-23/W`: the documented Windows line
    (`irm .../v3.6.0.40/scripts/install-halo.ps1 | iex`) installed 3.6.0.40 in a scratch home on an existing account,
    with a copy of Python and Git put on its PATH beforehand; the installer asked no question (3.6.0.41 puts that
    right). Of
    3.6.0.40 the line was so at its tag; it did not say that the earlier releases had been installed so.
  - Corrected 2026-12-24, in 3.6.0.41.
- **`docs/KNOWN-LIMITS.md:20-21`**
  - Was: "what 3.6.0.31's shorter request (each request sent once) saves: no record of the runs that measured it is
    kept with the evidence;"
  - Now: "what 3.6.0.31's shorter request (each request sent once) saves: 3.6.0.32's figure is in no record kept with
    the evidence; later runs that kept their rows (on 3.6.0.33, 3.6.0.34, 3.6.0.39 and 3.6.0.40: ten small asks on
    cloud models, each against 3.6.0.30's code) counted 25 to 32 per cent fewer prompt tokens where both sides did an
    ask with the same tools, and in each of them 7 to 13 of the 20 pairs did not;"
  - The evidence: `rc3633/sent_once_10`, and the same folder of `rc3634`, `rc3639` and `rc3640`: each kept its rows
    and its count, the candidate against 3.6.0.30's code on ten asks and two cloud models. Fewer prompt tokens: 25.0
    to 32.2 per cent over all calls, 30.0 to 31.1 on the first call. Pairs in which the two sides did not do an ask
    with the same tools: 14, 9, 8 and 7 of 20 (on 3.6.0.33 one model answered 404 on every ask, and all ten of its
    pairs are among the 14; on 3.6.0.40 one model's rows counted no tokens). The first words held of 3.6.0.32's
    figure only.
  - Corrected 2026-12-24, in 3.6.0.41.
- **`docs/KNOWN-LIMITS.md:22-27`**
  - Was: "of 3.6.0.38's changes: Make Steward's press, the Steward's three groups and the Load button in a real
    browser on real hosts (driven in a headless browser on stand-ins); the doctor's row for a proxy entry and a native
    entry on one machine; a hand-out's Steward line for a cut prompt or a CPU spill, with the Steward's model on the
    worker's own machine, or with Claude Code as the client (run for real once, by the builder: a hand-out whose reply
    hit its budget, the Steward's model on a second machine, a script as the MCP client); `"hand_out": false` from
    inside a worker; thinking off on gpt-oss and in a sub-agent's one-shot calls;"
  - Now: "of 3.6.0.38's changes: Make Steward's press, the Steward's three groups and the Load button in a real
    browser on real hosts (driven in a headless browser on stand-ins); a full-GPU twin made from the shown command;
    the order of a proxy entry and a native entry that both take hand-outs, and the doctor's row for two such entries
    on one machine; a hand-out's Steward line for a cut prompt or a CPU spill, for two hand-outs at once, with the
    Steward's model on the worker's own machine, or with Claude Code as the client (run for real twice, by the
    builder: two hand-outs whose reply hit its budget, the second on the corrected code, the Steward's model on a
    second machine, a script as the MCP client); `"hand_out": false` from inside a worker; thinking off on gpt-oss and
    in a sub-agent's one-shot calls;"
  - The evidence: 3.6.0.38's notes name as not run for real a full-GPU twin made from the shown command, the order of
    a proxy entry and a native entry that both take hand-outs, and a Steward line for two hand-outs at once
    (`CHANGELOG.md:687-690`); the page left them out. `r3638`: two hand-outs whose reply hit its budget, the first on
    the candidate's code, the second after the fix that the first one's wrong cause led to.
  - Corrected 2026-12-24, in 3.6.0.41.
- **`docs/KNOWN-LIMITS.md:28-32`**
  - Was: "of 3.6.0.39's changes: the click on a real Mac; the click in a real terminal window (a driver wrote the
    bytes a terminal sends) and by a person; Studio's page with the real Explorer on Windows, and in a browser other
    than a headless Chrome; a Linux file manager other than XFCE's Thunar; a real network share, and a machine with
    the automounter's `/net` map; `halo update --to` and the put-back on Windows, on macOS, with pipx or pip, and
    through the installers (run for real on Linux with uv only);"
  - Now: "of 3.6.0.39's changes: the click on a real Mac; the click in a real terminal window (a driver wrote the
    bytes a terminal sends) and by a person; the status bar beside a real `statusLine` script; Studio's page with the
    real Explorer on Windows, and in a browser other than a headless Chrome; a Linux file manager other than XFCE's
    Thunar, and the click in a Linux desktop's own session (the runs used a virtual display with a session bus of
    their own); a session bus address that starts a bus (`autolaunch:`); a real network share, and a machine with the
    automounter's `/net` map; `halo update --to` and the put-back on Windows, on macOS, with pipx or pip, and through
    the installers (run for real on Linux with uv only); the put-back through `/update` in a terminal session;"
  - The evidence: 3.6.0.39's notes name these four as not run (`CHANGELOG.md:473`, `477-479` and `487-488`); the page
    left them out.
  - Corrected 2026-12-24, in 3.6.0.41.
- **`docs/KNOWN-LIMITS.md:32-33`**
  - Was: the list without an item for 3.6.0.40's changes.
  - Now: added, nothing removed: "of 3.6.0.40's changes: Studio's Stop on a run's row pressed by a person (a script
    pressed it in two real runs on 3.6.0.40, and each ended `stopped by you` during its step 3); a failed run's red ✕
    drawn in a real run, and the Agent panel's pill and the Activity panel's timeline of a real run (real runs from
    Studio on 3.6.0.40, driven by a script, drew the marks of a success and of a run that ran to its end without one,
    and the stopped ■ on the Feed in one of the two stopped runs);"
  - The evidence: 3.6.0.40's notes say that the marks were checked with stand-ins, not in a real run
    (`CHANGELOG.md:93`), and the list had no item for that release. `rc3640/SS` and `rc3640/SS_attempt2`: a script
    pressed the Feed's Stop for the run's own row, with real mouse events in Halo's own headless browser, and answered
    its question yes; each run ended `stopped by you` during step 3. The pictures of each run's end: ✓ and a green
    edge in `rc3640/SA`; the faint □ on the Feed and the calm edge on the run's box in `SB`, `SG`, `SE` and
    `SE_attempt2`; the ■ on the Feed in `SS_attempt2` (in `SS` the Feed was not following at the end, and the ■ was
    not drawn). No run failed, and no picture shows the Agent panel or the Activity panel.
  - Corrected 2026-12-24, in 3.6.0.41.
- **`docs/KNOWN-LIMITS.md:87-89`**
  - Was: "A call that an ask rule names, a path a Read or Edit rule denies, a hook, a pack's policy, a command sent to
    the background, restricted mode, plan mode, a tool the agent does not have, an agent's Write, a helper and main
    are tested on stand-ins."
  - Now: "A call that an ask rule names, a path a Read or Edit rule denies (for a command, only where Halo can read
    the path in it), a hook, a pack's policy, a command sent to the background, restricted mode, plan mode, a tool the
    agent does not have, an agent's Write, a helper and main are tested on stand-ins."
  - The evidence: read in the code: a path rule decides a command only where Halo can read the path in the command's
    text, as the limit at `docs/KNOWN-LIMITS.md:79-80` and Studio's workflows page say; this sentence named the rule
    without it.
  - Corrected 2026-12-24, in 3.6.0.41.
- **`docs/KNOWN-LIMITS.md:102-103`**
  - Was: "**A workflow has built working code from a folder with no code once**: one small project, on one cloud
    model, on Windows. One run shows that it can, not how often it does."
  - Now: "**A workflow has built working code from a folder with no code in six real runs** (one small project, on one
    cloud model, on Windows; on 3.6.0.32, 3.6.0.33, 3.6.0.34 twice, 3.6.0.39 and 3.6.0.40): each time the project's
    own tests, and from 3.6.0.33 on an acceptance check written before the run, passed when run afterwards. Three of
    the six were a success by the run's own words; in the other three the checking agent's last answer was a no. A
    seventh run, on 3.6.0.34, left tests that did not pass. Runs of one project show that it can, not how often it
    does."
  - The evidence: `demo3_3632`, `rc3633/plan_5e_4b`, `rc3634/plan_5e_4b`, `plan_5e_4b_attempt2` and
    `plan_5e_4b_attempt3`, `rc3639/plan_5e_4b` and `rc3640/plan_5e_4b`: the workflow `plan-a-small-command-line`
    with commands allowed for its coder and tester, in a folder that held only a README, on one cloud model, on
    Windows; in `demo3_3632` started through Studio's Run it route (HTTP 202), in the others with
    `halo workflows run`. A success in `demo3_3632` (its receipt; no exit code of the run is kept there), and with
    exit 0 in `rc3633` and `rc3640`; not met, exit 2, in `rc3634`, its third attempt and `rc3639`. In these six the
    project's own tests, and from 3.6.0.33 on the acceptance check, exited 0 when run afterwards. In the second
    attempt on 3.6.0.34 (exit 2) the project's own tests exited 1.
  - Corrected 2026-12-24, in 3.6.0.41.
- **`docs/KNOWN-LIMITS.md:110-111`**
  - Was: the list without these two limits.
  - Now: added, nothing removed: "**On Linux and macOS, once `halo workflows run` has done its closing procedure,
    Ctrl+C is ignored** for the rest of the process's exit, so its exit code stands; a stall in that last stretch
    would not be ended by the key (none is known)." and "**A helper that ends without a final answer at the moment its
    run is stopped hands back the stopped words** ("(the sub-agent was stopped before it handed back a final text
    answer)")."
  - The evidence: two limits of 3.6.0.40's notes (`CHANGELOG.md:89-92`) that the page did not have.
  - Corrected 2026-12-24, in 3.6.0.41.
- **`docs/KNOWN-LIMITS.md:129-131`**
  - Was: "**No person has run a workflow from Studio for this release.** The real runs were driven through Studio's
    own routes by a script. How the page shows a run's end has been seen in browser tests with a stand-in model, and
    in a few real runs made on 3.6.0.33's code to try the tooling that collects the evidence; those runs are not
    validation."
  - Now: "**No person has run a workflow from Studio for this release.** The real runs from Studio were started
    through its own routes by a script, on Windows, on 3.6.0.33, 3.6.0.34, 3.6.0.39 and 3.6.0.40: each time five runs
    with pictures of the page at each run's end (a success, three that ran to their end without one, one stopped; on
    3.6.0.40 two of them were run again), and two more, one after the other, in one Studio. How the page shows a run's
    end has also been seen in browser tests with a stand-in model."
  - The evidence: `rc3633/SA`, `SB`, `SG`, `SS`, `SE` and `SD`, and the same folders of `rc3634`, `rc3639` and
    `rc3640` (there also `SS_attempt2` and `SE_attempt2`): each run started through Studio's own routes by a script,
    on Windows, with pictures of the page at its end; `SD` holds two runs, one after the other, in one Studio. The
    sentence named a few runs on 3.6.0.33's code only.
  - Corrected 2026-12-24, in 3.6.0.41.
- **`docs/KNOWN-LIMITS.md:136`**
  - Was: "**The head can say "1 other session running" after a run has ended.** What it counts then is not known."
  - Now: "**The head can say "1 other session running" after a run has ended.** What it counts then is, by
    elimination, an earlier run's Run it session that is still open and idle: after the second of two runs, Studio
    listed the first run's session as idle and the head said "1 other session running" (real runs on 3.6.0.33,
    3.6.0.34, 3.6.0.39 and 3.6.0.40)."
  - The evidence: `rc3633/SD`, and the same folder of `rc3634`, `rc3639` and `rc3640`: after the first run Studio
    listed its session as idle; after the second it listed two idle sessions, and the head said "1 other session
    running". Read by elimination: Studio listed no session but those two.
  - Corrected 2026-12-24, in 3.6.0.41.
- **`docs/KNOWN-LIMITS.md:136-137`**
  - Was: the list without these four limits.
  - Now: added, nothing removed: "**A run that is not a success keeps two marks of a failed one.** The Workflow tool's
    line in main's lane keeps its ✕ (the tool's result is an error for main then). The run's own row keeps the state
    `failed` for every end that is not a success, so such a run is kept on view until you dismiss it and offers
    Dismiss, as a failed agent does." and "**A stopped run has the colour of a fault in the Agent panel's pill and on
    the Activity panel's timeline**: the colour a stopped helper has there." and "**A run whose row was written before
    3.6.0.33 has no end words** and keeps the mark of its row." and "**A page opened in the middle of a run names the
    steps that have started**; the next ones are named as they start. Rows written by 3.6.0.39 or an earlier version
    name no step, and a run's own row there keeps no end time."
  - The evidence: four limits of 3.6.0.40's notes (`CHANGELOG.md:80-88`) that the page did not have.
  - Corrected 2026-12-24, in 3.6.0.41.
- **`docs/KNOWN-LIMITS.md:200-201`**
  - Was: "**`halo mcp serve` has not been run with a real client.** Every row of `halo_capabilities` says `tested`;
    none says `validated`."
  - Now: "**`halo mcp serve` has not been run with Claude Code or another harness as its client.** A script of the
    builder's was its client in a real run on 3.6.0.38's code (`halo_capabilities` and `halo_models`, which listed the
    real local models of two real machines). Every row of `halo_capabilities` says `tested`; none says `validated`."
  - The evidence: `r3638`: on 3.6.0.38's code, the candidate's `halo mcp serve` with a script of the builder's as its
    client: `halo_capabilities` named the hosts of two real machines with their models, and `halo_models` listed them.
    Its record calls it not a real client's run: the client was the builder's own script, not Claude Code or
    another harness.
  - Corrected 2026-12-24, in 3.6.0.41.
- **`docs/KNOWN-LIMITS.md:253-254`**
  - Was: the section without this limit.
  - Now: added, nothing removed: "**The Load button's hover names `halo local warm`**, the command the button stands
    for: the button on a Local -> Hosts card reads Load (it read Warm before 3.6.0.38), and the command keeps the word
    warm."
  - The evidence: a limit of 3.6.0.38's notes (`CHANGELOG.md:648`) that the page did not have; the hover's words read
    in the host card's code.
  - Corrected 2026-12-24, in 3.6.0.41.
- **`docs/KNOWN-LIMITS.md:265-266`**
  - Was: "**Linux: no real install or session was run for this release**; the whole suite runs there in CI." and
    "**The documented one-line installer has not been run from nothing** on any system for this release."
  - Now: "**Linux: the real runs were made on one Linux VM, none by a person**: the documented one-line installer from
    nothing, a short session and a session ended hard, on 3.6.0.33, 3.6.0.34, 3.6.0.39 and 3.6.0.40; on 3.6.0.40's
    version commit, an install from git taken back to 3.6.0.39 and forward again with `halo update --to`; and the runs
    of 3.6.0.39's changes named above (the click with XFCE's Thunar, `--to` and the put-back with uv). The whole suite
    runs there in CI." and "**The documented one-line installer has been run from nothing on Linux and once on
    Windows**: on Linux on the four releases above, on Windows on 3.6.0.40 (in a scratch home on an existing account,
    with Python and Git already on its PATH); never on macOS, and not on this release."
  - The evidence: `r3640`: before 3.6.0.40's tag, on the Linux VM, its version commit was installed from git with uv
    in a new home, taken back to 3.6.0.39 with `halo update --to v3.6.0.39` and forward again; so a real install of
    that release had been run. `rc3633/install_linux_12a` and `hard_end_linux_13c`, and the same folders of `rc3634`,
    `rc3639` and `rc3640`; `sitting_2026-12-23/W` (as for `docs/KNOWN-LIMITS.md:18`); the runs of 3.6.0.39's changes
    on Linux are in its notes (`CHANGELOG.md:329` and `377-392`).
  - Corrected 2026-12-24, in 3.6.0.41.
- **`docs/KNOWN-LIMITS.md:299-300`**
  - Was: "**Closing was checked on Windows, on graceful ends only.** A hard kill of Halo, or of the bridge, in a real
    run has not been checked, and "what Halo started" in that check is Halo's own list."
  - Now: "**Closing was checked in real runs on Windows and Linux, not on macOS.** On Windows: graceful ends, and the
    bridge ended hard while a hand-out's worker ran (3.6.0.40). On Linux: a `halo -p` session ended hard (`kill -9`)
    while a command it ran was still running (3.6.0.33, 3.6.0.34, 3.6.0.39 and 3.6.0.40). After each of these hard
    ends, `halo ps` and the system's list of processes showed, within seconds, nothing left of the process ended or of
    what it had started. A hard end of Studio, or of a session on Windows, has not been checked."
  - The evidence: `rc3633/hard_end_linux_13c`, and the same folder of `rc3634`, `rc3639` and `rc3640`: a `halo -p`
    session that ran `sleep 300` was ended with `kill -9` of its own process; two seconds later none of its processes
    was alive, `halo ps` said that no process of Halo was running for the home, and the system's own list showed none
    (`rc3640` kept the whole lists). `sitting_2026-12-23/H` and `H_attempt2`: on Windows the bridge was ended with
    `Stop-Process -Force` while a hand-out's worker ran; what Halo had recorded starting was gone at once, and
    `halo ps` named nothing of that bridge (Claude Code then started a new one).
  - Corrected 2026-12-24, in 3.6.0.41.
- **`docs/KNOWN-LIMITS.md:308-309`**
  - Was: the section without this limit.
  - Now: added, nothing removed: "**A relative path in a rule of your user settings is read against `~/.claude`** (the
    folder of `~/.claude/settings.json`, or the one `CLAUDE_CONFIG_DIR` names), not against the project: a deny
    `Read(.env)` there does not name a project's `.env`. Only a project's own settings files are read against the
    project folder (3.6.0.35). Read in the code; a relative, a rooted (`//...`) or a home (`~/...`) path rule in your
    user settings has not been run."
  - The evidence: 3.6.0.35's notes say that rules in your own user settings are read against `~/.claude` and that this
    was not looked at (`CHANGELOG.md:981-982`); the page did not say it. Read in the code: a rule of the user settings
    is read against the folder of those settings.
  - Corrected 2026-12-24, in 3.6.0.41.
- **`docs/KNOWN-LIMITS.md:353-356`**
  - Was: "Nothing but the permission mode stands between a model's own tools and `~/.halo/config.json`: a Write or
    Edit of it, or `halo config set` through Bash, asks in default and acceptEdits, is refused in plan, and is allowed
    in auto and bypassPermissions."
  - Now: "Nothing but the permission mode and your own permission rules and hooks stands between a model's own tools
    and `~/.halo/config.json`: where no rule or hook of yours decides it, a Write or Edit of it, or `halo config set`
    through Bash, asks in default and acceptEdits, is refused in plan, and is allowed in auto and bypassPermissions."
  - The evidence: read in the code: a deny or ask rule of yours decides such a call before the mode does, and your
    own PreToolUse hook answers after the engine (its answer stands unless the engine refused the call; its allow
    does not lift a pack's ask); the sentence named the mode alone.
  - Corrected 2026-12-24, in 3.6.0.41.
- **`docs/GUEST.md:3`**
  - Was: "Claude Code through the plugin was run for real on 3.6.0.30, other MCP clients are tested on stand-ins
    only)"
  - Now: "Claude Code through the plugin was run for real on 3.6.0.30 and 3.6.0.40, a script was the client in other
    real runs, other MCP clients are tested on stand-ins only)"
  - The evidence: as for `docs/KNOWN-LIMITS.md:14-16`: `sitting_2026-12-23/H` and `H_attempt2` (Claude Code through
    the plugin on 3.6.0.40), and `r3638` (a script as the client, on 3.6.0.38's code). `docs/README.md:143` holds the
    same words (the docs map's line for this page), and is corrected with it.
  - Corrected 2026-12-24, in 3.6.0.41.
- **`docs/GUEST.md:9`**
  - Was: "Claude Code through the plugin was run for real on 3.6.0.30; other MCP clients are tested on stand-ins
    only."
  - Now: "Claude Code through the plugin was run for real on 3.6.0.30, and on 3.6.0.40 on Windows (Claude Code in
    print mode, driven by a script, not by a person). A script of the builder's was the client in other real runs,
    among them, on 3.6.0.38's code, `halo mcp serve` (`halo_capabilities` and `halo_models`) and two hand-outs to a
    real local model, with the Steward's model on a second machine. Other MCP clients are tested on stand-ins only."
  - The evidence: as for `docs/KNOWN-LIMITS.md:14-16`: `sitting_2026-12-23/H` and `H_attempt2` (Claude Code through
    the plugin on 3.6.0.40), and `r3638` (a script as the client, on 3.6.0.38's code).
  - Corrected 2026-12-24, in 3.6.0.41.
- **`docs/GUEST.md:16-17`**
  - Was: "(what it is given and refused: "A sealed run", below; tested on stand-ins; not yet run with a real client)"
  - Now: "(what it is given and refused: "A sealed run", below; tested on stand-ins, and run for real as said above)"
  - The evidence: as for `docs/KNOWN-LIMITS.md:14-16`: `sitting_2026-12-23/H` and `H_attempt2` (Claude Code through
    the plugin on 3.6.0.40), and `r3638` (a script as the client, on 3.6.0.38's code).
  - Corrected 2026-12-24, in 3.6.0.41.
- **`docs/GUEST.md:21`**
  - Was: "**`halo mcp serve`**, for MCP clients (tested on stand-ins; not yet run with a real client)"
  - Now: "**`halo mcp serve`**, for MCP clients (tested on stand-ins; run for real only with a script as its client,
    on 3.6.0.38's code)"
  - The evidence: `r3638`.
  - Corrected 2026-12-24, in 3.6.0.41.
- **`docs/GUEST.md:367-368`**
  - Was: "On 3.6.0.30 a real Claude Code session, through the plugin, handed a read-only task to a real local model,
    with Studio showing the session and its worker; nothing of this check has been run for real on a later release."
  - Now: "On 3.6.0.30 a real Claude Code session, through the plugin, handed a read-only task to a real local model,
    with Studio showing the session and its worker. On 3.6.0.40 hand-outs were run for real the same way on Windows,
    with Claude Code in print mode, driven by a script, not by a person. Nothing of this check has been run for real
    on this release."
  - The evidence: `sitting_2026-12-23/H` and `H_attempt2`: read-only hand-outs to a real local model on the installed
    3.6.0.40, with Studio open on the session.
  - Corrected 2026-12-24, in 3.6.0.41.
- **`docs/COMMANDS-mcp.md:112-114`**
  - Was: "for MCP clients (Claude Code through the plugin was run for real on 3.6.0.30; other clients are tested on
    stand-ins only)"
  - Now: "for MCP clients (Claude Code through the plugin was run for real on 3.6.0.30 and 3.6.0.40; a script was the
    client in other real runs, `halo mcp serve` among them on 3.6.0.38's code; other clients are tested on stand-ins
    only)"
  - The evidence: as for `docs/KNOWN-LIMITS.md:14-16`: `sitting_2026-12-23/H` and `H_attempt2` (Claude Code through
    the plugin on 3.6.0.40), and `r3638` (a script as the client, on 3.6.0.38's code).
  - Corrected 2026-12-24, in 3.6.0.41.
- **`docs/CONFIG.md:381`**
  - Was: "(Claude Code's plugin, `halo guest install`, or `halo mcp serve` for MCP clients, tested on stand-ins only)"
  - Now: "(Claude Code's plugin, `halo guest install`, or `halo mcp serve` for MCP clients; Claude Code through the
    plugin was run for real on 3.6.0.30 and 3.6.0.40, a script was the client in other real runs, other clients are
    tested on stand-ins only)"
  - The evidence: as for `docs/KNOWN-LIMITS.md:14-16`: `sitting_2026-12-23/H` and `H_attempt2` (Claude Code through
    the plugin on 3.6.0.40), and `r3638` (a script as the client, on 3.6.0.38's code).
  - Corrected 2026-12-24, in 3.6.0.41.
- **`docs/ARCHITECTURE-modules.md:366-367`**
  - Was: "one MCP server, client-independent by design (tested on stand-ins; not yet run with a real client):"
  - Now: "one MCP server, client-independent by design (tested on stand-ins; run for real with Claude Code through the
    plugin on 3.6.0.30 and 3.6.0.40, and with a script as its client in other real runs, `halo mcp serve` among them
    on 3.6.0.38's code):"
  - The evidence: as for `docs/KNOWN-LIMITS.md:14-16`: `sitting_2026-12-23/H` and `H_attempt2` (Claude Code through
    the plugin on 3.6.0.40), and `r3638` (a script as the client, on 3.6.0.38's code).
  - Corrected 2026-12-24, in 3.6.0.41.
- **`docs/ARCHITECTURE-modules-two.md:119-120`**
  - Was: "several paired hosts' GPU memory serving one model over llama.cpp RPC, known and told before anything runs."
  - Now: "several paired hosts' GPU memory built to serve one model over llama.cpp RPC (tested on stand-ins), known
    and told before anything runs."
  - The evidence: no real run has served one model across a pool; the same claim on the other pages was corrected in
    3.6.0.33 and 3.6.0.34 (their entries below), and this copy was left.
  - Corrected 2026-12-24, in 3.6.0.41.
- **`docs/POOL.md:141-142`**
  - Was: "the generated key lives in the env file, never in config.json, a log line or `~/.halo/pool/run.json`"
  - Now: "the generated key lives in the env file, not in config.json, and Halo does not write it to a log line or
    `~/.halo/pool/run.json`: by design, tested on stand-ins"
  - The evidence: tests with stand-ins only (the pool's launch tests: the key left out of a logged command line, and
    written to the env file); no search of a real run. Where a secret does not go is said as the design and its tests,
    not as "never".
  - Corrected 2026-12-24, in 3.6.0.41.
- **`docs/CONFIG.md:514`**
  - Was: "never in `config.json`, a log line or the transcript"
  - Now: "not in `config.json`, and Halo does not write it to a log line or the transcript (by design; tested on
    stand-ins)"
  - The evidence: tests with stand-ins only; the page this row links to (`docs/PROVIDERS-copilot.md:68-69`) was
    corrected to these words in 3.6.0.34, and this copy was left.
  - Corrected 2026-12-24, in 3.6.0.41.
- **`docs/HANDBOOK.md:830-833`**
  - Was: "Credentials come from the environment, the settings chain, or `~/.databrickscfg`/`ucode-settings.json`;
    they're never written to the repo, a command line, or committed config. `halo config get`-style output and logs
    redact keys/tokens/auth headers."
  - Now: "Credentials come from the environment, the settings chain, or `~/.databrickscfg`/`ucode-settings.json`; by
    design Halo does not write them to the repo, a command line, or committed config, and `halo config get`-style
    output and logs redact keys/tokens/auth headers (tested on stand-ins). A tool's own output can still carry one
    into a transcript (see `export --sanitize` below)."
  - The evidence: tests with stand-ins only; the same claim at `docs/HANDBOOK.md:255-258` and `docs/CONFIG.md:660-665`
    was corrected in 3.6.0.34, and this copy was left.
  - Corrected 2026-12-24, in 3.6.0.41.
- **`docs/COMMANDS-main.md:135-138`**
  - Was: "`--workflow-hold-before STEP` (3.6.0.37): Run it's "Wait for me before:", the step the run waits for you
    before, on its own row in Studio ([a hold before one step](STUDIO-workflows.md#a-hold-before-one-step-36037)).
    What these rules decide, and what they do not:
    [ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md#what-these-rules-decide-and-what-they-do-not)."
  - Now: "(one line says why). What these rules decide, and what they do not:
    [ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md#what-these-rules-decide-and-what-they-do-not).
    `--workflow-hold-before STEP` (3.6.0.37): Run it's "Wait for me before:", the step the run waits for you before,
    on its own row in Studio ([a hold before one step](STUDIO-workflows.md#a-hold-before-one-step-36037))."
  - The evidence: the link is about the rules of command consent, the sentence before the hold. After the hold it read
    as if a hold were one of those rules, and a hold is not a permission ask (`docs/STUDIO-workflows.md:245-246`). The
    words are the same; the link now stands after the sentence it is for.
  - Corrected 2026-12-24, in 3.6.0.41.
- **`docs/STUDIO-workflows.md:116-121`**
  - Was: the paragraph with no word on how its marks were checked.
  - Now: added at its end: "These marks are tested on stand-ins (in node, and in headless Chrome on Linux). Real runs
    from Studio on 3.6.0.40, driven by a script, drew ✓ and a green edge for a success, the faint □ on the Feed and
    the calm edge on the run's box for a run that ran to its end without one, and the stopped ■ on the Feed in one of
    two runs stopped from Studio; a failed run's ✕ has not been seen drawn in a real run
    ([KNOWN-LIMITS.md](KNOWN-LIMITS.md#studio))."
  - The evidence: 3.6.0.40's notes say that the marks were checked with stand-ins, not in a real run
    (`CHANGELOG.md:93`); the page did not say how they were checked. The pictures of the runs named for
    `docs/KNOWN-LIMITS.md:32-33`.
  - Corrected 2026-12-24, in 3.6.0.41.
- **`docs/STUDIO-workflows.md:123-126`**
  - Was: the item with no word on how Studio's Stop was checked.
  - Now: added at its end: "Tested on stand-ins, and seen in two real runs on 3.6.0.40, where a script pressed it in
    the page."
  - The evidence: `rc3640/SS` and `rc3640/SS_attempt2`, as for `docs/KNOWN-LIMITS.md:32-33`.
  - Corrected 2026-12-24, in 3.6.0.41.
- **`docs/STUDIO-workflows.md:197-199`**
  - Was: "a command that writes where an ask rule of yours for changes points, a command reaching a path a Read or
    Edit rule denies (a path Halo can read in the command's own text),"
  - Now: "a command that writes where an ask rule of yours for changes points (a place Halo can read in the command's
    own text), a command reaching a path a Read or Edit rule denies (a path Halo can read in the command's own text),"
  - The evidence: read in the code and its tests: an ask rule for changes decides a command's write only where Halo
    can read the place in the command's text, as the path rule beside it does; the item said so of the path rule only.
  - Corrected 2026-12-24, in 3.6.0.41.
- The entry `docs/STUDIO-workflows.md:109-110` of 3.6.0.33 below ends "Corrected in 3.6.0.33 (2026-11-29), with the
  views themselves". One view was not: until 3.6.0.40 the pinned stream's line in Studio said the row's word `failed`
  for a run that ran to its end, so "No view says `failed` for a run that ran to its end" was not so on 3.6.0.33 to
  3.6.0.39 (`docs/STUDIO-workflows.md:112-113` at `v3.6.0.33`, `116-117` at `v3.6.0.39`). 3.6.0.40 changed that line,
  and its notes say so (`CHANGELOG.md:36-38`). That entry's "Now" also leaves out "on Auto the run's member in its
  group", which the page held. Its text stays as it was written.
- **`docs/KNOWN-LIMITS.md:19`**
  - Was: "a real installed copy on Windows after the fix that finds a hand-out's worker by its session;"
  - Now: "a real installed copy on Windows after the fix that finds a hand-out's worker by its session: run for real
    on an installed 3.6.0.40 (Claude Code driven by a script), not on this release;"
  - The evidence: `sitting_2026-12-23/H` and `H_attempt2`: the hand-outs ran on the installed 3.6.0.40 on Windows,
    with Claude Code in print mode, driven by a script; Studio drew the worker's row while its job ran.
  - Corrected 2026-12-24, in 3.6.0.41.
- **`docs/KNOWN-LIMITS.md:108-110`**
  - Was: "One real run on 3.6.0.33 and one on 3.6.0.34 recorded a 3; on 3.6.0.39 it is tested on stand-ins."
  - Now: "One real run on 3.6.0.33, one on 3.6.0.34 and one on 3.6.0.40 recorded a 3 (on 3.6.0.40 the shipped
    `review` workflow, without consent for commands, in a new folder); on 3.6.0.39 it is tested on stand-ins."
  - The evidence: `rc3640x/X`: on 3.6.0.40, `halo workflows run review` in a new folder, without consent for
    commands, ended "ran to its end · task: no check · verified: none · not a success · exit 3", and its exit code
    was 3.
  - Corrected 2026-12-24, in 3.6.0.41.
- **`docs/KNOWN-LIMITS.md:205-208`**
  - Was: "this was shown with a stand-in launcher, not with a real installed copy." and "**A hand-out's turns and
    tokens, one meaning per number**, are tested on stand-ins; no real run on this release shows the final counts in
    the result and in Studio's worker row."
  - Now: "this was shown with a stand-in launcher, and in real runs on an installed 3.6.0.40 (Claude Code driven by
    a script): the worker's row was drawn while its job ran, and it drew the job stopped after Studio's Stop." and
    "**A hand-out's turns and tokens, one meaning per number**: in real runs on 3.6.0.40 `halo_job` and
    `halo_job_result` gave the same final counts, and Session's Timeline and Cost drew none of them. Studio's lines
    for them there (new in 3.6.0.41) are tested on stand-ins; no real run on this release shows them."
  - The evidence: `sitting_2026-12-23/H_attempt2`: the saved `halo_job` and `halo_job_result` of each hand-out gave
    the same turns and tokens; the pictures of Studio's Session view while the worker ran showed its lane with no
    numbers, and the worker's row after Studio's Stop showed it stopped.
  - Corrected 2026-12-24, in 3.6.0.41.
- **`docs/KNOWN-LIMITS.md:211-215`**
  - Was: "**A stop from Studio**: in the one real run the job still said "running" at the last look, and its final
    state was not recorded." and "It was run for real on one card and one host, on 3.6.0.30; that a later hand-out
    then uses the measured window has not been shown."
  - Now: "**A stop from Studio** was run for real on 3.6.0.40 (pressed by a script, on Windows): the worker's row
    drew the job stopped, and `halo_job` then said `stopped`, by Studio's Stop. In an earlier real run the job still
    said "running" at the last look." and "It was run for real on one card and one host, on 3.6.0.30 and on 3.6.0.40.
    On 3.6.0.40, after Studio's Use in Halo made the sweep's pick the model's window, a later hand-out's first
    request asked that window."
  - The evidence: `sitting_2026-12-23/H_attempt2`: a hand-out started with `wait: false` was stopped by a script's
    press of the worker's Stop in Studio; the saved `halo_job` read after the stop said `stopped`, stopped by
    "Studio (its Stop)". `sitting_2026-12-23/S`: a window sweep of one local model on one card, on 3.6.0.40, ended
    with exit 0 and a pick; in `H_attempt2` the hand-out's first request to that model asked the window picked.
  - Corrected 2026-12-24, in 3.6.0.41.
- **`docs/KNOWN-LIMITS.md:311-314`**
  - Was: "in one real failed page open on 3.6.0.39 (on Windows: ...): its error line left the rest of the address
    out, and a search of that run's saved output found no token. That shows no exposure in those places in that run,
    nothing more."
  - Now: "in one real failed page open on 3.6.0.39 and one on 3.6.0.40 (each on Windows: ...): each error line left
    the rest of the address out, and a search of each run's saved output found no token. That shows no exposure in
    those places in those runs, nothing more."
  - The evidence: `rc3640/token_15`: on 3.6.0.40 the same open after Studio's stop was refused; the token's value was
    found 0 times in the error's whole text and in the run's saved files, and once in `halo studio --no-open`'s own
    output, where it is printed by design.
  - Corrected 2026-12-24, in 3.6.0.41.
- **`docs/GUEST.md:31-33`, `:205` and `:308-310`**
  - Was: "draws each hand-out as a row under its main, with its model, step, turns and tokens; that row's Stop
    works.", "the same in `halo_job`, `halo_job_result` and the worker's row in Studio" and "its row is Halo's own:
    its Stop works, its cost and tokens show".
  - Now: "draws each hand-out as a row under its main, with its model and step; that row's Stop works, and its turns
    and tokens show in Session ("Where Studio shows them", below; tested on stand-ins).", "the same in `halo_job`,
    `halo_job_result` and Studio's Session view, below" and "its row is Halo's own: its Stop works, its turns, tokens
    and cost show in Session".
  - The evidence: `sitting_2026-12-23/H` and `H_attempt2`: on 3.6.0.40 Studio drew no turns or tokens for a worker,
    in the Timeline's lane or in the Cost panel, while it ran or after. 3.6.0.41 draws them; that is tested on
    stand-ins.
  - Corrected 2026-12-24, in 3.6.0.41.

### The released notes

Each line below is unchanged in [CHANGELOG.md](../CHANGELOG.md), and in the packaged copy while its version is among
the 12 newest; the correction is added under its paragraph.

- **`CHANGELOG.md:73-74`** (3.6.0.40)
  - Was, and stays: "The released notes are not changed: each said what was so on its own release."
  - Added: "Correction (2026-12-24, in 3.6.0.41): not each: 3.6.0.34's notes said that a named agent beside an unnamed
    one is tested on stand-ins, when a real run on 3.6.0.33 had shown it, and 3.6.0.33's notes said that nothing says
    `failed` for a run that ran to its end, when the pinned stream's line did. Each has a correction line now."
  - The evidence: the entries of `CHANGELOG.md:1026-1029` and `CHANGELOG.md:1071-1075` below.
  - Corrected 2026-12-24, in 3.6.0.41.
- **`CHANGELOG.md:975-982`** (3.6.0.35)
  - Was, and stays: "**A path rule in a project's own settings file protects the project's files.**"
  - Added: "Correction (2026-12-24, in 3.6.0.41): "protects" says more than a path rule does. Read against the project
    folder, such a rule decides the calls it names on the project's files; for a command it holds only where Halo can
    read the path in it (not inside `python -c "..."`). Rules are not a sandbox."
  - The evidence: read in the code: a path rule decides the calls it names, and a command only where its path can be
    read in the command's text (`docs/KNOWN-LIMITS.md:79-80`). No other line of the README, the notes or the docs says
    that a rule protects.
  - Corrected 2026-12-24, in 3.6.0.41.
- **`CHANGELOG.md:1026-1029`** (3.6.0.34)
  - Was, and stays: "a named agent beside an unnamed one is tested on stand-ins."
  - Added: "Correction (2026-12-24, in 3.6.0.41): a named agent beside an unnamed one had been run for real before
    this release, on 3.6.0.33's code (on Windows, on one cloud model): the named agent's commands and Edits ran, and
    every command of the unnamed one was refused."
  - The evidence: `rc3633/N`: `halo workflows run bug-fix ... --allow-commands coder` on 3.6.0.33, on Windows, on one
    cloud model, started before the tag of 3.6.0.34: all ten commands of the tester (not named) were refused, and the
    coder's three commands and two Edits ran. The limits page was corrected in 3.6.0.40 and named only the runs on
    3.6.0.39.
  - Corrected 2026-12-24, in 3.6.0.41.
- **`CHANGELOG.md:1071-1075`** (3.6.0.33)
  - Was, and stays: "Nothing says `failed` for a run that ran to its end; before, the Feed and Live did."
  - Added: "Correction (2026-12-24, in 3.6.0.41): one line did: the pinned stream's line in Studio said the row's word
    `failed` for such a run. 3.6.0.40 made it say how the run ended."
  - The evidence: 3.6.0.40's notes (`CHANGELOG.md:36-38`): "The words beside the mark were already right (3.6.0.33),
    except on the pinned stream's line, which said the row's word `failed`; it says how the run ended now."
  - Corrected 2026-12-24, in 3.6.0.41.
- **`CHANGELOG.md:1235-1236`** (3.6.0.32)
  - Was, and stays: "**One meaning per number** in a hand-out's result and in Studio: turns are the model calls the
    cap counts; after a job's end turns and tokens are the final counts."
  - Added: "Correction (2026-12-24, in 3.6.0.41): until 3.6.0.41 Session's Timeline and a Claude Code session's
    Cost drew neither a worker's turns nor its tokens (real runs on 3.6.0.40, where `halo_job` and `halo_job_result`
    gave the same final counts), and the Agent panel calls its turns "calls"."
  - The evidence: `sitting_2026-12-23/H` and `H_attempt2`: the pictures of Session while the worker ran and after
    its end showed its Timeline lane without numbers and no line for it in Cost; the saved `halo_job` and
    `halo_job_result` agreed. Before 3.6.0.41 the lane had no numbers line and a Claude Code session's Cost drew no
    line per agent (`routes/session/Cost.tsx`). The Agent panel's head (`routes/fleet/Agent.tsx`) says an agent's
    turns as "N calls" and no tokens.
  - Corrected 2026-12-24, in 3.6.0.41.
- **`CHANGELOG.md:1422-1423`** (3.6.0.29)
  - Was, and stays: "The plan's review by two independent readers before it reads "ready", roles and a model per role
    proposed by a model, lines on a map, reading your project."
  - Added: "Correction (2026-12-24, in 3.6.0.41): the two readers that came in 3.6.0.30 are two calls on the plan's
    own model, each without the other's answer: a second assessment, not independent evidence."
  - The evidence: the same words in 3.6.0.30's notes have this correction since 3.6.0.33 (`CHANGELOG.md:1340-1342`),
    and `docs/PLANNER.md:204-205` says what the readers are; this line of 3.6.0.29 had none.
  - Corrected 2026-12-24, in 3.6.0.41.

## Corrected in 3.6.0.40 (2026-12-23)

Every place is the file and line as of tag `v3.6.0.39`. Each of these said less than the record of real runs: it named
as not run for real, or not checked, what real runs had shown. The runs are those made to validate 3.6.0.39, and for
exit 3 those made to validate 3.6.0.33 and 3.6.0.34.

- **`docs/KNOWN-LIMITS.md:82-85`**
  - Was: "**Of what consent never lifts, one case was seen in a real run**: Edit in a home at `default`. A deny rule,
    an ask rule, a hook, a pack's policy, restricted mode, plan mode and a tool the agent does not have are tested on
    stand-ins. A named agent beside an unnamed one that asks for a command is tested on stand-ins; it was not run for
    real."
  - Now: "**Of what consent never lifts, five cases were seen in real runs** on 3.6.0.39 (on Windows, on one cloud
    model), each case in its own run, each refused call listed in the run's receipt: an Edit in a home at `default`
    (seen first on 3.6.0.32); a command a deny rule matches; a command that writes where an ask rule for changes
    points (its refusal names the mode's ask, not the rule); a named agent beside an unnamed one that asks for a
    command: every command of the unnamed one refused while the named one's ran; a later run in the same home without
    consent, after one with it: every command refused. A call that an ask rule names, a path a Read or Edit rule
    denies, a hook, a pack's policy, a command sent to the background, restricted mode, plan mode, a tool the agent
    does not have, an agent's Write, a helper and main are tested on stand-ins."
  - The evidence: real runs on 3.6.0.39, on Windows, on one cloud model, each case in its own run, each under consent
    for commands but the later run. Deny rules for `python` in the project's own settings refused the nine commands
    they matched (test runs, in Bash and in PowerShell), and none ran. A command that would append to a file where an
    ask rule for changes points (`Edit(protected/**)`) was refused, and the file stayed as it was (the same SHA-256
    before and after); the refusal named the mode's ask, so the record does not show which of Halo's reasons refused
    it. Beside a named agent, every refusal (15) was the unnamed one's and every command that ran was the named one's.
    A later run in the same home without consent, after one with it, had all 29 of its commands refused. In a home at
    `default` the four Edits asked were refused and listed, and the file they were to change was the same before and
    after.
  - Corrected 2026-12-23, in 3.6.0.40.
- **`docs/KNOWN-LIMITS.md:104`**
  - Was: "**The exit codes of `halo workflows run` are tested on stand-ins.** No real run has recorded them yet."
  - Now: "**The exit codes of `halo workflows run`: real runs on 3.6.0.39 recorded 0, 1 and 2** (ten runs, on Windows,
    on one cloud model, driven by a script: 0 once; 1 once, a run stopped with Ctrl+C; 2 eight times); 3 was not
    recorded there. One real run on 3.6.0.33 and one on 3.6.0.34 recorded a 3; on 3.6.0.39 it is tested on stand-ins."
  - The evidence: the last line of each of ten real runs on 3.6.0.39 ends with its exit code, and the code each run
    exited with was saved beside it: 0 once, 1 once (a run stopped with Ctrl+C, typed into its terminal by the script
    that drove it), 2 eight times. The last line of a real run on 3.6.0.33, and of one on 3.6.0.34, ends "exit 3".
  - Corrected 2026-12-23, in 3.6.0.40.
- **`docs/KNOWN-LIMITS.md:305-306`**
  - Was: "**Studio's launch token stays out of error lines** in tests with stand-ins; no real failed page open on this
    release has been checked."
  - Now: "**Studio's launch token stays out of error lines** in tests with stand-ins, and in one real failed page open
    on 3.6.0.39 (on Windows: `halo studio --no-open`, then its stop, then a page open in Halo's own browser, which was
    refused): its error line left the rest of the address out, and a search of that run's saved output found no token.
    That shows no exposure in those places in that run, nothing more."
  - The evidence: on 3.6.0.39, on Windows, `halo studio --no-open` was started and stopped, and a page open in Halo's
    own browser was then refused (net::ERR_CONNECTION_REFUSED). Its error line named the address only up to its port,
    then "(the rest of the address is left out of this line)". A search found the token 0 times in the whole error
    text, in every file of the run's scratch home and in everything the script that drove it printed: no exposure in
    those places in that run, nothing more.
  - Corrected 2026-12-23, in 3.6.0.40.
- **`docs/STUDIO-workflows.md:199-206`**
  - Was: "Of the list above, one item has been run for real (a real model, a real run): an agent's Edit refused under
    consent in a home at `default` (3.6.0.32). Every other item is tested on stand-ins only today (the tests' scripted
    model in a scratch home): a deny rule, an ask rule of yours, a command that writes where an ask rule for changes
    points, a path a Read or Edit rule denies, your own PreToolUse hook, a pack's policy, a command sent to the
    background, plan mode, `--restricted`, a tool the agent does not have, an agent's Write refused under consent, and
    another agent of the run, a helper, a later run or main."
  - Now: "Of the list above, five items have been run for real (a real model, a real run), each in its own run, each
    refused call listed in the run's receipt: an agent's Edit refused under consent in a home at `default` (3.6.0.32,
    and again on 3.6.0.39), and on 3.6.0.39 (on Windows, on one cloud model) a deny rule, a command that writes where
    an ask rule for changes points (its refusal names the mode's ask, not the rule), another agent of the run (every
    command of the agent not named refused while the named one's ran) and a later run without consent after one with
    it (every command refused). Every other item is tested on stand-ins only today (the tests' scripted model in a
    scratch home): a call an ask rule of yours names, a path a Read or Edit rule denies, your own PreToolUse hook, a
    pack's policy, a command sent to the background, plan mode, `--restricted`, a tool the agent does not have, an
    agent's Write refused under consent, a helper and main."
  - The evidence: the runs of the first entry.
  - Corrected 2026-12-23, in 3.6.0.40.

## Corrected in 3.6.0.39 (2026-12-15)

Every place is the file and line as of tag `v3.6.0.38`. Each line below is unchanged in
[CHANGELOG.md](../CHANGELOG.md); the correction is added under its paragraph.

- **`CHANGELOG.md:17`** (3.6.0.38)
  - Was, and stays: "Going back: `halo update --to v3.6.0.37` goes back."
  - Added: "Correction (2026-12-15, in 3.6.0.39): from 3.6.0.38 that command installs nothing while Halo takes
    3.6.0.38 for the newest release: it says "already up to date". The going back was shown with `update.check` false
    in a home that had never looked. The entry of 3.6.0.39 says what goes back from 3.6.0.38."
  - The evidence: on the released 3.6.0.38, installed from the public repository with the update check on,
    `halo update --to v3.6.0.37` said "already up to date -- 8a07ef3 is the newest on stable (v3.6.0.38)", exited 0
    and left 3.6.0.38 installed. Run 2026-12-15 on Linux, in a scratch install and on a Linux VM's own install.
    The command compared the installed commit with the newest on offer and returned before `--to` was read; that
    code stood in every release since 2.0.2. With `update.check` false and no stored answer Halo does not know the
    newest release, and there `--to` went on: this is how the going back had been shown.
  - Corrected 2026-12-15, in 3.6.0.39, with the command itself.
- **`CHANGELOG.md:213`** (3.6.0.37)
  - Was, and stays: "Going back: `halo update --to v3.6.0.36` goes back."
  - Added: "Correction (2026-12-15, in 3.6.0.39): from 3.6.0.37 that command installed nothing while Halo took
    3.6.0.37 for the newest release: it said "already up to date". The going back was shown with `update.check` false
    in a home that had never looked. The entry of 3.6.0.39 says what goes back from 3.6.0.37."
  - The evidence: the same code is in 3.6.0.37 (read, not run there as the newest release: 3.6.0.38 had followed
    it), and its going back had been shown with `update.check` false in a home that had never looked. With 3.6.0.38
    the newest and the check on, `halo update --to v3.6.0.36` did go back from the released 3.6.0.37 (run 2026-12-15).
  - Corrected 2026-12-15, in 3.6.0.39.
- **`CHANGELOG.md:400-401`** (3.6.0.36)
  - Was, and stays: "3.6.0.35 reads everything it writes, so `halo update --to v3.6.0.35` goes back."
  - Added: "Correction (2026-12-15, in 3.6.0.39): from 3.6.0.36 that command installed nothing while Halo took
    3.6.0.36 for the newest release: it said "already up to date". The going back was shown with `update.check` false
    in a home that had never looked. The entry of 3.6.0.39 says what goes back from 3.6.0.36."
  - The evidence: the same code is in 3.6.0.36 (read, not run there as the newest release), and its going back
    had been shown with `update.check` false in a home that had never looked.
  - Corrected 2026-12-15, in 3.6.0.39.
- **`CHANGELOG.md:426-427`** (3.6.0.36)
  - Was, and stays: "A path that is not there, a network path, or a place where no window can open gets one quiet
    line saying why."
  - Added: "Correction (2026-12-15, in 3.6.0.39): a network path whose first two characters are a slash and a
    backslash, in either order, was not refused on Windows: the click looked at it, and that look already reaches
    out to the machine it names. Read in the code and shown with a recorder that counts every look at the disk,
    not on a real share. From 3.6.0.39 it is refused before anything looks."
  - The evidence: the rule compared the first two characters with two backslashes or two slashes. Windows reads
    a slash followed by a backslash (and the other order) as the start of a network path too. Run 2026-12-15 on
    Windows on the released file of 3.6.0.36 and of 3.6.0.38 (the same file in all three releases): for both
    mixed spellings it asked whether the network path exists, and for the two plain spellings it asked nothing.
    A recorder answered in the system's place, so nothing reached out; the host name was made up; no real
    share was used. Found by an independent review of 3.6.0.39 before its release.
  - Corrected 2026-12-15, in 3.6.0.39, with the rule itself.
- **`CHANGELOG.md:424-426`** (3.6.0.36)
  - Was, and stays: "In the terminal's transcript and in Session's Feed in Studio, a click on a full path of a file
    or folder that exists opens the system's file manager at the folder that holds it (the file selected on Windows
    and macOS)."
  - Added: "Correction (2026-12-15, in 3.6.0.39): on Windows a click on a path with a comma and no space did not
    show that path. For a folder named `d,run.bat` Explorer RAN the `run.bat` of the folder Halo's process works
    in; for a file named `docs,run.bat` it opened the folder with `run.bat` selected. Run with the real Explorer
    through the click's own function of 3.6.0.38, the same file in 3.6.0.36 and 3.6.0.37. From 3.6.0.39 the path
    stands in quotes."
  - The evidence: Explorer splits its own command line at commas, and the click handed it the path as an argument
    list, which is put in quotes only where an argument holds a space. Run 2026-12-15 on one Windows 11 PC with the
    real Explorer, on files made for the run (`.bat` files that only write a marker file beside themselves). The
    click's own function of the released 3.6.0.38, asked directly with no click, answered that the folder
    `d,run.bat` was shown, while Explorer ran the `run.bat` of the function's working folder; for the file
    `docs,run.bat` Explorer opened the folder with `run.bat` selected. The same command line started from another
    folder ran that folder's `run.bat`; with no such file anywhere Explorer opened the Documents folder. A path
    with a space was always in quotes and was shown as written. No session of a released Halo was clicked. Found
    by an independent review of 3.6.0.39 before its release, as a reading of Explorer's command line, then run.
  - Corrected 2026-12-15, in 3.6.0.39: Halo writes Explorer's command line itself, the path always inside quotes.

## Corrected in 3.6.0.37 (2026-12-08)

Every place is the file and line as of tag `v3.6.0.36`.

- **`docs/HANDBOOK.md:661-662`**
  - Was: "`/rewind` (and the TUI's undo) restores both the conversation log and any file a Write/Edit/NotebookEdit
    touched, via a shadow-copy mechanism"
  - Now: "`/rewind` (and the TUI's undo) restores files, and `/rewind turn N` of a turn of this run (or Studio's
    "Rewind to here" on a prompt's row) the conversation too: any file a Write/Edit/NotebookEdit touched, via a
    shadow-copy mechanism that keeps each file's content from before its first edit too"
  - The evidence: no released version took the conversation back; before 3.6.0.37 `/rewind` restored files only,
    and not a file's content from before its first edit.
  - Corrected 2026-12-08, in 3.6.0.37.

## Corrected in 3.6.0.34 (2026-11-30)

Every place is the file and line as of tag `v3.6.0.33`. A reading of 3.6.0.33 against the criteria of the stable
release found these sentences. Each entry is dated 2026-11-30 and was corrected in 3.6.0.34.

### This list itself

- **`docs/PLANNER.md:170-173`**
  - Was: "Each step runs as the agent it names (the coder stays the coder, whatever the plan's words), and the run's
    end says three things apart (3.6.0.32): it ran to its end, its task met / not met / not known, and how that is
    known (self-reported: the coder's and the tester's own word), with the commands that ran and the calls that were
    refused counted from each agent's own record."
  - Now: the same (the review found it supported).
  - The evidence: every real receipt says "verified: self-reported".
  - Checked 2026-11-30, in 3.6.0.34.
- **`halo_harness/guest/capabilities.py:35-43`** (the table `halo_capabilities` answers from)
  - Was: `"describe_installation": {"tool": "halo_capabilities", "maturity": "tested", "record": ""},`
    `"discover_models": {"tool": "halo_models", "maturity": "tested", "record": ""},`
    `"hand_out": {"tool": "halo_hand_out", "maturity": "tested", "record": ""},`
    `"read_job": {"tool": "halo_job", "maturity": "tested", "record": ""},`
    `"read_result_in_parts": {"tool": "halo_job_result", "maturity": "tested", "record": ""},`
    `"stop_job": {"tool": "halo_job_stop", "maturity": "tested", "record": ""},`
    `"keyed_local_hosts": {"tool": "halo_hand_out", "maturity": "tested", "record": ""},`
  - Now: the same (the review found it supported).
  - The evidence: every row says `tested` and none `validated`; no row has a recorded real run behind it.
  - Checked 2026-11-30, in 3.6.0.34.
- **`docs/CORRECTIONS.md`, the entry for `docs/PLANNER.md:204`** (in the 3.6.0.33 section below)
  - Was: a description in place of the earlier sentence.
  - Now: the earlier sentence word for word, from tag `v3.6.0.32`; the description is kept beside it, marked as the
    first form of that entry.
  - Corrected 2026-11-30, in 3.6.0.34.

### Sentences the review marked "not supported" that were still left

- **`docs/COMMANDS.md:66`** (the pool's row in the commands index)
  - Was: "you put several machines' GPUs together for one model: list or edit the pool's members, ..."
  - Now: "you want the commands for a pool (several machines' GPUs for one model; not run for real for this release):
    list or edit the pool's members, ...", as `docs/COMMANDS-pool.md:3` says.
  - The evidence: no run of the pool recorded; this copy was missed in 3.6.0.33.
  - Corrected 2026-11-30, in 3.6.0.34.
- **`docs/GUEST.md:6-7`**
  - Was: "In **Companion Mode** another harness (Claude Code, or any program that speaks MCP) is the orchestrator and
    hands authorized, bounded work to Halo through Halo's MCP server, and Studio shows that work."
  - Now: "In **Companion Mode** another harness (Claude Code, or another program that speaks MCP) is the orchestrator
    ...", as line 3 of the page says; the paragraph still ends "Claude Code through the plugin was run for real on
    3.6.0.30; other MCP clients are tested on stand-ins only."
  - The evidence: Claude Code through the plugin: a real run on 3.6.0.30; other clients: tests with stand-ins only.
  - Corrected 2026-11-30, in 3.6.0.34 (3.6.0.33 had kept the words and added the last sentence).
- **`docs/GUEST.md:3`** and **`docs/README.md:143`** (its line in the docs map)
  - Was: "... what Studio shows of a Claude Code session (watch only) and of any other client, how a bounded task is
    handed ..."
  - Now: "... what Studio shows of a Claude Code session (watch only) and of a client of `halo mcp serve`, how ..."
  - The evidence: no real run with a client other than Claude Code.
  - Corrected 2026-11-30, in 3.6.0.34.
- **`docs/GLOSSARY.md:288`** and its packaged copy **`halo_harness/templates/glossary/GLOSSARY.md:288`**
  - Was: "A pool (3.3.8.0) is a set of paired hosts whose GPU memory serves one model together, for a model too big
    for any one card."
  - Now: "A pool (3.3.8.0) is a set of paired hosts whose GPU memory is built to serve one model together, for a model
    too big for any one card; it is tested on stand-ins, and no real run of it is recorded for this release.", as
    `docs/POOL.md:5-6` says.
  - The evidence: tests with stand-ins only.
  - Corrected 2026-11-30, in 3.6.0.34.
- **`docs/MODELS-engines.md:5`**
  - Was: "the pool, which spreads one model across several machines instead: [POOL.md](POOL.md)."
  - Now: "the pool, built to spread one model across several machines instead (tested on stand-ins; not run for real
    for this release): [POOL.md](POOL.md)."
  - The evidence: as for the glossary.
  - Corrected 2026-11-30, in 3.6.0.34.
- **`docs/STUDIO-local-pool.md:81`**
  - Was: "(the pool serves one model across its members, it fills no lineup role)"
  - Now: "(a pool is for one model too big for any one card; it fills no lineup role)", what the pool is for, as
    `docs/POOL.md:3` says.
  - The evidence: as for the glossary.
  - Corrected 2026-11-30, in 3.6.0.34.
- **`halo_harness/models_library/presets_save.py:43`** (what Studio answers when the Pool preset is saved as a role)
  - Was: "the Pool preset fills no role: the pool serves one model across its members (halo pool recommend)"
  - Now: "the Pool preset fills no role: a pool is for one model too big for any one card (halo pool recommend)"
  - The evidence: as for the glossary.
  - Corrected 2026-11-30, in 3.6.0.34.
- **`halo_harness/templates/packs/coach/README.md:37`** and **`docs/PACKS.md:650`**
  - Was: "The supervisor, replanning and verified outcomes stay in Halo's core;" (in PACKS.md "... stay in the core;")
  - Now: "The supervisor, replanning and outcomes as the agents report them stay in Halo's core;" (and "... in the
    core;")
  - The evidence: every real receipt says "verified: self-reported" (as for `README.md:122` in 3.6.0.33).
  - Corrected 2026-11-30, in 3.6.0.34.
- **`docs/ARCHITECTURE-modules.md:227`**
  - Was: "verified outcomes and measured routing -- `outcomes/transcript.py` (a transcript's tool calls ..."
  - Now: "outcomes as the agents report them, and routing by measured success (tested on stand-ins) --
    `outcomes/transcript.py` (a transcript's tool calls ...", as `docs/OUTCOMES.md:1` says.
  - The evidence: as for the coach's README; routing by measured success has no real run recorded.
  - Corrected 2026-11-30, in 3.6.0.34.
- **`docs/EXTENSION_API.md:1276`**
  - Was: "(the coach reads verified outcomes through `outcomes.records` only)"
  - Now: "(the coach reads the outcomes the agents report through `outcomes.records` only)"
  - The evidence: as for the coach's README.
  - Corrected 2026-11-30, in 3.6.0.34.

### The limits page, and Studio's launch token

- **`docs/KNOWN-LIMITS.md:8-21`** ("Not run for real for this release")
  - Was: the list without the launch token.
  - Now: added, nothing removed: "a running Studio refusing a request made with an old launch token (one from an
    earlier start): the 401 and the 403 of [STUDIO-security.md](STUDIO-security.md) are the design, tested on
    stand-ins."
  - The evidence: no real run shows a live Studio refusing an earlier start's token.
  - Corrected 2026-11-30, in 3.6.0.34.
- **`docs/STUDIO-security.md:26-27`**
  - Was: "A request without it is a 401."
  - Now: "A request without it, or with a wrong one, is a 401 (by design; tested on stand-ins)."
  - The evidence: tests with stand-ins only.
  - Corrected 2026-11-30, in 3.6.0.34.
  - Corrected again 2026-12-29, in 3.6.0.46: the sentence still said more than the code. A request to Studio's API
    without the token, or with a wrong one, is a 401; the page itself and its script files are served without the
    token. The sentence now reads "An API request without it, or with a wrong one, is a 401 (by design; tested on
    stand-ins).", and an item after it says what the page names; see this list's 3.6.0.46 entry for
    `docs/STUDIO-security.md:27-28`.
- **`docs/STUDIO-security.md:32-35`**
  - Was: "a missing or wrong token is a 403, and the loopback, Host and Origin checks are the same as for every other
    call. The token never leaves the machine and the response is `Cache-Control: no-store`."
  - Now: "a missing or wrong token is a 403 (by design; tested on stand-ins), and the loopback, Host and Origin checks
    are the same as for every other call. The page sends the token only to this server, on loopback, and the
    response is `Cache-Control: no-store` (by design; tested on stand-ins); `halo studio --no-open` prints it
    ([KNOWN-LIMITS.md](KNOWN-LIMITS.md#the-terminal))."
  - The evidence: tests with stand-ins; `halo studio --no-open` prints the token by design, so "never leaves the
    machine" said more than Halo does.
  - Corrected 2026-11-30, in 3.6.0.34.
- **`docs/KNOWN-LIMITS.md:74-75`**
  - Was: "The real runs were driven through Studio's own routes by a script; how the page shows a run's end has been
    seen in browser tests with a stand-in model only."
  - Now: "The real runs were driven through Studio's own routes by a script. How the page shows a run's end has been
    seen in browser tests with a stand-in model, and in a few real runs made on 3.6.0.33's code to try the tooling
    that collects the evidence; those runs are not validation."
  - The evidence: the notes of 3.6.0.33 ("Not verified in the making") tell of those runs; the page said less.
  - Corrected 2026-11-30, in 3.6.0.34.
- **`docs/KNOWN-LIMITS.md:43-45`**
  - Was: "A named agent beside an unnamed one that asks for a command was not exercised."
  - Now: "A named agent beside an unnamed one that asks for a command is tested on stand-ins; it was not run for
    real."
  - The evidence: a test with a stand-in model refuses the other agent's command; `docs/STUDIO-workflows.md:201`
    marks it so. "Was not exercised" read as never tested.
  - Corrected 2026-11-30, in 3.6.0.34.
- **`docs/KNOWN-LIMITS.md:109`**
  - Was: "**`halo mcp serve --old-tools`** (the raw tools) is there for this one release only."
  - Now: "**`halo mcp serve --old-tools`** (the raw tools) is deprecated and still there; when it goes is not decided
    yet."
  - The evidence: the same was said of 3.6.0.32; the option is still in 3.6.0.33 and 3.6.0.34.
  - Corrected 2026-11-30, in 3.6.0.34.

### Secrets: what Halo does with them, and what was shown

- **`docs/DATABRICKS.md:54-59`**
  - Was: "**Nothing about the real workspace ever leaves the box**: the hostname and token live only in the local env
    file (or wherever Claude Code's own settings already put them) and are never written into a session log, a cache
    file, or printed by `doctor` -- `doctor --work` shows header **names** only, never values, and the workspace root
    itself is the only thing echoed back."
  - Now: "**Where the real workspace is kept**: by design the hostname and token are kept only in the local env file
    (...); Halo does not write them into a session log or a cache file, and `doctor` does not print them -- `doctor
    --work` shows header **names** only, not values, ... This is tested on stand-ins; no search for them was made in
    a real run for this release."
  - The evidence: tests with stand-ins; no real Databricks run for this release.
  - Corrected 2026-11-30, in 3.6.0.34.
- **`docs/HANDBOOK.md:255-258`**
  - Was: "**Nothing about the real workspace ever leaves the box**: the hostname and token live only in the local env
    file (or wherever Claude Code's own settings already put them) and are never written into a session log, a cache
    file, or printed by `doctor`."
  - Now: the same words as `docs/DATABRICKS.md` now has, up to "`doctor` does not print them", then "This is tested
    on stand-ins; no search for them was made in a real run for this release."
  - The evidence: as for `docs/DATABRICKS.md`.
  - Corrected 2026-11-30, in 3.6.0.34.
- **`docs/CONFIG.md:660-665`**
  - Was: "A provider API key or Databricks token is never written into a session log, a cache file, or a
    `doctor`/`--config`/`stats` line -- `redact()` keeps the first four characters and elides the rest; `halo export
    --sanitize`/`/export --sanitize` additionally scrub anything that slipped into a transcript via a tool's own
    output (a Bash `env` dump, a Read of a settings file)."
  - Now: "By design Halo does not write a provider API key or Databricks token into a session log, a cache file, or a
    `doctor`/`--config`/`stats` line -- `redact()` keeps the first four characters and elides the rest (tested on
    stand-ins). A tool's own output can still carry one into a transcript (a Bash `env` dump, a Read of a settings
    file): `halo export --sanitize`/`/export --sanitize` scrub that from what they export."
  - The evidence: tests with stand-ins; the page's own next words told of a key reaching a transcript, so the two
    now agree.
  - Corrected 2026-11-30, in 3.6.0.34.
- **`docs/ISOLATION.md:169-170`**
  - Was: "The values go into the worker's environment only: never a file, never a transcript, never a frame."
  - Now: "Halo puts the values into the worker's environment only, not into a file, a transcript or a frame of its
    own (by design; tested on stand-ins; no search for them was made in a real run for this release)."
  - The evidence: tests with stand-ins only.
  - Corrected 2026-11-30, in 3.6.0.34.
- **`docs/COMMANDS-sessions.md:322-323`**
  - Was: "a planted fake key never survives into the report from any of these sources."
  - Now: "in the tests a planted fake key was found in the report from none of these sources (tested on stand-ins;
    no search was made in a real run for this release)."
  - The evidence: a test with a planted key; what a test did not find was said as "never".
  - Corrected 2026-11-30, in 3.6.0.34.
- **`docs/PROVIDERS-copilot.md:68-69`**
  - Was: "the **refresh token** in the env file as `HALO_SECRET_COPILOT_REFRESH` (never `config.json`, never a log
    line, never the transcript);"
  - Now: "the **refresh token** in the env file as `HALO_SECRET_COPILOT_REFRESH`, not `config.json`, and Halo does not
    write it to a log line or the transcript (by design; tested on stand-ins);"
  - The evidence: tests with stand-ins only.
  - Corrected 2026-11-30, in 3.6.0.34.
- **`docs/STUDIO-setup.md:115-116`**
  - Was: "Studio writes it to the env file and never sends it back: no answer, line or state carries it, only `set`,
    its source and its last four characters."
  - Now: "Studio writes it to the env file and does not send it back: Setup's answers, lines and state carry only
    `set`, its source and its last four characters (by design; tested on stand-ins)."
  - The evidence: tests with stand-ins only; "no line" read as any line anywhere.
  - Corrected 2026-11-30, in 3.6.0.34.

### Boundaries: a worktree, a tool list, consent's list, the rules

- **`halo_harness/agent/subagent.py:1395`** and **`:1399`** (an Agent tool's result, printed)
  - Was: "(this sub-agent's isolated worktree has uncommitted changes and was kept at ..." and "(this sub-agent's
    isolated worktree at {wt_path} was kept -- its status could not be checked)"
  - Now: "(this sub-agent's own worktree has uncommitted changes and was kept at ..." and "(this sub-agent's own
    worktree at {wt_path} was kept -- its status could not be checked)"
  - The evidence: a worktree is a second checkout, not isolation (`docs/ARCHITECTURE-permissions.md`).
  - Corrected 2026-11-30, in 3.6.0.34.
- **`halo_harness/agent/subagent.py:432`** (a log line)
  - Was: "could not remove the unused isolation worktree %s"
  - Now: "could not remove the sub-agent's unused worktree %s"
  - The evidence: as above.
  - Corrected 2026-11-30, in 3.6.0.34.
- **`halo_harness/worktree.py:62`** (printed by `--worktree` and for a sub-agent's `isolation: worktree`)
  - Was: "git not found on PATH -- install git to use worktree isolation"
  - Now: "git not found on PATH -- install git to give a sub-agent its own worktree (the option named `isolation:
    worktree`) or to use `--worktree`"
  - The evidence: as above; the option keeps its name (`isolation`, Claude Code's own key).
  - Corrected 2026-11-30, in 3.6.0.34.
- **`docs/SUPERVISE.md:258-263`** ("## Isolated workers": the heading and its anchor stay)
  - Was: "... so a lineup or bio that declares `isolation: container | user`, `secrets: broker` or
    `tools.capabilities` holds under the supervisor too ([ISOLATION.md](ISOLATION.md))."
  - Now: the same, then: "A narrowed tool list (`tools.capabilities`) is a tool-level restriction, not isolation: it
    decides which tools a worker is given, not what an allowed command can reach."
  - The evidence: a tool list decides which tool calls run, not what an allowed command reaches.
  - Corrected 2026-11-30, in 3.6.0.34.
- **`docs/STUDIO-workflows.md:189`**
  - Was: "a command reaching a path a Read or Edit rule denies,"
  - Now: "a command reaching a path a Read or Edit rule denies (a path Halo can read in the command's own text),"
  - The evidence: a path inside a script or behind `python -c` is not seen (said on the same page, fifteen lines on).
  - Corrected 2026-11-30, in 3.6.0.34.
- **`docs/STUDIO-workflows.md:199-201`**
  - Was: "... `--restricted`, a tool the agent does not have, and another agent of the run, a helper, a later run or
    main."
  - Now: "... `--restricted`, a tool the agent does not have, an agent's Write refused under consent, and another
    agent of the run, a helper, a later run or main."
  - The evidence: a test with a stand-in model refuses a maker's Write under consent; only an Edit was run for real.
  - Corrected 2026-11-30, in 3.6.0.34.
- **`docs/ARCHITECTURE.md:53`** (the index row of the rules' page)
  - Was: "Permissions: grammar, modes, and what "auto" means here · Hooks protocol · ..."
  - Now: "What these rules decide, and what they do not · Permissions: grammar, modes, and what "auto" means here ·
    ..."
  - The evidence: the page's first section was not named in its row.
  - Corrected 2026-11-30, in 3.6.0.34.
- Where a rule, a mode or a pack's policy is described without the boundary, one sentence is added, nothing removed:
  "What these rules decide, and what they do not:
  [ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md#what-these-rules-decide-and-what-they-do-not)." Each
  "Was" is the sentence it now follows, which stays as it was:
  - **`docs/HANDBOOK.md:381-409`**: "A rule that does not parse is reported (a line at startup, `/permissions`,
    `halo doctor`) instead of silently doing nothing."
  - **`docs/COMMANDS-main.md:132-135`**: "... a name not of the workflow, an agent with no command tool, or the
    option with no name at all, and the run does not start (one line says why)."
  - **`docs/SLASH-COMMANDS-session.md:280-282`**: "`[TUI-only]`: opens an interactive rules dialog instead of a text
    summary."
  - **`docs/CONFIG.md:62-75`**: "There is no separate freestanding `hooks.json` for an ordinary user/project outside
    a plugin."
  - **`docs/CONFIG.md:516-534`**: "Never touches `~/.claude/settings.json` -- `halo config set permission_mode auto`
    (or any of the four modes) sets the same key directly without re-running `init`."
  - **`docs/COMMANDS-main-io.md:97-114`** (under `--permission-mode`): "See `docs/ARCHITECTURE.md`'s permissions
    section for exactly what each mode allows/asks/denies -- there is no classifier or heuristic layered on top of
    any of them."
  - **`docs/PACKS.md:587-604`**: "With no pack armed nothing changes; a pack without policies and modes is
    untouched."
  - **`docs/COMMANDS-packs.md:315-330`**: "These verbs write the record, run a verdict dry and read the verdicts
    back."
  - The evidence: what a rule, a mode or a pack's policy decides, and what an allowed command can still do, was one
    link away or more from these places.
  - Corrected 2026-11-30, in 3.6.0.34.

### The released notes

Each line below is unchanged in [CHANGELOG.md](../CHANGELOG.md); the correction is added under it.

- **`CHANGELOG.md:181-182`** (3.6.0.32)
  - Was, and stays: "`halo mcp serve --old-tools` still gives them FOR THIS RELEASE ONLY, says so on every start,
    and goes with the next."
  - Added: "Correction (2026-11-30, in 3.6.0.34): `halo mcp serve --old-tools` is still there in 3.6.0.33 and in
    3.6.0.34, deprecated as before; it did not go with the next release. When it goes is the project owner's
    decision, not made yet."
  - The evidence: the option is in the code of 3.6.0.33 and of 3.6.0.34.

### Three more sentences, and three places in this list

- **`halo_harness/mcp_cli.py:938`** (printed on every start of `halo mcp serve --old-tools`)
  - Was: "halo mcp serve --old-tools: deprecated; these tools go with the next release."
  - Now: "halo mcp serve --old-tools: deprecated; these tools will go in a later release."
  - The evidence: the option was still there in the next release and in this one.
  - Corrected 2026-11-30, in 3.6.0.34.
- **`docs/ARCHITECTURE-permissions.md:20-21`** (not changed in the end: it stands as in 3.6.0.33)
  - Stands: "A path inside a script the command runs, behind an interpreter's `-c` or `-e` (`python -c "..."`), or
    used by a program the command starts is not seen, so no path rule holds for it."
  - Two forms of it were written while this release was made. Neither is in a release; each said more than Halo
    does; both are taken out, and the page says nothing of a path behind a variable.
  - The first form (2026-11-30): "A path inside a script the command runs, behind a variable, made only when the
    command runs, behind an interpreter's `-c` or `-e` (`python -c "..."`), or used by a program the command starts
    is not seen, so no path rule holds for it." Its evidence then: "Halo reads the paths in a command's own text; a
    variable's value and a path made while the command runs are not in that text." Wrong for a reader Halo knows:
    with a Read path deny rule set, `cat $X/notes.txt` is refused. Found by the review of this release's changes.
  - The second form (2026-11-30): the sentence as it stands, and after it: "Nor does an Edit rule hold for a path
    the command writes that stands behind a variable or is made only when the command runs (`> $OUT/notes.txt`,
    `> $(...)`): Halo does not see it. (A reader is the other way round: with a Read path deny rule set, a command
    that reads a path Halo cannot work out, `cat $X/notes.txt`, is refused. `~`, `$HOME` and `$PWD` are filled in
    and checked.)" Wrong twice: a read by a program Halo does not know as a reader, or of a relative name after
    `cd $X`, is not refused; and an Edit rule does refuse a write under `~`, `$HOME` or `$PWD`. Found by the check
    of the commit that answered the review.
  - The evidence: the engine, asked for its decisions (no command run), by the review and by its check.
- **`docs/STUDIO-setup.md:116`**
  - Was: "config.json never holds a key: a key for an Ollama host, an endpoint or a local server goes to the env file
    as `HALO_SECRET_<KIND>_<NAME>` and config.json keeps that name."
  - Now: "By design config.json holds no key: a key for an Ollama host, an endpoint or a local server goes to the env
    file as `HALO_SECRET_<KIND>_<NAME>` and config.json keeps that name."
  - The evidence: tests with stand-ins only; "never" read as a fact about every case.
  - Corrected 2026-11-30, in 3.6.0.34.
- Three entries of 3.6.0.33 below named a place a line or two off, or left a link out of the sentence they quote.
  Their text stays as it was written; the places as they stand in `v3.6.0.32`: the entry `README.md:112-113` is
  lines 111-112 there; the entry `docs/PLANNER.md:228-229` starts at line 227; the "Was" of
  `docs/MODELS-references.md:189-190` is quoted with its link to ROLES.md, and its "Now" left out the link that the
  page keeps. Found by the independent readers of this release's candidate (2026-11-30).

### Found by the review of this release's own changes

One independent review read this release's changes before its tag, and the commit that answered it was read again.
They found three more places that named "the next release" for `--old-tools`; that both forms of a sentence written
for `docs/ARCHITECTURE-permissions.md:20-21` said more than Halo does (see that entry above: the sentence stands as in
3.6.0.33); and two quotes in this list that were not word for word (the Agent tool's line, where `{path}` stood for
`{wt_path}`; and the first form of the 3.6.0.33 entry for `docs/GUEST.md:6-8`): both quotes are set right in place.

- **`halo_harness/mcp_cli.py:953`** (the option's `--help` text, printed)
  - Was: "deprecated, gone in the next release: the old raw tools (a shell and file writes with no question from
    Halo)"
  - Now: "deprecated; will go in a later release: the old raw tools (a shell and file writes with no question from
    Halo)"
  - The evidence: the option is in the code of 3.6.0.33 and of 3.6.0.34; when it goes is not decided.
  - Corrected 2026-11-30, in 3.6.0.34.
- **`halo_harness/mcp/serve.py:89-90`** (printed by `python -m halo_harness.mcp.serve`)
  - Was: "the old raw tools start only with `halo mcp serve --old-tools` (deprecated, gone with the next release)"
  - Now: "the old raw tools start only with `halo mcp serve --old-tools` (deprecated; they will go in a later
    release)"
  - The evidence: as for the `--help` text.
  - Corrected 2026-11-30, in 3.6.0.34.
- **`docs/COMMANDS-mcp.md:130-131`**
  - Was: "`--old-tools` is deprecated, for this one release: these tools go with the next release, and every start
    says so in one line on stderr."
  - Now: "`--old-tools` is deprecated: these tools will go in a later release (which one is not decided), and every
    start says so in one line on stderr."
  - The evidence: as for the `--help` text; the line a start prints was corrected in the entry for
    `halo_harness/mcp_cli.py:938` above, and until this entry the page still said what that line no longer says.
  - Corrected 2026-11-30, in 3.6.0.34.

## Corrected in 3.6.0.33 (2026-11-29)

Every place is the file and line as of tag `v3.6.0.32`. "Tests with stand-ins only" means the tests use a fake model,
a fake server or a fake client, and no real run of it is recorded for the release.

### Workflows and the planner

- **`docs/STUDIO-workflows.md:109-110`**
  - Was: "Every run says three things apart, wherever its end is shown (the receipt, the Workflow tool's result, Run
    it's notification, Live's row, the Try it record, the Map's box, `halo workflows run`):"
  - Now: "Every run says three things apart, in the same words wherever its end is shown (the receipt's first line,
    the last line `halo workflows run` prints, the Workflow tool's result, Run it's notification, Live's row, the Try
    it record, the Map's box, and the last line of the workflow's own lane in the Feed)", with the words themselves,
    and: "No view says `failed` for a run that ran to its end; only a success is drawn done (green)."
  - The evidence: in a real run on 3.6.0.32 the Feed ended a run that ran to its end with `failed`, while its
    receipt said `ran to its end`. The views did not say the same words.
  - Corrected in 3.6.0.33 (2026-11-29), with the views themselves.
- **`docs/STUDIO-workflows.md:115-116`**
  - Was: "`not known` (the check was never answered, its answer was neither a yes nor a no, or the step never reached
    it)"
  - Now: "`not known` (the check was never answered, its answer was neither a yes nor a no, the step never reached it,
    or its check could not run: see below)", with a paragraph "A check that could not run".
  - The evidence: in a real run on 3.6.0.32 a tester whose test commands were all refused answered no, and the
    receipt read `task: not met`; the files passed their tests when a person ran them. A refusal alone does not
    show that the work failed.
  - Corrected in 3.6.0.33 (2026-11-29), with the receipt itself.
- **`docs/STUDIO-workflows.md:118-119`**
  - Was: "`self-reported` (the step's own agent answered its check: the only kind a workflow has today)"
  - Now: "`self-reported` (an agent of the workflow answered the check: its own assessment, the only kind a workflow
    has today)", with a paragraph "One model is one assessment".
  - The evidence: in every real run each agent ran on one model; a second agent on the same model gives a second
    assessment, not independent evidence.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/STUDIO-workflows.md:126-127`**
  - Was: "so it is the checks (the builder's, and the tester's own) that say whether the task was done."
  - Now: "so whether the task was done rests on the checks' answers (the builder's, and the tester's own: each an
    assessment by the agent that gave it)."
  - The evidence: an agent's answer is that agent's assessment; no run has a check that is not an agent's word.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/STUDIO-workflows.md:135-137`** and **`docs/COMMANDS-workflows.md:30-31`**
  - Was: the exit codes of `halo workflows run` in two different sentences (one of them left out "or could not
    start" for code 1).
  - Now: one list of the four codes, word for word the same on both pages and in `halo workflows run --help`; the
    sentence for 2 names a check that could not run.
  - The evidence: three places held three wordings; no real run had recorded an exit code.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/STUDIO-workflows.md`, beside the list of what command consent never lifts (after line 157)**
  - Was: the list alone, which read as if each item had been shown.
  - Now: added, nothing removed: a command under consent can itself change files, so a refused Edit does not mean
    the file stayed as it was; and which item was run for real (an Edit refused under consent in a home at
    `default`, on 3.6.0.32) and which are tested on stand-ins only (every other item).
  - The evidence: one item run for real; the others tests with stand-ins only.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/PLANNER.md:204`**
  - Was: "A finished plan can be read by two readers before it says **ready**: an architect (does it hang together,
    is anything over-built, what is missing) and a critic (what will break, which task has no real check, which
    assumption carries too much)." (the sentence at `docs/PLANNER.md:202-204` of tag `v3.6.0.32`, quoted word for
    word on 2026-11-30, in 3.6.0.34)
  - The first form of this entry (3.6.0.33) gave in its place: "Was: the two readers named with no word on what they
    are."
  - Now: added: "The two readers are two calls on the plan's own model, each without the other's answer: two
    assessments by one model, never a second kind of proof."
  - The evidence: in the real runs both readers ran on the plan's own model.
  - Corrected in 3.6.0.33 (2026-11-29), with the planner's own line in Studio.
- **`docs/PLANNER.md:228-229`**
  - Was: "says **ready** when there was at least one review, every objection is ruled, the plan lacks nothing and no
    review you pressed is running or stopped; otherwise it says what is still open."
  - Now: "... no section of the plan is missing ..."; a ready line says "the plan lacks nothing" only while no
    question is open, and names the questions still open otherwise.
  - The evidence: in real runs the ready line said "the plan lacks nothing" with one and with two questions open.
  - Corrected in 3.6.0.33 (2026-11-29), with the ready line itself.

### The README

- **`README.md:87-88`**
  - Was: "An agent on `model: auto` gets a model picked for each task, which learns from what succeeded here."
  - Now: "An agent on `model: auto` gets a model picked for each task by what it needs; weighing what succeeded here
    is tested on stand-ins and was not seen in a real run."
  - The evidence: tests with stand-ins only; in the real runs on 3.6.0.32 the pick said "no model index yet" and
    used main's model.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`README.md:100-102`**
  - Was: "`halo host serve` lets every harness on your network read a machine's models and log, the pool runs one
    model across the GPUs of several machines, Halo finds the Ollama servers on your network, and it starts local
    servers for Hugging Face models."
  - Now: "`halo host serve` is built to let every harness on your network read a machine's models and log, and
    `halo pool` to run one model across the GPUs of several machines (llama.cpp RPC); both are tested on stand-ins,
    and no real run of either is recorded for this release. Halo finds the Ollama servers on your network, and it
    starts local servers for Hugging Face models."
  - The evidence: no run recorded of `halo host serve` or of the pool.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`README.md:120`**
  - Was: "Halo records what each agent's work showed (its tests, commands, files) and routes by it; a hand-off to a
    workflow leaves a receipt; ..."
  - Now: "Halo records the commands each agent ran and the calls it was refused, from the agent's own record; a
    hand-off to a workflow leaves a receipt; ..."
  - The evidence: a real run on 3.6.0.32 shows the agents' own command records and the receipts; no run shows
    routing by them.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`README.md:122`**
  - Was: the link text "Verified outcomes".
  - Now: the link text "Outcomes as the agents report them".
  - The evidence: every real receipt says "verified: self-reported".
  - Corrected in 3.6.0.33 (2026-11-29).
- **`README.md:126-127`**
  - Was: "The on-ramp: Halo reads `~/.claude` settings, `CLAUDE.md`, skills, commands, agents, hooks, MCP servers and
    memory in place, permission rules use Claude Code's grammar, and your claude.ai connectors reach whatever model
    drives Halo."
  - Now: the same sentence, ending "... reach whatever model drives Halo (not part of this release's real runs)."
  - The evidence: no run recorded.
  - Corrected in 3.6.0.33 (2026-11-29).

### The docs

- **`docs/POOL.md:1`** (and its line in the docs map, `docs/README.md:35`)
  - Was: "The pool: one model across several machines"
  - Now: "The pool: built to run one model across several machines"
  - The evidence: no run recorded.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/POOL.md:5-6`**
  - Was: "A **pool** (3.3.8.0 "Pooled") is a set of paired hosts whose GPU memory serves one model together over
    llama.cpp RPC: each worker runs `rpc-server`, ..."
  - Now: "A **pool** (3.3.8.0 "Pooled") is a set of paired hosts whose GPU memory is built to serve one model
    together over llama.cpp RPC; it is tested on stand-ins, and no real run of it is recorded for this release. Each
    worker runs `rpc-server`, ..."
  - The evidence: tests with stand-ins only.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/POOL.md:13-14`**
  - Was: "Every measured pooled decode is slower than the same model on one machine that can hold it: 21 % ..."
  - Now: "Published figures, and measurements made for 3.3.8.0 that are not in this release's evidence, show every
    pooled decode slower than the same model on one machine that can hold it: 21 % ..."
  - The evidence: no measurement in this release's evidence; part of the figures are llama.cpp's own.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/POOL.md:198`**
  - Was: the heading "Measured (3.3.8.0 R4)"
  - Now: the heading "What the bench measures (3.3.8.0 R4)"
  - The evidence: no measurement in this release's evidence; the section says what the bench measures when run.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/COMMANDS-pool.md:3`** (and its line in the docs map, `docs/README.md:92`)
  - Was: "Read this when you put several machines' GPUs together for one model: list or edit ..."
  - Now: "Read this when you want the commands for a pool (several machines' GPUs for one model; not run for real for
    this release): list or edit ..."
  - The evidence: no run recorded.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/HOST.md:3`** (and its line in the docs map, `docs/README.md:34`)
  - Was: "Read this when a machine serves models and you want every harness on the LAN to read its card, its models,
    its log and its profiles without a session or ssh there."
  - Now: the same sentence, ending "... without a session or ssh there (`halo host serve` is built for that; it is
    not run for real for this release)."
  - The evidence: no run recorded.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/OUTCOMES.md:3`** (and its line in the docs map, `docs/README.md:119`)
  - Was: "... how each outcome is recorded per agent and model, and how an agent can route to the model that
    succeeded most here."
  - Now: "... how each outcome is recorded per agent and model, and whether an agent can route to the model that
    succeeded most here (built for 3.5's bios; not shown by a real run)."
  - The evidence: tests with stand-ins only; bios are gone in 3.6.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/OUTCOMES.md:8-9`**
  - Was: "a verdict reads the evidence, never the summary."
  - Now: "a verdict reads the evidence, never the summary (tested on stand-ins)."
  - The evidence: tests with stand-ins only.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/OUTCOMES.md:12-16`**
  - Was: "and `models.preference: measured` routes a bio to the model that has succeeded most at its kind here. Halo
    3.1.9.0 R3: the `auto` pick weighs the same numbers, the roster drops a model that keeps failing a kind, and
    `halo outcomes learned` / `forget` show and reset what was learned"
  - Now: "and `models.preference: measured` was built to route a 3.5 bio to the model that has succeeded most at its
    kind here. Halo 3.1.9.0 R3: [as it was] ... In 3.6 bios are gone ([AGENTS.md](AGENTS.md)); routing by measured
    success is tested on stand-ins only, and no real run of it is recorded for this release."
  - The evidence: tests with stand-ins only; bios are gone in 3.6.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/OUTCOMES.md:240-241`**
  - Was: "**A bio that routes by what succeeded.** A coder bio with `preference: measured` and `needs: [tools]`."
  - Now: "**A bio that routes by what succeeded (a 3.5 feature; a stand-in example).** The models below are stand-ins
    (`or:mock/...`), not a real run. A coder bio with `preference: measured` and `needs: [tools]`."
  - The evidence: the example's own models are stand-ins.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/MODELS-references.md:189-190`**
  - Was: "A bio with `models.preference: measured` routes by these rates ([ROLES.md](ROLES.md#measured))."
  - Now: "A 3.5 bio with `models.preference: measured` was built to route by these rates; bios are gone in 3.6, and
    routing by these rates is tested on stand-ins only, not shown by a real run."
  - The evidence: tests with stand-ins only; bios are gone in 3.6.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/GUEST.md:1`** (and its line in the docs map, `docs/README.md:142`)
  - Was: "Halo for another harness: Claude Code, and any MCP client"
  - Now: "Halo for another harness: Claude Code, and other MCP clients"
  - The evidence: Claude Code through the plugin: a real run on 3.6.0.30; other clients: tests with stand-ins only.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/GUEST.md:3`** (and its line in the docs map, `docs/README.md:142`)
  - Was: "Read this when another harness should use Halo (Claude Code, or any program that speaks MCP): ..."
  - Now: "Read this when another harness should use Halo (Claude Code, or another program that speaks MCP; Claude
    Code through the plugin was run for real on 3.6.0.30, other MCP clients are tested on stand-ins only): ..."
  - The evidence: as for line 1.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/GUEST.md:6-8`**
  - Was: "In **Companion Mode** another harness (Claude Code, or any program that speaks MCP) is the orchestrator and
    hands authorized, bounded work to Halo through Halo's MCP server, and Studio shows that work."
  - In 3.6.0.33 (the first form of this entry, word for word): "Now: the same, and after the paragraph's last
    sentence: "Claude Code through the plugin was run for real on 3.6.0.30; other MCP clients are tested on stand-ins
    only.""
  - Now (2026-11-30, in 3.6.0.34): "(Claude Code, or another program that speaks MCP)" in place of "(Claude Code, or
    any program that speaks MCP)", and the added sentence stays: see the 3.6.0.34 section above.
  - The evidence: as for line 1.
  - Corrected in 3.6.0.33 (2026-11-29), and again in 3.6.0.34 (2026-11-30).
- **`docs/GUEST.md:15`**
  - Was: "both give the same six tools, the same jobs and the same sealed worker:"
  - Now: "both give the same six tools, the same jobs and the same worker (what it is given and refused: "A sealed
    run", below; tested on stand-ins; not yet run with a real client):"
  - The evidence: tests with stand-ins only. "Sealed", said of the worker before the page says what that means, read
    as isolation; the worker is a process with your own rights ("A sealed run" says what it is given and refused, and
    that it is not isolated), so the word stays only where the page explains it.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/GUEST.md:19`**
  - Was: "**`halo mcp serve`**, for any MCP client: add it the way that client adds a stdio server ..."
  - Now: "**`halo mcp serve`**, for MCP clients (tested on stand-ins; not yet run with a real client): add it the way
    that client adds a stdio server ..."
  - The evidence: tests with stand-ins only; a run with one client shows that client, never every client.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/GUEST.md:307`**
  - Was: "Nothing here is run for you: the builds of this release ran on stand-ins only (a fake Ollama, no real Claude
    Code)."
  - Now: the same, then: "On 3.6.0.30 a real Claude Code session, through the plugin, handed a read-only task to a
    real local model, with Studio showing the session and its worker; nothing of this check has been run for real on
    a later release."
  - The evidence: it said less than was shown: real Claude Code runs exist, on 3.6.0.30.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/COMMANDS-mcp.md:111-112`**
  - Was: "the same server the Claude Code plugin starts, for any MCP client, with no plugin and no hooks."
  - Now: "the same server the Claude Code plugin starts, for MCP clients (Claude Code through the plugin was run for
    real on 3.6.0.30; other clients are tested on stand-ins only), with no plugin and no hooks."
  - The evidence: tests with stand-ins only; Claude Code through the plugin was run for real on 3.6.0.30.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/COMMANDS-mcp.md:27`** (a copy of what `halo mcp --help` prints, and the printed words with it:
  `halo mcp --help` and `halo mcp serve --help`, `halo_harness/mcp_cli.py`)
  - Was: "serve                   Halo's MCP server for any MCP client: hand-outs to your local models"
  - Now: "serve                   Halo's MCP server for MCP clients: hand-outs to your local models" (and `halo mcp
    serve --help`: "Halo's MCP server for MCP clients: halo_capabilities and hand-outs to your own local models")
  - The evidence: no run shows every MCP client; "any" was the design, not a shown fact.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/CONFIG.md:343`**
  - Was: "(Claude Code's plugin, `halo guest install`, or `halo mcp serve` for any MCP client)"
  - Now: "(Claude Code's plugin, `halo guest install`, or `halo mcp serve` for MCP clients, tested on stand-ins
    only)"
  - The evidence: tests with stand-ins only.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/ARCHITECTURE-modules.md:358`**
  - Was: "3.6.0.32 C: one MCP server, client-independent:"
  - Now: "3.6.0.32 C: one MCP server, client-independent by design (tested on stand-ins; not yet run with a real
    client):"
  - The evidence: tests with stand-ins only.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/PACKS.md:689-690`**
  - Was: "**The live check** (the pack's `README.md` has it in full): a Halo session and a Codex session in one repo
    trading a prompt and a reply through Concord, and a Write to a file the Codex task claims getting the pack's
    line."
  - Now: "**A live check you can run** (the pack's `README.md` has it in full; no run of it is recorded for this
    release): a Halo session and a Codex session in one repo trading ..."
  - The evidence: no run recorded in this release's evidence.
  - Corrected in 3.6.0.33 (2026-11-29).

### What is shown, in the owner's fixed words: boundaries, clients, re-runs, searches

- **`docs/COMMANDS-main-misc.md:232`**
  - Was: "runs the session there instead of the real working tree -- isolates the session's own file edits from the
    repo you're actually looking at."
  - Now: "runs the session there instead of the real working tree -- keeps the session's own file edits apart from
    the checkout you are looking at (a second checkout, not isolation: the session's commands still reach the rest of
    the machine)."
  - The evidence: a worktree is a second checkout of the repository; nothing stops a command from reaching outside it
    (`docs/ARCHITECTURE-permissions.md`, "What these rules decide, and what they do not").
  - Corrected in 3.6.0.33 (2026-11-29).
- **`halo_harness/field_help.py:54`** (Studio's field help for `environment.worktree`)
  - Was: "run in its own git worktree (isolated edits)"
  - Now: "run in its own git worktree (a second checkout, not isolation)"
  - The evidence: as for `docs/COMMANDS-main-misc.md:232` above.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/GUEST.md:165`**
  - Was: "With it on, the client (Claude Code, or any client of `halo mcp serve`), as main, can hand ..."
  - Now: "With it on, the client (Claude Code, or a client of `halo mcp serve`), as main, can hand ..."
  - The evidence: a run with one client shows that client, never every client.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/GUEST.md:311`**
  - Was: "or any MCP client with `halo mcp serve` as its stdio server."
  - Now: "or another MCP client with `halo mcp serve` as its stdio server (tested on stand-ins only)."
  - The evidence: as for line 165; only Claude Code through the plugin was run for real (3.6.0.30).
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/GUEST.md:218-220`**
  - Was: "The key stays in Halo's provider layer: the worker's own process reads it from the env file into its host's
    settings in memory, and it is never in the worker's environment, its command line, a file under the project or
    `~/.halo`, a prompt, a tool result, a job's result, a log or Studio's data."
  - Now: "... and it is not put in the worker's environment or on its command line. The tests (on stand-ins) searched
    files under the project and `~/.halo`, prompts, tool results, jobs' results, logs and Studio's data for it and
    found it in none: no exposure was observed in those places in those runs, which does not show that it can appear
    nowhere."
  - The evidence: what the code does (the environment and the command line it builds) is said as that; the rest is a
    search in tests that found nothing where it looked. The same words, shortened, are in what `halo_capabilities`
    answers (its `keyed_local_hosts` restriction), and the test it names is named for what it shows.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/OUTCOMES.md:1`** (and its line in the docs map, `docs/README.md:119`)
  - Was: "Verified outcomes and measured routing"
  - Now: "Outcomes as the agents report them, and routing by measured success, tested on stand-ins"
  - The evidence: an outcome is what the agent's own record shows, and no real run of measured routing is recorded.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/SUPERVISE.md:123`** (a heading, and the link to it in `docs/OUTCOMES.md:88`)
  - Was: "## Verified outcomes"
  - Now: "## Outcomes read from evidence", and its first line says it is tested on stand-ins, with no real run of an
    Orchestra goal recorded for this release.
  - The evidence: tests with stand-ins only.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/ROLES.md:36-40`** ("### Measured")
  - Was: "`measured` is the `auto` pick with one rule first: ... wins ([OUTCOMES.md](OUTCOMES.md))."
  - Now: the same, then: "Routing by measured success is tested on stand-ins only; no real run of it is recorded for
    this release."
  - The evidence: tests with stand-ins only.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/GLOSSARY.md:300`** (and its packaged copy, `halo_harness/templates/glossary/GLOSSARY.md`)
  - Was: "... every layer boundary a network round trip, so decode is 21-55 % slower than on one node that could hold
    the model ..."
  - Now: "... every layer boundary a network round trip, so published figures (not measured for this release) put
    decode 21-55 % slower than on one node that could hold the model ..."
  - The evidence: the figures are published ones; none was measured for this release.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/POOL.md:3`** (and its line in the docs map, `docs/README.md:35`) and **`docs/STUDIO-local-pool.md:6`**
  - Was: "... or you want to know what the pool can and cannot do." and, on the Studio page, nothing on its standing.
  - Now: "... or you want to know what the pool can and cannot do (it is tested on stand-ins; no real run of it is
    recorded for this release)." and, on the Studio page: "The pool is tested on stand-ins; no real run of it is
    recorded for this release."
  - The evidence: tests with stand-ins only (as `docs/POOL.md:5-6` above).
  - Corrected in 3.6.0.33 (2026-11-29).
- **`README.md:112-113`**
  - Was: "If you already use Claude Code, Halo reads that setup where it is (settings, CLAUDE.md, skills, agents,
    commands, MCP servers) and Setup never writes to it."
  - Now: "If you already use Claude Code, Halo is built to read that setup where it is (...) and Setup never writes to
    it (not part of this release's real runs)."
  - The evidence: no run of this release read a real Claude Code setup.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`README.md:186`** (the concord pack's row)
  - Was: "Joins a repo's Concord workspace, so a session claims work and trades messages with other agents"
  - Now: "Built to join a repo's Concord workspace, so a session claims work and trades messages with other agents
    (not part of this release's real runs)"
  - The evidence: no run of the pack is recorded for this release.
  - Corrected in 3.6.0.33 (2026-11-29).

### Checked and left as they were

- **`halo_harness/field_help.py:28`**: "measured: the model that succeeded most here at its kind" says what the
  setting selects, not that it was shown. Checked 2026-11-29 for 3.6.0.33.

### The released notes

Each line below is unchanged in [CHANGELOG.md](../CHANGELOG.md); the correction is added under it.

- **`CHANGELOG.md:57-59`** (3.6.0.32)
  - Was, and stays: "the run's outcome is the answer of an agent that did not build, as well as the builder's."
  - Added: "Correction (2026-11-29, in 3.6.0.33): that agent runs on the same model as the builder and answers by
    its own word: a second assessment, not independent evidence."
  - The evidence: a real run on 3.6.0.32: every agent of the run ran on one model.
- **`CHANGELOG.md:60-64`** (3.6.0.32)
  - Was, and stays: "`halo mcp serve` is the server the Claude Code plugin starts: one server, the same tools, for any
    MCP client, with or without the plugin."
  - Added: "Correction (2026-11-29, in 3.6.0.33): no real client was run on 3.6.0.32; Claude Code through the plugin
    was run for real on 3.6.0.30; "any MCP client" is the design, not a shown fact (other clients are tested on
    stand-ins)."
  - The evidence: the release's records: the real Claude Code runs are of 3.6.0.30; `halo mcp serve` is tested with
    stand-in clients only.
- **`CHANGELOG.md:99-101`** (3.6.0.32)
  - Was, and stays: "3.6.0.31's shorter request was checked after its release on three real cloud models: the same
    outcome on every one of ten one-line asks, the same kinds of tools, and 22 to 26 percent fewer prompt tokens for
    an ask."
  - Added: "Correction (2026-11-29, in 3.6.0.33): the record of that check was not kept with this release's evidence,
    and the per cent figure is not in the record that exists."
  - The evidence: no run recorded with the release's evidence.
- **`CHANGELOG.md:102-105`** (3.6.0.32)
  - Was, and stays: "`halo workflows run bug-fix` on a real cloud model, this release's code, three ways. ... a
    success, exit 0. ... exit 2. ... exit 3."
  - Added: "Correction (2026-11-29, in 3.6.0.33): the three runs were made, but no saved file records an exit code:
    "exit 0", "exit 2" and "exit 3" here were not recorded from those runs."
  - The evidence: real runs on the candidate; no exit code recorded.
- **`CHANGELOG.md:106-109`** (3.6.0.32)
  - Was, and stays: "A plan, its two reviewers, the workflow made from it and its run, through Studio's own routes on
    a real cloud model, this release's code: without consent the run said "task: not met, not a success" (seven
    refused commands; the coder had said yes to its own checks, the tester said no); with consent it said "a
    success", and the agents' own records hold the test runs ("Ran 4 tests ... OK")."
  - Added: "Correction (2026-11-29, in 3.6.0.33): that run was a trial on the candidate before its last fixes, and its
    saved command records hold no results. The run on the released code was made after the tag: without consent 13
    commands were refused and the run was not a success; with consent 8 commands ran, among them the tests ("Ran 4
    tests ... OK"); the second run found the first run's files and built nothing new."
  - The evidence: a trial on the candidate before its last fixes; a real run on 3.6.0.32 after the tag.
- **`CHANGELOG.md:110-111`** (3.6.0.32)
  - Was, and stays: "On the release before this one: the window sweep on a real graphics card, and a real Claude Code
    session handing a read-only task to a local model with Studio showing the session and its worker."
  - Added: "Correction (2026-11-29, in 3.6.0.33): those runs were made on 3.6.0.30, two releases before this one;
    nothing about hand-outs or the sweep was run on 3.6.0.32."
  - The evidence: a real run on 3.6.0.30.
- **`CHANGELOG.md:160`** (3.6.0.30)
  - Was, and stays: "Review before ready: two independent readers read a finished plan, and you accept or reject what
    they object to."
  - Added: "Correction (2026-11-29, in 3.6.0.33): the two readers are two calls on the plan's own model, each without
    the other's answer: a second assessment, not independent evidence."
  - The evidence: real runs on 3.6.0.30 and 3.6.0.32: two lists of objections, from two calls on the plan's model.
- **`CHANGELOG.md:175-178`** (3.6.0.30)
  - Was, and stays: "The plan reads "ready" when it was reviewed, every objection is ruled and the plan lacks
    nothing."
  - Added: "Correction (2026-11-29, in 3.6.0.33): in real runs the line said the plan lacks nothing with one and with
    two questions still open; "lacks nothing" means no part of the plan is missing (its goal, who it is for, its
    tasks with their files and checks, when it is done), not that no question is open."
  - The evidence: real runs on 3.6.0.32.
