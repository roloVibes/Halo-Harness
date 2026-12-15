"""halo_harness.update_cli -- `halo update` (Halo 2.0.2 round 6). `cmd_update`
is the argv-parsing entry point `cli.py` dispatches `argv[0] == "update"` to;
`apply_update()` is the reusable half (no argv) that `cli.py`'s own `/update`
restart handoff calls directly once the TUI has already quit. Every real
action goes through `update.run`/`update.other_halo_pids`/`update.
latest_available`, all three seams a test fakes -- this module never shells
out or opens a socket on its own. What it stops before an install is
update_stop.py's (3.2.2.0 R3).
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path
from typing import Optional

from halo_harness import update as upd
from halo_harness.update_note import cache_note  # 3.3.16.0: a cached answer says so


def _retarget_spec(spec: Optional[str], to: str) -> Optional[str]:
    """`--to <ref>`: only meaningful for a `git+URL[@rev]` spec (a real
    uv-tool/pipx/pip install) -- a checkout kind's own reinstall is always
    `git pull`, which has no "spec" to retarget at all, so this is a no-op
    there (the caller's own `cmd.replace(...)` then has nothing to
    replace, which is fine: `--to` simply does not apply to that kind)."""
    if not spec or not spec.startswith("git+"):
        return spec
    return f"{spec.split('@', 1)[0]}@{to}"


def _retarget_cmd(cmd: str, spec: Optional[str], to: str) -> str:
    """`cmd` with its git+ spec moved to `to`, and the requirements.lock
    constraints URL (same repo, same ref) moved with it."""
    retargeted = _retarget_spec(spec, to)
    if retargeted and retargeted != spec:
        cmd = cmd.replace(spec, retargeted)
    return re.sub(re.escape(upd.RAW_BASE) + r"/[^/\s\"]+/requirements\.lock",
                  upd.constraints_url(to), cmd)


def _to_names_installed(to: str, build: dict, avail: dict) -> bool:
    """3.6.0.39: on an install that IS the commit on offer, does `--to X` name that same build? Only two spellings
    say so for certain: the ref on offer itself (the newest tag on stable, the branch on main), and the installed
    commit (7 to 40 hex digits). Anything else -- an older tag, another branch, another commit -- is a move the
    person asked for; a wrong "no" here only installs the same build again, a wrong "yes" installs nothing."""
    if to == avail.get("ref"):
        return True
    from halo_harness.update_plan import _HEX_RE
    mine, asked = (build.get("commit") or "").lower(), to.lower()
    return bool(mine) and bool(_HEX_RE.match(asked)) and asked.startswith(mine)


def main_pin_move(channel: Optional[str], avail: dict, kind: dict, to: Optional[str], build: dict) -> Optional[str]:
    """3.6.0.39 S: the ref a plain update on the main channel moves a git install pinned to a release tag or a commit
    (7 to 40 hex) to -- the ref on offer, the default branch -- else None. Installed again as pinned it is the same
    build: main's check (anything but the installed commit) failed and the old install was put back, every run.
    `cmd_update` and `/update` (update_detached.reinstall_cmd) both ask this. The ref is never handed to
    `expectation`: as a target it would be a label with no check."""
    spec, rev = str(kind.get("spec") or ""), str(build.get("requested_revision") or "")
    if to or channel != "main" or not avail.get("ref") or not rev or not spec.startswith("git+"):
        return None
    if not spec.endswith(f"@{rev}"):
        return None
    from halo_harness.update_plan import _HEX_RE
    return avail["ref"] if upd._TAG_RE.match(rev) or _HEX_RE.match(rev.lower()) else None


def _to_refusal(to: str, kind: dict, cmd: Optional[str], build: dict) -> Optional[str]:
    """3.6.0.39: the one line for `--to X` on an install whose command X cannot aim, else None. A uv, pipx or pip
    install from git carries `@X` once the command is moved; a clone the installers left on a tag carries
    `checkout --detach X`. A clone on a branch is moved with `git pull` whatever X is, an install from an archive or
    a folder installs the same source again, a plain source directory has no command. There a run used to stop every
    other halo program and then fail its version check and put the old install back -- or, for a branch name (which
    gets no check), say done having moved nothing. `--to <the clone's own branch>` is what the pull does: allowed."""
    if cmd and (f"@{to}" in cmd or "checkout --detach " in cmd):
        return None
    name, spec = kind.get("kind") or "unknown", kind.get("spec") or "?"
    if cmd and name in ("editable_checkout", "dir_checkout", "bare_checkout"):
        if to == build.get("branch"):
            return None
        why = f"it is a clone on a branch ({spec}), which `halo update` moves with `git pull`"
        do = f"in that clone, check out {to} yourself and install from it again"
    elif cmd:
        why = f"it was not installed from git ({name}: {spec}), so the same source would be installed again"
        do = f"install {to} from the repository instead (docs/INSTALL.md)"
    else:
        why = f"it runs from a plain source directory ({spec}) with no git metadata"
        do = "replace the directory"
    return f"halo update: --to {to} cannot move this install: {why}. Nothing was stopped or installed; {do}."


def _print_report(build: dict, avail: dict, lines: list, count, cmd: Optional[str], *,
                   ordering: Optional[bool] = None, show_cmd: bool = True, to: Optional[str] = None) -> None:
    print(f"installed: {upd.format_version_line(build)}")
    if avail.get("commit"):
        ref = f", {avail['ref']}" if avail.get("ref") else ""
        # Halo 2.0.2 round C: `ordering` is `upd.commit_is_ancestor`'s own
        # three-way answer -- False means a real local checkout CHECKED
        # this and confirmed the installed commit is NOT behind it (a
        # diverged/rebased-backward history, or a deliberately different
        # ref); True or None (no checkout to ask, or confirmed a clean
        # ancestor) both keep the plain "available" wording that already
        # implies "ahead of you", unchanged.
        label = "differs from" if ordering is False else "available"
        print(f"{label} ({avail.get('channel', '?')}): {avail['commit']}{ref}{cache_note(avail)}")
    else:
        print(f"available ({avail.get('channel', '?')}): unknown ({avail.get('reason') or 'no reason given'})")
    if lines:
        print(f"{count if isinstance(count, int) and count > len(lines) else len(lines)} commit(s):")
        for line in lines:
            print(f"  {line}")
    elif count:
        print(f"{count} commit(s) ahead (no local checkout here to list them one by one)")
    if show_cmd:
        # 3.0.2.0: this is what `halo update` runs for you, not a command
        # to copy (it read as one, and its `&&` is not PowerShell 5.1).
        # 3.6.0.39: with --to the command to type carries it (a plain `halo update` moves to the newest instead).
        how = f"halo update --to {to}" if to else "halo update"
        print(f"to apply: {how}  (it runs: {cmd or 'unknown -- could not determine how halo was installed'})")


def older_release(build: dict, avail: dict, channel: Optional[str]) -> Optional[str]:
    """3.6.0.0 R13: the stable release on offer is OLDER than this build (a main-line build ahead of the last tag),
    or the same version from another line: the plain sentence that says so, else None. Versions are compared, never
    commit counts between two lines that do not lead to each other (a laptop's `--check` said the older release was
    "3 commit(s) ahead")."""
    from halo_harness.update_plan import tag_version, version_key
    if channel != "stable" or not avail.get("commit") or not build.get("commit"):
        return None  # 3.6.0.0 R13 (judge): a build whose commit is unknown (an archive install) is not "older"
    if build.get("commit") == avail.get("commit"):
        return None
    offered = tag_version(avail.get("ref"))
    mine, theirs = version_key(build.get("version")), version_key(offered)
    if mine is None or theirs is None or theirs > mine:
        return None
    if theirs == mine and (build.get("requested_revision") or "") == avail.get("ref"):
        return None  # a stable install of that very tag: the ordinary commit comparison stands
    word = "OLDER than" if theirs < mine else "the same version as, but not the commit of,"
    return (f"the newest release, {offered}, is {word} this build ({build.get('version')}, "
            f"{build.get('commit') or '?'}); `halo update` would move you back. `halo update --channel main` follows "
            f"the main line; `halo update --to {avail.get('ref')}` moves back on purpose")


def ahead_of_offer(build: dict, avail: dict, channel: Optional[str], checkout: Optional[Path]) -> Optional[str]:
    """3.6.0.0 fix: the checkout's git says the commit on offer is an ANCESTOR of this build (release.py's version
    commit on rc/<version>, a local commit ahead of its branch): the plain sentence that says so -- nothing to apply,
    and applying would move this build back -- else None (no checkout to ask, the same commit, or no such order)."""
    mine, theirs = build.get("commit"), avail.get("commit")
    if not mine or not theirs or mine == theirs:
        return None
    if upd.commit_is_ancestor(theirs, mine, checkout=checkout) is not True:
        return None
    where = avail.get("ref") or channel or "the main line"
    return (f"this build ({mine}) is ahead of {where} ({theirs}): the offer is older, nothing to apply; "
            f"`halo update --to {where}` moves back on purpose")


def _exit_code(build: dict, avail: dict) -> int:
    if not avail.get("commit") or not build.get("commit"):
        return 1
    return 0 if build["commit"] == avail["commit"] else 10


def _stop_or_refuse(keep_running: bool, skip=()) -> "Optional[bool]":
    """3.2.2.0 R3: before the install, every process of this install that
    still runs (update_stop.lingering: the registry, then the scan) is
    stopped, one line each -- or, with `keep_running`, named with the
    command that stops it and the update refused (None). Returns whether
    the supervisor was running (it is started again after the install)."""
    from halo_harness import update_stop
    if keep_running:
        named = update_stop.refusal_lines()
        if named:
            print("halo update: not installing -- these halo processes still run (--keep-running):", file=sys.stderr)
            for row in named:
                print(row, file=sys.stderr)
            return None
        return False
    # 3.6.0.25 G: each line as it is made (a Claude Code bridge's line before it is ended)
    _lines, supervisor = update_stop.stop_lingering(skip=skip, say=lambda row: print(f"halo update: {row}"))
    return supervisor


launch = None  # 3.6.0.0 R13: the seam a test replaces -- launch(plan) -> exit code (default update_plan.launch)


def _launch(plan: dict) -> Optional[int]:
    if launch is not None:
        return launch(plan)
    from halo_harness import update_plan as UP
    return UP.launch(plan)


def _held(force: bool) -> list:
    """Windows: the other processes of this install still running after the stop (all of them with --force):
    the updater waits for them and installs nothing while one still holds the files."""
    if os.name != "nt":
        return []
    try:
        return [{"pid": r["pid"], "what": r.get("what") or "halo"} for r in upd.other_halo_processes()]
    except Exception:
        return []


def apply_update(*, cmd: Optional[str] = None, force: bool = False, keep_running: bool = False,
                 expect: Optional[dict] = None) -> int:
    """3.6.0.0 R13: hands the install to the standalone updater (update_runner.py, started by update_plan.launch
    with a Python outside this environment): it never runs from inside the environment it replaces, it checks that
    `halo --version` answers the new version (`expect`, update_plan.expectation) and, when the install or that
    check fails, puts back what was installed (update_plan.previous_install) and says so in one line.
    3.2.2.0 R3: first stops every other process of this install (Studio,
    background runs, schedule fires, the supervisor -- started again after
    the install -- and other halo sessions) and says what it stopped;
    `keep_running=True` refuses instead, naming each one; `force=True`
    stops nothing and installs anyway (scripts; on Windows the updater still waits for, and then refuses over,
    a halo that holds the files)."""
    # Halo 2.0.3 fix pass C-1 (review finding 3): checked first -- an apply is a real, network-reaching reinstall,
    # never a background check, so offline mode answers an error instead of silently skipping.
    from halo_harness.providers.http import format_offline_refusal, offline_mode_enabled
    if offline_mode_enabled():
        print(f"halo update: {format_offline_refusal('the update server')}", file=sys.stderr)
        return 1
    from halo_harness import update_plan as UP
    if launch is None:  # 3.6.0.0 R13 (judge): every reason the updater cannot start, BEFORE anything is stopped
        why = UP.launch_refusal()
        if why:
            print(why, file=sys.stderr)
            return 1
    # a Studio or supervisor that opened this halo: never stopped from inside its own tree (that ends this halo
    # too) and never waited on as this halo's launcher; named now, stopped by the updater once this halo exited
    openers = upd.halo_openers()
    from halo_harness.children import start_time
    for o in openers:  # jb10: identity as seen in the process table now; the updater ends one only while it holds
        o.setdefault("start_time", start_time(o["pid"]))
    openers = upd.confirm_rows(openers, upd.halo_openers)  # 3.6.0.1: still that program after the read
    from halo_harness.update_runner import unproven_stop_words
    for o in openers:  # 3.6.0.1: worded from the fact the updater acts on (no start time: never ended by number)
        print(f"halo update: {'Studio' if o['what'] == 'studio' else 'the supervisor'} (pid {o['pid']}) opened this "
              f"halo; " + ("the updater stops it once this halo has exited" if o.get("start_time")
                           else unproven_stop_words(o["pid"], os.name == "nt")))
    supervisor = False
    if not force:
        supervisor = _stop_or_refuse(keep_running, skip=[o["pid"] for o in openers])
        if supervisor is None:
            return 1
    before = upd.installed_build()
    kind = upd.install_kind()
    if cmd is None:
        cmd = kind.get("reinstall_cmd")
    if not cmd:
        if kind.get("kind") == "source_dir":
            # Halo 2.0.2 round 6/C: a plain source directory (no .git, no dist metadata) has nothing to pull or
            # reinstall through -- said plainly instead of the generic "could not determine" below.
            print(f"halo update: running from a plain source directory ({kind.get('spec')}) with no git "
                  f"metadata -- replace the directory to update", file=sys.stderr)
        else:
            print("halo update: could not determine how halo was installed -- nothing to run", file=sys.stderr)
        return 1
    # Finding 3: a checkout kind's `spec` is the real checkout directory (never a bare "." -- see
    # update.install_kind) -- running there, not in whatever directory `halo update`/`/update` was invoked
    # from, is what makes the git pull (and the reinstall's own path argument) land on the right repo. An
    # installed-package kind's `spec` is a URL/git+spec, not a real local directory, so `cwd` stays None
    # there and the command runs from wherever, same as before.
    spec = kind.get("spec")
    cwd = spec if spec and Path(spec).is_dir() else None
    from halo_harness import update_install as UI  # 3.3.16.0: the lock fetched by halo, --native-tls on a cert failure
    from halo_harness.update_stop import restart_supervisor
    current_cmd = kind.get("reinstall_cmd")
    cmd, note = UI.pin_locally(cmd)  # 3.4.1.2 (PACKS-10): (None, the line) when the lock was not fetched
    if note:
        print(note, file=sys.stderr if cmd is None else sys.stdout)
    if cmd is None:  # nothing is installed; what was stopped for the install starts again
        print(f"halo update: installed {upd.format_version_line(before)}")
        print(restart_supervisor()) if supervisor else None
        return 1
    # 3.6.0.0 R13: what is installed now, exactly, so the updater can put it back
    lock = UP.freeze_lock(UP.run_dir() / UP.LOCK_NAME)
    restore = UP.previous_install(kind, before, current_cmd, str(lock) if lock else None, direct_url=upd._direct_url())
    windows = os.name == "nt"
    plan = UP.build_plan(cmd=cmd, cwd=cwd, before=before, expect=expect or {"label": "the newest"}, restore=restore,
                         wait_pids=[os.getpid(), *upd.halo_ancestors()] if windows else [],
                         stop_pids=[o["pid"] for o in openers],
                         held=_held(force), restart_supervisor=bool(supervisor), windows=windows,
                         stop_starts={o["pid"]: o.get("start_time") for o in openers},
                         stop_what={o["pid"]: "Studio" if o["what"] == "studio" else "the supervisor" for o in openers},
                         force=force)
    code = _launch(plan)
    if code is None:  # the updater did not start: nothing was installed
        print(restart_supervisor()) if supervisor else None
        return 1
    return code


def cmd_update(argv: "list[str]") -> int:
    parser = argparse.ArgumentParser(prog="halo update", add_help=True,
                                      description="Check for, or apply, a halo update.")
    parser.add_argument("--check", action="store_true", help="Report only -- never reinstalls")
    parser.add_argument("--to", default=None, metavar="TAG_OR_BRANCH_OR_COMMIT",
                         help="Pick an exact revision instead of the channel's latest")
    parser.add_argument("--channel", choices=["stable", "main"], default=None,
                         help="stable tracks the newest v* tag, main tracks the branch halo came from")
    parser.add_argument("--force", action="store_true",
                         help="Install without stopping anything, even while other halo processes run (scripts)")
    parser.add_argument("--keep-running", action="store_true",
                        help="Stop nothing: name each halo process still running and the command that stops it, "
                             "and do not install")
    parser.add_argument("--refresh", action="store_true",
                        help="(always on now -- kept for compatibility) ignore the cache, always check live")
    # 2.0.6 round 8 (the v2.0.4 review's item 7, the verification half):
    # refuse to install a target tag whose GitHub release has no
    # checksums.txt asset -- every release.py-built tag carries one
    # (the tag's own git archive + its sha256); a missing one means a
    # broken or foreign release, not something to install unverified.
    parser.add_argument("--no-verify", dest="verify", action="store_false",
                        help="Skip the target tag's release-checksums check before installing")
    args = parser.parse_args(argv)
    # A config.json that does not parse is said first, in cli.main's one line with exit 2 (review item 84) -- `--check`
    # writes nothing any more (3.6.0.0 R13), so the strict read is asked for here, never left to a write.
    from halo_harness.theme import _config_path, _load_config_for_write
    _load_config_for_write(_config_path())  # raises CorruptConfigError; reads only
    from halo_harness.update_plan import take_unseen_line
    last = take_unseen_line()  # 3.6.0.0 R13: what the last updater did, said once (Windows runs it in its own window)
    if last:
        print(f"last update: {last.removeprefix('halo update: ')}")
    if args.channel and not args.check:  # 3.6.0.0 R13: --check reports only and writes nothing, ever
        from halo_harness.theme import set_config_value
        set_config_value("update.channel", args.channel)
    build = upd.installed_build()
    channel = args.channel or upd.default_channel(build)
    # Halo 2.0.2 round C: "an explicit --check or /update always queries
    # (5 s cap) with the cache only as the fallback" -- ANY invocation of
    # `halo update` (--check or not) is explicit by definition, so this
    # no longer waits for --check specifically before always-refreshing
    # (that flag is now a no-op, kept only so an existing script that
    # passes it still runs); the cache-first path is `update.cache_ttl_s`
    # alone now, for the passive startup note only (see latest_
    # available's own docstring).
    avail = upd.latest_available(channel, refresh=True)
    from halo_harness.update_checkout import pick_target
    kind = upd.install_kind(target=pick_target(channel, avail, args.to), channel=channel)
    cmd = kind.get("reinstall_cmd")
    # The ref a git+URL install moves to: `--to`, else (stable channel) the
    # newest tag -- a plain `halo update` on a pinned `@vX.Y.Z` install used
    # to reinstall the same old tag.
    stable_tag = avail.get("ref") if channel == "stable" and upd._TAG_RE.match(avail.get("ref") or "") else None
    new_ref = args.to or stable_tag
    # 3.6.0.39 S: on main a tag or commit pin moves to the branch on offer; the check stays new_ref's (not_commit)
    move_to = new_ref or main_pin_move(channel, avail, kind, args.to, build)
    if move_to and cmd and kind.get("spec"):
        cmd = _retarget_cmd(cmd, kind["spec"], move_to)
    if args.to:  # 3.6.0.39: an install --to cannot aim says so now, before anything is stopped or installed
        refusal = _to_refusal(args.to, kind, cmd, build)
        if refusal:
            print(refusal, file=sys.stderr)
            return 1
    checkout = Path(build["checkout"]) if build.get("checkout") else None
    older = None if args.to else older_release(build, avail, channel)  # 3.6.0.0 R13: versions, not commit counts
    if older:
        lines, count, ordering, code = [], None, None, 0
    else:
        lines, count = upd.commits_between(build.get("commit"), avail.get("commit"), checkout=checkout)
        ordering = upd.commit_is_ancestor(build.get("commit"), avail.get("commit"), checkout=checkout)
        code = _exit_code(build, avail)
    ahead = None if older or args.to or code != 10 or ordering is True else ahead_of_offer(build, avail, channel,
                                                                                            checkout)
    if ahead:
        lines, count, code = [], None, 0
    # 3.6.0.39: `--to X` on an install that IS the commit on offer. "already up to date" below used to answer every
    # such call, so `halo update --to <the release before>` from the newest release installed nothing and exited 0.
    # `to_moves`: --to was given and does not name the build that is installed (when the commits differ, or what is
    # on offer is unknown, --to always goes on, as before).
    to_moves = bool(args.to) and not (code == 0 and _to_names_installed(args.to, build, avail))
    # The reinstall command is shown only when there is something to apply
    # (or a --to asks for another build) and this is a --check: an apply prints "running: ..." itself,
    # and an up-to-date install has nothing to run.
    _print_report(build, avail, lines, count, cmd, ordering=ordering,
                  show_cmd=bool(args.check and (code == 10 or to_moves)), to=args.to if to_moves else None)
    if older:
        print(older)
    if ahead:
        print(ahead)
    if channel == "stable":
        # Review item 81: an install made from the release archive is
        # compared with that release's checksums.txt; a git or checkout
        # install kept no archive and prints nothing here.
        from halo_harness.update_artifact import check_installed_artifact, report_line
        artifact_line = report_line(check_installed_artifact())
        if artifact_line:
            print(artifact_line)
    if args.check:
        if code == 10 or to_moves:  # 3.6.0.25 G: what an apply would end, said; nothing is ended
            from halo_harness import update_stop
            for row in update_stop.bridge_lines(would=True):
                print(f"halo update: {row}")
        # 3.6.0.39: 10 means "the command would install something". With --to naming another build that holds on
        # the newest release too (it answered 0, "up to date", under a line that named a command to run).
        return 10 if code == 0 and to_moves else code
    if older:
        print(f"halo update: not moving back -- {older}", file=sys.stderr)
        return 1
    if ahead:
        print(f"halo update: nothing to install -- {ahead}")
        return 0
    if code == 0 and not to_moves:
        where = f" ({avail.get('ref')})" if avail.get("ref") else ""
        print(f"halo update: already up to date -- {build.get('commit') or '?'} is the newest on {channel}{where}{cache_note(avail)}")
        return 0
    # 2.0.6 round 8: the target tag must carry a checksums.txt release
    # asset before we install it. Only a TAG-shaped target can be checked
    # (a branch/commit target has no release); an unreadable release
    # (offline, rate-limited) fails OPEN with a printed warning -- a
    # network blip must not block the update the user explicitly asked
    # for, only a tag that verifiably lacks the asset refuses.
    if getattr(args, "verify", True):
        target = args.to or stable_tag
        if isinstance(target, str) and target.startswith("v") and target[1:].replace(".", "").isdigit():
            assets = upd.tag_checksums(target)
            if assets is not None and not any(a.get("name") == "checksums.txt" for a in assets):
                print(f"halo update: refusing -- release {target} has no checksums.txt asset "
                      f"(broken or foreign release; --no-verify skips this check)", file=sys.stderr)
                return 1
            # 3.3.11.0 security review M5: when the release's assets cannot be read (offline, rate-limited) the
            # checksums cannot be checked, so nothing is installed (before: installed with a printed warning).
            if assets is None:
                print(f"halo update: cannot read release {target}'s assets (offline or rate-limited), so the "
                      f"checksums cannot be checked -- nothing installed; try again, or `halo update --no-verify` "
                      f"installs without the check", file=sys.stderr)
                return 1
    from halo_harness.update_plan import expectation
    return apply_update(cmd=cmd, force=args.force, keep_running=args.keep_running,
                        expect=expectation(new_ref, channel, avail, build))
