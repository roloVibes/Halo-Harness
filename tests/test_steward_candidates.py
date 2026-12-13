"""tests.test_steward_candidates -- Halo 3.3.7.0 R5: the steward candidates (ollama_steward/candidates.py) and
choose_model picking from them (ollama_steward/agent.py), over tests/helpers/sched_rig.SchedHome (the fixture card,
pc's four models on a 32 GB card, the main model qwen3-coder:30b at 32 k); no request beyond 127.0.0.1, no model:

1. ranked: tool calls verified first, then fits beside the main model, then the smaller; each with why ("fits beside
   qwen3-coder:30b, 6.4 GB, tool calls verified"); a model that crowds main out says so;
2. choose_model picks the first installed one that can call tools and fits beside main, and says why;
3. with nothing installed, the known-good small models that would fit, each a download with its size and minutes (never
   downloaded here);
4. `halo ollama steward candidates` prints the line, one row each, and what the steward runs on;
5. 3.6.0.38 (P6): each row's group (dedicated / co-residing) from config and addresses alone, said at the end of its
   why, the order and the why's start as before; a host that gives no models is named; where hand-outs could load.
Run: python -m tests.test_steward_candidates
"""
from __future__ import annotations

import contextlib
import io
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, new_registry, print_results, run_all  # noqa: E402
from tests.helpers.sched_rig import BIG, CODER, SMALL, TINY, TINY_ROW, SchedHome  # noqa: E402
from tests.helpers.steward_seed import card  # noqa: E402

test, TESTS = new_registry()


def _verified(h, model: str) -> None:
    from halo_harness.providers.ollama_capability import save_profile
    save_profile(h.state, {"model": model, "host": "pc", "digest": f"sha256:{model[:4]}", "ollama_version": "0.40.6",
                           "probe_set": "battery-3", "probed_at": time.time() - 60, "tools": "yes", "vision": "no",
                           "sits": "a small helper", "agentic_ready": False, "evidence": {}, "speed": {"tok_s": 95.0}})


@test
def test_ranked_with_why(ctx: Ctx):
    from halo_harness.ollama_steward.candidates import candidates, line
    with SchedHome(card=card(total_mib=32768, kv="q8_0")) as h:
        h.config(**{"model": f"ol:{CODER}@pc"})
        _verified(h, SMALL)
        got = candidates(h.state)
        names = [c["model"] for c in got]
        ctx.check(f"the verified 9B first, got {names}", names[0] == f"ol:{SMALL}@pc")
        top = got[0]
        ctx.check(f"its why, got {top['why']!r}", top["why"].startswith(f"fits beside {CODER}, ")
                  and "tool calls verified" in top["why"] and "95 tok/s" in top["why"] and top["fits_beside_main"] is True)
        big = next(c for c in got if c["model"] == f"ol:{BIG}@pc")
        ctx.check(f"the 27B crowds main out, said, got {big['why']!r}", big["fits_beside_main"] is False
                  and big["why"].startswith(f"does not fit beside {CODER} ("))
        ctx.check(f"the line, got {line(got)!r}", line(got).startswith(
            f"candidates to run the steward on this machine: {SMALL} (fits beside {CODER}, "))


@test
def test_choose_model_picks_from_them(ctx: Ctx):
    from halo_harness.ollama_steward.agent import choose_model
    with SchedHome(card=card(total_mib=32768, kv="q8_0")) as h:
        h.config(**{"model": f"ol:{CODER}@pc"})
        _verified(h, SMALL)
        local = [(f"ol:{m}@pc", 1) for m in (BIG, CODER, SMALL, TINY)]
        got = choose_model(configured="", compaction="", local=local, state_dir=h.state)
        ctx.check(f"the verified one that fits beside main, said why, got {got}", got[0] == f"ol:{SMALL}@pc"
                  and got[1].startswith(f"the best steward candidate here: fits beside {CODER}"))


