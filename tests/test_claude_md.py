"""tests.test_claude_md -- config/claude_md.py: instruction order, AGENTS.md
fallback, @import expansion incl. 4-hop and fenced skip, comment stripping,
excludes.
"""
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, new_registry, print_results, run_all
from tests.helpers.fake_home import build_fake_home
from halo_harness.config.claude_md import discover_instructions, strip_block_html_comments

test, TESTS = new_registry()


class FakeSettings:
    def __init__(self, excludes=None, instruction_files="claude-md-or-agents-md"):
        self.claude_md_excludes = excludes or []
        self.instruction_files = instruction_files


@test
def test_bare_mode_returns_empty(ctx: Ctx):
    fh = build_fake_home()
    os.environ["BRIDGE_TEST_HOME"] = str(fh["home"])  # finding 14: never walk the REAL ~/.claude ancestors
    os.environ["BRIDGE_TEST_ANCESTOR_ROOT"] = str(fh["root"])  # ...nor the real ancestors of the OS temp dir
    bundle = discover_instructions(fh["proj"], FakeSettings(), trusted=True, bare=True)
    ctx.check("bare -> no files", bundle.files == [])
    ctx.check("bare -> no warnings", bundle.warnings == [])


@test
def test_project_claude_md_and_imports_included(ctx: Ctx):
    fh = build_fake_home()
    os.environ["BRIDGE_TEST_HOME"] = str(fh["home"])  # finding 14: never walk the REAL ~/.claude ancestors
    os.environ["BRIDGE_TEST_ANCESTOR_ROOT"] = str(fh["root"])  # ...nor the real ancestors of the OS temp dir
    bundle = discover_instructions(fh["proj"], FakeSettings(), trusted=True)
    joined = "\n".join(f.text for f in bundle.files)
    ctx.check("root project text present", "Root project instructions" in joined)
    ctx.check("@AGENTS.md import pulled in", "Agents.md content" in joined)
    ctx.check("@docs/extra.md import pulled in", "Extra imported doc content" in joined)


@test
def test_ancestor_walk_excludes_subdirectories(ctx: Ctx):
    fh = build_fake_home()
    os.environ["BRIDGE_TEST_HOME"] = str(fh["home"])  # finding 14: never walk the REAL ~/.claude ancestors
    os.environ["BRIDGE_TEST_ANCESTOR_ROOT"] = str(fh["root"])  # ...nor the real ancestors of the OS temp dir
    bundle = discover_instructions(fh["proj"], FakeSettings(), trusted=True)
    joined = "\n".join(f.text for f in bundle.files)
    ctx.check("sub/CLAUDE.md is a CHILD of proj, must NOT appear when cwd=proj",
              "Sub-directory instructions" not in joined)


@test
def test_ancestor_walk_includes_subdir_when_cwd_is_there(ctx: Ctx):
    fh = build_fake_home()
    os.environ["BRIDGE_TEST_HOME"] = str(fh["home"])  # finding 14: never walk the REAL ~/.claude ancestors
    os.environ["BRIDGE_TEST_ANCESTOR_ROOT"] = str(fh["root"])  # ...nor the real ancestors of the OS temp dir
    bundle = discover_instructions(fh["sub"], FakeSettings(), trusted=True)
    joined = "\n".join(f.text for f in bundle.files)
    ctx.check("proj/CLAUDE.md is an ancestor of proj/sub", "Root project instructions" in joined)
    ctx.check("proj/sub/CLAUDE.md itself included", "Sub-directory instructions" in joined)


@test
def test_block_html_comment_stripped_but_fence_preserved(ctx: Ctx):
    fh = build_fake_home()
    os.environ["BRIDGE_TEST_HOME"] = str(fh["home"])  # finding 14: never walk the REAL ~/.claude ancestors
    os.environ["BRIDGE_TEST_ANCESTOR_ROOT"] = str(fh["root"])  # ...nor the real ancestors of the OS temp dir
    bundle = discover_instructions(fh["proj"], FakeSettings(), trusted=True)
    # the file as discovery spells it: resolved (macOS: the temp folder is under /private)
    proj_file = next(f for f in bundle.files if f.path == (fh["proj"] / "CLAUDE.md").resolve())
    ctx.check("block HTML comment removed", "that spans two lines" not in proj_file.text)
    ctx.check("text after the comment survives", "Text after the comment" in proj_file.text)
    ctx.check("fenced @not-an-import survives untouched (not import-expanded)",
              "@not-an-import" in proj_file.text)


