"""halo_harness.redact -- the ONE shared secret redactor (2.0.1 W3a: "one
redactor shared with export_cli"). Moved here, out of `export_cli.py`,
which now just imports these same names back (so every existing `from
halo_harness.export_cli import sanitize_text/sanitize_node/_SECRET_ENV_
NAMES/...` keeps working unchanged) -- `halo_harness.bugreport` is the
other, newer caller, which also layers two bugreport-specific extras on
top via `redact_for_bugreport` below (a bugreport's surface -- env values,
config.json, routes.json, raw log lines -- is far wider than one session's
own JSONL, so it gets a stronger, best-effort-paranoid pass).

Best-effort redaction only (a convenience for safely sharing a transcript/
report, never a security boundary): well-known secret-shaped tokens, plus
NAME=value for a short list of well-known secret env var names as they'd
appear in a Bash `env`/`printenv` tool_result the model actually ran, OR
`"NAME": "value"` as they'd appear in a Read of settings.json's own `env`
block.
"""

from __future__ import annotations

import json
import re

# H9 whole-tree review finding 4: fixed here (all verified missing
# before): OpenRouter's own `sk-or-v1-...` shape (the old bare `sk-
# [A-Za-z0-9]{16,}` pattern stops at the second `-`, 2 alnum chars short of
# its 16-char minimum); `sk-proj-...`; a QUOTED assignment, either literally
# quoted (`export KEY="value"`, read straight off disk/a live transcript) or
# JSON-escaped-quoted (`export KEY=\"value\"`, the shape that same literal
# text takes once `sanitize_node` below has round-tripped the whole node
# through `json.dumps` -- the old `[^\s"\\]+` value class excludes `\` and
# `"` outright, so it can't even START matching a value that begins with
# either); a JSON key form (`"OPENROUTER_API_KEY": "value"`, no `=` at all);
# and name-based redaction for ANY `*_API_KEY`/`*TOKEN*`/`*SECRET*`-shaped
# name, not just this fixed list (which is kept for names that don't fit
# that shape, e.g. AWS's own `_ACCESS_KEY_ID`/`_HOST`).
_SECRET_ENV_NAMES = (
    "OPENROUTER_API_KEY", "DATABRICKS_TOKEN", "DATABRICKS_HOST", "ANTHROPIC_API_KEY",
    "OPENAI_API_KEY", "GITHUB_TOKEN", "GH_TOKEN", "AWS_SECRET_ACCESS_KEY", "AWS_ACCESS_KEY_ID",
    "AWS_SESSION_TOKEN", "NPM_TOKEN", "OPENROUTER_MANAGEMENT_KEY",
    # Halo 2.0.4 round 2: the inference key matches `_GENERIC_SECRET_NAME`
    # already (ends in `_API_KEY`); the provisioning key does NOT (no
    # API_KEY/TOKEN/SECRET substring at all) -- listed explicitly so
    # `NAME=value`/`"NAME": "value"` redaction catches it by name too, not
    # only the bare `xpl_...` token-shape pattern in `_TOKEN_PATTERNS`.
    "EXPLABS_API_KEY", "EXPLABS_PROVISIONING_KEY",
    "HALO_SECRET_CHATGPT_REFRESH",  # 3.6.0.51: the ChatGPT sign-in's refresh token (providers/chatgpt_tokens.py)
)
# Any identifier containing API_KEY/TOKEN/SECRET/PASSWORD anywhere in its
# name (a generic catch-all for names this list doesn't happen to
# enumerate, e.g. a plugin's own `SLACK_BOT_TOKEN` or `MY_SERVICE_SECRET`)
# -- deliberately a substring match (a wildcard-shaped name check, not a
# strict identifier segmentation), since over-redacting a rare false
# positive is the safe failure mode for a "best-effort, share this
# transcript safely" tool.
_GENERIC_SECRET_NAME = r"[A-Z0-9_]*(?:API_KEY|APIKEY|TOKEN|SECRET|PASSWORD|PASSWD)[A-Z0-9_]*"
# 2.0.10 round 3 (finding 17): a PIN / *_PIN / PIN_* name too (`PIN=123456`).
_PIN_NAME = r"(?:[A-Z0-9_]*_)?PIN(?:_[A-Z0-9_]*)?"
_NAME_ALT = "|".join(re.escape(n) for n in _SECRET_ENV_NAMES) + "|" + _GENERIC_SECRET_NAME + "|" + _PIN_NAME
# A literal `"`/`'` OR a JSON-escaped `\"` (one optional backslash then a
# quote) -- matches a value's opening/closing quote whether this text is
# raw (a live transcript, a Read of a real file), already JSON-string-
# encoded (`sanitize_node`'s own `json.dumps` round trip below), or a
# Python dict's own `repr()` (single-quoted -- e.g. a `log.debug("...%r",
# entry)` call landing in bridge.log: `{'name': 'default', 'api_key':
# '...'}`). Halo 2.0.3 fix pass C-1 (review finding 17): single quotes
# added -- before this fix a bugreport's "Last 50 bridge.log line(s)"
# section kept a secret verbatim whenever it reached the log via `%r` of
# a whole dict rather than a JSON `"key": "value"` shape.
_Q = r'\\?[\'"]'
# Named groups so the replacement function can put back EXACTLY the quote
# characters (if any) it actually matched around the name and the value --
# `lead_q`/`mid_q` are the key form's own opening/closing quotes
# (`"OPENROUTER_API_KEY":`/`'api_key':`), `open_q`/`close_q` are the
# value's. Dropping a quote that was structural JSON/shell/repr syntax
# (rather than part of the secret itself) would corrupt that syntax;
# preserving each one exactly as matched -- while replacing only what was
# BETWEEN them -- can't.
# 2.0.10 round 3 (finding 17): `lead_q`/`mid_q` accept a JSON-escaped quote
# too (`\"NAME\": \"v\"`, the shape a pair has once its node was JSON-dumped),
# and a value may contain a backslash (a backslash plus any non-space,
# non-quote char is consumed as one unit, so a trailing `\"` delimiter is
# never eaten and the match stays linear).
_ENV_ASSIGN_RE = re.compile(
    r'(?P<lead_q>\\?[\'"])?\b(?P<name>' + _NAME_ALT + r')(?P<mid_q>\\?[\'"])?\s*(?P<sep>[:=])\s*'
    r'(?P<open_q>' + _Q + r')?(?P<value>(?:[^\s"\'\\]|\\[^\s"\'])+)(?P<close_q>' + _Q + r')?',
    re.IGNORECASE,  # `"api_key": "..."`/`token=...` must redact regardless
                     # of case -- the shape (name immediately followed by
                     # `:`/`=` then a value) is what makes this safe from
                     # false positives on ordinary lowercase prose ("this
                     # token was issued yesterday" has no `:`/`=` right
                     # after "token", so it never matches at all).
)
# vibes/review.md finding 16: a QUOTED value with spaces used to leak its
# tail -- the value class above stops at the first whitespace, so
# `"MY_API_KEY": "hunter two seeks"` redacted just `hunter` and left
# ` two seeks"` sitting there. These two patterns consume the WHOLE quoted
# value (spaces included) and must run BEFORE _ENV_ASSIGN_RE, which then
# only mops up unquoted/simple shapes. Two SEPARATE patterns (double/single
# quoted), each excluding only ITS OWN delimiter (and backslash) from the
# value class: a joint `[^'"]` class would let an apostrophe terminate a
# "-quoted value, and a shared escape arm (`\\.`) would let the value EAT
# its own closing `\"` delimiter and swallow everything up to the next
# quote in the text -- including unrelated JSON fields (`"a": "x", "b":
# "y"` became `"a": "<redacted>"` with b's key AND value gone). An
# apostrophe inside a double-quoted value (the common prose case) stays
# intact: `[^"\\]` does not exclude `'`.
_ENV_ASSIGN_QUOTED_DQ_RE = re.compile(
    r'(?P<lead_q>\\?[\'"])?\b(?P<name>' + _NAME_ALT + r')(?P<mid_q>\\?[\'"])?\s*(?P<sep>[:=])\s*'
    r'(?P<open_q>\\?")(?P<value>(?:[^"\\]|\\[^"])*)(?P<close_q>\\?")',
    re.IGNORECASE,
)
_ENV_ASSIGN_QUOTED_SQ_RE = re.compile(
    r'(?P<lead_q>\\?[\'"])?\b(?P<name>' + _NAME_ALT + r')(?P<mid_q>\\?[\'"])?\s*(?P<sep>[:=])\s*'
    r"(?P<open_q>\\?')(?P<value>(?:[^'\\]|\\[^'])*)(?P<close_q>\\?')",
    re.IGNORECASE,
)
# A bare JSON number / true / false / null is never a secret, and
# redacting it CORRUPTS the JSON (`"input_tokens": 12` ->
# `"input_tokens": <redacted>` is invalid JSON, which made sanitize_node
# drop the whole node -- every assistant message carrying usage stats was
# silently omitted from `--sanitize` exports). Numbers with a unit suffix
# (`12s`, `4096px`) are still redacted when the name matched; the pure
# count shape is the only exclusion.
_NOT_A_SECRET_VALUE_RE = re.compile(r'^(?:-?\d+(?:\.\d+)?|true|false|null)$', re.IGNORECASE)


