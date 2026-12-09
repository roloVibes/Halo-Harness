"""halo_harness.agent.error_class_line -- 3.6.0.37 P13: the model is told a failed tool call's class.

Halo classes a tool's own failure from its text (`agent/loop.py` `_classify_tool_error_text`) and stores the class on
the log's `tool_result` node. The result the model reads, and the log stores, now starts with one line naming it:

    [error class: multiple_matches]

Only for the classes a tool's own text yields (`TOLD_ERROR_CLASSES`): never on a success, never on `other`, never
on a call Halo itself rejected (a permission denial, an interrupt, a bad shape, the loop breaker: they carry their
own words) and never on a result a PostToolUse hook turned into an error. The terminal's card, the Feed, stream-json
and a PostToolUse hook get the tool's words without it (`untold` takes it back off a stored node for the Feed's
backlog). Largest size: 31 characters and a newline (the longest class names are 16 characters).
"""

from __future__ import annotations

TOLD_ERROR_CLASSES = ("read_before_edit", "multiple_matches", "not_found", "timeout", "mcp_error")
ERROR_CLASS_LINE = "[error class: {cls}]"


def told(content, cls):
    """`content` with the class's line first (a string: the line and a newline; a block list: a text block first);
    unchanged when `cls` is not one of the told classes."""
    if cls not in TOLD_ERROR_CLASSES:
        return content
    line = ERROR_CLASS_LINE.format(cls=cls)
    if isinstance(content, list):
        return [{"type": "text", "text": line}] + content
    return f"{line}\n{content}"


def untold(content, cls):
    """The stored `content` without the line `told` put there for `cls` (anything else unchanged)."""
    if cls not in TOLD_ERROR_CLASSES:
        return content
    line = ERROR_CLASS_LINE.format(cls=cls)
    if isinstance(content, str) and content.startswith(line + "\n"):
        return content[len(line) + 1:]
    if isinstance(content, list) and content and content[0] == {"type": "text", "text": line}:
        return content[1:]
    return content
