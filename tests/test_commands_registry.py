"""tests.test_commands_registry -- halo_harness/commands/{registry,custom,
skills}.py (U0 scope B): Registry.discover/resolve/complete/help_rows,
custom command namespace/$ARGUMENTS/$N/`!cmd` gating, skills discovery
across all three locations incl. synced naming + bare-name alias, and the
"skill wins over a same-named command, never a builtin" precedence rule.
"""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, new_registry, print_results, run_all
from halo_harness.commands.registry import Registry, SlashCommand, substitute_arguments
from halo_harness.commands.builtins import HeadlessFacade

test, TESTS = new_registry()


class _Env:
    """A temp cwd + temp home, with BRIDGE_TEST_HOME pointed at the home
    for the duration of one test."""

    def __init__(self):
        self.root = Path(tempfile.mkdtemp(prefix="halo-cmds-"))
        self.cwd = self.root / "proj"
        self.home = self.root / "home"
        (self.cwd).mkdir(parents=True, exist_ok=True)
        (self.home).mkdir(parents=True, exist_ok=True)
        self._old = os.environ.get("BRIDGE_TEST_HOME")
        os.environ["BRIDGE_TEST_HOME"] = str(self.home)

    def close(self):
        if self._old is None:
            os.environ.pop("BRIDGE_TEST_HOME", None)
        else:
            os.environ["BRIDGE_TEST_HOME"] = self._old

    def write(self, rel_path: str, text: str) -> Path:
        p = self.root / rel_path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        return p

    def discover(self) -> Registry:
        return Registry.discover(self.cwd, self.home)

    def facade(self, registry: Registry) -> HeadlessFacade:
        return HeadlessFacade(cwd=self.cwd, registry=registry)


# =============================================================================
# Registry itself (no filesystem).
# =============================================================================

@test
def test_registry_add_never_overwrites(ctx: Ctx):
    reg = Registry()
    a = SlashCommand(name="x", description="first")
    b = SlashCommand(name="x", description="second")
    ctx.check("first add succeeds", reg.add(a) is True)
    ctx.check("second add (same name) refused", reg.add(b) is False)
    ctx.check("first one still resolves", reg.resolve("x").description == "first")


@test
def test_registry_resolve_strips_leading_slash(ctx: Ctx):
    reg = Registry()
    reg.add(SlashCommand(name="help", description="d"))
    ctx.check("resolve('/help') works", reg.resolve("/help") is not None)
    ctx.check("resolve('help') works", reg.resolve("help") is not None)
    ctx.check("resolve('nope') is None", reg.resolve("nope") is None)


@test
def test_registry_complete_prefix(ctx: Ctx):
    reg = Registry()
    reg.add(SlashCommand(name="help", description=""))
    reg.add(SlashCommand(name="hello-custom", description=""))
    reg.add(SlashCommand(name="model", description=""))
    names = sorted(c.name for c in reg.complete("he"))
    ctx.check(f"prefix 'he' matches help+hello-custom, got {names!r}", names == ["hello-custom", "help"])


@test
def test_registry_help_rows_sorted(ctx: Ctx):
    reg = Registry()
    reg.add(SlashCommand(name="zeta", description="z"))
    reg.add(SlashCommand(name="alpha", description="a"))
    rows = reg.help_rows()
    ctx.check(f"sorted alphabetically, got {rows!r}", rows == [("/alpha", "a"), ("/zeta", "z")])


@test
def test_substitute_arguments_zero_based_and_arguments(ctx: Ctx):
    out = substitute_arguments("first=$0 second=$1 all=$ARGUMENTS", "one two")
    ctx.check(f"0-based $0/$1 + $ARGUMENTS, got {out!r}", out == "first=one second=two all=one two")


@test
def test_substitute_arguments_no_placeholder_appends(ctx: Ctx):
    out = substitute_arguments("plain body, no placeholders", "some args")
    ctx.check(f"ARGUMENTS: appended when unused, got {out!r}",
              out == "plain body, no placeholders\n\nARGUMENTS: some args")