@test
def test_strip_block_html_comments_standalone(ctx: Ctx):
    text = "before\n<!-- gone\nstill gone -->\nafter\n```\n<!-- kept inside fence -->\n```\n"
    stripped = strip_block_html_comments(text)
    ctx.check("comment removed outside fence", "still gone" not in stripped)
    ctx.check("before/after text survive", "before" in stripped and "after" in stripped)
    ctx.check("comment inside fence survives", "kept inside fence" in stripped)


@test
def test_claude_md_excludes_glob(ctx: Ctx):
    fh = build_fake_home()
    os.environ["BRIDGE_TEST_HOME"] = str(fh["home"])  # finding 14: never walk the REAL ~/.claude ancestors
    os.environ["BRIDGE_TEST_ANCESTOR_ROOT"] = str(fh["root"])  # ...nor the real ancestors of the OS temp dir
    pattern = str(fh["proj"] / "CLAUDE.md").replace("\\", "/")
    bundle = discover_instructions(fh["proj"], FakeSettings(excludes=[pattern]), trusted=True)
    joined_paths = [str(f.path) for f in bundle.files]
    ctx.check("excluded file's own path never appears in the files list (either spelling)",
              str(fh["proj"] / "CLAUDE.md") not in joined_paths
              and str((fh["proj"] / "CLAUDE.md").resolve()) not in joined_paths)
    ctx.check("a warning was recorded for the exclusion",
              any("excluded" in w for w in bundle.warnings))


@test
def test_agents_md_fallback_only_when_no_claude_md(ctx: Ctx):
    d = Path(tempfile.mkdtemp(prefix="claude-md-agents-fallback-"))
    (d / "AGENTS.md").write_text("agents fallback content", encoding="utf-8")
    bundle = discover_instructions(d, FakeSettings(instruction_files="claude-md-or-agents-md"), trusted=True)
    joined = "\n".join(f.text for f in bundle.files)
    ctx.check("AGENTS.md used when no CLAUDE.md exists at that level", "agents fallback content" in joined)


@test
def test_agents_md_fallback_suppressed_when_claude_md_present(ctx: Ctx):
    d = Path(tempfile.mkdtemp(prefix="claude-md-agents-suppressed-"))
    (d / "CLAUDE.md").write_text("real claude md", encoding="utf-8")
    (d / "AGENTS.md").write_text("should not appear", encoding="utf-8")
    bundle = discover_instructions(d, FakeSettings(instruction_files="claude-md-or-agents-md"), trusted=True)
    joined = "\n".join(f.text for f in bundle.files)
    ctx.check("CLAUDE.md present -> AGENTS.md fallback suppressed", "should not appear" not in joined)
    ctx.check("CLAUDE.md itself included", "real claude md" in joined)


@test
def test_instruction_files_claude_md_only_never_falls_back(ctx: Ctx):
    d = Path(tempfile.mkdtemp(prefix="claude-md-only-mode-"))
    (d / "AGENTS.md").write_text("must not appear", encoding="utf-8")
    bundle = discover_instructions(d, FakeSettings(instruction_files="claude-md"), trusted=True)
    joined = "\n".join(f.text for f in bundle.files)
    ctx.check("instruction_files='claude-md' never reads AGENTS.md", "must not appear" not in joined)


@test
def test_four_hop_import_limit(ctx: Ctx):
    d = Path(tempfile.mkdtemp(prefix="claude-md-4hop-"))
    (d / "CLAUDE.md").write_text("root\n@hop1.md\n", encoding="utf-8")
    (d / "hop1.md").write_text("hop1\n@hop2.md\n", encoding="utf-8")
    (d / "hop2.md").write_text("hop2\n@hop3.md\n", encoding="utf-8")
    (d / "hop3.md").write_text("hop3\n@hop4.md\n", encoding="utf-8")
    (d / "hop4.md").write_text("hop4-should-be-excluded\n@hop5.md\n", encoding="utf-8")
    (d / "hop5.md").write_text("hop5-must-never-appear\n", encoding="utf-8")
    bundle = discover_instructions(d, FakeSettings(), trusted=True)
    joined = "\n".join(f.text for f in bundle.files)
    ctx.check("hop1 (1st import) included", "hop1" in joined)
    ctx.check("hop2 (2nd import) included", "hop2" in joined)
    ctx.check("hop3 (3rd import) included", "hop3" in joined)
    ctx.check("hop4 (4th import, at the limit) included", "hop4-should-be-excluded" in joined)
    ctx.check("hop5 (5th import, beyond the 4-hop limit) excluded", "hop5-must-never-appear" not in joined)


