"""tests.test_local_bench -- Halo 3.3.6.0 R5 deliverables 1-3, the bench (providers/local_bench.py,
local_bench_runs.py, local_bench_cli.py) on the scripted fake Ollama (tests/helpers/mock_ollama_bench.py: realistic
durations, a load per window, a spill past the model's GPU limit), no model call, nothing sent but to the fake:

1. the battery: the cold load from the first load's `load_duration`, one untimed warm-up per load, then per window
   (8k, 32k, the planner's ceiling) a ~60 % prompt and a 256-token reply: prompt tok/s, tok/s, TTFT, size_vram,
   on_gpu; the scripted spill at the ceiling; `max_gpu_window` beside the planner's number; `reserve_floor` from
   128/256/512 (a thinking model needs 512); `--quick` = the ceiling alone;
2. the store: cache[digest]["speed_card"][host], the battery profile's speed mirroring the ceiling row, the measured
   facts beside it untouched;
3. where it shows: the card's table and the "where it sits" GPU window, the badge ("fits, ~41 tok/s at 32k"), the
   stale mark ("measured on 0.40.6", a changed tag), placement preferring the bench's window, the KV dial verified at
   the type in force, the Library and Hosts rows;
4. it waits (one line, nothing sent) while the host had a call in the last minute or a session uses it; the cost
   line; `halo local bench` / `halo models bench`.
Run: python -m tests.test_local_bench
"""
from __future__ import annotations

import contextlib
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.provider_env_defaults import ensure_default_provider_credentials  # noqa: E402
ensure_default_provider_credentials()

from tests.helpers import mock_ollama_bench as MB  # noqa: E402
from tests.helpers.bench_rig import BenchRig  # noqa: E402
from tests.helpers.runner import Ctx, new_registry, print_results, run_all  # noqa: E402

test, TESTS = new_registry()


@test
def test_the_battery_on_the_fake(ctx: Ctx):
    with BenchRig() as rig:
        lines: list = []
        c = rig.bench("bn-coder:30b", on_line=lines.append)
        ws = [w["window"] for w in c["windows"]]
        ctx.check(f"three windows: 8k, 32k, the planner's ceiling, got {ws} (ceiling {c['planner_window']})",
                  c["ok"] and ws[:2] == [8192, 32768] and ws[2] == c["planner_window"] > 32768)
        ctx.check(f"the cold load from the first load, got {c['cold_load_s']}", c["cold_load_s"] == 21.0)
        calls = rig.mock.bench_calls
        timed = [x for x in calls if x[2] == 256]
        ctx.check(f"every window's first call is the untimed warm-up (num_predict 8), got {calls[:6]}",
                  [x[2] for x in calls[:6]] == [8, 256, 8, 256, 8, 256] and all(x[3] for x in calls[:6:2])
                  and not any(x[3] for x in timed))
        w8, w32, top = c["windows"]
        ctx.check(f"8k and 32k on the GPU with real rates (never the warm-up's 5.7), got {w8} {w32}",
                  w8["on_gpu"] and w32["on_gpu"] and w8["tok_s"] > 150 and w8["prompt_tok_s"] > 2000
                  and w8["ttft_ms"] < w32["ttft_ms"] and w8["size_vram"] == w8["size"])
        ctx.check(f"the scripted spill at the ceiling, got {top}", top["on_gpu"] is False and top["size_vram"] < top["size"]
                  and top["tok_s"] < 50)
        ctx.check(f"max_gpu_window 32k beside the planner's number, got {c['max_gpu_window']} {c['planner_window']}",
                  c["max_gpu_window"] == 32768 and c["planner_window"] != 32768)
        ctx.check(f"the reserve: 128 cut, 256 not, got {c['reserve_probes']} -> {c['reserve_floor']}",
                  c["reserve_floor"] == 256 and [p["cut"] for p in c["reserve_probes"]] == [True, False]
                  and all(p["window"] == 32768 for p in c["reserve_probes"]))
        prompts = [b for b in rig.chats() if (b.get("options") or {}).get("num_predict") == 256]
        sizes = [len(b["messages"][-1]["content"]) for b in prompts[:3]]
        ctx.check(f"each timed prompt ~60 % of its window (4 chars a token), got {sizes}",
                  all(abs(s / (w * 0.6 * 4) - 1) < 0.05 for s, w in zip(sizes, ws)))
        ctx.check(f"the exact window, reply room and keep_alive on the wire, got {prompts[0].get('options')}",
                  prompts[0]["options"]["num_ctx"] == 8192 and prompts[0]["keep_alive"] == "10m")
        ctx.check(f"one line per window as it lands, the warm-up named, got {lines}",
                  any("warming (the first call after a load is never timed)" in x for x in lines)
                  and any(x.startswith("32k: prompt") and "on the GPU" in x for x in lines)
                  and any("spills to the CPU" in x for x in lines))
        ctx.check(f"a full bench on realistic durations: {MB.script_seconds(rig.mock)} s of the card",
                  200 < MB.script_seconds(rig.mock) < 900)
        t = rig.bench("bn-thinker:9b")
        ctx.check(f"a long reply needs 512, got {t['reserve_floor']}", t["reserve_floor"] == 512)
        q = rig.bench("bn-small:9b", quick=True)
        ctx.check(f"--quick: the ceiling alone, got {[w['window'] for w in q['windows']]}",
                  q["quick"] and [w["window"] for w in q["windows"]] == [q["planner_window"]] and q["reserve_floor"] == 256)