@test
def test_substitute_arguments_no_args_no_append(ctx: Ctx):
    out = substitute_arguments("plain body", "")
    ctx.check("nothing appended when there were no args at all", out == "plain body")


# =============================================================================
# Builtins.
# =============================================================================

@test
def test_builtins_all_22_registered_with_expected_kinds(ctx: Ctx):
    env = _Env()
    try:
        reg = env.discover()
        # H5 scope B: /compact moved from "ui" to "core" -- it now fully
        # executes a real compaction (or a clear no-session message)
        # instead of describing what the TUI would do.
        expected_ui = {"clear", "plan", "resume", "export", "exit"}
        expected_prompt = {"init"}
        for name in ("help", "clear", "compact", "cost", "context", "model", "mcp", "memory", "permissions",
                      "plan", "resume", "status", "config", "skills", "agents", "effort", "init", "doctor",
                      "export", "add-dir", "theme", "exit"):
            cmd = reg.resolve(name)
            ctx.check(f"builtin /{name} registered", cmd is not None)
            ctx.check(f"/{name} source is builtin", cmd.source == "builtin")
            if name in expected_ui:
                ctx.check(f"/{name} kind is ui", cmd.kind == "ui")
            elif name in expected_prompt:
                ctx.check(f"/{name} kind is prompt", cmd.kind == "prompt")
            else:
                ctx.check(f"/{name} kind is core", cmd.kind == "core")
    finally:
        env.close()


# =============================================================================
# Custom commands.
# =============================================================================

@test
def test_custom_command_namespaced_by_subdir(ctx: Ctx):
    env = _Env()
    try:
        env.write("proj/.claude/commands/git/commit.md",
                   "---\ndescription: Make a commit\n---\nCommit with message $ARGUMENTS\n")
        reg = env.discover()
        cmd = reg.resolve("git:commit")
        ctx.check("git:commit discovered", cmd is not None)
        ctx.check("description from frontmatter", cmd.description == "Make a commit")
        ctx.check("kind is prompt", cmd.kind == "prompt")
        ctx.check("source is custom", cmd.source == "custom")
    finally:
        env.close()


@test
def test_custom_command_project_wins_over_user(ctx: Ctx):
    # 2.0.10: "review" became a builtin (which always wins), so the example name is "triage".
    env = _Env()
    try:
        env.write("proj/.claude/commands/triage.md", "---\ndescription: project version\n---\nbody\n")
        env.write("home/.claude/commands/triage.md", "---\ndescription: user version\n---\nbody\n")
        reg = env.discover()
        cmd = reg.resolve("triage")
        ctx.check(f"project copy wins, got {cmd.description!r}", cmd.description == "project version")
    finally:
        env.close()


@test
def test_custom_command_bang_cmd_requires_allowed_tools(ctx: Ctx):
    env = _Env()
    try:
        env.write("proj/.claude/commands/nogrant.md", "---\ndescription: no grant\n---\nOutput: !`echo hi-there`\n")
        env.write("proj/.claude/commands/granted.md",
                   "---\ndescription: granted\nallowed-tools: Bash(echo:*)\n---\nOutput: !`echo hi-there`\n")
        reg = env.discover()
        facade = env.facade(reg)

        denied = reg.resolve("nogrant").run("", facade)
        ctx.check(f"ungated !`cmd` refused, got {denied!r}", "not permitted" in denied)

        # no session (`halo pack test`'s fake one): the strict gate of the command's own frontmatter, as before
        allowed = reg.resolve("granted").run("", facade)
        ctx.check(f"gated !`cmd` substitutes real stdout, got {allowed!r}", "Output: hi-there" in allowed)

        # 3.6.0.46 (trust:F2): in a session, a project's grant holds in a trusted folder only (test_skill_untrusted
        # has the rest)
        from halo_harness.permissions import PermissionEngine
        engine = PermissionEngine(mode="default", cwd=env.cwd)
        facade.session = _StubSession(engine)
        allowed = reg.resolve("granted").run("", facade)
        ctx.check(f"untrusted folder: the grant is dropped (a read-only span is decided as any Bash call), got "
                  f"{allowed!r}", "not trusted" in allowed and engine.decide("Bash", {"command": "rm -rf b"}).action == "ask")
        import json
        from halo_harness.config.paths import bridge_home, normalize_cwd
        bridge_home().mkdir(parents=True, exist_ok=True)
        (bridge_home() / "trust.json").write_text(json.dumps({normalize_cwd(env.cwd): True}), encoding="utf-8")
        allowed = reg.resolve("granted").run("", facade)
        ctx.check(f"trusted folder: the grant runs it, got {allowed!r}",
                  "Output: hi-there" in allowed and "not trusted" not in allowed)
    finally:
        env.close()