@test
def test_import_cycle_is_safe(ctx: Ctx):
    d = Path(tempfile.mkdtemp(prefix="claude-md-cycle-"))
    (d / "CLAUDE.md").write_text("root\n@a.md\n", encoding="utf-8")
    (d / "a.md").write_text("a-content\n@b.md\n", encoding="utf-8")
    (d / "b.md").write_text("b-content\n@a.md\n", encoding="utf-8")  # cycle back to a.md
    try:
        bundle = discover_instructions(d, FakeSettings(), trusted=True)
        joined = "\n".join(f.text for f in bundle.files)
        ctx.check("a-content present exactly once", joined.count("a-content") == 1)
        ctx.check("b-content present", "b-content" in joined)
    except RecursionError:
        ctx.check("import cycle must not cause infinite recursion", False)


@test
def test_external_import_needs_trust(ctx: Ctx):
    outside_root = Path(tempfile.mkdtemp(prefix="claude-md-external-"))
    outside_file = outside_root / "outside.md"
    outside_file.write_text("outside content", encoding="utf-8")
    proj = Path(tempfile.mkdtemp(prefix="claude-md-proj-for-external-"))
    (proj / "CLAUDE.md").write_text(f"root\n@{outside_file}\n", encoding="utf-8")

    untrusted = discover_instructions(proj, FakeSettings(), trusted=False)
    joined_untrusted = "\n".join(f.text for f in untrusted.files)
    ctx.check("untrusted cwd: external (outside cwd, outside ~/.claude) import skipped",
              "outside content" not in joined_untrusted)
    ctx.check("a warning was recorded", len(untrusted.warnings) >= 1)

    trusted = discover_instructions(proj, FakeSettings(), trusted=True)
    joined_trusted = "\n".join(f.text for f in trusted.files)
    ctx.check("trusted cwd: external import allowed", "outside content" in joined_trusted)


@test
def test_missing_file_never_raises(ctx: Ctx):
    d = Path(tempfile.mkdtemp(prefix="claude-md-empty-"))
    try:
        bundle = discover_instructions(d, FakeSettings(), trusted=True)
        ctx.check("no CLAUDE.md anywhere -> empty (or near-empty) bundle, no crash", isinstance(bundle.files, list))
    except Exception as e:
        ctx.check(f"discover_instructions must never raise on a missing tree, got {e!r}", False)


@test
def test_render_joins_with_headers(ctx: Ctx):
    fh = build_fake_home()
    os.environ["BRIDGE_TEST_HOME"] = str(fh["home"])  # finding 14: never walk the REAL ~/.claude ancestors
    os.environ["BRIDGE_TEST_ANCESTOR_ROOT"] = str(fh["root"])  # ...nor the real ancestors of the OS temp dir
    bundle = discover_instructions(fh["proj"], FakeSettings(), trusted=True)
    rendered = bundle.render()
    ctx.check("render() includes a '## <path>' header per file", rendered.count("## ") == len(bundle.files))


@test
def test_unscoped_rule_loads_at_launch_scoped_rule_does_not(ctx: Ctx):
    """finding 9: `.claude/rules/*.md` -- a rule WITHOUT `paths:` frontmatter
    loads immediately like a CLAUDE.md; one WITH `paths:` goes to
    `scoped_rules` instead, not into `files`/`render()`."""
    d = Path(tempfile.mkdtemp(prefix="claude-md-rules-"))
    rules_dir = d / ".claude" / "rules"
    rules_dir.mkdir(parents=True, exist_ok=True)
    (rules_dir / "unscoped.md").write_text("Always-loaded rule content.\n", encoding="utf-8")
    (rules_dir / "scoped.md").write_text("---\npaths: [\"*.py\"]\n---\nPython-only rule content.\n", encoding="utf-8")
    bundle = discover_instructions(d, FakeSettings(), trusted=True)
    joined = "\n".join(f.text for f in bundle.files)
    ctx.check("unscoped rule loaded into files/render()", "Always-loaded rule content" in joined)
    ctx.check("scoped rule NOT in files/render()", "Python-only rule content" not in joined)
    ctx.check("scoped rule present in scoped_rules with its glob", any(
        "Python-only rule content" in r.text and "*.py" in r.patterns for r in bundle.scoped_rules
    ))
    matches = bundle.scoped_rules_for("foo.py")
    ctx.check("scoped_rules_for() matches a .py path", any("Python-only" in r.text for r in matches))
    ctx.check("scoped_rules_for() does not match an unrelated path", bundle.scoped_rules_for("foo.txt") == [])


