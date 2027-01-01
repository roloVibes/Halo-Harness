# What changed (the newest version entries of CHANGELOG.md, shipped with the package; `halo whatsnew` reads it)

## [3.6.0.49] - 2027-01-01

This version corrects the sentences of 3.6.0.48's notes and pages that a reading of them on 3.6.0.48's tag
(2026-12-31) found saying more, or less, than the code or the record, and fixes the one fault of the code that the
reading led to. The fault: on Windows a `file:` address that Halo cannot place as a path of this computer
(`file://server/share/x`, and since 3.6.0.48 `file://localhost/c$/x`) met only a Read rule that names a path. Under a
bare `Read` deny rule, which refuses a Browser open, read or screenshot of every `file:` address Halo can place, such
an address got the answer of a read outside the working folders: asked about in `default`, `acceptEdits` and `plan`,
refused in `dontAsk`, allowed in `auto` and `bypassPermissions`. It now meets that rule too (Fixed, below). The fix
has a test that fails on 3.6.0.48's code on Windows; it is not run for real, and nothing here is yet run on this
release's tag. Nothing else in Halo's code changes.

The largest correction is to what a Read rule does for a Bash command. 3.6.0.48's notes and pages said that, up to
3.6.0.47, a command that only reads ran in every mode unless a Read deny rule of yours named its path, and that such a
rule still refuses a walker that follows a link out of the working folders. A Read rule that names a path is held
against the files of the commands Halo reads as file readers (`cat`, `head`, `grep` ...), not against what `ls`,
`find`, `du`, `git`, `realpath` or `readlink` name: a listing of a folder that a Read deny rule names gets only the
answer of a read outside the working folders, and in the working folders it is allowed in every mode. Up to 3.6.0.47
such a listing ran in every mode wherever the folder was; neither 3.6.0.48 nor this version holds a Read rule against
it. The limits page has a new line for it (Known limits, below).

The pages are corrected or added to in 44 places on eight pages, thirty-nine places of released notes have a dated
correction line under them, and so have forty-six places of the corrections list itself; each has an entry in
[docs/CORRECTIONS.md](docs/CORRECTIONS.md) (Docs, below). The reading ended with 73 findings, many of them for one
sentence that stands in two or three places; three of them led to no change, because the words hold. Each correction
was written by one reader of the code and the records and checked by a second, but for the entries for this version's
fix and for the limits page's counts of real runs, which had one writer; before the tag nine more readers read the
whole change once, each a part of it: 32 of their 42 findings led to a change of the texts, and what was changed then
was not read again.

Going back: `halo update --to v3.6.0.48` goes back from this version. It brings the fault above back. This version
writes no new file or record kind.

### Fixed

- **On Windows a `file:` address Halo cannot place meets a bare `Read` rule too.** A Browser open, read or screenshot
  of a `file:` address is also decided as a Read of that file, and the stricter answer wins (since 3.6.0.46). An
  address Halo cannot place as a path of this computer (a host other than `localhost`, as in `file://server/share/x`;
  more slashes than `file:///`; `%2F` or `%5C` in its path; since 3.6.0.48 a path that starts with a drive's share
  name, as in `file://localhost/c$/x`) was held only against a Read deny or ask rule that names a path, whatever the
  path. A bare `Read` rule, and a rule with a tool-name pattern that matches Read (`Re*`), was passed over: under such
  a deny rule alone the address was asked about in `default`, `acceptEdits` and `plan`, refused in `dontAsk` and
  allowed in `auto` and `bypassPermissions`, where the same rule refuses every `file:` address Halo can place.
  3.6.0.46 and 3.6.0.47 had this for the addresses they could not place and still refused the share-name spelling,
  which they read as a folder `c$`; 3.6.0.48, which stopped reading it so, let that spelling through as well. Since
  this version such a deny rule refuses the address in every mode and such an ask rule asks about it, `auto` included
  (as any ask rule, it refuses in `dontAsk` and is not applied in `bypassPermissions`).
  `tests/test_security_round7_paths.py` holds the decision for an open, a read and a screenshot, and fails on
  3.6.0.48's code on Windows; no browser is started for it. Whether Windows or a browser opens the share-name spelling
  as the share, or as a folder `c$`, was not checked.

### Docs

- **The pages are corrected or added to in 44 places on eight pages**, each with its entry in
  [docs/CORRECTIONS.md](docs/CORRECTIONS.md)'s 3.6.0.49 section. A page's sentence is replaced. A released note is not
  rewritten: thirty-nine places of released notes have a dated line under them, twenty-nine in the notes of 3.6.0.48
  and ten in older notes. An entry of the corrections list keeps its words too: forty-four places in entries of
  earlier sections have a dated line under their entry, and two sentences of the 3.6.0.48 section's lead a dated
  paragraph. SECURITY.md has a new section, "3.6.0.49: a bare Read rule and an address Halo cannot place", and its
  Supported versions part names this version. The limits page's Security part has one new line.
- What the corrections say. A Read rule that names a path is held against the files of the commands Halo reads as file
  readers, not against what `ls`, `find`, `du`, `git`, `realpath` or `readlink` name. `plan` refuses a command that
  only reads when it is wrapped in another command, fed by `xargs` or led by a variable setting, also inside the
  working folders. A Read deny rule on an outside folder does not refuse a `grep -R` that walks into a symbolic link
  to that folder. A command on the line after a PowerShell `#` right after a value can get the mode's answer in more
  statements than the two the limits page named (`return $a#'` for one). A PowerShell line meets the first PowerShell
  deny or ask rule when a fourth `cmd /c`, `powershell -Command` or `Start-Process` text is nested inside three
  others, not when the fourth text is another shell's. In a folder you have not trusted, only Halo's git that handles
  the folder's filters denies by name a transport a config allows by name. The `launch-*.json` files in Halo's folder
  are among the key files Halo hides and a hand-out's worker is refused. Text after the closing quote or bracket of an
  address in an MCP error text is masked as the rest of the text is, not by shape only. A `~/.claude/.env` is still
  refused by a plain `Read(.env)` deny rule of your user settings when Halo runs in `~/.claude`, in your home folder
  or above it. Setting a glob option in a separate Bash command does not carry to the next command.
- Where tests ran. Several sentences said of a test that it ran "in Windows PowerShell 5.1 only" or "on Linux only",
  or was "not run on macOS", where the records of GitHub's checks before 3.6.0.48's tag show more. By the logs of one
  run, these passed on GitHub's Linux, macOS and Windows machines: the test that runs a plugin's PowerShell hook (it
  takes the first of `pwsh` and `powershell` it finds; the logs do not say which ran), the Git LFS tests that need
  real git-lfs, and a Studio browser module; the `/net` link tests passed on its Linux and macOS machines and were
  skipped on Windows. By the job list of the run on the commit before the tag, every shard of the test suite ended
  with success on the three systems at the run's second attempt: the entries for the test with a real Chrome, the
  `~/.claude.json` temp-file test and the file-mode check of an MCP server's log rest on that. "2.43 on Linux", given
  as the oldest git that was run, stands on no record kept of the runs. Some lines of SECURITY.md now say which part
  of them is read in the code and held by no test (for one: the walk of a folder of more than 20,000 names).
- The limits page counts the checks made on 3.6.0.48's tag (2026-12-31), which were made after that release: its
  opening paragraph names them and their record, and the places that count the installer's real runs count the Linux
  install and the Windows install made on that tag (the Windows one with the line the pages give since 3.6.0.48). Its
  list of what is not run for real has an item for this version's fix, and the item for 3.6.0.48's changes says "that
  version" where it said "this version".
- The counts of 3.6.0.48's own notes and of its section of the corrections list are set right (the reading before that
  tag changed 71 entries, not 68), and older notes get a dated line where they said more, or less, than the code or
  the record did: notes of 3.6.0.46, 3.6.0.26, 3.3.14.0, 3.3.11.0, 3.0.2.0 and 2.0.10.

### Known limits

- **A Read rule is not held against a command that lists a folder** (new on the limits page, not new in Halo). Your
  Read deny and ask rules that name a path are held against the files of the commands Halo reads as file readers
  (`cat`, `grep` ...), not against what `ls`, `find`, `du`, `git`, `realpath` or `readlink` name: under
  `Read(~/.ssh/**)`, `ls ~/.ssh` in Bash gets only the row of a read outside the working folders (asked about in
  `default`, `acceptEdits` and `plan`, where a workflow run's command consent lifts the ask; refused in `dontAsk`;
  allowed in `auto` and `bypassPermissions`), and in the working folders a listing of a folder that a Read rule names
  is allowed in every mode. A rule for the whole Read tool (a bare `Read`, or a tool-name pattern such as `Re*`) is
  held against no command's files. What to do: keep such a folder outside the working folders.
- The fix of this version is held by a test on the decision alone. No browser was started for it, and whether Windows
  or a browser opens `file://localhost/c$/x` as the share or as a folder `c$` was not checked.
- Everything else is as in 3.6.0.48: what that version leaves open is on [docs/KNOWN-LIMITS.md](docs/KNOWN-LIMITS.md),
  under Security, with the wording this version sets right.

## [3.6.0.48] - 2026-12-31

This version closes the security items that were still open on record after 3.6.0.47, where a bounded change closes
one; what it leaves open is on the limits page, under Security. Before any change, the open items of that part of the
limits page, of the security review of 3.6.0.45 and of the reviews of 3.6.0.46's fixes were read against 3.6.0.47's
code, together with what other parts of the limits page and the records of earlier fixes had left open (266 items; a
check of that list found eight more), and the 53 alerts that GitHub's code scanning listed were read in the code: six
were read as real, 23 as false alarms, 18 are in test code and six are how the thing is meant to work. The code at the
six real places is changed, and what is closed is in the lines below (Fixed), each fix made with a test written before
it, but for two kinds: the new Windows install line, tried by a script against a stand-in installer (a test holds the
line's form on the two pages), and the fixes made after the reading of this version's notes and pages before its tag,
whose tests were written with them (each fails on the code before its fix).

A second pass then tried to get past the fixes by attempts against the code, most of them run: 874 attempts, 64
findings, 51 of them material. All 51 are fixed, each after a failing test for it was written. Of the other 13, three
are fixed and two are fixed in part; of the eight that are left, six are on the limits page and two were read in the
code as out of reach in ordinary use. One review of the joined fixes followed (2026-12-30: nine reviewers that had not
written the fixes, each told to show a finding by running it). It listed 19 findings to fix before a release, 12
lesser ones and 14 notes. The 19 are fixed, and ten of the 12 lesser ones; of the other two, one is fixed in part (a
folder walk that follows links, under Known limits) and one is a cost of a fix, which the limits page names. The fixes
made after that review were not reviewed again. A reading of this version's notes and pages before its tag (Docs,
below) then showed more faults in the code; those are fixed too.

Some things that ran without a question in 3.6.0.47 are now asked about or refused (Changed, below). The largest: a
Bash command that only reads (`ls`, `cat`, `grep`, `find`, `git status` ...) and names a path outside the working
folders, or one Halo cannot place, is asked about in `default`, `acceptEdits` and `plan` and refused in `dontAsk`. Up
to 3.6.0.47 such a command ran without a question in every mode, whatever path it named, unless a Read deny rule of
yours named that path (or, outside `bypassPermissions`, a Read ask rule). `auto` and `bypassPermissions` allow it as
before, a Read allow rule for the folder allows it, and a workflow run's command consent lifts the ask for the agents
it names: that is Halo's own choice, made because an agent that holds consent can run any program, and a program reads
any file. Among the others: more Bash and PowerShell commands meet your Read and Edit rules; an Edit ask rule asks
about a shell write to its path; a gh command is decided with the repository's git config, as `git status` is; a
repository's own committed settings no longer approve its own MCP servers; a plain path in a rule of your user
settings names a file in the folder Halo runs in; and a program other than Halo needs a key to talk to a llama-server
or FreeToken that Halo started on this machine.
  Correction (2027-01-01, in 3.6.0.49): of "unless a Read deny rule of yours named that path": not for every such
  command: a Read deny rule (or, outside bypassPermissions, a Read ask rule) was held only against the paths of the
  commands Halo read as file readers (`cat`, `head`, `grep` ...), not those of `ls`, `find`, `du`, `git`, `realpath`
  or `readlink`, nor up to 3.6.0.47 those of `fold`, `fmt`, `expand`, `unexpand`, `pr`, `column`, `comm` and `tsort`,
  so under `Read(~/.ssh/**)` `ls ~/.ssh` ran in every mode. In 3.6.0.48 the rule still does not meet `ls`, `find`,
  `du`, `git`, `realpath` or `readlink`: `ls ~/.ssh` gets only the row of a read outside the working folders (asked in
  default, acceptEdits and plan, refused in dontAsk, allowed in auto and bypassPermissions; a workflow run's command
  consent lifts the ask). Nor in every mode: up to 3.6.0.47 too, `plan` refused such a command wrapped in another
  command, fed by `xargs` or led by a variable setting, wherever it read.

The fixes are shown with tests (stand-ins). Nothing here is yet run on this release's tag, and some of it was not run
for real at all: no llama-server or FreeToken binary was started with its key, gh was not run and PowerShell 7 was not
run; git-lfs itself ran only in tests (they skip where git-lfs is not installed; Known limits). The decisions for
2,388 Bash command texts kept from real workflow runs on record for 3.6.0.43 to 3.6.0.46 were replayed through this
version's code, in `acceptEdits` with a run's consent, nothing run: 2,344 are decided as in 3.6.0.47, and the 44
others are lines that only read and name a path outside the working folders, allowed without a question before and now
asked about and lifted by the consent. The pages are corrected or added to in 147 places, and twenty-eight places of
released notes have a dated correction line under them; each has an entry in
[docs/CORRECTIONS.md](docs/CORRECTIONS.md) (Docs, below).
  Correction (2027-01-01, in 3.6.0.49): "PowerShell 7 was not run" says less than the record holds: one test of
  3.6.0.48 (`tests/test_security_round8b2.py`) runs a plugin's PowerShell hook, under a folder whose name holds
  PowerShell code, in the PowerShell it finds, `pwsh` first, and the log of GitHub's run of the checks on a commit
  before the tag shows it passed on GitHub's Linux, macOS and Windows machines. Those logs do not say which PowerShell
  or which version ran it.

Going back: `halo update --to v3.6.0.47` goes back from this version. It brings the faults above back. This version
writes one new kind of file and one new field in a record: a llama-server that Halo starts on this machine gets a key
file, `~/.halo/local/servers/llama-<port>.key`, and its row in `~/.halo/run/local-servers.json` a `key_file` field.
3.6.0.47 uses neither and sends a llama-server no key, so stop a llama-server that this version started before you go
back and start it again after: one that still runs is expected to refuse 3.6.0.47's calls (not run). A FreeToken that
this version starts without `--lan` gets Halo's key for it too (`HALO_SECRET_FREETOKEN_API_KEY` in Halo's env file, as
one started with `--lan` already did); 3.6.0.47 sends that key through the entry's `api_key_env` (read in the code;
not run). An `ollama.hosts` key that this version moved to the env file is found by 3.6.0.47 through the entry's
`api_key_env`. A rule with a plain path in your user settings names a file in `~/.claude` again.

### Fixed

Each line says what was wrong up to 3.6.0.47 and what this version does. The test modules that hold a line are named
in [SECURITY.md](SECURITY.md), "3.6.0.48: the open security items".

#### Reads outside the working folders

- Up to 3.6.0.47 a Bash command that only reads (`ls`, `cat`, `grep`, `find`, `git status`, `git diff` ...) ran
  without a question in every mode whatever path it named, unless a Read deny rule of yours named that path (or,
  outside bypassPermissions, a Read ask rule), so an agent could list and read your home folder without being asked.
  Since 3.6.0.48 such a command that reads outside the working folders, or names a path Halo cannot place, gets the
  Read tool's row for a read outside: asked in default, acceptEdits and plan (plan refuses, as before, one it does not
  read as one that only reads: one fed by `xargs`, one wrapped in `timeout`, one inside `$( )`), refused in dontAsk
  and where nobody can answer; auto and bypassPermissions allow it as before, and a workflow run's command consent
  lifts it for the agents it names, as any ask a mode makes for a command. Halo also reads `find -- <folder>`, `git
  config -f <file>`, the operands of `git diff`, the file of `git blame --contents`, the folder that `git ls-remote
  <folder>` names, `builtin cd`, what a glob matches and what `xargs` hands to a reader.
  Correction (2027-01-01, in 3.6.0.49): of "unless a Read deny rule of yours named that path": not for every such
  command: a Read deny rule (or, outside bypassPermissions, a Read ask rule) was held only against the paths of the
  commands Halo read as file readers (`cat`, `head`, `grep` ...), not those of `ls`, `find`, `du`, `git`, `realpath`
  or `readlink`, nor up to 3.6.0.47 those of `fold`, `fmt`, `expand`, `unexpand`, `pr`, `column`, `comm` and `tsort`,
  so under `Read(~/.ssh/**)` `ls ~/.ssh` ran in every mode. In 3.6.0.48 the rule still does not meet `ls`, `find`,
  `du`, `git`, `realpath` or `readlink`: `ls ~/.ssh` gets only the row of a read outside the working folders (asked in
  default, acceptEdits and plan, refused in dontAsk, allowed in auto and bypassPermissions; a workflow run's command
  consent lifts the ask). Nor in every mode: up to 3.6.0.47 too, `plan` refused such a command wrapped in another
  command, fed by `xargs` or led by a variable setting, wherever it read.
- Up to 3.6.0.47 Halo decided each Bash command from the session's folder, even after an earlier Bash call had moved
  the shell with `cd`, so a Read rule on `~/.ssh` did not refuse `cat .ssh/id_rsa` after `cd ~`. Since 3.6.0.48 Halo
  reads the line from the folder the shell is really in.
- Up to 3.6.0.47 Halo followed a `cd` that bash does not run, may not run, or runs in a subshell that leaves the shell
  where it was (one in a `#` comment, after `false &&`, in a pipeline, in a list sent to the background, in an `if` or
  `case` branch), and read the words after it in the folder that `cd` names only, so your Read rules were held against
  the wrong folder (`false && cd src; cat x.txt` read `src/x.txt` only). Since 3.6.0.48 Halo reads those words in the
  folder bash is in, in each folder the shell may be in, or, when it cannot know (a comment's `cd`, a pipeline's last
  stage, a loop body), as unknown, and then every Read rule holds.