class _StubSession:
    """The minimal shape commands/custom.py & friends read off `facade.
    session` for `!cmd` pre-execution (finding 9) -- `.permission_engine`
    and `.tool_env` only, never a full agent.loop.Session."""
    def __init__(self, permission_engine, tool_env=None):
        self.permission_engine = permission_engine
        self.tool_env = tool_env or {}


@test
def test_h5b_f09_bang_cmd_not_in_frontmatter_still_runs_in_auto_mode(ctx: Ctx):
    """finding 9 (major, h4-h5-h3c review): with a REAL session attached
    (permission_engine in `auto` mode), a `` !`cmd` `` NOT named in the
    command's own frontmatter `allowed-tools` must still run -- auto mode
    allows everything except the user's own deny/ask rules; it is never
    restricted to a command's self-declared allowlist the way the old
    strict-frontmatter-only gate enforced in EVERY mode, including auto/
    bypassPermissions ("a skill whose `` !`git status` `` isn't in its
    frontmatter fails even in bypassPermissions" -- the review's own
    verified repro)."""
    from halo_harness.permissions import PermissionEngine
    env = _Env()
    try:
        env.write("proj/.claude/commands/ungated.md", "---\ndescription: no grant at all\n---\nOutput: !`echo auto-mode-works`\n")
        reg = env.discover()
        facade = env.facade(reg)
        facade.session = _StubSession(PermissionEngine(mode="auto", cwd=env.cwd))
        result = reg.resolve("ungated").run("", facade)
        ctx.check(f"runs successfully under auto mode despite no frontmatter grant, got {result!r}",
                  "auto-mode-works" in result and "not permitted" not in result)
    finally:
        env.close()


@test
def test_h5b_f09_bang_cmd_denied_by_an_explicit_user_deny_rule(ctx: Ctx):
    """Auto mode still honours the user's OWN explicit deny rules -- "auto
    mode allows everything except the user's own deny/ask rules" is not
    "auto mode allows literally everything no matter what"."""
    from halo_harness.permissions import PermissionEngine, parse_rule
    env = _Env()
    try:
        env.write("proj/.claude/commands/denied.md", "---\ndescription: should be denied\n---\nOutput: !`echo should-not-run`\n")
        reg = env.discover()
        facade = env.facade(reg)
        deny_rule = parse_rule("Bash(echo:*)", source="settings", base_dir=env.cwd, action="deny")
        engine = PermissionEngine(mode="auto", cwd=env.cwd, deny_rules=[deny_rule])
        facade.session = _StubSession(engine)
        result = reg.resolve("denied").run("", facade)
        # The denial message itself names the refused command text, so
        # check for the DENIAL wording and that "Output: " (the body's own
        # literal prefix, only ever followed by real substituted stdout on
        # success) never got the command's actual output appended.
        ctx.check(f"a real user deny rule still blocks it, got {result!r}",
                  "not permitted" in result and "denied by rule" in result and "Output: should-not-run" not in result)
    finally:
        env.close()