def _redact_env_assign(m: "re.Match") -> str:
    # rstrip trailing structural punctuation: the unquoted value class
    # happily consumes it (`"input_tokens": 12,` -> value `12,`, and the
    # LAST field in a JSON object -> value `4096}`), which would otherwise
    # defeat the numeric guard below.
    raw_value = (m.group('value') or '').rstrip(',;)}]')
    if raw_value.startswith('<redacted>'):
        return m.group(0)  # already redacted (a second pass over the same text)
    if raw_value[:1] in ('{', '[') and m.group('sep') == ':' and not m.group('open_q'):
        # a JSON object/array under a secret-named key (an MCP tool schema's
        # `password` property, a `tokens` list): redacting its opening bytes
        # leaves the JSON unparseable and `sanitize_node` drops the node.
        return m.group(0)
    tail = (m.group('value') or '')[len(raw_value):] if not m.group('close_q') else ''
    open_q, close_q = m.group('open_q') or '', m.group('close_q') or ''
    if _NOT_A_SECRET_VALUE_RE.match(raw_value):
        # a count/bool/null -- redacting it breaks JSON for nothing. Except a
        # number under a name that is a secret by itself (`PIN=123456`,
        # `"api_key": 123456`): that one goes, and a bare JSON number is
        # replaced by a quoted placeholder so the JSON stays valid.
        if raw_value.lower() in ('true', 'false', 'null') or not _is_strong_secret_name(m.group('name')):
            return m.group(0)
        if not open_q and m.group('sep') == ':' and m.group('mid_q'):
            open_q = close_q = m.group('mid_q')
    # structural punctuation the unquoted value class swallowed (`12,` / `4096}`)
    # goes back after the placeholder, so a bare JSON number that was replaced
    # keeps its separator and the JSON stays valid.
    return (f"{m.group('lead_q') or ''}{m.group('name')}{m.group('mid_q') or ''}{m.group('sep')}"
            f"{open_q}<redacted>{close_q}{tail}")