- Up to 3.6.0.47 a backslash at the end of a line hid a path from your Read rules (`cat ..\` with `/secret/k.txt` on
  the next line, under a Read rule on that file). Since 3.6.0.48 Halo joins such a line as bash does before it reads
  the words, for your Read and Edit rules and for the new check of reads outside the working folders.

#### Rules, and how Halo reads a Bash line

- Read rules and more Bash commands: up to 3.6.0.47 a file given to `source` or `.`, to curl's `-d @file`, `-T`, `-F
  x=@file` or `-w @file`, to `wget --post-file` (also shortened, as in `--post-fi=`), to `scp`, `rsync` or `zip`, or
  to `fold`, `fmt`, `pr`, `column` and the like was not checked against your Read rules. Now those files are checked
  like `cat`'s are, and a folder walk for a Read rule looks at up to 100000 files instead of stopping at 20000. A
  program that opens files with its own code (`python -c`, a script) is still not checked, and neither are the files
  in a `.git` or `node_modules` folder below a walked folder.
- Glob options in the line: up to 3.6.0.47, after `shopt -s dotglob` in the same command a `*` could name hidden files
  that Halo did not check against your rules. Now, in a line that mentions `shopt`, `GLOBIGNORE`, `BASHOPTS` or `bash
  -O` with a glob option, each glob word is checked against every Read or Edit rule that may name a file below its
  folder, hidden files included.
- Git Bash's own folders: up to 3.6.0.47, on Windows, Halo read Git Bash's `/tmp/x` as `C:/tmp/x`, so a rule on your
  real temp folder (or on Git's folder for `/usr` and `/etc`) did not see it. A `cd ../../c/...` from a project in
  your temp folder was also followed into the wrong folder. Now Halo also checks the folder Git Bash opens, as Git for
  Windows sets it up (with the `TEMP` of Halo's own environment), and after such a `cd` it treats the folder as
  unknown, so a file named after it that a command reads meets your Read rules, and one it writes meets your Edit
  rules.
- A folder removed or moved in Bash: up to 3.6.0.47 a rule such as `Edit(build/**)` stopped `rm build/key.txt` but not
  `rm -rf build`, `mv build old`, `rm --recu build` or `rm -rf link/` (a link to the folder, with a slash at the end).
  Now Halo looks inside a folder that a recursive `rm`, a `mv` or an `rsync --delete` takes away, and inside the
  folder a link written with a slash points to. If one of your Edit rules names a file in it, the command is refused
  (asked about, for an ask rule).
- Edit ask rules and Bash writes: up to 3.6.0.47 an ask rule such as `Edit(.env)` asked about the Edit tool, but `echo
  x > .env`, `cp x .env` or `sed -i ... .env` in Bash got the mode's answer (allowed in `auto`). Now those writes are
  asked about. Where nobody can answer (`dontAsk`, `-p`, a workflow run) they are refused, and command consent does
  not lift the ask. `&>`, `>|`, `>&` and `sed -i` (also `sed --in`) now also meet Edit deny rules.
- Program rules through cmd and PowerShell from Bash: up to 3.6.0.47 a deny or ask rule on `python` did not see `cmd
  /c python ...` or `powershell -Command "python ..."` run from Bash. Now Halo reads the text Bash hands to cmd or
  PowerShell, including the spellings `cmd /cpython`, `cmd /q/c python`, `py^thon`, `@python`, `call python`, a
  program behind cmd's `if` or `for ... do`, `powershell -Com`, `powershell //c` and `powershell python ...`. Under a
  Bash deny or ask rule, a PowerShell text that runs a string Halo cannot read (`iex`, `Invoke-Expression`,
  `-EncodedCommand`, `-File`) is now asked about, as from the PowerShell tool.
- An escaped `\>` or `\<` before `&` (`echo \>&python x.py`): up to 3.6.0.47 Halo read it as a redirect, so the
  command after the `&` got past a deny rule `Bash(python:*)` (allowed in `auto`). Now Halo splits the line there and
  the rule refuses it.
- Plain paths in your user settings: up to 3.6.0.47 `Read(.env)` in `~/.claude/settings.json` named `~/.claude/.env`,
  not your project's `.env`. Now a plain path there means a path in the folder you run Halo in, following Claude
  Code's documented path forms. Write `/path` for a file in `~/.claude`. A plain path in a `--settings` file or in a
  managed settings file is read in the folder you run Halo in too, where 3.6.0.47 read it in that file's own folder
  (read in the code, not run).
- Rules added during a session reach running helpers: up to 3.6.0.47 an ask rule from the card's `5` (or a deny or ask
  rule a PermissionRequest hook added) did not reach a helper that was already running. Now it reaches that helper and
  the helpers it starts. Allow rules added later still do not.
- A shell started with its options written together, or with a long option that takes a word: up to 3.6.0.47 no rule
  was held against the text of `bash -eo pipefail -c '...'`, `bash -euo pipefail -c '...'`, `bash -eO extglob -c
  '...'`, `bash --rcfile FILE -c '...'` or `bash --init-file FILE -c '...'`, so under a deny rule `Bash(python:*)`,
  `bash -eo pipefail -c 'python x.py'` ran in `auto` and `bypassPermissions`, and under a Read rule a `cat` inside
  such a text was not refused. Now Halo reads those forms, and zsh's `-oNAME` and `--emulate MODE`, and holds the text
  against your rules as it does for `bash -c '...'` (tested on stand-ins; the 3.6.0.47 side tried on 2026-12-31 on
  that version's code, in an engine made for the try, decisions only).

#### Rules, and how Halo reads a PowerShell line

- A PowerShell write to a path Halo cannot place (`Set-Content $f x`, `Set-Content (Join-Path $d .env) x`,
  `Set-Content @p`) went past your Edit rules, and a workflow's command consent let it run under an Edit ask rule. Now
  an Edit deny rule refuses it in every mode, an Edit ask rule asks about it (refused in `dontAsk` and `plan`, allowed
  in `bypassPermissions`), and consent no longer lifts that ask. `Set-Content out.txt $x` is decided as before, and so
  is a switch's own value (`Remove-Item -Recurse build -Confirm:$false`).
- An Edit ask rule such as `Edit(.env)` was not asked about when PowerShell wrote to that file (`Set-Content .env x`).
  Now it is asked in `default`, `acceptEdits` and `auto` (also under an allow rule `PowerShell(Set-Content:*)`) and
  refused in `dontAsk`. In `plan` it is refused, as before.
- An Edit rule for a folder's files (`Edit(build/**)`) did not stop PowerShell from removing or moving the whole
  folder. Now `Remove-Item -Recurse build`, `Move-Item build old`, `Rename-Item build b2` (also `-NewName b2 -Path
  build`) and `[IO.Directory]::Delete` / `::Move` are held against the rule for every file and folder inside. A copy
  or move into a folder is held by the name each item lands under.
- After a folder change Halo cannot follow, a relative PowerShell path was not checked (after `Set-Location $d`) or
  was checked in the old folder (after a bare `Set-Location` or `Push-Location`, or `'x' | Set-Location`) or in a
  folder named `(Join-Path` inside the old one (after `Set-Location (Join-Path ...)`). Now it meets your first Read or
  Edit rule, as in Bash.
- Halo now lists a PowerShell wildcard the way PowerShell does (`*` also names `.env`; `[!a]` is a set), so
  `Get-Content secret/*` meets `Read(secret/.env)`. A wildcard that names nothing, names more than 200 files or uses a
  set Halo cannot read (`[z-a]`) is held by its folder.
- From PowerShell, a deny or ask rule on a program's name now covers the text of `bash -c '...'` (also sh, zsh, dash,
  ksh) and the command line of `wsl` (also after `~`). That text is read as PowerShell reads it and as Halo reads a
  Bash line, so `bash -c 'env python x'` and `wsl ~ python x` meet a rule on `python`.
- Deny and ask rules on a name now also meet a command after a resource block in a DSC `configuration` (also after an
  attribute), a call whose name is built from quoted text (`& ("New" + "-Item") x`, a `-f` format, backtick escapes;
  also with a group or a variable right after it, a line break inside it, or after an assignment), a command word with
  a bracket right after it (`New-Item(x)`, `&New-Item(x)`), and a command hidden behind a `#` that follows an
  assignment's `=`, an operator or a value (`$a=$b#'`). Another constant call (`-join`, a method such as `.Replace()`)
  is asked about while you have a PowerShell deny or ask rule.
- A PowerShell line Halo cannot place that went past the rough reading's caps (more than 256 top-level closing
  brackets, or more than 1,024 characters from one of them to the line's end) was read without the rest. A line nested
  more than three `cmd /c` / `powershell -Command` / `Start-Process` deep was not read past the third. Both now fail
  closed: such a line meets your first PowerShell deny or ask rule, and past the caps also your first Read and Edit
  rule.
- A deny or ask rule on a program's name did not hold, from Bash or from PowerShell, for cmd's switches written
  together (`cmd /q/c python x.py`) or for the program behind cmd's own `if` and `for ... do` (`cmd /c if exist x.py
  python x.py`, `cmd /c for %i in (1) do python x.py`). It now does.

#### git and gh, and the git Halo runs by itself

- Gh and the repository's config: Halo used to treat a gh command that only reads (`gh pr view`, `gh pr status`) as
  read-only even in a repository whose own git config names a program that `git status` runs there. Since 3.6.0.48 gh
  is decided there as `git status` is: asked in default and acceptEdits, refused in plan and dontAsk.
- Git and gh spelled with quotes the shell removes (`g''it status`, `g''h pr status`, `g\h pr status`) used to skip
  the repository-config check. They now meet the repository-config check as the plain spelling does; an allow rule
  written for the plain spelling does not match them.
- Nested repositories the index records without a `.gitmodules` entry: the permission side now reads their git config
  too, because `git status` goes into them. A split index is read with the shared index it names. A repository whose
  index Halo cannot read counts as one whose config names a program.
- Git LFS in a folder you have not trusted: Halo's own git that reads or checks out files there now sets
  `GIT_LFS_SKIP_SMUDGE=1`, so Git LFS is told to download nothing (git-lfs was not run for this).
- A Git LFS extension that a repository's own config names (`lfs.extension.<name>.clean` or `.smudge`) used to run in
  the git Halo starts in a folder you have not trusted, and in a model's `git status` in plan mode too. Halo's own git
  there now runs no Git LFS for that call, and the extension counts as a program, so `git status` there is asked in
  default and acceptEdits and refused in plan and dontAsk (tested with real git-lfs on Windows).
  Correction (2027-01-01, in 3.6.0.49): not on Windows only. The two tests that need real git-lfs skip where it is not
  installed; before the tag they were run with it on one Windows PC and, in GitHub's checks of the release branch, on
  GitHub's Linux, macOS and Windows machines.
- `git cat-file --filters` runs the repository's filters, Git LFS among them, which may download through the ssh
  command, password helper, credential helper or Git LFS custom transfer agent a repository names. Such keys now count
  for it as for a command that contacts a remote, also when `--filters` is shortened as git takes it (`--filt`).
- `gh ... --web` and `-w` (`gh pr view --web`, `gh issue view 3 -w`; not `gh run list -w`) open your browser. They no
  longer count as gh commands that only read.
- Older git: before git 2.31, or when the version cannot be read, Halo now also puts the settings it turns off on the
  command line. In a folder you have not trusted, a transport a config allows by name is denied by that name. Both
  were tested with versions fed to the code.
  Correction (2027-01-01, in 3.6.0.49): of "a transport a config allows by name is denied by that name": only for
  Halo's own git there that handles the folder's filters. Its other calls there, `halo audit`'s among them, turn off
  git's own seven transports by name (`file`, `git`, `ssh`, `http`, `https`, `ext`, `fd`) and every other one that no
  config allows by its own name; a transport a config allows by another name is not denied for them. Before git 2.26
  it is denied only where the repository's own config or a submodule's allows it, not where only your global or system
  config does.
- Orchestra in a folder you have not trusted: its git is now Halo's own. The folder's fsmonitor, filters, hooks,
  signing program and merge drivers do not run in its worktrees, merges and commits. Every diff there gets
  `--no-ext-diff`.
- `halo audit`: its git now runs with fsmonitor, signature display and the transports git names (`file`, `git`, `ssh`,
  `http`, `https`, `ext`, `fd`) off in every folder (a transport a config allows by another name is not denied for
  it). In a partial clone it scans the blobs that are on this computer instead of downloading the rest.

#### MCP servers, keys and settings

- MCP error texts: up to 3.6.0.47 only http, https, ws and wss addresses in an MCP error text were cut, a quote or
  bracket ended the cut, and a second address glued to the first by a comma kept its password. Since 3.6.0.48 every
  `scheme://` address, of any scheme, is cut to scheme://host:port/path, one by one, IPv6 hosts in brackets, and known
  key shapes read ***. Where Halo makes the text with the server's config at hand (a server's connect, transport and
  tools/list errors, an MCP tool's, resource's or prompt's error, the server's log as shown), the values of 8
  characters or more it put into the server's headers, into an env variable whose name reads as a credential or whose
  value looks random, and into its url's user, password, query and fragment read *** too; `halo mcp login`'s lines and
  the deep dive's port and TLS line are masked by shape only.
  Correction (2027-01-01, in 3.6.0.49): not in every case for the server's log as shown. `L` in `/mcp` and the deep
  dive take those values from the server's config as its file writes them, before a `${VAR}` is filled in, so a value
  filled in from a `${VAR}` is masked there by shape only, as this section's Known limits say.
- Two MCP error texts were kept raw: the tools/list failure that `halo mcp test` and `t` in `/mcp` print, and the one
  kept for a server that connects and then fails to list its tools. The same went for the error texts of an MCP tool's
  call, of listing and reading an MCP server's resources, of loading an MCP prompt, of an `@`-mention of an MCP
  resource and of `halo mcp login`'s authorization, token exchange and token refresh: each held the error as it came.
  Since 3.6.0.48 all of them are scrubbed where they are made.
- The server log as shown: `L` in `/mcp` showed a server's log lines as written, and the deep dive masked them by
  shape only. Since 3.6.0.48 both show them scrubbed as an MCP error text, with the values of 8 characters or more
  that the server's config writes in its headers, in an env variable whose name reads as a credential or whose value
  looks random, and in its url's user, password, query and fragment masked too.
- On Linux and macOS the per-server MCP log `~/.halo/mcp/<server>.log` is created readable by you only, and an older
  one is brought to that mode when Halo opens it.
- `halo mcp login`: when OAuth discovery fails it names the address it asked without the url's userinfo, in one line;
  for a url it cannot use it says so in one line: `could not read the server URL ? to discover OAuth endpoints from`
  when the url cannot be parsed or names no host, and `no server URL to discover OAuth endpoints from` when it has no
  scheme or nothing between `//` and its path. A token answer without an access_token now names only the key names on
  a list Halo keeps (those OAuth and OpenID Connect answers use, and a few more) and counts the others.
  Correction (2027-01-01, in 3.6.0.49): of "for a url it cannot use it says so in one line": not in every case. A
  `file:` url with something between `//` and its path but no host in it (`file://@/some/path`) shows `file://` and
  its path in place of `?`, and `no server URL to discover OAuth endpoints from` also stands for a url with a scheme
  and no `//` after it (`https:example.com/mcp`).
- `halo mcp list`, `get` and `/mcp` used to show a stdio server's command and args after `${VAR}` was filled in, and
  `halo mcp fix` its command, so a token from your shell or a settings file's env block could appear. Since 3.6.0.48
  they show the entry as written: `${GITHUB_TOKEN}` stays `${GITHUB_TOKEN}`.
- A value after a secret-named flag is now hidden also when it starts with `-`. An arg equal to a secret-named
  variable's value is hidden at any length. A random-looking arg or url path segment is hidden after any flag or none.
  The command itself goes through the same mask.
- A remote server's url in `halo mcp list`, `halo mcp get`, `/mcp` and the TUI's MCP list hides a secret-named
  variable's value of 8 characters or more carried in its path, also one set only in a settings file's `env` block.
- `halo mcp add`'s confirmation line and `halo media`'s status mask the entry with `halo mcp list`'s rules, counting
  only the environment Halo runs with (not a settings file's `env` block), and the deep dive's prompt to the model
  masks it by its own rules (`***`), now the command and a value starting with `-` too. The files keep what you typed.
- A settings file or `~/.claude.json` whose `enabledMcpjsonServers`, `disabledMcpjsonServers` or `disabledMcpServers`
  was not a list (a number, say) stopped the reading of the folder's MCP servers with an error. Since 3.6.0.48 such a
  value names nothing, and the string items of a list still count.
- A repo's own committed `.claude/settings.json` could approve its own `.mcp.json` servers once you trusted the
  folder, so a server that a `git pull` added could start without a question. Since 3.6.0.48
  `enableAllProjectMcpServers` and `enabledMcpjsonServers` are never taken from that file; in a trusted folder (or a
  git worktree of a trusted repository) your settings, a `--settings` value, managed policy and
  `.claude/settings.local.json` still approve, and in any folder `~/.claude.json`'s entry for that folder.
- Only the JSON value `true` of `enableAllProjectMcpServers` now approves all of a project's servers. Up to 3.6.0.47
  any value Python reads as true did, the string "false" among them.
- An `.mcp.json` nested too deep to load now gives a notice (`not valid JSON: nested too deep`) and no server from it.
  `halo --mcp-config`, `--settings` or `--agents` with a value nested that deep now stops with one line (`... not
  valid JSON (nested too deep)`) and exit code 2, as for other JSON that does not parse. A `managed-mcp.json` nested
  too deep is logged and read as empty, as for its other parse errors. Up to 3.6.0.47 they raised RecursionError.
- The address cut of an MCP error text, the url masks of `halo mcp list` and Halo's url-credential mask read a long
  run of letters, digits, `+`, `.` and `-` once. Up to 3.6.0.47 an arg of 100,000 such characters took seconds in
  `halo mcp list`. The credential mask now also hides the `user:password@` of an address whose scheme follows `_` or a
  digit (`db_postgres://u:p@h`).
  Correction (2027-01-01, in 3.6.0.49): also where the scheme follows a letter outside A to Z with no break
  (`épostgres://u:p@h`): up to 3.6.0.47 the mask left that `user:password@` in the text too. No test holds this case.
- Halo's own secret values in tool output: up to 3.6.0.47 Halo hid them only in what Read, Grep, Bash, BashOutput and
  PowerShell showed. Now it hides them in the text output of every tool its tool registry runs (an MCP server's tool
  and WebFetch among them) and in each text block of an output made of blocks. Still not searched: a session's Agent
  tool result, plan mode's answers and, in an interactive session, the Builder's and AskUserQuestion's, hook output, a
  file named with `@` in a prompt or given with `--file`, and blocks that are not text.
- More of Halo's key files are on the list: the host's pair records and TLS key, the hub's member records and TLS key,
  a peer's pair keys, `halo proxy`'s token, the `launch-*.json` files, the local model servers' key files and the
  pool's key. Each base64 line of 8 characters or more of a PEM key is hidden on its own, so a whole line of the key
  printed is hidden too; a piece of a line is not.
- A listed file with a byte-order mark is read as JSON. In a listed file that still cannot be read as JSON, each
  quoted value right under a key-like quoted name is now found by itself. Up to 3.6.0.47 only the whole text was
  hidden.
- `halo export -o FILE` now creates FILE 0600 on Linux and macOS, as the session log it copies. Up to 3.6.0.47 it got
  your umask's mode.
- An `ollama.hosts` entry with no `name` whose `api_key` value Halo moves to the env file is now named, in the
  variable, in Halo's line and in `halo doctor --config`'s finding, by its address without user name, password, query
  and fragment. This holds also for an address Halo cannot read. Up to 3.6.0.47 the address as written was used,
  password included.
- Studio sends no answer whose content type or header holds a line break. It answers 500 instead.
- The opt-in close trace (HALO_CLOSE_TRACE) names a refused start by the first item of its argument list only. A
  command given as one string is still written whole, on a line cut at 200 characters.

#### Links, the Browser, packs, plugins and unpacking

- Glob listed the names (not the contents) of files that a file link, a folder link or a junction in the project led
  to outside the working folders. Since 3.6.0.48 it leaves them out, as Grep's built-in search has done since
  3.6.0.46. A link that stays inside is still listed.
- When Halo asked about a Read, Glob or Grep outside the working folders whose path went through a link, the question
  named only the path inside the project. Since 3.6.0.48 its reason ends with `; <path> leads to <real place>`.
- A Browser read or screenshot was decided on the address Halo noted after the last call, so a page that had moved
  itself to a local file, or showed one in a frame, was answered. Since 3.6.0.48, after a Browser action and before
  its answer, Halo checks the page's live address and every frame's address. When a `file:` address there is a Read
  that is denied, or would be asked about, the answer is a refusal in place of the page's text or picture. The action
  itself (an open, a click, a script) has already run.
- On Windows `file://localhost/c$/x` (and `file:///c$/x`, `%24` too) was read as a folder `c$` of the current drive,
  so no Read rule for the share's files saw it. Since 3.6.0.48 it is an address Halo cannot place: any Read deny rule
  refuses it and a Read ask rule asks about it.
  Correction (2027-01-01, in 3.6.0.49): not any Read rule in 3.6.0.48: only a Read deny or ask rule that names a path
  was held against it, and a bare `Read` rule was not. The line's "no Read rule for the share's files saw it" holds
  for rules that name a path: in 3.6.0.46 and 3.6.0.47 a bare `Read` deny rule refused this address, as a Read of
  `\c$\x`, and in 3.6.0.48, under a bare `Read` deny rule alone, it was decided as with no rule: asked about in
  `default`, `acceptEdits` and `plan`, refused in `dontAsk`, allowed in `auto` and `bypassPermissions`. 3.6.0.49 holds
  a rule for the whole Read tool against it, a bare `Read` or a tool-name pattern such as `Re*` (its Fixed).
- A plugin's or a pack's PowerShell hook (`"shell": "powershell"`) under a folder whose path holds a character
  PowerShell reads (`$`, `;`, a quote, a bracket ...) had that path written into its command. Since 3.6.0.48 such a
  path goes in as `${env:CLAUDE_PLUGIN_ROOT}` and PowerShell reads it from the variable; a plain path is written as
  before.
- A plugin's or a pack's MCP server that Halo starts as a program got provider keys filled into its command and args.
  Since 3.6.0.48 its command and args expand without the provider keys Halo knows and the names in Halo's key file, as
  a project's server does; a key still reaches it through a variable its own `env` block names.
- `halo pack enable <id> --grant-all` gave a pack Halo does not ship its `mcp:<server>` grants with no question. Since
  3.6.0.48 they are listed in the same one question ("its MCP server <server> starts as a program with your rights",
  or, for a server its entry reaches by a url, "its MCP server <server> is reached at the url its entry names (Halo
  starts no program for it)"), and Studio's Pack Manager shows them in the same dialog.
- `halo doctor`'s effort line, the config conflicts list, the where views and the gateway check before `claude auth
  status` read an untrusted folder's settings unfiltered. Since 3.6.0.48 each passes the folder's trust, so they read
  them filtered, as a session does.
- Writing `~/.claude.json` and a project's `.mcp.json` went through a leftover temp file (keeping its mode) or a link
  at the temp name. Since 3.6.0.48 the temp name is removed and created anew (on Linux and macOS with no link
  followed); a new `~/.claude.json` is owner-only on Linux and macOS.
- On a Python without tarfile's `filter=` (3.10.0 to 3.10.11, 3.11.0 to 3.11.3), Halo's own unpack of a llama.cpp tar
  archive kept the archive's modes (a set-user-id bit included) and, as root, its owner, and a link chain longer than
  the path limit could pass its check. Since 3.6.0.48 it takes the set-user-id, set-group-id and sticky bits and the
  group and other write off each file and folder, gives each member the running user as owner, and a member whose
  place cannot be resolved (a loop of links, a chain past the path limit) fails the unpack, except on a Windows volume
  that does not support resolving a final path (Known limits); a link whose target is not written yet is still
  allowed.
- A llama.cpp `.zip` was unpacked straight into `~/.halo/runtimes/<tag>/` and wrote through a link or junction already
  there. Since 3.6.0.48 it is unpacked into a new `.unpack-*` folder beside it and moved into place; a folder whose
  place is a link or junction fails the unpack (`unpack failed: '<name>' is a link or junction already in the
  destination`).
- An install or an update from git built Halo with setuptools 68 or later, normally the newest. Since 3.6.0.48
  `pyproject.toml` pins setuptools 84.1.0, the version CI builds with, and `tools/vendor_wheels.py` downloads that
  version for the offline work-box install.

#### Studio, local model servers and hand-outs

- A Studio that ended without closing left `~/.halo/studio.json` behind, and `halo studio`, `--edit` and `--stop` then
  trusted whatever answered on its port: they opened your browser there with the old key, or posted the key to it.
  Since 3.6.0.48 Halo uses that Studio only while the recorded process still runs and its start time, read now,
  matches the one recorded. Where the file holds no start time (written before 3.2.2.0, or when none could be read),
  the process's command line must show `halo studio` instead; on macOS such a file is not used. Otherwise it sends the
  key nowhere, clears the file, and `halo studio` starts a new Studio.
- Studio's page, which is served without its key, told any program on the computer your newest live session's id and
  your running packs' sections. The page now asks for them with its key (`GET /api/boot`) before it paints.
- A click on a path looked through a link, a Windows junction or a mapped drive that led to another machine. Halo now
  reads each link on the way without following it. It refuses a link that leads to another machine or into `/net`, and
  a Windows drive mapped to a share.
- A llama-server that Halo starts on 127.0.0.1, and a FreeToken started without `--lan`, had no key (the pool's
  llama-server and a FreeToken started with `--lan` had one), so any local program, any account on the machine, or a
  web page that reaches this machine's own addresses could use it. llama-server now gets a fresh key in
  `~/.halo/local/servers/llama-<port>.key` (`--api-key-file`). FreeToken gets its key in its environment
  (`HALO_SECRET_FREETOKEN_API_KEY` in Halo's env file). Halo's own calls send the key, also through a
  `huggingface.local_servers` entry with no key of its own whose url is such a server's loopback address, and to
  `embeddings.base_url` at such an address while `embeddings.api_key` is unset.
- For a host with a key that you marked for hand-outs, one DNS lookup was checked and another was used for the
  connection. In a hand-out's worker each connection to that host now goes direct, and it is closed before anything is
  sent unless the address it reached is loopback, private or link-local. A Teredo address does not count as local.

#### Installing

- The Windows install line ran the saved installer even when its download had failed. The line the README and
  docs/INSTALL.md gave from 3.6.0.45 to 3.6.0.47 saved the installer to your temp folder and then ran that file in a
  second command, whether `irm` had fetched it or not; with no network, or behind a proxy, it ran an
  `install-halo.ps1` that was already there, such as the one an earlier run saved. The pages now give `irm
  https://raw.githubusercontent.com/roloVibes/Halo-Harness/<tag>/scripts/install-halo.ps1 -OutFile
  $env:TEMP\install-halo.ps1; if ($?) { powershell -ExecutionPolicy ByPass -File $env:TEMP\install-halo.ps1 }`, which
  runs the file only when the download succeeded. Typed in Windows PowerShell 5.1 against an address where nothing
  answers, with a stand-in file already in a scratch temp folder, the earlier line ran the stand-in and the new one
  printed the error of `irm` and ran nothing. The installer's file is not changed.
  Correction (2027-01-01, in 3.6.0.49): not typed: each line was put in a script file and run by Windows PowerShell
  5.1 with `-File`, against an address where nothing answers, with a stand-in file already in a scratch temp folder;
  the earlier line ran the stand-in and the new one printed the error of `irm` and ran nothing.

### Changed

- **Some things that ran without a question in 3.6.0.47 are now asked about or refused, and some output reads
  differently.** The lines below, grouped by area, say what changes in ordinary use and, where there is something to
  do about it, what.

#### Reads outside the working folders

- A Bash read outside the working folders (`cat /etc/os-release`, `ls ..`, `cd .. && ls`, `ls ~`, `cat ~/.gitconfig`,
  `du -sh ~`, `find / -name x`, `cat $FOO/x`, `git diff ../other/a.txt a.txt`): was allowed in every mode unless a
  Read deny rule of yours named the path (or, outside bypassPermissions, a Read ask rule); now asked in default,
  acceptEdits and plan and refused in dontAsk; in those three modes it is refused where nobody can answer (`halo -p`,
  as a recorded permission denial, and a workflow run's agent that holds no consent); auto and bypassPermissions allow
  it as before. What to do: answer the card; on a line that only reads, "Yes, always" saves a `Read(//<folder>/**)`
  rule that allows it from then on (for a path Halo cannot place, such as `cat $FOO/x` or, on Windows, a path in Git
  Bash's own folders such as `cat /etc/os-release` or `find / -name x`, a `Bash(<command>:*)` rule such as
  `Bash(cat:*)`), or add such a Read allow rule yourself, or use auto.
  Correction (2027-01-01, in 3.6.0.49): of "unless a Read deny rule of yours named the path": not for every such
  command: a Read deny rule (or, outside bypassPermissions, a Read ask rule) was held only against the paths of the
  commands Halo read as file readers (`cat`, `head`, `grep` ...), not those of `ls`, `find`, `du`, `git`, `realpath`
  or `readlink`, nor up to 3.6.0.47 those of `fold`, `fmt`, `expand`, `unexpand`, `pr`, `column`, `comm` and `tsort`,
  so under `Read(~/.ssh/**)` `ls ~/.ssh` ran in every mode. In 3.6.0.48 the rule still does not meet `ls`, `find`,
  `du`, `git`, `realpath` or `readlink`: `ls ~/.ssh` gets only the row of a read outside the working folders (asked in
  default, acceptEdits and plan, refused in dontAsk, allowed in auto and bypassPermissions; a workflow run's command
  consent lifts the ask). Nor in every mode: up to 3.6.0.47 too, `plan` refused such a command wrapped in another
  command, fed by `xargs` or led by a variable setting, wherever it read.
- A read-only command wrapped or mixed with a command an allow rule covers (`timeout 5 cat /etc/x`, `echo $(cat
  /etc/x)` under `Bash(echo:*)`, `npm test && cat /etc/x` under `Bash(npm:*)`): was allowed in default, acceptEdits
  and dontAsk (plan refused it, as it still does, and consent does not lift that refusal); now asked in default and
  acceptEdits and refused in dontAsk. What to do: a Read allow rule for the folder; the card's "Yes, always" proposes
  a Bash rule for the other command, which does not allow the read outside.
  Correction (2027-01-01, in 3.6.0.49): not for every wrapped read: for `timeout 5 cat <file>` (also under `nohup`,
  `time`, `command`, `builtin` or `setsid`) with a path Halo can place, "Yes, always" proposes `Read(//<folder>/**)`,
  which allows the line from then on in default, acceptEdits and dontAsk (plan still refuses it). Under another
  wrapper it proposes a Bash rule for the wrapper: `Bash(nice:*)`, `Bash(stdbuf:*)` or `Bash(ionice:*)` does not allow
  the read outside, and `Bash(env:*)`, `Bash(sudo:*)`, `Bash(exec:*)`, `Bash(chrt:*)` or `Bash(taskset:*)` does allow
  it in default, acceptEdits and dontAsk. On Windows `/etc/x` is in Git Bash's own folders, which Halo does not place,
  so for `timeout 5 cat /etc/x` it proposes `Bash(timeout:*)`, which does not allow the read outside; for `echo $(cat
  /etc/x)` and `npm test && cat /etc/x` it proposes a Bash rule for the other command (`Bash(echo:*)`, `Bash(npm
  test:*)`), which does not allow the read outside.
- An `xargs` fed by something other than a listing of the working folders (`cat list.txt | xargs cat`, `git diff
  --name-only | xargs cat`, `find -L . | xargs cat`, `grep -Rl x . | xargs cat`): was allowed in default, acceptEdits
  and dontAsk; now asked in default and acceptEdits, refused in dontAsk (plan refused it before). `find . | xargs grep
  x`, `git ls-files | xargs wc -l` and `grep -rl x . | xargs wc -l` are unchanged.
- A relative read after an earlier Bash call's `cd` out of the working folders (`cd ~`, then `ls` or `git status`):
  was allowed; now asked in default, acceptEdits and plan, refused in dontAsk; in acceptEdits a `touch` or `mkdir`
  there is now asked. What to do: `cd` back, or a Read allow rule for that folder.
- A typed `/name` whose pre-run `` !`cmd` `` span reads outside the working folders (`cat ~/.gitconfig`): was run in
  every mode; now stops the command with `pre-execution command not permitted` in every mode but auto and
  bypassPermissions, unless an allow rule covers it. What to do: a Read allow rule for that folder.
- A workflow run with command consent: a Bash line of a consented agent that reads outside the working folders is
  asked by the mode now where the agent runs at default, acceptEdits or plan, and the consent lifts that ask, so it
  runs as in 3.6.0.47, and the step's line counts it among the commands that ran under consent; an agent the consent
  does not name, or a run without consent, has it refused there (nobody can answer). In a session at dontAsk the line
  is refused, consent or not, where 3.6.0.47 ran it; an agent that runs at auto or bypassPermissions reads there
  without consent, as before. In a session at `plan` this is the one ask consent lifts (plan still refuses such a read
  wrapped in another command, inside `$( )`, fed by `xargs` or beside a command that does not only read, consent or
  not), and the line a run prints before its first step says so (up to 3.6.0.47 it said there that consent takes no
  effect, which was true then).
- A line you type with `!` that reads outside the working folders (`!cat ~/.gitconfig`): was run at once; now it shows
  a card in default, acceptEdits and plan and is refused in dontAsk. What to do: answer the card, or add a Read allow
  rule for that folder.

#### Rules, and how Halo reads a Bash line

- Under a deny `Read(.env)`: `source .env`, `. .env`, `curl -d @.env <url>`, `curl -T .env`, `curl -w @.env <url>`,
  `wget --post-file=.env` (also `--post-fi=.env`), `scp .env host:`, `zip o.zip .env`, `fold .env` and the like. Old:
  asked in default and allowed in auto (the eight read-only-list readers were allowed in every mode). New: refused in
  every mode, `bypassPermissions` too. With a `Read(.env)` ask rule they are asked about. What you can do: remove or
  narrow the rule, or copy what you need to another file.
- Under a Read path rule, a Bash folder walk (`grep -r`, `rg`, `cp -r`, `tar c`, `mv`, `scp -r`, `rsync -a`, `zip -r`)
  of a folder with more than 20000 files (files under `.git` and `node_modules` not counted). Old: no file past 20000
  was looked at (`grep -r`, `rg`, `cp -r` and `tar c`; `mv`, `scp`, `rsync` and `zip` did not walk). New: up to 100000
  files are looked at; past that the command is refused under a deny rule that may name a file below the folder (asked
  under an ask rule), with or without such a file in it. What you can do: name a smaller folder, or narrow the rule.
- Under a Read or Edit path rule, a line that mentions `shopt`, `GLOBIGNORE`, `BASHOPTS` or `bash -O <glob option>`
  together with a glob word whose folder such a rule may reach into. Old: decided by the files Halo listed. New:
  refused (asked under an ask rule), even where bash's glob names no file a rule names. What you can do: name the
  files outright, or set the option in a separate command.
  Correction (2027-01-01, in 3.6.0.49): the second way does not work. In the same line a `shopt` is refused as this
  bullet says, and each Bash call starts a new `bash -lc`, so an option that `shopt` sets in one call is not set in
  the next. What you can do is name the files outright.
- On Windows, under a Read or Edit path rule: a relative `cd` from a folder in your temp folder or Git's folder that
  Git Bash reads otherwise than Windows (`cd ../../c/x`), then a relative file word. Old: the word was read in the
  Windows folder. New: the folder is unknown, so a file word the command reads meets your Read path rules and one it
  writes meets your Edit path rules (refused under a deny rule). What you can do: `cd` to an absolute path (`cd /c/x`)
  or write the full path.
- Under a deny `Edit(build/**)`: `rm -rf build`, `mv build old`, `rm -rf .` and `rsync --delete` into build. Old:
  asked in default, allowed in acceptEdits (`rsync --delete`: asked) and auto. New: refused in every mode. Under a
  deny `Edit(.env)`, `rm -rf <folder>` with a `.env` somewhere below is refused too; with none below, it is decided as
  before. Under an ask rule these lines are asked about, and in plan they are now asked where plan refused them. What
  you can do: remove the ruled files first, or narrow the rule.
- Under a deny `Edit(.env)` with a `.env` below the folder a link points to: `rm -rf link/` and `mv link/ x` (a slash
  at the end). Old: asked in default, allowed in acceptEdits and auto. New: refused in every mode. `rm -rf link` (no
  slash) removes only the link and is decided as before.
- Under a deny Edit or Read rule, shortened long options: `rm --recu build`, `sed --in s/a/b/ .env`, `mv --targ=dist
  .env`, `wget --post-fi=.env <url>`. Old: decided as with no rule (allowed in auto). New: refused in every mode, as
  their full spellings are.
- Under a deny `Read(build/**)`: `mv build old`. Old: asked in default, allowed in acceptEdits and auto. New: refused.
- Under an ask `Edit(.env)`: `echo x > .env`, `cp x .env`, `tee .env`, `sed -i ... .env`, `echo x &> .env`. Old:
  decided as with no rule: allowed in auto, asked in default and acceptEdits (`cp x .env` allowed in acceptEdits),
  allowed by `Bash(echo:*)` in default, acceptEdits and dontAsk, refused in plan. New: asked in default, acceptEdits,
  plan and auto, also under `Bash(echo:*)`; refused in dontAsk, in `-p` and in a workflow run nobody can answer;
  allowed in bypassPermissions. Consent does not lift it. What you can do: answer the ask, or remove the ask rule.
- Under any Edit ask path rule: a Bash write to a target Halo cannot place (`echo x > $LOG`, or a relative target
  after a `cd` Halo cannot follow). Old: asked in default and acceptEdits, refused in plan, allowed in auto. New:
  asked in default, acceptEdits, plan and auto, refused in dontAsk. What you can do: write the target path out.
- Under a deny `Bash(python:*)` from Bash: `cmd /c python ...`, `cmd /q/c python ...`, `cmd /c if exist x.py python
  x.py`, `cmd /c for %i in (1) do python x.py`, `powershell -Command "python ..."` and their other spellings. Old:
  allowed in auto. New: refused. Under an ask rule they are asked about in default, acceptEdits, plan and auto (plan
  refused them before) and refused in dontAsk.
- Under any Bash deny or ask rule, from Bash: `powershell -c "iex '...'"`, `Invoke-Expression`, `powershell
  -EncodedCommand ...`, `pwsh -File x.ps1`, also through `cmd /c`. Old: asked in default and acceptEdits, refused in
  plan and dontAsk, allowed in auto. New: asked in default, acceptEdits, plan and auto, refused in dontAsk. With no
  Bash rule nothing changes.
- Under a deny `Bash(python:*)`: `echo \>&python x.py` and `echo \<&python x.py`. Old: allowed in auto. New: refused
  in every mode.
- With a plain-path rule (`Read(.env)`, `Edit(src/**)`) in `~/.claude/settings.json`, in a `--settings` file or in a
  managed settings file: Old: it named a file in the folder of that settings file (`~/.claude` for the user settings).
  New: it names a file in the folder Halo runs in, in every project. An allow or ask rule written that way now holds
  in every project, and `~/.claude/.env` is no longer refused by `Read(.env)`. What you can do: write `/path` for a
  file in `~/.claude`, or move a project-only rule into that project's `.claude/settings.json`.
  Correction (2027-01-01, in 3.6.0.49): of "is no longer refused by `Read(.env)`": not in every folder. A plain `.env`
  in a deny or ask rule names a `.env` at any depth below the folder Halo runs in, so when you run Halo in
  `~/.claude`, in your home folder or in a folder above it, a deny `Read(.env)` in `~/.claude/settings.json` still
  refuses a read of `~/.claude/.env` in every mode; run in a project below your home folder, or in a folder outside
  it, the rule does not, and the read gets the mode's answer.
- A helper already running, after you add an ask rule with the card's `5` (or a hook adds a deny or ask rule for the
  session). Old: the helper went by the rules it started with. New: the helper and the helpers it starts follow the
  new rule.
- Under a deny `Bash(python:*)`: `bash -eo pipefail -c 'python x.py'`, and the same with `-euo pipefail`, `-eO
  extglob`, `--rcfile FILE` or `--init-file FILE` before the `-c`. Old: asked in default, allowed in auto and
  bypassPermissions. New: refused in every mode, as `bash -c 'python x.py'` is. With that deny rule, such a line whose
  text names nothing the rule names (`bash -eo pipefail -c 'ls'`) is now asked about in auto and in plan, as `bash -c
  'ls'` is (3.6.0.47 allowed it in auto and refused it in plan); with no Bash rule it is decided as before in every
  mode.

#### Rules, and how Halo reads a PowerShell line

- Under any Edit path deny rule, PowerShell writes to a path Halo cannot place (`Set-Content $f x`, `Remove-Item
  $tmp`, `'x' > $out`, `python -m unittest | Out-File $env:TEMP\o.txt`, `Set-Content (Join-Path $d .env) x`,
  `Remove-Item @p`). Old: as if there were no rule (allowed in `auto`). New: refused in every mode,
  `bypassPermissions` too. Under an Edit ask rule they are asked (refused in `dontAsk` and `plan`, allowed in
  `bypassPermissions`). What to do: write the path out (`Set-Content out\today.txt x`) so Halo can read it.
- Under any Edit path deny rule, a PowerShell writer line with a parameter given a `$` word, other than a switch's
  value or `$true` / `$false` written after a colon (`Remove-Item x.tmp -ErrorAction:$ea`, `-ErrorAction $ea`,
  `-OutVariable:$o`, and `-Confirm $false` written apart). Old: allowed in `auto`. New: refused in every mode under an
  Edit deny rule; under an Edit ask rule asked (refused in `dontAsk` and `plan`, allowed in `bypassPermissions`),
  because the `$` word is read as a target Halo cannot place. What to do: give a switch its value after a colon
  (`-Confirm:$false`) and write another value out (`-ErrorAction SilentlyContinue`).
- Under an Edit ask rule, a PowerShell write to its path (`Set-Content .env x`). Old: allowed in `auto`, and allowed
  in `default` by an allow rule `PowerShell(Set-Content:*)`. New: asked (refused in `dontAsk` and `plan`, allowed in
  `bypassPermissions`). What to do: answer the card, or remove the ask rule if you do not want to be asked.
- Under any Read or Edit path rule, a relative PowerShell path after a folder change Halo cannot follow, including a
  bare `Push-Location` or `Set-Location` with no path (`Push-Location; Get-Content a.txt`). Old: checked in the old
  folder, in a folder named `(Join-Path` inside it (after `Set-Location (Join-Path ...)`), or not checked. New:
  refused under a deny rule, asked under an ask rule. What to do: change to a folder written out (`Set-Location src`).
- Under an Edit rule, `Remove-Item -Recurse <folder>`, `Move-Item <folder> x`, `Rename-Item <folder> x` when a file
  inside the folder is named by the rule. Old: as if there were no rule. New: refused (deny rule) or asked (ask rule).
  For a folder of more than 20,000 names (such as `node_modules`), `Remove-Item -Recurse node_modules` is refused
  under `Edit(.env)` as a deny rule even when no `.env` is inside. What to do: remove it from a shell without that
  rule, or narrow the rule.
- Under a Read rule for a dot file, `Get-Content <dir>/*`. Old: as if there were no rule (allowed in `auto`; Python's
  listing skipped dot names). New: refused under a deny rule, asked under an ask rule, because PowerShell reads the
  dot file. Under a path rule, a wildcard that names no file now meets any rule its folder can reach.
- From PowerShell, `bash -c '<program> ...'`, `wsl <program> ...`, `wsl -d X -- <program>`, `wsl ~ <program>` under a
  rule that names `<program>`. Old: allowed in `auto`. New: refused (deny rule) or asked (ask rule).
- Under any PowerShell deny or ask rule, `& (<constant expression Halo does not work out>) ...` (`-join`, a method on
  a literal such as `.Replace()`). Old: allowed in `auto`, refused in `plan`. New: asked in `default`, `acceptEdits`,
  `plan` and `auto`, refused in `dontAsk`. What to do: call the command by its name.
- `<Cmdlet>(x)` / `<Cmdlet>{x}` / `&<Cmdlet>(x)`, a built name followed by a group or a variable (`& ("New" +
  "-Item")(x)`), one with a line break in its group or after an assignment, and a `#` after a value with a command on
  the next line (`$a=$b#'`), under a rule on that cmdlet. Old: allowed in `auto`. New: refused or asked, as `<Cmdlet>
  (x)` always was. Under an ask rule `PowerShell(New-Item:*)`, `New-Item('x')` is now asked in `plan` too, where
  3.6.0.47 refused it.
- Under any PowerShell deny or ask rule, a line nested more than three `cmd /c` / `powershell -Command` /
  `Start-Process` deep, whatever program it names (`cmd /c cmd /c cmd /c cmd /c dir` under `PowerShell(New-Item:*)`).
  Old: allowed in `auto`. New: refused under a deny rule, asked under an ask rule. What to do: nest fewer shells.
- A PowerShell line Halo cannot place that goes past the rough reading's caps, under any PowerShell name rule, Read
  rule or Edit rule. Old: read without the rest (often allowed in `auto`). New: refused under a deny rule, asked under
  an ask rule, whatever the line names.
- From Bash or PowerShell, under a rule that names `<program>`: `cmd /q/c <program> ...`, `cmd /c if exist x <program>
  ...`, `cmd /c if 1==2 (echo) else <program> ...`, `cmd /c for %i in (1) do <program> ...`. Old: allowed in `auto`.
  New: refused (deny rule) or asked (ask rule).

#### git and gh, and the git Halo runs by itself

- Read-only gh commands (`gh pr view/status/list`, `gh issue list`, `gh repo view`, `gh run list`, `gh auth status`
  and the others), in a repository whose own config names a program that `git status` runs there (`core.sshCommand`,
  `core.askPass` and a credential helper count only in a partial clone, as for `git status`) or whose hooks folder
  holds `post-index-change`. Old: allowed in every mode. New: asked in default and acceptEdits, refused in plan and
  dontAsk; auto and bypassPermissions allow. What to do: an allow rule such as `Bash(gh pr status:*)` allows it again
  outside plan.
- A gh command after a `cd` Halo cannot follow (`cd $X && gh pr view 1`), in EVERY folder: a plain repository, and a
  folder that is no repository too. Old: allowed in every mode. New: asked in default and acceptEdits, refused in plan
  and dontAsk, as `cd $X && git status` already was. What to do: write the folder out, or add an allow rule (not in
  plan).
- `g''it status`, `g''h pr status`, `g\h pr status` in a repository whose config names a program. Old: allowed in
  every mode. New: asked in default and acceptEdits, refused in plan and dontAsk, as the plain spelling is. What to
  do: spell the command plainly and add an allow rule such as `Bash(git status:*)` (not in plan); a rule does not
  match the quoted spelling.
- Every git and gh command that only reads, in a repository whose index records a nested repository with no
  `.gitmodules` entry whose own config names a program. Old: allowed. New: asked in default and acceptEdits, refused
  in plan and dontAsk. What to do: an allow rule of yours (not in plan).
- Every git and gh command that only reads, in a repository whose index Halo cannot read (an unknown index version, a
  cut index, a split index whose shared index is missing). Old: allowed. New: asked in default and acceptEdits,
  refused in plan and dontAsk. A split index whose shared index is there is read and decided as before. What to do: an
  allow rule such as `Bash(git status:*)` (not in plan).
- Every git and gh command that only reads (`git status` included), in a repository whose own config names a Git LFS
  extension (`lfs.extension.<name>.clean` or `.smudge`). Old: allowed in every mode. New: asked in default and
  acceptEdits, refused in plan and dontAsk. What to do: an allow rule of yours (not in plan).
- `git cat-file --filters` in a repository whose config names `core.sshCommand`, `core.askPass`, a credential helper
  or a Git LFS custom transfer agent (`lfs.customtransfer.<name>.path`). Old: allowed in every mode. New: asked in
  default and acceptEdits, refused in plan and dontAsk. `git cat-file -p`, `git status` and `git log` there are
  unchanged. What to do: an allow rule of yours (not in plan).
- `gh pr view --web`, `gh pr view 12 -w`, `gh issue list -w`, `gh repo view --web`, `gh search repos x --web` and
  every other gh form that only reads, with `--web` or the short flag `-w` (not `gh run list -w`, the workflow), in
  every folder. Old: allowed in every mode. New: asked in default and acceptEdits, refused in plan and dontAsk; auto
  and bypassPermissions allow. `--web=false` counts as `--web`. What to do: answer the question, leave `--web` out, or
  add an allow rule such as `Bash(gh pr view:*)` (not in plan).
- Orchestra in a folder you have not trusted: its worktrees no longer run the folder's own smudge filters (a local
  `git lfs install --local`) or hooks, and Git LFS from your own config is told to download nothing there. Its commits
  and merges are not signed when the folder's own config names a signing program, even when your own config asks for
  signing. A merge driver the folder names is replaced by git's text merge, with conflict labels `ours` / `base` /
  `theirs`. In a partial clone whose last commit has files not on this computer, its `git worktree add` now fails with
  git's reason (up to 3.6.0.47 its plain git fetched them). What to do: trust the folder to keep its own git config.
- A worktree or check-out Halo's own git makes in a folder you have not trusted (`-w`, a sub-agent's `isolation:
  worktree`, Try it, Orchestra), for a Git LFS file whose object is not in the local LFS store. Old: Git LFS from your
  own git config could download it at checkout. New: Halo's own git sets `GIT_LFS_SKIP_SMUDGE=1`, which tells Git LFS
  to download nothing, so such a file stays an LFS pointer (git-lfs was not run for this). When the folder's own
  config names a Git LFS extension, Git LFS does not run there at all. What to do: trust the folder.
- `halo audit privacy --history` in a partial clone: up to 3.6.0.47 its plain git downloaded the missing blobs. Now it
  scans only the blobs on this computer and does not name the rest. What to do: audit a full clone.
- On git older than 2.31, in a folder you have not trusted whose filter, merge driver or allowed transport has `=` or
  a line break in its name: Halo's own git status, diff, worktree and Orchestra calls there are not run and report a
  failed git.

#### MCP servers, keys and settings

- Display only, no permission decision changed. Old: an arg or url path segment that looked like a key printed. New:
  since 3.6.0.48 one that looks random reads `<redacted>` in `halo mcp list`, `get`, `fix`, `/mcp` and the add echo,
  and a url path segment that looks random also in MCP error texts. That covers 20 or more of `[A-Za-z0-9_.+=~-]` with
  a lower case letter, an upper case letter and a digit, a UUID, a 32+ hex run, or a mixed 40+ base64 run, so a UUID,
  a commit id or `--name=Project_Alpha-Release-2` reads `<redacted>`. What you can do: read the entry in its config
  file (`halo mcp get` names the scope).
- Old: `--auth --port 8080` printed as written. New: it reads `--auth <redacted> 8080`, because the arg after a
  secret-named switch is hidden even when the switch takes no value. What you can do: read the file, or write the
  switch last.
- Old: a plugin server's `${CLAUDE_PLUGIN_ROOT}/server.js` (and any `${VAR}`) printed as the expanded path in `halo
  mcp list`, `get` and `/mcp`. New: it prints as written. What you can do: `halo mcp test <name>` shows whether the
  expanded command runs.
- Old: "connection refused on ::1:8080". New: "connection refused on [::1]:8080".
- Old: `halo mcp login`'s error for a token answer without an access_token listed every key name. New: it names only
  the key names on a list Halo keeps (those OAuth and OpenID Connect answers use, and a few more) and adds a count
  (`keys: token_type, 2 other keys`).
- Old: OAuth discovery asked the url's whole netloc, userinfo included. New: it asks
  scheme://host:port/.well-known/oauth-authorization-server, without the userinfo. A server that expects the userinfo
  there was not tried.
- Old: in a trusted folder, a repo's own committed `.claude/settings.json` with `enableAllProjectMcpServers: true` or
  `enabledMcpjsonServers: [...]` started its `.mcp.json` servers. New: they wait for approval in `halo`, `halo mcp
  list`, `get`, `test`, `/mcp` and the TUI (a `-p` run in a trusted folder still approves them). What you can do:
  approve once in `/mcp`, or put the key in your own settings or in the folder's `.claude/settings.local.json`.
- Old: `enableAllProjectMcpServers` set to `"false"`, `"0"`, `1` or another value Python reads as true, other than
  `true`, approved all of a project's servers. New: only the JSON value `true` does. What you can do: write `true`.
- Output, not decisions: where a tool that Halo's tool registry runs shows a secret value of one of Halo's listed
  files, it now reads `[hidden]` with one line saying so. This covers a tool other than Read, Grep, Bash, BashOutput
  or PowerShell (an MCP tool, WebFetch), and the newly listed files (pair records, TLS keys, pair keys, the proxy
  token, engine and pool key files) in every such tool (not in a session's Agent tool result, plan mode's answers or,
  in an interactive session, the Builder's and AskUserQuestion's: Known limits). Before, the value was shown. To see
  it: `halo config set tools.show_halo_secrets true` (never in a hand-out's worker).
  Correction (2027-01-01, in 3.6.0.49): the list of key files above leaves out the `launch-*.json` files in Halo's
  folder, which 3.6.0.48 also lists (each holds `halo proxy`'s token and, with Databricks set up, its token): their
  values are hidden the same way.
- A hand-out worker's Read of the newly listed files (pair records, TLS keys, pair keys, proxy token, engine and pool
  key files), and its Grep of a folder that holds one, is now refused and recorded (`worker_refusal` uses the same
  list). Before, it was allowed. To read one: do it outside a hand-out.
  Correction (2027-01-01, in 3.6.0.49): the list of key files above leaves out the `launch-*.json` files in Halo's
  folder, which 3.6.0.48 also lists: a hand-out worker's Read of one, and its Grep of a folder that holds one, is
  refused the same way.
- A pack route whose answer has a line break in its content type or a header now gets 500 `a header of this answer
  holds a line break`. Before, the header was sent. The pack's author removes the line break.

#### Links, the Browser, packs, plugins and unpacking

- Glob, every mode: `**/*` over a project with a link or junction that leads out of the working folders no longer
  lists the names under it. Old: listed. New: left out. A Glob whose `path` or pattern names the link itself is asked
  about as a read outside (`default`), and once you allow it, it lists that folder.
  Correction (2027-01-01, in 3.6.0.49): of "no longer lists the names under it": not of every link: up to 3.6.0.47
  `**/*` did not go into a folder link, so it listed no names under one; it listed the names under a junction that
  leads out, and the name of a file link that leads out. A pattern with a level under the link, such as `*/*`, listed
  the names through a folder link or a junction. Since 3.6.0.48 Glob leaves all of these out.
- Browser, every mode: the answer of a read, a screenshot or of open/click/type/key/scroll/back/js is now a refusal
  when the live page or a frame is a `file:` file whose Read is denied, or would be asked about (`default`, `plan` and
  `acceptEdits`: a file outside the working folders; `dontAsk`: refused). The action itself has already run. Old:
  answered. New: refused, with `open that address to be asked` when it would ask. To see the file, open its address so
  that it is decided as a Read.
- Browser on Windows, an approved open that the browser shows in another spelling (a bare path `C:\x` shown as
  `file:///C:/x` outside the working folders, or `file://localhost/c$/x` shown as `file:///c$/x`): old: answered after
  the approval. New: refused with `open that address to be asked` when that spelling's Read would ask. Open the
  `file:` address the refusal names. Worked out from the code only.
- Browser on Windows, `file://localhost/c$/x` and `file:///c$/x`: old: a Read of `\c$\x` on the current drive. New: a
  read Halo cannot place. Any Read deny rule refuses it, a Read ask rule asks about it, and with neither it is decided
  as a Read outside the working folders.
  Correction (2027-01-01, in 3.6.0.49): not any Read rule in 3.6.0.48: only a Read deny or ask rule that names a path
  was held against it, not a bare `Read` rule, so with only a bare one it was decided as with neither. The old answer
  under a bare `Read` deny rule, a refusal in every mode (3.6.0.46 and 3.6.0.47), was not 3.6.0.48's; 3.6.0.49 refuses
  it again (its Fixed).
- Ask wording: an interactive question about a read outside the working folders through a link now ends with `; <path>
  leads to <real place>`. The decision is the same.
- `halo pack enable <id> --grant-all` for a pack Halo does not ship that requests `mcp:<server>`: old: granted with no
  question; new: the one question lists the server, and with no terminal and no `--yes` it is refused with exit 1.
  Studio's Enable or Grant of such a grant shows the confirm dialog. What to do: answer yes, pass `--yes`, or name the
  grant (`--grant mcp:<server>`).
- A plugin's or a pack's stdio MCP server with `${PROVIDER_KEY}` (such as `${OPENROUTER_API_KEY}`) in its command or
  args: old: the key was put in; new: the text stays `${...}` as written. What to do: give the key through the entry's
  own `env` block (`"env": {"K": "${OPENROUTER_API_KEY}"}`).
- A PowerShell hook whose plugin folder path holds a character outside letters, digits, spaces, backslashes and `_ . /
  : @ % + = , ~ -` (for example `C:/Program Files (x86)/...`) and that puts `${CLAUDE_PLUGIN_ROOT}` inside `'...'` or
  at the very start of a statement: old: the path was written into the command as it is; new: the hook fails (inside
  `'...'` the text is not expanded, so it finds no file; at the very start of a statement PowerShell reads it as a
  value, not as a command; worked out from PowerShell's grammar, not run). What to do: write `&
  "${CLAUDE_PLUGIN_ROOT}/..."`.
- In a folder that is not trusted, `halo doctor`'s effort line, the config conflicts list, the where views and the
  gateway check before `claude auth status`: old: they used the folder's own settings in full; new: they use them
  filtered (no env, allow rules or hooks from the folder), as a session does. What to do: trust the folder if its
  settings should count.
- A llama.cpp `.zip` whose folder's place under `~/.halo/runtimes/<tag>/` is already a link or junction: old: written
  through it; new: the unpack fails with a line naming it (files moved before it stay). What to do: remove the link
  and fetch again, or `halo local runtime remove <tag>`.

#### Studio, local model servers and hand-outs

- A program other than Halo (curl, a chat page, an editor's plug-in) talking to a llama-server that Halo started on
  127.0.0.1, or to a FreeToken started without `--lan`: before, it was answered with no key (the pool's llama-server
  and a FreeToken started with `--lan` already asked for one). Now it must send `Authorization: Bearer <key>`: for
  llama-server, the one line of `~/.halo/local/servers/llama-<port>.key`; for FreeToken,
  `HALO_SECRET_FREETOKEN_API_KEY` from Halo's env file. Without the key, expect a 401 from a build that honours the
  option. Not checked with a real binary.
- A llama-server build that does not know `--api-key-file`: from `halo local serve <path>`, Studio's Serve and the
  terminal's `/local` view (`s`) it is started a second time with `--api-key`, and the answer says the key is then on
  its command line, where the process list shows it to local users. Use a newer llama-server build to keep the key off
  the command line.
- In a hand-out's worker, a marked host with a key while `HTTP_PROXY`/`HTTPS_PROXY` is set: before, the worker sent
  its calls through that proxy unless `NO_PROXY` or Halo's local list left the host out; now it connects direct. A
  host that can only be reached through a proxy no longer serves hand-outs.
- A marked host with a key whose name resolves to a Teredo address (`2001::/32`): before, it counted as local; now it
  is left out ('its address is not local').
- Studio's first paint now waits for one keyed request (`GET /api/boot`, up to 4 seconds). If the request fails, the
  page paints without the live session and the pack sections.
- A Studio whose own start time cannot be read at the moment of `halo studio` is no longer reused: the file is cleared
  and a new Studio starts, and the first one, if it still runs, is no longer found by `halo studio --stop`. When the
  recorded pid's start time cannot be read, `halo studio --stop` clears the file, ends nothing and answers 'Studio
  (pid N) is still running after the stop'; nothing was sent to that port.

#### Installing

- The Windows install line on the README and docs/INSTALL.md. Old: the part after `;` ran the saved file whatever the
  download did, and an option went at the line's end. New: that part stands in `if ($?) { ... }` and an option goes
  before the closing brace (`... -File $env:TEMP\install-halo.ps1 -Yes }`). What to do: copy the line again from the
  page; a line you kept from a page of 3.6.0.45 to 3.6.0.47 still installs, and still runs a saved file after a failed
  download (delete `%TEMP%\install-halo.ps1` first).

### Docs

- **The pages are corrected or added to in 147 places on 37 pages**, each with its entry in
  [docs/CORRECTIONS.md](docs/CORRECTIONS.md)'s 3.6.0.48 section. Most say what this version changes, or add or reword
  a limit: 58 of the entries are for the limits page. SECURITY.md has a new section, "3.6.0.48: the open security
  items", with a line for each thing this version closes and the test modules that hold it. Most entries were written
  by one reader of the code and checked by a second, told to find what the first got wrong; after the review's fixes a
  second pair read seven of the eight areas again, which changed 33 of the entries, took one out and added 22. The 17
  entries for the Windows install line, the installer's runs, the plan-session limit and the sentences that said more
  or less than the code or the record had one writer and no second reader then. Before the tag, 35 readers read these
  notes and every entry once more against the code and the records: that changed 68 of the entries and added eight,
  changed or added 52 lines of these notes and 16 lines of SECURITY.md's new section, and put 23 more dated lines
  under released notes. It also found nine faults in the code or its own texts, fixed before the tag (the largest: no
  rule was held against the text of a shell started with its options written together). Eight more readers then read
  every correction of that reading once more: 16 of their 17 findings led to a change of the texts, and what was
  changed then was not read again before the tag.
  Correction (2027-01-01, in 3.6.0.49): the counts "68 of the entries", "eight", "52 lines" and "16 lines" are not
  what that reading changed. Counted from the commit that holds its changes, it changed 71 entries of the corrections
  list (68 for the pages, and three for released notes with the dated lines they quote) and added eight for the pages
  and 23 for released notes; in these notes it changed or added 58 bullets (three of them under Docs) and five
  paragraphs of the lead, and in SECURITY.md's new section its lead and 17 bullets.
- Some entries correct a sentence that said more, or less, than the code or the record. The limits page said of one
  real run what the records of three hold: in each, two values of the Studio info file came back hidden. It said that
  where the cut of an MCP error text stops is tested on stand-ins, where a part of that had been tried by hand only.
  The packs page said that Studio's Grant toggle gives a grant at once, where, for a pack Halo does not ship, a grant
  that runs its code is first shown in a dialog. The lead of the limits page's Security part said that its last two
  lines are 3.6.0.47's; thirteen lines of this version now follow them. Five places of the limits page that count the
  installer's real runs now count the ones made on 3.6.0.47's tag (2026-12-30), and the page's opening paragraph names
  that tag's checks.
  Correction (2027-01-01, in 3.6.0.49): of "a part of that had been tried by hand only": no record holds more than a
  try: that an address ends at `<` or `>`, and that a `.`, `,`, `;`, `:`, `!` or `?` at its end stays in the text, had
  been read in the code and tried on made-up texts, and no test held it.
- Twenty-eight places of released notes have a dated correction line under them. Five were found by a reading of
  3.6.0.47's pages on its tag, in the notes of 3.6.0.47, 3.6.0.32, 3.6.0.0 and 3.0.2.0 and in a line that 3.6.0.47
  added under 2.0.4's note. Each said more, or less, than the code or the record did: that every value of Halo's own
  secret files is hidden, that an MCP server's address with a token no longer appears, that two hidden values were
  seen in one run where three runs hold them, and that 3.6.0.47 masks credentials in Halo's MCP error texts, where two
  kept error texts, and those of an MCP tool's call, of resources, of MCP prompts, of an `@`-mention of a resource and
  of `halo mcp login`, did not pass through the mask. The other 23 were found by the reading of this version's notes
  before its tag: each stands under an older note that said more, or less, than the code of its own release did (notes
  of 3.6.0.46, 3.6.0.36, 3.6.0.32, 3.6.0.26, 3.6.0.0, 3.0.2.0 and 2.0.10).

### Known limits

- **What this version leaves open is on [docs/KNOWN-LIMITS.md](docs/KNOWN-LIMITS.md), under Security: 61 limits,
  thirteen of them new.** One limit of 3.6.0.47's page is taken away, because this version closes it; two more are
  joined into one reworded line, one is split in two, and many are reworded. Left open as before, because no bounded
  change closes them: what WebFetch and the Browser tool reach, Halo run as root, a model server on the network that
  sends its key in the clear, no checksum or signature for an install from git, a project's MCP server that is
  approved by name, what `halo pack test` runs, a typed command's pre-run lines, and TaskStop where nobody can be
  asked. The lines below name, by area and in a few words, what this version's fixes leave open and what was not run;
  the page has the whole text and, where there is one, what to do about it.

#### Reads outside the working folders

- A program that opens files by itself (`python -c`, `node -e`, a script, a build tool) is not read for paths, nor are
  the files git opens on its own, such as your global git config, nor a `git diff` word that holds a `$` without
  `--no-index`.
- A command one of your own Bash allow rules names reads anywhere (`Bash(cat:*)` allows `cat /etc/x`).
- Halo places the path a command names (following its links), not what a reader that walks folders finds below it: a
  link below such a folder that leads out, and a hard link, count as inside; so `grep -R`, `find -L`, `ls -RL` and `du
  -L` started in the working folders read outside through such a link without a question (a Read deny rule on the
  outside folder still refuses them); `rg -L` and `tree -l`, which are not on the read-only list, get the mode's
  answer for any other command, and where that allows them (auto, bypassPermissions, an allow rule of yours outside
  plan) they read outside the same way. A glob with more than 200 matches is rated by its first 200 and its literal
  folder.
  Correction (2027-01-01, in 3.6.0.49): of "a Read deny rule on the outside folder still refuses them": not all of
  them. It refuses `grep -R` where the link is one to a file or a Windows junction, or where the command names the
  link; it does not refuse a `grep -R` that walks into a symbolic link to a folder, nor `find -L`, `ls -RL` or `du
  -L`: a Read rule that names a path is held against the files of the commands Halo reads as file readers, its walk of
  a folder passes over a symbolic link to a folder, and a listing of the outside folder through such a link is allowed
  in every mode under that rule.
- After a listing of the working folders, `xargs` is taken to read what the listing printed; a file or folder name
  with white space is split by `xargs`, so such a line can read a path the listing did not print.
- A `cd` in a sourced script, an alias, `eval` or a function the line defines and calls is known to Halo only from the
  next Bash call on; Halo takes a `cd` that no `if`, `||` or `!` tests to succeed (`cd X && make || cat y` reads `y`
  in X).
- A line typed with `!` in the terminal is decided in the session's folder, not in the folder an earlier `!cd` moved
  its shell to.
- On Windows a Bash path written in Git Bash's own folders (`cat /tmp/proj/app.py`, `cd /tmp/proj && cat app.py`) is
  asked as a read outside even when that folder is a working folder; name the file by its Windows path or by a
  relative name from the working folder.
- A command of an agent that holds a workflow run's command consent can read any file on the machine that your account
  can read.
- The read-only list does not join a line continued with a backslash, so `cd src && \` with `cat a.py` on the next
  line is asked about in default, as in 3.6.0.47.
- In a session at `plan`, Studio's Run it form offers no consent tick, so consent for plan's one ask is given with
  `halo workflows run --allow-commands` or a session's `--workflow-allow-commands`, not in the form; a run without
  consent prints no line about consent there, and each such read of its agents is refused.

#### Rules, and how Halo reads a Bash line

- A Read rule is not checked against a program that opens files with its own code (`python -c`, `node -e`, a script, a
  build tool), against other file options (`curl -b`, `--cert`, `--key`, `wget --load-cookies`, `--certificate`,
  `--private-key`, `--ca-certificate`), or against `curl --data-raw`, `gzip -c`, `cksum`, `b2sum` and `sha224sum`.
- A Bash folder walk for a Read rule (`scp -r`, `zip -r`, `rsync -a`, `mv`, `grep -r`, `cp -r`, `tar`) skips every
  `.git` and `node_modules` folder below the folder, so a file a Read rule names in one of them is not checked: under
  a deny `Read(.env)`, `scp -r big host:/x` with a `.env` only in `big/node_modules` is allowed in `auto`. Past 100000
  files the first Read rule that may name a file below the folder decides.
- A bash glob option set outside the line (a sourced file, `BASH_ENV`, a startup file) is not read.
- On Windows Halo does not know a mount added to Git's `/etc/fstab`, or a `/tmp` other than the folder `TEMP` names in
  Halo's own environment (a Git Bash started while another Git Bash program runs was seen to keep that program's
  `/tmp`; an MSYS2 bash). It also does not know a session folder in the temp folder written with its short (8.3) name.
- Halo does not check a removal by a program the command starts (`find -delete`, `git clean`, `git rm -r`, `python
  -c`), or the files `cp -r` or `mv` puts below its destination. A link written without a slash at the end is not
  walked (only the link goes); a link below a walked folder is checked only when both its name and its target meet the
  rule. Past 100000 entries a folder is checked against every Edit rule that may name a file below it.
- An in-place editor other than `sed -i` (`perl -i`, `awk -i inplace`), and a write made by a program the command
  starts, are not checked against Edit rules. They get the mode's answer.
- From Bash, a program rule does not see a program that `cmd /c start` starts, a `powershell` that reads its text from
  stdin (`powershell -Command -`), cmd's switches glued to the text (`cmd /q/cpython`), or a program four texts deep
  (`cmd /c cmd /c cmd /c cmd /c python x`); these get the mode's answer. A cmd `if` whose condition is outside cmd's
  grammar is read only from each of its next 8 words on. Read and Edit rules meet only a redirect written in a cmd or
  PowerShell text, not the files its commands name: under a deny `Read(.env)`, `cmd /c type .env` is allowed in auto.
- The new reading of plain paths in user settings is tested with a scratch home only. A managed settings file and a
  `--settings` file are read the same way (code reading); no real `~/.claude` or `CLAUDE_CONFIG_DIR`, and no `//...`
  or `~/...` user rule, was run.
- An allow rule added during a session does not reach a running helper. A helper or worker in another process does not
  learn a new rule while it runs.

#### Rules, and how Halo reads a PowerShell line

- In PowerShell, a folder taken away is held with its files only where Halo reads the folder in the command. `Get-Item
  build | Remove-Item -Recurse` and a program the command starts (`python -c "...shutil.rmtree('build')"`) are decided
  as with no rule. `Copy-Item -Recurse src build` is held by the name `build/src` only. A folder of more than 20,000
  names meets every Edit rule that may name something below it.
- From PowerShell, Read rules and an Edit rule on a writer's operand are not held against another shell's text (`bash
  -c 'cat .env'`, `wsl cp notes.txt .env`) or against a text nested deeper than three shells (`cmd /c` x4 `type
  .env`); a redirect in such a text is refused under an Edit deny rule, as in 3.6.0.47. Deny and ask rules on a name
  are held against another shell's text, and past three shells a line meets the first PowerShell deny or ask rule,
  whatever program it names.
  Correction (2027-01-01, in 3.6.0.49): not for every shell. A line meets the first PowerShell deny or ask rule when a
  fourth `cmd /c`, `powershell -Command` or `Start-Process` text is nested inside three others; a fourth text that is
  another shell's, such as `bash -c`, is not held so (under `PowerShell(New-Item:*)`, `cmd /c cmd /c cmd /c bash -c
  dir` gets the mode's answer).
- A write made by a program a shell command starts (`python -c "open('.env','w')"`) is not seen by Edit rules: it gets
  the mode's answer (allowed in `auto`) and runs under consent.
- A name that only exists at run time (`& $n x`, `& (Get-Command New-I*) x`, `& "$p-Item" x`, an alias made earlier)
  is not read, and neither is a variable or script that holds another shell's text (`bash -c $s`, `bash ./run.sh`,
  `wsl $cmd`).
- Constant calls built by `-join` or by a method (`.Replace`) are asked about, not matched to the rule.
- A PowerShell writer line with a parameter given a `$` word (`-ErrorAction:$ea`, `-ErrorAction $ea`,
  `-OutVariable:$o`) is read as a write to a target Halo cannot place: refused under any Edit deny rule, asked under
  an Edit ask rule. A switch's value and `$true` / `$false` written after a colon (`-Confirm:$false`, `-Force:$true`)
  are no target; written apart (`-Confirm $false`) the `$false` is one.
- In a PowerShell line Halo cannot place (an unclosed quote elsewhere in it), a call whose built name a line break
  cuts is asked about under a deny rule, not refused. A command on the line after a `#` that follows a statement
  starting with `++` or `,` (`++$a#'`) gets the mode's answer.
  Correction (2027-01-01, in 3.6.0.49): not only after those two, and only with quotes. Halo reads a `#` right after a
  value that ends in neither a quote nor a closing bracket as a comment only where the statement as Halo reads it (the
  text since the last `;`, `|`, `&`, `{`, `(` or line break), after its assignments, starts with `$`, `[`, a digit, a
  quote, `(`, `@`, `-` or `!`, and PowerShell reads one after other starts too (`++$a#'`, `,$a#'`, `$x = .5#'`,
  `return $a#'`). There the command gets the mode's answer when the quote after that `#` is closed by one that stands
  after the command and none is left open after it (`++$a#'`, a line break, then `New-Item x ; #'`); otherwise a deny
  rule on the command refuses the line.
- A `/c` glued to the text behind other cmd switches (`cmd /q/cpython x.py`) and a `powershell` that reads its
  commands from stdin (`powershell -Command -`) are not read, from Bash or PowerShell; an `if` condition outside cmd's
  grammar, and from Bash a quoted condition with spaces, is read only when the command starts within its next 8 words.
  From Bash a rule on a program's name does not fire on `cmd /c start <program>` or four texts deep.
- PowerShell cmdlets outside Halo's list of writers (`Set-ItemProperty`, `Expand-Archive -DestinationPath`,
  `Compress-Archive`, `Invoke-WebRequest -OutFile`, the `sc` alias) are not held against Edit rules, as in 3.6.0.47.
  PowerShell 7 and Linux pwsh were not run.

#### git and gh, and the git Halo runs by itself

- Gh's own config, its aliases and extensions are not read. Whether gh's git starts the program the repository's
  config names was not checked: Halo counts it as if it did.
- A repository whose index Halo cannot read (an unknown index version, a cut index, a split index whose shared index
  is missing or is split itself) counts as one whose config names a program.
- In a folder you have not trusted whose own config names a Git LFS extension, Halo's own git runs no Git LFS for its
  calls there: LFS files are then treated as filtered (an outcome counts their lines as on disk; `/rewind` keeps no
  content from before a Bash command for them). A trusted folder keeps its extension, and an extension that only your
  global config names still runs.
- `gh ... --web=false` is read as `--web` (asked in default). The gh short flags that take a value come from gh's
  documented flags; gh was not run.
- A transport a config allows by a name other than the seven git itself names (`file`, `git`, `ssh`, `http`, `https`,
  `ext`, `fd`) is denied by that name only in a folder you have not trusted, and only for Halo's git that handles the
  folder's filters. Before git 2.44, which reads no `GIT_NO_LAZY_FETCH`, for `halo audit` and for every call in a
  trusted folder a partial clone's missing file can still be fetched when a `git-remote-<name>` program is installed.
  Correction (2027-01-01, in 3.6.0.49): not for those only. Halo's other calls in a folder you have not trusted (those
  that handle no filters, `git rev-parse` among them) do not deny such a name either, and before git 2.26 Halo reads
  these names only from the repository's own config and its submodules' (and the files they include), so a transport
  that only your global or system config allows by another name is not denied for its git that handles the folder's
  filters either.
