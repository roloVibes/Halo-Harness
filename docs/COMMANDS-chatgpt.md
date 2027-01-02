# Commands: halo chatgpt

Read this when you sign in with your ChatGPT plan to use OpenAI's models without an API key, check whether you are signed in, or sign out again.

`halo chatgpt` (3.6.0.51) is the sign-in for OpenAI's models on your ChatGPT plan: `chatgpt:<model>`, with no API
key. Use counts toward your plan's allowance. Part of [Commands](COMMANDS.md), which lists every part; what the
program is, what Halo sends and stores, and the terms' conditions are in
[MODELS-openai-codex.md](MODELS-openai-codex.md#sign-in-with-chatgpt). Exit codes: 0 done, 1 could not (one line on
stderr saying what went wrong and the next step), 2 usage.

`halo chatgpt` with no verb is `halo chatgpt status`.

## `halo chatgpt signin`

```sh
halo chatgpt signin
```

Opens OpenAI's sign-in page in your browser and prints its address too. You sign in and allow plan use on OpenAI's
page. Halo listens once on `127.0.0.1` (port 1455, or any free port when that one is taken) and waits up to 5
minutes. It then checks the answer, keeps the refresh token in the env file as `HALO_SECRET_CHATGPT_REFRESH`, and
reads your plan's model list. With no browser here (SSH, no display), open the printed address in a browser that
reaches this machine's `127.0.0.1`.

`--device` is not offered: OpenAI documents no code-to-type sign-in for this program. It prints that and exits 2.

## `halo chatgpt signout`

```sh
halo chatgpt signout [--forget]
```

Revokes the sign-in at OpenAI, removes `HALO_SECRET_CHATGPT_REFRESH` from the env file and forgets the access token.
It ends the sign-in in every Halo running on this home, a Studio or a session that was already open too: each reads
the env file at its next call and drops the access token it still holds. It keeps this Halo home's host id and the
client id OpenAI issued, for a later sign-in. `--forget` drops the client id too, so the next sign-in registers again
(for another ChatGPT account). When OpenAI does not confirm the revocation, it says so: disconnect Halo Harness in
ChatGPT's settings to be sure.

## `halo chatgpt status`

```sh
halo chatgpt status [--json]
```

With no network call: signed in or not (with the next step), since when, your plan's models as `chatgpt:<model>`,
and the last problem when there was one. `--json` gives the same facts as JSON. Never a token.

```sh
halo chatgpt signin
halo -p "hello" --model chatgpt:<a model from the list>
halo chatgpt signout
```
