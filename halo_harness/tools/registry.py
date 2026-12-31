"""halo_harness.tools.registry -- ToolRegistry (H2 scope A): name-sorted
tool defs for the wire (a stable prefix so provider prompt caching isn't
invalidated turn to turn -- rule 4/D5), dispatch by name, a bounded
thread pool for a batch of CONSECUTIVE read-only calls (results returned in
call order, not completion order), and `.without`/`.filtered` for the
catalog-freezing step session start applies (bare-name deny/`--disallowedTools`
removal, `--tools`) -- halo_harness/permissions.py decides WHICH names;
this module only knows how to build a registry that omits/keeps them.
"""

from __future__ import annotations

import dataclasses
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as _FutureTimeoutError
from typing import Optional

from halo_harness.agent.planmode import EnterPlanModeTool, ExitPlanModeTool
from halo_harness.tools.agent import AgentTool, TaskTool
from halo_harness.tools.workflow import WorkflowTool  # 3.3.16.0 R3: the router (workflows/router.py)
from halo_harness.tools.ask_user_question import AskUserQuestionTool
from halo_harness.tools.base import Tool, ToolContext, ToolResult
from halo_harness.tools.bash import BashTool
from halo_harness.tools.bash_output import BashOutputTool
from halo_harness.tools.copilot_ask import copilot_tools  # 3.3.17.0 R2: your work's Copilot
from halo_harness.tools.edit import EditTool
from halo_harness.tools.glob_tool import GlobTool
from halo_harness.tools.grep_tool import GrepTool
from halo_harness.tools.knowledge import KnowledgeAddTool, KnowledgeSearchTool
from halo_harness.tools.media import MediaTool
from halo_harness.tools.notebook_edit import NotebookEditTool
from halo_harness.tools.orchestra_claims import orchestra_tools
from halo_harness.tools.read import ReadTool
from halo_harness.tools.browser import BrowserTool
from halo_harness.tools.screenshot import ScreenshotTool
from halo_harness.tools.skill import SkillTool
from halo_harness.tools.task_board import TaskCreateTool, TaskListTool, TaskUpdateTool
from halo_harness.tools.task_stop import TaskStopTool
from halo_harness.tools.todowrite import TodoWriteTool
from halo_harness.tools.tool_search import ToolSearchTool
from halo_harness.tools.webfetch import WebFetchTool
from halo_harness.tools.write import WriteTool

READ_ONLY_POOL_SIZE = 4
# H3 must-do: if an MCP `readOnlyHint` tool ever joins this pool, one hung
# call (finding 8's FIFO scenario, or any other unexpected block) must
# never hold up the whole turn -- every future is awaited with this
# per-call bound, abort-aware.
READ_ONLY_CALL_TIMEOUT_S = 30.0
# vibes/review.md finding 50: a Bash call in the batch carries its OWN
# timeout (the model's `timeout` argument, or the tool's default); the pool
# waits that long plus this grace instead of cutting it off at 30 s.
READ_ONLY_BASH_GRACE_S = 5.0


def pool_wait_s(name: str, tool_input, tool: Optional[Tool] = None) -> float:
    """Seconds the read-only pool waits on one call before giving up, never
    less than the 30 s floor. Bash: its own timeout (model-supplied
    `timeout` in ms, clamped like the tool clamps it, else the tool
    default) plus a short grace. Any other tool that states its own limit
    through `Tool.pool_wait_s` (an MCP tool's server `timeout` /
    MCP_TOOL_TIMEOUT, Grep's ripgrep limit) gets that limit plus the same
    grace, so the pool never gives up on a call that is still inside its
    own contract; the rest keep the 30 s floor."""
    if name != "Bash":
        own = None
        if tool is not None:
            try:
                own = tool.pool_wait_s(tool_input)
            except Exception:
                own = None
        if isinstance(own, (int, float)) and not isinstance(own, bool) and own > 0:
            return max(READ_ONLY_CALL_TIMEOUT_S, float(own) + READ_ONLY_BASH_GRACE_S)
        return READ_ONLY_CALL_TIMEOUT_S
    from halo_harness.tools.bash import DEFAULT_TIMEOUT_MS, MAX_TIMEOUT_MS
    ms = tool_input.get("timeout") if isinstance(tool_input, dict) else None
    if not isinstance(ms, int) or isinstance(ms, bool) or ms <= 0:
        ms = DEFAULT_TIMEOUT_MS
    ms = min(ms, MAX_TIMEOUT_MS)
    return max(READ_ONLY_CALL_TIMEOUT_S, ms / 1000.0 + READ_ONLY_BASH_GRACE_S)