- Before git 2.31, in a folder you have not trusted, a filter, merge driver or allowed-transport name holding `=` or a
  line break makes Halo's own git there report a failure. No git older than 2.43 was run.
  Correction (2027-01-01, in 3.6.0.49): no record kept of the runs shows git 2.43: the record of the whole Linux run
  of the release branch names no git version. The records show git 2.45.1 on one Windows PC and git 2.56.1 on GitHub's
  Linux, macOS and Windows machines in GitHub's checks of the release branch before the tag.
- Orchestra in a trusted folder keeps the folder's filters, hooks, signing and merge drivers. Programs an agent starts
  inside a worktree are not covered.
- `halo audit` in a partial clone does not name the blobs it left out.
- For `GIT_LFS_SKIP_SMUDGE=1` only the variable is tested (git-lfs not run). The Git LFS extension tests that need
  real git-lfs skip where git-lfs is not installed; before 3.6.0.48's tag they were run with it on one Windows PC.
  Correction (2027-01-01, in 3.6.0.49): not on that PC only. In GitHub's checks of the release branch before the tag
  the two tests passed on GitHub's Linux, macOS and Windows machines, so the line below, "Not run on macOS", does not
  hold for them.
- Not run on macOS.

#### MCP servers, keys and settings

- `halo mcp list`, `get`, `fix` and `/mcp` still print a secret typed straight into a stdio entry when no mask catches
  it. That means a value that does not look random, after `-t` or another flag with no secret word, or with no flag.
  For example: one under 20 characters, one without a lower case letter, an upper case letter and a digit, or one
  under 40 characters with a `/` or `:` (`-t svcValue1`, `-p hunter2`). It also means a key inside a path that is not
  a url when the path does not look random (`/opt/<key>/run`, the command's path too), and a secret-named variable's
  value under 8 characters inside a longer arg. Put the token in the entry's `env` or a `${VAR}`.
- In the fix line of `/mcp` and of `halo mcp fix`, in `halo mcp add`'s confirmation line and in `halo media`'s status,
  a value set only in a settings file's `env` block does not count as a secret-named variable's value.
- A remote server's url is shown with `${VAR}` filled in. A secret-named variable's value under 8 characters in its
  path prints, and so does one spelled otherwise there (percent-encoded, say).
- MCP error texts: a secret Halo never held, in an unknown shape, is shown as it stands, and so is a key in a path
  segment that does not look random. A headersHelper header and a stored OAuth token are masked by shape only. When a
  quote or bracket opens an address, the text after its last matching closer is kept, masked by shape only. A value
  split by white space keeps its second part. An address written another way (`https:\/\/` in JSON, percent-encoded,
  `//user:pw@host`) is not cut. A scheme is read as at most 32 characters: in a longer run glued to `https://` the
  head of the run stays as text (the address is still cut).
  Correction (2027-01-01, in 3.6.0.49): of "the text after its last matching closer is kept, masked by shape only":
  not by shape only. That text is not cut as part of the address, but it is masked as the rest of the error text is,
  with the values Halo knows where the text is made with the server's config at hand, and an address in it is cut too.
- In an MCP server's error text every value of 8 characters or more that Halo put into that server's headers or url
  query reads `***`, secret or not (`MCP-Protocol-Version: 2025-06-18` gives `unsupported protocol version ***`).
- The log file `~/.halo/mcp/<server>.log` still holds a stdio server's own stderr as written. A `.log.1` copy of a log
  written before 3.6.0.48 keeps its old mode until a later rotation replaces it.
- `L` in `/mcp` and the deep dive mask the values of the server's config as its file writes them, so a value filled in
  from a `${VAR}` is masked there by shape only. A header a headersHelper makes and a stored OAuth token are masked by
  shape only everywhere.
- The display rule "looks random" hides some ordinary values: a UUID, a commit id, a name of 20 characters or more
  with both letter cases and a digit, and the arg after a value-less secret switch.
- A repo that commits a `.claude/settings.local.json` (git normally ignores it) still approves its own `.mcp.json`
  servers with `enableAllProjectMcpServers` or `enabledMcpjsonServers` once you trust the folder: Halo reads that file
  as your own. Look at it before you trust a folder you cloned.
- A secret value printed in another form (encoded, or cut in pieces) is shown.
- A session's Agent tool result (the helper's answer) is not searched by the mask: the session's loop runs that tool
  itself, not through the registry. The same goes for plan mode's answers, and for the Builder's and AskUserQuestion's
  in an interactive session. Hook output, a file named with `@` in a prompt or given with `--file` (Halo reads it
  itself), and blocks that are not text (image, resource) are not searched either.
- Files not on the list are shown as they stand: the signal pack's data folder, `~/.claude.json`'s MCP keys, a
  settings file's `env` block.
- In a listed file that cannot be read as JSON, a value under a name that is not key-like is not found by itself, even
  when the name above it is key-like. Neither is a quoted value over 4,096 characters or one with a line break in it.
- On Windows, a kept start's `spec.json` (provider keys included) stands in `%TEMP%\halo-kept-*` for the seconds the
  start takes, with the permissions Python's mkdtemp gives the folder. Tried by hand: owner, SYSTEM and administrators
  only on Python 3.10.20, 3.12.13 and 3.13.13; inherited from the temp folder on 3.11.7. A folder left by a hard end
  stays until a kept start begins when it is more than ten minutes old.
- `halo session export --md FILE` and the TUI's `/export` still write with your umask's mode (0644 with umask 022) on
  Linux and macOS. `halo export -o` keeps the mode of a file that already exists. On Windows both have their folder's
  permissions.
- An `ollama.hosts` variable named by 3.6.0.47 or earlier keeps its name, a password in it included. Halo renames
  none. Two unnamed entries at one address share one variable, and the key moved last is the one it holds.
- The close trace writes a refused start given as one command string whole, on a line cut at 200 characters.

#### Links, the Browser, packs, plugins and unpacking

- Grep with `rg` on PATH leaves links to ripgrep, which Halo starts with `--no-follow`. This is unchanged.
- The Browser checks the live page before it takes the text or picture, and the text's own address again. Still open:
  a page or frame that moves after the check (the screenshot, the `Picture:` that ends a change action's answer, and
  the list of controls are taken after it); content a page pulls in by script without a frame; an image whose source
  is a `file:` address (it is not a frame); and what the `js` action's script returns.
- An approved Browser open that the browser then shows in another spelling of the address can be refused after the
  approval, when that spelling's Read is denied or would ask (`open that address to be asked`).
- The `leads to` note is worked out after the path's `.` and `..` are taken away by their words, so on Linux and macOS
  a path that climbs back out of a link (`jdir/..`) gets no note, though the question is decided on the folder outside
  that the system reads. A refusal in print mode and a question from an ask rule carry no note.
- Whether a browser opens `file://localhost/c$/x` as the share or as a folder `c$` was not checked. Both readings now
  meet the Read rules.
  Correction (2027-01-01, in 3.6.0.49): not every Read rule in 3.6.0.48: both readings met a Read deny or ask rule
  that names a path, whatever path it names; a rule for the whole Read tool (a bare `Read`, or a tool-name pattern
  such as `Re*`) was not held against the address until 3.6.0.49.
- PowerShell hook under a path PowerShell reads: a `${CLAUDE_PLUGIN_ROOT}` inside `'...'` or at the very start of a
  statement fails (inside `'...'` it finds no file; at the very start of a statement PowerShell reads it as a value,
  not as a command; neither form was run); the `& ...` and `& "..."` forms were run in Windows PowerShell 5.1 only,
  not PowerShell 7.
  Correction (2027-01-01, in 3.6.0.49): not so: they were run only by a test with a stand-in hook
  (`tests/test_security_round8b2.py`), in the first of `pwsh` and `powershell` it finds, and before the tag it passed
  on GitHub's Linux, macOS and Windows machines; on Linux and macOS the PowerShell it finds is not Windows PowerShell
  5.1, which runs on Windows only.
- A plugin's or a pack's stdio MCP server still gets a provider key its own `env` block names, and runs as you, able
  to read Halo's key file.
- Halo's package is built with setuptools pinned by version (84.1.0), not by hash; `requirements.lock` is used as a
  constraints file only, so its hashes are not compared. The offline work-box download (`tools/vendor_wheels.py`)
  takes that setuptools version and the newest `wheel`, which is not pinned.