@test
def test_known_good_downloads_when_nothing_is_installed(ctx: Ctx):
    from halo_harness.ollama_steward.candidates import best, candidates
    from halo_harness.studio import ollama_hosts_view as V
    with SchedHome() as h:
        V.READERS["catalog"] = lambda host: {"models": []}
        V.reset_cache()
        got = candidates(h.state)
        ctx.check(f"known-good small ones, each a download with its size and minutes, got {[c['why'] for c in got]}",
                  got and all(not c["installed"] and c["download_gb"] and "GB download, ~" in c["why"] for c in got)
                  and got[0]["model"] == f"ol:{SMALL}@pc")
        ctx.check("none is the steward's pick (it needs the download first)", best(got) is None)
        ctx.check(f"nothing pulled, got {h.mock.pulled}", h.mock.pulled == [])


@test
def test_the_cli(ctx: Ctx):
    from halo_harness.ollama_steward.cli_steward import cmd_ollama_steward
    with SchedHome(card=card(total_mib=32768, kv="q8_0")) as h:
        h.config(**{"model": f"ol:{CODER}@pc", "ollama.steward.model": f"ol:{SMALL}@pc"})
        _verified(h, SMALL)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = cmd_ollama_steward(["candidates"])
        lines = out.getvalue().splitlines()
        ctx.check(f"the line, the rows, the chosen marked, got {rc} {lines}", rc == 0
                  and lines[0].startswith("candidates to run the steward on this machine: ")
                  and lines[1].startswith(f"  * ol:{SMALL}@pc: fits beside")
                  and lines[-1] == f"the steward runs on: ol:{SMALL}@pc (ollama.steward.model)")
        ctx.check(f"3.6.0.38: a row's group is the last word of its line, got {lines[1]!r}",
                  lines[1].endswith(" [co-residing]"))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            cmd_ollama_steward(["candidates", "--json"])
        import json
        rows = json.loads(out.getvalue())["candidates"]
        ctx.check(f"--json: every row carries its group, got {[r.get('group') for r in rows]}",
                  rows and all(r.get("group") == "co-residing" for r in rows))


# 3.6.0.38 (P6): each candidate's group, from config and addresses alone (peers.ollama_share.same_machine); the order
# of candidates() stays (it feeds best(): the automatic Steward pick and Setup's check). Machine identity is seeded.
SMALL4 = {**TINY_ROW, "model": "small-model:4b", "size": 2500000000}
GPU_BOX = {"name": "gpu-box", "url": "http://gpu-box:11434"}
CO = "on the machine your {} run on"
DEDICATED = "no session or role model is set to run there"
ELSEWHERE = ", at another address than this machine's"


@contextlib.contextmanager
def _two_hosts(*more):
    from halo_harness.peers import ollama_share as OS
    kept = dict(OS._OWN)
    OS._OWN.clear()
    OS._OWN.update(at=1e18, set={"127.0.0.1", "::1", "localhost", "0.0.0.0"})
    try:
        with SchedHome(card=card(total_mib=32768, kv="q8_0"), hosts=[dict(GPU_BOX)] + list(more)) as h:
            h.catalogs["gpu-box"] = {"models": [dict(SMALL4)]}
            h.cards["gpu-box"] = card(total_mib=10240, kv="q8_0")
            yield h
    finally:
        OS._OWN.clear()
        OS._OWN.update(kept)


def _by(got: list) -> dict:
    return {c["model"]: c for c in got}


@test
def test_each_row_has_its_group_and_the_order_and_the_starts_stay(ctx: Ctx):
    from halo_harness.ollama_steward.candidates import candidates
    today = [(f"ol:{TINY}@pc", f"fits beside {CODER}, 1.1 GB, tool calls not probed"),
             ("ol:small-model:4b@gpu-box", "fits the card, 2.5 GB, tool calls not probed"),
             (f"ol:{SMALL}@pc", f"fits beside {CODER}, 6.4 GB, tool calls not probed"),
             (f"ol:{CODER}@pc", "is the main model (it shares main's weights: no more memory), 17.6 GB, tool calls not probed"),
             (f"ol:{BIG}@pc", f"does not fit beside {CODER} (36.7 of 32.0 GB), 17.4 GB, tool calls not probed")]
    with _two_hosts() as h:
        h.config(**{"model": f"ol:{CODER}@pc", "roles.worker": f"ol:{CODER}@pc"})
        got = candidates(h.state)
        gpu = next((c for c in got if c["host"] == "gpu-box"), {})
        ctx.check(f"the second host's row is dedicated, said at the end of its why, got {gpu}",
                  gpu.get("group") == "dedicated" and gpu.get("why", "").endswith(f", {DEDICATED}{ELSEWHERE}"))
        pc = [c for c in got if c["host"] == "pc"]
        ctx.check(f"the worker's host: every row co-residing, naming the session and the worker, got "
                  f"{[(c.get('group'), c['why']) for c in pc]}",
                  pc and all(c.get("group") == "co-residing" and c["why"].endswith(", " + CO.format("session, worker models"))
                             for c in pc))
        ctx.check(f"the order is today's, got {[c['model'] for c in got]}", [c["model"] for c in got] == [m for m, _w in today])
        ctx.check(f"every why starts as today, got {[c['why'] for c in got]}",
                  all(c["why"].startswith(w + ", ") for c, (_m, w) in zip(got, today)))