@test
def test_claude_local_md_loaded_per_ancestor(ctx: Ctx):
    """finding 9: CLAUDE.local.md loads at EVERY ancestor, not just cwd."""
    root = Path(tempfile.mkdtemp(prefix="claude-md-local-per-ancestor-"))
    parent = root / "parent"
    child = parent / "child"
    child.mkdir(parents=True, exist_ok=True)
    (parent / "CLAUDE.local.md").write_text("parent-local-content\n", encoding="utf-8")
    (child / "CLAUDE.local.md").write_text("child-local-content\n", encoding="utf-8")
    old = os.environ.get("BRIDGE_TEST_ANCESTOR_ROOT")
    try:
        os.environ["BRIDGE_TEST_ANCESTOR_ROOT"] = str(root)
        bundle = discover_instructions(child, FakeSettings(), trusted=True)
        joined = "\n".join(f.text for f in bundle.files)
        ctx.check("the PARENT ancestor's CLAUDE.local.md is included, not just cwd's own", "parent-local-content" in joined)
        ctx.check("cwd's own CLAUDE.local.md is also included", "child-local-content" in joined)
    finally:
        if old is None:
            os.environ.pop("BRIDGE_TEST_ANCESTOR_ROOT", None)
        else:
            os.environ["BRIDGE_TEST_ANCESTOR_ROOT"] = old


@test
def test_dedup_across_discovery_home_equals_cwd(ctx: Ctx):
    """finding 10: cwd == home must not load ~/.claude/CLAUDE.md twice (once
    as the "user" tier, once as the home ancestor's .claude/CLAUDE.md)."""
    home_dir = Path(tempfile.mkdtemp(prefix="claude-md-dedup-home-"))
    claude_dir = home_dir / ".claude"
    claude_dir.mkdir(parents=True, exist_ok=True)
    (claude_dir / "CLAUDE.md").write_text("shared user claude md content\n", encoding="utf-8")
    old_home = os.environ.get("BRIDGE_TEST_HOME")
    old_root = os.environ.get("BRIDGE_TEST_ANCESTOR_ROOT")
    try:
        os.environ["BRIDGE_TEST_HOME"] = str(home_dir)
        os.environ["BRIDGE_TEST_ANCESTOR_ROOT"] = str(home_dir)
        bundle = discover_instructions(home_dir, FakeSettings(), trusted=True)
        joined = "\n".join(f.text for f in bundle.files)
        ctx.check("content present", "shared user claude md content" in joined)
        ctx.check("content appears exactly ONCE, not twice", joined.count("shared user claude md content") == 1)
    finally:
        if old_home is None:
            os.environ.pop("BRIDGE_TEST_HOME", None)
        else:
            os.environ["BRIDGE_TEST_HOME"] = old_home
        if old_root is None:
            os.environ.pop("BRIDGE_TEST_ANCESTOR_ROOT", None)
        else:
            os.environ["BRIDGE_TEST_ANCESTOR_ROOT"] = old_root


_SCOPED_TARGET: list = []
_SCOPED_BODIES: list = []
_SCOPED_SUMMARY = "\n".join(f"## {h}\nnotes." for h in (
    "Primary Request and Intent", "Key Technical Concepts", "Files and Code", "Errors and Fixes", "Pending Jobs",
    "Current Work", "Next Step", "Critical Context"))