@test
def test_the_store_and_the_mirror(ctx: Ctx):
    from halo_harness.providers.local_bench_runs import all_cards, load
    from halo_harness.providers.ollama_capability import save_profile
    with BenchRig(["bn-coder:30b"]) as rig:
        save_profile(rig.state, {"model": "bn-coder:30b", "host": "fake", "digest": "sha256:bn-coder-30b", "probe_set": "battery-2",
                                 "probed_at": 1.0, "tools": "yes", "speed": {"tok_s": 99.0, "at_window": 8192}})
        from halo_harness.providers.ollama_capability import load_capability_cache, save_capability_cache
        cache = load_capability_cache(rig.state)
        cache["sha256:bn-coder-30b"]["measured"] = {"fake": {"facts": {"tok_s": {"value": 77.0, "source": "the ledger"}}, "at": 1.0}}
        save_capability_cache(rig.state, cache)
        entry0 = rig.cache()["sha256:bn-coder-30b"]
        c = rig.bench("bn-coder:30b")
        e = rig.cache()["sha256:bn-coder-30b"]
        card = e["speed_card"]["fake"]
        ctx.check(f"the card under its digest and host, got {sorted(card)}", card["max_gpu_window"] == 32768
                  and card["ollama_version"] == "0.40.13" and len(card["windows"]) == 3 and "ok" not in card)
        sp = e["battery"]["fake"]["speed"]
        ctx.check(f"the profile's speed mirrors the ceiling row, got {sp}", sp["from"] == "bench"
                  and sp["at_window"] == c["windows"][-1]["window"] and sp["tok_s"] == c["windows"][-1]["tok_s"])
        ctx.check("the measured facts are not written over", e.get("measured") == entry0["measured"] and e["measured"])
        ctx.check("load and all_cards find it", load(rig.state, "fake", "bn-coder:30b")["digest"] == "sha256:bn-coder-30b"
                  and len(all_cards(rig.state, "fake")) == 1)


@test
def test_where_it_shows_and_the_stale_mark(ctx: Ctx):
    from halo_harness.models_library.rows import _bench_speed
    from halo_harness.providers import local_bench_runs as R
    from halo_harness.providers.fit_meter import speed_word
    from halo_harness.providers.kv_dial import dial_for
    from halo_harness.providers.model_card_blocks import block_lines
    from halo_harness.providers.placement import usable_window
    with BenchRig(["bn-coder:30b"]) as rig:
        rig.bench("bn-coder:30b")
        row = {**MB.row("bn-coder:30b"), "model_info": MB.MODELS["bn-coder:30b"]["info"]}
        card = {"kind": "ollama", "host": "fake", "name": "bn-coder:30b", "blocks": {"sits": {"chip": "coder", "chips": ["coder"],
                                                                                              "mark": "verified"}}}
        R.with_speed_card(card, rig.state, row=row)
        sc = card["speed_card"]
        ctx.check(f"the card's speed card, fresh, got {sc['stale']!r}", sc["stale"] == "" and sc["max_gpu_window"] == 32768)
        measured = [x["text"] for x in card["blocks"]["measured"]]
        ctx.check(f"the Measured block's three-window table, got {measured}",
                  measured[0].startswith("speed card (the bench") and any(x.startswith("8k: prompt") for x in measured)
                  and any("stays on the GPU up to 32k (the planner says" in x for x in measured)
                  and any(x == "reply reserve: at least 256 (a 256-token reply was cut below it)" for x in measured))
        out = block_lines(card["blocks"])
        ctx.check(f"where it sits cites the GPU window, got {out}", out[0] == "  where it sits: coder · on the GPU up to 32k (the bench)")
        word = speed_word("fits", card["speed"])
        ctx.check(f"the badge reads the ceiling row, got {word!r}", word.startswith("fits, ~") and word.endswith("k"))
        from halo_harness.studio import ollama_hosts_view as V
        rig.card["server"]["version"] = "0.40.14"
        V.card_of(rig.host)  # the Ollama panel's cache, as Studio's rows read it
        R.with_speed_card(card, rig.state, row=row)
        ctx.check(f"a newer Ollama marks it stale, got {card['speed']['stale']!r} {speed_word('spill', card['speed'])!r}",
                  card["speed"]["stale"] == "measured on 0.40.13" and speed_word("spill", card["speed"]).endswith("(measured on 0.40.13)"))
        ctx.check("a changed tag marks it stale", R.stale(sc, digest="sha256:other") == "measured on an older build of this tag")
        ctx.check("placement prefers the bench's window", usable_window({"host": "fake", "model": "bn-coder:30b",
                                                                         "window": {"usable": 122880}}, rig.state) == 32768)
        d = dial_for(rig.host, "bn-coder:30b", state_dir=rig.state, card=rig.card, row=row)
        ctx.check(f"the KV dial: the type in force verified, the rest computed, got {d['text']!r} {d['rows']}",
                  "q8_0 verified by the bench up to 32k, the rest computed" in d["text"]
                  and {r["kv"]: r["from"] for r in d["rows"]}.get("f16") == "computed" and d["apply"]["to"] == 32768)
        ctx.check("the Library row's badge speed", (_bench_speed({"source": "ollama", "tag_or_file": "bn-coder:30b"}, "fake")
                                                    or {}).get("from") == "bench")
        from halo_harness.studio.local_hosts_view import _benched
        ctx.check("the Hosts page's loaded row", (_benched([{"model": "bn-coder:30b"}], "fake")[0]["bench"] or "").endswith("(the bench)"))


@test
def test_it_waits_while_the_card_is_busy_and_the_cost_line(ctx: Ctx):
    from halo_harness.providers.local_bench import cost_line, estimate
    from tests.helpers.steward_seed import line
    with BenchRig(["bn-small:9b"]) as rig:
        rig.home.calls(line(host={"name": "fake", "url": rig.mock.base_url}, model="bn-small:9b", ago=10))
        got = rig.bench("bn-small:9b")
        ctx.check(f"a call 10 s ago: one line, nothing sent, got {got.get('say')!r}", not got["ok"]
                  and got["say"].startswith("fake answered a call 10 s ago (bn-small:9b)") and not rig.chats())
    with BenchRig(["bn-small:9b"]) as rig:
        got = rig.bench("bn-small:9b", sessions=lambda: [{"session_id": "s-1", "model": "ol:qwen3.5:9b@fake", "pid": -1}])
        ctx.check(f"a session on the host: one line, got {got.get('say')!r}", not got["ok"]
                  and got["say"].startswith("session s-1 is using ol:qwen3.5:9b@fake on fake") and not rig.chats())
        n, said = estimate(rig.host, "bn-small:9b", card=rig.card, state_dir=rig.state)
        ctx.check(f"the cost line: time and a busy card, no dollars, got {said!r}",
                  said == cost_line("fake", n) == f"local: ~{n} min on fake, the card is busy meanwhile, writes the speed "
                  "card; no tokens leave this machine" and "$" not in said)
        from halo_harness.providers.local_bench import bench
        from halo_harness.providers.ollama import OllamaHost
        far = bench(OllamaHost(name="lan", url="http://192.0.2.10:11434"), "x", state_dir=rig.state, sessions=lambda: [])
        ctx.check(f"a real address under the test flag: nothing sent, got {far.get('say')!r}", not far["ok"] and not rig.chats())


