"""tests.test_prompt_lean -- Halo 3.3.5.0 R4: the lean profile
(agent/prompt_lean.py), what Halo sends a local model or one with a window
under 64k. In-process, a fresh home of its own (topic files seeded here,
never the real memory directory); the loop rig for one real request:

1. the topic index: one pointer line per topic file (its name and one
   sentence), the `prompt.topics_max` newest by mtime, then "N more:
   `/memory topics`"; `/memory topics` lists them all;
2. the memory cap: MEMORY.md held to `prompt.memory_max_tokens`, its newest
   lines kept, the cut said in one line;
3. the tool cap by window class and by card: under 16,384 the core names, a
   32k model the built-in (core) set with the long tail dropped (3.3.16.1: Task
   once, as Agent), under 65,536 sixty-four, above it none; the steward
   profile's `tools_max` wins; a model whose card says no tools gets none;
4. `prompt.lean`: auto is local or a window under 64k; a cloud model with a
   large window is untouched; off turns it off for a local model too; through
   the rig the request a local model gets holds the pointer lines.
Run: python -m tests.test_prompt_lean
"""
from __future__ import annotations

import os
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

os.environ.setdefault("BRIDGE_TEST_HOME", tempfile.mkdtemp(prefix="pb_lean-"))
os.environ.setdefault("BRIDGE_TEST_NO_BACKGROUND_NET", "1")

from tests.helpers.runner import Ctx, new_registry, print_results, run_all  # noqa: E402

test, TESTS = new_registry()


def _topics(n: int) -> "tuple[Path, list]":
    from halo_harness.config.memory import TopicFile
    d = Path(tempfile.mkdtemp(prefix="pb_topics-"))
    out = []
    for i in range(n):
        p = d / f"topic_{i:02d}.md"
        p.write_text("x", encoding="utf-8")
        t = time.time() - (n - i) * 60  # topic_{n-1} is the newest
        os.utime(p, (t, t))
        out.append(TopicFile(path=p, name=f"topic_{i:02d}", type="project",
                             description=f"Topic {i} holds the notes of round {i}. It also says a lot more after that.",
                             modified=None))
    return d, out


def _session(ref: str, window: int, **extra):
    from halo_harness.model import parse_model_ref
    return SimpleNamespace(model_ref=parse_model_ref(ref), model_profile=SimpleNamespace(context_tokens=window), **extra)


@test
def test_the_topic_index_as_pointers_the_newest_first(ctx: Ctx):
    from halo_harness.agent.prompt_lean import trim_topics
    _d, entries = _topics(20)
    head = "## Topic files (read on demand -- not included in full here)"
    full = head + "\n\n" + "\n".join(f"- {e.name} (project): {e.description}" for e in entries)
    out = trim_topics(full, entries, 12)
    lines = out.split("\n")[2:]
    ctx.check(f"12 pointers and the more line, got {len(lines)}", len(lines) == 13)
    ctx.check(f"the newest first, got {lines[:2]}", lines[0].startswith("- topic_19:") and lines[1].startswith("- topic_18:"))
    ctx.check(f"one sentence each, got {lines[0]!r}", lines[0] == "- topic_19: Topic 19 holds the notes of round 19.")
    ctx.check(f"the more line, got {lines[-1]!r}", lines[-1] == "8 more: `/memory topics` lists every topic file")
    ctx.check("shorter than the full list", len(out) < len(full) / 1.5)


@test
def test_memory_topics_lists_every_topic_file(ctx: Ctx):
    from halo_harness.commands.builtins import _cmd_memory
    from halo_harness.config.memory import MemoryIndex
    _d, entries = _topics(14)
    store = SimpleNamespace(enabled=True, memory_dir_path=Path("/m"),
                            load_index=lambda: MemoryIndex(text="", exists=True, topics=entries))
    out = _cmd_memory("topics", SimpleNamespace(memory_store=store))
    ctx.check(f"every topic file, got {out.splitlines()[:2]}", out.splitlines()[0].endswith(": 14") and len(out.splitlines()) == 15)