@test
def test_the_roles_decide_under_a_cloud_default_and_without_a_local_work_model_all_are_dedicated(ctx: Ctx):
    from halo_harness.ollama_steward.candidates import candidates
    with _two_hosts() as h:
        h.config(**{"model": "or:vendor/model", "roles.worker": f"ol:{CODER}@pc"})
        by = _by(candidates(h.state))
        pc = by.get(f"ol:{SMALL}@pc", {})
        ctx.check(f"a cloud default model: the worker role on pc decides, got {pc.get('group')} {pc.get('why')!r}",
                  pc.get("group") == "co-residing" and pc.get("why", "").endswith(", " + CO.format("worker model").replace(
                      "run on", "runs on")))
        ctx.check(f"gpu-box stays dedicated, got {by.get('ol:small-model:4b@gpu-box', {}).get('group')}",
                  by.get("ol:small-model:4b@gpu-box", {}).get("group") == "dedicated")
        h.config(**{"roles": {}})
        got = candidates(h.state)
        ctx.check(f"no local work model: every row dedicated, got {[(c['model'], c.get('group')) for c in got]}",
                  got and all(c.get("group") == "dedicated" for c in got))
        pc = _by(got).get(f"ol:{SMALL}@pc", {})
        ctx.check(f"this machine's own address: no 'another address' words, got {pc.get('why')!r}",
                  pc.get("why", "").endswith(f", {DEDICATED}"))


@test
def test_a_host_that_gives_no_models_is_named(ctx: Ctx):
    from halo_harness.ollama_steward.candidates import candidates, not_read
    with _two_hosts({"name": "spare-box", "url": "http://spare-box:11434"}) as h:
        h.config(**{"model": f"ol:{CODER}@pc"})
        got = candidates(h.state)
        ctx.check(f"spare-box has no row, got {sorted({c['host'] for c in got})}", {c["host"] for c in got} == {"pc", "gpu-box"})
        ctx.check(f"it is named, with its group, got {not_read()}", not_read() == [{"host": "spare-box", "group": "dedicated"}])
        ctx.check(f"one host only, got {not_read('pc')}", not_read("pc") == [])


@test
def test_hand_outs_are_named_where_one_could_load(ctx: Ctx):
    from halo_harness.ollama_steward.candidates import candidates
    words = ", hand-outs can load models there"
    with _two_hosts() as h:
        h.config(**{"model": f"ol:{CODER}@pc"})
        ctx.check("hand-outs off: not said", not any(words in c["why"] for c in candidates(h.state)))
        h.config(**{"guest.hand_out": "local"})
        by = _by(candidates(h.state))
        ctx.check(f"hand-outs local: said on both hosts, got {[c['why'] for c in by.values()]}",
                  by[f"ol:{SMALL}@pc"]["why"].endswith(words) and by["ol:small-model:4b@gpu-box"]["why"].endswith(words))
        h.config(**{"ollama.hosts": [{"name": "pc", "url": h.mock.base_url}, {**GPU_BOX, "hand_out": False}]})
        by = _by(candidates(h.state))
        ctx.check(f"'hand_out': false on gpu-box: not said there, still on pc, got {[c['why'] for c in by.values()]}",
                  not by["ol:small-model:4b@gpu-box"]["why"].endswith(words) and by[f"ol:{SMALL}@pc"]["why"].endswith(words))


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