@test
def test_halo_local_bench_and_models_bench(ctx: Ctx):
    from halo_harness.catalog_cli import cmd_models
    from halo_harness.local_bench_cli import cmd_bench
    with BenchRig(["bn-small:9b", "bn-thinker:9b"]) as rig:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cmd_bench(["--host", "fake", "--model", "bn-small:9b", "--yes", "--quick"])
        text = out.getvalue().splitlines()
        ctx.check(f"the cost line first, the lines, then the speed card, got {text}", code == 0
                  and text[0].startswith("local: ~") and text[1] == "bn-small:9b on fake:"
                  and any("warming" in x for x in text) and any(x.strip().startswith("speed card (the bench") for x in text))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cmd_models(["bench", "--host", "fake", "--all", "--yes", "--quick"])
        heads = [x for x in out.getvalue().splitlines() if x.endswith(" on fake:")]
        ctx.check(f"halo models bench --all: every installed model, largest first, got {heads}", code == 0 and len(heads) == 2)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cmd_bench(["--host", "fake"])
        ctx.check(f"no model named: it says how, got {out.getvalue()!r}", code == 2 and "--model M" in out.getvalue())


# ---- 3.6.0.25 T: the sweep (providers/local_sweep.py, local_sweep_run.py) on the fake --------------------------------

GIB, MIB = 2 ** 30, 2 ** 20


def _mem(rig, total: int):
    """The card's memory as this machine's probe would read it: the fake's /api/ps size_vram against `total`."""
    def read():
        used = sum(int(e.get("size_vram") or 0) for e in (rig.mock.ps_response or {}).get("models") or [])
        return {"used": used, "free": total - used, "total": total}
    return read


def _sweep(rig, name: str, **kw):
    from halo_harness.providers.local_sweep_run import sweep
    kw.setdefault("sessions", lambda: [])
    kw.setdefault("memory", _mem(rig, 24 * GIB))
    return sweep(rig.host, name, state_dir=rig.state, card=rig.card, **kw)


def _ws(got) -> list:
    return [r["window"] for r in got["record"]["windows"]]


def _loads(rig, name: str) -> int:
    return sum(1 for x in rig.mock.bench_calls if x[0] == name and x[2] == 8)


@test
def test_the_sweep_starts_at_the_estimate_and_steps_up_to_the_first_spill(ctx: Ctx):
    from halo_harness.providers import local_sweep as S
    from halo_harness.providers.local_bench import plan_windows
    with BenchRig(["sw-up:8b"]) as rig:
        info = MB.SWEEP["sw-up:8b"]["info"]
        _w, ceiling, _s = plan_windows(rig.card, MB.row("sw-up:8b"), info, quick=True)
        got = _sweep(rig, "sw-up:8b", max_loads=1)
        ctx.check(f"the first load is at Halo's own estimate ({ceiling} on the grid), got {_ws(got)}",
                  got["ok"] and _ws(got) == [S.grid(ceiling)])
    with BenchRig(["sw-up:8b"]) as rig:
        got = _sweep(rig, "sw-up:8b", start=32768)
        rec = got["record"]
        ctx.check(f"up by 16,384 to the first spill, got {_ws(got)}", _ws(got) == [32768, 49152, 65536, 81920])
        ctx.check(f"the states, got {[r['state'] for r in rec['windows']]}",
                  [r["state"] for r in rec["windows"]] == ["on the card"] * 3 + ["spilled"])
        ctx.check(f"the pick and its one line, got {rec['pick']} {rec['why']!r}",
                  rec["pick"] == 65536 and rec["why"] == "65,536: the next step spilled")
        timed = [b for b in rig.chats() if (b.get("options") or {}).get("num_predict") == 256]
        layers = MB.SWEEP["sw-up:8b"]["info"]["qwen35.block_count"] + 1
        ctx.check(f"every layer asked onto the card; one timed call a window, two where the speed fell more than 40 % "
                  f"(the spill), got {[b['options'].get('num_gpu') for b in timed]} {[r['timed'] for r in rec['windows']]}",
                  [r["timed"] for r in rec["windows"]] == [1, 1, 1, 2] and len(timed) == 5
                  and all(b["options"].get("num_gpu") == layers for b in timed))
        w = rec["windows"][0]
        ctx.check(f"the card's used and free memory and both speeds per window, got {w}",
                  w["free_mib"] == (24 * GIB - w["size_vram"]) // MIB and w["used_mib"] == w["size_vram"] // MIB
                  and w["tok_s"] > 50 and w["prompt_tok_s"] > 1000 and w["timed"] == 1)
        ctx.check(f"the loaded models put back (the guard's line), got {got.get('left')!r}",
                  str(got.get("left") or "").startswith("left fake as it found it"))
    with BenchRig(["sw-up:8b"]) as rig:
        got = _sweep(rig, "sw-up:8b", start=98304)
        ctx.check(f"down from a spilling start to the first window on the card, got {_ws(got)} {got['record']['why']!r}",
                  _ws(got) == [98304, 81920, 65536] and got["record"]["pick"] == 65536
                  and got["record"]["why"] == "65,536: the next step spilled")