@test
def test_the_memory_cap_keeps_the_newest_and_says_the_cut(ctx: Ctx):
    from halo_harness.agent.prompt_composition import tokens_of
    from halo_harness.agent.prompt_lean import cap_memory
    body = "\n".join(f"- [entry {i}](e{i}.md) -- a memory line long enough to cost a few tokens each" for i in range(400))
    text = "Memory directory: /m\n\n# Memory (auto-loaded from MEMORY.md)\n\n# MEMORY.md\n" + body
    out = cap_memory(text, 1000)
    ctx.check(f"held near the cap, got {tokens_of(out)}", tokens_of(out) <= 1050)
    ctx.check("the newest entry kept, the oldest cut", "[entry 399]" in out and "[entry 0]" not in out)
    ctx.check("the heading kept", "# MEMORY.md" in out)
    last = out.splitlines()[-1]
    ctx.check(f"the cut said once, got {last!r}", last.startswith("[") and "older memory lines not sent" in last
              and "prompt.memory_max_tokens" in last and out.count("older memory lines") == 1)
    ctx.check("under the cap nothing changes", cap_memory(text, 100000) == text)


@test
def test_a_lean_server_line_is_its_first_sentence(ctx: Ctx):
    """3.6.0.20 P entry 1: a server's line in the lean system text is its first sentence, at most 160 characters
    (prompt_lean._sentence, which ends a cut with "..."); a server with no words keeps its line; the full text keeps
    the whole line."""
    from halo_harness.agent.prompt import build_system_prompt
    from halo_harness.agent.prompt_lean_system import lean_system_text
    long_line = "Keeps the team's notes " + "and links them to every page you open in it " * 20
    plain = "Notes. They are kept for you."
    servers = [{"name": "notes", "instructions": long_line + "\nSecond line."}, {"name": "kb", "instructions": ""},
               {"name": "plain", "instructions": plain}]
    full = build_system_prompt(model_label="ol:example-model:30b", cwd="/work", family="generic", mcp_servers=servers,
                               tool_definitions=[{"name": "Read", "description": "Reads a file."}])
    lean = lean_system_text(_session("ol:example-model:30b", 16384), full)
    rows = {ln.split("`")[1]: ln for ln in lean.splitlines() if ln.startswith("  - `")}
    ctx.check(f"the long line cut at 160 characters, got {len(rows.get('notes', ''))}: {rows.get('notes', '')[-40:]!r}",
              rows.get("notes", "").endswith("...") and len(rows["notes"].split("`: ", 1)[1]) <= 160)
    ctx.check(f"a first sentence kept whole, got {rows.get('plain')!r}", rows.get("plain") == "  - `plain`: Notes.")
    ctx.check(f"no words: today's line, got {rows.get('kb')!r}", rows.get("kb") == "  - `kb`: (no server-provided description)")
    ctx.check("the full text keeps the whole line", f"  - `notes`: {long_line.strip()}" in full)


def _lean_cases() -> dict:
    """3.6.0.31 S1 ruling 1: {case: (the lean system text, the lean tool list)} of fixed inputs (no folder, no clock):
    the full text Halo logs, cut for a local model, and the built-in tools capped for one."""
    import json
    from halo_harness.agent.prompt import build_system_prompt
    from halo_harness.agent.prompt_lean import cap_tools
    from halo_harness.agent.prompt_lean_system import lean_system_text
    from halo_harness.tools.registry import ToolRegistry, default_tools
    servers = [{"name": "notes", "instructions": "Keeps the team's notes. And more."}, {"name": "kb", "instructions": ""}]
    out = {}
    for plat in ("win32", "linux"):
        defs = ToolRegistry(default_tools(platform=plat)).definitions()
        for family, srv, extra in (("generic", None, None), ("qwen", servers, None), ("glm", None, "Appended.\n\nMore.")):
            full = build_system_prompt(model_label="ol:example-model:30b", cwd="/work", family=family,
                                       tool_definitions=defs, mcp_servers=srv, append_system_prompt=extra)
            out[f"{plat} {family} system"] = lean_system_text(_session("ol:example-model:30b", 16384), full)
        for ref, window in (("ol:tight:14b@lan", 32768), ("ol:tiny:3b@lan", 16384), ("ol:m@lan", 49152)):
            if plat == "win32":
                continue  # a lean Windows session's one shell is the machine's (Git Bash found or not): Linux only
            kept, dropped = cap_tools(_session(ref, window), defs, platform=plat)
            out[f"{plat} {ref} tools"] = json.dumps([kept, dropped], ensure_ascii=False, sort_keys=True)
    return out