@test
def test_h5b_f09_bang_cmd_uses_the_session_stripped_env_not_raw_os_environ(ctx: Ctx):
    """finding 9: no provider secrets (or any other harness-internal
    env var) leak into a `!cmd`'s subprocess -- it gets the SESSION's own
    stripped `tool_env`, never a raw `os.environ` read."""
    from halo_harness.permissions import PermissionEngine
    env = _Env()
    try:
        env.write("proj/.claude/commands/envcheck.md",
                   "---\ndescription: env check\n---\nOutput: !`echo MARKER=${SUPER_SECRET_TOKEN:-absent}`\n")
        reg = env.discover()
        facade = env.facade(reg)
        stripped_env = {"PATH": os.environ.get("PATH", "")}  # deliberately missing SUPER_SECRET_TOKEN
        old = os.environ.get("SUPER_SECRET_TOKEN")
        os.environ["SUPER_SECRET_TOKEN"] = "leaked-if-raw-os-environ-were-used"
        try:
            facade.session = _StubSession(PermissionEngine(mode="auto", cwd=env.cwd), tool_env=stripped_env)
            result = reg.resolve("envcheck").run("", facade)
        finally:
            if old is None:
                os.environ.pop("SUPER_SECRET_TOKEN", None)
            else:
                os.environ["SUPER_SECRET_TOKEN"] = old
        ctx.check(f"the session's stripped env was used, not raw os.environ, got {result!r}",
                  "MARKER=absent" in result and "leaked-if-raw-os-environ" not in result)
    finally:
        env.close()


# =============================================================================
# Skills.
# =============================================================================

@test
def test_project_skill_discovery(ctx: Ctx):
    env = _Env()
    try:
        env.write("proj/.claude/skills/reviewer/SKILL.md", "---\ndescription: Review code\n---\nReview: $ARGUMENTS\n")
        reg = env.discover()
        cmd = reg.resolve("reviewer")
        ctx.check("project skill discovered", cmd is not None)
        ctx.check("source is skill", cmd.source == "skill")
        ctx.check("kind is prompt", cmd.kind == "prompt")
    finally:
        env.close()


@test
def test_skill_user_invocable_false_is_hidden(ctx: Ctx):
    env = _Env()
    try:
        env.write("proj/.claude/skills/hidden/SKILL.md", "---\ndescription: hidden\nuser-invocable: false\n---\nbody\n")
        reg = env.discover()
        ctx.check("user-invocable: false skill NOT registered as a slash command", reg.resolve("hidden") is None)
    finally:
        env.close()


@test
def test_synced_skill_naming_and_bare_alias(ctx: Ctx):
    env = _Env()
    try:
        import json
        manifest = {"lastUpdated": "now", "skills": [
            {"name": "dataviz", "skillId": "abc", "description": "Charts", "source": "claude.ai", "updatedAt": None},
        ]}
        env.write("home/.claude/skills/synced/bucket1/manifest.json", json.dumps(manifest))
        env.write("home/.claude/skills/synced/bucket1/dataviz/SKILL.md", "---\ndescription: Charts\n---\nMake a chart: $ARGUMENTS\n")
        reg = env.discover()
        namespaced = reg.resolve("anthropic-skills:dataviz")
        alias = reg.resolve("dataviz")
        ctx.check("namespaced form resolves", namespaced is not None)
        ctx.check("bare alias resolves to the SAME command", alias is namespaced)
        ctx.check("namespaced description from manifest", namespaced.description == "Charts")
    finally:
        env.close()


