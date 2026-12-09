"""halo_harness.tools.todowrite -- the TodoWrite tool (H2 scope A): a
structured, session-visible task list. Each call REPLACES the whole list
(never merges); the tool validates shape (every item has content/status/
activeForm, status is one of pending/in_progress/completed, at most one
in_progress at a time) and echoes the rendered list back so both the model
and a transcript reader can see current state.
"""

from __future__ import annotations

from halo_harness.tools.base import Tool, ToolContext, ToolResult

DESCRIPTION = (
    "Use this tool to create and manage a structured task list for the current session. This helps "
    "track progress, organize complex multi-step work, and give the user visibility into what you "
    "are doing.\n\n"
    "Use it proactively for any non-trivial multi-step task; skip it for a single, trivial action. "
    "Mark a task completed IMMEDIATELY after finishing it -- never batch completions at the end. "
    "Keep at most ONE task `in_progress` at a time. Each call REPLACES the entire list with the one "
    "you send, so always send the full current list, not just what changed."
)

_VALID_STATUS = ("pending", "in_progress", "completed")
_BOX = {"pending": "[ ]", "in_progress": "[~]", "completed": "[x]"}

# 3.6.0.37 P9: the list a compaction attaches again (agent/loop.py), in the tool's own words
TODO_SNAPSHOT_HEAD = "Your todo list (your last TodoWrite call; send the whole list when you change it):"
TODO_SNAPSHOT_MAX = 30  # items; past it one line says how many more
TODO_ITEM_MAX_CHARS = 200  # an item's text; a longer one is cut and ends "..."


def render_lines(todos: list) -> list:
    """One box line an item: the tool's echo and the snapshot's lines (a checked list)."""
    return [f"{_BOX[item['status']]} {item['content']}" for item in todos]


def snapshot_text(todos) -> str:
    """The `todos` snapshot's text; "" when there is no list, it is empty, or every item is completed."""
    if not isinstance(todos, list):
        return ""
    items = [t for t in todos if isinstance(t, dict) and t.get("status") in _BOX and isinstance(t.get("content"), str)]
    if not any(t["status"] != "completed" for t in items):
        return ""
    shown = [dict(t, content=(t["content"] if len(t["content"]) <= TODO_ITEM_MAX_CHARS
                              else t["content"][:TODO_ITEM_MAX_CHARS - 3] + "..."))
             for t in items[:TODO_SNAPSHOT_MAX]]
    lines = [TODO_SNAPSHOT_HEAD] + render_lines(shown)
    if len(items) > TODO_SNAPSHOT_MAX:
        lines.append(f"... and {len(items) - TODO_SNAPSHOT_MAX} more")
    return "\n".join(lines)


_TWO = object()  # two compactions share one summary text and stood with different lists: which one cannot be told


def _first_text(node) -> str:
    """The text of a user node's first block ("" when it is no text): a compaction's summary node, and the first
    copy a conversation rewind writes after its marker."""
    content = node.get("content") if isinstance(node, dict) and node.get("type") == "user" else None
    first = content[0] if isinstance(content, list) and content else None
    text = first.get("text") if isinstance(first, dict) and first.get("type") == "text" else None
    return text if isinstance(text, str) else ""


def last_list_in_log(nodes) -> "list | None":
    """After a resume: the `todos` of the last TodoWrite call whose result was not an error; None when there is
    none or its `todos` is not a list (an older list is never used in its place). 3.6.0.37 join (P12a): a
    conversation rewind (a `compacted` node with trigger "rewind") takes back everything before it; only the kept
    part, copied after it (assistant nodes and `compaction_tail` user nodes holding tool_result blocks), counts, so a
    taken-back list never comes back. Join review (P9 x P12a): a kept part that stood behind a compaction begins
    with that compaction's summary, and the call of its list was summarized there: the list that stood when that
    compaction ran is kept (none when two compactions share that summary text and stood with different lists: never
    a wrong list)."""
    nodes = list(nodes or [])
    calls, last = {}, None
    stood: dict = {}  # a compaction's summary text -> the call that stood when it ran
    for i, n in enumerate(nodes):
        if n.get("type") == "compacted":
            head = _first_text(nodes[i + 1]) if i + 1 < len(nodes) else ""
            if n.get("trigger") == "rewind":
                kept = stood.get(head) if head else None
                calls, last = {}, (None if kept is _TWO else kept)
            elif head:
                before = stood.get(head, last)
                stood[head] = last if before is last or (before is not _TWO and before == last) else _TWO
        elif n.get("type") == "assistant":
            for b in n.get("content") or []:
                if isinstance(b, dict) and b.get("type") == "tool_use" and b.get("name") == "TodoWrite":
                    calls[b.get("id")] = b.get("input")
        elif n.get("type") == "tool_result" and n.get("tool_use_id") in calls and not n.get("is_error"):
            last = calls[n.get("tool_use_id")]
        elif n.get("type") == "user" and n.get("kind") == "compaction_tail":
            for b in n.get("content") or []:
                if isinstance(b, dict) and b.get("type") == "tool_result" and b.get("tool_use_id") in calls \
                        and not b.get("is_error"):
                    last = calls[b.get("tool_use_id")]
    todos = last.get("todos") if isinstance(last, dict) else None
    return todos if isinstance(todos, list) else None


class TodoWriteTool(Tool):
    name = "TodoWrite"
    description = DESCRIPTION
    input_schema = {
        "type": "object",
        "properties": {
            "todos": {
                "type": "array",
                "description": "The full, up to date todo list",
                "items": {
                    "type": "object",
                    "properties": {
                        "content": {"type": "string"},
                        "status": {"type": "string", "enum": list(_VALID_STATUS)},
                        "activeForm": {"type": "string", "description": "Present-tense form shown while this item is in_progress"},
                    },
                    "required": ["content", "status", "activeForm"],
                },
            },
        },
        "required": ["todos"],
    }

    def summary(self, input: dict) -> str:
        todos = input.get("todos") if isinstance(input, dict) else None
        return f"TodoWrite({len(todos) if isinstance(todos, list) else 0} items)"

    def run(self, input: dict, ctx: ToolContext) -> ToolResult:
        todos = input.get("todos") if isinstance(input, dict) else None
        if not isinstance(todos, list):
            return ToolResult("The todos parameter must be a list", is_error=True)

        in_progress = 0
        for i, item in enumerate(todos):
            if not isinstance(item, dict):
                return ToolResult(f"todos[{i}] must be an object", is_error=True)
            content = item.get("content")
            status = item.get("status")
            active_form = item.get("activeForm")
            if not content or not isinstance(content, str):
                return ToolResult(f"todos[{i}].content is required and must be a string", is_error=True)
            if status not in _VALID_STATUS:
                return ToolResult(f"todos[{i}].status must be one of {list(_VALID_STATUS)}, got {status!r}", is_error=True)
            if not active_form or not isinstance(active_form, str):
                return ToolResult(f"todos[{i}].activeForm is required and must be a string", is_error=True)
            if status == "in_progress":
                in_progress += 1

        if in_progress > 1:
            return ToolResult(f"At most one todo may be in_progress at a time, got {in_progress}", is_error=True)

        if isinstance(getattr(ctx, "bash_state", None), dict):
            ctx.bash_state["todos"] = todos
        lines = render_lines(todos)
        return ToolResult("Todos updated:\n" + ("\n".join(lines) if lines else "(empty list)"))
