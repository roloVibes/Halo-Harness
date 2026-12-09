"""halo_harness.agent.scoped_rules -- a `.claude/rules/*.md` rule with `paths:` reaches the model (Halo 3.6.0.37 P2).

    touched(session, name, tool_input, content, is_error)
                            from `_finalize_tool_result` (agent/loop.py): a successful Read, Edit, Write or
                            NotebookEdit queues its path, a Glob the paths it returned (Grep does not count)
    step(session) -> list | None
                            before each model call (beside crew/kinds_note.step): ONE snapshot of kind
                            "scoped_rule" with every rule a queued path matches that was not given yet
    compacted(session) / cleared(session)
                            a compaction or /clear forgets what was given: a rule comes again at its next touch
    switched(session)       an in-app resume: what was given is read from the resumed session's own log

Which rules: the session's CLAUDE.md chain's (`session_context.instructions.scoped_rules`), so a session gets scoped
rules exactly when it was given the chain (a bare session has none). The globs: config/claude_md.scoped_rule_match.
What was given is rebuilt from the log on a resume (the `## <rule path>` first line of each block of this kind after
the last compaction); nothing new is stored. Never raises.
"""

from __future__ import annotations

KIND = "scoped_rule"
SCOPED_RULE_MAX_CHARS = 8000   # one rule's own text; past it the text is cut at a line end and CUT says so
SCOPED_RULES_STEP_MAX = 3      # rules in one step's snapshot
SCOPED_RULES_STEP_MAX_CHARS = 24000  # characters in one step's snapshot; a rule that does not fit stays not given
SCOPED_RULE_GLOBS_SHOWN = 5    # globs WHY names; past them " and N more", so a long `paths:` list still fits a step
WHY = "(a rule for files matching {patterns}; given because you touched {path})"
MORE = " and {n} more"
CUT = "[cut at 8,000 characters: the whole rule is {path}]"
_PATH_TOOLS = {"Read": "file_path", "Edit": "file_path", "Write": "file_path", "NotebookEdit": "notebook_path"}


def _rules(session) -> list:
    ctx = getattr(session, "session_context", None)
    bundle = getattr(ctx, "instructions", None) if ctx is not None else None
    return list(getattr(bundle, "scoped_rules", None) or [])


def touched(session, name: str, tool_input, content, is_error: bool) -> None:
    if is_error or not _rules(session):
        return  # the fast path: nothing is kept for a session without scoped rules
    try:
        paths = []
        if name in _PATH_TOOLS and isinstance(tool_input, dict):
            p = tool_input.get(_PATH_TOOLS[name])
            if isinstance(p, str) and p:
                paths.append(p)
        elif name == "Glob" and isinstance(content, str) and content != "No files found":
            paths.extend(line for line in content.splitlines() if line and not line.startswith("... ["))
        if not paths:
            return
        from pathlib import Path
        cwd = Path(str(getattr(session, "cwd", ".")))
        pending = getattr(session, "_scoped_pending", None) or []
        pending.extend(str(Path(p) if Path(p).is_absolute() else cwd / p) for p in paths)
        session._scoped_pending = pending
    except Exception:
        pass


def _given(session) -> set:
    given = getattr(session, "_scoped_given", None)
    if given is None:  # a new or resumed session: what the log already gave since its last compaction
        given = set()
        try:
            nodes = session.log.nodes()
            cut = max([i for i, n in enumerate(nodes) if n.get("type") == "compacted"], default=-1)
            for n in nodes[cut + 1:]:
                if n.get("type") == "snapshot" and n.get("kind") == KIND:
                    for b in n.get("content") or []:
                        text = b.get("text") if isinstance(b, dict) else None
                        if isinstance(text, str) and text.startswith("## "):
                            given.add(text.split("\n", 1)[0][3:])
        except Exception:
            pass
        session._scoped_given = given
    return given


def block(rule, rel: str) -> str:
    """One rule's text: `## <rule path>`, the line that says why it is given, then the rule (capped)."""
    text = rule.text or ""
    if len(text) > SCOPED_RULE_MAX_CHARS:
        head = text[:SCOPED_RULE_MAX_CHARS]
        at = head.rfind("\n")
        text = (head[:at + 1] if at > 0 else head + "\n") + CUT.format(path=rule.path)
    shown = [str(p) for p in rule.patterns[:SCOPED_RULE_GLOBS_SHOWN]]
    rest = len(rule.patterns) - len(shown)
    why = WHY.format(patterns=", ".join(shown) + (MORE.format(n=rest) if rest > 0 else ""), path=rel)
    return f"## {rule.path}\n\n{why}\n\n{text}"


def step(session) -> "list | None":
    pending = getattr(session, "_scoped_pending", None)
    if not pending:
        return None
    try:
        session._scoped_pending = []
        from halo_harness.config.claude_md import scoped_rule_match
        rules, given = _rules(session), _given(session)
        picked: dict = {}
        for p in pending:
            for rule in rules:
                key = str(rule.path)
                if key in given or key in picked:
                    continue
                rel = scoped_rule_match(rule, p)
                if rel is not None:
                    picked[key] = block(rule, rel)
        texts, total = [], 0
        for key, text in picked.items():
            if len(texts) >= SCOPED_RULES_STEP_MAX or total + len(text) > SCOPED_RULES_STEP_MAX_CHARS:
                continue  # not given: it comes at its next touch
            texts.append(text)
            total += len(text)
            given.add(key)
        if not texts:
            return None
        session.log.append_snapshot([{"type": "text", "text": t} for t in texts], kind=KIND)
        return texts
    except Exception:
        return None


def compacted(session) -> None:
    """A compaction: the kept tail drops what was given (compact_budget.REINJECTED); the next touch gives it again.
    The paths touched since the last step stay queued."""
    session._scoped_given = set()


def cleared(session) -> None:
    """/clear: a new conversation; nothing given, nothing queued."""
    session._scoped_given = set()
    session._scoped_pending = []


def switched(session) -> None:
    """An in-app resume (`/resume`, Ctrl+P: agent/session_switch.py): another session's log. What was given is read
    from that log at the next use, as a new process reads it; the paths the old session touched are not queued."""
    session._scoped_given = None
    session._scoped_pending = []