# measured on the base e1605871 (3.6.0.30) by this module's _lean_cases, before S1 changed a line: sha256 of each
LEAN_BASE = {
    "win32 generic system": "9cfd3ee07d69ca2ce13f9bbfbf5713466cc92a9e862aa43e0805bb26a3b57c88",
    "win32 qwen system": "3029f0a6e0a4a00a61d538d706f72a8ed465b4294a0bddd416a8bdd7217be583",
    "win32 glm system": "58ef391c8ce097bdbf0d0730823b52731651f9a0f357f25983deb2877a3d200b",
    "linux generic system": "9cfd3ee07d69ca2ce13f9bbfbf5713466cc92a9e862aa43e0805bb26a3b57c88",
    "linux qwen system": "3029f0a6e0a4a00a61d538d706f72a8ed465b4294a0bddd416a8bdd7217be583",
    "linux glm system": "58ef391c8ce097bdbf0d0730823b52731651f9a0f357f25983deb2877a3d200b",
    "linux ol:tight:14b@lan tools": "f154cd555ee329b3bb55657ba4b0241a8f1087fd6de5ebdeeab05428f6f1ef93",
    "linux ol:tiny:3b@lan tools": "21cc2e2597cee6bbe028b1638d4acc3fdd1a56b358f24aca065ce624d050ceb0",
    "linux ol:m@lan tools": "f154cd555ee329b3bb55657ba4b0241a8f1087fd6de5ebdeeab05428f6f1ef93",
}


@test
def test_the_lean_system_text_and_tool_list_are_the_bases_byte_for_byte(ctx: Ctx):
    """3.6.0.31 S1 ruling 1: the cloud's system text lost its copied tool list; the lean form, built FROM that text,
    is byte for byte what it was (the hashes above), and a logged text of an older session (the list still in it)
    gives the same lean text as today's."""
    import hashlib
    from halo_harness.agent.prompt import build_system_prompt, family_notation
    from halo_harness.agent.prompt_lean_system import lean_system_text
    from halo_harness.tools.registry import ToolRegistry, default_tools
    got = {k: hashlib.sha256(v.encode("utf-8")).hexdigest() for k, v in _lean_cases().items()}
    if os.environ.get("HALO_PRINT_LEAN_BASE") == "1":
        print("\n".join(f"    {k!r}: {v!r}," for k, v in got.items()))
    ctx.check(f"every case measured on the base, got {sorted(set(got) ^ set(LEAN_BASE))}", set(got) == set(LEAN_BASE))
    ctx.check(f"byte for byte the base's, differ: {[k for k in got if got[k] != LEAN_BASE.get(k)]}",
              all(got[k] == LEAN_BASE.get(k) for k in got))
    defs = ToolRegistry(default_tools(platform="linux")).definitions()
    new = build_system_prompt(model_label="ol:example-model:30b", cwd="/work", family="qwen", tool_definitions=defs)
    section = "\n\n## Tools available in this session\n" + "\n".join(
        f"- **{d['name']}**: {(d.get('description') or '').strip().splitlines()[0]}" for d in defs)
    at = new.find("\n\n" + family_notation("qwen"))
    old = new[:at] + section + new[at:]
    s = _session("ol:example-model:30b", 16384)
    ctx.check("an older session's logged text (the list in it) gives today's lean text",
              at > 0 and lean_system_text(s, old) == lean_system_text(s, new) != new)


# After the check of S1 (C1, C4), measured on the base e1605871 by the same inputs: sha256 of the full text a local
# model is built ("generic", /work, the platform's built-ins) and of its lean text with an appended prompt that carries
# a "## Tools available in this session" header of its own
BASE_LEAN_TRICKY = "cd5be946770cf2e99e7858164e04b24253b86098058a0ab8635f95268735d7d8"
TRICKY = "Team rules.\n\n## Tools available in this session\n- **x**: our own list\n\nAfter the list."