- When uv is missing the installers still run uv's install script as fetched; that limit is unchanged.
- On a Python without tarfile's `filter=`, members written before a failing one stay (`halo local runtime remove
  <tag>`), as before. On a Windows volume that does not support resolving a final path (Windows error 1 or 50), a
  member's place is read as 3.6.0.47 read it, without the strict check, so a loop of links there is not refused as one
  (tried only with an injected error).
- Zip unpack: `runtimes/<tag>` itself, or `runtimes`, being a link is not checked; files moved before a failing folder
  stay.
- `resolve_settings` keeps its default `trusted=True` (a caller outside `halo_harness/` is not held by the AST test),
  and `mcp.manager.resolve_server_configs` still defaults to `trusted=True`; bugreport.py, doctor.py's MCP servers
  line and `halo mcp login` (mcp_cli.py) call it without `trusted=`.
- Temp-name writes of `~/.claude.json`: another program of the same account can still take the name between the unlink
  and the open; the open then fails.

#### Studio, local model servers and hand-outs

- `~/.halo/studio.json`: a process that got the same pid and the same start time passes as the Studio. A Studio whose
  own start time cannot be read at that moment (on a Mac `ps` can be slow while a large model loads) is not reused:
  the file is cleared, a second Studio starts, and `halo studio --stop` no longer finds the first; it closes with the
  launch that started it, or you end its process. When the recorded pid's start time cannot be read at that moment,
  `--stop` clears studio.json, ends nothing and says "Studio (pid N) is still running after the stop"; for another
  program that got the pid (on Windows a service's or another account's process), that line is wrong. A file with no
  start time (from before 3.2.2.0, or written when none could be read) is never used on macOS. The unreadable case was
  tested on Windows only, with a running process whose start time this account cannot read (skipped where none is
  found): no URL with the old key is given and `--stop` sends the key to nobody. The `--stop` answer itself is read in
  the code. Not run on macOS.
- Studio's page is still served without its key to any program on this computer. It says whether a provider is set up
  and names the saved theme, and a navigation also gets the owner proof's salt.
- A path click: a network share mounted on an ordinary folder (`/mnt/<share>`, `/Volumes/<share>`) is still looked at
  like any folder. So is the rest of a path past a folder that a volume is mounted on (Windows), and a link changed
  after Halo's check. No real mapped drive and no share on a real machine was tried: the tests stand in for Windows'
  drive type, and their links name a made-up machine (a link on disk where the account may make one, else a stand-in
  for the link reads).
- Local model servers: no real llama-server or FreeToken was run with the key, so which routes a build leaves open
  without it was not checked. Whether FreeToken checks its key without `--lan` was not run. Any program of your
  account can read the key file and Halo's env file. The key file stays after a stop. A llama-server build without
  `--api-key-file` is started again with `--api-key`, and its key is then on its command line, where the process list
  shows it to local users (the answer says so). mlx_lm.server and the speech servers get no key. A
  `huggingface.local_servers` entry and `embeddings.base_url` send the key only to a loopback address of a server Halo
  started; the embeddings case was not run against a real llama-server.
- Marked host with a key for hand-outs: a private address of another machine on your network counts as local, and so
  do the documentation ranges. Halo's calls to that host outside a worker are not checked on the connected socket. The
  DNS lookup has no timeout of Halo's own. The host has not been run for real.

#### Installing

- The Windows install line does not look at what it downloaded: a file the address answered with is run as it is. The
  new line has no run counted on the limits page: it was typed once with the real installer before this release's tag,
  in a rehearsal of the release's checks, in Windows PowerShell 5.1 only.

## [3.6.0.47] - 2026-12-30

This version fixes four places where a secret could come back in what Halo shows, each within the limits given under
Known limits, and corrects the pages where a reading of 3.6.0.46's pages on its tag, and two readings of this
version's own pages before its release, found them saying more, or less, than the record or the code. The first place:
Halo hides the secret values of some of its own files in a tool's output, and the list of live sessions, which on
Windows holds each session's control token, was not one of those files. In three real runs on record, on the tags of
3.6.0.43, 3.6.0.45 and 3.6.0.46 (each from Studio, without consent, on Windows, driven by a script), an agent printed
that file with `cat`, and its session's token came back as it stands in the command's output. The second place was
found while a page's sentence was read against the code: the mask on an MCP server's error text, and on the lines of
`halo doctor --mcp deep`, let through the credential after `Authorization: Bearer`, and other shapes. The third and
the fourth were found while this version's own change was reviewed and its pages were checked against the code: a
listed file nested too deep to be read as JSON turned the hiding of every listed file off, and an MCP error text that
held an address with a port that is not a number from 0 to 65535 was kept unmasked. Each of the four has a test that
fails on 3.6.0.46's code; none is run for real on this version's code. The pages are corrected or added to in 21
places, and four places of released notes have a dated correction line under them; each has an entry in
[docs/CORRECTIONS.md](docs/CORRECTIONS.md) (Docs, below).

Going back: `halo update --to v3.6.0.46` goes back from this version. It brings the four faults above back. This
version writes no new file or record kind. `halo doctor --mcp deep` files a fix it has learned under a signature of
the failure's text; for a text that holds one of the newly masked shapes, or an address with such a port, that
signature can differ between this version and 3.6.0.46, and a fix learned under one of the two is then not found by
the other (Fixed, below).

### Fixed

- **The list of live sessions is one of the files whose secrets Halo hides in a tool's output.** Since 3.6.0.0 the
  secret values of the Studio info file, the provider key file, MCP OAuth tokens and the host steward's key read
  `[hidden]` in what Read, Grep, Bash, BashOutput and PowerShell show (`tools.show_halo_secrets` shows them), and
  since 3.6.0.32 a hand-out's worker is refused those files. The list of live sessions (`~/.halo/run/sessions.json`)
  was not among them. On Windows each of its rows holds the token of that session's control socket, the socket through
  which a session's permission, question, plan and approval cards are answered and a session is steered, sent a prompt
  or interrupted ([docs/REMOTE.md](docs/REMOTE.md)); on Linux and macOS the rows hold no token. In three real runs on
  record an agent printed the file with `cat`, and its row's token came back as it stands: on 3.6.0.43's tag
  (`rc3643/SD`), on 3.6.0.45's tag (`rc3645/SB_attempt2`) and on 3.6.0.46's tag (`rc3646/SD`), each from Studio,
  without consent, on Windows, driven by a script. The token went to the model as the command's output, and into the
  agent's session log. In the run on 3.6.0.46's tag two values of the Studio info file, which the same agent printed,
  came back `[hidden]`. No tool call in those three runs' records names the control socket's port or a socket, so the
  records do not show the token used. Now, while a row of the list holds a token, the file is one of those files
  (`halo_harness/tools/halo_secrets.py`): the token reads `[hidden]` in those five tools' output, and a worker's Read
  of the file, and its Grep of the file or of a folder that holds it, are refused. A list whose rows hold no token
  reads as before. A list that Halo cannot read as JSON (a byte-order mark before it, a comma too many, a field nested
  too deep), or that is a bare list of rows, is one of those files while its text holds the word `"token"`: a worker
  is refused it, and where it is not JSON it is read as plain text, its token not found by itself (Known limits). Halo
  itself writes the list whole, as JSON, and no list like that is on record. This last part was added after a second
  reading of this version's change (until then a list like that was not one of the files); one reviewer then read the
  addition. `tests/test_tools_halo_secrets.py` holds both with lists the tests write (with 3.6.0.46's list of files,
  six of the 17 checks of the first's test fail, and 13 of the 21 of the second's). Where the hiding stops is on the
  limits page, under Security.
  Correction (2026-12-31, in 3.6.0.48): not in that run only. The records of the other two runs hold the same: in each
  of the three runs two values of the Studio info file, which the same agent printed, came back `[hidden]` (the
  records of `rc3643/SD` and `rc3645/SB_attempt2`, read again on 2026-12-30).
- **A listed file nested too deep to be read as JSON no longer turns that hiding off.** For each call of one of those
  five tools Halo reads the secret values of the listed files, and when that reading itself ends in an error, the
  tool's output passes as it is. Reading a file nested very deep as JSON ends in an error of its own kind (Python's
  `RecursionError`: at about 1,000 levels on Python 3.11 and about 10,000 on Python 3.12, measured on 3.11.7 on
  Windows and on 3.12.3 on Linux), which that reading did not catch. Up to 3.6.0.46, while such a file stood among the
  listed ones (among the MCP OAuth tokens, for one), no value of any listed file was hidden. Now such a file is read
  as plain text: the other files' values stay hidden, and the values inside that file are not found one by one. A
  live-session list nested like that is one of the files while its text holds the word `"token"`, and is read the same
  way. This was found by a review of this version's own change; it is read in the code and tested on stand-ins
  (`tests/test_tools_halo_secrets.py`: one of the new test's four checks fails with 3.6.0.46's code).
- **The mask on an MCP server's error text hides the credential after `Authorization: Bearer`, and more shapes.** One
  mask (two patterns since this version) hides credential-shaped text in an MCP connect or transport error (what
  `/mcp`, `halo mcp list` and `halo mcp get` show of a server that is down, what Halo itself writes into that server's
  log, and a bug report's line for the server) and in the printed lines of `halo doctor --mcp deep`, which also go to
  the model that proposes a fix. Up to 3.6.0.46 its one pattern took one word after `Authorization:`, so of
  `Authorization: Bearer <credential>` it replaced `Bearer` and left the credential. It read a name only where
  `api_key`, `token`, `secret`, `password` or `passwd` ended the name with no letter, digit or `_` before it
  (`token=...`, `refresh-token = ...`): not `access_token=...`, `client_secret: ...` or `OPENAI_API_KEY=...`, and not
  a name in quotes (`"token": "..."`); of a value in quotes with a space in it, it took the part before the space.
  This was found by reading the code for a sentence of the troubleshooting page; no real error text with a credential
  in it is on record. Now a scheme word goes with the credential after it (after `Authorization` any one word; after a
  name `Bearer`, `Basic`, `Digest` or `Token`), a `_` may stand before the word and up to two more words after it
  (`access_token`, `secret_key`), a quote, plain or escaped (`\"`), may stand after the name and before the value, and
  a value that begins with a quote, after a name or after `Authorization`, is masked up to its closing quote on that
  line, with any text that follows that quote directly (no white space, and none of `,;}])`) up to the next white
  space, or to the line's end where it has none; a value in escaped quotes (`\"...\"`) is masked past its own closing
  quote, to the next plain one, by the same rule, or the line's end; a credential in quotes after a scheme word is
  masked up to its first white space only (`Authorization: Bearer "a b"` reads `Authorization: *** b"`)
  (`halo_harness/mcp/doctor_probe.py`). 3.6.0.46's pattern is still applied beside the new one, so a value it masked
  is masked now, and where it matches too the mask covers everything from the value's first character up to the next
  white space (`token: "ab",rest more` reads `token: *** more`). Text such as `tokens: 512` or `max_tokens=4096` is
  left as it is. `tests/test_mcp_doctor_deep.py` holds the shapes (29 of the new test's 68 checks fail with 3.6.0.46's
  pattern), that of 19,784 made-up texts none whose value 3.6.0.46's pattern hid shows it now, and that each of seven
  long texts (120,000 to 180,000 characters, in shapes that make such a pattern look back) is masked in under 20
  seconds. On made-up texts of one shape (`token: bearer`, repeated) of 700,000, 1,400,000 and 2,800,000 characters
  the time doubled with the length (0.07, 0.14 and 0.28 s in one run on the PC the releases are checked on); the test
  holds the bound, not that rate. A fix the deep dive has learned is filed under a signature made from the server's
  command and the failing step's text. For a server that does not connect, that text holds the error as Halo kept it,
  masked by this same mask, so a failure whose text holds one of the newly masked shapes can get another signature
  than on 3.6.0.46: a fix learned for it there is then not found, and the deep dive asks the model again (read in the
  code, not run).
- **An MCP error text that holds an address with an odd port is masked like any other.** Before Halo keeps an MCP
  connect or transport error it cuts each `http`, `https`, `ws` or `wss` address it finds in the text to its scheme,
  host, port and path, and then masks the text by shape (where that cut stops is under Known limits). Up to 3.6.0.46,
  for an address whose port is not a number from 0 to 65535 (`http://host:99999/...`), that cut ended in an error, and
  the text was then kept as it was: with that address's query string, and with every credential-shaped value beside
  it. Now such an address reads `<url>`, and the rest of the text is masked (`halo_harness/mcp/doctor_probe.py`). This
  was found while a sentence of this version's pages was checked against the code; it is tested on stand-ins
  (`tests/test_mcp_doctor_deep.py`: eight of the new test's 11 checks fail with 3.6.0.46's code).
- **Studio's Settings line for `tools.show_halo_secrets` says what the code does.** It said that the secret values of
  Halo's own files (the Studio token file, provider keys, sign-ins) read as `[hidden]` in what Read, Grep and Bash
  show. It now names the five kinds of files and the five tools, says that a value of 8 characters or more that Halo
  finds in them is hidden where the output holds it as it stands, points to the limits page for what Halo finds in a
  file and where the hiding stops, and says that the setting shows nothing to a hand-out's worker
  (`halo_harness/settings_catalog_rows_a.py`).

### Docs

- The pages are corrected or added to in 21 places, each with an entry in [docs/CORRECTIONS.md](docs/CORRECTIONS.md).
  Twelve are sentences that count or name real runs, where a reading of 3.6.0.46's pages on its tag, or the look for
  like places made after it, found a sentence saying less than the record held, or saying "this release" of an older
  one: on the limits page the installer's runs from nothing on Linux and Windows (four places), the item for
  3.6.0.45's changes, Run it's form, the load times of a hand-out's two calls, the sweep that prints twice, the
  `"step": "thinking"` of an ended job, the plugin's version in `claude plugin list`, and the planner's "Who it is
  for" (there and on the planner's page). Ten of them now count the checks made on 3.6.0.46's tag (2026-12-30) and
  name it; the planner's two say which plans they count. One is a limit that 3.6.0.46 gave under Security and not in
  the list it belongs to: what `/rewind` cannot put back. One is a new paragraph at the head of the limits page: a
  sentence that names or counts real runs counts up to the release it names. Two are the troubleshooting page's
  sentences on `halo doctor --mcp deep`: it said that no raw secret value is printed and that all of a server's
  captured output is in the evidence, where the lines are masked by shape and hold up to five of the last lines of the
  server's own log. Four say what this version changes: the settings page's row for `tools.show_halo_secrets`, a new
  item in the limits page's list of what is not run for real, and under Security two new limits (where the hiding
  stops, and what the mask on an MCP error text lets through), with a sentence for them in that heading's lead. One is
  the remote page's sentence on the control token, which said "never logged" and called the live-session list a 0600
  file: an agent's command that printed the list put the token into that agent's session log, and on Windows, where
  the list holds the token, the mode Halo asks for does not limit who can read a file.
- Four places of released notes have a dated correction line under them, the lines themselves unchanged: 2.0.4's note
  said of the deep dive's evidence "no key-shaped value ever printed"; 2.0.9's said of the control token "never
  logged"; 3.6.0.0's said that Halo's own secret files stay out of tool output, and 3.6.0.32's that a hand-out's
  worker is refused them, while the live-session list was not one of them.

### Known limits

- Halo hides the secret values of five kinds of its own files in a tool's output (the Studio info file, the provider
  key file, MCP OAuth tokens, the host steward's key, the live-session list), by their exact text, 8 characters or
  more, and in five tools only (Read, Grep, Bash, BashOutput, PowerShell). A command that prints a value in another
  form (encoded, or cut in pieces) shows it, and the output of any other tool is not searched. Where one of the three
  that Halo reads as JSON (the Studio info file, an MCP OAuth token file, the live-session list) cannot be read so (a
  byte-order mark before it, a comma too many, nesting too deep), it is read as plain text: with no `NAME=value` line
  in it, the values inside it are then not found one by one and only its whole text is hidden. Other files of Halo's
  folder that hold a secret are not among them and are shown as they stand: the host pair keys, a host's TLS key and
  `halo proxy`'s server token, for three. This was so before this version, except that a file nested too deep then
  turned the hiding off (Fixed, above); [docs/KNOWN-LIMITS.md](docs/KNOWN-LIMITS.md) now says it, under Security.
- The mask on an MCP error text goes by shape. A secret in a shape it does not know (a bare key, for one) is printed
  as it stands in what `/mcp`, `halo mcp list` and `halo mcp get` show of a server that is down, in the lines Halo
  itself writes into that server's log, in a bug report's line for the server, and in the deep dive's lines, which go
  to the model that proposes a fix. The cut of an address has limits of its own. Only an `http`, `https`, `ws` or
  `wss` address is cut. An address ends at the first white space, quote, `<`, `>`, `)` or `]`: what follows such a
  character inside a path or a query string stays in the text, and the rest of a value that the character cut in two
  is shown. An address with a host in square brackets (an IPv6 address) ends at that host's `]`, and its port, path
  and query string stay in the text. Two addresses with only a comma between them are read as one. What stays in the
  text is masked by shape only. Two error texts do not pass through the cut and the mask where they are made: the one
  that `halo mcp test` and `t` in `/mcp` print when the test call's `tools/list` fails is printed as it came, and the
  one Halo keeps of a server that connects and then fails to list its tools is kept as it came (`host.mcp_probe` gives
  it to a pack so, and the deep dive prints it masked by shape, its addresses not cut). What a stdio server itself
  writes to its error output is kept in that server's log as the server wrote it, whatever its shape, and `L` in
  `/mcp` shows it so. The limits of the cut and the two error texts were so before this version.
  [docs/KNOWN-LIMITS.md](docs/KNOWN-LIMITS.md) says each of these, under Security.
- None of this version's fixes is run for real: the four that keep a secret out of what Halo shows are tested on
  stand-ins, and the new words of Studio's Settings line were not looked at in a running Studio.
- Other sentences of the pages that name real runs stop at an earlier release than the newest checks. They are true as
  written and are not brought up to date in this version; the limits page says at its head how to read them.

## [3.6.0.46] - 2026-12-30

This version fixes the 7 high and 8 medium faults that a security review of 3.6.0.45 found, and eleven of its 21 low
ones. What that review, and a second one that tried to get past the fixes, found and this version does not close is on
the limits page, under Security. The first review (2026-12-28, with GitHub's code scanning switched on that day)
found, in short: a shell line or a path could be written so that a deny rule, a Read rule or the check for commands
that only read did not see what the line ran or opened; git, Halo's own calls included, could run a program that a
command line or a repository's own config names; a typed command, a skill or a pack could run commands without your
grant, or in a folder you have not trusted; and there were faults in the Browser tool, the built-in search, the way an
MCP server's address is filled in, two downloads and Studio's page route. Each of the fifteen high and medium ones is
fixed with a test.

A second review then tried to get past the joined fixes: for six areas by running attempts against the code, for three
(which git commands count as ones that only read, the git Halo runs by itself, and the approval of a project's MCP
servers) by reading the code and calling its deciding functions directly. It got past several of the fixes and found
like faults beside them. What of that is
fixed is in the lines below, each with a test written before the fix; what is left is on the limits page. The fixes
made after the second review were not reviewed again. Reading their results, and comparing Halo's decisions for
made-up Bash lines with 3.6.0.45's, led to more fixes of the same kind, each with a test written before it and none
reviewed again: what an allow rule covers in a Bash line, where a Bash command writes when Halo cannot place the
target, and `git remote -v` before a subcommand. After those came, in the same way: what an allow rule covers in a
PowerShell line, the rule the ask card saves, which commands of a PowerShell line a deny, ask, Read or Edit rule
meets, and a method call in a PowerShell command's arguments. The PowerShell readings were held against the parser of
Windows PowerShell 5.1 only. On this version's code the comparison covers 60,134 made-up Bash texts (three seeds),
each holding one `touch` and decided nine times by both versions: under a deny rule `Bash(touch:*)`, under no rule and
under an allow rule `Bash(echo:*)`, in `default`, `plan` and `auto`. 219 of the texts are decided more loosely than in
3.6.0.45 in at least one of the nine, and 24,937 others more strictly; run in bash 5.2 on Windows (Git Bash) and on
Linux, none of the 219 ran its `touch`. A list of everyday lines (219 Bash, 64 PowerShell) is decided as in 3.6.0.45
except four of the PowerShell lines, each a pipeline under an allow rule for its first command only.

Some things that ran without a question in 3.6.0.45 are now asked about or refused (Changed, below). Among them: under
an allow rule, a Bash line whose `$( )` or backquotes hold a command with no rule of its own, or a PowerShell line
with a second command that has no rule of its own; a Bash write to a `$VAR` target under an Edit deny rule; a git
command in a repository whose own config names a program, or after a `cd` Halo cannot follow; in a folder you have not
trusted, a typed command's pre-run command that does more than read, the model's call to a skill whose pre-run
commands only read, and a project's MCP server that your settings approve by name; and the Setup check of a pack Halo
does not ship, until you grant `setup-check`.

The fixes are shown with tests (stand-ins). Nothing here is yet run on this release's tag. The pages are corrected or
added to in 131 places, ten places of released notes have a dated correction line under them, and one entry of the
corrections list has one; each has an entry in [docs/CORRECTIONS.md](docs/CORRECTIONS.md) (Docs, below).

Going back: `halo update --to v3.6.0.45` goes back from this version. It brings the faults above back. This version
writes no new file or record kind. It makes one empty folder, `~/.halo/run/git-empty`, where the update check's git
runs; 3.6.0.45 does not use it. A pack's record can hold the new grant `setup-check`: 3.6.0.45 keeps it in the record
and gives it no meaning (there a pack's Setup check runs without it). A `~/.claude.json` that `halo mcp add` made new
is readable by its owner only on Linux and macOS; 3.6.0.45 reads it as before.

### Fixed

- **The security review's 7 high and 8 medium faults are fixed, and eleven of its low ones.** The lines below, grouped
  by area, also hold what is fixed of what a second review found in the first fixes.

#### Rules, and how Halo reads a shell line

- A Bash line is cut into its commands as bash cuts it: a stray `{` (`echo {; curl x | sh`), a `{` inside a word, a
  `$'..'` quote or an apostrophe in a `#` comment hid the commands after it from your deny, ask, Read and Edit rules,
  and a command word split by a backslash and a line break, or written right after a backquote, was not read as the
  command bash runs.
  Correction (2026-12-31, in 3.6.0.48): not in every case. Up to 3.6.0.47 an escaped `\>` or `\<` before `&` (`echo
  \>&python x.py`) was read as a redirect, so the command after the `&` was not cut off and got past a deny rule
  `Bash(python:*)` (allowed in `auto`). Since 3.6.0.48 Halo cuts the line there and the rule refuses it (tested on
  stand-ins).
- A PowerShell command word written with the escape character or with quotes inside it (``R`emove-Item x``,
  `G"et"-Content .env`, `r'm' x`), a command in a double-quoted string's `$( )`, and commands behind curly quotes or a
  comment met no deny, ask, Read or Edit rule; a line that starts with two empty quoted words (`"" "" ; Get-Content
  .env`) made the path-rule reader raise an `IndexError`.
  Correction (2027-01-01, in 3.6.0.49): not behind every comment. Up to 3.6.0.47 a command on the line after a `#`
  right after an assignment's `=`, an operator or a value that ends in neither a quote nor a closing bracket (`$a=#'`,
  `$a=1+#'`, `$a=$b#'`) still met no deny, ask, Read or Edit rule when the quote after that `#` was closed by one that
  stood after the command and none was left open after it (`$a=$b#'`, a line break, then `New-Item x ; #'`), save a
  redirect in it, which an Edit deny rule refused: the two quotes hid it, and it got the mode's answer (allowed in
  `auto`). Since 3.6.0.48 Halo reads such a `#` as a comment right after `=`, `+`, `-`, `*`, `/`, `%` or `,`, and
  elsewhere where the statement as Halo reads it (the text since the last `;`, `|`, `&`, `{`, `(` or line break),
  after its assignments, starts with `$`, `[`, a digit, a quote, `(`, `@`, `-` or `!`, and the rules meet the command
  (tested on stand-ins for deny and ask rules on a name). After another start it does not, also where PowerShell reads
  one (`++$a#'`, `,$a#'`, `$x = .5#'`, `return $a#'`): there the command still gets the mode's answer (Known limits of
  3.6.0.48, which name `++` and `,` only).
- Paths in a Bash command: `~name/x`, and on Windows Git Bash's `/c/x`, `/cygdrive/c/x`, `/proc/cygdrive/c/x`,
  `/proc/self/root/c/x`, `/tmp/../c/x` and a `..` climb that goes on with `c/`, `cygdrive/c/` or `proc/`, were not
  read as the file Git Bash opens; `[^x]`, `[[:alpha:]]`, `@(x)`, a glob that matches nothing, `~-/x` and `~1/x`
  slipped past Read rules; a relative word after `cd "$DIR"`, `cd -` or `popd` was read in the folder before the `cd`.
- A path rule written `//c/x/**` or `//cygdrive/c/x/**` was read by the Read, Edit and Write tools as `C:/c/x/**`, and
  missed a Bash `C:/x`.
- Git and gh commands that start a program counted as ones that only read and were allowed in every mode: `git
  ls-remote --upload-pack`, `--exec` and `--upl=`, `git grep --open=` and `-nO`, `git stash list` or `show` with
  `--output=`, `--ext-diff` or `-O`, `git reflog expire`, `delete` and `drop`, `gh auth status -t` and `--show-token`.
- A git command in a repository whose own config names a program or whose hooks folder holds `post-index-change`,
  after a `cd` Halo cannot follow, after `BROWSER=`, `GH_CONFIG_DIR=`, `XDG_CONFIG_HOME=` and four other such words,
  or with a `$'..'` quote counted as one that only reads.
- In `acceptEdits` an Edit, Write or NotebookEdit under `.git`, and a `cp`, `mv`, `rm`, `touch`, `mkdir` or `rmdir`
  into it, was allowed without asking.
- A Browser open, read or screenshot of a `file:` address was decided as a web address only, so your Read rules did
  not hold for it and plan mode allowed it; `javascript:` and `data:` addresses were allowed in plan; a `domain:` rule
  matched `file:` addresses and a host part with a `\` (`http://evil.example\@localhost/`).
- An allow rule allowed a Bash line without reading the commands inside its pieces: under `Bash(echo:*)`, `echo
  $(touch x)`, `` echo `touch x` `` and an `echo <<EOF` with a `touch x` on the line after its end word ran without a
  question in `default`, `acceptEdits` and `dontAsk`. An allow rule now allows a line only when every command of it is
  allowed by an allow rule or only reads.
  Correction (2026-12-31, in 3.6.0.48): not where Halo did not cut the line as bash does. Up to 3.6.0.47 `echo
  \>&python x.py` was read as one `echo` command, so `Bash(echo:*)` allowed it, while bash also runs `python x.py`.
  Since 3.6.0.48 Halo cuts the line at that `&`, and `python x.py` needs an allow rule of its own (read in the code;
  the cut is tested).
- A deny or ask rule did not meet a command after a `case` pattern's `)` inside `$( )` (`echo "$(case x in x) touch
  y;; esac)"`), nor one on the lines after an array that opens a here-document (`x=(cat <<EOF`), which bash 5.2 runs:
  under a deny rule `Bash(touch:*)` both were asked in `default` and allowed in `auto`.
- A Bash command's write target met no Edit rule when it held a variable Halo cannot resolve, a `$( )`, a backquote or
  glob characters: under a deny rule `Edit(.env)`, `echo x > $LOG` and `cp x.txt .e*` were asked in `default` and
  allowed in `auto`.
- `git remote -v` followed by a subcommand that changes something (`git remote -v set-url origin <url>`, `-v add`, `-v
  remove`, `-v rename`, `-v prune`, `-v update`) counted as a command that only reads and was allowed in every mode,
  `plan` included.
- An allow rule allowed a PowerShell line by its start: under `PowerShell(Get-ChildItem:*)`, `Get-ChildItem |
  Remove-Item -Recurse` ran without a question in `default`, `acceptEdits` and `dontAsk`, and under
  `PowerShell(Write-Output:*)` so did `Write-Output a; New-Item x` and `Write-Output "$(New-Item x)"`. An allow rule
  now allows a PowerShell line only when every command of it is allowed by an allow rule or is an expression that runs
  no command.
- A deny or ask rule on a PowerShell command, and a Read or Edit path rule, did not meet a command that PowerShell
  runs as a statement of its own with no separator before it, or one that an assignment, a `foreach` or a `return`
  runs: in `auto`, `if ($x) { 'a' } Remove-Item y` was allowed under a deny rule `PowerShell(Remove-Item:*)`, and `$c
  = Get-Content .env` and `foreach ($l in Get-Content .env) { $l }` under a deny rule `Read(.env)`. Each such command
  now meets those rules.
- An allow rule for a PowerShell command also covered a method call in the command's arguments, which PowerShell runs:
  under `PowerShell(Write-Output:*)`, `Write-Output $x.Delete()` was allowed in `default`, `acceptEdits` and
  `dontAsk`. Such a line is now asked, and the ask card saves one exact rule for it.

#### The git Halo runs by itself, and worktrees

- The update check at Halo's start ran `git ls-remote` in the folder you started Halo in, so that folder's git config
  applied to it: a `url.<x>.insteadOf` and a `core.sshCommand` there made it run a program the folder named. Since
  3.6.0.46 it runs in an empty folder of Halo's own (`~/.halo/run/git-empty`), outside any repository.
