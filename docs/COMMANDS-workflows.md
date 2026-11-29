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
```

`halo workflows run` says how the run ended, whether its task was done and how that is known
([STUDIO-workflows.md](STUDIO-workflows.md#how-a-run-ended-whether-it-did-the-task-and-how-that-is-known-36032)),
and exits **0** for a success, **1** when it did not run to its end or could not start, **2** when it ran to its end and its task is not
met or not known, **3** when its task is met (or it has no check) but a refused call blocked a step.
`--allow-commands` names agents of this workflow that run commands without asking you, for this run only (off by
default; a name not of the workflow, an agent with no command tool, or the option with no name at all, is an error
before anything runs); a deny rule,
an ask rule of yours and every other limit still hold, and a command can reach outside the folder it runs in
([what it allows](STUDIO-workflows.md#commands-without-asking-for-one-run-36032)).

`enable`, `disable` and `when` went with the board of squares (3.6.0.0 R5): the map says when main hands a workflow
work.

## `halo workflow`, `halo blocks` (gone in 3.6.0.0)

(3.6.0.0 R5) Each prints one line and exits 0: `halo workflow` -- "use halo workflows"; `halo blocks` -- "shipped workflows:
halo workflows new <name> --from <a shipped one> (halo workflows list)". A pack's Orchestra workflow still compiles to a goal run:

### `halo orchestra new --workflow`

`halo orchestra new --workflow <pack>/<name> [--input K=V ...]` makes the
compiled run without starting it (`halo orchestra run <run>` starts it).