def _scn_scoped_read(h, body):
    """A model that Reads `_SCOPED_TARGET[0]`, then says "done"; the compaction's ask gets a summary."""
    import json as _json
    from tests.helpers.mock_openai import _finish
    _SCOPED_BODIES.append(body)
    msgs = body.get("messages") or []
    if msgs and "Primary Request and Intent" in _json.dumps(msgs[-1]):  # the compaction's ask
        text = _SCOPED_SUMMARY
    elif "tool" in [m.get("role") for m in msgs[-2:]]:  # the result, or the result and a snapshot after it
        text = "done"
    else:
        args = _json.dumps({"file_path": _SCOPED_TARGET[0]})
        _finish(h, [{"choices": [{"index": 0, "delta": {"role": "assistant"}}]},
                    {"choices": [{"index": 0, "delta": {"tool_calls": [{"index": 0, "id": f"call_{len(_SCOPED_BODIES)}",
                     "type": "function", "function": {"name": "Read", "arguments": args}}]}}]},
                    {"choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]}])
        return
    _finish(h, [{"choices": [{"index": 0, "delta": {"role": "assistant"}}]},
                {"choices": [{"index": 0, "delta": {"content": text}}]},
                {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}])


@test
def test_scoped_rule_reaches_the_model_at_the_first_matching_touch(ctx: Ctx):
    """3.6.0.37 P2: a rule with `paths:` was held back and never delivered (scoped_rules_for had no caller). A real
    Session, a mock model that Reads a file: the step before the next call logs ONE `scoped_rule` snapshot (the
    rule's header, why it is given, the rule) and the model's next request carries it; a second matching Read and a
    Read of another file add nothing; a resumed session knows what was given; after a compaction it comes again at
    the next touch. The globs are relative to the folder that holds the rule's `.claude`; braces in a comma string
    are one pattern."""
    from halo_harness.agent.assemble import SessionContext
    from halo_harness.agent.loop import Session
    from halo_harness.model import ModelProfile, parse_model_ref
    from halo_harness.permissions import PermissionEngine
    from halo_harness.providers.stream import ProviderCreds
    from tests.helpers.mock_openai import MockUpstream, SCENARIOS
    SCENARIOS["scoped-read"] = _scn_scoped_read
    root = Path(os.path.realpath(tempfile.mkdtemp(prefix="claude-md-scoped-")))
    proj, home = root / "proj", root / "home"
    for rel, text in (("src/a/b.py", "x = 1\n"), ("src/c.py", "y = 2\n"), ("README.md", "readme\n"),
                      ("web/x.tsx", "t\n"), ("web/x.ts", "t\n"), ("other/web/x.ts", "t\n"),
                      (".claude/rules/py.md", "---\npaths: [\"src/**/*.py\"]\n---\nPY-RULE-7 use four spaces.\n"),
                      (".claude/rules/web.md", "---\npaths: \"web/*.{ts,tsx}\"\n---\nWEB-RULE-9\n")):
        (proj / rel).parent.mkdir(parents=True, exist_ok=True)
        (proj / rel).write_text(text, encoding="utf-8")
    (home / ".claude").mkdir(parents=True, exist_ok=True)
    saved = {k: os.environ.get(k) for k in ("BRIDGE_TEST_HOME", "BRIDGE_TEST_ANCESTOR_ROOT", "BRIDGE_OPENROUTER_BASE_URL")}
    os.environ["BRIDGE_TEST_HOME"] = str(home)
    os.environ["BRIDGE_TEST_ANCESTOR_ROOT"] = str(root)
    mock = MockUpstream().start()
    try:
        bundle = discover_instructions(proj, FakeSettings(), trusted=True)
        web = [r for r in bundle.scoped_rules if "WEB-RULE-9" in r.text]
        ctx.check(f"P2-f: a comma inside braces does not split the pattern, got {web and web[0].patterns!r}",
                  bool(web) and web[0].patterns == ["web/*.{ts,tsx}"])
        hits = lambda rel: sorted(r.path.name for r in bundle.scoped_rules_for(proj / rel))  # noqa: E731
        ctx.check(f"src/**/*.py matches a file below src/, got {hits('src/a/b.py')}", hits("src/a/b.py") == ["py.md"])
        ctx.check(f"`**/` matches zero folders too, got {hits('src/c.py')}", hits("src/c.py") == ["py.md"])
        ctx.check(f"braces: web/x.ts and web/x.tsx, got {hits('web/x.ts')} {hits('web/x.tsx')}",
                  hits("web/x.ts") == ["web.md"] and hits("web/x.tsx") == ["web.md"])
        ctx.check(f"a pattern with a folder is anchored at the rule's folder, got {hits('other/web/x.ts')}",
                  hits("other/web/x.ts") == [])
        ctx.check("a file outside the rule's folder never matches",
                  bundle.scoped_rules_for(home / "src" / "x.py") == [])

        os.environ["BRIDGE_OPENROUTER_BASE_URL"] = mock.base_url
        model = "or:mock/scoped-read"

        def _new(log=None):
            return Session(cwd=proj, model_ref=parse_model_ref(model), session_log=log,
                           model_profile=ModelProfile(context_tokens=200_000, max_output_tokens=1_000),
                           creds=ProviderCreds(base_url=mock.base_url, api_key="k"), state_dir=root / "state",
                           model_label=model, session_context=SessionContext(cwd=proj, model_label=model),
                           openrouter_base_url=mock.base_url, max_turns=5,
                           permission_engine=PermissionEngine(mode="auto", cwd=proj))

        def _scoped(s):
            return [n for n in s.log.nodes() if n.get("type") == "snapshot" and n.get("kind") == "scoped_rule"]

        session = _new()
        ctx.check("nothing is given at the start", _scoped(session) == [])
        _SCOPED_TARGET[:] = [str(proj / "src" / "a" / "b.py")]
        _SCOPED_BODIES.clear()
        list(session.turn("read b"))
        snaps = _scoped(session)
        ctx.check(f"one scoped_rule snapshot after the Read, got {len(snaps)}", len(snaps) == 1)
        text = snaps[0]["content"][0]["text"] if snaps else ""
        want = (f"## {proj / '.claude' / 'rules' / 'py.md'}\n\n(a rule for files matching src/**/*.py; given because"
                " you touched src/a/b.py)\n\nPY-RULE-7 use four spaces.")
        ctx.check(f"the exact text, got {text!r}", text == want)
        ctx.check("the model's next request carries it", len(_SCOPED_BODIES) == 2
                  and "PY-RULE-7" in json.dumps(_SCOPED_BODIES[1]) and "PY-RULE-7" not in json.dumps(_SCOPED_BODIES[0]))
        _SCOPED_TARGET[:] = [str(proj / "src" / "c.py")]
        list(session.turn("read c"))
        _SCOPED_TARGET[:] = [str(proj / "README.md")]
        list(session.turn("read the readme"))
        ctx.check(f"a second match and another file add nothing, got {len(_scoped(session))}",
                  len(_scoped(session)) == 1)
        resumed = _new(session.log)
        _SCOPED_TARGET[:] = [str(proj / "src" / "a" / "b.py")]
        list(resumed.turn("read b again"))
        ctx.check(f"a resumed session knows the rule was given, got {len(_scoped(resumed))}", len(_scoped(resumed)) == 1)
        for i in range(60):
            resumed.log.append_user([{"type": "text", "text": f"question {i} " + "x" * 400}])
            resumed.log.append_assistant(content=[{"type": "text", "text": f"answer {i} " + "y" * 400}],
                                         stop_reason="end_turn")
        resumed.model_profile = ModelProfile(context_tokens=10_000, max_output_tokens=1_000)  # room to compact
        list(resumed._run_compaction(1, trigger="auto"))
        resumed.model_profile = ModelProfile(context_tokens=200_000, max_output_tokens=1_000)
        nodes = resumed.log.nodes()
        cut = max(i for i, n in enumerate(nodes) if n.get("type") == "compacted")
        ctx.check("a compaction does not re-attach it", not any(n.get("kind") == "scoped_rule" for n in nodes[cut:]))
        _SCOPED_TARGET[:] = [str(proj / "src" / "c.py")]
        list(resumed.turn("read c after the compaction"))
        nodes = resumed.log.nodes()
        again = [n for n in nodes[cut:] if n.get("kind") == "scoped_rule"]
        ctx.check(f"after the compaction it comes again at the next touch, got {len(again)}", len(again) == 1
                  and "given because you touched src/c.py" in again[0]["content"][0]["text"])
    finally:
        mock.stop()
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


@test
def test_scoped_rule_caps(ctx: Ctx):
    """3.6.0.37 P2-e: a rule over SCOPED_RULE_MAX_CHARS is cut at a line end and says where the whole rule is; one
    step gives at most SCOPED_RULES_STEP_MAX rules; one that did not fit is not given and comes at its next touch."""
    from halo_harness.agent import scoped_rules as SR
    from halo_harness.config.claude_md import ScopedRule
    ctx.check("the caps", (SR.SCOPED_RULE_MAX_CHARS, SR.SCOPED_RULES_STEP_MAX, SR.SCOPED_RULES_STEP_MAX_CHARS)
              == (8000, 3, 24000))
    root = Path(os.path.realpath(tempfile.mkdtemp(prefix="claude-md-scoped-caps-")))
    big = ScopedRule(path=root / "big.md", text="line of text\n" * 700, patterns=["*.py"], base=root)
    text = SR.block(big, "a.py")
    body = text.split("\n\n", 2)[2]
    ctx.check(f"cut at a line end, the cut line names the file, got {body[-80:]!r}",
              body.endswith("line of text\n[cut at 8,000 characters: the whole rule is " + str(root / "big.md") + "]")
              and len(body) - len(body.rsplit("\n", 1)[1]) <= SR.SCOPED_RULE_MAX_CHARS)

    class _Log:
        def __init__(self):
            self.n = []

        def nodes(self):
            return list(self.n)

        def append_snapshot(self, content, *, kind):
            self.n.append({"type": "snapshot", "kind": kind, "content": content})

    class _Ctx:
        pass

    class _S:
        pass

    s = _S()
    s.cwd, s.log, s.session_context = root, _Log(), _Ctx()
    rules = [ScopedRule(path=root / f"r{i}.md", text=f"RULE-{i}", patterns=["*.py"], base=root) for i in range(4)]
    s.session_context.instructions = type("B", (), {"scoped_rules": rules})()
    SR.touched(s, "Read", {"file_path": str(root / "a.py")}, "ok", False)
    SR.touched(s, "Grep", {"path": str(root)}, str(root / "b.py"), False)
    SR.touched(s, "Read", {"file_path": str(root / "c.py")}, "No such file", True)
    ctx.check(f"only the successful Read is queued, got {s._scoped_pending!r}", s._scoped_pending == [str(root / "a.py")])
    first = SR.step(s) or []
    ctx.check(f"three rules in one step, got {len(first)}", len(first) == 3 and len(s.log.n) == 1)
    ctx.check("nothing more until a touch", SR.step(s) is None)
    SR.touched(s, "Glob", {"pattern": "*.py"}, str(root / "b.py"), False)
    second = SR.step(s) or []
    ctx.check(f"the fourth comes at the next touch, a Glob's path, got {second!r}",
              len(second) == 1 and second[0].endswith("RULE-3"))


@test
def test_scoped_rule_with_a_long_paths_list_is_given(ctx: Ctx):
    """3.6.0.37 P2 (review F2): the line that says why a rule is given names at most SCOPED_RULE_GLOBS_SHOWN globs and
    then "and N more", so a rule with 3,000 globs (the review's case) is given at its first touch, and a block of a
    rule at its text cap still fits one step."""
    from halo_harness.agent import scoped_rules as SR
    from halo_harness.config.claude_md import ScopedRule
    root = Path(os.path.realpath(tempfile.mkdtemp(prefix="claude-md-scoped-globs-")))
    globs = [f"p{i}/**" for i in range(3000)]
    rule = ScopedRule(path=root / "big.md", text="BIG\n", patterns=globs, base=root)
    text = SR.block(rule, "p1/x")
    ctx.check(f"the exact text, got {text[:200]!r}", text == (
        f"## {root / 'big.md'}\n\n(a rule for files matching p0/**, p1/**, p2/**, p3/**, p4/** and 2995 more; given"
        " because you touched p1/x)\n\nBIG\n"))
    few = SR.block(ScopedRule(path=root / "few.md", text="F", patterns=globs[:5], base=root), "p1/x")
    ctx.check(f"five globs name all five and no 'more', got {few!r}",
              "matching p0/**, p1/**, p2/**, p3/**, p4/**; given" in few)
    full = SR.block(ScopedRule(path=root / "full.md", text="t" * 20000, patterns=globs, base=root), "p1/x")
    ctx.check(f"a rule at its text cap fits one step, got {len(full)}", len(full) <= SR.SCOPED_RULES_STEP_MAX_CHARS)

    class _Log:
        def __init__(self):
            self.n = []

        def nodes(self):
            return list(self.n)

        def append_snapshot(self, content, *, kind):
            self.n.append({"type": "snapshot", "kind": kind, "content": content})

    s = type("S", (), {})()
    s.cwd, s.log, s.session_context = root, _Log(), type("C", (), {})()
    s.session_context.instructions = type("B", (), {"scoped_rules": [rule]})()
    SR.touched(s, "Read", {"file_path": str(root / "p1" / "x")}, "q", False)
    given = SR.step(s) or []
    ctx.check(f"given at the first touch, got {len(given)} blocks", given == [text] and len(s.log.n) == 1)
    ctx.check("five globs are named, a named constant", getattr(SR, "SCOPED_RULE_GLOBS_SHOWN", None) == 5)


def _scoped_touch(fn):
    """A project with one rule `src/**/*.py`, a real Session (a scratch home, no model); `fn(session, proj, touch)`,
    where `touch(name, input)` runs one call through the real dispatch and the step before the next model call, and
    returns the `scoped_rule` snapshots of the session's log."""
    from halo_harness.agent import scoped_rules as SR
    from halo_harness.agent.assemble import SessionContext
    from halo_harness.agent.loop import Session
    from halo_harness.model import ModelProfile, parse_model_ref
    from halo_harness.permissions import PermissionEngine
    from halo_harness.providers.stream import ProviderCreds
    root = Path(os.path.realpath(tempfile.mkdtemp(prefix="claude-md-scoped-touch-")))
    proj = root / "proj"
    for rel, text in (("src/a/b.py", "x = 1\n"), (".claude/rules/py.md", "---\npaths: [\"src/**/*.py\"]\n---\nPY-RULE-7\n")):
        (proj / rel).parent.mkdir(parents=True, exist_ok=True)
        (proj / rel).write_text(text, encoding="utf-8")
    (root / "home" / ".claude").mkdir(parents=True, exist_ok=True)
    saved = {k: os.environ.get(k) for k in ("BRIDGE_TEST_HOME", "BRIDGE_TEST_ANCESTOR_ROOT")}
    os.environ["BRIDGE_TEST_HOME"], os.environ["BRIDGE_TEST_ANCESTOR_ROOT"] = str(root / "home"), str(root)
    try:
        s = Session(cwd=proj, model_ref=parse_model_ref("ant:sonnet"), model_profile=ModelProfile(),
                    creds=ProviderCreds(base_url="http://x", api_key="k"), state_dir=root / "state", model_label="sonnet",
                    session_context=SessionContext(cwd=proj, model_label="sonnet"),
                    permission_engine=PermissionEngine(mode="auto", cwd=proj))

        def touch(name, inp):
            list(s._dispatch_tools(1, [{"type": "tool_use", "id": f"call_{name}", "name": name, "input": inp}]))
            SR.step(s)
            return [n for n in s.log.nodes() if n.get("type") == "snapshot" and n.get("kind") == "scoped_rule"]
        fn(s, proj, touch)
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


@test
def test_scoped_rule_comes_again_after_clear(ctx: Ctx):
    """3.6.0.37 P2-d: after `/clear` a rule is forgotten and given again at the next matching touch, in the new log."""
    def run(s, proj, touch):
        read = {"file_path": str(proj / "src" / "a" / "b.py")}
        ctx.check("given at the first Read", len(touch("Read", read)) == 1 and len(touch("Read", read)) == 1)
        old_id = s.log.session_id
        s.clear()
        again = touch("Read", read)
        ctx.check(f"after /clear it comes again in the new log, got {len(again)}", s.log.session_id != old_id
                  and len(again) == 1 and "PY-RULE-7" in again[0]["content"][0]["text"])
    _scoped_touch(run)


@test
def test_scoped_rule_comes_again_after_a_conversation_rewind(ctx: Ctx):
    """3.6.0.37 join of P2 and P12a: `/rewind turn N` takes the conversation back behind a `compacted` marker
    (conversation_rewind.take_back), so a rule whose snapshot was taken back is forgotten as after a compaction and
    given again at its next touch. A rule given in turn 2; a rewind to before turn 2; the same file touched again:
    the rule is given again."""
    from halo_harness.agent import conversation_rewind as cr

    def run(s, proj, touch):
        read = {"file_path": str(proj / "src" / "a" / "b.py")}
        for turn, text in ((1, "first"), (2, "second")):
            cr.note_turn(s, turn, s.log.append_user([{"type": "text", "text": text}]), text)
        given = touch("Read", read)
        ctx.check(f"given in turn 2, got {len(given)}", len(given) == 1)
        outs: list = []
        cr.pump(s, {"turn": 2, "files": None}, outs.append)
        nodes = s.log.nodes()
        ctx.check("the rewind took turn 2 back (a `compacted` marker, then its `rewind` node)",
                  nodes[-1].get("type") == "rewind" and any(n.get("type") == "compacted" for n in nodes))
        again = touch("Read", read)
        ctx.check(f"the same file touched again: the rule is given again, got {len(again)} snapshots",
                  len(again) == 2 and "PY-RULE-7" in again[-1]["content"][0]["text"])
    _scoped_touch(run)


@test
def test_scoped_rule_from_a_glob_through_the_dispatch(ctx: Ctx):
    """3.6.0.37 P2-b: the paths a Glob returned count as a touch, through the loop's own call site; a Grep does not."""
    def run(s, proj, touch):
        ctx.check("a Grep that finds the file gives nothing", touch("Grep", {"pattern": "x", "path": str(proj)}) == [])
        snaps = touch("Glob", {"pattern": "**/*.py", "path": str(proj)})
        ctx.check(f"a Glob that lists src/a/b.py gives the rule, got {len(snaps)}", len(snaps) == 1
                  and "given because you touched src/a/b.py" in snaps[0]["content"][0]["text"])
    _scoped_touch(run)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