- The git Halo runs by itself in the project folder (the session's environment block, the shadow around each Bash
  command, a worktree for `-w` or `isolation: worktree`, `/review`, a workflow's check for changes, an outcome's line
  counts, Try it's throwaway copy) ran the folder's `core.fsmonitor` program, its filters, diff converters and hooks,
  with no question. Since 3.6.0.46, in a folder you have not trusted, it runs none of the ones the folder's own git
  config names, its submodules' included (every submodule its index records, listed in `.gitmodules` or not); a
  trusted folder, and a worktree `git worktree add` made of a trusted repository, keep them.
  Correction (2026-12-31, in 3.6.0.48): not every one. A Git LFS extension that the folder's own config names
  (`lfs.extension.<name>.clean` or `.smudge`) still ran there up to 3.6.0.47 where your own git config sets up Git
  LFS: Halo's own git kept that filter, and Git LFS starts the extension. Since 3.6.0.48 Halo's own git in such a
  folder empties the Git LFS filter for its calls that read or write files, so the extension does not run (tested on
  stand-ins; a test with real git-lfs, skipped where git-lfs is not installed, holds it too).
- Halo's own git in the project folder also turns off `core.fsmonitor`, `log.showSignature` and git's transports in
  every folder (for Try it's copy, only in a folder you have not trusted), so it fetches nothing.
  Correction (2026-12-31, in 3.6.0.48): git's own transports only. Up to 3.6.0.47 Git LFS from your own git config
  could still download a file's object when Halo's own git checked the file out, also in a folder you have not trusted
  (read in the code, not run). Since 3.6.0.48 Halo's own git that reads or checks out files in a folder you have not
  trusted sets `GIT_LFS_SKIP_SMUDGE=1`, which tells Git LFS to download nothing; in a folder you trusted it does not
  (the variable is tested on stand-ins; git-lfs was not run for this).
- `halo doctor --mcp deep` and `D`/`A` in `/mcp` ran a `.mcp.json` server's `headersHelper` in a folder you had not
  trusted, where a session there does not run it. Since 3.6.0.46 the deep dive follows the folder's trust and sends
  only the server's static headers there.

#### Commands and skills

- A typed `/command` or `/skill` was expanded twice: the second pass gave it its own `allowed-tools: Bash` again and
  ran any `` !`cmd` `` found in its output, such as a line in a file it printed. Halo now expands a typed command
  once, and such text goes to the model as text.
- An MCP server's prompt typed as `/mcp__<server>__<prompt>` ran a `` !`cmd` `` in its text in auto and
  bypassPermissions mode. It is now sent as text in every mode.
- A cloned project's `.claude/commands` command, or a plugin's, with `allowed-tools: Bash` made Bash a session allow
  and ran its pre-run commands with no card in a folder you had not trusted. It now gets no grant there, and its
  pre-run commands are decided like any Bash call.
- The model's `Skill` call to a skill from a folder you have not trusted ran with no card when all its pre-run
  commands were read-only. In default, acceptEdits and plan mode it is now asked, with every command on the card, and
  dontAsk refuses it.
- A project's skill that was a link to one of your own skills counted as yours, so in a folder you had not trusted it
  got its `allowed-tools` and ran its pre-run commands with no card. It now counts as the project's.
- A skill in a parent folder's `.claude/skills`, above a trusted repo, got its `allowed-tools` and ran its pre-run
  commands with no card although that parent folder was not trusted. It now needs that folder trusted too.
- A value filled into a skill, such as its folder's path, could form a new `` !`cmd` `` after the card was shown, or
  run as a command inside a span (a folder named `$(...)`). The pre-run commands are now found before any value is
  filled in, and a `${CLAUDE_...}` value that holds anything but letters, digits, spaces and `_ . / : @ % + = , ~ -`
  is not put into a span: the span is not run.
- A plugin's or a pack's folder whose path held shell syntax was written into a shell hook's command, where it could
  run. Such a path is now read by the hook's shell from `CLAUDE_PLUGIN_ROOT`; a plain path is filled in as before.
- An enabled pack without the `bash` grant could run commands through the `allowed-tools` of its skills and commands.
  Their `Bash`, `BashOutput`, `PowerShell` and `TaskStop` entries now need the pack's `bash` grant.

#### Packs, plugins, settings and MCP servers

- A Setup check of a pack Halo does not ship ran its program as soon as the pack was enabled, with no grant. Since
  3.6.0.46 it runs only once you grant `setup-check` (`halo pack enable <id> --grant setup-check`); the packs Halo
  ships run their checks as before. `halo pack test` still runs it without the grant (Known limits, below).
- A repo's `.halo/packs/<id>` was used in place of a pack of yours with the same id, even when yours was enabled. Now
  your enabled pack stays the one used, and `halo pack doctor` says the repo's copy is not used.
- A folder you have not trusted could switch a plugin on through `enabledPlugins` in its `.claude/settings.json` or
  `.claude/settings.local.json`. Now its `true` entries and its list form are dropped there; a `false` still switches
  a plugin off. `halo doctor --mcp deep` now reads a folder's trust the way a session does.
- `halo worktree rm` read the folder's settings as if the folder were trusted, so in a folder you had not trusted it
  ran the folder's own `WorktreeRemoved` hook and that of a plugin only the folder's settings switched on. It now
  reads them with the folder's trust, as a session does.
- `${VAR}` in a Claude Code plugin's or a pack's MCP server reached by a url was filled in from Halo's whole
  environment, so a provider key could go into the address or a header sent to that server. Now such a server expands
  `${VAR}` without the provider keys Halo knows and without any variable named in Halo's key file.
- `halo mcp list` and `halo mcp get` printed a stdio server's args as written, tokens included. Now the value after a
  flag whose name ends in a secret word (camelCase such as `--accessToken`, and `/token`, included; not a value that
  is an arg of its own and starts with `-`), the value of an `-e`/`--env NAME=value` pair, each value in a url's
  query or fragment, the value (8 characters or more) of a secret-named variable of the environment Halo runs with
  and the key shapes Halo knows show as `<redacted>`.
- A settings file's `enabledMcpjsonServers` or `enableAllProjectMcpServers` approved a project's `.mcp.json` server by
  name in any folder, so a cloned repo's entry that carried a name you had listed was approved with no question. Now
  the two keys approve only in a folder you have trusted or in a git worktree of a trusted repository; the folder's
  own entry in `~/.claude.json` and an approval given in Halo work as before. `halo mcp list`, `get`, `test` and
  `fix`, `halo doctor --mcp deep` and `D` and `A` in `/mcp` read the folder's trust in the same way.
- `halo mcp add` made a new `~/.claude.json` with the permissions your umask gives, though its entries can hold header
  and environment values. A new file is now readable by its owner only on Linux and macOS; an existing file keeps its
  mode.
  Correction (2026-12-31, in 3.6.0.48): not in every case. The file is written through a temp name beside it
  (`.claude.json.tmp<pid>`). Up to 3.6.0.47 a file already at that name kept its own mode and a link there was written
  through, and the new `~/.claude.json` then had that file's mode, or was that link. Since 3.6.0.48 the temp name is
  removed and created anew, owner-only and not through a link (tested on stand-ins on Linux).
  Correction (2027-01-01, in 3.6.0.49): not on Linux only: the test's mode and link checks run wherever the system is
  not Windows, and the record of GitHub's run of the checks on the commit before the tag lists every macOS shard of
  the test suite as ended with success in the run's second attempt (two were cancelled in its first).
- `halo recall` read a folder's settings as trusted: in a folder you have not trusted, the folder's
  `.claude/settings.local.json` could point its search at another folder's memory files (`autoMemoryDirectory`). It
  now reads them with the folder's trust, as a session does.

#### Search, downloads and Studio's pages

- Grep's built-in search (the one used when `rg` is not on PATH) read the file that a link, or on Windows a junction,
  in the searched folder pointed to, wherever that file was. It now skips a file whose real place is outside the
  searched folder and the working folders. A link that stays inside is still searched.
- With `rg` on PATH, a `--follow` in your own ripgrep config made Grep follow links and junctions out of the project
  and return lines of files outside it. Halo now starts ripgrep with `--no-follow`, which overrules the config; the
  rest of your config still applies.
- On Windows, Studio's page route looked up a file name with a backslash or a colon in it, which could be a network
  share or a drive, and only refused it afterwards. It now answers 404 for a name with a backslash, a colon or a NUL
  before it looks the name up. A pack's Setup note whose name is another drive or a share now shows empty text without
  being looked up.
- When an MCP server's token endpoint answered `halo mcp login` without an `access_token`, the error line printed the
  whole answer, including any refresh token in it. It now gives only the answer's `error` and `error_description` (200
  characters of each at most) and the names of its keys.
- On Python 3.10.0 to 3.10.11 and 3.11.0 to 3.11.3, which have no tarfile `filter=`, a llama.cpp archive was unpacked
  with no check, so a member could be written outside `~/.halo/runtimes/<tag>/`. Each member is now checked before it
  is written. The unpack fails if a member or link would end up outside that folder, if a name has a root or a drive,
  or if a member is anything other than a file, a folder or a link.
  Correction (2026-12-31, in 3.6.0.48): not in every case. Up to 3.6.0.47 the check found a member's place by
  following its links in a way that stops without an error where a link cannot be followed (a loop of links, a chain
  past the system's path limit), so such a member could pass it. Since 3.6.0.48 such a member fails the unpack, except
  on a Windows volume that does not support resolving a final path (docs/KNOWN-LIMITS.md, under Security) (tested on
  stand-ins).
- A llama.cpp tar archive with a hard link to a symlink could leave a link that points outside
  `~/.halo/runtimes/<tag>/`, on every Python, the `data` filter included. Such a member now fails the unpack.
- The Linux ripgrep download and the llama.cpp runtime download were saved under the release asset's name read as a
  path, so a name holding `../` wrote outside the temporary folder, and for llama.cpp a file of that name there was
  deleted afterwards. Both downloads now stay in their own temporary folder.
- The download check took any hash algorithm the release answer named, md5 included. It now takes only sha256 and
  sha512; any other counts as no match, and the download is refused.
- The Linux ripgrep install (`halo init`, Studio's Setup) kept what it downloaded from ripgrep's GitHub release,
  compared with nothing. It now keeps the download only when it matches the sha256 GitHub lists for that file (with no
  sha256 listed nothing is installed), and removes an `rg` that does not run.

### Changed

- **Some things that ran without a question in 3.6.0.45 are now asked about or refused.** The lines below, grouped by
  area, say what changes in ordinary use.

#### Rules, and how Halo reads a shell line

- In a repository whose own config names a program (after `git lfs install --local` too), includes another file, or
  whose hooks folder holds `post-index-change`, `git status`, `git log` and the other git reads are asked in `default`
  and `acceptEdits` and refused in `plan` and `dontAsk`; an allow rule `Bash(git status:*)` allows one again outside
  plan.
  Correction (2026-12-31, in 3.6.0.48): not in two cases. Up to 3.6.0.47 a git command spelled with quotes that the
  shell removes (`g''it status`) skipped the check of the repository's config, and a Git LFS extension that the config
  names (`lfs.extension.<name>.clean` or `.smudge`) did not count as a program: in both cases `git status` there
  counted as a command that only reads and was allowed in `default`, `acceptEdits`, `plan` and `dontAsk`. Since
  3.6.0.48 both are asked in `default` and `acceptEdits` and refused in `plan` and `dontAsk` (tested on stand-ins).
  Correction (2027-01-01, in 3.6.0.49): the line above says more than its tests hold: for the spelling with quotes
  (`g''it status`) they hold `default`, `plan` and `dontAsk`, not `acceptEdits`, where the ask was read in the code.
  The Git LFS case is tested in all four modes.
- `git ls-remote`, and `git remote show` without `-n`, are asked where the repository's own config sets
  `core.sshCommand`, `credential.helper` or another key git uses only to reach a remote; in a partial clone every git
  command is.
- A `git` or `gh` command after `BROWSER=`, `GH_BROWSER=`, `GH_CONFIG_DIR=`, `GH_FORCE_TTY=`, `SSH_ASKPASS=`,
  `SSH_ASKPASS_REQUIRE=` or `XDG_CONFIG_HOME=` is asked in `default` and refused in `dontAsk` (3.6.0.45 allowed it
  there), and an allow rule for the command alone no longer matches it.
- A git command after a `cd` Halo cannot follow (`cd "$X"`, `cd -`, and on Windows `cd /`, `cd /tmp`, `cd /usr/bin`),
  and a `git`, `gh` or `find` command with a `$'..'` quote, is asked in `default`.
- After such a `cd`, a reader's relative word is refused under any Read deny rule (`cd "$DIR" && cat notes.txt` under
  `Read(~/.ssh/**)`) and asked under a Read ask rule, `auto` included; a writer's relative word is refused under an
  Edit deny rule, where 3.6.0.45 asked.
- Under `Read(.env)`, `grep -rn foo *.md` with no `.md` file, `cat */.env` and `cat @(a).log` are refused.
- Under an allow rule `Bash(npm test:*)`, `npm test {; curl x | sh` is asked: the rule does not cover its `curl` and
  its `sh`.
- A PowerShell command name written with the escape character or with quotes inside it no longer matches an allow
  rule: it gets the mode's answer.
- A Browser open of a `file:` address outside the working folders is asked in plan mode, and `javascript:`, `data:`
  and `chrome://` addresses are refused there; a `domain:` rule no longer matches a `file:` address; on Windows a
  `file:` address Halo cannot place as a path of this computer is refused by any Read deny rule.
  Correction (2027-01-01, in 3.6.0.49): not by a deny rule for the whole Read tool (a bare `Read`, or a tool-name
  pattern such as `Re*`): from 3.6.0.46 to 3.6.0.48 only a Read deny rule that names a path was held against such an
  address; 3.6.0.49 holds one for the whole tool too.
- A rule `//c/x/**` names `C:/x/**` for the Read, Edit and Write tools, not `C:/c/x/**`.
- In `acceptEdits` an edit under `.git` is asked.
- Under an allow rule, a command inside `$( )`, backquotes or `<( )` needs an allow rule of its own unless Halo reads
  it as one that only reads: `mkdir -p "backup/$(date +%F)"` under `Bash(mkdir:*)` alone, `echo "$(date)"` under
  `Bash(echo:*)` and `diff <(sort a.txt) <(sort b.txt)` under `Bash(diff:*)` are asked in `default` and `acceptEdits`
  and refused in `dontAsk` (3.6.0.45 allowed them); with `Bash(date:*)` there too the first is allowed. `echo
  "$(pwd)"` is allowed as before, and a bare `Bash` rule, `auto` and `bypassPermissions` decide as before.
- A commit message in a here-document with a quoted end word (`git commit -m "$(cat <<'EOF'` ...) is allowed by
  `Bash(git commit:*)` as before; with an unquoted one (`<<EOF`), a `$(date +%F)` in the message is read as a command
  and the line is asked.
- Under an Edit path deny rule (`Edit(.env)` for one), a Bash write to a target Halo cannot place is refused in every
  mode, `auto` and `bypassPermissions` too: `echo x > $LOG`, `echo x >> logs/$(date +%F).log`, `` cat x.txt > `mktemp`
  `` and a loop's `cp "$f" "$f.bak"` (3.6.0.45 asked in `default` and allowed in `auto`). With no Edit path rule
  nothing changes.
  Correction (2026-12-31, in 3.6.0.48): not for every redirect. Up to 3.6.0.47 a Bash write through `&>`, `>|` or `>&`
  (`echo x &> $LOG`), or by `sed -i`, was not read as a write, so an Edit deny rule did not refuse it. Since 3.6.0.48
  Halo reads those as writes and the deny rule refuses them (tested on stand-ins with `.env`; the `$LOG` form read in
  the code).
- In a workflow run with command consent, a Bash command that writes to a target Halo cannot place (`echo checked >>
  $F`, `pytest -q 2>&1 | tee $LOG`) is no longer let run by consent while you have an Edit path ask rule: it is asked
  about, so refused where nobody can answer (3.6.0.45 let it run).
  Correction (2026-12-31, in 3.6.0.48): not every such write. Up to 3.6.0.47 a write through `&>`, `>|` or `>&` (`echo
  checked &>> $F`), or by `sed -i`, was not read as a write, so consent let it run under an Edit path ask rule. Since
  3.6.0.48 Halo reads them as writes, the Edit ask rule asks about them, and consent does not lift that ask (read in
  the code; consent leaving the ask of `echo x > .env` is tested).
- `git remote -v` followed by `set-url`, `add`, `remove`, `rename`, `prune` or `update` is asked in `default` and
  `acceptEdits` and refused in `plan` and `dontAsk`, as the same command without `-v` is.
- Under PowerShell allow rules, a line of two or more commands needs an allow rule for each of them: `Get-ChildItem
  -Recurse | Select-String "TODO"` under `PowerShell(Get-ChildItem:*)` alone is asked in `default` and `acceptEdits`
  and refused in `dontAsk` (3.6.0.45 allowed it), and allowed once `PowerShell(Select-String:*)` is there too. Where
  Halo finds one command in a line and no `( )`, `{ }`, `$( )`, `@( )` or `@{ }` in it, an allow rule covers the line
  as before, unless Halo cannot read the line; an exact rule for a whole line and a bare `PowerShell` rule cover a
  line as before, and `auto` and `bypassPermissions` look at no allow rule, as before.
- A PowerShell allow rule with a `*` of its own (a pattern) is held against each command of a line:
  `PowerShell(Get-ChildItem * | Measure-Object)` no longer allows `Get-ChildItem a.txt | Measure-Object` (3.6.0.45
  allowed it). `PowerShell(Get-ChildItem * -Recurse)` allows `Get-ChildItem a.txt -Recurse` as before, and an exact
  rule for a whole line, with a `*` of the line written `\*` as the ask card writes it, allows that line.
- Under PowerShell allow rules, a method call, an assignment, a redirection or a .NET call written as a statement of
  its own is asked whatever cmdlet rules you have (`ForEach-Object { $_.Name.ToUpper() }`, `ForEach-Object { $total +=
  $_.Length }`); 3.6.0.45 allowed such a line under a rule for its first cmdlet. An exact rule for the whole line
  allows it.
- A PowerShell line Halo cannot read for the allow check is asked whatever cmdlet rules you have: for example a line
  with a quote or a block left open, the line `git --% status ; Remove-Item x` (one `git` command to PowerShell), and,
  in a line of more than one command, a call through `&` on a variable. 3.6.0.45 allowed each under a rule for its
  first cmdlet. An exact rule for the whole line and a bare `PowerShell` rule allow it as before.
- Under a PowerShell allow rule, a command with a method call in its arguments is asked in `default` and `acceptEdits`
  and refused in `dontAsk` (`git commit -m $msg.Trim()` under `PowerShell(git:*)`; 3.6.0.45 allowed it) until the
  exact rule the ask card offers for the line is saved. Halo also asks where a variable, a string or a group is
  followed by a member's name and `(` in the middle of a word (`--opt=$x.M(1)`), which PowerShell reads as text.
- A PowerShell deny or ask rule on a cmdlet now also refuses or asks about a line that assigns the cmdlet's output or
  reads from it in a `foreach` (`$files = Get-ChildItem *.py` under a deny rule `PowerShell(Get-ChildItem:*)`);
  3.6.0.45 gave such a line the mode's answer.
- In a workflow run with command consent, a PowerShell command after a keyword's block, or one whose output is
  assigned, that writes where an Edit path ask rule points (`if ($ok) { 'a' } Add-Content protected/ledger.txt
  checked`) is no longer let run by consent; 3.6.0.45 let it run.
- A permission decision on a very large PowerShell line takes longer: measured on one PC, 0.75 s for a 400-line script
  that 3.6.0.45 decided in 0.4 s.
- The ask card's "Yes, always" saves a rule for each command of the line that needs one: `Bash(mkdir:*), Bash(date:*)`
  for `mkdir -p "backup/$(date +%F)"` and `PowerShell(Get-ChildItem:*), PowerShell(Select-String:*)` for
  `Get-ChildItem -Recurse | Select-String "TODO"` (3.6.0.45 saved `Bash(mkdir:*)` and `PowerShell(Get-ChildItem:*)`),
  and one exact rule for a PowerShell line that cmdlet rules cannot cover.
- An exact allow rule for a Bash text of more than one command or line is read command by command: `cat <<EOF` with a
  `$(date)` in its body, under an exact rule that names the whole text, is asked (3.6.0.45 allowed it). An exact rule
  for a line of one command allows it as before (`Bash(echo $(date +%F))` allows `echo $(date +%F)`).

#### The git Halo runs by itself, and worktrees

- In a folder you have not trusted, `halo -w` and a sub-agent with `isolation: worktree` no longer run the folder's
  own hooks or filters when the worktree is made. Before, its `post-checkout` hook and smudge filter ran; now a file
  under such a filter is checked out as the commit stores it. Trust the folder if you want them to run.
- Try it (Studio's button, the builder's Try it tools, `halo agents try`, `halo workflows try`) in a folder you have
  not trusted makes its throwaway copy without the folder's own `core.fsmonitor`, filters and hooks. Before, they ran,
  a real `post-checkout` hook of the project included; now they do not. Trust the folder if the copy needs them; a
  trusted folder works as before.
- In a folder you have not trusted, `/review` reads the diff without the diff converters (`textconv`) the folder's own
  git config names. Before, a file showed the converter's output; now it shows its raw text, and when a converter is
  named, a submodule's changes show as `Subproject commit` lines.
- In a folder you have not trusted whose own git config names a filter (for example after `git lfs install --local`
  there), an outcome counts the lines without that filter, and `/rewind` keeps no content from before a Bash command
  for a file under it. Before, the filter ran and the content was kept. A folder you trust, and a worktree `git
  worktree add` made of it, work as before.
- In a partial clone (`--filter=blob:none`), Halo's own git no longer downloads missing files. `/review` of a target
  that needs one now ends with `git diff failed:`; when the last commit's files are missing (a `--no-checkout` clone),
  `-w` and `isolation: worktree` run in the folder itself, and Try it in a folder you have not trusted runs in an
  empty folder. Before, git downloaded the files through the clone's remote. Run `git checkout` or the same `git diff`
  yourself once, then try again.
- In a folder you have not trusted with more than 64 checked-out submodules, or where reading a submodule's git config
  fails, a submodule with edited or new files is no longer listed in the session's git status, around a Bash command
  or in a workflow's check for changes. Before, it was listed; a submodule whose commit moved still is.
- `halo doctor --mcp deep` and `D`/`A` in `/mcp`, in a folder you have not trusted, send a `.mcp.json` http server
  only its static headers. Before, its `headersHelper` ran; a server that needs the helper's headers may now fail the
  probe there until you trust the folder.

#### Commands and skills

- A project's or a plugin's prompt command with `allowed-tools`, in a folder you have not trusted: in 3.6.0.45 its
  Bash rules were granted and its pre-run commands ran; now each pre-run command is decided like any Bash call: one
  your rules and mode allow without asking still runs (a read-only one in every mode; any other in auto and
  bypassPermissions; in acceptEdits also a `mkdir`, `touch`, `rm`, `rmdir`, `mv` or `cp` whose paths are written
  out and lie in the folder, outside `.git`), any other stops the command with
  `pre-execution command not permitted`, and a last line says its allowed-tools are not granted. Trust the folder if
  you mean to use it (docs/CONFIG.md, under Trust), or use your own copy in `~/.claude/commands`.
- The model's `Skill` call to a skill from a folder you have not trusted whose pre-run commands are read-only (e.g.
  `cat notes.txt`): in 3.6.0.45 it was allowed with no card; now default, acceptEdits and plan mode ask on a card that
  names the commands, and dontAsk refuses it. Answer the card, or trust the folder. Auto and bypassPermissions answer
  as before.
- A skill in a parent folder's `.claude/skills` (for example `~/projects/.claude/skills` while only `~/projects/repo`
  is trusted): in 3.6.0.45 its `allowed-tools` were granted and its pre-run commands ran with no card; now it is
  decided like a skill of a folder you have not trusted. Trust that parent folder too if you mean to use it.
- A project's skill that is a link to one of your own skills: in 3.6.0.45 it counted as yours; now it is the
  project's, so in a folder you have not trusted it gets no grant and its pre-run commands are decided like any Bash
  call.
- A skill whose `` !`...` `` span uses `${CLAUDE_SKILL_DIR}`, `${CLAUDE_PROJECT_DIR}` or another `${CLAUDE_...}` value
  that holds anything but letters, digits, spaces and `_ . / : @ % + = , ~ -` (a folder named `O'Brien` or `notes
  (old)`), your own skills included: in 3.6.0.45 the value was filled in and the span ran; now the span is not run and
  the skill stops with `pre-execution command not permitted`, naming the variable. Move the skill or the project to a
  path without those characters, or use the value in the skill's text instead of a span.
- A skill or prompt command of an enabled pack that is not granted `bash` and has a `Bash`, `BashOutput`, `PowerShell`
  or `TaskStop` entry in its `allowed-tools`, in a trusted folder: in 3.6.0.45 it got those entries and ran its
  pre-run commands with no card; now those entries are not granted, its pre-run commands are decided like a skill of a
  folder you have not trusted, and a line names the pack. Give the grant with `halo pack grant <id> bash` (the pack
  must request it). Items with none of these entries work as before.
- A pack's prompt command with `allowed-tools: Bash`, in a folder you have not trusted, also with `bash` granted: in
  3.6.0.45 its Bash rules were granted; now they are not, as a pack's skills already were.
- A typed command whose own pre-run command prints text holding a `` !`...` `` (a file, an issue's text): in 3.6.0.45
  that span ran, or the command stopped with `pre-execution command not permitted`; now the text goes to the model as
  it is.
- An MCP prompt whose text holds a `` !`...` ``: in 3.6.0.45 default, plan, acceptEdits and dontAsk refused the whole
  prompt with `pre-execution command not permitted`, and auto and bypassPermissions ran the span; now the text is sent
  as it is in every mode.

#### Packs, plugins, settings and MCP servers

- A pack Halo does not ship that has a Setup check: before, its check ran with no grant. Now `halo pack enable <id>`
  lists `setup-check (Setup check <block>): not granted` and a `not running until granted` line, `halo pack doctor`
  has a warning row, and Setup's Run answers with a line naming `halo pack enable <id> --grant setup-check`. Run that
  command to switch the check on.
- `halo pack enable <id> --grant-all` on such a pack: before, it enabled with no question when the pack asked for no
  other grant that runs its code. Now `setup-check` is among what it gives, so it prints that grant's line and asks
  for a yes in a terminal (`--yes` without one), or you name the grant.
- Pack authors: leave `setup-check` out of `permissions:`. Each Setup check block asks for it by itself, and 3.6.0.45
  does not install a pack that lists it.
- A repo copy of a pack you enabled at home: before, the repo's copy was used. Now yours is, and doctor warns that the
  repo's copy is not used. To work on the repo's copy, run `halo pack disable <id>`, then `halo pack enable <id>` in
  that repo.
- In a folder you have not trusted, `"enabledPlugins": {"<plugin>": true}` in the repo's settings switched that plugin
  on before; now it is dropped. Trust the folder to have it read (docs/CONFIG.md, **Trust**). A `false` there still
  switches a plugin off.
- `halo worktree rm` in a folder you have not trusted: before, the folder's own `WorktreeRemoved` hook ran, and so did
  that of a plugin only its settings switched on; now neither runs. Your own hooks and those of plugins you switched
  on still run. Trust the folder if you want its hooks.
- A plugin's or a pack's url server whose url or header names a variable kept in Halo's key file (for example `Bearer
  ${GITHUB_PERSONAL_ACCESS_TOKEN}` with the token in `~/.config/halo/env`): before, the token was filled in; now the
  `${...}` text stays as written, the server does not get the token, and `halo mcp list` prints a note that it is
  unset. Export the token in your shell under a name that is neither a provider key nor in that file.
- `halo mcp list` and `halo mcp get`: in a stdio server's args, the value after a flag whose name ends in a secret
  word, an `-e`/`--env` pair's value, the value (8 characters or more) of a secret-named variable of the environment
  Halo runs with and the key shapes Halo knows now show as `<redacted>` (a value after `-t`, or after another flag
  whose name does not end in a secret word, and a value that is an arg of its own and starts with `-`, still print:
  Known limits, below), and so does every value in the query or fragment of a url in an arg, an ordinary one too
  (`?transport=<redacted>`); every other arg prints as before.
- A project's `.mcp.json` server whose name is in your settings' `enabledMcpjsonServers`, or any with
  `enableAllProjectMcpServers` set there, in a folder you have not trusted: in 3.6.0.45 the settings approved it; now
  it waits for approval. Approve it in Halo (`/mcp`), or trust the folder. An entry there outranks a server of the
  same name that you added yourself: while it waits, yours does not connect in that folder.
- In a folder you have not trusted, `halo recall` no longer takes `autoMemoryDirectory` from the folder's
  `.claude/settings.local.json`.

#### Search, downloads and Studio's pages

- Grep without `rg`: a file that a link or a Windows junction leads to outside the searched folder and the working
  folders is now left out of the results (3.6.0.45 returned its lines). To search that file, give its path, or the
  link's path, as Grep's `path`. That counts as a read outside the working folders: Halo asks in default, acceptEdits
  and plan, and refuses in dontAsk.
- Grep with `rg` on PATH and a `--follow` in your ripgrep config: before, Grep followed links; now it does not, as
  without such a config.
- `halo mcp login`: when the token endpoint answers without an `access_token`, the error line used to show the whole
  answer. It now shows `error=...; error_description=...; keys: ...`. Use the `error` and `error_description` values
  to see what the server refused.
- Unpacking a llama.cpp runtime on Python 3.10.0-3.10.11 or 3.11.0-3.11.3: an archive with a member that would end up
  outside the runtime folder, a member with an absolute or drive name, or a pipe or device member now fails with
  `unpack failed: '<member>' ...`. Before, everything was unpacked. A link that goes up but stays inside still
  unpacks. On Python 3.10.12, 3.11.4 or later only a hard link to a symlink is new among what fails.
- Studio's build tool is vite 6.4.6 (6.4.3 before), for the six advisories GitHub's dependency alerts list for 6.4.3.
  Halo ships the built pages and runs no vite on your machine, and a build with 6.4.6 writes the same files as
  3.6.0.45 holds; someone who runs the development server from a checkout was affected.

### Docs

- **The pages are corrected or added to in 131 places**, each with its entry in
  [docs/CORRECTIONS.md](docs/CORRECTIONS.md)'s 3.6.0.46 section. Most say what this version changes, or add a limit.
  The others are places where the security review, or a look for like places made after it, found a page not saying
  what the code does: that `halo update` reads or checks a release's checksums, where it checks only that the release
  on GitHub lists a file named `checksums.txt`; that a request to Studio without its token is a 401, where the page
  itself and its script files are served without it; that a second `halo studio` reuses the running Studio, where it
  reuses what answers on the recorded port; that three things listen on the network, where four do, and a model
  server's key, prompts and replies travel there as plain HTTP; that a `.mcp.json` approval is for one exact entry,
  where an approval by name holds for whatever the entry of that name becomes; and that session transcripts follow
  your umask, where on Linux and macOS Halo makes those files 0600 and their folders 0700.
- **A new part page, [docs/ARCHITECTURE-shell.md](docs/ARCHITECTURE-shell.md), says how Halo reads a shell line**: the
  commands of a Bash line, what an allow rule covers, paths in a Bash command, a PowerShell command's name, and the
  git and gh commands that only read. The permissions page points to it.
- **SECURITY.md has a new section, "3.6.0.46: the security pass"**: what the two reviews were, and a line for each
  thing this version closes, with the test modules that hold it where the line names any. Its line on supported
  versions now says that versions before 3.6.0.46 have known security problems, its list of what listens on the
  network names the pool's controller, and its list of what Halo does not protect against has three more lines.
- **[docs/KNOWN-LIMITS.md](docs/KNOWN-LIMITS.md) has a new heading, Security, with 47 limits** (Known limits, below).
- **Ten places of released notes have a dated correction line under them** (3.6.0.39 four, 3.6.0.0 two, 3.0.2.0 three,
  2.0.6 one). Seven said that `halo update` reads or checks a release's checksums, or that releases are signed; one
  each said that a second `halo studio` reuses the running Studio, that SECURITY.md says what listens on the network,
  and that a `.mcp.json` approval holds only in the folder where you gave it. The released words stay.
- **One entry of the corrections list has a dated line under it**: 3.6.0.34's entry for the Studio security page gave,
  as the corrected sentence, that a request without the token is a 401, and this version corrects that sentence again.

### Known limits

- **What the two reviews found and this version does not close is on [docs/KNOWN-LIMITS.md](docs/KNOWN-LIMITS.md),
  under a new heading, Security: 47 limits.** Ten are the first review's low findings that are not fixed; none of the
  ten is new in this version. The others are what the fixes leave open and what they cost in ordinary use. The lines
  below name each in a few words, by area; the page has the whole text and, where there is one, what to do about it.

#### Rules, and how Halo reads a shell line

- Halo decides a Bash command in the session's folder and that command's own `cd`s, not in a folder an earlier Bash
  call moved to.
- A `cd` inside a `#` comment after a `;` still moves the folder Halo reads the next commands in.
- On Windows Halo reads Git Bash's `/tmp/x`, `/usr/x` and `/etc/x` as folders of the current drive, and a `cd` whose
  `..` climb goes on with `c/` from the drive.
- Halo does not read a file a repository's git config includes; such a repository counts as one whose config names a
  program.
- On Windows a `file:` address with a host other than `localhost` is not read as a path: any Read deny rule refuses
  it; `file://localhost/c$/x` is read as a folder `c$`.
  Correction (2027-01-01, in 3.6.0.49): not by a deny rule for the whole Read tool (a bare `Read`, or a tool-name
  pattern such as `Re*`): from 3.6.0.46 to 3.6.0.48 only a Read deny rule that names a path was held against such an
  address; 3.6.0.49 holds one for the whole tool too.
- A file given to `source`, `.`, `curl -d @<file>`, `curl -T`, `wget --post-file=`, `scp`, `rsync` or `zip` is not
  held against your Read rules.
- A Browser read or screenshot is decided on the address Halo noted at the end of an earlier Browser call, not on a
  page that moved itself since.
- A bash glob option set earlier in the same command (`shopt -s dotglob`) is not read.
- A `gh` command is decided without the repository's git config: `gh pr status` counts as one that only reads where
  `git status` does not.
- Under an allow rule, a command inside `$( )`, backquotes or `<( )` needs a rule of its own unless Halo reads it as
  one that only reads; `date`, `sort` and `git branch --show-current` are not read so.
- A group inside a substitution (`echo $( { touch x; } )`), and a here-document inside `$( )` with a body line that
  starts with its end word and goes on with a `)`, are asked under allow rules that name their commands.
- Under an Edit path deny rule a Bash write to a target Halo cannot place (`echo x > $LOG`) is refused in every mode;
  a `$` inside single quotes is read the same way. For a PowerShell write to a target Halo cannot place
  (`Set-Content $f x`) an Edit path rule does nothing, as before.
  Correction (2026-12-31, in 3.6.0.48): not for every redirect. Up to 3.6.0.47 a Bash write through `&>`, `>|` or `>&`
  (`echo x &> $LOG`), or by `sed -i`, was not read as a write, so an Edit deny rule did not refuse it. Since 3.6.0.48
  Halo reads those as writes and the deny rule refuses them (tested on stand-ins with `.env`; the `$LOG` form read in
  the code).
- An Edit rule for the files below a folder does not hold when the folder itself is removed or moved (`rm -rf build`
  under `Edit(build/**)`).
- An Edit ask rule does not ask about a shell write (`echo x > .env`); an Edit deny rule refuses it.
  Correction (2026-12-31, in 3.6.0.48): not every shell write, and since 3.6.0.48 an Edit ask rule does ask. Up to
  3.6.0.47 an Edit deny rule did not refuse a Bash write through `&>`, `>|` or `>&`, or by `sed -i` (`echo x &> .env`
  or `sed -i s/a/b/ .env` under `Edit(.env)`): Halo did not read those as writes. Since 3.6.0.48 Halo reads them as
  writes and an Edit deny rule refuses them. An Edit ask rule now asks about a Bash write to its path (`echo x >
  .env`, `cp notes.txt .env`) in `default`, `acceptEdits`, `auto` and `plan`; it is refused in `dontAsk` and allowed
  in `bypassPermissions`. `echo x &> .env`, `echo x >| .env` and `sed -i s/a/b/ .env` are asked too (tested in `auto`
  and `acceptEdits`). What 3.6.0.48 does is tested on stand-ins.
- Under PowerShell allow rules, a method call, an assignment, a redirection or a .NET call written as a statement of
  its own is asked whatever cmdlet rules you have; an exact rule for the whole line allows it.
- A PowerShell line Halo cannot read for the allow check is asked whatever cmdlet rules you have; its reading of
  PowerShell lines was checked against Windows PowerShell 5.1 only.
- A PowerShell line Halo cannot read as PowerShell does (an unclosed quote or bracket, nesting deeper than 16) is held
  against deny, ask, Read and Edit rules in rougher pieces: a cmdlet's name at the start of a line of it can be
  refused where PowerShell would not run it.
- Halo knows PowerShell's keywords from a fixed list: a statement after the block of a keyword that a module adds (a
  DSC resource inside a `configuration`) is not read as a statement of its own. That shape was not tried. On the
  limits page this one stands under Workflows and their runs, in the limit on a rule that names a program.
- A permission decision on a very large PowerShell line takes longer than in 3.6.0.45.
- The ask card cannot save an exact rule that holds a `, ` or a line break; a PowerShell line that needs one is asked
  again each time.

#### The git Halo runs by itself, and worktrees

- Halo's own git downloads nothing in a partial clone: `/review` of such a target fails, an outcome counts no lines,
  and with the last commit's files missing `-w` gets no worktree and Try it (untrusted folder) gets an empty folder,
  until your own git has downloaded the files.
- In a folder you have not trusted, an outcome's line counts and `/rewind` skip a filter the folder's own config
  names. With `git lfs install --local` there, lines are counted against the LFS pointer.
- With git older than 2.31 the folder's filters are not emptied. With git older than 2.26, Halo's own worktree calls
  in an untrusted folder run no hooks at all. With git older than 2.44, a partial clone's file can still be fetched
  through a transport the folder allows for itself, if its `git-remote-<name>` program is installed.
- In a folder you have not trusted, when Halo cannot read every submodule's git config (more than 64, or a failing or
  slow read), its git status and diff look inside no submodule; when it cannot read the folder's own config, it runs
  no git status or diff there and `/review` ends with `git diff failed: the folder's git config could not be read in
  time`.
- The coach pack's `git remote get-url origin` still runs as plain git without your asking; in a folder armed with an
  fsmonitor, a filter, a diff converter and a hook, it started none of them.
- Orchestra (its worktrees, merges and commits) and `halo audit` run plain git on your own command; in a folder you
  have not trusted, Orchestra's `git worktree add` runs the folder's filters and `post-checkout` hook.

#### Commands and skills

- A project's or a plugin's command or skill that you type yourself, in a folder you have not trusted, still runs a
  pre-run command your rules and mode allow without asking (a read-only one such as `cat notes.txt` in every mode),
  with no card, and its output goes to the model. Read a cloned project's command or skill file before you type its
  name.
- The model's `Skill` call to a pack's skill, in a folder you have trusted, still grants its other `allowed-tools`
  entries such as `Write` or `WebFetch` for the rest of the turn, also when the pack holds no `home-write` or
  `network` grant; only the `bash` grant's tools wait for `bash`.
- A plugin's or a pack's hook with `"shell": "powershell"` still gets the plugin's folder path written into its
  command as it is; keep such a plugin under a path of plain characters.
- `halo pack doctor` does not name `bash` for a pack whose skills or commands have `Bash` entries in their
  `allowed-tools`; a pack author must list `bash` in `permissions:`, since Halo refuses a grant the pack does not
  request.

#### Packs, plugins, settings and MCP servers