@test
def test_the_cliff_the_room_and_unknown_free_memory(ctx: Ctx):
    from halo_harness.providers import local_sweep as S
    with BenchRig(["sw-cliff:8b"]) as rig:
        got = _sweep(rig, "sw-cliff:8b", start=32768)
        rows = got["record"]["windows"]
        slow = rows[-1]
        ctx.check(f"a window wholly on the card at a third of the speed: recorded, past the cliff, got {slow}",
                  _ws(got) == [32768, 49152, 65536] and slow["on_card"] is True and slow["state"] == "on the card, but slow"
                  and slow["slow"] and slow["timed"] == 2)
        ctx.check(f"never picked; the line says how much slower, got {got['record']['why']!r}",
                  got["record"]["pick"] == 49152 and got["record"]["why"].startswith("49,152: the next step was ")
                  and got["record"]["why"].endswith("x slower"))
    with BenchRig(["sw-up:8b"]) as rig:
        at49 = 5 * GIB + 49152 * 98304
        got = _sweep(rig, "sw-up:8b", start=32768, memory=_mem(rig, at49 + 200 * MIB))
        ctx.check(f"under 300 MiB free is no room: not picked, the line says so, got {_ws(got)} {got['record']['why']!r}",
                  _ws(got) == [32768, 49152] and got["record"]["pick"] == 32768
                  and got["record"]["why"] == "32,768: the next step left 200 MiB free on the card (under 300)")
    with BenchRig(["sw-short:8b"]) as rig:
        got = _sweep(rig, "sw-short:8b", start=32768, memory=lambda: None)
        rows = got["record"]["windows"]
        ctx.check(f"a host that does not tell: free unknown, never invented, got {[S.row_line(r) for r in rows]}",
                  all(r["free_mib"] is None and r["used_mib"] is None for r in rows)
                  and all("free unknown" in S.row_line(r) for r in rows))
        ctx.check(f"at most the trained window: the model's own limit, got {_ws(got)} {got['record']['why']!r}",
                  _ws(got) == [32768, 40960] and got["record"]["why"] == "40,960: the model's own limit")


@test
def test_six_loads_a_stop_and_a_second_start(ctx: Ctx):
    import threading
    with BenchRig(["sw-up:8b"]) as rig:
        got = _sweep(rig, "sw-up:8b", start=8192)
        ctx.check(f"six loads at most, got {_ws(got)} ({_loads(rig, 'sw-up:8b')} loads) {got['record']['why']!r}",
                  _ws(got) == [8192, 16384, 24576, 32768, 49152, 65536] and _loads(rig, "sw-up:8b") == 6
                  and got["record"]["why"].startswith("65,536: the largest measured; the loads were used"))
        again = _sweep(rig, "sw-up:8b")
        ctx.check(f"a second start at the cap loads nothing, got {again.get('say')!r}", again.get("capped")
                  and _loads(rig, "sw-up:8b") == 6)
        more = _sweep(rig, "sw-up:8b", max_loads=8)
        ctx.check(f"asked for more, it goes on from there, got {_ws(more)} {more['record']['why']!r}",
                  _ws(more)[-1] == 81920 and more["record"]["why"] == "65,536: the next step spilled")
    with BenchRig(["sw-up:8b"]) as rig:
        stop = threading.Event()
        got = _sweep(rig, "sw-up:8b", start=32768, stop=stop,
                     on_line=lambda s: stop.set() if s.startswith("32,768: on the card") else None)
        ctx.check(f"a Stop ends it after the running load and keeps what landed, got {_ws(got)} {got['say']!r}",
                  got["stopped"] and _ws(got) == [32768] and "stopped" in got["say"])
        from halo_harness.providers import local_sweep as S
        kept = S.load(rig.state, rig.host.url, "sw-up:8b")
        ctx.check(f"saved as it landed, got {kept and [r['window'] for r in kept['windows']]}",
                  kept and [r["window"] for r in kept["windows"]] == [32768])
        on = _sweep(rig, "sw-up:8b")
        ctx.check(f"a second start goes on from there, got {_ws(on)}", _ws(on) == [32768, 49152, 65536, 81920])


@test
def test_one_sweep_per_server_and_the_record_keyed_by_digest_and_server(ctx: Ctx):
    from halo_harness.providers import local_sweep as S
    from halo_harness.providers.ollama_calibrate import has_calibration_entry, lookup_learned_cap
    from halo_harness.providers.ollama_hw import fit_settings_of
    from halo_harness.providers.ollama_measure_guard import measuring
    with BenchRig(["sw-up:8b"]) as rig:
        with measuring(rig.host, "bn-other:1b", rig.state) as g:
            busy = _sweep(rig, "sw-up:8b", start=32768)
        ctx.check(f"a measurement holds the server: one line, nothing loaded, got {busy.get('say')!r}",
                  g.ok and not busy["ok"] and "is running already" in busy["say"] and not rig.chats())
        got = _sweep(rig, "sw-up:8b", start=32768)
        fs = fit_settings_of(rig.host)
        cap = lookup_learned_cap(rig.state, host_url=rig.host.url, model="sw-up:8b", digest="sha256:sw-up-8b",
                                 ollama_version="0.40.13", fit_settings=fs)
        ctx.check(f"the pick is the measured window `halo local measure`, the estimate and the twin read, got {cap}",
                  cap == got["record"]["pick"] == 65536
                  and has_calibration_entry(rig.state, host_url=rig.host.url, model="sw-up:8b", digest="sha256:sw-up-8b",
                                            ollama_version="0.40.13", fit_settings=fs))
        from halo_harness.providers.ollama_tune import plan_twin
        tw = plan_twin(rig.host, "sw-up:8b", state_dir=rig.state)
        ctx.check(f"the twin's window is the pick, got {getattr(tw, 'window', None)}", getattr(tw, "window", None) == 65536)
        srv = got["record"]["server"]
        ctx.check(f"kept under the digest and the server, got {srv}", srv.get("version") == "0.40.13"
                  and S.load(rig.state, rig.host.url, "sw-up:8b", digest="sha256:sw-up-8b", server=srv)
                  and S.load(rig.state, rig.host.url, "sw-up:8b", digest="sha256:other", server=srv) is None
                  and S.load(rig.state, rig.host.url, "sw-up:8b", digest="sha256:sw-up-8b",
                             server={**srv, "version": "0.40.14"}) is None)
        done = _sweep(rig, "sw-up:8b")
        ctx.check(f"a finished sweep is not run again, got {done.get('say')!r}", done.get("already")
                  and done["say"].startswith("swept already for this digest and server: 65,536"))
        rig.mock.version_response = {"version": "0.40.14"}
        from halo_harness.providers.ollama import reset_ollama_version_cache
        reset_ollama_version_cache()
        fresh = _sweep(rig, "sw-up:8b", start=49152)
        ctx.check(f"another server version: the kept sweep is not used, got {_ws(fresh)}", _ws(fresh)[0] == 49152)


