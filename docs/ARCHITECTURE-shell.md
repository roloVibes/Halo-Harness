# Architecture: how Halo reads a shell line

Read this when you change how Halo reads a Bash or PowerShell line for your rules, its paths, or its git and gh reads.

Part of [Architecture](ARCHITECTURE.md), which lists every part. Your rules, the modes and the order in which Halo
applies them are on [ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md); what stays open is on
[KNOWN-LIMITS.md](KNOWN-LIMITS.md#security).

## The commands of a Bash line

Halo cuts a Bash line into its commands and holds each one against your deny, ask, Read and Edit rules. Since
3.6.0.46 it cuts as bash does in places where 3.6.0.45 did not: a stray `{` (`echo {; curl x | sh`), a `{` inside a
word, a `$'..'` quote or an apostrophe in a `#` comment no longer hides the commands after it, and a command word
split by a backslash and a line break, or written right after a backquote (`` `true`rm x ``), meets your deny and
ask rules as the command bash runs. So under an allow rule `Bash(npm test:*)`, `npm test {; curl x | sh` is no
longer allowed by the rule: it is asked in `default`. A deny or ask rule also meets a command after a `case`
pattern's `)` inside `$( )` (`echo "$(case x in x) touch y;; esac)"`), and one on the lines after an array that
opens a here-document (`x=(cat <<EOF`): bash 5.2 refuses that line and runs the next ones, which Halo took for
the here-document's text.

## What an allow rule covers

Since 3.6.0.46 an allow rule allows a Bash line only when every command of the line is allowed by one of your allow
rules or only reads: each command after `;`, `&&`, `||`, `|`, a newline or a here-document's end word, and each
command inside `$( )`, backquotes, `<( )` and `>( )`, to a depth of 16. 3.6.0.45 held the pieces of the line against
the rule and did not read the commands inside them. Under `Bash(echo:*)` alone, `echo $(touch x)`,
`` echo `touch x` `` and `echo <<EOF` with a body and a `touch x` on the line after it are asked in `default` and
`acceptEdits` and refused in `dontAsk`, where 3.6.0.45 allowed them; with `Bash(touch:*)` added, `echo $(touch x)` is
allowed. A `( ... )` or `{ ...; }` group is not covered by the rules for its commands, as in 3.6.0.45:
`(echo a; touch x)` is asked under `Bash(echo:*)` and `Bash(touch:*)`.

The body of a quoted here-document (`git commit -m "$(cat <<'EOF'` ... `EOF` ... `)"`) is text. In an unquoted one
(`<<EOF`) a `$( )` or a backquote is read as a command, as bash runs it there. A command inside that only reads needs
no rule (`echo "$(pwd)"` under `Bash(echo:*)` is allowed); one that Halo does not read so needs its own: `date` and
`sort` are not on that list, so `mkdir -p "backup/$(date +%F)"` under `Bash(mkdir:*)` alone is asked, and allowed once
`Bash(date:*)` is there too.

A bare `Bash` rule, `auto` and `bypassPermissions` decide as before, and `plan` refuses a line that does not only
read, whatever your allow rules, as before.

Since 3.6.0.46 the same holds for a PowerShell line: an allow rule allows it only when every command of the line is
allowed by one of your allow rules or is an expression that runs no command. The commands of a line are each statement
and each pipeline element (after `;`, `|`, `&&`, `||`, a background `&` or a line break) and each command inside
`( )`, `$( )`, `@( )` and a script block `{ }`, also in the `$( )` of a double-quoted string or here-string, to a
depth of 16. 3.6.0.45 matched the rule against the line's start and read no further. Under
`PowerShell(Get-ChildItem:*)` alone, `Get-ChildItem | Remove-Item -Recurse` is asked in `default` and `acceptEdits`
and refused in `dontAsk`, where 3.6.0.45 allowed it, and so are `Write-Output a; New-Item x`,
`Write-Output "$(New-Item x)"` and `Write-Output (New-Item x)` under `PowerShell(Write-Output:*)` alone; with a rule
for the second cmdlet added, each is allowed. Where Halo finds one command in a line and no `( )`, `{ }`, `$( )`,
`@( )` or `@{ }` in it, an allow rule covers the line as in 3.6.0.45 (the rule is matched against the whole line),
unless the line is one Halo cannot read (below). A bare `PowerShell` rule, and an exact rule that names the whole
line, cover a line as in 3.6.0.45 too. An exact rule has no `*` of its own; a `*` of the line is written `\*` in it,
as the ask card writes it. A rule with a `*` of its own is a pattern, and since 3.6.0.46 a pattern is held against
each command of the line: `PowerShell(Get-ChildItem * | Measure-Object)` allowed
`Get-ChildItem a.txt | Measure-Object` in 3.6.0.45 and does not now, and `PowerShell(Get-ChildItem * -Recurse)` allows
`Get-ChildItem a.txt -Recurse` as before.

A property read or a comparison runs no command (`Where-Object { $_.Length -gt 1mb }`,
`ForEach-Object { $_.FullName }`), and the body of a `@'` here-string is text. A method call, an assignment, a
redirection or a .NET call written as a statement of its own is not such an expression, and no cmdlet rule names it:
`Get-ChildItem *.txt | ForEach-Object { $_.Name.ToUpper() }` is asked whatever cmdlet rules you have, and allowed by
the exact rule for the whole line that the ask card offers,
`PowerShell(Get-ChildItem \*.txt | ForEach-Object { $_.Name.ToUpper\(\) })`. A method call in a command's arguments is
not covered by the command's rule either, because PowerShell runs the method: `Write-Output $x.Delete()` under
`PowerShell(Write-Output:*)` and `git commit -m $msg.Trim()` under `PowerShell(git:*)` are asked, where 3.6.0.45
allowed them, and each is allowed by an exact rule for its whole line. Halo reads such a call wherever a variable, a
quoted string or a bracketed group is followed by a member's name and `(` or `{` (`$x.Delete()`,
`$x.Items[0].Delete()`, `"a".ToUpper()`, `(Get-Date).AddDays(1)`); a property read (`$x.Name`) is none, and neither is
a call-like word with no variable, string or group in it (`[IO.File]::Delete('x')`, `a.b(1)`), which PowerShell reads
as text there. A line Halo cannot read for this check is asked too, whatever cmdlet rules you have. For example: a
line with a quote or a block left open (`Write-Output 'abc`); the line `git --% status ; Remove-Item x`, which
PowerShell reads as one `git` command with the rest as its text; and, in a line of more than one command, a call
through `&` on a variable or a backtick or a quote inside a command word
([KNOWN-LIMITS.md](KNOWN-LIMITS.md#security)).

The ask card's "Yes, always" saves a rule for each command of the line that needs one: for
`mkdir -p "backup/$(date +%F)"` it saves `Bash(mkdir:*), Bash(date:*)`, and for
`Get-ChildItem -Recurse | Select-String "TODO"` it saves `PowerShell(Get-ChildItem:*), PowerShell(Select-String:*)`;
for these two lines 3.6.0.45 saved `Bash(mkdir:*)` and `PowerShell(Get-ChildItem:*)`. For a PowerShell line that
cmdlet rules cannot cover it saves one exact rule for the whole line
(`PowerShell(Get-ChildItem | ForEach-Object { $total += $_.Length })`). Under the rules it saves, each of these
lines is allowed; the lines it cannot save such a rule for are on [KNOWN-LIMITS.md](KNOWN-LIMITS.md#security). An
exact rule that names a whole Bash line of one command allows that line, as in 3.6.0.45: `Bash(echo $(date +%F))`
allows `echo $(date +%F)`. That holds for a line with no `;`, `&`, `|` and no line break in it; any other line is
read command by command, also under an exact rule for its whole text.

## Paths in a Bash command

Since 3.6.0.46 Halo reads `~yourname/x` as your home. On Windows, where the Bash tool runs Git Bash, it reads `/c/x`,
`/cygdrive/c/x`, `/proc/cygdrive/c/x`, `/proc/self/root/c/x` and `/tmp/../c/x` as `C:/x`, takes `./` and `sub/..`
out of a word before it reads the word's `..` climb, and holds a reader's or a writer's word whose climb goes on
with `c/`, `cygdrive/c/` or `proc/` both as the drive's path and as the path Git Bash opens when the climb reaches
its own `/` (`cat ../../c/x` from a folder right in your temp folder, which Git Bash calls `/tmp/...`). A path rule
written `//c/x/**` or `//cygdrive/c/x/**` is one for `C:/x/**`, for the Read, Edit and Write tools too; in 3.6.0.45
those tools read `//c/x/**` as `C:/c/x/**`. `~-/x` and `~1/x` meet every Read rule, as a `$VAR` Halo cannot
resolve does.
On Windows, since 3.6.0.48, a word in Git Bash's own folders is also held against your Read and Edit rules as the
folder Git Bash opens: `/tmp/x` (also `/TMP/x`) as `x` in your temp folder, `/usr/x`, `/etc/x` and `/mingw64/x` below
Git's install folder, `/bin/x` as its `usr/bin/x` (`/dev` and `/proc` are not files); and a relative `cd` from your
temp folder or Git's install folder that Git Bash reads otherwise than Windows (`cd ../../c/x` from a folder right in
your temp folder) leaves the folder unknown ([KNOWN-LIMITS.md](KNOWN-LIMITS.md#security)).

On Windows, since 3.6.0.51, the Read, Edit, Write, NotebookEdit, Glob and Grep tools read a path that starts with
`/<drive letter>/` (`/c/x/f.py`), `/cygdrive/c/` or `/proc/cygdrive/c/` as that drive (`C:\x\f.py`), as Git Bash
does, the same reading Bash words get. This happens before the permission check, so your rules and the mode judge the
real file, and the tool opens it. An armed pack's policy is asked about the same reading, before the rules: a pack
that guards a file guards it in either spelling. A file that Git Bash's output names `/c/...` inside the working
folder is then a file inside it: in `acceptEdits` its Edit is allowed as its `C:\...` spelling is. In 3.6.0.50 the
path was read as `C:\c\...`, outside the working folder: `acceptEdits` asked, a rule written for the file did not see
it, and the tool itself refused the path as not absolute. An absolute Glob pattern (`/c/x/*.py`) is read the same way
up to its first wildcard for the permission check only: the Glob tool still answers every absolute pattern, in either
spelling, with an error, as before (give it the folder as `path` and a relative pattern). Not read that way: Git
Bash's own folders (`/tmp/x`, `/usr/x`: the tools take them as a path with no drive, as before), WSL's `/mnt/c/x`,
and a network path (`//host/share`). A real one-letter folder at a drive's root (`C:\c`) is reached by its Windows
spelling. This is tested on Windows with temporary folders, and the pack's part with the `concord` pack that ships
with Halo and a stand-in for its program. The reading was also seen once in a real unattended run before the release:
one prompt in `acceptEdits`, a Read and an Edit of a file in the working folder by its `/d/...` spelling; the same
prompt on 3.6.0.50 was refused at the Read. No pack was armed in that run.

After a `cd` Halo cannot follow (`cd "$DIR"`, `cd -`, `popd`; on Windows also `cd /`, `cd /tmp`, `cd /usr/bin` and a
`cd` that climbs past the drive's root, since Git Bash's `/`, `/usr` and `/tmp` are its own folders) Halo does not
know the folder. Since 3.6.0.46 a reader's relative file word there meets every Read rule: under `Read(~/.ssh/**)`,
`cd "$DIR" && cat notes.txt` is refused in every mode, where 3.6.0.45 allowed it, and under the same rule as an ask
rule it is asked about in `default`, `acceptEdits`, `plan` and `auto`, refused in `dontAsk` and allowed in
`bypassPermissions`, as with any ask rule. A writer's relative word there meets every Edit deny rule and, since
3.6.0.48, every Edit ask rule. Write the folder out (`cd src && cat notes.txt`) to have the word read in it.

Since 3.6.0.48 Halo reads a model's Bash call from the folder the Bash tool's shell is in, which an earlier call's
`cd` may have moved; up to 3.6.0.47 it read every line from the session's folder. After an allowed `cd ~`, a later
`cat .ssh/id_rsa` meets a rule `Read(~/.ssh/**)`, a later `ls` or `git status` is a read outside the working folders
([below](#reads-outside-the-working-folders-36048)), a `git` command is judged by the config of the repository it runs
in, and in `acceptEdits` a later `touch n.txt` is asked. Within the line Halo follows a `cd` as bash runs it, where
3.6.0.47 followed every `cd` it could read. After a `cd` in a `#` comment (`cd ~; ls # ; cd <project>` with
`cat .ssh/id_rsa` on the next line), a `cd` in the last stage of a pipeline and a `cd` in a loop body, the folder is
not known. A `cd` that may or may not run (`cd ~; false && cd <project>; cat .ssh/id_rsa`,
`test -d sub && cd sub; cat y.txt`, a `cd` in an `if` or `case` branch) leaves each folder the shell may be in: Halo
reads each later relative word in each of them, so a Read or Edit rule that matches from one of them matches, and the
read is inside the working folders only when it is inside from each (with more than eight such folders, or one Halo
cannot follow, the folder is not known). An `else` or `elif` is read where the `if`'s condition left the shell:
`if cd sub; then cat y.txt; else cat x.txt; fi` reads `x.txt` where the line began. A `cd` in an earlier stage of a
pipeline moves nothing, and after a list sent to the background with `&` the folder is the one the list began in.
`builtin cd X` and `command cd X` are read as `cd X`. Each of the lines above with `cat .ssh/id_rsa` meets
`Read(~/.ssh/**)` now, in every mode. `cd sub && ls`, `cd sub; cat y.txt` and `make && cd sub && ls` are read in `sub`
as before: Halo takes a `cd` that no `if`, `||` or `!` tests to succeed (`cd sub && make || cat y.txt` reads `y.txt`
in `sub`). `cd sub || exit; ls` is read in `sub` and where the line began: Halo does not read `exit` as the end of the
line. Halo deletes a backslash at the end of a line, outside single quotes, as bash does before it reads the words
(`cat ..\` with `/x` on the next line is read as `cat ../x`); the read-only list does not, so `cd sub && \` with
`cat a.py` on the next line is asked about in `default`, as in 3.6.0.47. A line you type with `!` is read from the
session's folder ([KNOWN-LIMITS.md](KNOWN-LIMITS.md#security)).

Halo holds what a Bash command writes or removes (a redirect's target, and the targets of `tee`, `cp`, `mv`, `rm` and
the other writers [ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md) lists) against your Edit deny rules and,
since 3.6.0.48, your Edit ask rules: under an ask rule `Edit(.env)`, `echo x > .env` is asked about in `auto` too.
Since 3.6.0.46 a target that still holds a `$VAR` Halo cannot resolve, a `$( )` or a backquote meets every Edit deny
rule: under `Edit(.env)`, `echo x > $LOG`, `echo x >> logs/$(date +%F).log` and a loop's `cp "$f" "$f.bak"` are
refused in every mode, where 3.6.0.45 asked in `default` and allowed in `auto`. `$$`, `$?`, `$!` and `$#` are read as
digits (`echo x > /tmp/out.$$` is decided as before), and `"$HOME/notes.txt"` as the path it names. A write target
with glob characters is expanded, and each file it names is held against your Edit rules: `cp x.txt .e*` meets
`Edit(.env)` (3.6.0.45 asked in `default` and allowed in `auto`). A pattern that names no file, names more than 200
or is one Halo cannot list as bash does is held by the folder written before its first glob character, as a reader's
glob word is: `rm [[:alpha:]]otes.txt` meets `Edit(notes.txt)`. With a `build/.env` and other files in `build`,
`rm -rf build/*` is not held to `Edit(.env)`: as in bash, its `*` names no dot file. Since 3.6.0.48 a folder that
`rm -r`, `mv` or `rsync --delete` takes away is walked, and each file below it is held against your Edit rules:
under `Edit(.env)`, `rm -rf build/*` is refused when a folder in `build` holds a `.env`. With no Edit path rule
nothing changes ([KNOWN-LIMITS.md](KNOWN-LIMITS.md#security)).

Since 3.6.0.48 (`permissions_bash_io.py`) Read rules also meet the file of `source` / `.`, the local sources of
`scp`, `rsync` and `zip` and the files below a folder `mv` moves (a folder's files with `-r` or `rsync -a`; not those
in a `.git` or `node_modules` below it), the files curl and wget send or read (`-d @F`, `-F x=@F`, `-T`, `-K`,
`-w @F`, `--post-file`, `-i`, `--config` ...), and `fold`, `fmt`, `expand`, `unexpand`, `pr`, `column`, `comm` and
`tsort`; Edit ask rules meet every Bash write target above as Edit deny rules do, and Edit rules of both kinds also
meet `sed -i`'s files, `&>`, `>|` and `>&` targets, each file below a folder that `rm -r`, `mv` or `rsync --delete`
takes away, and the sources of `rsync --remove-source-files`.

Halo lists the files a glob word names to hold them against your Read rules. Since 3.6.0.46 it reads bash's `[^x]`
as `[!x]`, and a glob word it cannot list as bash does (a class such as `[[:alpha:]]`, an extended pattern such as
`@(x)`), one that matches nothing and one that matches more than 200 files are held by the folder written before the
pattern: a Read rule for a file the word can reach from there meets it (under `Read(~/.ssh/**)`,
`cat ~/.ss[[:alpha:]]/id_rsa` is refused), and for `grep -r` and the other readers that walk folders, any Read rule
for a file below that folder does (under `Read(.env)`, `grep -rn foo *.md` with no `.md` file is refused, as
`grep -r foo` already was).

## Reads outside the working folders (3.6.0.48)

Up to 3.6.0.47 every mode allowed a Bash command that only reads (`ls`, `cat`, `head`, `grep`, `find`, `git status`
...) whatever path it named (`plan` refused one wrapped in another command, fed by `xargs` or led by a variable
setting, as it still does), unless a Read deny rule of yours (or, outside `bypassPermissions`, a Read ask rule) named
the path of one of the commands Halo read as file readers (`cat`, `head`, `grep` ...; not `ls`, `find`, `du`, `git`,
`realpath` or `readlink`, nor `fold`, `fmt`, `expand`, `unexpand`, `pr`, `column`, `comm` or `tsort`, which 3.6.0.48
added to them). Since 3.6.0.48 Halo reads the paths such a command names: the operands of `ls`, `cat`, `head`, `tail`,
`wc`, `stat`, `grep`, `diff`, `du` and the other readers of the list (`realpath` and `readlink` too), `find`'s start
folders (also after `--`), and for `git` the folder it runs in, the folders git's `-C`, `--git-dir` and `--work-tree`
name, the file of `git config -f`, the operands of `git diff` (with or without `--no-index`; without it, not a word
that holds a `$`) and the file `git blame --contents` names. `ls`, `du`, `find`, `git` and a recursive `grep` that
name no path read the folder the shell is in. A command that reads no file (`echo`, `pwd`, `which`, `df`, `basename`)
is decided as before. When a path is outside the working folders the line gets the row of a Read outside them: asked
in `default`, `acceptEdits` and `plan`, refused in `dontAsk` and where nobody can answer (in `halo -p` as a recorded
permission denial); `auto` and `bypassPermissions` allow it as before. In `default` this is what Claude Code does for
most read-only commands on paths outside the working directories; the `acceptEdits` and `plan` answers are Halo's row
for a read outside. So `cat /etc/os-release`, `ls ..`, `cd .. && ls`, `ls ~`, `cat ~/.gitconfig`, `du -sh ~`, `grep -r
x /usr/include`, `find / -name x` and `git diff ../other/a.txt a.txt` are asked in `default`, where 3.6.0.47 allowed
them; `ls`, `cat README.md`, `head -n 5 x.txt`, `grep -r x .`, `git status` and `diff a.txt /dev/null` in the project
are allowed as before. A plain `cd` is allowed as before.

A path Halo cannot place counts as outside: a word that still holds a `$`, a backquote or a `~` once `~`, `$HOME` and
`$PWD` are read (`cat $FOO/x`, `cat ~other/x`), a relative word in a folder Halo does not know
([above](#paths-in-a-bash-command)), a glob that climbs with `..` after its first wildcard (`cat */../../x.txt`), and
on Windows a network path and Git Bash's own folders (`ls /tmp`, [KNOWN-LIMITS.md](KNOWN-LIMITS.md#security)). Any
other glob is rated by the files it matches when Halo decides (up to 200; a link in the working folders that leads out
counts where it leads), and also by its literal folder when it matches nothing or more than 200, so `cat ../*/x.txt`
that matches only a file in the working folders is allowed. The words `xargs` hands to a reader count as outside too
(`cat list.txt | xargs cat`, `git diff --name-only | xargs cat`, `find -L . | xargs cat`: asked in `default` and
`acceptEdits`, refused in `plan` and `dontAsk`), unless the stage before it in the pipeline lists paths in the working
folders: `find` without `-L`, `-follow`, `-printf`, `-ls`, `-exec` or another option that prints or runs,
`git ls-files` without `--format`, `ls`, or a `grep` that lists the files it read (`-l` or `-L`), does not follow
links (no `-R`) and has no other option than value-less ones Halo knows (`-r`, `-i`, `-n` ...; not `-c`, `-e` or
`-m`). `find . -name '*.py' | xargs grep x`, `git ls-files | xargs wc -l` and `grep -rl x . | xargs wc -l` are allowed
as before (in `plan` refused, as before).

Inside are the working folders (an added one too), this session's tool-results folder, in plan mode the plan file, and
by their text `/dev/null`, `/dev/zero`, `/dev/random`, `/dev/urandom`, `/dev/stdin`, `/dev/stdout`, `/dev/stderr` and
`/dev/tty` (nothing else under `/dev`). The temp folder is not inside: that is Halo's own choice. A Read allow rule of
yours that covers the path (for a folder, the folder or what is in it) keeps the line allowed, also Halo's own choice;
a bare `Read` allow rule covers a path Halo cannot place too. For a line whose commands only read, the card's "Yes,
always" proposes a Read rule for each folder the line reads (`Read(//<folder>/**)`), which allows the line from then
on; for a line with a path Halo cannot place it proposes `Bash(<command>:*)` as before, and for any other line (`npm
test && cat /etc/x`, `echo $(cat /etc/x)`) a Bash rule for its other commands, which leaves the read outside asked. A
command one of your Bash allow rules names is left to that rule (`Bash(cat:*)` allows `cat /etc/x`), and a bare `Bash`
allow rule allows the line, as before. A wrapped command (`timeout 5 cat /etc/x`), one inside `$( )` (`echo $(cat
/etc/x)`) and the commands of a line whose other commands an allow rule of yours covers (`npm test && cat /etc/x`
under `Bash(npm:*)`) are read the same way, except in `plan`, which refuses them as before (it does not read them as
commands that only read); consent does not lift that refusal.

A workflow run's command consent lifts that ask for the agents it names, as it lifts every other ask a mode makes for
a command: such an agent can run any program, and a program reads any file. Without consent, and for an agent the
consent does not name, the line is refused where nobody can answer. Consent lifts no rule of yours that asks or
denies, and no Read, Glob or Grep outside the working folders. A program that opens files by itself is not read for
paths: [KNOWN-LIMITS.md](KNOWN-LIMITS.md#security).

## A PowerShell command's name

Since 3.6.0.46 Halo reads a PowerShell command word as PowerShell does, with its escape character and its quotes:
``G`et-Content .env`` and `G"et"-Content .env` are `Get-Content .env` for your deny, ask, Read and Edit rules, and
``R`emove-Item x`` and `r'm' x` meet a rule `PowerShell(Remove-Item:*)`. It joins a word's quoted parts only when
the rest of the word is letters, digits or `- _ . : \ / ~ * ?`. It also reads each line a second time, with the
`$( )` of a double-quoted string or here-string read as code, curly quotes (`“ ” „`, `‘ ’ ‚ ‛`) as quotes and
comments (`<# #>`, and a `#` that starts a word, to the end of its line) left out, and holds what it finds there
against the same rules: `Write-Output "$(New-Item x)"` meets a deny rule `PowerShell(New-Item:*)`. 3.6.0.45 gave
each of these examples the mode's answer (allowed in `auto`). An allow rule does not match a name written so: it
gets the mode's answer.

Since 3.6.0.46 deny, ask, Read and Edit rules also meet a command that PowerShell runs as a statement of its own with
no separator before it: after a keyword's block or condition (`if ($x) { 'a' } Remove-Item y`, and likewise after
`else`, `foreach`, `while`, `switch`, `try`, `function`, `class`, `workflow`, `configuration`, a loop label and
`param( )`), after a lone carriage return, and on the line after one that holds `--%` and a quote. They also meet the
command an assignment or a hashtable entry runs (`$c = Get-Content .env`), the one a `foreach` reads from
(`foreach ($l in Get-Content .env) { $l }`) and the one `return`, `throw` or `exit` is given. 3.6.0.45 gave each of
these the mode's answer: in `auto` it allowed `$c = Get-Content .env` under a deny rule `Read(.env)`. A deny rule on a
cmdlet so also refuses a line that assigns the cmdlet's output (`$files = Get-ChildItem *.py` under
`PowerShell(Get-ChildItem:*)`). A line Halo cannot read as PowerShell does (an unclosed quote or bracket, nesting
deeper than 16) is held against these rules in rougher pieces ([KNOWN-LIMITS.md](KNOWN-LIMITS.md#security)).

Since 3.6.0.48 a deny or ask rule on a name also meets, from PowerShell, the text of `bash -c '...'` (also `sh`,
`zsh`, `dash` and `ksh`, named by a path or with `.exe`) and the command line `wsl` runs (after its options, `--` or
a `~`), read as PowerShell reads it and as Halo reads a Bash line: under `PowerShell(python:*)`, `bash -c 'FOO=1
python x'`, `bash -c 'env python x'`, `wsl python x` and `wsl ~ python x` are refused, and `wsl --list` and `bash -c
'ls'` are decided as before. The same rules meet a call whose name is built from quoted text (`& ("New" + "-Item")
x`, ``& ("Ne`w" + "-Item") x``, `& ("{0}-{1}" -f "New","Item") x`), also with a group or a variable right after it
(`& ("New" + "-Item")(x)`, `& ("New" + "-Item")$x`), with a line break inside the group (`& ('New'+` on one line,
`'-Item') x` on the next) and after an assignment (`$r = & ("New" + "-Item") x`); a command word with a bracket right
after it (`New-Item(x)`, `&New-Item(x)`, `& 'New-Item'(x)`); a command after a resource block inside a
`configuration` (`configuration C { File f { } Remove-Item x }`, also after an attribute such as
`[DscLocalConfigurationManager()]`); and a command on the line after a `#` that follows an assignment's `=`, an
operator after it or a value (`$a=#'`, `$a=1+#'`, `$a=$b#'`, `[int]$x#'`), which PowerShell reads as the start of a
comment. In a command's arguments (`Write-Output a#b`) a `#` is text, as in PowerShell. 3.6.0.47 gave each of these
the mode's answer (allowed in `auto`). A call on another expression that holds no variable and no command (`&
("New","Item" -join "-") x`, `& ("New_Item".Replace("_","-")) x`) is asked about while you have any PowerShell deny
or ask rule (refused in `dontAsk`), as `iex` is; 3.6.0.47 allowed it in `auto` and refused it in `plan`, where it is
now asked. A name that exists only when the line runs (`& $n x`, `& (Get-Command New-I*) x`, `& "$p-Item" x`) is not
read. Past three nested `cmd /c`, `powershell -Command` or `Start-Process` texts, a line meets the first of your
PowerShell deny or ask rules, whatever program it names: under `PowerShell(New-Item:*)`, `cmd /c cmd /c cmd /c cmd /c
dir` is refused, where 3.6.0.47 allowed it in `auto`. Halo's reading of these lines was compared with the parser of
Windows PowerShell 5.1; PowerShell 7 and pwsh on Linux were not tried.

For Read and Edit rules, since 3.6.0.48 a PowerShell write to a target Halo cannot place (a `$` word other than
`$HOME`, `$env:USERPROFILE`, `$env:HOME` and `$PWD`, a group such as `(Join-Path $d .env)`, a splat such as `@p`)
meets the first Edit rule, as a Bash one does: under `Edit(.env)` as a deny rule, `Set-Content $f x`,
`Remove-Item $tmp` and `python -m unittest | Out-File $env:TEMP\o.txt` are refused in every mode, where 3.6.0.47
allowed them in `auto`. The second word of `Set-Content` and `Add-Content` is their value, not a path:
`Set-Content out.txt $x` is decided as before. After a folder change Halo cannot follow (`Set-Location $d`,
`Set-Location (Join-Path $PWD secret)`, a location piped in such as `'secret' | Set-Location`, and a `Set-Location`
or `Push-Location` with no path word), a relative reader's or writer's word meets the first Read or Edit rule:
`Push-Location; Get-Content a.txt` is refused under `Read(secret/**)` as a deny rule, where 3.6.0.47 allowed it in
`auto`. A folder that `Remove-Item`, `Move-Item`, `Rename-Item` (its item named by position or by `-Path`) or
`[IO.Directory]::Delete` / `::Move` takes away is held with every file and folder in it, and a copy or move into a
folder by the name it lands under. A wildcard word is listed as PowerShell lists it: its `*` names a dot file too
(`Get-Content secret/*` meets `Read(secret/.env)`, which 3.6.0.47 allowed in `auto`), and `[!a]` is the set of `!`
and `a`; a word that names nothing here or more than 200 files, or a set Halo cannot read (`[z-a]`), is held by its
folder, as for Bash. With no Read or Edit path rule nothing changes. What stays open is on
[KNOWN-LIMITS.md](KNOWN-LIMITS.md#security).

## Command consent

For one workflow run you can let named agents run commands without being asked
([STUDIO-workflows.md](STUDIO-workflows.md#commands-without-asking-for-one-run-36032)). Consent does not let a command
run that writes where an ask rule of yours for changes points, where Halo can read that place in the command's own
text: under an ask rule `Edit(protected/**)`, `echo checked >> protected/ledger.txt` and
`Add-Content protected/ledger.txt checked` stay asked, so they are refused where nobody can answer. Since 3.6.0.46,
while you have such a rule, the same holds for a Bash command that writes to a target Halo cannot place (a `$VAR` it
cannot resolve, a `$( )`, a backquote): `echo checked >> $F`, `echo checked >> "$DIR/ledger.txt"`,
`pytest -q 2>&1 | tee $LOG` and a loop's `cp "$f" "$f.bak"` stay asked, and 3.6.0.45 let them run. It also holds for a
PowerShell command that writes to the rule's place after a keyword's block or with its output assigned
(`if ($ok) { 'a' } Add-Content protected/ledger.txt checked`), which 3.6.0.45 let run too. Since 3.6.0.48 it also
holds for a PowerShell command that writes to a target Halo cannot place (`Add-Content $f checked`,
`python -m unittest | Out-File $env:TEMP\o.txt`; it places `$HOME`, `$env:USERPROFILE`, `$env:HOME` and `$PWD`):
they stay asked, and 3.6.0.47 let them run. A write to another file (`echo checked >> out.txt`,
`python -m unittest > /tmp/out.$$`, `Set-Content notes.txt x`) runs under consent as before. With no ask rule for
changes, consent lets each of these run, but not one an Edit deny rule refuses: since 3.6.0.48 that includes a
PowerShell write to a target Halo cannot place. The refusals added in 3.6.0.46 and 3.6.0.48 are tested on stand-ins
only, in the engine's own check of a command's writes (the Bash one and the 3.6.0.48 PowerShell one as consent reads
it, under an ask rule; the 3.6.0.46 PowerShell one under a deny rule): no real run has shown any of them.

## The git and gh commands that only read

Every mode allows a Bash command that only reads on paths in the working folders, but `plan` only where each of its
parts is a read-only command as it is written: it refuses one wrapped in another command (`timeout 5 cat x.txt`), fed
by `xargs` or led by a variable setting (`FOO=1 cat x.txt`), wherever it reads (the table is on
[ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md#permissions-grammar-modes-and-what-auto-means-here)).
Since 3.6.0.46 none of these counts as one, so each is asked in `default` and `acceptEdits` and refused in `plan` and
`dontAsk` (`auto` allows it): a `git`, `gh` or `find` command with a `$'..'` quote (`echo` and `cat` with one are
decided as before); `git ls-remote --upload-pack` or `--exec`, abbreviated too (`--upl=`); `git grep` with
`--open-files-in-pager` abbreviated (`--open=`) or with `O` in a word of short flags (`git grep -nO foo`), where
`-O` alone and the option in full did not count before; `git stash list` or `show` with `--output=`, `--ext-diff` or
`-O`; `git reflog expire`, `delete` or `drop`; `git remote -v` or `--verbose` followed by a subcommand other than
`show` (`git remote -v set-url origin <url>`, `-v add`, `-v remove`, `-v rename`, `-v prune`, `-v update`), which
3.6.0.45 read as a listing; `gh auth status -t` or `--show-token`; a `git` or `gh` command after
`BROWSER=`, `GH_BROWSER=`, `GH_CONFIG_DIR=`, `GH_FORCE_TTY=`, `SSH_ASKPASS=`, `SSH_ASKPASS_REQUIRE=` or
`XDG_CONFIG_HOME=` (an allow rule for the command alone, such as `Bash(gh pr list:*)`, does not match it then); and
every git command after a `cd` Halo cannot follow (on Windows `cd /tmp && git status` too), or in a repository whose
own config names a program or whose hooks folder holds a `post-index-change` hook.

That repository is the one git finds from the command's folder: a `.git` folder that git does not take (an empty
one) is passed over, and the search goes on upward. Its own config is `.git/config`, a worktree's or a submodule's;
your global and system git config are not read. It names a program when it sets `core.fsmonitor` to one (a boolean
or a number is git's own), `core.pager`, `core.alternateRefsCommand`, a diff, textconv or filter driver
(`git lfs install --local` writes one), among others, or includes another file (`include.path`,
`includeIf.<...>.path`: Halo does not read it). The hooks folder is `.git/hooks`, or the folder a local
`core.hooksPath` names (one that starts with `~` or `%(`, or is empty, counts as holding the hook). The keys git uses
only to reach a remote (`core.sshCommand`, `credential.helper`, `core.askPass`, `core.gitProxy`,
`remote.<name>.uploadpack`, `protocol.allow` set to `always` or `user`) count for `git ls-remote`, for
`git remote show` without `-n` and, in a partial clone (`remote.<name>.promisor`, `partialclonefilter`), for every
git command; `git remote`, `git remote -v` and `git remote show -n` contact no remote. In a repository whose config
names a program, `git status` is asked in `default`, an allow rule `Bash(git status:*)` allows it in `default`,
`acceptEdits` and `dontAsk`, and `plan` refuses it with the line that the command writes.

Since 3.6.0.48 the same holds for a gh command that only reads (`gh pr view`, `gh pr status`, `gh pr list`,
`gh issue list`, `gh repo view`, `gh run list`, `gh auth status` and the others): in a repository whose own config
names a program or whose hooks folder holds a `post-index-change` hook it is asked in `default` and `acceptEdits`
and refused in `plan` and `dontAsk` (`auto` and `bypassPermissions` allow it), where 3.6.0.47 allowed it in every
mode. A gh command after a `cd` Halo cannot follow (`cd $X && gh pr view 1`) is decided so in every folder, a
plain repository and a folder that is no repository too, as `cd $X && git status` already was. An allow rule of
yours (`Bash(gh pr status:*)`) allows it again in `default`, `acceptEdits` and `dontAsk`, not in `plan`. The keys
git uses only to reach a remote do not count for gh, except in a partial clone; gh's own config is not read
([KNOWN-LIMITS.md](KNOWN-LIMITS.md#security)). A git or gh word written with quotes or a backslash the shell
removes (`g''it status`, `g''h pr status`, `g\h pr status`) counts as git or gh for this check (3.6.0.48);
3.6.0.47 allowed those spellings there in every mode. Since 3.6.0.48 the submodules read include a nested
repository that the index records with no `.gitmodules` entry (one added with `git add`); a split index
(`git update-index --split-index`) is read with the shared index it names, and a repository whose index Halo
cannot read (among them a split index whose shared index is missing) counts as one whose config names a program.
Also since 3.6.0.48 a Git LFS extension (`lfs.extension.<name>.clean` or `.smudge`) names a program, a Git LFS
custom transfer agent (`lfs.customtransfer.<name>.path`) is one of the keys git uses only to reach a remote, and
those keys count for a git command with `--filters` too (`git cat-file --filters`, which runs the filters, Git LFS
among them). A gh command with `--web`, or with the short flag `-w` (`gh pr view 12 -w`; not `gh run list -w`,
which names a workflow), opens your browser and is not one that only reads in any folder (3.6.0.48;
`--web=false` counts too): it is asked in `default` and `acceptEdits` and refused in `plan` and `dontAsk`, where
3.6.0.47 allowed it; an allow rule of yours for the command (`Bash(gh pr view:*)`) allows it outside `plan`.