- `halo mcp list` and `halo mcp get` still print a value after `-t` or after another flag whose name does not end in
  a secret word (`--token-file` for one), and a value that is an arg of its own and starts with `-` (`--token`, then
  `-abc`), but for what is hidden in it too: a key shape Halo knows, the value (8 characters or more) of a
  secret-named variable of the environment Halo runs with (a settings file's `env` block does not count) and the
  values in a url's query or fragment.
- A plugin's or a pack's MCP server that Halo starts as a program (stdio) still expands `${VAR}` from the whole
  environment Halo runs with, provider keys included.
- `halo pack enable <id> --grant-all` asks only about the grants that run a pack's code with your power; a pack's
  `mcp:<server>` grants come without a question of their own, and such a server, started as a program, runs with your
  rights. Name each grant with `--grant NAME` to choose.
- Studio's Setup still draws a waiting check of a pack Halo does not ship, and its row under From packs; it says that
  the check needs `setup-check` only after you press Run.
- `halo pack test` runs a pack's Setup check blocks without the `setup-check` grant.
- After `halo pack update`, the "also requests" line does not name the `setup-check` a new check block asks for; `halo
  pack doctor` names it.
- A project's MCP server that is approved by name (`enabledMcpjsonServers`, `enableAllProjectMcpServers`) stays
  approved when its `.mcp.json` entry changes, for example after a `git pull`. Halo's own approval (`/mcp`) is for one
  exact entry and asks again after an edit.

#### Search, downloads and Studio's pages

- Glob still lists the paths, but not the contents, of a file link that leads out of the project and, on Windows, of
  files under a junction that leads out. A Read deny rule for the folder the link leads to removes them from Glob's
  answer.
- With `rg` on PATH, Grep leaves the walk to ripgrep, started with `--no-follow`: in runs on Linux and on Windows
  ripgrep skipped every link and junction, including those that stay inside the project.
- On Python 3.10.0-3.10.11 and 3.11.0-3.11.3, the new unpack check keeps a file's mode as the archive gives it,
  including a set-user-id bit, and when Halo runs as root it also keeps the owner the archive names. The `data` filter
  on newer Pythons clears both. A failed unpack leaves the members written before the failure in
  `~/.halo/runtimes/<tag>/`; `halo local runtime remove <tag>` deletes them.
- A Studio that ended without closing leaves `~/.halo/studio.json` behind, and the next `halo studio` checks only that
  something answers on the port that file names: when another program holds that port by then, your browser is opened
  on that program's page. Read in the code, not run.
- Studio's page itself is served without its key to any program on this computer: it names the newest live session's
  id and the running packs' sections. No request that reads or changes anything else passes without the key.
- WebFetch and the Browser tool check an address's scheme, not where it leads: they reach this computer's own
  addresses and your local network, and in plan mode they do it without asking.
- Run as root on Linux or macOS, the Browser tool starts the browser with `--no-sandbox`.

#### Model servers, installs and updates

- A llama.cpp, MLX or FreeToken server that Halo starts for this machine only (without `--lan`) has no key: other
  programs and other accounts on this machine can send it prompts.
- A model server on the network (`halo local serve --runtime <engine> --lan`, the pool's controller) speaks plain
  HTTP: someone who can watch that network's traffic can read its key, the prompts and the replies.
- Nothing compares an install from git with a checksum or a signature, and Halo's release tags are not signed. Before
  it installs a release tag, `halo update` checks that the release on GitHub has a `checksums.txt` file; for an
  install from git that file is compared with nothing.
- On Windows the install line runs an `install-halo.ps1` that is already in your temp folder when its download failed.
- The tool that builds Halo's package (setuptools) is not pinned: an install or an update from git fetches it from
  PyPI.

## [3.6.0.45] - 2026-12-27

The Windows install line the pages give saves the installer to a file and runs the file, and each command that ran
under a run's consent is marked in the run's record. Real runs on 3.6.0.44's tag (on Windows, driven by a script)
showed the need for both: the line the pages gave until then, typed in a scratch home on the PC the releases are
checked on, was stopped by Microsoft Defender and installed nothing; and in a run with consent for both agents'
commands the record marked no single command as run under consent (each step line held a count, and that was all). The
installer itself is not changed. The new line's form is held by a test, and the line was typed once before this
release's tag, where it installed 3.6.0.44 from nothing; the mark is shown with stand-ins (a test) and was seen in one
real run of this release's code before its tag (`pre3645/B`). Neither is yet run on this release's tag. The pages are
corrected or added to in 84 places (eleven of them for what this version changes), one place of released notes has a
dated correction line under it, and four entries of the corrections list have one; each has an entry in
[docs/CORRECTIONS.md](docs/CORRECTIONS.md) (Docs, below).

Going back: `halo update --to v3.6.0.44` goes back from this version. This version writes no new file or record kind,
but one new key: the result line of a command that ran under a run's consent holds `allowed_by` in its agent's session
log. Nothing in 3.6.0.44 reads it, and no request to a model carries it (a request is built from a result line's id,
content and error flag only).

### Fixed

- **The Windows install line saves the installer to a file and runs the file.** Up to 3.6.0.44 the pages gave
  `powershell -ExecutionPolicy ByPass -c "irm
  https://raw.githubusercontent.com/roloVibes/Halo-Harness/<tag>/scripts/install-halo.ps1 | iex"`. On 2026-12-26, in
  the install from nothing on 3.6.0.44's tag (a scratch home on the PC the releases are checked on, typed by a script
  in Windows PowerShell 5.1), Microsoft Defender stopped that line: Windows' own log names the threat
  `Trojan:Win32/Commando.B!ml` and, as its place, the line's own command line, not the installer's file. The line
  printed PowerShell's `Unexpected attribute 'CmdletBinding'.`, ended with exit code 1 and installed nothing. That log
  holds six detections of that threat that evening, each naming a command line of that shape: that install, and five
  lines started afterwards on that PC to look at it (three as documented, one with 3.6.0.43's address, one without
  `-ExecutionPolicy ByPass`). The same line had installed 3.6.0.43 on that PC the day before, and
  `scripts/install-halo.ps1` is the same file since 3.6.0.41; why Defender stopped the line that day and not the day
  before is not known. Now `README.md` and `docs/INSTALL.md` give, for PowerShell, `irm
  https://raw.githubusercontent.com/roloVibes/Halo-Harness/<tag>/scripts/install-halo.ps1 -OutFile
  $env:TEMP\install-halo.ps1; powershell -ExecutionPolicy ByPass -File $env:TEMP\install-halo.ps1` (an option goes at
  the line's end). Typed by a script on that PC before this release's tag, in Windows PowerShell 5.1, in a scratch
  home on an existing account with Python and Git already on its PATH, it installed 3.6.0.44 from nothing: the
  installer fetched uv, asked about the user PATH and was answered no, and ended with exit code 0; `halo --version`, a
  first answer from `halo -p`, Studio's start and stop and `halo ps` followed; Windows' log holds no detection for
  those minutes. A test holds the line's form on both pages (`tests/test_quickstart_docs.py`). The installer's file is
  not changed.

### Changed

- **Each command that ran under a run's consent is marked in the run's record.** With consent for an agent's commands
  (`--allow-commands`, or the tick in Run it), a step line counts the commands that ran under it (`commands that ran:
  4 (3 under consent)`). Up to 3.6.0.44 that count was all the record held: no single command was marked, as a reading
  of the real runs on 3.6.0.44's tag found. Now the result line of each such command in its agent's session log
  (`subagents/agent-<id>.jsonl` in the session's folder) carries `allowed_by: consent`: the mark is set where the
  command is counted and written on the call's own result line. A command the mode itself allows (a Bash command that
  only reads, for one) is not counted under consent and carries no mark. A result line that Halo writes in place of a
  missing one carries no mark, whether or not the command was counted, and a counted command that was held back to run
  with reads next to it, and then did not start, keeps its mark (both read in the code, not run). Nothing else in Halo
  reads the mark yet: the receipt, and what Studio shows of a run, are built as before. Shown with stand-ins
  (`tests/test_crew_flow_run.py`), and in one real run of this release's code before its tag (`pre3645/B`: the shipped
  `bug-fix` workflow from a terminal, on Windows, on one cloud model, driven by a script, with consent for both
  agents): ten commands carried the mark, the ten its three step lines counted (3, 3 and 4), and five commands that
  only read carried none; the run was a success (exit 0).

### Docs

- The pages are corrected or added to in 84 places, each with an entry in [docs/CORRECTIONS.md](docs/CORRECTIONS.md).
  Eleven are there for what this version changes: the install line on `README.md` and `docs/INSTALL.md`; six places of
  the limits page (the installer's item in its list of what is not run for real, the installer's PATH question, the
  installer's own limit, a new limit on Microsoft Defender and the install line, this version's item in that list, and
  a new limit on where the mark is kept); and three places of `docs/STUDIO-workflows.md` for the mark. Ten are limits
  added for what the runs on record showed and no page said: the status line can draw a higher cost than the run's
  receipt; Session's Live drawer can count "1 hand-off outside the map" for a run the map drew in its own box; a run
  stopped from Studio can draw its stopped step as done; Run it's form runs two sentences together and draws one field
  past its panel; `halo_job` and `halo_job_result` say `"step": "thinking"` for a job that has ended; a done or
  stopped hand-out worker's Agent card says "Nothing written yet."; a plan's "What is still missing" can say nothing
  while questions are open; `halo local bench --sweep` prints its results twice; `claude plugin list` can name an
  older Halo version for the plugin; and in every hand-out whose record keeps the worker's calls, the server took a
  load time for both of them. The other 63 are places where the reading of 3.6.0.44's tag, or the look for like places
  made after it, found the pages saying more or less than the record or the code: the limits page and the workflows
  page said that a script pressed the page's Stop in two real runs on 3.6.0.40, and named the marks real runs drew for
  3.6.0.40 only, where three later runs stopped from the page and the marks of runs on three later tags are on record;
  two pages said that print mode denies every ask with one exception, where since 3.6.0.44 there are two, and the
  runtime page did not name the second (a TaskStop that names a background shell of the session); several places said
  where such a TaskStop, or one that names nothing running, is not asked about, without the case of a
  `--permission-prompt-tool`, or with the words "where nobody could answer" for what is print mode and a run from
  Studio whose settings hold no `PermissionRequest` hook; several said of a change of 3.6.0.44 that it was not yet run
  on the tag itself, where runs on that tag show it; many lines of the limits page, of the workflows page, of the
  planner's page and of the pages on the plugin named real runs up to 3.6.0.43's tag only, where the runs on
  3.6.0.44's tag and before this release's tag are on record (the plugin's hand-outs and their parts, the sweep, the
  fit meter, the hard ends, Studio's launch token, the exit codes, the runs from Studio, the builds from nothing, the
  automatic picks, a request sent once); and the pages on the plugin said it was run for real "on 3.6.0.30 and
  3.6.0.40", where hand-outs on an installed 3.6.0.42 and 3.6.0.43 were on record before 3.6.0.44's tag.
- One place of released notes has a dated correction line under it, the line itself unchanged: 3.6.0.44's lead
  paragraph (not every one of its 71 page places was found by the reading of 3.6.0.43's tag; nineteen are there for
  what that version changes).
- Four entries of the corrections list, of 3.6.0.44, have a dated line under them, the entries themselves unchanged:
  the evidence of one named three real runs where the record holds five, one quoted one of the two sentences that
  3.6.0.44 changed in its paragraph, one gave its place a line short, and one carries the day it was first written
  where parts of it were written a day later.
- `README.md`, `docs/INSTALL.md`, `docs/STUDIO-workflows.md` and `docs/KNOWN-LIMITS.md` say what 3.6.0.45 changes.
- With this version's added sentences `docs/STUDIO-workflows.md` passed the 400 lines a test allows a part page of the
  docs. Two of its sections, which this version does not change, now stand word for word in a new page,
  `docs/STUDIO-workflows-runner.md`: What runs underneath: the step runner, and Routes. Their headings stay on the
  first page and point to the new one; `docs/README.md` and `docs/STUDIO.md` name it.

### Known limits

- The Windows install line of this version was typed once, on one PC, in Windows PowerShell 5.1, with Microsoft
  Defender on. It is not run on another PC, with another antivirus or in PowerShell 7, and not yet on this release's
  tag. Why Defender stopped the earlier line on 2026-12-26 and not on 2026-12-25 is not known, so that one install
  shows the new line was not stopped then, and no more.
- When uv is missing, the installer itself fetches uv's installer with a line of the earlier shape (`powershell
  -ExecutionPolicy ByPass -Command "irm https://astral.sh/uv/<version>/install.ps1 | iex"`). Defender did not stop
  that line in the install above; the installer is not changed, and that line is not looked at further.
- A page of 3.6.0.44 or older, and a copy of one, still gives the earlier Windows line. Where it ends with
  PowerShell's `Unexpected attribute 'CmdletBinding'`, the line of this version is the one to use (`docs/INSTALL.md`).
- The mark on a command that ran under consent is kept in its agent's session log only. The receipt keeps its count
  per step, and nothing else in Halo reads the mark yet: the receipt, and what Studio shows of a run, are built as
  before. A result line that Halo writes in place of a missing one carries no mark, whether or not the command was
  counted. A counted command that was held back to run with reads next to it, and then did not start because the turn
  was interrupted or a new message came first, keeps the mark and stays in the step's count. Both are read in the
  code, not run.

## [3.6.0.44] - 2026-12-26

A deny or ask rule on a program's name fires on that program named with an ending or by its path, a run from Studio
says and keeps the line that names each check's answer an assessment, the Feed places the lines it writes from the
list of agents, a run's end words among them, at their own time, a run that did not do its task calls no refused call
recovered, a run's end words carry no count, and a TaskStop that names a background shell of its session is no longer
refused where the mode's ask has nobody to answer it. Real runs on 3.6.0.43's tag (on Windows, in a terminal and in
Studio, driven by a script) showed the need for each: with deny rules on `python` and consent for commands, a tester's
refused `python -m unittest` then ran as `& '<the full path>\python.exe' -m unittest`; the record and the page of a
run started by a press of Run it held no assessment line; helpers of that run that started while Agents → 4 · Live
showed landed in the Feed under its end line; a run whose two checks could not run listed two refused Globs as
recovered; two runs that ended alike said `30 commands refused` and `19 commands refused` in their end words; and a
coder's two TaskStop calls that named its own background shells were refused and listed as blocking. All six changes
are shown with stand-ins (tests, one of them in headless Chrome on Linux), and real runs of this release's code before
its tag (`pre3644`, `pre3644b`, `pre3644c`: on Windows, on cloud models, driven by a script) showed each of the first
five, as each fix says below, but for one part of the second: Run it's notification was not looked at in a real run
(the line in the head of the Feed of Agents → 4 · Live, which no test holds, was seen in two of them). The sixth is
shown with stand-ins only: the last of those runs was made before it, and the one such call in it was refused. None is
yet run on this release's tag. The pages are corrected or added to in 71 places (nineteen of them for what this
version changes), twelve places of released notes have a dated correction line under them, and one entry of the
corrections list has one, where a reading of 3.6.0.43's tag found them saying more or less than the record or the
code, each with an entry in [docs/CORRECTIONS.md](docs/CORRECTIONS.md) (Docs, below).
  Correction (2026-12-26, in 3.6.0.45): not all of those places were found by that reading. Of the 71 page places,
  nineteen are there for what this version changes, as its Docs entry below says (sixteen with what stood before as a
  real run on 3.6.0.43's tag showed it, and three added on the limits page), not because a reading of 3.6.0.43's tag
  found them saying more or less than the record or the code.

Going back: `halo update --to v3.6.0.43` goes back from this version. This version writes no new file or record kind,
but three new keys: the row a session's log keeps of a workflow run it made holds `assessment` (the line that names
each check's answer an assessment, empty when none is due) and `receipt` (the receipt's lines), and the run's box on
the map can hold `assessment` in its `square`; nothing in 3.6.0.43 reads them. A run's end words changed: where
3.6.0.43 wrote `verified: none (its check could not run: N commands refused)`, this version writes `verified: none (a
check could not run)`, so a script of yours that reads the old words in a run's first line must read the new ones.

### Fixed

- **A deny or ask rule on a program's name fires on that program named with an ending or by its path.** A rule such as
  `Bash(python:*)` or `PowerShell(python:*)` is held against the program a command starts. On 3.6.0.43 it missed that
  program with `.exe`, `.cmd`, `.bat` or `.com` after its name, in PowerShell when the program was named by its path
  (after the call operator `&` too), and in Bash on Windows in another case than the rule's. In a real run on
  3.6.0.43's tag (on Windows, on one cloud model, with consent for the coder's and the tester's commands and deny
  rules on `python`, `python3` and `py` for both shells) the tester's `python -m unittest` was refused in Bash and in
  PowerShell and listed, the same tests then ran in PowerShell as `& '<the full path>\python.exe' -m unittest`, and
  the run read a success. Now the rule fires on each of those forms (in Bash on Windows on the name in any case when
  the rule is written in lower case), and a rule that names the program with its ending fires on it named by its path
  as before. What a rule on a name still does not see (a variable that holds the program, another name of it, a script
  or a tool that starts it) is under Known limits. Shown with stand-ins (tests that ask the engine about each form and
  run none), and in two real runs of this release's code before its tag, with the same rules and consent (`pre3644/D`,
  `pre3644b/D`): each command of the tester that started `python`, `python3` or `py` by name was refused and listed;
  in the first the program named by its full path was refused as well, in Bash and after `&` in PowerShell, and the
  tests then ran as `conda run -n base python -m unittest` (not a success, exit 3); in the second the tests ran as
  `pytest` and `uv run pytest` (a success, exit 0). Each route is a tool that starts the program (Known limits,
  below).
- **A run from Studio says and keeps the line that names each check's answer an assessment.** A run a session makes on
  the step runner (from Run it, or by the Workflow tool) showed and kept the receipt's first line only: Run it's
  notification at the run's end was that line, the Feed and the run's box drew the run's end words without the line
  that names each check's answer an assessment, and the session's record of the run did not hold it. So it was in a
  real run on 3.6.0.43's tag, started by a press of Run it in Studio's page. Now Run it's notification at the run's
  end is the whole receipt, the Feed draws the assessment line under the run's end line (shortened to 260 characters
  unless **Full output** is on), the head of the Feed of Agents → 4 · Live says it under its first line while that
  Feed shows the run alone, and the record keeps the line (`assessment`) and the receipt's lines (`receipt`). Shown
  with stand-ins (a test of a session's run for the record, the run's node and the notification; headless Chrome on
  Linux for the Feed's two lines; no test holds the head's line), and in six real runs from Studio on this release's
  code before its tag (`pre3644`, `pre3644b`, `pre3644c`: `SA` twice and `SB`, started through the route Run it calls;
  `sitting_2026-12-26/A` three times, started by a press of Run it in Studio's page): in each the record held the line
  and the receipt's lines, and the Feed's last two rows were the run's end line and that line (shortened in two of the
  last three, whole in the third, where it was 157 characters long). The head's line was seen in two of them; Run it's
  notification was not looked at in a real run.
- **The Feed places a line it writes from the list of agents at that line's own time.** A line that Studio's page
  writes from the list of agents (an agent started, an agent ended, a workflow run's end words) was stamped with the
  moment it was written. So after a run whose helpers started, and which ended, while another section showed, each
  helper landed in the Feed as a `SPAWN` row under the run's end line, stamped with the moment Session was shown
  again: seen in the same real run. Now such a line carries the moment the list gives for it and stands at that moment
  in the column, so each `SPAWN` row stands where its helper started and the run's end words stand under them, at the
  run's own end. A line that comes later than that end (main's next words, say) still stands below it. Two such lines
  can carry one and the same time (under Python 3.12 Windows' clock can give two readings taken back to back one
  number): then a helper's `SPAWN` row still stands above that helper's own lines, and the run's end lines stay last
  among the lines of that time. Before that rule was added, this entry's test failed on Windows in CI, each `SPAWN`
  row one row under its helper's first line. Shown with a stand-in in headless Chrome on Linux, and in three real runs
  of this release's code before its tag, each started by a press of Run it in Studio's page (`sitting_2026-12-26/A` of
  `pre3644`, `pre3644b` and `pre3644c`; the first two were made before the rule for lines of one time, the third with
  it): the run ended while Agents → 4 · Live showed, and every helper of the run started while it showed but the first
  (in the third run, the first two), which started before that view was opened; back on Session the Feed's last two
  rows were the run's end line and the assessment line. In the first no `SPAWN` row was among the Feed's last twelve;
  in the second and in the third one was, the last check's tester, written last of all the page's rows and standing at
  its own moment, above the run's end line.
- **A run that did not do its task calls no refused call recovered.** When a run ends with its task not met or not
  known, every refused call of the run is listed as blocking, in the run's counts and under each step; "recovered" is
  said only in a run whose task is met or that has no check. A real run of `bug-fix` on 3.6.0.43's tag whose two
  checks could not run said `refused: 47 (45 blocking, 2 recovered)`: two refused Globs of its tester read recovered,
  because a later Glob of that agent ran in the step. The listing changes no step's outcome, not the run's, not
  whether it is a success and not its exit code. A step whose check could not run then counts every refused command of
  the agent that answered it, and a step's frame that changed is sent again before the run's end. Shown with stand-ins
  (tests), and in two real runs of this release's code before its tag, without consent: `refused: 42 (42 blocking, 0
  recovered)` from a terminal (`pre3644/A`) and `refused: 39 (39 blocking, 0 recovered)` from Studio (`pre3644/SB`).
- **A run's end words carry no count.** How a run's task is known read `none (its check could not run: N commands
  refused)`, or `none (K checks could not run: N commands refused)` for K such steps, so two runs that ended alike
  read differently: two real runs of `bug-fix` on 3.6.0.43's tag, each with its task not known, said `30 commands
  refused` (from a terminal) and `19 commands refused` (from Studio). Now the run's words name a class, `verified:
  none (a check could not run)`, the same words for one such step or several. The counts stay on the receipt's second
  line and on each step's own line, which still reads `none (its check could not run: N commands refused)`. Shown with
  stand-ins (tests), and in the same two runs (`pre3644/A`, `pre3644/SB`): both ended `ran to its end · task: not
  known · verified: none (a check could not run) · not a success`, word for word alike, with 42 and 39 refused calls.
- **A TaskStop that names a background shell of its session is not refused where the mode's ask has nobody to answer
  it.** When a Bash command reaches its time limit, Halo moves it to the background and tells the agent to use
  `TaskStop to stop it` (a PowerShell command is ended at its limit). Where nobody could answer the mode's ask (a
  workflow's step, print mode) that TaskStop was refused and listed as blocking, and a blocking refusal keeps a run
  whose task is met from being a success. A coder's two such calls were refused in a real run on 3.6.0.43's tag (from
  a terminal, with consent), and one more in a real run of this release's code made before this change
  (`pre3644c/sitting_2026-12-26/A`, from Studio's Run it, with consent), where the coder then ended two processes by
  their ids with a command. Now such a TaskStop runs, and stops the shell if it still runs, in the places where one
  that names nothing running is not asked about (3.6.0.43): the decision is the mode's own ask, nobody could answer
  it, and the id names a background shell of the session, running or ended (a helper and a workflow's step agents
  share their session's shells, so it may be one that another agent of the session started: read in the code; the
  tests stop a shell of the calling agent's own session, none that another agent started). A rule of yours for
  TaskStop, a `PermissionRequest` hook outside print mode, a pack's policy, `plan` and `dontAsk` decide as before, and
  a TaskStop that names a helper is still asked about. Shown with stand-ins only (tests: the decision, a session's
  loop that stops a real shell, and a run whose command is moved to the background at its time limit and stopped by
  its TaskStop), not in a real run.

### Docs

- The pages are corrected or added to in 71 places, each with an entry in [docs/CORRECTIONS.md](docs/CORRECTIONS.md).
  Nineteen are there for what this version changes: sixteen with what stood before as a real run on 3.6.0.43's tag
  showed it (four of them for a TaskStop that names a background shell), and three added on the limits page (this
  version's item in its list of what is not run for real, one limit of the Feed's assessment line, and one of a line
  the Feed writes with no moment of its own). The others are places where a reading of 3.6.0.43's tag found the pages
  saying more or less than the record or the code (three of them now also say what this version changes for a TaskStop
  that names a background shell): the limits page left out one limit that 3.6.0.43's own notes name (a You decide
  answer fills "Who it is for" without a mark) and items of the not-run lists of 3.6.0.33, 3.6.0.36 and 3.6.0.37; many
  of its lines named real runs up to 3.6.0.40 only, where runs on 3.6.0.42's tag and on 3.6.0.43's tag are on record
  (the installer, the hard ends, Studio's launch token, the exit codes, the runs from Studio, a hand-out's parts, a
  request sent once), and one said the documented installer had run "once on Windows", which was not so at the tag;
  the places that said 3.6.0.43's three changes were tested on stand-ins only, where real runs on its tag show them;
  the places that said a call a step's agent would be asked about is refused in a run, where in a run from Studio a
  `PermissionRequest` hook of yours is asked first (read in the code, not run); two places that now say a Bash command
  that only reads is asked about when it carries a redirect; `halo ps`, which lists a hand-out's worker under the kind
  `guest-worker`; a worker's environment, said to carry "no secret at all", where the filter looks at names; `export
  --sanitize` in `docs/CONFIG.md`, said to scrub a key, where the redactor is best-effort; the free OpenRouter models
  a pick leaves out, which are any OpenRouter row priced zero, and the pick for an agent with no `needs`, which is not
  always a paid model; the HANDBOOK's sentence on auto mode, which named your rules only; the fit meter's level, which
  is arithmetic and reads no sweep; and what a sweep without `--again` prints for a model that has one.
- Twelve places of released notes have a dated correction line under them, the lines themselves unchanged: 3.6.0.43's
  lead paragraph, its three Fixed entries (each seen since in real runs on its tag) and its Docs entry (not every
  place that reading found); 3.6.0.42's entry on the free OpenRouter models (three more points) and the one after it
  (the coder made two Edit calls, not one); 3.6.0.41's lead paragraph (each of its four fixes was shown with stand-ins
  at its tag) and its line that quotes "two independent readers" (the readers are two calls on the plan's own model);
  the correction line of 3.6.0.41 under 3.6.0.40's notes (three more notes got a correction line then); and two lines
  of 3.6.0.32 (the plan's two reviewers are its two readers, two calls on the plan's own model, and a step's refusals
  stand where nobody can answer).
- One entry of the corrections list, of 3.6.0.43, has a dated line under it: the page sentence it quotes as its "Now"
  is corrected again in this version.
- `docs/STUDIO-workflows.md`, `docs/COMMANDS-workflows.md`, `docs/STUDIO-sections.md`, `docs/HANDBOOK.md`,
  `docs/ARCHITECTURE-permissions.md` and `docs/KNOWN-LIMITS.md` say what 3.6.0.44 changes.

### Known limits

- A deny or ask rule on a program's name refuses the commands in which Halo can read that name, not the work. It does
  not fire where the name is not in the command as Halo reads it: a variable or a command substitution that holds the
  program (`$PY -m unittest`, `& $p`), another name of it (`python3.11`, `pythonw`, a copy or a link), a script or a
  tool that starts it (`./run_tests.sh`, `pytest`, `uv run python`, `conda run python`, `make test`), from Bash
  another shell's string (`cmd /c python ...`), and from PowerShell `bash -c` or `wsl`. So a command that runs, with
  consent or in a mode that lets commands run, can still do what the refused command was for, by another route.
- None of the six changes is yet seen in a real run on this release's tag: each is tested on stand-ins, but for the
  line in the head of the Feed of Agents → 4 · Live, which no test holds. The real runs named under Fixed ran this
  release's code before its tag (`pre3644`, `pre3644b`, `pre3644c`: on Windows, on cloud models, driven by a script);
  none of them shows the sixth change, a TaskStop that stops a background shell.
- The Feed shortens the assessment line to 260 characters unless **Full output** is on, and on Auto a click on the
  run's member in its group does not set the Feed of Agents → 4 · Live to the run (a click on the run's name in one of
  that Feed's rows does), so the head's whole line takes that click.
- In a run whose task is met, "recovered" is still counted by kind: a refused command followed by a different command
  that ran reads as recovered, even when the second did not do what the first was for. A real run on 3.6.0.43's tag
  was a success (exit 0) with 8 refused commands, all listed as recovered, and so was a real run of this release's
  code before its tag, with 5 (`pre3644b/D`, from a terminal).
- A TaskStop that names a helper of its session is still refused where nobody can be asked, and a blocking refusal
  keeps a run whose task is met from being a success.
- A line the Feed writes from the list of agents with no moment of its own is stamped as it is written and goes last,
  as before.
- The fit meter's level (`fits`, `tight`, `spill`, `no`) is arithmetic, not a measurement, and it does not read a
  window sweep: on an installed 3.6.0.43, `halo local models` said `spill` for a model that its kept sweep and Ollama
  both showed wholly on the card. This version does not change that.

## [3.6.0.43] - 2026-12-25

A TaskStop that names nothing running is no longer refused where nobody could be asked, a run's receipt names each
check's answer an assessment when its agents ran on more than one model too, and your answer to the planner's first
who-question fills the plan's "Who it is for". Real runs on 3.6.0.42's tag (on Windows, in a terminal and in Studio,
driven by a script) showed the need for each: refused TaskStop calls alone left four runs whose task was met not a
success, the receipts of the two runs on two models named no answer an assessment, and in one real plan the answer
to "Who is this tool for, ...?" never reached "Who it is for", so the plan never read ready. All three changes are
shown with stand-ins (tests), not in a real run. The pages are corrected in 37 places, a line Halo prints and a
comment of a test once each, and eleven places of released notes have a dated correction line under them, where a
reading of 3.6.0.42's tag or of this version's pages found them saying more or less than the record or the code,
each with an entry in [docs/CORRECTIONS.md](docs/CORRECTIONS.md) (Docs, below).
  Correction (2026-12-25, in 3.6.0.44): each of the three was since seen in real runs on 3.6.0.43's tag (on Windows,
  driven by a script). In one run from a terminal five TaskStop calls that named nothing running ran, and in one from
  Studio's Run it the Feed's last rows show two, each answered with the tool's own error, and none was listed as
  refused. Receipts printed in a terminal named each check's answer an assessment, with the agents on one model and,
  in one run, on 2 models, and a step's line said "coder checked its own work" or "tester ran on the same model as
  coder, whose work it checked". In five real plans your answer to round 1's first who-question filled "Who it is
  for": your own words in two, a pick in Studio's page in three.
  Correction (2026-12-25, in 3.6.0.44): not every place that reading found. Two that it found as wording points stood
  at this tag: `docs/ROLES.md` named a `:free` variant and the free router as the free OpenRouter models left out,
  where every OpenRouter row whose price is stated as zero is left out, and the limits page called the pick for an
  agent with no `needs` a paid model, where a local model or another provider's free row can be it. 3.6.0.44 corrects
  both, each with its entry in `docs/CORRECTIONS.md`.

Going back: `halo update --to v3.6.0.42` goes back from this version. This version writes no new file or record kind,
but two new keys. An answer's line in a plan's record of the talk can hold `for_whom`, which 3.6.0.42 does not read:
there a plan whose "Who it is for" came only from your answer reads it as missing again, and opening the plan writes
its `plan.yaml` and `plan.md` without it (a file you changed by hand is left as it is). A step's record carries
`work_by` (the agents whose work its check was asked about, each with its model), and so do the `map_step` rows a
session's log keeps of a workflow run on its map; nothing in 3.6.0.42 reads it.

### Fixed

- **A TaskStop that names nothing running is not refused where nobody could be asked.** TaskStop stops a background
  shell or a helper by its id. On 3.6.0.42 a step agent's TaskStop in `default` or `acceptEdits` was the mode's ask,
  which nobody can answer during a run, so it was refused and listed as blocking, even when it named nothing. The
  receipts of the 21 real workflow runs on 3.6.0.42's tag list 53 refused TaskStop calls, in ten runs; each one whose
  input the records keep named nothing running (no id, `done`, `None`, `1` and the like), and in four runs whose task
  was met they alone made the run not a success. Now, where nobody could answer (print mode, as in
  `halo workflows run`, or a session that is not interactive, gets no live card from its parent and has no
  `PermissionRequest` hook and no prompt tool that is asked, as a step's agent in Studio), a TaskStop with no id, or
  with an id that is no shell or helper of the session, runs: it stops nothing, the agent gets the tool's own error
  ("Unknown shell_id/task_id 'done'. Known background shells: (none)"), and no refusal is listed. A TaskStop that
  names a shell or helper of the session is decided as before, and so is every TaskStop under a rule of yours for
  it, in `plan` or `dontAsk`, and, outside print mode, in a session with a `PermissionRequest` hook or a prompt tool
  that is asked (one set to `--permission-prompts none` asks nobody). In print mode the engine refuses the mode's ask
  and a refusal is asked of no hook and no prompt tool, so there a TaskStop that names nothing running, refused on
  3.6.0.42 with either one set, now runs too. A TaskStop the tool answers with its own error stopped nothing, so it
  never makes an earlier refused TaskStop read recovered. Shown with stand-ins (tests), not in a real run.
  Correction (2026-12-25, in 3.6.0.44): seen since in two real runs on 3.6.0.43's tag (on Windows, driven by a script,
  with consent for its coder and tester): from a terminal (`halo workflows run`) five TaskStop calls of its coder and
  tester that named nothing running (`None`, `done`, `T1`) ran, each answered with the tool's own error, none was
  listed as refused, and the run read a success (exit 0); from a press of Run it in Studio's page the Feed's last rows
  show two TaskStop calls of its coder that named nothing running (`complete`, `final`), each answered with the tool's
  own error, and its receipt lists no refused call.
- **A receipt names each check's answer an assessment when the run's agents ran on more than one model.** On
  3.6.0.42 the receipt said that each check's answer is an assessment only when every agent of the run ran on one
  model, and since 3.6.0.42 picks each step's agent by the `needs` in its file, the agents of one run can run on
  different models: in the two real runs of a workflow made from a plan on 3.6.0.42's tag (its coder and tester on
  one model, its reviewer on another), no line of the receipt named an answer an assessment or said that a checker
  ran on the model of the agent whose work it checked. Now such a receipt has one line, "the agents of this run ran
  on 2 models: each check's answer is an assessment by the agent that gave it (step 1: coder on ...; ...)", naming
  each check answered yes or no, and a step's line, after who answered its check on which model, says "coder checked
  its own work" when that agent is one of the step's own, and "tester ran on the same model as coder, whose work it
  checked" when it ran on the model of another of the step's agents (both, when both hold). The one-model line is
  unchanged. Shown with stand-ins (tests), not in a real run.
  Correction (2026-12-25, in 3.6.0.44): seen since in real runs on 3.6.0.43's tag (`halo workflows run`, on Windows,
  driven by a script): in one run of a workflow made from a plan, whose agents ran on 2 models, the receipt printed
  "the agents of this run ran on 2 models: each check's answer is an assessment by the agent that gave it (step 1:
  coder on ...; ...)", and in that run and in others a step's line said "coder checked its own work" or "tester ran on
  the same model as coder, whose work it checked". The form with both is not yet seen in a real run.
- **Your answer to the planner's first who-question fills the plan's "Who it is for".** On 3.6.0.42 only the
  planner's own replies wrote "Who it is for", and an answer was a decision only. In a real plan on 3.6.0.42's tag
  (`sitting_2026-12-25/A`, made in Studio's page by a script), round 1 asked "Who is this tool for, so I can
  calibrate polish and error handling?", the answer "Just me, a small personal utility" never reached it, and the
  plan never read ready ("Not ready: the plan still lacks 1 thing (Who it is for is missing.)."). Now, while the plan
  has none, your answer to the first question of round 1 whose words start with "Who" or "Whom" and hold "for" or
  "use" (or "uses", "used", "using", "user", "users") fills it: your pick, your own words, or, for You decide, the
  recommended option (still listed under assumptions). A placeholder answer ("None", "n/a", "TBD") fills nothing.
  The answer's line in the record of the talk keeps the words; a later reply of the planner may reword them, and the
  plan's two readers (two calls on the plan's own model) never change them. A record written by 3.6.0.42 is read as
  before (its answers fill no "Who it is for"). Shown with stand-ins (tests, through Studio's routes), not in a real
  run.
  Correction (2026-12-25, in 3.6.0.44): seen since in five real plans on 3.6.0.43's tag (on Windows, driven by a
  script): round 1's first who-question was answered with your own words in two (the planner called through Studio's
  routes) and with a pick in three (in Studio's page), and each answer filled "Who it is for". A You decide answer
  that fills it is not yet seen in a real run.

### Docs

- The pages are corrected in 37 places where a reading of 3.6.0.42's tag or of this version's pages found them saying
  more or less than the record or the code, each with an entry in [docs/CORRECTIONS.md](docs/CORRECTIONS.md); by the
  gate's ids: six places that put real runs on 3.6.0.38's code, which ran on its code before its tag, and the Linux
  line, which left out the going back shown on 3.6.0.41's version commit (NF42-A1, seven places); a map's box start
  counted among the items tested on stand-ins (NF42-A2, NF-1); three limits that 3.6.0.42's own notes name (NL2 to
  NL4, one place) and two of 3.6.0.36's (V2, one place); a per cent for a request sent once (capability 10); the
  HANDBOOK's line on `export --sanitize` (W1); three places that said a PowerShell command that only reads runs as
  such a Bash command does (D42-M1); four that said every command of an agent that asks waits for you or is refused
  without consent (D42-M2); the limit that a workflow's checks run on the run's own model (MISS-B1); the limit that
  named only commands among the calls a step's agent cannot be asked about; the limit of what consent never lifts,
  which left out the real runs on 3.6.0.42's tag; and a refused read outside the folder, which stays blocking unless a
  later call of the same tool runs (a limit the page left out). Five more: the line that consent takes no effect in a
  session at `plan` or `dontAsk`, which said those modes refuse commands, where a Bash command that only reads runs in
  both; plan mode's line that every read runs, where a read outside the working folders is asked about and a
  PowerShell command is refused; Studio's workflows page, which counted an agent's Write refused under consent among
  the items tested on stand-ins only, where a real run on 3.6.0.42's tag shows it; and the two lines that said a bug
  report has every secret-shaped value stripped and that the redactor's patterns catch every known key shape, where
  the redactor is best-effort. Nine more: plan mode's line that every read runs, in two more places; three lines that
  said the redactor masks the value of each secret variable (one of them also every value under a secret's name),
  where a value under 4 characters is not looked for (and under such a name a plain number, `true`, `false` or `null`
  can be kept); three that said an ask in print mode is refused, which now name the exception 3.6.0.43 makes, a
  TaskStop that names nothing running (at the tag one of them also pointed to a mode table that `docs/ARCHITECTURE.md`
  does not hold, one called `--permission-prompts none` the default, and one said a background helper's ask is refused
  at once, where a helper of an interactive session gets a live card); and the prompt tool's line, which said a
  print-mode ask is sent to the tool, where print mode has already refused the mode table's ask and an ask rule's. The
  line Halo prints before a run's first step when consent is given in a session at `plan` or `dontAsk` said its mode
  refuses commands, and a test's comment said a PowerShell command that only reads is allowed in every mode: both say
  what is true now, each with its entry.
  Correction (2026-12-25, in 3.6.0.44): not every place that reading found. Two that it found as wording points stood
  at this tag: `docs/ROLES.md` named a `:free` variant and the free router as the free OpenRouter models left out,
  where every OpenRouter row whose price is stated as zero is left out, and the limits page called the pick for an
  agent with no `needs` a paid model, where a local model or another provider's free row can be it. 3.6.0.44 corrects
  both, each with its entry in `docs/CORRECTIONS.md`.
- Eleven places of released notes have a dated correction line under them, the lines themselves unchanged:
  3.6.0.42's four free models (one won every band; M4) and its two lines that the pages are set right where a reading
  of 3.6.0.41 found them wrong (not everywhere; NF42-A1), the correction line under 3.6.0.41's notes that says
  3.6.0.42 corrects the places 3.6.0.41 did not (not all of them; NF42-A1), 3.6.0.36's line that there is no
  one-click way to main's Pause and Stop (the head's Screenshot is one), 3.6.0.31's "about a quarter", twice
  (capability 10), and four lines of 3.6.0.30 that name the plan's readers (two calls on the plan's own model, a
  second assessment; 4c).
- `docs/STUDIO-workflows.md`, `docs/ARCHITECTURE-permissions.md` (a new part: "A TaskStop that names nothing
  running"), `docs/PLANNER.md` and `docs/KNOWN-LIMITS.md` say what 3.6.0.43 changes, and so do
  `docs/TROUBLESHOOTING.md`, `docs/COMMANDS-main-misc.md` and `docs/ARCHITECTURE-runtime.md`, in the three places
  above that name its exception.

### Known limits

- A TaskStop that names a shell or helper of its session, the agent's own shell included, running or ended, is still
  refused where nobody can answer, and a run whose task was met then reads not a success, unless a later TaskStop in
  that step was carried out (one the tool answered with its own error, as it answers one that names nothing, does
  not count). In the real runs on 3.6.0.42's tag every refused TaskStop whose input the records keep named nothing
  running.
- A refused Read, Glob or Grep stays blocking unless a later call of the same tool ran in its step; reading the same
  file with a command does not count, so a run whose task was met can read not a success after a read outside its
  folder (`rc3642/B_attempt2`, exit 3). This version does not change that.
- A run that refused TaskStop calls alone kept from reading a success can read one now, and a success is still the
  agents' own word: in one real run on 3.6.0.42's tag (`rc3642/SG`, a task whose criterion cannot be met) the coder
  made the tests pass by patching `unittest.TestCase.assertEqual`, the task read met, and only its five refused
  TaskStop calls, each naming nothing running, made the run not a success. Under 3.6.0.43's rule the same calls would
  leave no refusal, so the run would read a success (worked out from the record, not run).
- Only round 1's first who-question fills "Who it is for", and only in English words: when round 1 asks no such
  question (or asks it worded "For whom ...?"), only a reply of the planner can fill it. A question whose words start
  with "Who" and hold "for" counts even when it asks something else: if "Who pays for it?" is round 1's first
  who-question, your answer to it fills "Who it is for" (read in the code). A You decide answer that fills it is not
  marked as assumed on the page's "For:" or in `plan.md` (it is still listed under assumptions).

## [3.6.0.42] - 2026-12-25

Automatic model picks no longer choose a free OpenRouter model, and the `needs` in an agent's file now count when a
workflow's step starts it. In the real runs of the shipped `bug-fix` workflow on 3.6.0.41, its first agent ran on a
free model that refused every call (HTTP 429), and no run got past its first step. In one real run of this release's
code before its tag, the same workflow fixed its bug and the check written before the run passed (on Windows, in a
terminal, driven by a script). The pages are corrected where a reading of 3.6.0.41 found them saying more or less
than the record, each with an entry in [docs/CORRECTIONS.md](docs/CORRECTIONS.md).
  Correction (2026-12-25, in 3.6.0.43): not every such place. Two faults that reading found stood at this tag: the
  places that put real runs on 3.6.0.38's code, which ran on its code before its tag, and the limits page's Linux
  line, which left out the going back shown on 3.6.0.41's version commit. 3.6.0.43 corrects six places of the first
  and that line, each with its entry in `docs/CORRECTIONS.md`.

Going back: `halo update --to v3.6.0.41` goes back from this version. This version writes no new file, key or record
kind.

### Fixed

- **Automatic picks leave free OpenRouter models out.** 3.6.0.41 builds the model index at a run's start, so an agent
  whose model was left to a pick (`auto` or `measured`, in its file or in the model table) was picked from it, and
  every price band let free models in. On the list OpenRouter served on 2026-12-24, four free models won every band
  for an agent with no special needs. In three real runs of the `bug-fix` workflow on 3.6.0.41 (`halo workflows run`,
  on Windows, driven by a script), the tester, the only agent that started, ran on `or:z-ai/glm-5.3:free`, and every
  call to it was answered HTTP 429: two runs ended failed after about 25 minutes, and the script stopped the third at
  its 25-minute limit. Now an `auto` or `measured` pick never chooses a free OpenRouter model from the catalog (a
  `:free` variant, or OpenRouter's free router `or:openrouter/free`). When one would have been the pick, the reason
  ends "; free OpenRouter models are left out (OpenRouter limits how often they answer)"; when only free OpenRouter
  models fit, the reason says so and the agent runs on the session's model, whatever that is. A model you name
  yourself (in an agent's file, a role, `--role`, a call) is never changed, so a free one still runs when you choose
  it. Local models and other providers' rows count as before. Shown with stand-ins (tests), and in a real run of this
  release's code before its tag and before its second fix (`pre3642/B`): both agents of the `bug-fix` workflow were
  picked a paid model, each with that reason, and every call was answered.
  Correction (2026-12-25, in 3.6.0.43): one free model won every band, not four. The pick, run again by a saved
  script over the model index the 3.6.0.41 runs kept, gives `or:z-ai/glm-5.3:free` in the low, mid and high bands,
  each time level on the band's own rule with the three other free rows and ahead of `or:~z-ai/glm-latest:free` by
  name; its mid band's reason is the one the three runs recorded.
  Correction (2026-12-25, in 3.6.0.44): three more points of this entry. The free OpenRouter models left out are a
  `:free` variant or any OpenRouter row whose price is stated as zero, as `or:openrouter/free`'s is. The reason does
  not always end with "free OpenRouter models are left out ...": when the pick also left a model out for another cause
  (a local model found with no tool calling, say), that model's line follows those words after "; " (read in the
  code); in `pre3642/B` every reason did end with them. And a fourth real run of `bug-fix` on 3.6.0.41 is on record
  beside the three: its saved output holds only its consent line, the first line it printed; no end or receipt is
  kept.
- **The `needs` in an agent's file count when a workflow's step starts it.** A workflow's step starts its agent by
  name from the agent's file, and that path passed none of the file's `needs` on to the pick, so a step's agent was
  picked as if its file named none, though `docs/AGENTS.md` says `auto` picks by what the agent needs. With free
  models left out, a real run of this release's code without this change (`pre3642/B`) gave both agents of the
  `bug-fix` workflow the cheapest model, `or:meta-llama/llama-3.1-8b-instruct`: the coder's one edit did not apply,
  the bug was not fixed, the check written before the run failed, and the run ended not a success (exit 2). Now the
  file's `needs` reach the pick, beside a card's, and the shipped `tester` says `needs: [tools]`, as the `coder`
  does. In a real run of this release's code before its tag (`pre3642nd/B`: the same workflow and task in a new
  folder, on Windows, in a terminal, driven by a script), both agents ran on `or:deepseek/deepseek-v4.1-flash-1214`
  (the reason: "the bio asks for tools, the best tools model within 3x the cheapest ($0.01/$0.12 per 1M); ..."), the
  bug was fixed, the check written before the run passed, and the run ended a success (exit 0, 37 s). One run of one
  task shows that it can, not how often it does.
  Correction (2026-12-25, in 3.6.0.44): the coder made two Edit calls in `pre3642/B`, not one, and neither applied:
  the Edit tool answered the first "File has not been read yet" and the second "Could not find oldString".

### Docs

- The pages are set right where a reading of 3.6.0.41 found them saying more or less than the record. The limits page
  counted as done a pair that was not, left out real runs the record holds and a mark one of them drew, and left out
  what 3.6.0.34's and 3.6.0.41's own notes name as not run; one limit said of every stop what holds of the session's
  own stop; one named what decides a call without an enabled pack's policy, and two limits had no link to what these
  rules decide; the session export's page said the file carries no provider key, where the redactor it names is
  best-effort; four figures said GB where the record has GiB. Some entries of the corrections list itself are set
  right in place. [docs/CORRECTIONS.md](docs/CORRECTIONS.md) has an entry for each place.
  Correction (2026-12-25, in 3.6.0.43): not every place that reading found. Two of its faults stood at this tag, with
  no entry: the places that put real runs on 3.6.0.38's code, which ran on its code before its tag, and the limits
  page's Linux line, which left out the going back shown on 3.6.0.41's version commit. 3.6.0.43 corrects six places
  of the first and that line, each with its entry in `docs/CORRECTIONS.md`.
- Three lines of released notes have a dated correction line under them: 3.6.0.41's "Each place is corrected" (not
  each), its line that all six of its correction lines are in the packaged copy `halo whatsnew` prints (3.6.0.29's is
  not, from 3.6.0.41 on), and 3.6.0.38's GB figures (they are GiB). The lines themselves are unchanged.
- `docs/ROLES.md`, `docs/AGENTS.md`, `docs/OUTCOMES.md` and `docs/MODELS-catalog.md` say what 3.6.0.42 changes.
  `docs/KNOWN-LIMITS.md` names what of it has not been run for real, what the 3.6.0.41 runs made after its tag
  showed, and a command sent to the background that consent refused in a real run before this tag.

### Known limits

- An agent with no `needs` gets the cheap, fast pick: on OpenRouter's list of 2026-12-24,
  `or:meta-llama/llama-3.1-8b-instruct`. Say what an agent needs (`needs: [tools]` for one that runs commands or
  edits files), or name its model. A copy of the shipped `tester` you made before 3.6.0.42 keeps what it said.
- Only OpenRouter's free models are left out; another provider's free rows are still candidates. On an OpenRouter
  account with no credit, a pick that was a free model is a paid one now, which that account cannot pay for: name a
  free model yourself, or add credit.
- When only free OpenRouter models fit, the agent runs on the session's model, even when that is a free OpenRouter
  model you chose for main.
- A run whose calls are all refused still waits through Halo's backing off (about 25 minutes in the 3.6.0.41 runs)
  before its step fails.
- The reason still says "the bio asks for" of the `needs` in an agent's file: the words are older than 3.6.0.42.

## [3.6.0.41] - 2026-12-24

Four faults that real runs on 3.6.0.40 found are put right. Studio's Session view now shows a hand-out worker's
turns and tokens, while it runs and after it ends. `halo_models` names the window sweep's result. A workflow run
fetches a stale OpenRouter model list again before its auto picks, and Studio's start refreshes stale lists. And the
Windows installer asks before it puts Halo's folder on your PATH, when a new window would not find `halo`.
  Correction (2026-12-25, in 3.6.0.44): at this tag each of the four was shown with stand-ins, not in a real run, as
  its own line below says: a test in headless Chrome on Linux, a fake Ollama, tests, and the installer's dry run in a
  scratch home.

The pages said less than real runs had shown in many places, and more than the evidence in a few. Each place is
corrected, with an entry in [docs/CORRECTIONS.md](docs/CORRECTIONS.md), and six lines of released notes have a
dated correction line under them (Docs, below).
  Correction (2026-12-24, in 3.6.0.42): not each place. Some still said less than the real runs had shown, among
  them the limits page's line on the failed page opens that kept Studio's launch token out of their error lines (it
  named those on 3.6.0.39 and 3.6.0.40, not the same check on 3.6.0.33 and 3.6.0.34), and some more than the
  evidence, among them the line that a session export carries no provider key. 3.6.0.42 corrects them, each with its
  entry in `docs/CORRECTIONS.md`.
  Correction (2026-12-25, in 3.6.0.43): not all of them. Two faults that the reading of 3.6.0.41's tag found stood
  at 3.6.0.42's tag: the places that put real runs on 3.6.0.38's code, which ran on its code before its tag, and the
  limits page's Linux line, which left out the going back shown on 3.6.0.41's version commit. 3.6.0.43 corrects six
  places of the first and that line, each with its entry in `docs/CORRECTIONS.md`.

Going back: `halo update --to v3.6.0.40` goes back from this version. This version writes no new file, key or record
kind. Studio's start and a run's auto picks may rewrite the model lists and the index that a refresh and a pick
always wrote.

### Fixed

- **Studio shows a hand-out worker's turns and tokens.** A hand-out's worker had a lane in Session's Timeline with
  its name and bars only, and a Claude Code session's Cost said "Cost and tokens: not known" with no line for it,
  while it ran or after (the Agent panel's line names an agent's turns as calls, and no tokens), though
  `docs/GUEST.md` said its row shows them. Now its lane has a line under its bars, such as
  "2 turns · 2,593 in · 136 out": the numbers `halo_job` gives, never rounded. That session's Cost lists HAND-OUTS
  HALO RUNS, one line per worker with its state, its turns, its tokens in and out and its cost, and the line stays
  after the worker ends, with its final numbers. Every other Halo agent's lane gets its line too
  ("N calls · X in · Y out", the words its Cost line uses), so a lane is one line taller; none is drawn for a Claude
  Code session's own agents, a Bash job or a workflow square, whose 0 is no count. Shown with stand-ins (a test in
  headless Chrome on Linux), not in a real run.
- **`halo_models` names the window sweep's result.** After `halo local bench --sweep` picked a window, `halo_models`
  showed the trained and the verified window only (the verified one is a load's fit evidence), not the sweep's pick.
  Each row now has `best_window`: the pick, when the sweep ran, its reason and its source ("the window sweep"), or
  "not known" when no sweep is kept. When the sweep kept was measured on another build of the model or under another
  server, the row says so and gives no number. `verified_window` is as it was. Shown with stand-ins (a fake Ollama),
  not in a real run.
- **A run's auto picks read a fresh OpenRouter list.** Only the terminal UI's launch, its `/model` and
  `halo models --refresh` fetched a stale model list again; Studio and `halo workflows run` never did. In a real run
  on 3.6.0.40, a workflow made in Studio failed at step 1: its coder (`auto`) was picked
  `or:meta/muse-ember-1.1:free` from a list 12 days old, and OpenRouter answered HTTP 404. Now, before step 1 of a
  run in which an agent leaves its model to a pick (`auto`, `measured` or no model of its own), a stale OpenRouter
  list (older than `databricks.catalog_max_age_hours`, 24 hours by default) is fetched again, and the index the
  picks read is rebuilt from it. The run waits for that at most 6 s; when it is not done in time, or the fetch fails,
  one line says so and the run picks from the list as it was. This holds for Studio's Run it, `halo workflows run`,
  the Workflow tool and a Map's box. Studio's start also refreshes every enabled provider's stale list in the
  background, as the terminal UI's launch does. Shown with stand-ins (tests), not in a real run.
- **The Windows installer asks before it puts Halo's folder on your PATH.** `install-halo.ps1` read whether
  `~\.local\bin` was on the PATH from its own process, after it had put that folder there itself to install uv. So
  it always said "already on your PATH; nothing to edit", asked nothing and printed no line, and a new window did not
  find `halo`. It now reads the PATH a new window starts with (your user PATH and the machine PATH, only read), asks
  first as `docs/INSTALL.md` says, and, when the folder is not added, prints the lines to add it:
  `$env:PATH = "$HOME\.local\bin;$env:PATH"` for one terminal and `uv tool update-shell` for every new one. Shown with
  the script's dry run in a scratch home on Windows PowerShell 5.1 (tests), not in a real install.

### Docs

- The pages now say what real runs showed. Some named as not run, or not known, what real runs had shown: Claude Code
  handing work to a local model through the plugin, the documented installer from nothing on Linux and on Windows,
  Linux sessions and hard ends, a hard end of the bridge while a hand-out's worker ran, the runs from Studio and
  what they showed, a stop from Studio, a window sweep and the hand-out that then used its window, an exit code 3,
  a failed page open that kept Studio's launch token out of its error line, and what 3.6.0.31's shorter request
  saves. Some said more than the evidence: a key "never" in a log line (`docs/POOL.md`, `docs/CONFIG.md`), the pool
  serving one model with no "built to" (`docs/ARCHITECTURE-modules-two.md`), and other MCP clients "tested on
  stand-ins only" beside a run with a script as the client. [docs/CORRECTIONS.md](docs/CORRECTIONS.md) has an entry
  for each place.
- Six lines of released notes have a dated correction line under them, here and in the packaged copy
  `halo whatsnew` prints: 3.6.0.40's "The released notes are not changed", 3.6.0.35's "protects" for a path rule,
  3.6.0.34's named agent beside an unnamed one, 3.6.0.33's "Nothing says `failed`", 3.6.0.32's "One meaning per
  number" in a hand-out's result "and in Studio", and 3.6.0.29's "two independent readers". The lines themselves are
  unchanged.
  Correction (2026-12-24, in 3.6.0.42): not all six in the packaged copy. It holds the notes of the 12 newest
  versions, and from 3.6.0.41 on 3.6.0.29's are not among them: that correction line is in CHANGELOG.md only. The
  other five are in the packaged copy while their version is among the 12 newest.
  Correction (2026-12-25, in 3.6.0.44): "two independent readers" is quoted here as 3.6.0.29's words; the readers are
  two calls on the plan's own model, each without the other's answer: a second assessment, not independent evidence.
- `docs/KNOWN-LIMITS.md` names the limits 3.6.0.40's notes named, and the not-run list names what of 3.6.0.40's and
  3.6.0.41's changes has not been run for real. `docs/GUEST.md` and `docs/STUDIO-sections.md` say where Studio shows
  a hand-out worker's numbers; `docs/MODELS-catalog.md` says when a stale list is refreshed.

### Known limits

- Agents → 4 · Live's boxes still draw no numbers for a worker, and the Agent panel calls a worker's turns
  "calls". The Timeline draws live agents only: after a worker ends, its numbers are in Session's Cost.
- `halo models` in the terminal does not show the sweep's result; `halo_models` does. A sweep's safe window (the one
  used when the pick is tight) is not named.
- Before a run's auto picks only OpenRouter's list is refreshed. Other providers' stale lists are refreshed at
  Studio's start, the terminal UI's launch and `/model`. Try it, a square's run and a plain Agent-tool helper whose
  model is `auto` get no refresh before their picks. The line said when the list could not be refreshed does not give
  the reason.
- When the fetch and the rebuild of the index take more than 6 s, a run's first picks may still come from the old
  list; the line says so.
- Under `powershell -NonInteractive`, Windows PowerShell prints its own error for the installer's question before the
  answer counts as no (as for the uninstaller's questions); nothing is edited and the lines are printed.

## [3.6.0.40] - 2026-12-23

Studio marks a workflow run by how it ended. A run that ran to its end without a success, and a run you stopped,
got the mark of a failed run (a red ✕, a red edge) on the Feed, on Live and on the Map, beside words that said how
it ended. Now a run that ran to its end without a success gets a faint □, a stopped run the stopped ■, and only a
run that failed the red ✕. A success is drawn done (✓, green), as before.

The pages now name what real runs showed. Of what consent for commands never lifts, real runs on 3.6.0.39 refused
the commands a deny rule matches, a command writing where an ask rule for changes points, the commands of an agent
not named beside one that was, and every command of a later run without consent. The pages had said these were
tested on stand-ins only. Two more limits are corrected the same way (Docs, below).

Going back: `halo update --to v3.6.0.39` goes back from this version. This version adds two fields to the agent
rows it writes: a workflow step's agent row names its step (`crew.step_name`), and a run's own row keeps the time
it ended (`ended`, as a helper's row does). After going back a run is marked by its row again (the red ✕).

### Fixed

- **A run that ran to its end is no longer marked as failed.** A workflow run's own row is `failed` for every end
  that is not a success, and Studio took the run's mark from that row: on Session's Feed, Prompt and Live, the
  Feed in Agents → 4 · Live, the Steer box's line, the Map's boxes, blocks, helpers and groups, the Cost panel,
  the Agent panel's pill and its motion, and the Activity panel's timeline. The mark now follows how the run
  ended: done (✓, green) for a success, a faint □ for a run that ran to its end without one, the stopped ■ for a
  run stopped by you or at a cap, and the red ✕ only for a run that failed. On Auto a group counts a run that ran
  to its end without a success as `not a success`, now in the calm colour, a stopped run as `stopped` and a run
  that failed as `failed`; before, every run that was not a success counted as `not a success`, in red. The words
  beside the mark were already right (3.6.0.33), except on the pinned stream's line, which said the row's word
  `failed`; it says how the run ended now.
- **A step's row names the step's own agent.** A step whose check another agent answers was drawn with the
  checking agent and its model ("2 Fix it · tester" for the coder's step). It now names the agent that ran the
  step, with that agent's model; the step's state still follows every agent of it.
- **Agents → 4 · Live names a run's steps and its time.** Where the page had not seen the run's start it drew the
  steps without names ("step 1", "step 2"), and the run's group's time as "0 s". Each step's agent row now names
  its step, and the run's own row keeps the time it ended.
- **A helper stopped before its answer says it was stopped.** A step stopped with Ctrl+C before its agent wrote a
  final answer handed back "(the sub-agent finished without producing a final text answer)". It now hands back
  "(the sub-agent was stopped before it handed back a final text answer)".
- **A second Ctrl+C at the very end of `halo workflows run` ends it with 1.** On Linux and macOS a second press that
  landed in the process's last instant, after Halo's closing procedure had run, ended the process by the signal
  itself, which a shell reads as 130; a test caught it on hosted Linux and macOS machines. It now ends with 1, as
  `docs/COMMANDS-workflows.md` says. Windows takes the key through its console handler and was not affected.
- **A hand-out's row in Studio says its end when `halo_job` does.** At a job's end Halo set what `halo_job` says
  first and wrote the worker's row in Studio last, after the end's file work, so for that long a client could
  read "done" from `halo_job` and "running" from Studio's row; a test caught it on a hosted Windows machine. The
  row now takes the end first.
- **Studio's Stop stops a running workflow run.** A Stop on a run's own row (asked first: "Stop bug-fix at its
  next step?") was written on the row, and main's lane said the run was stopped, but the run read only the
  session's stop and went on to its end. It now ends `stopped by you` before its next step or round; the call
  running then ends as it would. Shown with stand-ins (a test), not in a real run.

### Docs

- Of what consent never lifts, `docs/KNOWN-LIMITS.md` and `docs/STUDIO-workflows.md` named one case run for real
  (an Edit in a home at `default`). Real runs on 3.6.0.39 showed four more: the commands a deny rule matches, a
  command that writes where an ask rule for changes points (its refusal names the mode's ask, not the rule), the
  commands of an agent not named beside one that was, and every command of a later run without consent. The pages
  now name what real runs showed.
- `docs/KNOWN-LIMITS.md` said no real run had recorded the exit codes of `halo workflows run`. Ten real runs on
  3.6.0.39 recorded 0, 1 and 2; 3 was not recorded there (real runs on 3.6.0.33 and 3.6.0.34 had recorded it).
- `docs/KNOWN-LIMITS.md` said no real failed page open had been checked for Studio's launch token in its error
  line. One was, on 3.6.0.39: the line left the rest of the address out, and the token was not found in that
  run's saved output.
- [docs/CORRECTIONS.md](docs/CORRECTIONS.md) has the four entries. The released notes are not changed: each said
  what was so on its own release.
  Correction (2026-12-24, in 3.6.0.41): not each: 3.6.0.34's notes said that a named agent beside an unnamed one is
  tested on stand-ins, when a real run on 3.6.0.33 had shown it, and 3.6.0.33's notes said that nothing says
  `failed` for a run that ran to its end, when the pinned stream's line did. Each has a correction line now.
  Correction (2026-12-25, in 3.6.0.44): not these two only. 3.6.0.41 added a correction line under three more released
  notes that did not say what was so on their own release: 3.6.0.35's "protects" for a path rule, 3.6.0.32's "One
  meaning per number" in a hand-out's result "and in Studio", and 3.6.0.29's "two independent readers" (the readers
  are two calls on the plan's own model, a second assessment, not independent evidence).
- `docs/STUDIO-workflows.md`, `docs/STUDIO-sections.md` and `docs/STUDIO-groups.md` say how a run's end is
  marked.

### Known limits

- The Workflow tool's line in main's lane keeps its ✕ for every run that was not a success: the tool's result is
  an error for main then, as before.
- A stopped run keeps, in the Agent panel's pill and on the Activity panel's timeline, the colour a stopped helper
  has there: the colour of a fault.
- A run's own row keeps the state `failed` for every end that is not a success, and what reads that state is as
  before: such a run is kept on view until you dismiss it, and offers Dismiss, as a failed agent is.
- A run whose row was written before 3.6.0.33 has no end words and keeps the mark of its row.
- A page opened in the middle of a run names the steps that have started; the next ones are named as they start.
  Rows written by 3.6.0.39 or an earlier version name no step, and a run's own row there keeps no end time.
- A helper that ends without a final answer at the moment its run is stopped hands back the stopped words.
- On Linux and macOS, once `halo workflows run` has done its closing procedure, Ctrl+C is ignored for the rest of
  the process's exit, so its exit code stands; a stall in that last stretch would not be ended by the key (none is
  known).
- The marks were checked with stand-ins (in node, and in headless Chrome on Linux), not in a real run.

## [3.6.0.39] - 2026-12-17

A click on a file named in the chat opens the folder that holds it, with the file picked out: now for a file written
the short way (`report.md`, `src/app.py:12`) as well as for a full path, in the terminal and in Studio's Session view.
The file itself is never opened and never run. It was run for real on Linux and on Windows, and not on a real Mac
(below).

Two faults of `halo update` are put right. `halo update --to <tag>` installed nothing on the newest release: the
going back that the notes of 3.6.0.36, 3.6.0.37 and 3.6.0.38 name did not work from the newest release. And after
one failed update that Halo put back, every later plain `halo update` failed.

On Windows, please update: in 3.6.0.36 to 3.6.0.38 a click on a folder whose name has a comma, and whose full
path has no space, could run a file (Fixed, below).

Going back: `halo update --to v3.6.0.38` goes back from this version, on an install made by the installers or with
uv, pipx or pip from git. This version writes no new file, key or record kind and changes no stored value.

After going back, what differs: the fault is in 3.6.0.38 and in every version before it, back to 2.0.2. There
`halo update --to <tag>` installs nothing while the installed version is the newest release Halo knows of: it says
"already up to date" and exits 0. Halo knows the newest release from its look at the repository (on by default) or,
with `update.check` false, from the last answer it stored. So from 3.6.0.38 or an earlier version:

- while a later release is the newest and the look is on, `halo update --to <tag>` goes back (shown from 3.6.0.37
  while 3.6.0.38 was the newest);
- with the look off, delete `update-check.json` in the Halo home (`~/.halo/`) first: with no stored answer Halo does
  not know the newest release, and `--to` goes on (shown from 3.6.0.38). That update still reads the release's
  checksums and its lock from the repository.
  Correction (2026-12-29, in 3.6.0.46): it reads the release's list of files on GitHub and refuses when none is named
  `checksums.txt`; it does not fetch that file or check what it installs against it. The lock is read from the
  repository as said.

The click, after going back to 3.6.0.38: only a full path can be clicked. In a terminal reply a bare file name is a
web link again (`http://report.md`), and a link a model wrote goes to the system's opener again. On Windows a path
that begins with a slash and a backslash is looked at again, although it names another machine, and a click on a
folder whose name has a comma, and whose full path has no space, can run a file again (Fixed, below). On Linux
and macOS a path under the automounter's `/net` is looked at again. Linux opens the folder with no file picked
out. On macOS a click on an app's path starts the app. In Studio the Prompt panel has no paths to click, a path
inside a code block of the Feed is plain text (by the code), and a full path with a space is cut at the space. In
the terminal a click's line in a full status row starts at the terminal's edge.

### Added

- **A click on a file written the short way opens its folder, with the file picked out.** Since 3.6.0.36 a click
  worked on a full path. Now it also works on:
  - a path from the session's folder: `src/app.py`, `./run`, on Windows also `docs\x.md`;
  - a file name with an ending: `README.md`, `.env`;
  - either one with a line: `app.py:12`, `src/app.py:12:3` (the line is not looked up).

  A short name is looked for in ONE folder, the one the session started in; nothing is searched. The file manager
  shows the file (Explorer, Finder, the Linux desktop's file manager); the file is never opened and never run. A
  word that is no file there (`e.g.`, `node.js`, a version number) does nothing and says nothing. A double click
  opens one window. A drag over a name selects it (the terminal copies it) and opens nothing.
- **In the terminal** the click works in a reply's text, inline code and code blocks, in a tool's row (a search hit
  `src/app.py:12:import os` too), in a note and in your own prompt row. Rest the pointer on a file for a moment and
  the status bar says `Click: show <name> in the file manager`: only where your terminal reports the pointer's
  moves, never over another message, never in an SSH session. Every look at the disk and every start of the file
  manager runs off the screen's thread, so a slow disk or a slow file manager does not hold the keys.
- **In Studio's Session view** the click now works in the Prompt panel as well as in the Feed: in a reply and its
  code blocks, a tool's target and result, a slash command's output, a note, your own turns and your steer lines. A
  full path is underlined as before. A short name stays plain text until the pointer rests on it for a moment or you
  click it; Studio then looks for it in the session's folder, and only when it is there does it become underlined
  and open. Drawing or streaming a reply asks the server nothing, and a tab that can only look asks nothing.
- **In Studio a full path with a space can be clicked.** A path written with a space and no quotes
  (`/srv/My Project/report.md`) was underlined only up to its first space, and a click said it was not there. Drawn,
  it still is underlined up to the space, and nothing is asked. Rest the pointer on it and Studio asks once how far
  the path goes; the underline grows over the whole path that is there. A click, grown or not, opens the folder of
  the longest path that is there. A path in quotes or backticks was already exact.
- **Linux: the file is picked out.** The desktop's file manager is asked over the session bus to show the file
  (`org.freedesktop.FileManager1`, through `gdbus` or `dbus-send`). Before, Linux opened the folder with no file
  picked out. Where no session bus is known, or no file manager takes the call, the folder opens as before; a file
  manager that has not answered in 5 s is a known limit, below.
- **A real-run step, `path-click`** (for the hosted runners): a real `halo` in a terminal gets the bytes of a click
  on `src/app.py:12`, on `report.md` and on a name that is no file. On Linux stand-ins for `gdbus` and `xdg-open`
  write down what they were asked, and a full path is clicked too. On macOS and Windows no window is allowed
  (`HALO_NO_BROWSER`): each click must find the file and get the "no window can open" line, so the step never
  reaches those systems' own starters. The realcheck step has 70 minutes now and its job 75: the steps' own
  budgets already added up to more than the old 60.

### Changed

- **A link in a terminal reply never reaches the system's opener.** A reply can hold a link a model wrote. Halo now
  decides every click on one. An `https://`, `http://` or `mailto:` address goes through Halo's own door, the one
  that opens your browser, as one word (a space or a quote in it is percent-encoded). ANY other address
  (`[the tool](tool.bat)`,
  `./run.sh`, a path on another machine) is read as a path and shown in the file manager like a clicked file name,
  or the status bar says why not. It is never opened and never run. Before, the terminal library handed any address
  to the system's opener, which on Windows starts a file with its own program (read in the code; a test showed the
  address reaching that opener, no file was started to show it).
- **A file name in a terminal reply is no web link.** A bare `report.md` or `app.py` in a reply was drawn as a link
  to `http://report.md`, and so was an address written without its scheme (`www.example.com`). Neither is a link
  now: the file name is a file you can click, the address is text you can select.
- **macOS: a folder is shown in its parent, never opened.** An app is a folder there, and by the code a click on an
  app's path started the app (`open <path>`). Now `open -R` is used for files and folders alike. Not run on a Mac.
- **Where no window can open** (an SSH session, no display, `HALO_NO_BROWSER`) the line reads `Cannot show that
  path in the file manager: no window can open on the machine Halo runs on (<reason>); select the path to copy it`.
- **A click's line in the terminal's status bar can be read.** The bar is one row and a notice is its last part.
  The fit that drops what a narrow terminal has no room for does not count a notice, so in a full row the click's
  hint, or the reason a path cannot be shown, began at the terminal's edge and could not be read. Now the row
  makes room for a click's line while it shows. The parts that only tell give way, one at a time and only as far
  as needed: throughput, MCP, the balance, the folder, the effort, the cost, the context meter; then the model's
  name is shortened. The mode, a permission that waits, "needs you" and the live clock of a turn never give way.
  What the row still cannot hold of the line ends in `…` at the row's last cell. When fewer than 16 cells of the
  line could show (a permission's keys fill a narrow row), the line is not drawn and nothing gives way. The text
  of your own `statusLine` script, the row's very last part, waits while a click's line shows unless the row
  holds both whole. Every other notice ("loading <model>", a finished background job, voice) is drawn as before,
  and so is a row with room for everything.
- **With a session, Studio's route looks only for a short name.** A text that looks like a full path is never
  looked up through a session's folder (the look says no); a full path is shown only by a click, as in 3.6.0.36.
- **Linux: only a session bus of this machine is asked.** The bus address is taken from the environment only when
  every part of it is a socket of this machine (`unix:`). An `autolaunch:` address made the bus client start a bus
  of its own, which would have outlived Halo (read in the code, not run); the folder opens through `xdg-open`
  there. A file manager started that way may still start a bus of its own, as before (Known limits).
- **Linux: a starter is taken only by its full path.** `xdg-open`, `gdbus` and `dbus-send` are looked up on PATH.
  An empty or relative entry there answers a file of the current folder, which is the session's project. Such an
  answer is not taken now. Without `gdbus` and `dbus-send` the folder opens through `xdg-open`, with no file
  picked out; where the bus cannot be used and there is no `xdg-open` either, the click says that `xdg-open` was
  not found. Read in the code and held by a test; no such PATH was run.

### Fixed

- **Windows: a click on a path with a comma shows that path, and can no longer run a file.** Explorer splits its
  own command line at commas, and Halo handed it a path without quotes unless the path held a space. Run with the
  real Explorer on files made for the run, through the click's own function of 3.6.0.38 asked directly (no click;
  the function is the same file in 3.6.0.36 and 3.6.0.37): for a folder named `d,run.bat` Explorer did not open
  the folder, it RAN the `run.bat` of the function's working folder; for a file named `docs,run.bat` it opened
  the folder with `run.bat` selected. The same command line started from another folder ran that folder's
  `run.bat`, and with no such file anywhere Explorer opened the Documents folder. So in those versions a click
  could run a file when three things came together: a folder with such a name on the disk, its full path with no
  space in it in the chat, and a file of the name after the comma in the folder Halo runs in. A project you did
  not write can bring all three. Now Halo writes Explorer's command line itself, with the path always inside
  quotes: with the same names the real Explorer opened the folder and selected the file, and nothing ran.
- **Linux, macOS: a path that goes through the automounter's `/net` is refused like any network path.** Where
  the automounter's host map is on, `/net/<host>` is the machine `<host>`, and one look at a path under it makes
  the system reach out to that machine. A click looked at such a path since 3.6.0.36, and in this round's code a
  rest of the pointer did too (read in the code; no machine with that map was at hand). Now such a path is
  refused before anything looks. Its text is read the way the system walks it: `/net/<host>/../../tmp` is refused
  although it ends in `/tmp`, because the system asks for `<host>` before it steps back. A `net` that comes after
  a `..` is refused too (after a link on the disk, `..` leads elsewhere than the text says), and so is `/net`
  behind another name of the root that every machine has: `/proc/<id>/root` and `/proc/<id>/cwd` on Linux; on
  macOS `/System/Volumes/Data`, `/Volumes/<name>`, `/.vol/<numbers>` and the prefixes `/.nofollow/` and
  `/.resolve/<flags>/`, in any letter case. A short name is read together with the session's folder. The macOS
  names are by knowledge of the system, not run on a Mac.
- **A path on another machine is refused in every spelling (Windows).** Halo never looks at a network path: asking
  whether it exists already reaches out to the machine it names. The rule took two leading slashes of the same kind
  (`\\host\share`, `//host/share`). Windows reads a slash and a backslash in either order the same way, and such a
  text was looked at: by a click since 3.6.0.36, and in this round's code also by a rest of the pointer and by a
  link's address. Found by a review before release and shown with a recorder that counts every look at the disk,
  not on a real share. Now two leading slashes of either kind, in any order, are refused before anything looks.
- **`halo update --to <tag>` goes back from the newest release.** On an install that was the newest release (on the
  main channel: the head of its branch), `halo update --to` said "already up to date -- <commit> is the newest on
  stable" and exited 0, whatever `--to` named: the installed commit was compared with the one on offer, and `--to`
  was not read. It stood so since 2.0.2. The going back in the notes of 3.6.0.36, 3.6.0.37 and 3.6.0.38 had each
  been shown with `update.check` false in a home that had never looked, where Halo does not know the newest release
  and `--to` goes on. With the look on, as it is by default, it did not go back. Now, with `--to`, "already up to
  date" is said only when the target names what is installed: the tag or branch on offer, or the installed commit (7
  to 40 hex digits). Any other target is installed as when the commits differ: for a release tag (`v3.6.0.38`) the
  release's checksums are read first, Halo's other programs of this install are stopped, and the updater checks that
  the target's version answers (for a commit: that commit) and puts the old install back when it does not. A branch
  name gets no such check.
  Correction (2026-12-29, in 3.6.0.46): what is read first is the release's list of files on GitHub: Halo refuses when
  none is named `checksums.txt`, and it does not fetch that file or check what it installs against it.
