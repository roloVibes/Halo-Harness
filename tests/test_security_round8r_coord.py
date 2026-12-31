"""tests.test_security_round8r_coord -- 3.6.0.48, after the review of the join: four leftovers its fixers named
outside their own files.

1  halo_harness/redact.py's pattern for `scheme://user:password@` and ollama_steward/tuner.py's pattern for an
   address tried a scheme from every word start of a long run of letters, digits, `+`, `.` and `-` and read on to the
   run's end each time: a 100,000-character run of `a-` took seconds (the review's masks#0, found in mcp/errtext.py,
   was the same shape). Each run is now read once. What they hide does not get smaller.
2  `embeddings.base_url` pointing at a llama-server Halo started: since 3.6.0.48 such a server has a key, and the
   embeddings call sent none (401, so search fell back to no ranking without a word).
3  `halo local serve` through the managed start said nothing when a llama-server that does not know
   `--api-key-file` was started again with its key on the command line (`halo local server start` says it).
4  A `--mcp-config` value nested too deep to load raised RecursionError; it is a notice now, as a value that is not
   valid JSON is.

No model, no network beyond loopback, no real server.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, new_registry, print_results, run_all

test, TESTS = new_registry()

os.environ.setdefault("BRIDGE_TEST_HOME", tempfile.mkdtemp(prefix="halo-sec8rco-home-"))

_VARS = ("BRIDGE_TEST_HOME", "BRIDGE_STATE_DIR", "CLAUDE_CONFIG_DIR", "BRIDGE_TEST_NO_BACKGROUND_NET")

# a 10 times slower machine still meets it; before the change each call below took seconds on the PC of the round
BOUND_S = 4.0


class _Home:
    def __enter__(self):
        self._saved = {k: os.environ.get(k) for k in _VARS}
        for k in _VARS:
            os.environ.pop(k, None)
        self.root = Path(tempfile.mkdtemp(prefix="sec8rco-")).resolve()
        os.environ.update(BRIDGE_TEST_HOME=str(self.root), BRIDGE_TEST_NO_BACKGROUND_NET="1")
        self.state = self.root / ".halo"
        self.state.mkdir()
        return self

    def config(self, **cfg):
        (self.state / "config.json").write_text(json.dumps(cfg), encoding="utf-8")

    def __exit__(self, *exc):
        for k, v in self._saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


class _patched:
    def __init__(self, obj, name, value):
        self.obj, self.name, self.value = obj, name, value

    def __enter__(self):
        self.saved = getattr(self.obj, self.name)
        setattr(self.obj, self.name, self.value)
        return self

    def __exit__(self, *exc):
        setattr(self.obj, self.name, self.saved)


def _timed(fn, *args):
    t0 = time.perf_counter()
    out = fn(*args)
    return out, time.perf_counter() - t0


# ---- 1: the two patterns read a long run once -------------------------------------------------------------------

LONG_RUNS = ("a-" * 50000, "ab." * 30000, "x+" * 50000 + "://", "1-" * 50000 + "a", "a" * 100000,
             ("k-" * 2000 + " ") * 40)


@test
def test_1_the_url_credential_mask_reads_a_long_run_once(ctx: Ctx):
    from halo_harness import redact
    for run in LONG_RUNS:
        out, took = _timed(redact.sanitize_text, run)
        ctx.check(f"a run of {len(run)} characters ({run[:6]!r}...) is read in time: {took:.2f} s", took < BOUND_S)
        ctx.check(f"and comes back as it was ({run[:6]!r}...)", out == run)
    tail = "a-" * 50000 + "postgres://user:hunter2pass@db.example.com/x"
    out, took = _timed(redact.sanitize_text, tail)
    ctx.check(f"a credential after a long run is still hidden, in time ({took:.2f} s)",
              took < BOUND_S and "hunter2pass" not in out and out.endswith("<redacted>@db.example.com/x"))


@test
def test_1_the_url_credential_mask_hides_what_it_hid(ctx: Ctx):
    from halo_harness import redact
    same = {
        "postgres://user:hunter2pass@db.example.com/x": "postgres://<redacted>@db.example.com/x",
        "see redis://u:s3cretvalue@cache.example.com:6379 now": "see redis://<redacted>@cache.example.com:6379 now",
        "x-postgres://user:hunter2pass@h": "x-postgres://<redacted>@h",
        "git+https://bob:tok3nvalue@example.com/r.git": "git+https://<redacted>@example.com/r.git",
        "1.postgres://user:hunter2pass@h": "1.postgres://<redacted>@h",
        "(mongodb://user:hunter2pass@h)": "(mongodb://<redacted>@h)",
        "amqp://user:@h": "amqp://<redacted>@h",
    }
    for text, want in same.items():
        got = redact.sanitize_text(text)
        ctx.check(f"{text!r} -> {want!r}, got {got!r}", got == want)
    for text in ("see http://example.com/a/b now", "ftp://example.com/x", "a://b", "time 12:30:00", "C:/x/y:z@w",
                 "user:pass@host with no scheme"):
        got = redact.sanitize_text(text)
        ctx.check(f"{text!r} is left as it was, got {got!r}", got == text)
    # what the pattern missed before and hides now (a scheme after `_`, a digit or another letter)
    for text, want in {"db_postgres://user:hunter2pass@h": "db_postgres://<redacted>@h",
                       "1a://user:hunter2pass@h": "1a://<redacted>@h"}.items():
        got = redact.sanitize_text(text)
        ctx.check(f"{text!r} -> {want!r}, got {got!r}", got == want)


@test
def test_1_the_tuners_address_scrub_reads_a_long_run_once(ctx: Ctx):
    from halo_harness.ollama_steward import tuner
    for run in LONG_RUNS:
        out, took = _timed(tuner.scrub, run)
        ctx.check(f"a run of {len(run)} characters ({run[:6]!r}...) is read in time: {took:.2f} s", took < BOUND_S)
    for text, want in {"see http://gpu-box.example.com:11434/api now": "see <address> now",
                       "at https://example.com/x.": "at <address>",
                       "1.http://example.com/x y": "1.<address> y",
                       "(ws://example.com/s)": "(<address>"}.items():
        got = tuner.scrub(text)
        ctx.check(f"{text!r} -> {want!r}, got {got!r}", got == want)
    got = tuner.scrub("db_http://example.com/x y")
    ctx.check(f"an address after `_` is scrubbed too, got {got!r}", "example.com" not in got)


# ---- 2: embeddings at a llama-server Halo started ---------------------------------------------------------------

def _halo_row(h, port: int, key: str):
    from halo_harness.providers.local_runtime import save_registry
    kf = h.state / "local" / "servers" / f"llama-{port}.key"
    kf.parent.mkdir(parents=True, exist_ok=True)
    kf.write_text(key + "\n", encoding="utf-8")
    save_registry(h.state, [{"id": f"llama-{port}", "kind": "llama-server", "runtime": "llama-server",
                             "model": "Tiny-Embed-Q4_K_M", "pid": os.getpid(), "port": port, "halo": True,
                             "base_url": f"http://127.0.0.1:{port}/v1", "ready": True, "key_file": str(kf)}])


@test
def test_2_embeddings_at_a_server_halo_started_send_its_key(ctx: Ctx):
    from halo_harness.providers import embeddings as E
    seen = []

    def fake_post(url, payload, headers, timeout):
        seen.append((url, dict(headers)))
        return {"data": [{"embedding": [0.0, 1.0]}]}

    key = "k" + "e" * 30
    with _Home() as h, _patched(E, "_post_json", fake_post):
        _halo_row(h, 18099, key)
        h.config(embeddings={"enabled": True, "model": "tiny-embed", "base_url": "http://127.0.0.1:18099"})
        got = E.embed_texts(["x"])
        ctx.check(f"the call was made and answered, got {got}", got == [[0.0, 1.0]])
        auth = (seen[-1][1] if seen else {}).get("Authorization")
        ctx.check("the key of the server Halo started on that port is sent", auth == f"Bearer {key}")

        seen.clear()
        h.config(embeddings={"enabled": True, "model": "tiny-embed", "base_url": "http://127.0.0.1:18099",
                             "api_key": "mine-" + "z" * 20})
        E.embed_texts(["x"])
        auth = (seen[-1][1] if seen else {}).get("Authorization")
        ctx.check("a key the person configured is the one sent", auth == "Bearer mine-" + "z" * 20)

        for other in ("http://127.0.0.1:18100", "http://192.0.2.7:18099", "http://example.com:18099",
                      "http://127.0.0.1.example.com:18099"):
            seen.clear()
            h.config(embeddings={"enabled": True, "model": "tiny-embed", "base_url": other})
            E.embed_texts(["x"])
            headers = seen[-1][1] if seen else {"none": "no call"}
            ctx.check(f"no key goes to {other}: {sorted(headers)}", "Authorization" not in headers and seen)


# ---- 3: the managed start says when the key is on the command line ----------------------------------------------

@test
def test_3_halo_local_serve_says_when_the_key_is_on_the_command_line(ctx: Ctx):
    from halo_harness.providers import local_fit as LF
    from halo_harness.providers import local_runtime as LR
    from halo_harness.providers import local_use as LU
    from halo_harness.providers.local_fit import FileFitResult
    from halo_harness.providers.local_server import KEY_ARGV

    def fit(path, *, fmt, hw_runner=None):
        return FileFitResult(model_info={}, trained_context=4096, quant_name=None, weight_bytes=1000, fit_estimate=4096)

    def start_with(cmdline):
        def start(**kw):
            return LR.ManagedServer(model=kw["model"], runtime=kw["runtime"], pid=os.getpid(), port=18101,
                                    base_url="http://127.0.0.1:18101/v1", started="now", keep=False,
                                    cmdline=list(cmdline)), None
        return start

    with _Home() as h:
        gguf = h.root / "models" / "Tiny-1B-Q4_K_M.gguf"
        gguf.parent.mkdir()
        gguf.write_bytes(b"GGUF" + b"\0" * 64)
        binary = lambda **kw: (["llama-server"], [])  # noqa: E731
        for cmdline, said in ((["llama-server", "-m", str(gguf), "--api-key", "***"], True),
                              (["llama-server", "-m", str(gguf), "--api-key-file", "k.key"], False),
                              (["llama-server", "-m", str(gguf)], False)):
            with _patched(LU, "ensure_llama_server_binary", binary), _patched(LF, "fit_result_for_path", fit), \
                    _patched(LR, "start_managed_server", start_with(cmdline)):
                ok, lines = LU.serve_local_model(str(gguf), state_dir=h.state)
            ctx.check(f"the serve line is there for {cmdline[3:]}: {lines}", ok and any("Serving" in x for x in lines))
            ctx.check(f"the key-on-the-command-line sentence is {'said' if said else 'not said'} for {cmdline[3:]}",
                      (KEY_ARGV in lines) is said)
            ctx.check("no line holds a key", not any("k.key" in x or "***" in x for x in lines))


# ---- 4: a --mcp-config value nested too deep --------------------------------------------------------------------

@test
def test_4_a_mcp_config_value_nested_too_deep_is_a_notice(ctx: Ctx):
    from halo_harness.mcp import manager as M
    with _Home() as h:
        deep = '{"mcpServers": {"s": {"command": "x", "args": ' + "[" * 200000 + "]" * 200000 + "}}}"
        try:
            servers, notice = M._load_mcp_config_arg(deep, h.root)
            raised = None
        except RecursionError as e:  # the fault
            servers, notice, raised = None, None, e
        ctx.check(f"an inline value nested too deep raises nothing, got {type(raised).__name__ if raised else 'no error'}",
                  raised is None)
        ctx.check(f"it names no server and is said: {str(notice)[:80]!r}",
                  servers == {} and isinstance(notice, str) and "--mcp-config" in notice and "nested too deep" in notice)
        ctx.check("the notice does not repeat the value", notice is None or len(notice) < 400)
        f = h.root / "deep.json"
        f.write_text(deep, encoding="utf-8")
        try:
            servers, notice = M._load_mcp_config_arg(str(f), h.root)
            raised = None
        except RecursionError as e:
            servers, notice, raised = None, None, e
        ctx.check("a file nested too deep raises nothing", raised is None)
        ctx.check(f"and is said: {str(notice)[:80]!r}", servers == {} and isinstance(notice, str) and "nested too deep" in notice)
        ok, notice = M._load_mcp_config_arg('{"mcpServers": {"s": {"command": "x"}}}', h.root)
        ctx.check(f"an ordinary value still loads, got {ok!r} {notice!r}", ok == {"s": {"command": "x"}} and notice is None)
        # the pre-release reading: the command line's own check of the flag runs before that loader, and raised
        from argparse import Namespace
        from halo_harness import cli as C
        for flag in ("--mcp-config", "--settings", "--agents"):
            for how, spec in (("inline", deep), ("a file", str(f))):
                try:
                    line, raised = C._json_or_file_problem(flag, spec, h.root), None
                except RecursionError as e:  # the fault
                    line, raised = "", e
                ctx.check(f"{flag}, {how}: the flag's check says it in one line, got "
                          f"{type(raised).__name__ if raised else line[:90]!r}",
                          raised is None and line.startswith(flag + ": ") and line.endswith("not valid JSON (nested too deep)")
                          and len(line) < 200)
        args = Namespace(cwd=None, settings=None, mcp_config=[str(f)], agents=None)
        ctx.check(f"the whole flag check names it, got {C._flag_file_problem(args)[:90]!r}",
                  C._flag_file_problem(args).endswith("not valid JSON (nested too deep)"))
        ctx.check("an ordinary value has no problem", C._json_or_file_problem("--mcp-config", '{"mcpServers": {}}', h.root) == "")


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