def default_tools(platform: Optional[str] = None) -> list:
    """Every built-in tool for this platform (`platform`: another one's, 3.3.16.1 `halo local prompt`).
    PowerShell is win32-only (imported lazily so a POSIX/Kali process
    never even imports a module that assumes `powershell.exe` might exist)."""
    tools = [
        AgentTool(), AskUserQuestionTool(), BashTool(), BashOutputTool(), EditTool(), EnterPlanModeTool(),
        ExitPlanModeTool(), GlobTool(), GrepTool(),
        # Halo 2.0.7 round 0e: the one deterministic media-ingestion tool
        # (ffmpeg frames / ffprobe metadata) behind the media agent.
        MediaTool(),
        ScreenshotTool(),  # 3.3.6.0 R6: one capture of this machine's display (tools/screenshot_capture.py)
        NotebookEditTool(), ReadTool(), SkillTool(),
        # Halo 2.0.2 round 3 (brief C item 3): the shared task board.
        TaskCreateTool(), TaskListTool(), TaskStopTool(), TaskTool(), TaskUpdateTool(), TodoWriteTool(),
        ToolSearchTool(), WebFetchTool(),
        BrowserTool(),  # 3.6.0.6 W: Halo's own browser (browser_cdp.py), nothing to install or switch on
        WorkflowTool(), WriteTool(),
        KnowledgeAddTool(), KnowledgeSearchTool(),  # 3.1.8.0 R4: findings and decisions (knowledge/)
    ]
    tools.extend(orchestra_tools())  # 3.0.3.0: the Orchestra's claim tools, only inside a run ($HALO_ORCHESTRA_RUN)
    tools.extend(copilot_tools())  # 3.3.17.0 R2: copilot_ask, once copilot.tenant and copilot.client_id are set
    if (platform or sys.platform) == "win32":
        from halo_harness.tools.powershell import PowerShellTool
        tools.append(PowerShellTool())
    return tools


def known_tool_names() -> "list[str]":
    """The harness's tool names: every `default_tools()` name plus Agent, WebSearch and copilot_ask (3.3.17.0),
    sorted, each once (3.0.7.0 R1: Studio's `GET /api/tools` and the bio editor's allow/deny fields read it).
    Never raises: [] when the registry cannot load."""
    try:
        return sorted({t.name for t in default_tools()} | {"Agent", "WebSearch", "copilot_ask"})
    except Exception:
        return []


class ToolRegistry:
    def __init__(self, tools: Optional[list] = None):
        self._tools: dict = {t.name: t for t in (tools if tools is not None else default_tools())}

    def definitions(self) -> list:
        """Anthropic tool-def dicts, name-sorted."""
        return [self._tools[name].definition() for name in sorted(self._tools)]

    def definitions_for(self, names: list) -> list:
        """Anthropic tool-def dicts for EXACTLY `names`, in the GIVEN
        order (never re-sorted) -- H3 scope C: `agent.catalog.
        SessionCatalog`'s growing wire-catalog name list is append-only,
        never reordered, so the defs it logs must preserve that order too
        (unlike `.definitions()`, which is only ever right for the ONE
        initial freeze, before anything can have grown). A name with no
        matching tool is silently skipped rather than raising -- a stale
        name surviving an LRU eviction race is a shrink, not a crash."""
        return [self._tools[n].definition() for n in names if n in self._tools]

    def names(self) -> list:
        return sorted(self._tools)

    def get(self, name: str) -> Optional[Tool]:
        return self._tools.get(name)

    def summary(self, name: str, input: dict) -> str:
        tool = self.get(name)
        return tool.summary(input) if tool else f"{name}(...)"

    def is_read_only(self, name: str) -> bool:
        tool = self.get(name)
        return bool(tool.is_read_only) if tool else False

    def result_cap(self, name: str):
        tool = self.get(name)
        return tool.result_cap if tool else None

    def without(self, names) -> "ToolRegistry":
        """A NEW registry with `names` removed (session-start catalog
        freezing: bare-name deny rules / --disallowedTools)."""
        names = set(names)
        return ToolRegistry(tools=[t for n, t in self._tools.items() if n not in names])

    def add_tool(self, tool: Tool) -> None:
        """H3 scope C: the ONE deliberate in-place mutation this otherwise-
        immutable-style class allows -- `agent/catalog.py`'s lazy-load path
        (ToolSearch loading a deferred MCP tool) adds it to the SAME
        registry instance a session's whole `ToolContext.registry`/
        `Session.tool_registry` already points at, so every later
        `dispatch`/`is_read_only`/`result_cap` call sees it immediately
        with no extra plumbing. Never used at session-freeze time (that
        path stays `without`/`filtered`, which return new registries)."""
        self._tools[tool.name] = tool

    def remove_tool(self, name: str) -> None:
        """The inverse of `add_tool` -- LRU eviction of a previously
        lazy-loaded deferred tool. A no-op if `name` isn't present."""
        self._tools.pop(name, None)

    def filtered(self, names) -> "ToolRegistry":
        """A NEW registry containing ONLY `names` that exist (`--tools
        Bash,Edit,Read`); an empty `names` yields an EMPTY registry
        (`--tools ""`)."""
        names = set(names)
        return ToolRegistry(tools=[t for n, t in self._tools.items() if n in names])

    def dispatch(self, name: str, input: dict, ctx: ToolContext) -> ToolResult:
        tool = self.get(name)
        if tool is None:
            return ToolResult(f"Unknown tool: {name!r}. Available tools: {', '.join(self.names())}", is_error=True)
        # H10 Part A: `duration_ms` wraps every tool call -- solo AND batched (run_read_only_batch below calls THIS
        # same method per call, on its own worker thread) -- the one choke point every dispatch goes through, so
        # telemetry's `tool_result.ms` never needs its own per-tool instrumentation. 3.6.0.0: and Halo's own secret
        # files stay out of what a tool shows (tools/halo_secrets.py).
        t0 = time.monotonic()
        try:
            from halo_harness.tools.halo_secrets import guarded
            result = guarded(tool, name, input if isinstance(input, dict) else {}, ctx)
        except Exception as e:  # a tool must never crash the loop
            text = f"Tool {name!r} raised {type(e).__name__}: {e}"
            try:  # 3.6.0.48 (the pre-release reading): this line is searched for Halo's own secret values too
                from halo_harness.tools.halo_secrets import hidden_text
                text = hidden_text(text)
            except Exception:  # noqa: BLE001
                pass
            result = ToolResult(text, is_error=True)
        result.duration_ms = round((time.monotonic() - t0) * 1000, 1)
        return result


