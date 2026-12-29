"""halo_harness.recall -- Halo 2.0.7: semantic search over auto-memory and
past sessions (`/recall <query>` in the TUI, `halo recall <query>` on the
CLI), on the LOCAL embedding model (providers/embeddings.py).

The index lives at `<state_dir>/index/embeddings.jsonl` -- one JSON object
per line: {"id": <abs path>, "kind": "memory"|"session"|"coach_library" (3.1.6.0 R3:
a coach library entry's EXPERIENCE.md, orchestra/coach_library.py)|"finding"|"decision"|"note" (3.1.8.0 R4:
knowledge/sources.py), "title",
"mtime": float, "vec": [...]}. Incremental: an entry whose source file's
mtime matches is skipped (re-embedding costs a real local call); entries
whose source vanished are pruned. Sessions are indexed from their log
files (`<state_dir>/sessions/**/*.jsonl`) by title/first-prompt/last-
answer; memory topics by their rendered index text.

Everything here is best-effort and DISABLED until embeddings are
configured: `search()` returns [] and the index is never built.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Optional

from halo_harness.config.paths import bridge_home
from halo_harness.textlines import split_lines

_BUILD_LOCK = threading.Lock()  # one index build at a time per process (3.1.8.0 R4: two workers' briefs)

_MAX_SESSION_BYTES = 8 * 1024 * 1024
_SESSION_SNAPSHOT_CHARS = 1200
_WHOLE_KINDS = ("coach_library", "finding", "decision", "note")  # sources that cover their whole set: not live is gone


def _index_path(state_dir) -> Path:
    base = Path(state_dir) if state_dir is not None else bridge_home()
    d = base / "index"
    d.mkdir(parents=True, exist_ok=True)
    return d / "embeddings.jsonl"


def _load_index(path: Path) -> dict:
    entries: dict = {}
    if path.exists():
        for line in split_lines(path.read_text(encoding="utf-8", errors="replace")):
            try:
                obj = json.loads(line)
            except ValueError:
                continue
            if isinstance(obj, dict) and obj.get("id") and obj.get("vec"):
                entries[obj["id"]] = obj
    return entries


def _save_index(path: Path, entries: dict) -> None:
    """review finding 88: a temp file of its own per write (the fixed
    `embeddings.jsonl.tmp` was shared by two concurrent builds, which then
    wrote into and renamed the same file), then an atomic replace."""
    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=".embeddings.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in entries.values()))
        _replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def _replace(src: str, dst: Path) -> None:
    """os.replace, tried again for a moment when Windows denies it because another process still reads `dst`
    (a Studio server's recall beside a CLI build); the in-process case is the lock on build_index."""
    for attempt in range(8):
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            if attempt == 7:
                raise
            time.sleep(0.05 * (attempt + 1))


def _memory_sources(cwd) -> list:
    """(id, title, text, mtime) for every auto-memory topic file."""
    try:
        from halo_harness.config.memory import MemoryStore
        from halo_harness.config.settings import resolve_settings
        from halo_harness.config.claude_json import is_trusted, load_claude_json
        # 3.6.0.46 r3: the folder's settings with the folder's trust, as a session in it reads them
        store = MemoryStore(cwd, resolve_settings(cwd, trusted=is_trusted(cwd, load_claude_json())))
        out = []
        for entry in store.entries():
            p = Path(entry.path)
            if not p.exists():
                continue
            text = p.read_text(encoding="utf-8", errors="replace")
            out.append((str(p), entry.name or p.stem, text, p.stat().st_mtime))
        return out
    except Exception:
        return []


def _session_sources(state_dir, known: "Optional[dict]" = None) -> list:
    """(id, title, text, mtime) for every session log -- the title, the
    first real user prompt, and the last assistant answer, bounded.

    review finding 88: a log whose mtime matches its entry in `known` (the
    existing index) is NOT opened again -- it comes back with `text=None`
    and the title already indexed, because nothing will be re-embedded for
    it. Logs that are read are streamed line by line and the read stops as
    soon as the three parts are found."""
    base = Path(state_dir) if state_dir is not None else bridge_home()
    sessions_dir = base / "sessions"
    out = []
    if not sessions_dir.exists():
        return out
    for path in sorted(sessions_dir.rglob("*.jsonl")):
        try:
            st = path.stat()
            if st.st_size > _MAX_SESSION_BYTES:
                continue
            old = (known or {}).get(str(path))
            if old is not None and old.get("mtime") == st.st_mtime:
                out.append((str(path), old.get("title") or path.stem, None, st.st_mtime))
                continue
            title, first_prompt, last_answer = None, None, None
            with open(path, encoding="utf-8", errors="replace") as fh:
                for line in fh:
                    try:
                        node = json.loads(line)
                    except ValueError:
                        continue
                    if not isinstance(node, dict):
                        continue
                    ntype = node.get("type")
                    if ntype == "meta" and title is None and node.get("title"):
                        title = node["title"]
                    elif ntype == "user" and node.get("kind") is None and first_prompt is None:
                        for b in node.get("content") or []:
                            if isinstance(b, dict) and b.get("type") == "text" and b.get("text"):
                                first_prompt = b["text"]
                                break
                    elif ntype == "assistant":
                        for b in node.get("content") or []:
                            if isinstance(b, dict) and b.get("type") == "text" and b.get("text"):
                                last_answer = b["text"]
                    if first_prompt and title and last_answer:
                        break
            text = "\n".join(x for x in (title, first_prompt, last_answer) if x)
            if text.strip():
                out.append((str(path), title or path.stem, text[:_SESSION_SNAPSHOT_CHARS], st.st_mtime))
        except OSError:
            continue
    return out


def _library_sources(state_dir) -> list:
    """3.1.6.0 R3: (id, title, text, mtime) for every coach library entry's EXPERIENCE.md
    (`<state_dir>/coach/library/*/EXPERIENCE.md`; title = its first heading). An undone entry is left out (never
    cited), and an entry gone from the library is pruned from the index."""
    base = (Path(state_dir) if state_dir is not None else bridge_home()) / "coach" / "library"
    out = []
    for path in sorted(base.glob("*/EXPERIENCE.md")) if base.is_dir() else []:
        try:
            if (json.loads((path.parent / "entry.json").read_text(encoding="utf-8")) or {}).get("undone"):
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
            title = next((ln[2:].strip() for ln in text.splitlines() if ln.startswith("# ")), path.parent.name)
            out.append((str(path), title, text[:2 * _SESSION_SNAPSHOT_CHARS], path.stat().st_mtime))
        except (OSError, ValueError, AttributeError):
            continue
    return out


def build_index(state_dir=None, *, cwd=None, force: bool = False) -> dict:
    """Refresh the index incrementally. Returns a small report
    {"embedded": n, "total": n, "pruned": n, "enabled": bool}. One build at a
    time per process (3.1.8.0 R4): two Orchestra workers' briefs refresh the
    index together, and on Windows the second replace of the index file, onto
    the one the first still read, was denied -- that brief lost its block."""
    from halo_harness.providers.embeddings import embeddings_enabled
    if not embeddings_enabled():
        return {"enabled": False, "embedded": 0, "total": 0, "pruned": 0}
    with _BUILD_LOCK:
        return _build_index(state_dir, cwd=cwd, force=force)


def _build_index(state_dir, *, cwd, force: bool) -> dict:
    path = _index_path(state_dir)
    existing = _load_index(path)
    sources = _memory_sources(cwd or Path.cwd())
    sources += _session_sources(state_dir, None if force else existing)
    library = _library_sources(state_dir)
    sources += library
    from halo_harness.packs.memory import memory_sources  # 3.2.0.0 R2: each pack bio's namespace folder
    sources += memory_sources(state_dir=state_dir)
    kinds = {sid: "coach_library" for sid, *_ in library}
    from halo_harness.knowledge.sources import knowledge_sources, note_sources  # 3.1.8.0 R4: findings, decisions, notes
    extra = knowledge_sources(state_dir) + note_sources(known=None if force else existing)
    sources += [s[:4] for s in extra]
    kinds.update({s[0]: s[4] for s in extra})

    # review finding 88: an entry is pruned only when its source file is
    # gone. The memory sources above cover just THIS project, so "not in
    # the live set" used to delete every other project's vectors. The coach
    # library's sources cover the whole state dir: not in the live set is gone.
    live_ids = {sid for sid, *_ in sources}
    pruned = [sid for sid, e in existing.items() if sid not in live_ids
              and (not os.path.exists(sid) or e.get("kind") in _WHOLE_KINDS)]
    for sid in pruned:
        existing.pop(sid, None)

    to_embed = []
    for sid, title, text, mtime in sources:
        old = existing.get(sid)
        if old is not None and not force and old.get("mtime") == mtime:
            old["title"] = title
            continue
        to_embed.append((sid, title, text, mtime))

    embedded = 0
    BATCH = 16
    for i in range(0, len(to_embed), BATCH):
        chunk = to_embed[i:i + BATCH]
        from halo_harness.providers.embeddings import embed_texts
        vecs = embed_texts([f"{t}\n{x}" for _, t, x, _ in chunk])
        if vecs is None:
            break  # transport down -- keep whatever is already indexed
        for (sid, title, _text, mtime), vec in zip(chunk, vecs):
            if not vec:
                continue
            existing[sid] = {"id": sid, "kind": kinds.get(sid) or ("memory" if sid.endswith(".md") else "session"),
                             "title": title, "mtime": mtime, "vec": vec}
            embedded += 1

    _save_index(path, existing)
    return {"enabled": True, "embedded": embedded, "total": len(existing), "pruned": len(pruned)}


def search(query: str, *, state_dir=None, k: int = 8, refresh: bool = True, namespace: Optional[str] = None) -> list:
    """Ranked `[{id, kind, title, score}]` for `query` (newest-index
    first on ties). Empty list when embeddings are disabled/unavailable.
    3.2.0.0 R2: `namespace` (`<pack>/<name>`, packs/memory.py) reads only that
    pack bio's notes; None reads yours and leaves every pack's folder out. 3.2.0.0 R5: a
    namespace also reads another pack's entries whose `_meta.json` shares them with its pack."""
    if not query.strip():
        return []
    from halo_harness.providers.embeddings import cosine, embed_texts, embeddings_enabled
    if not embeddings_enabled():
        return []
    if refresh:
        build_index(state_dir)
    from halo_harness.packs.memory_meta import visible  # 3.2.0.0 R5: and what another pack shares with it
    entries = {i: e for i, e in _load_index(_index_path(state_dir)).items() if visible(i, namespace, state_dir=state_dir)}
    if not entries:
        return []
    qvec = embed_texts([query])
    if not qvec or not qvec[0]:
        return []
    qvec = qvec[0]
    scored = [(cosine(qvec, e.get("vec")), e) for e in entries.values()]
    scored.sort(key=lambda pair: (-pair[0], pair[1].get("id", "")))
    return [{"id": e["id"], "kind": e.get("kind"), "title": e.get("title", ""), "score": round(s, 4)}
            for s, e in scored[:k] if s > 0.0]


def rank_memory_topics(query: str, *, state_dir=None) -> Optional[list]:
    """`/recall`'s memory half as a standalone ranking: the session's
    topic-file ids ordered by similarity to `query` (None when embeddings
    are off). Used by callers that want "which memory topics matter for
    THIS question" without rendering search output."""
    hits = search(query, state_dir=state_dir, k=50)
    if not hits:
        return None
    return [h["id"] for h in hits if h.get("kind") == "memory"]


def cmd_recall(argv: list) -> int:
    """`halo recall <query> [--k N] [--no-refresh] [--build-only] [--fleet] [--json]` (halo_harness/recall_cli.py)."""
    from halo_harness.recall_cli import cmd_recall as run
    return run(argv)