def _dead_pid() -> int:
    """The pid of a child this test started and that has ended (it ran a no-op)."""
    import subprocess
    proc = subprocess.Popen([sys.executable, "-c", "pass"])
    proc.wait(60)
    return proc.pid


@test
def test_a_measurement_cut_off_is_told_once_by_the_next_halo_and_its_old_record_goes_silently(ctx: Ctx):
    """3.6.0.27 W ruling 9: a guard left without its end (Halo killed: `__exit__` never ran) leaves its record with
    what was loaded before; while its pid lives and its lock is held it is never called cut off; its pid dead and its
    lock free, the next read says ONE line while it is younger than the keep-alive; older, the read removes it and
    says nothing. Nothing is loaded or unloaded by the read."""
    import json
    import time
    from halo_harness.providers import ollama_measure_guard as G
    from tests.helpers.mock_ollama import partial_offload_ps_entry
    with BenchRig(["sw-up:8b"]) as rig:
        rig.mock.ps_response = {"models": [partial_offload_ps_entry("bn-other:1b", size=2 ** 30, size_vram=2 ** 30,
                                                                     context_length=8192)]}
        g = G.measuring(rig.host, "sw-up:8b", rig.state, every_layer=True)  # as the sweep starts one
        g.__enter__()
        info = G.lock_path(rig.state, rig.host).with_suffix(".json")
        try:
            rec = json.loads(info.read_text(encoding="utf-8"))
            ctx.check(f"the record names the host, the model, its start, its pid and what was loaded before: {rec}",
                      g.ok and rec["model"] == "sw-up:8b" and rec["host"] == rig.host.name and rec["url"] == rig.host.url
                      and rec["before"] == {"bn-other:1b": 8192} and rec["pid"] > 0 and rec["keep_s"] >= 600)
            ctx.check("a live measurement (its lock held, its pid alive) is never called cut off",
                      G.cut_off(rig.state) == [] and info.exists())
            rec["pid"] = _dead_pid()
            info.write_text(json.dumps(rec), encoding="utf-8")
            ctx.check("its lock still held: not called cut off", G.cut_off(rig.state) == [] and info.exists())
        finally:
            from halo_harness.filelock import _unlock
            _unlock(g._fh)  # what the OS does when the measuring process dies: the lock is free, the record stays
            g._fh.close()
            getattr(G, "_HELD", {}).pop(str(rig.host.url).rstrip("/"), None)  # and its memory goes with it
        seen = len(rig.mock.requests)
        at = rec["at"]

        def clock(t) -> str:
            # The line says the date too for a time that is not on the day it is read (the guard's _said), and this
            # test's record starts at the real clock: in the ten minutes before the machine's midnight the "until" is
            # tomorrow's, in the last minute the start is yesterday's. With "%H:%M" alone this check was red on a
            # hosted macOS runner at 23:59:55 of its clock (2026-12-09); with the clock made to read 23:59:20 or
            # 23:55:00 it is red the same way anywhere. The test below steps a clock of its own, at noon.
            same = time.localtime(t)[:3] == time.localtime(at + 60)[:3]
            return time.strftime("%H:%M" if same else "%Y-%m-%d %H:%M", time.localtime(t))
        want = (f"a measurement of sw-up:8b on {rig.host.name} was cut off (it started at {clock(at)}): sw-up:8b may "
                f"stay loaded there with every layer on the card until about {clock(at + rec['keep_s'])} (`halo local "
                f"unload sw-up:8b --host {rig.host.name}` takes it off now); bn-other:1b was loaded before it and loads "
                f"again on next use (`halo local warm <model> --host {rig.host.name}` loads one now)")
        got = G.cut_off(rig.state, now=at + 60)
        ctx.check(f"pid dead, lock free, younger than the keep-alive: one line, got {got}", got == [want] and info.exists())
        ctx.check("the same for that server's card (by its url); another server's: nothing",
                  G.cut_off(rig.state, rig.host.url, now=at + 60) == [want]
                  and G.cut_off(rig.state, "http://127.0.0.1:1", now=at + 60) == [])
        ctx.check("the read loads and unloads nothing", len(rig.mock.requests) == seen)
        # after the review (R4): "every layer on the card" only when the measurement's loads asked for it (the sweep's)
        info.write_text(json.dumps({**rec, "every_layer": False}), encoding="utf-8")
        plain = G.cut_off(rig.state, now=at + 60)
        ctx.check(f"a measurement that did not ask for every layer does not say it: {plain}",
                  len(plain) == 1 and "may stay loaded there until about" in plain[0] and "every layer" not in plain[0])
        info.write_text(json.dumps(rec), encoding="utf-8")
        # after the review (R6): an old record is removed only when it is still the one that was read
        import types
        real_json = G.json

        def swapped(text, *a, **kw):  # the second read sees another measurement's record (begun meanwhile)
            swapped.n += 1
            got = real_json.loads(text, *a, **kw)
            return {**got, "pid": got["pid"] + 1} if swapped.n == 2 else got
        swapped.n = 0
        G.json = types.SimpleNamespace(loads=swapped, dumps=real_json.dumps)  # the guard's own name only
        try:
            said = G.cut_off(rig.state, now=at + rec["keep_s"] + 1)
        finally:
            G.json = real_json
        ctx.check("old, but another record is there at the second read: nothing said, that record stays",
                  said == [] and info.exists())
        ctx.check("older than the keep-alive: nothing said, the record removed",
                  G.cut_off(rig.state, now=at + rec["keep_s"] + 1) == [] and not info.exists())
        asked = (None, "5m", "30m", "2h", "-1", "90", "0", "soon", "1h30m", "1m30s", "500ms", "-1m", "nan", "inf", "1e999",
                 "", 0, -1, 2.5)
        ks = [G.keep_s(k) for k in asked]
        ctx.check(f"the keep-alive the loads carry: none or unreadable 10 minutes, forever None, several parts summed, "
                  f"never a raise: {ks}",
                  ks == [600, 300, 1800, 7200, None, 90, 0, 600, 5400, 90, 0, None, 600, 600, 600, 600, 0, None, 2])