def run_read_only_batch(registry: ToolRegistry, calls: list, ctx: ToolContext) -> list:
    """`calls` is `[(name, input), ...]` or `[(name, input, tool_use_id), ...]`
    (finding 5 must-do: a pooled call gets its OWN `tool_use_id`, so an
    MCP result that needs to spill lands at `<session_dir>/tool-results/
    <tool_use_id>.txt` like any other, instead of every call in the batch
    silently sharing one `ctx` with `tool_use_id=None`) -- all of which
    the CALLER has already established are read-only and safe to run
    concurrently. Runs them on a bounded thread pool (`READ_ONLY_POOL_SIZE`)
    and returns `ToolResult`s in the SAME order as `calls`, independent of
    which one actually finished first.

    H3 must-do: abort-aware and bounded per call (`READ_ONLY_CALL_TIMEOUT_S`)
    -- collecting each future's result polls in short slices instead of a
    single blocking `.result()`, so a hung call (finding 8's unfixed-FIFO
    scenario, or anything else that blocks unexpectedly) gets a clear
    timeout/aborted `ToolResult` instead of freezing the whole turn, and
    the session's `abort` Event cuts the wait short too. finding 4 must-do:
    this now includes a SOLO call too (the old fast path dispatched it
    directly, bypassing this exact wait) -- "route single read-only calls
    through the same wait". The pool itself is shut down WITHOUT waiting
    (`wait=False`) so a still-stuck call's own worker thread (Python cannot
    forcibly kill a running thread) is simply abandoned rather than
    blocking this function's return."""
    if not calls:
        return []

    def _ctx_for(tool_use_id: Optional[str]) -> ToolContext:
        return dataclasses.replace(ctx, tool_use_id=tool_use_id) if tool_use_id is not None else ctx

    abort = getattr(ctx, "abort", None)
    pool = ThreadPoolExecutor(max_workers=min(READ_ONLY_POOL_SIZE, len(calls)))
    try:
        futures = []
        waits = []
        lookup = getattr(registry, "get", None)
        for entry in calls:
            name, tool_input, tool_use_id = entry if len(entry) == 3 else (*entry, None)
            futures.append(pool.submit(registry.dispatch, name, tool_input, _ctx_for(tool_use_id)))
            waits.append(pool_wait_s(name, tool_input, lookup(name) if lookup is not None else None))
        results = []
        for f, wait_s in zip(futures, waits):
            deadline = time.monotonic() + wait_s
            result = None
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    result = ToolResult(
                        f"Tool call timed out after {wait_s:.0f}s waiting in the "
                        f"read-only pool.", is_error=True,
                    )
                    break
                if abort is not None and abort.is_set():
                    result = ToolResult("Tool call aborted while waiting in the read-only pool.", is_error=True)
                    break
                try:
                    result = f.result(timeout=min(0.2, remaining))
                    break
                except _FutureTimeoutError:
                    continue
            results.append(result)
        return results
    finally:
        pool.shutdown(wait=False)