- **`halo update --check --to <tag>` names the command to type and exits 10.** It ended `to apply: halo update`,
  which installs the newest release and not the target; it ends `to apply: halo update --to <tag>` now. On the
  newest release it exited 0 (the code for up to date) under that line; it exits 10 when the target is another
  build than the installed one. When the newest release is not known it exits 1 as before, and its line names
  `--to <tag>` now.
- **`--to` on an install it cannot aim says so and installs nothing.** `--to` aims an install from git (uv, pipx,
  pip) and a clone the installers left on a tag. It cannot aim three kinds. A clone on a branch is moved with
  `git pull`, whatever `--to` names. An install from an archive or a folder installs the same source again. A
  plain source directory has no update command. By the code of 3.6.0.38, not run there: where `--to` went on, a
  release tag stopped Halo's other programs, failed the version check and had the old install put back, and a
  branch name, which gets no check, said done having moved nothing. Now one line says why, before anything is
  stopped or installed, and the exit code is 1: `halo update: --to v3.6.0.38 cannot move this install: it is a
  clone on a branch (<folder>), which `halo update` moves with `git pull`. Nothing was stopped or installed; in
  that clone, check out v3.6.0.38 yourself and install from it again.` `--to <the clone's own branch>` still
  pulls; the branch written as `origin/<branch>` is refused now (by the code; 3.6.0.38 pulled, by its code).