@test
def test_synced_skill_not_double_registered_when_cwd_nested_under_home(ctx: Ctx):
    """Regression: the project-skills ANCESTOR WALK (cwd up to the
    filesystem root) can itself reach the real home directory when cwd is
    nested under it (the owner's actual layout: a repo under
    C:\\Users\\you\\Documents\\...) -- that ancestor's own
    `.claude/skills/synced/` must NOT be re-discovered under a bogus
    `synced:<bucket>:<name>` name; only the ONE proper
    `anthropic-skills:<name>` (+ bare alias) registration may exist."""
    root = Path(tempfile.mkdtemp(prefix="halo-nested-"))
    home = root / "home"
    cwd = home / "work" / "proj"  # nested UNDER home, unlike _Env's sibling layout
    cwd.mkdir(parents=True, exist_ok=True)
    old = os.environ.get("BRIDGE_TEST_HOME")
    os.environ["BRIDGE_TEST_HOME"] = str(home)
    try:
        import json
        manifest = {"skills": [{"name": "dataviz", "description": "Charts"}]}
        bucket_dir = home / ".claude" / "skills" / "synced" / "bucket1"
        bucket_dir.mkdir(parents=True, exist_ok=True)
        (bucket_dir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        (bucket_dir / "dataviz").mkdir(parents=True, exist_ok=True)
        (bucket_dir / "dataviz" / "SKILL.md").write_text("---\ndescription: Charts\n---\nbody\n", encoding="utf-8")

        reg = Registry.discover(cwd, home)
        bogus = [n for n in reg.all() if n.name.startswith("synced:")]
        ctx.check(f"no bogus 'synced:...' entries, got {[c.name for c in bogus]!r}", not bogus)
        ctx.check("the proper anthropic-skills:dataviz entry exists", reg.resolve("anthropic-skills:dataviz") is not None)
        ctx.check("its bare alias still works", reg.resolve("dataviz") is not None)
    finally:
        if old is None:
            os.environ.pop("BRIDGE_TEST_HOME", None)
        else:
            os.environ["BRIDGE_TEST_HOME"] = old


@test
def test_synced_skill_alias_skipped_on_builtin_collision(ctx: Ctx):
    env = _Env()
    try:
        import json
        manifest = {"skills": [{"name": "help", "description": "a synced skill that happens to be named help"}]}
        env.write("home/.claude/skills/synced/bucket1/manifest.json", json.dumps(manifest))
        env.write("home/.claude/skills/synced/bucket1/help/SKILL.md", "---\ndescription: synced help\n---\nbody\n")
        reg = env.discover()
        ctx.check("bare /help still resolves to the BUILTIN", reg.resolve("help").source == "builtin")
        ctx.check("namespaced form still registers", reg.resolve("anthropic-skills:help").source == "skill")
    finally:
        env.close()


@test
def test_skill_wins_over_same_named_custom_command(ctx: Ctx):
    env = _Env()
    try:
        env.write("proj/.claude/commands/triage.md", "---\ndescription: custom command version\n---\nbody\n")
        env.write("proj/.claude/skills/triage/SKILL.md", "---\ndescription: skill version\n---\nbody\n")
        reg = env.discover()
        cmd = reg.resolve("triage")
        ctx.check(f"skill wins over a same-named custom command, got source={cmd.source!r}", cmd.source == "skill")
    finally:
        env.close()


@test
def test_skill_never_overrides_builtin(ctx: Ctx):
    env = _Env()
    try:
        env.write("proj/.claude/skills/help/SKILL.md", "---\ndescription: a skill named help\n---\nbody\n")
        reg = env.discover()
        ctx.check("builtin /help survives a same-named project skill", reg.resolve("help").source == "builtin")
    finally:
        env.close()


_SKILLS_SUMMARY = "\n".join(f"## {h}\nnotes." for h in (
    "Primary Request and Intent", "Key Technical Concepts", "Files and Code", "Errors and Fixes", "Pending Jobs",
    "Current Work", "Next Step", "Critical Context"))


def _scn_skills_summary(h, body):
    from tests.helpers.mock_openai import _finish
    _finish(h, [{"choices": [{"index": 0, "delta": {"role": "assistant"}}]},
                {"choices": [{"index": 0, "delta": {"content": _SKILLS_SUMMARY}}]},
                {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}])


@test
def test_main_is_given_its_list_of_skills(ctx: Ctx):
    """3.6.0.37 P3: the system text says skills are listed; nothing listed them. Main gets ONE `skills` snapshot
    (the skills the Skill tool may run, sorted, a description's first sentence) at a new session, after /clear and
    after a compaction; a helper, a session without the Skill tool and a session with no skill get none; a lean
    session logs it and its wire copy leaves it out. The system sentence says which way disable-model-invocation
    hides a skill (from the Skill tool, not from `/name`)."""
    import json as _json
    from halo_harness.agent.assemble import SessionContext
    from halo_harness.agent.derive import derive_request
    from halo_harness.agent.loop import Session
    from halo_harness.agent.prompt_wire import shape
    from halo_harness.model import ModelProfile, parse_model_ref
    from halo_harness.permissions import PermissionEngine
    from halo_harness.providers.stream import ProviderCreds
    from halo_harness.tools.registry import ToolRegistry, default_tools
    from tests.helpers.mock_openai import MockUpstream, SCENARIOS
    from halo_harness.commands import skills as K
    SCENARIOS["skills-summary"] = _scn_skills_summary
    env = _Env()
    old = {k: os.environ.get(k) for k in ("BRIDGE_OPENROUTER_BASE_URL",)}
    real_discover = K.discover_all_skills
    inside = str(Path(os.path.realpath(env.root)))

    def _only_this_tree(*a, **k):  # the walk goes up to the drive's root: a skill above the temp folder is not ours
        return {n: c for n, c in real_discover(*a, **k).items()
                if c.path is not None and os.path.realpath(c.path).startswith(inside)}

    K.discover_all_skills = _only_this_tree
    mock = MockUpstream().start()
    try:
        env.write("proj/.claude/skills/widget/SKILL.md",
                  "---\ndescription: Make a widget. It has many parts.\n---\nBuild it.\n")
        env.write("proj/.claude/skills/hidden/SKILL.md",
                  "---\ndescription: Hidden one.\ndisable-model-invocation: true\n---\nbody\n")
        env.write("proj/.claude/skills/bare/SKILL.md", "body only\n")
        empty = env.root / "empty"
        empty.mkdir()
        os.environ["BRIDGE_OPENROUTER_BASE_URL"] = mock.base_url
        model = "or:mock/skills-summary"

        def _new(cwd, *, depth=0, window=200_000, registry=None):
            return Session(cwd=cwd, model_ref=parse_model_ref(model), agent_depth=depth,
                           model_profile=ModelProfile(context_tokens=window, max_output_tokens=1_000),
                           creds=ProviderCreds(base_url=mock.base_url, api_key="k"), state_dir=env.root / "state",
                           model_label=model, session_context=SessionContext(cwd=cwd, model_label=model,
                                                                             tool_registry=registry),
                           openrouter_base_url=mock.base_url, max_turns=5,
                           permission_engine=PermissionEngine(mode="auto", cwd=cwd))

        def _skills(s):
            return [n for n in s.log.nodes() if n.get("type") == "snapshot" and n.get("kind") == "skills"]

        want = "The following skills are available for use with the Skill tool:\n\n- bare\n- widget: Make a widget."
        session = _new(env.cwd)
        snaps = _skills(session)
        ctx.check(f"a new session: one skills snapshot, the exact text, got {snaps and snaps[0]['content']!r}",
                  len(snaps) == 1 and snaps[0]["content"] == [{"type": "text", "text": want}])
        sentence = ("reachable as a `/name` slash command and, when not marked disable-model-invocation, through the "
                    "Skill tool too; listed when any are configured.")
        ctx.check("the system sentence says the Skill tool is what disable-model-invocation closes",
                  sentence in " ".join(session.session_context.system_prompt.split()))
        _sys, messages, tools = derive_request(session.log, tools=None)
        full = shape(session, _sys, messages, tools, purpose="preview")[1]
        ctx.check("a full (not lean) wire copy carries it", any(isinstance(b, dict) and b.get("text") == want
                                                                for m in full for b in (m.get("content") or [])))
        session.clear()
        ctx.check("/clear: the fresh log has one", len(_skills(session)) == 1)
        session.model_profile = ModelProfile(context_tokens=10_000, max_output_tokens=1_000)  # room to compact
        for i in range(60):
            session.log.append_user([{"type": "text", "text": f"question {i} " + "x" * 400}])
            session.log.append_assistant(content=[{"type": "text", "text": f"answer {i} " + "y" * 400}],
                                         stop_reason="end_turn")
        list(session._run_compaction(1, trigger="auto"))
        nodes = session.log.nodes()
        cut = max([i for i, n in enumerate(nodes) if n.get("type") == "compacted"], default=len(nodes))
        ctx.check("after a compaction it is re-attached past the marker",
                  [n.get("content") for n in nodes[cut:] if n.get("kind") == "skills"] == [[{"type": "text",
                                                                                               "text": want}]])
        ctx.check("a helper (agent_depth 1) gets none", _skills(_new(env.cwd, depth=1)) == [])
        no_skill_tool = ToolRegistry([t for t in default_tools() if t.name != "Skill"])
        ctx.check("a session without the Skill tool gets none", _skills(_new(env.cwd, registry=no_skill_tool)) == [])
        ctx.check("a session with no skill gets none", _skills(_new(empty)) == [])
        lean = _new(env.cwd, window=10_000)
        _sys, messages, tools = derive_request(lean.log, tools=None)
        from halo_harness.agent.prompt_lean import active
        wire = shape(lean, _sys, messages, tools, purpose="preview")[1]
        ctx.check("a lean session logs it and its wire copy leaves it out",
                  active(lean) and len(_skills(lean)) == 1 and "The following skills" not in _json.dumps(wire))
    finally:
        K.discover_all_skills = real_discover
        mock.stop()
        env.close()
        for k, v in old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


@test
def test_skills_list_caps(ctx: Ctx):
    """3.6.0.37 P3-e: at most SKILLS_LIST_MAX lines of skills (the last says how many more), each line at most
    SKILL_LINE_MAX characters; the first sentence of a description only."""
    from halo_harness.commands import skills as K
    ctx.check("the caps", (K.SKILLS_LIST_MAX, K.SKILL_LINE_MAX) == (40, 150))
    many = {f"s{i:02d}": SlashCommand(name=f"s{i:02d}", description="Does a thing. More words.", kind="prompt",
                                      source="skill") for i in range(45)}
    many["long"] = SlashCommand(name="long", description="x" * 400, kind="prompt", source="skill")
    many["closed"] = SlashCommand(name="closed", description="Closed.", kind="prompt", source="skill",
                                  model_invocable=False)
    many[".trash:123:gone"] = SlashCommand(name=".trash:123:gone", description="Deleted.", kind="prompt", source="skill")
    lines = K.skills_list_text(many).split("\n")
    ctx.check(f"the heading, a blank line, then 40 lines, got {len(lines)}", lines[:2] == [K.SKILLS_HEAD, ""]
              and len(lines) == 42)
    ctx.check(f"the last line counts the rest, got {lines[-1]!r}",
              lines[-1] == "- and 7 more: the Skill tool finds any skill by its name.")
    ctx.check(f"a long line is cut at 150, got {[len(x) for x in lines if x.startswith('- long')]}",
              any(x.startswith("- long: ") and len(x) == 150 and x.endswith("...") for x in lines))
    ctx.check("first sentence only; a closed skill and one in a hidden folder are not listed",
              "- s00: Does a thing." in lines and not any("closed" in x or "trash" in x for x in lines))
    ctx.check("no skill: nothing at all", K.skills_list_text({}) == "" and K.skills_list_text(
        {"closed": many["closed"]}) == "")
    ctx.check("the lean cut knows the block, not a paste that only starts like it",
              K.is_skills_list(K.skills_list_text(many)) and not K.is_skills_list(K.SKILLS_HEAD + "\n\nplease run x"))


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