@test
def test_a_cut_off_measurement_counts_the_keep_alive_its_loads_carry_from_its_last_load(ctx: Ctx):
    """3.6.0.27 W after the check (C2, C3, C5): the record's `last` moves at every load (the sweep's calls, a
    calibration's steps), its keep-alive is what those loads carry (the sweep's 10 minutes even on a host that keeps
    2 h; a calibration's, the host's own), and the line counts from the last load; forever names no time."""
    import dataclasses
    import itertools
    import threading
    import json
    import time
    from halo_harness.providers import ollama_measure_guard as G
    from halo_harness.providers.ollama_calibrate_steps import _load_model_at_num_ctx
    # a fake clock never lies before the real one (tests/test_flake_rules.py, rule 4): local noon two days ahead of
    # time.time() (noon: no midnight in the minutes the test steps through)
    day = time.localtime(time.time() + 2 * 86400)
    steps = itertools.count(time.mktime((day.tm_year, day.tm_mon, day.tm_mday, 12, 0, 0, 0, 0, -1)), 100.0)
    real = getattr(G, "_now", time.time)  # (getattr: the same test runs red on the tree before the check's repair)
    G._now = lambda: next(steps)
    try:
        with BenchRig(["sw-up:8b"]) as rig:
            rig.host = dataclasses.replace(rig.host, keep_alive="2h")
            info = G.lock_path(rig.state, rig.host).with_suffix(".json")
            seen, stop = {}, threading.Event()

            def on_line(s):
                if s.startswith("32,768: on the card"):
                    seen.update(json.loads(info.read_text(encoding="utf-8")))
                    stop.set()
            _sweep(rig, "sw-up:8b", start=32768, stop=stop, on_line=on_line)
            ctx.check(f"the sweep's record moved with its loads: at {seen.get('at')}, last {seen.get('last')}",
                      seen and seen.get("last", 0) >= seen["at"] + 200 and not getattr(G, "_HELD", None) and not info.exists())
            ctx.check(f"its keep-alive is the sweep's own 10 minutes, not the host's 2 h, and it asked for every layer: "
                      f"{seen.get('keep_s')} {seen.get('every_layer')}",
                      seen.get("keep_s") == 600 and seen.get("forever") is False and seen.get("every_layer") is True)
            info.write_text(json.dumps({**seen, "pid": _dead_pid()}), encoding="utf-8")
            at, last = seen["at"], seen["last"]
            clock = lambda t: time.strftime("%H:%M", time.localtime(t))  # noqa: E731
            got = G.cut_off(rig.state, now=at + 601)
            ctx.check(f"past start + keep-alive, before last load + keep-alive: still told, until about the last "
                      f"load's: {got}", len(got) == 1 and f"until about {clock(last + 600)} (" in got[0]
                      and f"(it started at {clock(at)})" in got[0])
            ctx.check("past the last load + keep-alive: removed silently",
                      G.cut_off(rig.state, now=last + 601) == [] and not info.exists())
            with G.measuring(rig.host, "sw-up:8b", rig.state) as g:
                first = json.loads(info.read_text(encoding="utf-8"))
                _load_model_at_num_ctx(rig.host, "sw-up:8b", num_ctx=8192, keep_alive=rig.host.keep_alive, timeout=30.0)
                moved = json.loads(info.read_text(encoding="utf-8"))
            ctx.check(f"a calibration step moves it too, its keep-alive the host's own: {first['last']} -> "
                      f"{moved['last']}, {moved['keep_s']}", g.ok and moved["last"] >= first["last"] + 200
                      and moved["keep_s"] == 7200 and not G._HELD)
            info.write_text(json.dumps({**moved, "keep_s": G.FOREVER_S, "forever": True, "pid": _dead_pid()}),
                            encoding="utf-8")
            got = G.cut_off(rig.state, now=moved["last"] + 3600)
            ctx.check(f"forever (a calibration's record: no word of every layer): no time named: {got}",
                      len(got) == 1 and "may stay loaded there until it is unloaded (" in got[0])
            info.unlink()
    finally:
        G._now = real


@test
def test_a_model_that_does_not_load_is_no_fit_reading(ctx: Ctx):
    from halo_harness.providers.ollama_calibrate import has_calibration_entry
    with BenchRig(["sw-new:8b"]) as rig:
        got = _sweep(rig, "sw-new:8b", start=32768)
        rec = got["record"]
        ctx.check(f"one load, its error kept, no pick, the sweep ends, got {_ws(got)} {rec['why']!r}",
                  _ws(got) == [32768] and rec["windows"][0]["state"] == "did not load" and rec["pick"] is None
                  and "unknown model architecture" in rec["why"] and rec["done"])
        ctx.check("no calibration entry: a failed load is not 'does not fit'",
                  not has_calibration_entry(rig.state, host_url=rig.host.url, model="sw-new:8b"))


@test
def test_the_pick_names_its_real_bound(ctx: Ctx):
    """After the check: a model trained past Halo's 131,072 cap on a host with no max_ctx stops at Halo's cap and says
    so (never "the host's max_ctx"); a host whose max_ctx is the bound says that."""
    import dataclasses
    with BenchRig(["sw-long:4b"]) as rig:
        got = _sweep(rig, "sw-long:4b", start=98304)
        ctx.check(f"Halo's cap, not the host's max_ctx, got {_ws(got)} {got['record']['why']!r}",
                  _ws(got) == [98304, 114688, 131072] and got["record"]["why"] == "131,072: Halo's 131,072 cap")
    with BenchRig(["sw-long:4b"]) as rig:
        from halo_harness.providers.local_sweep_run import sweep
        host = dataclasses.replace(rig.host, max_ctx=114688)
        got = sweep(host, "sw-long:4b", state_dir=rig.state, card=rig.card, start=98304, sessions=lambda: [],
                    memory=_mem(rig, 24 * GIB))
        ctx.check(f"the host's max_ctx when it is the bound, got {_ws(got)} {got['record']['why']!r}",
                  _ws(got) == [98304, 114688] and got["record"]["why"] == "114,688: the host's max_ctx")