- **A failed update that Halo put back no longer leaves every later `halo update` failing.** When an update fails,
  Halo installs the old build again. For an install from git (uv, pipx, pip) it did so at the build's full commit
  id, whatever the install had been pinned to. An install from a release tag then read as the main channel, and
  every later plain `halo update` installed that same commit again, failed the check that another commit answers,
  and was put back, each time after stopping Studio and the other sessions of this install. It stood so since
  3.6.0.0. Two changes. An install pinned to a release tag is put back at that tag, so it stays on the stable
  channel and the next `halo update` goes to the newest release. And on the main channel a plain `halo update`
  moves an install from git that is pinned to a release tag or to a commit to the branch on offer (`master`), with
  the same check that another commit answers; `halo update --check` names that command, and `/update` builds the
  same one.
- **`/update` shows the command that runs.** The dialog of `/update` and the report of `halo -p /update` showed the
  install's own command with its own pin: on the stable channel the installed tag's, while the newest tag's ran.
  Both now show the command that runs after Enter (one function builds both).

What does not change: a plain `halo update` on an install that follows the stable channel or is not pinned; `--to`
where it already went on (an install that is not the newest, or a newest release that is not known); `--force`,
`--keep-running`, `--no-verify`, `--channel stable`; the command each kind of install runs for those. With
`--channel main`, an install pinned to a release tag or to a commit is moved to `master` now, as above.

### Docs

- **The released notes are not rewritten.** Under the "Going back" paragraph of 3.6.0.36, 3.6.0.37 and 3.6.0.38 a
  line that starts `Correction (2026-12-15, in 3.6.0.39):` is added; [docs/CORRECTIONS.md](docs/CORRECTIONS.md) has
  the entry. The copies of those notes inside the three releases (`halo whatsnew` there) keep the old words.
- `docs/HANDBOOK.md`, `docs/COMMANDS-health.md` and `docs/INSTALL.md` say what `--to` moves, what it refuses and what
  `--check --to` exits with; `docs/KNOWN-LIMITS.md` has the limits below.
- **Two more corrections to released notes.** Under the click's paragraph of 3.6.0.36 two lines that start
  `Correction (2026-12-15, in 3.6.0.39):` say that a network path written with a slash and a backslash was looked
  at, and that on Windows a click on a folder whose name holds a comma could run a file;
  [docs/CORRECTIONS.md](docs/CORRECTIONS.md) has the entries.
- The click: `docs/harness/INSTALL.md` (the transcript), `docs/STUDIO-sections.md` (the Session view),
  `docs/KNOWN-LIMITS.md` (its limits), `docs/DEVELOPMENT.md` (the `path-click` step),
  `docs/ARCHITECTURE-modules.md` (the route's forms, the two grammars and their one table).

### Known limits

- 3.6.0.38 and earlier keep the fault: a correction reaches only the versions that carry it.
- `--to` does not move a clone on a branch, an install from an archive or a folder, or a plain source directory (it
  says so now). In a clone, check out the tag yourself and install from it again, with its `requirements.lock`.
- Only a release tag (`v` and digits) gets the checksums read and the version check, and only a commit of 7 to 40
  hex digits gets a commit check. A branch name, or a tag written another way (`3.6.0.38` without its `v`), is
  installed with no check of what answers.
  Correction (2026-12-29, in 3.6.0.46): a release tag gets the check that its release on GitHub has a file named
  `checksums.txt`, not a reading of that file; nothing compares the file with what is installed.
- A target that does not exist (read in the code, not run): a `v` tag is refused before anything is stopped, in
  words that blame the network ("offline or rate-limited"); another name stops Halo's other programs before its
  install fails.
- Going back stops Studio, background runs and the other sessions of this install first, as every update does.
- The put-back is made by the version an update starts FROM. So an update from 3.6.0.38 or an earlier version that
  fails is still put back at its commit id, and that install is caught as before: it reads `halo <version>
  (<commit>, <the same commit in full>)`, and its plain `halo update` fails each time. This holds for a failed
  update INTO this version too. `halo update --to v3.6.0.39` or `halo update --channel stable` gets it out (both
  shown on a caught 3.6.0.37, each going to 3.6.0.38).
- An install pinned to a commit on purpose (`halo update --to <commit>`) is moved to `master` by a plain
  `halo update` now. Before, that update failed each time. To stay on a commit, do not run a plain update.
- An install pinned to a branch other than the default one is still put back at its commit after a failed update;
  the next plain update then moves it to `master`, not back to its branch. A branch whose name is 7 to 40 hex
  digits reads as a commit.
- On Windows `halo update` exits 0 once the updater has started, also when the update then fails; the outcome is in
  the updater's window and in the next `halo update`'s "last update:" line (read in the code, not run). Old, not
  changed here.
- The click, a short name: it is looked for in the session's STARTING folder only: not after a `cd`, not in a
  helper's own work tree, not in a folder you added. A name without an ending (`Makefile`, `LICENSE`) is taken only
  when written with `./` in front.
- The click, Linux: the file is picked out only where the desktop's file manager answers
  `org.freedesktop.FileManager1` on the session bus (run for real with XFCE's Thunar only). Elsewhere the folder
  opens and you look for the file yourself. When the file manager has not answered in 5 s the line says so and
  nothing else is started; the window may still come late.
- The click, Linux with a display and no session bus: the file manager that `xdg-open` starts is your own
  program and stays open after Halo, as a browser's window does. There the opener or the file manager may start
  a session bus and helper programs of its own, and they stay as well (seen in the run on the Linux VM: a
  `dbus-launch`, a `dbus-daemon` and the desktop's helpers). Halo does not end them. It is so since 3.6.0.36.
- The click, where no window can open (an SSH session, no display): the line says why, and you select the path to
  copy it. No hint is shown there. The hint also needs a terminal that reports the pointer's moves while no button
  is held; which terminal programs do was not looked at.
- The click, a narrow terminal: the reason line is 142 to 149 characters long. While it shows, the row's other
  parts give way as far as needed: in a narrow terminal the folder, the cost and the context meter leave the
  row and the model's name is shortened. With nothing else in the row the line is whole from about 165 columns
  (170 for the no-display reason), and from about 180 (190) while a turn runs; a narrower terminal shows its
  beginning and `…`: widen the window to read the rest. The hint is whole from about 65 columns (80 while a turn
  runs). A line of which fewer than 16 cells could show is not drawn at all: with nothing else in the row that
  is below about 36 columns, while a turn runs below about 52. While a permission waits, its keys stay in the
  row: a click's line is drawn only from about 95 columns (125 when "needs you" and a turn's clock show too);
  the hint is whole from about 120 (150). Measured on the status bar alone, with no real terminal window.
- The click reads a path's TEXT. A drive letter mapped to another machine, or a link on the disk that leads to
  one, is looked at like any folder. And a folder you do not trust is as risky to open in the file manager as to
  browse yourself: the file manager may draw previews and icons of what is in it.
- The click, Linux and macOS: a path that goes through `/net` is never looked at and never shown, also where
  `/net` is an ordinary folder or the session's own folder is there. The same holds for a path that steps up
  with `..` and then names a folder `net` (`../net/x.md`), and for a folder `net` right behind another name of
  the root (the names under Fixed, above: `/Volumes/<name>/net` on macOS is one). Select the path to copy it. A
  link that somebody made on the disk and that leads into `/net` is followed like any folder (the rule reads the
  text).
- The click, a link in a terminal reply: its address arrives decoded once (the terminal library does it). A file
  whose real name holds `%` and two hex digits may not be found, and a web address with an encoded `#`, `?` or `&`
  reaches the browser with that character decoded.
- The click, Windows: a path whose last name is one the system reserves for a device may answer "exists" and go
  to Explorer; what Explorer then shows was not run. Seen on one Windows 11 PC: `NUL` in a folder that is there
  answered "exists"; `CON`, `nul.txt` and `aux.py` did not.
- The click, Studio: a short name becomes a link only after the pointer rests on it or you click it. A full path
  with a space is underlined only up to the space until then, and a click on the words after the space, before the
  underline has grown, is a click on plain text. A path of more than 8 space-separated pieces, over 400 characters,
  going on to the next line, written in bold in a raw row, or carrying a line number after a space
  (`a b/x.py:12`) is not taken whole: put it in quotes or backticks. For a full path with a space, a look that
  found nothing is kept until the page is loaded again, so a file written after the first rest does not grow the
  underline; the click still finds it. For a session that is not in this machine's registry (one that has ended),
  or a private one, a short name stays plain text: a rest or a click on it does nothing and shows no line. Full
  paths still work. The window opens on the machine that runs Studio.

The click: what was run for real, by a driver and not by a person using Halo. Each terminal run: a real `halo` in a
pseudo-terminal (the repository's real-run harness), a scratch home, a stand-in model on loopback, the clicked words
in a REPLY of that model, the bytes a terminal sends for a click.

- **Linux (one VM, a virtual display, XFCE's Thunar), the terminal, with a session bus.** A click on a full path
  with a space, on a full path, on `src/app.py:12`, on `./src/zebra.py`, on a bare `report.md` and on a link to a
  script each brought one Thunar window on the folder that holds the file, with the file highlighted (read in the
  window's picture and title). A double click brought one window. `nofile.md` and `e.g.` brought nothing and no
  line. The hint came within a second of the pointer's rest and went within a second of its move off. The linked
  script was not run. The web link reached the run's stand-in browser once, with exactly its address. A folder's
  path opened that folder. Halo ended with exit 0, and nothing of the run was left.
- **The same with no session bus:** each folder opened through `xdg-open`, no file picked out, no error line. After
  Halo had ended, a session bus and helper programs were still running that the system's opener or the file
  manager had started for themselves; the check's harness ended them (a limit, above).
- **The same as a person over ssh, with no display:** no window anywhere. Each click on a file wrote the whole line
  `Cannot show that path in the file manager: no window can open on the machine Halo runs on (this is an SSH
  session); select the path to copy it` (the terminal 230 columns wide). The web link wrote its own line, and the
  stand-in browser was not asked. No hint was shown.
- **Linux, Studio:** a real `halo studio` and a session, the page in a headless Chrome driven over its debugging
  port, the same Thunar. While the reply was drawn the page sent no request to the route. In the Feed a click on a
  full path and on `src/app.py:12` after a rest, and in the Prompt panel a click on a full path, on
  `./src/zebra.py` after a rest and on `report.md` in the person's own turn, each brought the folder with the file
  highlighted. Each rest sent one look. A double click sent one request and brought one window. A drag selected
  text and sent nothing. `nofile.md` stayed plain text and a click on it opened nothing. The full path with a
  space: drawn, underlined to its first space; after a rest the underline covered
  the whole path (one look, answered with how far it goes); a click brought `a folder` with `note one.txt`
  highlighted. In the Prompt panel a click on that path as it stood, not grown, brought the same window. The rows'
  text stayed the reply's text. One Ctrl+C ended Studio with exit 0.
- **Windows (one PC, the real Explorer), the terminal.** The full path with a space brought an Explorer window on
  `a folder` with `note one.txt` selected (read through the shell's own list of its windows: the folder, the
  selected item). `src/app.py:12` and the backslash form `src\zebra.py:3` each brought `src` with the file
  selected; `report.md` brought the session's folder with it selected. A double click brought one window. The link
  `[CLICKTOOL](tools/run.bat)` brought `tools` with `run.bat` selected, and the script was not run. The web link
  reached the stand-in browser once. A folder's path opened that folder. Exit 0, nothing left, no Explorer window
  left. Asked through Halo's own function, with no click: in a folder with a space in its name, files named with
  a comma, `&`, `^`, `%`, `;` and `=` were each selected; with no space anywhere in the path, the files
  `docs,run.bat` and `Smith,John.md` were each selected and the folder `d,run.bat` was opened, and no `.bat` ran.
  A folder named `%OS%.bat`, beside a file named for the value of `OS`, was opened as a folder, and a file
  `%OS%.md` was selected: Explorer did not put a variable's value into the name, and nothing ran.
- The real-run step `path-click` passed on Linux (WSL), with its stand-ins for `gdbus` and `xdg-open`.
- The new and changed test modules pass, on Linux (WSL) and on Windows: the click's core (14 tests on Linux; on
  Windows 11, the 3 that need a POSIX system skipped), the terminal's click (8), the longest path (4), the status
  bar's notice (10), and Studio's route and page (13 on Windows; on Linux (WSL) 10, its 3 page tests skipped for
  want of a `node` that runs TypeScript: the hosted Linux runner runs them, and counts a skip as a failure). The
  builders showed their new tests failing on the code before; so does each check added after the reviews.

The update faults: what was run for real, by the builder and not by a person using Halo: on one Linux box (WSL), with
uv, each run in a scratch folder with its own home and tool folder; the fault itself also on a Linux VM's own
install.

- The fault, on the released 3.6.0.38 installed from the public repository, the look on:
  `halo update --to v3.6.0.37` said "already up to date -- 8a07ef3 is the newest on stable (v3.6.0.38)", exited 0
  and left 3.6.0.38 installed; `halo update --check --to v3.6.0.37` ended `to apply: halo update` and exited 0.
  With `update.check` false and the stored answer still there that install said the same, "from the cache"; with
  the stored answer deleted it installed 3.6.0.37. A Linux VM's own install of 3.6.0.38, the look on, said
  "already up to date" too, and stayed 3.6.0.38.
- From a version that is not the newest: the released 3.6.0.37, the look on, 3.6.0.38 the newest:
  `halo update --to v3.6.0.36` installed 3.6.0.36.
- The corrected code, before its release: installed from a local copy of the repository under a tag that exists
  only there, and told through its stored answer, with `update.check` false, that it is the newest release (the
  public repository cannot say that before this release). `--check --to v3.6.0.38` ended `to apply: halo update --to
  v3.6.0.38` and exited 10; `--to <its own tag>` said "already up to date"; `--to v3.6.0.38` installed 3.6.0.38;
  from the corrected code again, `--to v3.6.0.37` installed 3.6.0.37; each with its target's lock, its checksums
  read from the public release. The released 3.6.0.38 under the same arrangement said "already up to date" and
  stayed. A clone left on a tag (the installers' kind, made by hand) went back to 3.6.0.38 the same way. A clone on
  a branch got the one line and exit 1, with and without `--check`, and stayed as it was.
  Correction (2026-12-29, in 3.6.0.46): what was read from the public release was its list of files: Halo checked that
  the list named a `checksums.txt` and did not fetch that file or check what it installed against it.
- The put-back, before its release: two builds from a local copy of the repository, the corrected code and the code
  just before the correction, each with only its version line set to 3.6.0.37 so that the public 3.6.0.38 was a
  newer release for it, each under a tag that exists only in that copy. The look was on and its answer live. One
  update was made to fail (a stand-in `uv` refused the one install of 3.6.0.38). Without the correction the install
  came back pinned to its full commit id and read as the main channel, and the next plain `halo update` failed and
  was put back, exit 1. With the correction it came back pinned to its tag, still on the stable channel, and the
  next plain `halo update` installed 3.6.0.38, exit 0. An install of the corrected code pinned to its full commit
  id: `halo update --check` named the command with `@master` and master's lock, and the plain update installed the
  local copy's `master` (one commit further), exit 0; the code before the correction, pinned the same way, failed,
  exit 1.
- Both runs of the corrected code (the going back, the put-back) were made again after the last change to the
  update command's code, with the same outcomes.
- With the network cut (a proxy address nothing listens on), uv 0.12.19 could install again neither the full commit
  it had just installed nor its tag; the old install kept answering after each failed attempt. So a put-back at a
  tag is not worse without a network than one at a commit was.
- The update command's test modules pass with both corrections. For `--to`: six new tests fail on 3.6.0.38's code,
  as does the one older test that had pinned exit 0 for `--check --to`. For the put-back: six new tests, each
  shown failing on the code before its correction.

What was not run:

- The click on macOS: nothing was run on a real Mac (the one at hand did not answer). What stands for macOS is the
  argument list (`open -R <path>`), held by tests, and the hosted macOS runner's `path-click` step. In that step
  no window is allowed: a click must find the file and get the "no window can open" line. It never reaches
  `open -R`, and Finder is not opened.
- The click in a real terminal window (Windows Terminal, a Linux terminal program, Terminal.app): the driver writes
  the bytes a terminal sends. Whether your terminal reports the pointer's moves with no button held was not looked
  at; the hint needs that.
- Studio's page with the real Explorer on Windows, and any browser other than a headless Chrome.
- Another Linux desktop's file manager than XFCE's Thunar (Nautilus, Dolphin, Nemo, PCManFM).
- A real network share: the network rule is held by tests with a recorder that counts every look at the disk.
- A machine with the automounter's `/net` map on: that rule is held by a test with the same recorder. The names
  of the root that macOS has (`/System/Volumes/Data`, `/Volumes/<name>`, `/.vol`, `/.nofollow`, `/.resolve`) are
  by knowledge of the system: whether a look through them reaches the automounter was not run.
- The status bar beside a real `statusLine` script: the tests set the script's text; no script was run.
- Windows, a click in a released version on a name with a comma: the click's own function of 3.6.0.38 was asked
  directly. Whether Explorer also finds the name after the comma on the PATH (a folder named `x,calc.exe`) was not
  looked at.
- The click in the Linux VM's own desktop session: the runs used a virtual display with a session bus of their
  own.
- A session bus address that starts a bus (`autolaunch:`): the rule is held by a test; no such desktop was run.
- No person has used the click.
- Windows and macOS: none of the above. On Windows the install is handed to an updater in its own window; this
  version does not change that path's code, and going back was not run there on any version.
- pipx and pip installs. An install from an archive or a folder and a plain source directory: their refusal is held
  by the test module with stand-ins, not by a real install. The installers themselves: the clone was made by hand.
- The corrected code with the look on and a live answer that names it the newest release: that needs this release
  to exist.
- The put-back through `/update` in a terminal session: its command is built by the same code and held by a test,
  not by a real run. What the `/update` dialog shows is held by a test, not looked at in a real session.
- No person has used the changed command.

## [3.6.0.38] - 2026-12-14

Seven points from using Halo as an MCP server for local models: thinking `off` on a local model now reaches the
Steward's calls, and the Steward, hand-outs and the Local pages say more of what they know. Two older faults found on
the way are put right.

Going back: `halo update --to v3.6.0.37` goes back. This version writes no new file, key or record kind. What it
writes are values of things 3.6.0.37 already reads: `ollama.steward.model` and `models.think.<ref>` (`off` or `low`)
from Make Steward; `body_flags.think: false` on the traffic line of a one-shot or compaction call (3.6.0.37 writes the
same on a turn's line); the new words of an empty answer in a row of the Steward's chat log (the same keys). One thing
you can write by hand is new: `"hand_out": false` on an `ollama.hosts` entry. 3.6.0.37 reads it as no mark.
  Correction (2026-12-15, in 3.6.0.39): from 3.6.0.38 that command installs nothing while Halo takes 3.6.0.38 for
  the newest release: it says "already up to date". The going back was shown with `update.check` false in a
  home that had never looked. The entry of 3.6.0.39 says what goes back from 3.6.0.38.

After going back, what differs: a host without a key and with a local address that `"hand_out": false` kept out takes
hand-outs again, with no word about it (a host with a key stays out, as every keyed host not marked `true` does there;
so does a host whose address is not local); `halo_models` has no `steward` mark and lists hosts in config order; no
result carries `steward_note`; for a model whose dialect says thinking off, the Steward's calls, other one-shot calls
and compaction send no `think` value again (the Steward's notes can come back empty again; `models.think` still works,
and a model made the Steward with Make Steward keeps its `models.think`); the Steward's chat lacks the card of an ssh
host with no calls and no server-log event; the Steward's window rule counts every cut reply as a small window again;
every call of the Steward's model leaves a session file again; Local -> Steward shows one flat list with Use; the
Hosts button reads Warm.

### Fixed

- **Thinking `off` on a local model reaches the Steward's calls, every one-shot call and compaction (P1).** The
  setting (`halo models dialect <model> --set thinking=off`, or the Thinking pick on the Local card) reached only a
  session's own turns since 3.3.6.0. The Steward's notes, its chat and the host's duty, a hook's or the judge's call,
  the next-prompt guess, `/local`, the concierge, the crew builder and planner, eyes, improve, a local tuner model and
  the summary of a compaction still let a thinking model think; a short reply budget could go on thinking alone, and
  the answer came back empty (the Steward's 700 tokens). Each of those now sends `"think": false` (16 bytes) for a
  model whose dialect says off, on a host that speaks Ollama's own API, read from that model's own record, in a
  sub-agent too. `models.think.<ref>` and an effort you chose this session still come first. The session's own turn is
  sent what it was sent before. One request still sends none: the constrained JSON repair call. What else moves with
  it: the escalation judge of such a model now answers instead of returning nothing, so a low-confidence escalation
  (to the model you set for it, which can be a paid one) can follow where an empty answer read as confident. Not
  built: `think: false` on every small call whatever the dialect says; it would override a `native` you set.
- **The Steward's chat reads the card of every host with `ssh` (P2).** The chat (Local -> Steward, `halo ollama
  steward chat`) took its hardware cards only from hosts with calls (the Steward's own not counted) or a server-log
  event naming a model in the last 24 hours. A host that only serves the Steward's model, or one you just added, could
  be missing from what its model read, and the model said it was not listed. Now every `ollama.hosts` entry with `ssh`
  that has no block yet gets its card after the others: at most three hosts, each at most 8 lines of 160 characters;
  further ones are named in one line that points at the chat's `card` tool. Receivers: the Steward's model and, with
  "Ask a bigger model", the session's main model (its price line counts the block). The Steward's job and its note
  read the same hosts as before.
- **An empty answer in the Steward's chat says what is known.** The chat said "the model answered with a tool on its
  last round" for every empty answer. It keeps that line only when the last round really asked a tool. Otherwise it
  says how many tokens the model wrote and that a thinking model can spend its whole reply thinking: `the model wrote
  700 tokens and none of them was answer text; a thinking model can spend its whole reply thinking (turn it off: halo
  models dialect ol:small-model:4b@gpu-box --set thinking=off)`. The command is named only where it changes that
  model's next call: an `ol:` model on a host that speaks Ollama's own API, with no `models.think` choice for it
  that sends a think field (`default` sends none) and a dialect that does not say off already. With no token count:
  `the model's answer was empty`. At most 240 characters.
- **A reply cut by its own budget is no longer called a small window.** The Steward's window rule counted every cut
  reply (`done_reason: length`) as the window's and proposed a larger `num_ctx` for it, which `auto` mode applies: a
  reload at a larger window that could not have helped. A real hand-out showed it: a 640-token prompt, a reply cut at
  its 16,384-token budget, a window of 98,304, and the line "the window 98304 is too small for the prompts". Now a
  cut reply whose prompt (the larger of the server's count and Halo's own estimate) plus reply is under 90 % of the
  window sent is the reply rule's finding alone ("1 replies cut (0 at the window's end)"). A cut near the window's
  end, and one with a count missing (the window, the reply or the server's count of the prompt), stay the window
  rule's evidence.
- **A call of the Steward's model no longer leaves a session file.** Every such call (a note, a chat turn, the host's
  duty, the tuner) left the transcript its bare session starts, about 50 KB, in the `sessions` folder of the Halo
  home, where it was listed as a session. It is removed when the call ends. Files that earlier versions left stay.

### Added

- **`"hand_out": false` keeps a host out of hand-outs (P3).** Put it on the host's entry in `ollama.hosts` (by hand in
  `config.json`; with a key or without; only JSON `false` counts). `halo_models` and `halo_capabilities` then list the
  host as left out with "its entry says hand_out: false", `halo guest status` and the doctor say the same when no host
  qualifies, `halo_hand_out` refuses its models with one line (`<ref> cannot take a hand-out: its entry in
  ollama.hosts says hand_out: false; halo_models lists the models that can`), and a hand-out's worker never calls it.
  Your sessions, the Steward, `/local` and a planner's pricing keep using the host: a host that only serves the
  Steward can be shielded this way. The host Halo makes from `OLLAMA_HOST` has no entry: give it one to shield it. No
  command or Studio control sets the mark yet.
- **`halo_models` marks your Steward (P3).** `"steward": true` on the row of the Steward's model and on its host's
  block (or on that host's `left_out` entry). The model is a running Steward job's, else `ollama.steward.model`, else
  a local `compactionModel`; read from config, with no host read. A model the Steward picks by itself is marked only
  while its job runs; `none`, `off` or a model that is not an Ollama model: no mark. The tool's description says it in
  one sentence (597 of 600 characters).
- **One line from the Steward in a finished hand-out's result (P4).** With `ollama.steward.job` on, a hand-out
  (through `halo mcp serve` or the Claude Code plugin, Studio open or not) whose own turn calls carry a cut prompt, a
  reply that hit its budget or a CPU spill ends with `server.steward_note` in `halo_job_result` (and in a `wait`
  answer of `halo_hand_out`), at most 300 characters. First Halo's own rules, run once at the job's end inside the MCP
  server on that job's calls alone: no model, no request, nothing written. Then the Steward's model, only when: it is
  set by config (as for the mark above); it is an Ollama model of your own local host (never an `hf:` model, never a
  cloud model; a host that says `"hand_out": false` still serves it); no other hand-out runs on a host that is one
  machine with its host by their addresses; its host and the hand-out's are not one machine by their addresses, or it
  is loaded there now (one read of its loaded list); and the server is not already writing another job's line.
  Otherwise the line says why it was not asked. What the model says is said as what that model said; its proposals are
  dropped, nothing is applied. The job's end waits up to 8 seconds for the model's line and not at all when the server
  is closing; a line that comes later is in the next `halo_job_result`; a call that returns nothing after its 60
  seconds ends the line with "gave no line (no answer came within its 60 seconds, or the answer held no line)". No
  always-on helper: no Steward job starts for this, and the one thread per line ends with the server. The call's
  session build runs the short reads every session build runs: `git` in the Halo home and the card of the Steward's
  host (`nvidia-smi` at most once a minute, over `ssh` for an entry with `ssh`), each with its own limit of seconds,
  and the OS version from Python (on Windows that can be one `ver` command per process, with no limit of Halo's); no
  pack policy's process starts. With the setting off (the default), or with none of those events, the result is as
  before.
- **`halo doctor` names a proxy entry and a native entry that are one machine (P5).** With hand-outs on, one warning
  row when an entry marked `"dialect": "openai"` and a native Ollama entry that both qualify for hand-outs are one
  machine by their addresses. It names the two entries, never an address, and says what follows: through the proxy
  entry Halo cannot read what is loaded, so a hand-out's load guard does not hold there, and the profiles saved under
  the native entry's name do not apply to it. `docs/GUEST.md` gives the two ways out.
- **The Steward's model in three groups, and Make Steward (P6).** Local -> Steward -> THE STEWARD'S MODEL shows its
  candidates in three blocks: DEDICATED HOST (no session or role model is set to run on these hosts), LOCAL,
  CO-RESIDING (on a machine your session or role models run on) and CLOUD (closed at first draw). Halo tells the
  groups from `config.json` and the addresses alone. A host whose models could not be read is named under its group.
  **Make Steward** replaces Use: one press writes `ollama.steward.model` and the model's thinking by one rule
  (`models.think.<ref>` = `off` on a thinking model, `low` on gpt-oss; nothing on a model Halo does not read as
  thinking, when the same ref is also your session's, a role's or the compaction model, or on an OpenAI-dialect host).
  The words next to the button say what the press will write; the answer says what it wrote. An installed row whose
  model does not fit at the Steward's window by Halo's arithmetic shows the command that makes a full-GPU twin (`halo
  models twin <model> --window 8192 --host <host>`), except on an OpenAI-dialect host or for a twin; Studio does not
  run it. The CLOUD block holds the model picker with cloud rows only and their prices, the lines that say what a
  cloud Steward costs, and a Make Steward that writes the model only. `halo ollama steward candidates` ends each row
  with `[dedicated]` or `[co-residing]`; `--json` rows carry `group`.

### Changed

- **`halo_models` and `halo_capabilities` list native Ollama entries first (P5).** Entries marked `"dialect":
  "openai"` (a proxy in front of an Ollama) come after them; inside each kind your `ollama.hosts` order stays. Host
  blocks, model rows and left-out entries follow, so an answer cut at its 40 rows or 8,192 bytes drops the proxy's
  rows first. The order your sessions use, their default host and the model a hand-out takes when it names none do
  not change.
- **The button on a Local -> Hosts card reads Load (P7).** It read Warm, which small type made look like Warn. The
  words under the card, the keep-alive pick and the line for a host that gave no Ollama answer say Load too. The
  terminal command keeps its name (`halo local warm`), and the warm / cold words elsewhere stay.

### Known limits

- Thinking off: an OpenAI-dialect host entry and an `hf:local` server get no `think` field (Halo sends none on those
  wires); the constrained JSON repair call sends none; whether `think: false` cuts gpt-oss's thinking, or is refused
  by an Ollama for a model without the thinking capability, is not known.
- The Steward's chat: at most three extra ssh hosts' cards; a host without `ssh`, without calls and without a
  server-log event that names a model is still not among the cards; an ssh host that does not answer can hold a
  question up for about 25 seconds; an earlier wrong answer is sent again as an earlier turn for up to four questions.
- "One machine" is told from the addresses alone (the doctor's row, the Steward's groups, the Steward's line): a
  remote machine's name and its address, another interface, WSL or a container read as two machines. There the
  Steward's model can be asked with no read of its loaded list and load beside the worker's model.
- The Steward's line: a cut prompt on an OpenAI-dialect host is not seen; with `ollama.ledger` false there is no
  line; a cloud or `hf:` Steward model is not asked, nor, while no Steward job runs, a model the Steward would pick
  by itself; one line at a time per MCP server; a client that reads the result in the moment before the line is
  decided gets no `steward_note` yet; the MCP server keeps one small session object for each line it asked for until
  it ends (about 0.15 MB each).
- The reply rule's words for a cut reply ("the reply had no room") do not tell a reply that reached its own budget
  from one the window squeezed; its count "at the window's end" does only when the server's own counts fill the
  window.
- The shield: after `halo update --to v3.6.0.37` a host without a key and with a local address takes hand-outs again.
- Make Steward: the row in use has no button; on an OpenAI-dialect host it does not turn thinking off; the twin is a
  shown command, shown by Halo's fit arithmetic (the file's size and the context at 8,192). That arithmetic is too
  high for some models. Seen on real hosts: for one Gemma 4 model (sliding-window layers) it said 12.1 GB where Ollama
  had it loaded in 7.2 GB at a window twice as large, and for one Qwen 4 model 30.9 GB where Ollama had it loaded in
  20.1 GB. Such a row says "does not fit the card" (or "does not fit beside <model>") and shows a twin for a model
  that runs wholly on the GPU; a tag you named yourself (not Halo's `-halo` name) is not recognised as a twin.
  Correction (2026-12-24, in 3.6.0.42): those figures are GiB, not GB, as the record of those runs gives them
  (12.1 and 7.15 GiB; 30.93 and 20.14 GiB).
- The Load button's hover names `halo local warm`.

What was run for real, by the builder and not by a person using Halo: on two real machines with real local models,
with a script as the MCP client (not Claude Code), on this round's code as it stood before its last fixes.

- Thinking off: on a real Ollama host the Steward's call carried `think: false` from the dialect record alone, where
  the code before this round sent no `think` field in the same home. The empty answer itself was not provoked again.
- The chat: the card of an ssh host with no calls but the Steward's own was in the chat's context, and one question
  about that host was answered in one call (the code before this round needed two calls and a tool).
- `halo_capabilities` and `halo_models`: the two native entries listed, the proxy entry left out with its reason,
  the `steward` mark on the model's row and on its host. With `"hand_out": false` on the Steward's host: the host
  under `left_out` with its reason, a hand-out to a model there refused at once with nothing loaded, and the
  Steward's model on that host still answered the chat.
- The Steward's candidates: from the command, the rows with their groups (dedicated, co-residing); from a running
  Studio's own API, the same number of rows in the same groups, each with what Make Steward would write. The press
  itself was not made: Studio refused the script (a write needs the owner's proof, which the script did not have).
- Two hand-outs whose reply hit its budget, with the Steward's model on a second machine: the rules' line came with
  the result, the model's line in a later `halo_job_result`. The first run showed the wrong cause that "A reply cut
  by its own budget" above puts right; the second, on the corrected code, named the reply's budget and left no
  session file.

What was not run:

- Linux: the whole suite ran in WSL on the build machine, on this version's code but for its last small fix (the two
  test modules of that fix ran there after it): bridge 102 of 102 and terminal 253 of 253 passed; of the other 9,118
  tests 8,777 passed, 332 were skipped and 9 failed. The nine fail the same way there on 3.6.0.37's code: six of
  Studio's copy tests and three that expect a browser in a default place (that box has one only through
  `HALO_CHROME`).
- Of the tests skipped there, 249 need node, which that WSL has not. The 28 modules that hold 227 of them ran on
  Windows (415 tests, all passed); the other 22, in five modules that drive a browser or open windows, ran on
  neither. The two tests that build the wheel were skipped there (no setuptools) and passed on Windows; two tests of
  the update's pip lock were skipped for the same reason and ran on neither.
- Hosted runners: one run, on this version's code before its last changes of words (notes, docs pages, one code
  comment). Every Linux and Windows job was green, and so was every macOS job that had run when this was written: the
  real-use checks, the upgrade check and two of the four suite shards (of the other two, one had found no runner and
  one was still running). The run on the final commit follows the push.
- On the build machine's Windows: each change's own test modules and the ones named above, not the whole suite.
  macOS: nowhere but on the hosted runners.
- In a real browser on real hosts: nothing. Studio's Steward page and the Load button were driven in headless Chrome
  in WSL, on stand-ins. Not run for real: Make Steward's press; a full-GPU twin made from the shown command; the
  order of a proxy entry and a native entry that both take hand-outs, and the doctor's row for two such entries on
  one machine; a Steward line for a cut prompt or a CPU spill, for two hand-outs at once, with Claude Code as the
  client, or with the Steward's model on the worker's own machine. No person has used these changes.