_STRONG_NAME_RE = re.compile(r'API_?KEY|SECRET|PASSWORD|PASSWD|(?:^|_)PIN(?:_|$)', re.IGNORECASE)
_EXPLICIT_NAMES_UPPER = frozenset(n.upper() for n in _SECRET_ENV_NAMES)


def _is_strong_secret_name(name: str) -> bool:
    """A name whose NUMERIC value is still a secret (a PIN, a password, an
    API key), as opposed to a `*_tokens` count (`input_tokens: 12`)."""
    return name.upper() in _EXPLICIT_NAMES_UPPER or bool(_STRONG_NAME_RE.search(name))


_TOKEN_PATTERNS = (
    re.compile(r"sk-ant-[A-Za-z0-9\-_]{16,}"),
    re.compile(r"sk-or-v1-[A-Za-z0-9]{16,}"),
    re.compile(r"sk-proj-[A-Za-z0-9\-_]{16,}"),
    re.compile(r"sk_live_[A-Za-z0-9\-_]{16,}"),
    re.compile(r"sk-[A-Za-z0-9]{16,}"),
    re.compile(r"ghp_[A-Za-z0-9]{20,}"),
    re.compile(r"gho_[A-Za-z0-9]{20,}"),
    # vibes/review.md finding 16: the GitHub server-to-server OAuth shape
    # (`ghs_`), used by GitHub App installations -- same family as
    # ghp_/gho_ above, same 20+ alnum body.
    re.compile(r"ghs_[A-Za-z0-9]{20,}"),
    re.compile(r"github_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"dapi[a-f0-9]{20,}"),  # Databricks personal access token shape
    re.compile(r"AKIA[A-Z0-9]{12,}"),  # AWS access key id shape
    # vibes/review.md finding 16: Slack bot/user tokens (`xoxb-`/`xoxp-`)
    # and Google API keys (`AIza...`, always 35 chars) -- none of the
    # above shapes catch them, and a webhook/token pasted into a
    # transcript or config excerpt went out verbatim.
    re.compile(r"xox[bp]-[A-Za-z0-9\-]{10,}"),
    re.compile(r"AIza[0-9A-Za-z\-_]{30,}"),
    # Halo 2.0.3 fix pass C-1 (review finding 17): Hugging Face's own
    # token shape (`hf_` + ~34 alnum chars) and Experiential Labs'
    # (`xpl_` + 40 lowercase hex chars, docs/harness/EXPERIENTIAL-
    # RESEARCH.md) -- neither had a bare-token pattern here before, so
    # one pasted outside any `NAME=value`/`"name": "value"` shape (e.g.
    # mid-sentence in a tool result, or a bare value on its own log line)
    # went unredacted by every caller of `sanitize_text`/`redact_for_
    # bugreport` (and the privacy scan's own key-shaped-fragment check,
    # which reuses `_TOKEN_PATTERNS` directly).
    re.compile(r"hf_[A-Za-z0-9]{30,}"),
    re.compile(r"xpl_[a-f0-9]{30,}"),
)
_BEARER_RE = re.compile(r"(Bearer\s+)([A-Za-z0-9\-_.]{16,})", re.IGNORECASE)
# vibes/review.md finding 16: the `Authorization: Token ...` (GitHub/gitea
# style) and `Authorization: Basic ...` header forms -- Bearer was the
# only scheme covered, and `X-Api-Key: value` / `x-api-key: value` had no
# pattern at all.
_AUTH_HEADER_RE = re.compile(
    r'(?i)\b((?:authorization|x-api-key|api-key)\\?[\'"]?\s*:\s*\\?[\'"]?)'
    r'(?:(?:bearer|token|basic)\s+)?[A-Za-z0-9\-_.=+/]{8,}')
# Cookie-style headers: the value is a `name=value; name2=value2` list, so it
# runs to the end of the line (or the closing quote of a JSON/repr string).
_COOKIE_HEADER_RE = re.compile(
    r'(?i)\b((?:set-cookie|cookie|proxy-authorization|private-token)\\?[\'"]?[ \t]*:[ \t]*\\?[\'"]?)'
    r'(?!<redacted>)[^\s"\'\\][^\r\n"\'\\]{2,}')
# URL credentials (`postgres://user:password@host/...` -- also mysql,
# redis, mongodb, amqp, ftp): the user:password pair goes, the scheme and
# host stay (the host is what a bugreport actually needs).
# 3.6.0.48 (review): the scheme is read from the start of its run of scheme characters (any digits, `+`, `.`, `-`
# before its first letter stay in the text), so a long run with no `://` is read once, not from every word start in
# it to its end (a 100,000-character run of `a-` took seconds).
_URL_CRED_RE = re.compile(
    r'(?P<scheme>(?<![A-Za-z0-9+.\-])[0-9+.\-]*[A-Za-z][A-Za-z0-9+.\-]*://)'
    r'(?P<user>[^\s\'"/:@]+):(?P<pass>[^\s\'"/@]*)@')
# Slack incoming-webhook URLs carry three unguessable path segments --
# the whole path is the secret.
_SLACK_WEBHOOK_RE = re.compile(r'\bhttps://hooks\.slack\.com/services/[A-Za-z0-9/_+]+')
# A PEM private key block (RSA/EC/OpenSSH/PKCS8...): the whole body goes.
# The second alternative catches a TRUNCATED block (BEGIN with no END --
# e.g. the head of a key file excerpted into a log) so at least its base64
# body is consumed. Must run before the bare token patterns chew the body.
_PEM_KEY_RE = re.compile(
    r'-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----'
    r'|-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[A-Za-z0-9+/=\s]{40,}')

# 2.0.1 W3a (halo bugreport): a bugreport's surface is far wider than one
# session's own JSONL (env values, config.json, routes.json, cached catalog
# JSON, raw bridge.log lines) -- a long hex or base64(-ish) run is the
# generic shape MOST real secrets this module's own named/prefixed patterns
# above don't happen to catch still have in common. Never applied to plain
# `export`/`/export` (a 32+ char hex git commit hash, a UUID with dashes
# stripped, ... would false-positive constantly in an ordinary transcript);
# `redact_for_bugreport` below is the only caller.
_HEX_RUN_RE = re.compile(r"\b[0-9a-fA-F]{32,}\b")
_BASE64_RUN_RE = re.compile(r"\b[A-Za-z0-9+/]{40,}={0,2}\b")

# 3.6.0.48 (C1): one display rule for "this value looks random" -- a path segment of an address, an argument (or
# the part after its first `=`). A display mask refuses nothing, so it may be broad: it also hides a UUID or a
# commit id. Package names, paths, ports and versions stay shown: a name of lower case words, digits and `-`, `_`,
# `.` (`server-postgres-v2.1.0`, a model's dated name) does not look random at any length.
_RANDOM_WORD_RE = re.compile(r"[A-Za-z0-9_.+=~-]{20,}")
_UUID_RE = re.compile(r"(?<![0-9A-Za-z])[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
                      r"(?![0-9A-Za-z])")


def looks_random(value: object) -> bool:
    """True when `value` is (a) 20 or more characters of `[A-Za-z0-9_.+=~-]` (so none of `/ \\ : @`) that hold a
    lower case letter, an upper case letter AND a digit; or (b) holds a UUID, a hex run of 32 or more or a base64
    run of 40 or more (the two shapes `redact_for_bugreport` hides; a base64 run counts only when it holds a lower
    case letter, an upper case letter and a digit, so that a long plain path such as
    `/usr/local/lib/node_modules/server/dist` stays shown). A key made only of lower case letters, digits and
    `-`, `_`, `.` that is none of the shapes in (b) is NOT caught: such a value cannot be told from a package's or a
    model's name. Never raises."""
    if not isinstance(value, str) or len(value) < 20:
        return False
    if _RANDOM_WORD_RE.fullmatch(value) and any(c.islower() for c in value) and any(c.isupper() for c in value) \
            and any(c.isdigit() for c in value):
        return True
    if _UUID_RE.search(value) or _HEX_RUN_RE.search(value):
        return True
    return any(any(c.islower() for c in r) and any(c.isupper() for c in r) and any(c.isdigit() for c in r)
               for r in (m.group(0) for m in _BASE64_RUN_RE.finditer(value)))


def sanitize_text(text: str) -> str:
    """Redact every recognized secret shape in `text` -- shell `export
    NAME=value` (quoted or not), a JSON `"NAME": "value"` field (settings.
    json's own `env` block shape), a Bearer header, and bare secret-shaped
    tokens (sk-or-v1-/sk-ant-/sk-proj-/ghp_/dapi/AKIA...). Order matters:
    the env-assignment and Bearer-header forms are more specific than the
    bare token patterns, so they run first -- and among the bare token
    patterns, hyphenated prefixes (`sk-ant-`/`sk-or-v1-`/`sk-proj-`) run
    before the generic `sk-...` pattern, which would otherwise partially
    consume just the `sk-` + first short alnum run and leave the rest of a
    hyphenated key (which `sk-[A-Za-z0-9]{16,}` alone can never match, since
    `-` isn't in that class) sitting right there, unredacted, next to a
    stray already-redacted fragment."""
    text = _PEM_KEY_RE.sub("<redacted PEM key>", text)
    text = _ENV_ASSIGN_QUOTED_DQ_RE.sub(_redact_env_assign, text)
    text = _ENV_ASSIGN_QUOTED_SQ_RE.sub(_redact_env_assign, text)
    text = _ENV_ASSIGN_RE.sub(_redact_env_assign, text)
    text = _AUTH_HEADER_RE.sub(lambda m: f"{m.group(1)}<redacted>", text)
    text = _COOKIE_HEADER_RE.sub(lambda m: f"{m.group(1)}<redacted>", text)
    text = _BEARER_RE.sub(lambda m: f"{m.group(1)}<redacted>", text)
    text = _URL_CRED_RE.sub(lambda m: f"{m.group('scheme')}<redacted>@", text)
    text = _SLACK_WEBHOOK_RE.sub("https://hooks.slack.com/services/<redacted>", text)
    for pat in _TOKEN_PATTERNS:
        text = pat.sub("<redacted>", text)
    return text


def _sanitize_leaves(obj):
    if isinstance(obj, str):
        return sanitize_text(obj)
    if isinstance(obj, list):
        return [_sanitize_leaves(v) for v in obj]
    if isinstance(obj, dict):
        return {k: _sanitize_leaves(v) for k, v in obj.items()}
    return obj


def sanitize_node(node: dict) -> dict:
    """Sanitize one JSONL log node by round-tripping it through JSON text --
    the simplest way to catch a secret wherever it's nested (a tool_result's
    content list, an assistant text block, an environment snapshot, ...)
    without hand-enumerating every possible node shape. If the sanitized
    text somehow isn't valid JSON any more (a redaction pattern landing
    somewhere it corrupted the structure), this returns a placeholder
    naming the node's own `type`/`role` rather than the ORIGINAL node --
    silently falling back to the unsanitized text would defeat the entire
    point of asking for `--sanitize` in the first place."""
    # 2.0.10 round 3 (finding 17): redact every string leaf as plain text
    # FIRST (no JSON escaping in the way: `"NAME": "value"` pairs quoted
    # inside a tool result, values with a backslash or a quote), then the
    # JSON text for secrets that sit in the structure itself.
    try:
        blob = json.dumps(_sanitize_leaves(node), ensure_ascii=False)
    except (TypeError, ValueError):
        return {"type": node.get("type", "?"), "_sanitize_error": "could not serialize this node"}
    cleaned = sanitize_text(blob)
    try:
        return json.loads(cleaned)
    except ValueError:
        return {"type": node.get("type", "?"), "_sanitize_error": "redaction produced invalid JSON; node omitted"}


def redact_for_bugreport(text: str, *, known_secret_values: "tuple | None" = None) -> str:
    """`halo bugreport`/`/bugreport`'s own stronger pass, layered on top of
    `sanitize_text`: every line of a bugreport passes through this. Adds,
    on top of everything `sanitize_text` already catches:
      - a long hex or base64(-ish) run (32+ hex chars, 40+ base64 chars) --
        the generic shape most real API keys/tokens have in common even
        when they don't match one of this module's named prefixes;
      - `known_secret_values` -- the ACTUAL current value of every secret
        env var this process can see (`_SECRET_ENV_NAMES` plus the generic
        API_KEY/TOKEN/SECRET-shaped name match, collected by the caller),
        each one replaced VERBATIM wherever it appears, byte for byte,
        regardless of shape -- a key that happens not to match any pattern
        above (a short/unusually-shaped one, a plain pre-shared password
        used as a `--settings` env value, ...) is still caught this way,
        since the caller already knows exactly what it looks like."""
    # 3.4.1.2 (PACKS-5): the one redaction a replay, an export and a report card get too, in its strict form
    from halo_harness.privacy_redact import redact
    return redact(text, strict=True, known=known_secret_values)
