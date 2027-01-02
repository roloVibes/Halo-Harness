"""tests.test_engines_adapter -- Halo 3.3.13.0 R1 deliverable 1: one adapter for every engine of the descriptor table
(halo_harness/engines/adapter.py, launch.py) through the fake engine (tests/helpers/fake_engine.py, engine_home.EngineHome)
on free loopback ports:

1. detect: a server on a probed port is named by its rows' owned_by or by its /health keys (asked only when a row has
   the engine's shape); a llama-server stays llama-server;
2. the managed start per descriptor: FreeToken's `serve --model <dir> --served-model-name N --host 127.0.0.1 --port P
   --moe-collect-stats`, the registry row and the entry `engine: freetoken`; `halo local servers | stop` treat it like
   the others and the stop takes the entry out; TensorFold's `serve <repo> --name ... --context N --parallel N` behind a
   0600 key file with `--lan` (the key never on the command line), a repo not in the Hugging Face cache starts nothing;
3. Strata's supervised start: its plan says a download -> nothing starts, the GB said; nothing to fetch -> `launch` runs
   and returns, the settle reads its server log and serving state, the stop is `launch --stop --preset <its launch>`;
4. an engine with no `start` is detect-only; no program -> the owner's install line, exit 2; an entry Halo wrote before
   3.3.13.0 (`freetoken: true`) and the old `huggingface.freetoken_bin` word still work;
5. 3.6.0.51: TensorFold's `--kv-dir` (its --parallel rule, a folder of the server's own inside the one named, removed
   at the stop; the engine's own refusal in the tail), the refusal for an engine with no kv group, and
   `huggingface.engine_args` (appended after Halo's words, shown, validated);
6. 3.6.0.51: HorizonKV through the stand-in hkv: its version from `hkv info`, `--nvme-dir` always (Halo's own folder
   when none is named), loopback only with --lan (no key option), never named HorizonKV from outside, and a cached
   repo it cannot name a download for.
Run: python -m tests.test_engines_adapter
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.engine_home import EngineHome  # noqa: E402
from tests.helpers.runner import Ctx, new_registry, print_results, run_all  # noqa: E402

test, TESTS = new_registry()


def _local(*argv) -> "tuple[int, str]":
    from halo_harness.local_cli import cmd_local
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        code = cmd_local(list(argv))
    return code, out.getvalue()


def _status(url: str) -> int:
    try:
        with urllib.request.urlopen(url, timeout=10) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code


def _entry(h, name: str) -> dict:
    return next((e for e in h.config()["huggingface"].get("local_servers") or [] if e.get("name") == name), {})


def _row(h, rid: str) -> dict:
    rows = json.loads((h.state / "run" / "local-servers.json").read_text(encoding="utf-8"))
    return next((r for r in rows if r.get("id") == rid), {})


@test
def test_detect_by_owned_by_or_health(ctx: Ctx):
    from halo_harness.engines.adapter import identify
    with EngineHome() as h:
        ck = h.checkpoint()
        code, _out = _local("serve", "--runtime", "freetoken", "--model", str(ck))
        url = _row(h, "freetoken").get("base_url")
        from halo_harness.providers.huggingface_local_probe import probe_models_endpoint
        got = probe_models_endpoint(url, name="auto")
        ctx.check(f"owned_by FreeToken names it, got {got}", code == 0 and got and got.runtime_label == "freetoken")
        rows = [{"id": "qwen", "object": "model", "meta": {"n_ctx": 32768}, "architecture": "qwen"}]
        ctx.check("a Strata-shaped row with no Strata behind it: nobody", identify(url, rows) == (None, {}))
        ctx.check("llama-server rows stay llama-server's", identify(url, [{"id": "m", "owned_by": "llamacpp"}])[0] is None)


@test
def test_freetokens_managed_start_and_stop(ctx: Ctx):
    with EngineHome() as h:
        ck = h.checkpoint()
        code, out = _local("serve", "--runtime", "freetoken", "--model", str(ck))
        ctx.check(f"serving, got {code} {out!r}", code == 0 and "serving Qwen3.6-35B-A3B-NVFP4 (FreeToken) on "
                  "http://127.0.0.1:" in out and "use it as hf:local/Qwen3.6-35B-A3B-NVFP4@freetoken" in out)
        start = next(a for a in h.argv() if a[1:2] == ["serve"])
        ctx.check(f"the descriptor's command line, got {start}", start[2:6] == ["--model", str(ck.resolve()),
                  "--served-model-name", "Qwen3.6-35B-A3B-NVFP4"] and start[6:8] == ["--host", "127.0.0.1"]
                  and start[-1] == "--moe-collect-stats")
        row, e = _row(h, "freetoken"), _entry(h, "freetoken")
        ctx.check(f"the registry row and the entry, got {row} {e}", row.get("kind") == "freetoken" and row.get("ready")
                  and e.get("engine") == "freetoken" and e.get("runtime") == "freetoken" and e.get("url") == row["base_url"]
                  and e.get("lan") is False)
        code, out = _local("serve", "--runtime", "freetoken", "--model", str(ck))
        ctx.check(f"a second serve says it runs, got {out!r}", code == 0 and "already serving it" in out)
        code, out = _local("servers")
        ctx.check(f"halo local servers lists it, got {out!r}", "hf:local/Qwen3.6-35B-A3B-NVFP4@freetoken  FreeToken" in out)
        code, out = _local("stop", "freetoken")
        ctx.check(f"stopped and the entry gone, got {out!r}", code == 0 and "stopped freetoken" in out
                  and not _entry(h, "freetoken"))
        code, out = _local("serve", "--runtime", "freetoken", "--model", str(h.root / "nothing-here"))
        ctx.check(f"no checkpoint folder: nothing starts, got {code} {out!r}", code == 1 and "no checkpoint folder" in out)


@test
def test_tensorfold_behind_a_key_file(ctx: Ctx):
    with EngineHome() as h:
        repo = "TensorFold/Qwen3.8-27B-MLX-4bit"
        code, out = _local("serve", "--runtime", "tensorfold", "--model", repo)
        ctx.check(f"not in the cache: nothing starts, the pull said, got {code} {out!r}", code == 2
                  and "tensorfold pull TensorFold/Qwen3.8-27B-MLX-4bit" in out)
        h.cached(repo)
        code, out = _local("serve", "--runtime", "tensorfold", "--model", repo, "--window", "16384", "--parallel", "2",
                           "--lan")
        start = next(a for a in h.argv() if a[1:2] == ["serve"])
        kf = h.state / "local" / "servers" / "tensorfold.key"
        ctx.check(f"served with the window, the streams and the key file, got {code} {start}", code == 0
                  and start[2] == repo and start[start.index("--context") + 1] == "16384"
                  and start[start.index("--parallel") + 1] == "2" and start[start.index("--host") + 1] == "0.0.0.0"
                  and start[start.index("--api-key-file") + 1] == str(kf))
        key = kf.read_text(encoding="utf-8").split(":", 1)[1].strip()
        ctx.check("the key is in the file and the env file, never on the command line", key and key not in " ".join(start)
                  and os.environ.get("HALO_SECRET_TENSORFOLD_API_KEY") == key)
        if os.name != "nt":
            ctx.check("the key file is owner-only", (kf.stat().st_mode & 0o777) == 0o600)
        e = _entry(h, "tensorfold")
        ctx.check(f"the entry: lan, its key's name, got {e}", e.get("lan") is True
                  and e.get("api_key_env") == "HALO_SECRET_TENSORFOLD_API_KEY")
        ctx.check("a call without the key is refused", _status(e["url"] + "/models") == 401)
        _local("stop", "tensorfold")
        ctx.check("the stop takes the entry and the key file", not _entry(h, "tensorfold") and not kf.exists())


@test
def test_stratas_supervised_start(ctx: Ctx):
    with EngineHome() as h:
        os.environ["FAKE_ENGINE_DOWNLOAD_GB"] = "76"
        code, out = _local("serve", "--runtime", "strata", "--model", "qwen/IQ3_XXS")
        ran = [a[1:3] for a in h.argv()]
        ctx.check(f"its plan downloads: nothing starts, the GB said, got {code} {out!r}", code == 2
                  and "downloads about 76.0 GB" in out and "strata launch --family qwen --model IQ3_XXS" in out
                  and all("--plan" in a or a[0] == "--version" for a in [x[1:] for x in h.argv()]) and ran)
        os.environ["FAKE_ENGINE_DOWNLOAD_GB"] = "0"
        code, out = _local("serve", "--runtime", "strata", "--model", "qwen/IQ3_XXS")
        start = next(a for a in h.argv() if a[1:2] == ["launch"] and "--no-tui" in a)
        ctx.check(f"started, its supervisor runs it, got {code} {out!r}", code == 0 and "its own supervisor runs it" in out
                  and start[start.index("--access") + 1] == "local" and "HALO_SECRET_STRATA_API_KEY" in start)
        row = _row(h, "strata")
        ctx.check(f"settled: the server's own log, no pid, got {row}", row.get("settled") and row.get("pid") is None
                  and str(row.get("log", "")).endswith(f"launch-{row.get('port')}.server.log"))
        from halo_harness.providers.huggingface_local_probe import probe_models_endpoint
        got = probe_models_endpoint(row["base_url"], name="auto", api_key=os.environ.get("HALO_SECRET_STRATA_API_KEY"))
        ctx.check(f"its /health names it Strata, its window from the rows' meta, got {got}", got is not None
                  and got.runtime_label == "strata" and set(got.context_by_model.values()) == {32768})
        code, out = _local("stop", "strata")
        stop = next((a for a in h.argv() if "--stop" in a), [])
        ctx.check(f"the stop is Strata's own, got {out!r} {stop}", code == 0 and stop[-2:] == ["--preset",
                  f"launch-{row.get('port')}"] and not _entry(h, "strata"))


@test
def test_detect_only_missing_program_and_old_words(ctx: Ctx):
    from halo_harness.engines import adapter
    from halo_harness.engines.descriptors import TABLE
    with EngineHome() as h:
        saved = TABLE["tensorfold"]["start"]
        TABLE["tensorfold"]["start"] = None
        try:
            code, out = _local("serve", "--runtime", "tensorfold", "--model", "a/b")
        finally:
            TABLE["tensorfold"]["start"] = saved
        ctx.check(f"no start: detect-only, got {code} {out!r}", code == 1 and "detect-only" in out)
        h.set_hf(engine_bins={})
        adapter.SEAMS["which"] = lambda name: None
        code, out = _local("serve", "--runtime", "freetoken", "--model", str(h.checkpoint()))
        ctx.check(f"no program: the owner's install line, got {code} {out!r}", code == 2
                  and 'uv pip install "freetoken[accel]"' in out)
        h.set_hf(freetoken_bin=["ft-old"])
        ctx.check("the old word is still read", adapter.binary("freetoken") == (["ft-old"], "huggingface.freetoken_bin"))
        old = {"name": "freetoken", "url": "http://127.0.0.1:9/v1", "runtime": "freetoken", "freetoken": True}
        h.set_hf(local_servers=[old])
        ctx.check("an entry Halo wrote before is ours, and forget takes it", adapter.ours(old, "freetoken")
                  and adapter.forget("freetoken") and not _entry(h, "freetoken"))


REPO = "TensorFold/Qwen3.8-27B-MLX-4bit"


def _kv_of(h, rid: str) -> Path:
    return Path(((_row(h, rid).get("flags") or {}).get("kv_dir")) or "")


@test
def test_tensorfold_kv_dir(ctx: Ctx):
    with EngineHome() as h:
        h.cached(REPO)
        mine = h.root / "kv-mine"
        mine.mkdir()
        (mine / "keep.txt").write_text("the owner's", encoding="utf-8")
        code, out = _local("serve", "--runtime", "tensorfold", "--model", REPO, "--kv-dir", str(mine))
        ctx.check(f"--kv-dir without --parallel 2: refused, nothing started, got {code} {out!r}", code == 2
                  and "--parallel 2 or more" in out and not [a for a in h.argv() if a[1:2] == ["serve"]])
        code, out = _local("serve", "--runtime", "tensorfold", "--model", REPO, "--kv-dir", str(h.root / "nope"),
                           "--parallel", "2")
        ctx.check(f"a folder that does not exist: refused, got {code} {out!r}", code == 2 and "no folder at" in out)
        for argv in (("--runtime", "freetoken", "--model", str(h.checkpoint())), ("--runtime", "llama-server")):
            code, out = _local("serve", *argv, "--kv-dir", str(mine)) if "--model" in argv else _local(
                "serve", str(h.root / "m.gguf"), *argv, "--kv-dir", str(mine))
            ctx.check(f"{argv[1]} takes no folder: one sentence, exit 2, got {code} {out!r}", code == 2
                      and "--kv-dir" in out and len(out.strip().splitlines()) == 1)
        ctx.check("nothing was started by the refusals", not [a for a in h.argv() if a[1:2] == ["serve"]])
        code, out = _local("serve", "--runtime", "tensorfold", "--model", REPO, "--kv-dir", str(mine), "--parallel", "2")
        start = next(a for a in h.argv() if a[1:2] == ["serve"])
        kvd = _kv_of(h, "tensorfold")
        ctx.check(f"--horizon-kv names a folder of its own inside the one named, got {code} {start}", code == 0
                  and start[start.index("--horizon-kv") + 1] == str(kvd) and kvd.parent == mine
                  and kvd.name.startswith("halo-kv-tensorfold-") and kvd.is_dir())
        if os.name != "nt":
            ctx.check("the folder is owner-only", (kvd.stat().st_mode & 0o777) == 0o700)
        code, out = _local("stop", "tensorfold")
        ctx.check(f"the stop removes that folder only, got {out!r}", code == 0 and not kvd.exists()
                  and (mine / "keep.txt").is_file() and sorted(p.name for p in mine.iterdir()) == ["keep.txt"])
        code, out = _local("serve", "--runtime", "tensorfold", "--model", REPO, "--parallel", "2")
        start = [a for a in h.argv() if a[1:2] == ["serve"]][-1]
        ctx.check("without --kv-dir: no --horizon-kv, no folder in the row", code == 0 and "--horizon-kv" not in start
                  and "kv_dir" not in (_row(h, "tensorfold").get("flags") or {}))
        _local("stop", "tensorfold")


@test
def test_the_engines_own_refusal_shows_and_its_folder_goes(ctx: Ctx):
    with EngineHome() as h:
        h.cached(REPO)
        mine = h.root / "kv-mine"
        mine.mkdir()
        said = "--horizon-kv requires Qwen4-35B-A3B (qwen4_exp) on Metal"
        os.environ["FAKE_ENGINE_REFUSE"] = said
        code, out = _local("serve", "--runtime", "tensorfold", "--model", REPO, "--kv-dir", str(mine), "--parallel", "2")
        ctx.check(f"exited before it served, with the engine's own sentence, got {code} {out!r}", code == 1
                  and "exited (1) before it served" in out and said in out)
        ctx.check("its folder went with it", list(mine.iterdir()) == [])


@test
def test_engine_args(ctx: Ctx):
    with EngineHome() as h:
        h.cached(REPO)
        h.set_hf(engine_args={"tensorfold": ["--horizon-window", "12288"], "strata": ["--x"]})
        code, out = _local("serve", "--runtime", "tensorfold", "--model", REPO)
        start = next(a for a in h.argv() if a[1:2] == ["serve"])
        log = Path(_row(h, "tensorfold")["log"]).read_text(encoding="utf-8").splitlines()
        first = [x for x in log if x.startswith("--- halo starts:")][-1]
        ctx.check(f"appended after Halo's own words, got {start}", code == 0 and start[-2:] == ["--horizon-window", "12288"]
                  and start.index("--api-key-file") < start.index("--horizon-window") and "--x" not in start)
        ctx.check("the whole line shows: the command printed and the log's first line",
                  "--horizon-window 12288" in out and first.endswith("--horizon-window 12288"))
        _local("stop", "tensorfold")
        for bad in ({"tensorfold": "--horizon-window 12288"}, {"tensorfold": ["--x", 1]}, ["--x"]):
            h.set_hf(engine_args=bad)
            n = len(h.argv())
            code, out = _local("serve", "--runtime", "tensorfold", "--model", REPO)
            ctx.check(f"not a list of strings ({bad!r}): nothing starts, got {code} {out!r}", code == 2
                      and "huggingface.engine_args" in out and "fix it in config.json" in out and len(h.argv()) == n)


@test
def test_horizonkv_through_the_stand_in(ctx: Ctx):
    from halo_harness.engines import adapter
    from halo_harness.engines.adapter import identify
    with EngineHome() as h:
        prefix, _src = adapter.binary("horizonkv")
        ctx.check("its version from `hkv info`'s first line", adapter.version("horizonkv", prefix) == "0.9.0"
                  and h.argv()[-1][1:] == ["info"])
        code, out = _local("serve", "--runtime", "horizonkv", "--model", "mlx-community/Qwen3-8B-4bit")
        ctx.check(f"a repo not in the cache: it must be here already, no download named, got {code} {out!r}", code == 2
                  and "already on this machine" in out and "pull" not in out and "download it" not in out)
        ck = h.checkpoint("Qwen3-8B-4bit")
        left = h.root / "kv-mine" / "halo-kv-horizonkv-left"  # a crash left a row and its folder
        left.mkdir(parents=True)
        from halo_harness.providers import local_runtime as R
        R.save_registry(h.state, [{"id": "horizonkv", "kind": "horizonkv", "model": "old", "pid": 2 ** 22 + 7,
                                   "proc_start": "1", "port": 9, "flags": {"kv_dir": str(left)}}])
        code, out = _local("serve", "--runtime", "horizonkv", "--model", str(ck), "--lan")
        ctx.check("the folder of the row a crash left went with that row", not left.exists())
        start = next(a for a in h.argv() if a[1:2] == ["serve"])
        row, kvd = _row(h, "horizonkv"), _kv_of(h, "horizonkv")
        ctx.check(f"served from hkv info's version, got {code} {out!r}", code == 0 and out.startswith("HorizonKV 0.9.0")
                  and f"serving {ck.resolve()} (HorizonKV)" in out)
        ctx.check(f"hkv serve <dir> --host 127.0.0.1 --port P --nvme-dir <its own folder>, got {start}",
                  start[1:3] == ["serve", str(ck.resolve())] and start[start.index("--host") + 1] == "127.0.0.1"
                  and start[start.index("--nvme-dir") + 1] == str(kvd) and "--api-key-file" not in start)
        ctx.check(f"no folder named: Halo's own, beside the log, got {kvd}", kvd.parent == h.state / "local" / "servers"
                  / "kv" and kvd.name.startswith("halo-kv-horizonkv-") and (kvd / "hkv_0a1b2c3d" / "l4.blk").is_file())
        if os.name != "nt":
            ctx.check("the folder is owner-only", (kvd.stat().st_mode & 0o777) == 0o700)
        e = _entry(h, "horizonkv")
        ctx.check(f"--lan is not kept: no key option, got {out!r} {row.get('lan_off')}", "has no key option: it serves on "
                  "127.0.0.1 only" in out and not (row.get("flags") or {}).get("lan") and "no key option" in
                  str(row.get("lan_off")) and e.get("lan") is False)
        got = json.loads(urllib.request.urlopen(row["base_url"] + "/models", timeout=10).read())
        ctx.check(f"its rows carry no owned_by, and nobody is named from outside, got {got}", got["data"]
                  and not any("owned_by" in r for r in got["data"]) and identify(row["base_url"], got["data"]) == (None, {}))
        from halo_harness.providers.huggingface_local_probe import probe_models_endpoint
        seen = probe_models_endpoint(row["base_url"], name="auto")
        ctx.check(f"the auto-detect never calls it HorizonKV, got {seen and seen.runtime_label}",
                  seen is None or seen.runtime_label != "horizonkv")
        code, out = _local("stop", "horizonkv")
        ctx.check(f"stopped with its child, the folder gone, got {out!r}", code == 0 and "stopped horizonkv" in out
                  and "with the processes it started" in out and not kvd.exists() and not _entry(h, "horizonkv"))


def _asked(h) -> list:
    try:
        return [json.loads(x) for x in (h.fake_state / "hkv-asked").read_text(encoding="utf-8").splitlines()]
    except OSError:
        return []


@test
def test_horizonkv_is_named_as_its_server_lists_it(ctx: Ctx):
    import re
    from halo_harness.headless import _resolve_creds
    from halo_harness.model import parse_model_ref
    from halo_harness.providers.huggingface_local_resolve import _registry_server_for_model
    from halo_harness.providers.huggingface_send import send_hf_turn
    from halo_harness.ollama_steward import servers_hf
    kept_for = servers_hf.CACHE_S
    with EngineHome() as h:
        repo = "mlx-community/Qwen3-8B-4bit"
        h.cached(repo)
        # the list of servers a process keeps never ages here: a request to a server that started a moment after the
        # list was read is named as that server lists it all the same (under Linux the second start falls inside the
        # list's one second, and its short name went out as it was typed)
        servers_hf.CACHE_S = 3600.0
        for model, want in ((repo, repo), (str(h.checkpoint("Qwen3-8B-4bit")), None)):
            code, out = _local("serve", "--runtime", "horizonkv", "--model", model)
            want = want or str(Path(model).resolve())
            row = _row(h, "horizonkv")
            ids = [r["id"] for r in json.loads(urllib.request.urlopen(row["base_url"] + "/models", timeout=10).read())
                   ["data"]]
            printed = (re.search(r"use it as (hf:local/.+@horizonkv)$", out, re.M) or [None, ""])[1]
            ctx.check(f"the ref printed is the id the server lists for its --model, got {out!r} {ids}", code == 0
                      and printed == f"hf:local/{want}@horizonkv" and want in ids and ids[0] != want
                      and row.get("model") == want)
            ref = parse_model_ref(printed)
            got = _registry_server_for_model(ref.model, state_dir=h.state)
            ctx.check(f"the registry lookup finds that server by it, got {ref.model!r} {got}", ref.model == want
                      and got is not None and got.base_url == row["base_url"])
            creds = _resolve_creds(ref)
            for asked in (ref.model, "Qwen3-8B-4bit"):  # the printed ref, and a short name the server does not list
                turn = send_hf_turn(base_url=creds.base_url, api_key=creds.api_key, model_id=asked, system_text="",
                                    messages=[{"role": "user", "content": "hi"}], state_dir=h.state)
                ctx.check(f"a chat through Halo's provider path asks for {want!r} (sent as {asked!r}), got "
                          f"{turn.error!r} {turn.text!r} {_asked(h)[-1:]}", turn.error is None and "ready" in turn.text
                          and _asked(h)[-1:] == [want])
            _local("stop", "horizonkv")
        servers_hf.CACHE_S = kept_for
        ctx.check(f"every request named an id the server lists, got {_asked(h)}", len(_asked(h)) == 4)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