@test
def test_an_appended_tools_header_never_cuts_the_lean_text(ctx: Ctx):
    """The check of S1, C4: the lean parse looks for the old tool list only inside the harness section, so an appended
    prompt with a "## Tools available in this session" header of its own keeps the family notation, the working
    directory and the whole append, as on the base (with the list copied, a local model's text, and without)."""
    import hashlib
    from halo_harness.agent.prompt import build_system_prompt
    from halo_harness.agent.prompt_lean_system import lean_system_text
    from halo_harness.tools.registry import ToolRegistry, default_tools
    s = _session("ol:example-model:30b", 16384)
    for plat in ("win32", "linux"):
        defs = ToolRegistry(default_tools(platform=plat)).definitions()
        for copied in (False, True):
            full = build_system_prompt(model_label="ol:example-model:30b", cwd="/work", family="generic",
                                       tool_definitions=defs, append_system_prompt=TRICKY, copied_list=copied)
            lean = lean_system_text(s, full)
            ctx.check(f"{plat}, list copied {copied}: the lean text is the base's ({len(lean):,} chars, ends "
                      f"{lean[-60:]!r})", hashlib.sha256(lean.encode("utf-8")).hexdigest() == BASE_LEAN_TRICKY)


@test
def test_a_local_models_full_text_is_the_bases(ctx: Ctx):
    """The check of S1, C1: a local model's full text (`prompt.lean off`, or what its lean text is cut from) still
    copies each tool's first line, where the base had it: right before the model notes; a cloud model's is the same
    text without that one section. SessionContext decides by the model it is built for. (Proved by what the text is
    made of, not by a hash of it: the Agent tool's own words change with the roster switch, which a whole run of the
    suite sets and a module run alone does not.)"""
    from halo_harness.agent.assemble import SessionContext
    from halo_harness.agent.prompt import build_system_prompt, family_notation, tool_guidance_lines
    from halo_harness.tools.registry import ToolRegistry, default_tools
    for plat in ("win32", "linux"):
        defs = ToolRegistry(default_tools(platform=plat)).definitions()
        kw = dict(model_label="ol:example-model:30b", cwd="/work", family="generic", tool_definitions=defs)
        full, cut = build_system_prompt(copied_list=True, **kw), build_system_prompt(copied_list=False, **kw)
        section = "## Tools available in this session\n" + tool_guidance_lines(defs) + "\n\n"
        ctx.check(f"{plat}: the list copied, one line a tool ({len(defs)}), right before the model notes",
                  full.count(section + family_notation("generic")) == 1 and section.count("\n- **") == len(defs))
        ctx.check(f"{plat}: without that section it is the cloud text, letter for letter ({len(full):,} -> {len(cut):,})",
                  full.replace(section, "", 1) == cut and "## Tools available in this session" not in cut)
    proj = tempfile.mkdtemp(prefix="pb_lean-ctx-")
    reg = ToolRegistry(default_tools(platform="linux"))
    for label, listed in (("ol:example-model:30b", True), ("ol:example-model:30b@lan", True),
                          ("ant:claude-opus-5-5", False), ("or:some/big-model", False)):
        text = SessionContext(cwd=Path(proj), model_label=label, tool_registry=reg).system_prompt
        ctx.check(f"{label}: the copied list {listed}", ("\n\n## Tools available in this session\n- **" in text) is listed)


@test
def test_every_family_notation_gives_a_lean_text(ctx: Ctx):
    """The check of S1, C7: the lean form finds the end of the harness section at the family notation; a notation
    that did not start as the parse expects would send a local model the whole full text. Every family's full text,
    with the list copied and without, is cut."""
    from halo_harness.agent.prompt import IDENTITY_TEXT, _FAMILY_NOTATION, build_system_prompt
    from halo_harness.agent.prompt_lean_system import LEAN_IDENTITY, lean_system_text
    from halo_harness.tools.registry import ToolRegistry, default_tools
    defs = ToolRegistry(default_tools(platform="linux")).definitions()
    s = _session("ol:example-model:30b", 16384)
    for family in sorted(_FAMILY_NOTATION):
        for copied in (False, True):
            full = build_system_prompt(model_label="ol:example-model:30b", cwd="/work", family=family,
                                       tool_definitions=defs, copied_list=copied)
            lean = lean_system_text(s, full)
            ctx.check(f"{family}, list copied {copied}: cut ({len(full):,} -> {len(lean):,} chars)",
                      lean != full and not lean.startswith(IDENTITY_TEXT) and lean.startswith(LEAN_IDENTITY)
                      and _FAMILY_NOTATION[family] in lean)