@test
def test_a_proposal_above_the_top_is_refused_even_without_a_trained_window(ctx: Ctx):
    """After the check: `only` (the tuner's ask) is bounded by the sweep's top (the trained window or Halo's cap, and
    the host's max_ctx), also when the header does not say the trained window."""
    with BenchRig(["sw-nohead:8b"]) as rig:
        got = _sweep(rig, "sw-nohead:8b", only=10 ** 9)
        ctx.check(f"10**9 with no trained window: refused, nothing loaded, got {got.get('say')!r}",
                  got.get("refused") is True and not got["ok"] and _loads(rig, "sw-nohead:8b") == 0
                  and "131,072" in got["say"])
        ok = _sweep(rig, "sw-nohead:8b", only=65536)
        ctx.check(f"a window under the top is measured, got {ok.get('say')!r}", ok["ok"] and _ws(ok) == [65536])


class _NoPs:
    """The host's client, whose /api/ps read fails from the `fail_from`-th read on (local_bench._ps then reads {})."""

    def __init__(self, host, fail_from: int):
        from halo_harness.providers.capability_battery import HostClient
        self.inner, self.fail_from, self.n = HostClient(host), fail_from, 0

    def call(self, method, path, body=None, timeout=10.0):
        if path == "/api/ps":
            self.n += 1
            if self.n >= self.fail_from:
                return {"error": "timed out"}
        return self.inner.call(method, path, body=body, timeout=timeout)


@test
def test_a_failed_ps_read_is_unknown_never_a_spill(ctx: Ctx):
    """After the check: when /api/ps does not answer, the window is "unknown: /api/ps did not answer", never "spilled":
    never picked, never the pick's reason "the next step spilled", and no "does not fit" reading."""
    from halo_harness.providers.ollama_calibrate import has_calibration_entry
    with BenchRig(["sw-up:8b"]) as rig:
        got = _sweep(rig, "sw-up:8b", start=32768, client=_NoPs(rig.host, 2))
        rows = got["record"]["windows"]
        ctx.check(f"the second window unknown, the sweep stops there, got {[(r['window'], r.get('state')) for r in rows]}",
                  _ws(got) == [32768, 49152] and rows[1]["on_card"] is None
                  and rows[1]["state"] == "unknown: /api/ps did not answer")
        ctx.check(f"the pick is the window read on the card; its reason is no spill, got {got['record']['why']!r}",
                  got["record"]["pick"] == 32768 and "spilled" not in got["record"]["why"]
                  and "/api/ps did not answer" in got["record"]["why"])
    with BenchRig(["sw-up:8b"]) as rig:
        got = _sweep(rig, "sw-up:8b", start=32768, client=_NoPs(rig.host, 1))
        ctx.check(f"an unknown start: no pick, no step down, no 'does not fit', got {_ws(got)} {got['record']['why']!r}",
                  _ws(got) == [32768] and got["record"]["pick"] is None and "spill" not in got["record"]["why"]
                  and not has_calibration_entry(rig.state, host_url=rig.host.url, model="sw-up:8b"))


def _fit(rig, name: str):
    from halo_harness.providers.ollama_calibrate import has_calibration_entry, lookup_learned_cap, lookup_tight
    from halo_harness.providers.ollama_hw import fit_settings_of
    kw = dict(host_url=rig.host.url, model=name, digest=MB.row(name)["digest"], ollama_version="0.40.13",
              fit_settings=fit_settings_of(rig.host))
    return (has_calibration_entry(rig.state, **kw), lookup_learned_cap(rig.state, **kw),
            (lookup_tight(rig.state, host_url=rig.host.url, model=name) or {}))


SAFE_LINE = "the pick is tight: it fits with nothing else on the card; with other programs on the card the safe window is "


