# Commands: workflows

Read this when you list, show, make, try or run a workflow from the command line (`halo workflows`).

Part of [Commands](COMMANDS.md), which lists every part.

## `halo workflows`

(3.6.0.0 R5) Your workflows: one file each in `~/.halo/crew/workflows/` (workflow/1: your agents in steps, in order;
side by side ones work at the same time; Repeat until), a trusted project's in `.halo/crew/workflows/`, and the
ones that ship with Halo (code, plan, review, research, media, test-first, bug-fix, idea-check; read-only, copy one to
make it yours: [what each does](STUDIO-workflows.md#what-ships-with-halo)). Studio's Agents -> 2
· Workflows is the full editor ([CREW-FORMATS.md](CREW-FORMATS.md)); when main hands a workflow work is a line on the
map (`halo maps`, Agents -> 3 · Map).

```sh
halo workflows list                                  # yours, this project's, then the ones that ship with Halo
halo workflows show review                           # its file, and the maps it is on
halo workflows new my-review --from review           # one of yours: a copy (or, without --from, a blank one-step one)
halo workflows copy review                         # your own copy (my-review), to edit; --as names it (3.6.0.0 R5d)
halo workflows edit my-review                        # your $VISUAL / $EDITOR on your file; else Studio on it
halo workflows try my-review "review the login change"   # on a throwaway copy of this repo, step by step, with its cost
halo workflows run my-review "review the login change"   # here, for real, on the step runner (each step's agents as
                                                         # children of a session on your default model)
halo workflows run my-review "review it" --allow-commands tester   # tester runs commands without asking, this run only
halo workflows run my-review "review it" --hold-before 2   # asks you on the terminal before step 2 runs (3.6.0.37)
```

`halo workflows run` says how the run ended, whether its task was done and how that is known
([STUDIO-workflows.md](STUDIO-workflows.md#how-a-run-ended-whether-it-did-the-task-and-how-that-is-known-36032)),
in the receipt's words, and its last line says them again with its exit code (`ran to its end · task: not known ·
verified: none (a check could not run) · not a success · exit 2`; since 3.6.0.44 these words hold no count: how many
commands were refused is on the receipt's second line and on each step's own line). Its exit codes, in the same
sentences as `halo workflows run --help` and Studio's page:

- **0** a success: it ran to its end, its task was met or it has no check, and no refused call blocked a step
- **1** it did not run to its end (it failed, stopped at a cap or was stopped by you), or it could not start
- **2** it ran to its end and its task was not met or is not known; a check that could not run (the commands of the
  agent that answered it were refused) leaves the task not known, so it gives 2
- **3** it ran to its end and its task was met or it has no check, but a refused call blocked a step

Halo's own errors also exit 2, each with one line and without a run's end words: before the command is reached,
when Halo's own folder cannot be read, written or made (no run existed then); and while a command runs, when a file
of Halo's own cannot be read or written or a setting cannot be saved. A run that ran to its end always prints its
end words as its last line.

A stop from the keyboard (Ctrl+C; Ctrl+Break too on Windows) while `halo workflows run` runs ends the run as `stopped
by you`, so it did not run to its end and gives **1**: what it started is ended, its receipt is written and printed with
the same words (`stopped by you · task: not known · verified: none · not a success · exit 1` when no check had settled
the task), no traceback is shown, and a second stop while it ends ends it at once, still with 1 (`halo workflows try`
stops its throwaway run the way Studio's Stop does and exits 1 too).

`--allow-commands` names agents of this workflow that run commands without asking you, for this run only (off by
default; a name not of the workflow, an agent with no command tool, or the option with no name at all, is an error
before anything runs); a deny rule,
an ask rule of yours and every other limit still hold, and a command can reach outside the folder it runs in
([what it allows](STUDIO-workflows.md#commands-without-asking-for-one-run-36032)).

`--hold-before N` (3.6.0.37) holds the run before step N (2 or later; step 1 cannot hold; one step a run): before
that step runs, the terminal asks `Step N (<name>) waits for you. Go on? [y/N] `, and only y goes on; anything else,
or a stop from the keyboard, ends the run as stopped (exit 1). With no terminal to ask (its input or output is not a
terminal) a run given a hold does not start: `<workflow> did not start: step N (<name>) waits for you, and this run
has no one to ask (no terminal)`, exit 1, no model is called. A step its "When it runs" skips holds nothing. The hold
is not kept anywhere and is not a field of a workflow file
([a hold before one step](STUDIO-workflows.md#a-hold-before-one-step-36037)).

`enable`, `disable` and `when` went with the board of squares (3.6.0.0 R5): the map says when main hands a workflow
work.

## `halo workflow`, `halo blocks` (gone in 3.6.0.0)

(3.6.0.0 R5) Each prints one line and exits 0: `halo workflow` -- "use halo workflows"; `halo blocks` -- "shipped workflows:
halo workflows new <name> --from <a shipped one> (halo workflows list)". A pack's Orchestra workflow still compiles to a goal run:

### `halo orchestra new --workflow`

`halo orchestra new --workflow <pack>/<name> [--input K=V ...]` makes the
compiled run without starting it (`halo orchestra run <run>` starts it).
