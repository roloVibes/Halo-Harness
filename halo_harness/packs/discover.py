"""halo_harness.packs.discover -- the packs on disk (Halo 3.2.0.0 R1).

Two folders, nearest first: `<repo>/.halo/packs/<id>/` (project: the
untrusted layer -- its lineups drop `permissions.mode` and allow rules the
way `teams_yaml._drop_untrusted_raise` does) and `~/.halo/packs/<id>/`
(user). A folder whose name starts with `.` is Halo's own (`.data`,
`.backup`, `.staging-*`), never a pack, and so is `<id>.previous` (3.2.0.0
R7: the version an update replaced, for `halo pack rollback`); `state.json`
and `journal.jsonl` beside the packs are files. A pack id found in both folders: the project
one is used and the user one is listed in its `shadowed`. 3.3.12.0 R4: a `<id>.link` file in either folder names a
pack folder elsewhere that is read in place as that scope's pack (`halo pack install <folder> --link`, packs/link.py).

    discover(cwd=..., state_dir=...)   # [Pack, ...] by id, project first
    find(pack_id, cwd=..., state_dir=...)
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from halo_harness.packs import manifest as MF


@dataclass
class Pack:
    id: str
    root: Path
    scope: str  # "project" | "user" | "source" (a folder being inspected or installed)
    manifest: dict = field(default_factory=dict)
    problems: list = field(default_factory=list)
    shadowed: list = field(default_factory=list)
    link: str = ""  # 3.3.12.0 R4: the `<id>.link` file a linked pack is read through (packs/link.py), else ''

    @property
    def version(self) -> str:
        return str(self.manifest.get("version") or "")

    @property
    def name(self) -> str:
        return str(self.manifest.get("name") or self.id)

    @property
    def description(self) -> str:
        return str(self.manifest.get("description") or "")


def user_packs_dir(state_dir=None) -> Path:
    from halo_harness.config.paths import bridge_home
    return Path(state_dir if state_dir is not None else bridge_home()) / "packs"


def project_packs_dir(cwd=None) -> Path:
    return Path(cwd if cwd is not None else Path.cwd()) / ".halo" / "packs"


def search_dirs(*, cwd=None, state_dir=None) -> "list[tuple[Path, str]]":
    return [(project_packs_dir(cwd), "project"), (user_packs_dir(state_dir), "user")]


def read_pack(root, scope: str, *, folder_is_id: bool = True) -> Pack:
    """One folder as a Pack: its manifest and every problem validate_manifest finds."""
    root = Path(root)
    data, problems = MF.load_manifest(root)
    if data is None:
        return Pack(id=root.name, root=root, scope=scope, manifest={}, problems=problems)
    problems = MF.validate_manifest(data, root=root, folder_is_id=folder_is_id)
    pack_id = data.get("id") if isinstance(data.get("id"), str) and data.get("id") else root.name
    return Pack(id=pack_id, root=root, scope=scope, manifest=data, problems=problems)


def _folders(d: Path) -> "list[Path]":
    try:
        with os.scandir(d) as it:
            return sorted(Path(e.path) for e in it if e.is_dir() and not e.name.startswith(".")
                          and not e.name.endswith(".previous"))  # 3.2.0.0 R7: an update's kept version
    except OSError:
        return []


#: 3.2.1.0 R1: the folders whose files a pack's validation reads (bios, lineups, workflows), stat'ed by `signature`
WATCHED = ("agents", "teams", "workflows", "policy")  # 3.3.10.0 R1: policy/, where a policy hook's command lives


def _links(d: Path) -> list:
    from halo_harness.packs.link import links
    return links(d)


def _watched(folder: Path) -> list:
    """(name, mtime, size) of every *.yaml / *.md / *.py in a pack's agents/, teams/, workflows/ and policy/: one
    scandir each, a missing folder is nothing."""
    out = []
    for sub in WATCHED:
        try:
            with os.scandir(folder / sub) as it:
                for e in it:
                    if e.name.endswith((".yaml", ".md", ".py")) and e.is_file():
                        st = e.stat()
                        out.append((f"{sub}/{e.name}", st.st_mtime_ns, st.st_size))
        except OSError:
            continue
    return sorted(out)


def signature(*, cwd=None, state_dir=None) -> tuple:
    """What discovery depends on: each packs folder, each pack.yaml and (3.2.1.0 R1) each bio, lineup and
    workflow file of a pack (mtime and size), so an edit inside an installed pack's agents/ shows at once."""
    out = []
    for d, _scope in search_dirs(cwd=cwd, state_dir=state_dir):
        try:
            st = d.stat()
        except OSError:
            out.append((str(d), None))
            continue
        out.append((str(d), st.st_mtime_ns))
        for folder in _folders(d) + [f for _l, f in _links(d)]:  # 3.3.12.0 R4: a linked folder, read in place
            try:
                mst = (folder / MF.MANIFEST).stat()
                out.append((str(folder), mst.st_mtime_ns, mst.st_size, tuple(_watched(folder))))
            except OSError:
                out.append((str(folder), None, None))
    return tuple(out)


def discover(*, cwd=None, state_dir=None) -> "list[Pack]":
    """Every pack folder, one Pack per id (the project's wins), sorted by id. 3.6.0.46 (trust:F5): never over a
    home pack your state enables (its record names the home's folder): that one stays used, the repo's is shadowed."""
    from halo_harness.packs import state as S
    by_id: "dict[str, Pack]" = {}
    data = None
    for d, scope in search_dirs(cwd=cwd, state_dir=state_dir):
        for folder, link in [(f, None) for f in _folders(d)] + [(f, lk) for lk, f in _links(d)]:
            if link is None and not MF.manifest_path(folder).is_file():
                continue  # 3.6.0.0: no pack.yaml is no pack (an install still copying, a leftover): leftovers() names it
            pack = read_pack(folder, scope, folder_is_id=link is None)
            pack.link = str(link or "")
            if pack.id in by_id and scope == "user" and by_id[pack.id].scope == "project":
                data = S.load(state_dir) if data is None else data
                if S.enabled_for(pack, data):  # the user's enabled pack: the repo's copy does not switch it off
                    pack.shadowed = by_id[pack.id].shadowed + [str(by_id[pack.id].root)]
                    by_id[pack.id] = pack
                    continue
            if pack.id in by_id:
                by_id[pack.id].shadowed.append(str(folder))
            else:
                by_id[pack.id] = pack
    return [by_id[k] for k in sorted(by_id)]


def leftovers(*, cwd=None, state_dir=None) -> "list[Path]":
    """3.6.0.0: the folders under a packs folder with no pack.yaml -- not packs; `halo pack doctor` names each once."""
    return [f for d, _s in search_dirs(cwd=cwd, state_dir=state_dir) for f in _folders(d)
            if not MF.manifest_path(f).is_file()]


def find(pack_id: str, *, cwd=None, state_dir=None) -> Optional[Pack]:
    for pack in discover(cwd=cwd, state_dir=state_dir):
        if pack.id == pack_id:
            return pack
    return None


def same_path(a, b) -> bool:
    try:
        return os.path.normcase(str(Path(a).resolve())) == os.path.normcase(str(Path(b).resolve()))
    except (OSError, ValueError):
        return str(a) == str(b)