@test
def test_the_pick_is_the_tight_window_the_safe_window_keeps_its_own_rule(ctx: Ctx):
    """After the ruling on fault 7: a sweep's pick (wholly on the card, 300 MiB free, before the cliff) is the measured
    TIGHT window; `max_full_gpu_ctx` (the window Halo calls safe) is only the largest swept window with the measuring
    ladder's own headroom free (max(8 % of the card, 1.5 GiB)), else left as it was; free memory unknown: none."""
    from halo_harness.providers import local_sweep as S
    from halo_harness.providers.ollama_calibrate import record_calibration
    from halo_harness.providers.ollama_calibrate_steps import headroom_kind
    at49 = 5 * GIB + 49152 * 98304  # sw-up's size_vram at 49,152
    with BenchRig(["sw-up:8b"]) as rig:
        got = _sweep(rig, "sw-up:8b", start=49152, max_loads=1, memory=_mem(rig, at49 + 500 * MIB))
        rec, (entry, cap, tight) = got["record"], _fit(rig, "sw-up:8b")
        p = rec["windows"][0]
        ctx.check(f"the checker's case: a pick with 500 MiB free is the pick, got {rec['pick']} {p['free_mib']}",
                  rec["pick"] == 49152 and p["free_mib"] == 500)
        ctx.check(f"... never the safe window (the ladder calls it {headroom_kind(p['size_vram'], at49 + 500 * MIB)}),"
                  f" no swept window is safe: nothing written as safe, got entry={entry} cap={cap} safe={rec.get('safe')}",
                  headroom_kind(p["size_vram"], at49 + 500 * MIB) == "tight" and not entry and cap is None
                  and rec.get("safe") is None and not any(x.startswith(SAFE_LINE) for x in S.lines(rec)))
    with BenchRig(["sw-up:8b"]) as rig:
        from halo_harness.providers.ollama_hw import fit_settings_of
        record_calibration(rig.state, host_url=rig.host.url, model="sw-up:8b", digest="sha256:sw-up-8b",
                           max_full_gpu_ctx=16384, ollama_version="0.40.13", fit_settings=fit_settings_of(rig.host))
        got = _sweep(rig, "sw-up:8b", start=49152, max_loads=1, memory=_mem(rig, at49 + 500 * MIB))
        entry, cap, tight = _fit(rig, "sw-up:8b")
        ctx.check(f"no swept window meets the rule: the safe window is left as it was, the pick is the tight one, got "
                  f"cap={cap} tight={tight} {S.lines(got['record'])[-1]!r}",
                  cap == 16384 and tight.get("tight_ctx") == 49152 and S.lines(got["record"])[-1] == SAFE_LINE + "16,384")
    with BenchRig(["sw-up:8b"]) as rig:  # after the review: a sweep never erases what the measuring ladder kept
        from halo_harness.providers.ollama_calibrate import load_fit_store
        from halo_harness.providers.ollama_hw import fit_settings_of
        record_calibration(rig.state, host_url=rig.host.url, model="sw-up:8b", digest="sha256:sw-up-8b",
                           max_full_gpu_ctx=65536, tight_ctx=81920, tight_vram=20 * GIB, gpu_total=24 * GIB,
                           ollama_version="0.40.13", fit_settings=fit_settings_of(rig.host))
        before = [dict(e) for e in load_fit_store(rig.state)["entries"] if e.get("model") == "sw-up:8b"]
        got = _sweep(rig, "sw-up:8b", start=49152, max_loads=1, memory=_mem(rig, at49 + 500 * MIB))
        after = [dict(e) for e in load_fit_store(rig.state)["entries"] if e.get("model") == "sw-up:8b"]
        ctx.check(f"no swept window safe, the pick (49,152) not above the kept 65,536: the ladder's entry stays whole, "
                  f"the pick only in the sweep's record, got {after} pick={got['record']['pick']}",
                  after == before and len(after) == 1 and after[0]["tight_ctx"] == 81920 and got["record"]["pick"] == 49152)
    with BenchRig(["sw-up:8b"]) as rig:
        got = _sweep(rig, "sw-up:8b", start=32768, memory=_mem(rig, at49 + 500 * MIB))
        rec, (entry, cap, tight) = got["record"], _fit(rig, "sw-up:8b")
        ctx.check(f"a smaller swept window with the headroom free is written as safe, the pick as tight, got {_ws(got)} "
                  f"pick={rec['pick']} cap={cap} tight={tight}",
                  _ws(got) == [32768, 49152, 65536] and rec["pick"] == 49152 and cap == 32768 == rec.get("safe")
                  and tight.get("tight_ctx") == 49152 and tight.get("tight_vram") == at49
                  and tight.get("gpu_total") == at49 + 500 * MIB)
        ctx.check(f"the pick's line, then one more short line, got {S.lines(rec)[-2:]}",
                  S.lines(rec)[-2].startswith("the pick: 49,152: ") and S.lines(rec)[-1] == SAFE_LINE + "32,768")
        from halo_harness.local_ollama_cli import measure
        said = measure(rig.host, "sw-up:8b")
        ctx.check(f"`halo local measure` says what it says for the same facts: safe fits, the pick tight, got "
                  f"{said.get('say')!r}", said.get("already") and said.get("max_full_gpu_ctx") == 32768
                  and "32k fits, 49k tight" in said["say"])
        from halo_harness.providers.ollama_hw import observed_floor
        srv = rec["server"]
        fl = observed_floor(rig.state, rig.host.url, "sw-up:8b", digest="sha256:sw-up-8b", learned_cap=cap,
                            room=24 * GIB, server=srv)
        ctx.check(f"the estimate floors at the safe window, never the tight pick, got {fl}", fl == (32768, "learned cap"))
        from halo_harness.providers.ollama_tune import plan_twin
        ctx.check("the twin made at the pick is the pick", plan_twin(rig.host, "sw-up:8b", 49152, state_dir=rig.state).window
                  == 49152)
    with BenchRig(["sw-short:8b"]) as rig:
        got = _sweep(rig, "sw-short:8b", start=32768, memory=lambda: None)
        entry, cap, tight = _fit(rig, "sw-short:8b")
        ctx.check(f"free memory unknown: a pick, no safe window written, got pick={got['record']['pick']} entry={entry} "
                  f"cap={cap}", got["record"]["pick"] == 40960 and not entry and cap is None
                  and got["record"].get("safe") is None)


@test
def test_halo_local_bench_sweep(ctx: Ctx):
    from halo_harness.local_bench_cli import cmd_bench
    with BenchRig(["sw-short:8b"]) as rig:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cmd_bench(["--host", "fake", "--sweep", "sw-short:8b", "--yes", "--loads", "2"])
        text = out.getvalue().splitlines()
        ctx.check(f"the cost line first (loads, what it unloads, what it writes), the windows, the pick, got {text}",
                  code == 0 and text[0].startswith("local: ~") and "at most 2 loads of sw-short:8b" in text[0]
                  and "puts it back" in text[0] and "nothing to the Ollama store" in text[0]
                  and text[1] == "sw-short:8b on fake:" and any(x.strip().startswith("the pick: ") for x in text))


@test
def test_a_sweep_under_an_unknown_digest_starts_a_new_record(ctx: Ctx):
    """After the review: when /api/tags gives no digest, a sweep kept under another digest is never reused (not for
    going on, not for 'swept already'): a new record is started."""
    with BenchRig(["sw-up:8b"]) as rig:
        first = _sweep(rig, "sw-up:8b", start=32768)
        ctx.check(f"the first sweep is done, got {_ws(first)}", first["record"].get("done"))
        for m in rig.mock.tags_response["models"]:
            m.pop("digest", None)
        got = _sweep(rig, "sw-up:8b", start=32768, max_loads=1)
        ctx.check(f"a new record, measured again, got {got.get('say')!r} {_ws(got)}", not got.get("already")
                  and not got.get("capped") and _ws(got) == [32768] and got["record"].get("digest") is None)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