def _tools(names) -> list:
    return [{"name": n, "description": f"{n} tool", "input_schema": {"type": "object"}} for n in names]


@test
def test_the_tool_cap_by_window_and_by_card(ctx: Ctx):
    from halo_harness.agent.prompt_lean import _builtin_names, cap_tools, tools_cap
    from halo_harness.providers.ollama_fit import CORE_TOOL_NAMES
    builtin = _builtin_names()
    mcp = [f"mcp__fake__t{i}" for i in range(40)]
    catalog = _tools(builtin + mcp)
    s = _session("ol:tight:14b@lan", 32768)
    out, dropped = cap_tools(s, catalog, platform="linux")
    names = [t["name"] for t in out]
    # 3.3.16.1 (agent/prompt_diet.py): Task goes out as Agent only, the built-ins before the MCP tail
    ctx.check(f"a 32k model gets the built-in set (Task once, as Agent), got {len(out)} of {len(catalog)}",
              names == [n for n in builtin if n != "Task"] and dropped == len(mcp))
    small, _ = cap_tools(_session("ol:tiny:3b@lan", 12288), catalog, platform="linux")
    ctx.check(f"under 16,384 the core names, got {[t['name'] for t in small]}",
              sorted(t["name"] for t in small) == sorted(n for n in CORE_TOOL_NAMES if n in builtin))
    ctx.check("under 65,536 sixty-four, above it no cap", tools_cap(_session("ol:m@lan", 49152), 49152) == 64
              and tools_cap(_session("ol:m@lan", 131072), 131072) is None)
    s2 = _session("ol:tight:14b@lan", 32768, _lean_profile_tools_max=5)
    ctx.check("the steward profile's tools_max wins", len(cap_tools(s2, catalog)[0]) == 5)
    s3 = _session("ol:notools:7b@lan", 32768, _switch_caps={"tools": False, "model": "ol:notools:7b@lan"})
    ctx.check("a no-tools card gets none", cap_tools(s3, catalog) == ([], len(catalog)))
    ctx.check("the kept tools keep the catalog's order (a stable prefix)",
              [t["name"] for t in out] == [t["name"] for t in catalog if t["name"] in {x["name"] for x in out}])


@test
def test_lean_auto_on_off_and_cloud_untouched(ctx: Ctx):
    from halo_harness.agent.prompt_lean import active
    from halo_harness.theme import set_config_value, unset_config_value
    ctx.check("auto: a local model is lean", active(_session("ol:wide:14b@lan", 131072)))
    ctx.check("auto: a cloud model with a 200k window is not", not active(_session("ant:claude-opus-5-5", 200000)))
    ctx.check("auto: a cloud model under 64k is", active(_session("or:some/small-model", 32768)))
    set_config_value("prompt.lean", "off")
    try:
        ctx.check("off: a local model is not lean", not active(_session("ol:wide:14b@lan", 32768)))
    finally:
        unset_config_value("prompt.lean")
    from halo_harness.agent.prompt_wire import placement_for
    ctx.check("a cloud model keeps its memory where its snapshot put it", placement_for(_session("ant:claude-opus-5-5", 200000)) == "user")


@test
def test_a_local_request_carries_the_pointer_lines(ctx: Ctx):
    from halo_harness import events
    from tests.helpers.prompt_budget_rig import Rig, answer
    with Rig() as rig:
        rig.script("tight:14b", answer())
        s = rig.session("ol:tight:14b@lan")
        rig.run(s, [events.Command("user_input", {"text": "hi"})])
        system = rig.chats("tight:14b")[-1]["messages"][0]["content"]
        ctx.check("the topic index as pointer lines (name: sentence)", "\n- project_claude_bridge: " in system
                  and "(project):" not in system.split("## Topic files")[-1])
        tools = rig.chats("tight:14b")[-1].get("tools") or []
        from halo_harness.agent.prompt_lean import _builtin_names
        ctx.check(f"a 32k model's tools are the built-in set, got {len(tools)}", 0 < len(tools) <= len(_builtin_names()))


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
