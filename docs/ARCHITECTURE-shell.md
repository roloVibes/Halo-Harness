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

After a `cd` Halo cannot follow (`cd "$DIR"`, `cd -`, `popd`; on Windows also `cd /`, `cd /tmp`, `cd /usr/bin` and a
`cd` that climbs past the drive's root, since Git Bash's `/`, `/usr` and `/tmp` are its own folders) Halo does not
know the folder. Since 3.6.0.46 a reader's relative file word there meets every Read rule: under `Read(~/.ssh/**)`,
`cd "$DIR" && cat notes.txt` is refused in every mode, where 3.6.0.45 allowed it, and under the same rule as an ask
rule it is asked about in `default`, `acceptEdits`, `plan` and `auto`, refused in `dontAsk` and allowed in
`bypassPermissions`, as with any ask rule. A writer's relative word there meets every Edit deny rule. Write the folder
out (`cd src && cat notes.txt`) to have the word read in it.

Halo holds what a Bash command writes or removes (a redirect's target, and the targets of `tee`, `cp`, `mv`, `rm` and
the other writers [ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md) lists) against your Edit deny rules.
Since 3.6.0.46 a target that still holds a `$VAR` Halo cannot resolve, a `$( )` or a backquote meets every Edit deny
rule: under `Edit(.env)`, `echo x > $LOG`, `echo x >> logs/$(date +%F).log` and a loop's `cp "$f" "$f.bak"` are
refused in every mode, where 3.6.0.45 asked in `default` and allowed in `auto`. `$$`, `$?`, `$!` and `$#` are read as
digits (`echo x > /tmp/out.$$` is decided as before), and `"$HOME/notes.txt"` as the path it names. A write target
with glob characters is expanded, and each file it names is held against your Edit rules: `cp x.txt .e*` meets
`Edit(.env)` (3.6.0.45 asked in `default` and allowed in `auto`). A pattern that names no file, names more than 200
or is one Halo cannot list as bash does is held by the folder written before its first glob character, as a reader's
glob word is: `rm [[:alpha:]]otes.txt` meets `Edit(notes.txt)`. With a `build/.env` and other files in `build`,
`rm -rf build/*` is not held to `Edit(.env)`: as in bash, its `*` names no dot file. With no Edit path rule nothing
changes, and an Edit ask rule does not ask about a shell write ([KNOWN-LIMITS.md](KNOWN-LIMITS.md#security)).

Halo lists the files a glob word names to hold them against your Read rules. Since 3.6.0.46 it reads bash's `[^x]`
as `[!x]`, and a glob word it cannot list as bash does (a class such as `[[:alpha:]]`, an extended pattern such as
`@(x)`), one that matches nothing and one that matches more than 200 files are held by the folder written before the
pattern: a Read rule for a file the word can reach from there meets it (under `Read(~/.ssh/**)`,
`cat ~/.ss[[:alpha:]]/id_rsa` is refused), and for `grep -r` and the other readers that walk folders, any Read rule
for a file below that folder does (under `Read(.env)`, `grep -rn foo *.md` with no `.md` file is refused, as
`grep -r foo` already was).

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
(`if ($ok) { 'a' } Add-Content protected/ledger.txt checked`), which 3.6.0.45 let run too. A write to another file
(`echo checked >> out.txt`, `python -m unittest > /tmp/out.$$`) and a PowerShell write to a target Halo cannot place
(`Add-Content $f checked`, `python -m unittest | Out-File $env:TEMP\o.txt`; it places `$HOME`, `$env:USERPROFILE`,
`$env:HOME` and `$PWD`) run under consent as before. With no ask rule for changes, consent lets each of these run.
The two refusals added in 3.6.0.46 are tested on stand-ins only, in the engine's own check of a command's writes
(the Bash one as consent reads it, under an ask rule; the PowerShell one under a deny rule): no real run has shown
either refusal.

## The git and gh commands that only read

Every mode allows a Bash command that only reads (the table is on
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
