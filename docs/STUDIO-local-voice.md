# Studio: Local -> Voice

Read this when you talk to a Halo session from Studio with your browser's microphone, dictate into Session's Prompt box, start or stop the speech servers, download a speech model, turn a session's voice loop on or off, or read the last turns' latency cards.

Part of [Halo Studio](STUDIO.md), which lists every part. The other Local pages are in
[STUDIO-local.md](STUDIO-local.md); the voice loop, its latency card and the speech servers are in
[VOICE.md](VOICE.md).

## The Voice page (3.3.9.0 R3)

Local's tenth page. It reads its view when it opens and every 15 seconds while it shows; nothing starts, downloads
or records on a page load. Its first line is the glasses note: no phone app ships with Halo -- the halo host's voice
door is the contract a phone app talks to ([VOICE-glasses.md](VOICE-glasses.md)), the app is yours to build. Then
four blocks.

### Talk

**Talk** is this browser's microphone into a Halo session -- the same turn the terminal's voice loop makes, with no
PortAudio, no extra and no device on the client: the easiest way to talk to Halo from the Mac or from Kali.

- **The session.** A select of this machine's running sessions (Session's chosen one first). Beside it the session's
  own voice loop: **Voice on** / **Voice off** and **Push-to-talk** send `/voice on | off | ptt` through its control
  socket -- that loop uses the microphone of the machine the session runs on, not this browser's.
- **What it does and costs, said first.** The button's title says it, and the first press shows it before anything
  happens: the browser asks for the microphone (once, its own prompt), records until the next press (up to 30 s),
  sends it to the speech-to-text server, puts the transcript to the session exactly as typed text, and plays the
  reply's audio here; the speech servers it starts (each with its cost line: device, memory, about how many seconds to
  load) or that they are running; a local turn costs time, not dollars. **Start talking** begins; **Cancel** closes it.
- **Press, speak, press again.** After the first confirmation a press records (the button reads **Send**) and the
  next press sends: press-then-press, like the TUI's push-to-talk (a page could hold a key, but one way for both keeps
  them the same).
- **The turn.** The utterance goes as 16-bit mono PCM at the browser's rate (the server resamples it to the 16 kHz
  the stt hears) to `POST local/voice/talk`; the turn runs on Studio's side (`voice/turn.py`: the stt server, the
  session's control socket, the sentence aggregator, the tts server), and its `talk` frames come back over the live
  feed: `you said: ...`, the reply's audio played as it arrives (one audio buffer per piece, back to back, the first
  sentence while the model writes the second), the reply's text, its latency card's line. The audio element under it
  (the sink) holds the whole reply as a WAV to play again. A speech server Talk started keeps running for the next
  turn (Stop it below).

What the browser needs: a page on `127.0.0.1` or `localhost` (a secure context: `getUserMedia` is offered only
there, and Studio is served there; over SSH forward the port as `halo studio` says), the microphone permission, and
Web Audio. A browser that gives no microphone says so beside the button.

### Dictation

**Dictation** (3.6.0.51) is voice to text into Session's Prompt box. What you say is put into the box as text, at the
caret. Nothing is sent: you read it, change it if you like, and press **Send** yourself. Talk and the terminal's
voice loop send what they hear; dictation never does.

The block's picks save themselves the moment you pick them (no Apply button), as `halo config set` does:

- **Dictation in the prompt box.** The switch (`voice.dictation`, off by default). On, a **Dictate** button stands
  under the Prompt box (so the box keeps its width beside **Send**), and `Ctrl+Space` works in Session. Off, the
  button is not drawn.
- **The speech model.** `voice.stt_model`, picked from the catalog. Each model says whether it is on this machine and
  its size on the graphics card and on the processor. When the model is not on this machine, or the voice extra is not
  installed, the block says exactly that: the extra's install line, or **Download** with the size line and the folder
  first (the catalog's own download; nothing downloads until you confirm).
- **Where it runs.** `voice.device`: auto, the processor, or the graphics card. Auto puts the speech model on the
  graphics card only when it fits beside what is loaded there at that moment (a session's local model counts: what
  Ollama has loaded is read right then, and so is a speech server already on the card; where the card's own reading
  of its free memory is there, the smaller of the two counts, so other programs on the card count too); otherwise it
  runs on the processor. When neither Ollama nor the card can be read, auto runs it on the processor and says why.
  The line under it says where the speech runs now. With `voice.stt_server: stt@<host>` it runs on that paired halo
  host, and the block says so: the recording goes there over its signed route.
- **The microphone.** A list of this browser's microphones, **System default** first. Before the microphone was
  allowed once the browser gives no names, so the block shows **Allow the microphone to list devices**: the browser
  asks once, and the microphone closes at once (only the names are read). The list is read again when a device comes
  or goes. The pick is saved by its name (`voice.dictation_mic`): a device's id belongs to one page address, and
  Studio's port can change between launches. On use the name is matched to the device now. On a page address that
  has no microphone grant yet the browser gives no names, so the first press opens the default microphone (the
  browser's ask), reads the list, and reopens the saved one when it is another device; a microphone that is not here
  records with the default one, and one line says so (only once the list had names). Before the names can be read
  the block shows the saved pick as it is, never as gone. A microphone's name can hold a person's name, so the bug
  report writes `voice.dictation_mic`, `voice.input_device` and `voice.output_device` as `<device name>`.
- **How long the speech model stays loaded.** `voice.dictation_idle_s` (60 s by default; `0`: released right after
  each dictation). A speech-to-text server that dictation started is stopped after that time without a dictation, so
  its memory, on the graphics card or not, is free again for the session's own local model. While it runs, one line
  says the model, where it runs, its size and when it is released, with **Release now** (the server's Stop). A server
  you started yourself (Start below, `halo local serve --stt`, `--keep`) is never stopped by dictation, and one that a
  Talk turn or the terminal loop took since is theirs from then on: from the moment the turn starts or `/voice on`
  finds it running (a mark in the state folder, so a loop in another terminal counts too), not only once a turn
  was heard. A server dictation started also ends with Studio, as every server Studio starts does.

**In the Prompt box.** The **Dictate** button is a toggle: its label stays "Dictate", its title names the key, and
while it records it shows a stop icon, the word Recording and the seconds (not colour alone). A press records; the
next press, or `Ctrl+Space`, stops and puts the text in; `Esc` throws the recording away. The first press is when the
browser asks for the microphone (never on a page load). Every track of the microphone stops the moment recording
stops. When the button goes away while it records (the Prompt panel is folded, you leave Session, or dictation is
switched off), the recording ends as `Esc` ends it: the microphone closes and nothing is heard. The text replaces a
selection, gets a space where the words around it need one, and the keyboard stays in the box. A recording is at most 30 s: at the limit it stops by itself, the text comes in, and a line says the limit was
reached. The recording is brought to 16 kHz mono in the page (the rate the speech model hears), so it stays well
under Studio's body limit.

**The key.** `Ctrl+Space` (`voice.dictation_key`) starts and stops dictation while Session shows, also while the box
has the keyboard; with the Prompt panel folded it opens the panel first, as `Alt+Enter` does. Cmd is not used: on a
Mac it is `Ctrl+Space` too. An input method can own `Ctrl+Space` on some systems; then set another key, such as
`halo config set voice.dictation_key ctrl+shift+d` (ctrl, alt or shift with one key).

**One line under the box** says what went wrong, by its cause: the microphone was refused (allow it again in the
browser's site settings -- the icon in the address bar -- and check the system's microphone privacy setting), no
microphone was found, the microphone is busy (another program may hold it), the chosen microphone is gone, the page
is not on this machine's own address (`127.0.0.1` or `localhost`: the browser offers the microphone only there), the
speech model or the voice extra is missing (this page says what to install or download), the recording limit was
reached, or nothing was heard.

**A Bluetooth headset.** It is an ordinary microphone in the list: the page cannot tell it is Bluetooth and cannot
choose its profile. Opening a Bluetooth headset's microphone generally switches the headset to its call profile, so
its sound is phone quality until the microphone closes. Halo closes the microphone the moment recording stops, which
lets the headset go back to its music profile. This is how Bluetooth headsets generally behave, not something seen
with Halo: no real one was tried (below). For good sound while you dictate, use another microphone (a USB or
built-in one) with the headset for listening.

**What stays on this machine.** The recording goes to Studio on `127.0.0.1` and on to the speech-to-text server on
loopback; the text comes back to the page. The audio is never written to disk, the text is never logged, and nothing
goes to a session until you press Send. With `voice.stt_server: stt@<host>` the recording goes to that paired host,
as Talk's does.

How this was checked: the tests use Chrome's fake microphone and a stand-in speech-to-text server (a fake engine
with fixed texts), over a scripted session (`tests/test_studio_dictate.py`, `tests/test_voice_dictate.py`); no real
speech model and no real microphone is used in them. A refused permission is stood in for by making the page's
`getUserMedia` refuse as a blocked one does, and a first press without a grant by a page whose list of devices has
no names until a microphone has opened once. Of the three ways the button goes away while it records, one is pressed
in a test (dictation switched off); the other two end the recording by the same step of the page and are not pressed
in one. Beside the tests, dictation was run for real twice before this
release's tag, on Windows, driven by a script: Studio, Halo's own speech server with the real
`faster-whisper:small.en`, and Chrome's fake microphone playing a recorded sentence of 17 words, by the button and
then by `Ctrl+Space`. In the first run (`voice.device: cpu`) the sentence by the button came into the Prompt box with
one word wrong ("at" for "Add") and the one by the key word for word. In the second run (`voice.device: auto` and
the graphics card's memory full, so the speech model went to the processor) both came word for word. In both runs
the text came about two and a half seconds after the second press the first time (the server's start included) and
about one second the next, nothing was sent, and with `voice.dictation_idle_s: 10` the server was gone ten seconds
after the last text. Both runs were made before the recording was made to end when the button goes away, and neither
was made again. A real microphone, a real Bluetooth headset and a browser other than Chrome were not tried.

### The speech servers and the catalog

One row each for **speech-to-text** and **text-to-speech**: running (its model, device and url, **Stop** --
`halo local stop <kind>`), stopped (the model it would start -- the on voice bundle's pick, else `voice.stt_model` /
`voice.tts_model` -- and the cost line said before **Start**: `starting tts: kokoro-82m on the CPU: 0.5 GB RAM ... --
~3 s to load`), or on another halo (`voice.stt_server: stt@pc`: said with its setting; nothing to start here). The
steward's findings for that server sit under it (`stt-slow`, `tts-slow`, `voice-cpu`, `voice-load-failed`).

The catalog lists the seven speech models: kind, engine (the repo on hover, "repo unverified" until a live download
confirms it), the download size and the footprint on a GPU and on the CPU, and **present** (its folder on hover) or
**Download**. Download first shows the size line -- `faster-whisper:base.en: 0.15 GB from Systran/faster-whisper-base.en
(repo unverified) into <the model folder>` -- and starts only on its second press, as the 3.3.5.0 download job (its
progress is the Hugging Face page's, `download` frames). A declared model (Parakeet, Qwen3-TTS) says it has no engine
in this build.

### The last turns and the devices

The newest ten latency cards, newest first, each marked by where it came from (the terminal loop, Talk: `studio`,
the voice door: `the voice door`); `halo voice stats` over the newest 50 (the median and worst per stage against the
budget, the slow stage named; `link` when a server is on another halo); the steward's `voice-slow` when a stage ran
over its share three turns running. Last, this machine's microphones and speakers (`halo voice devices`): the
terminal loop's devices -- Talk uses the browser's.

## The routes

All under `local/` (studio/voice_api.py and studio/voice_act_api.py, dispatched by studio/local_api.py), the same
loopback / origin / token guard as the rest of `/api/`; never a model call -- the speech servers and the session do the
work. Each acting answer carries `cli`, the command that does the same.

| Route | Answers |
|---|---|
| `GET local/voice?session=<id>&loop=1` | `servers` (each kind: running, url, model, device, or the cost line; `remote` for another halo's; its `findings`), `catalog`, `devices`, `sessions`, `loop` (that session's `/voice status`, read only with `loop=1`: the page asks on open, on a pick and after a loop button, not on its 15 s refresh, since each ask is a line in that session's transcript), `turns` (the newest ten cards with their lines), `stats` (with its lines), `talk` (`confirm`: what Talk does and costs; `starts`), `findings`, `dictation` (3.6.0.51: `where` the speech runs, `auto`, `missing`, `held`: the stt server dictation started and its `release_at`) |
| `POST local/voice/server {kind, op: start \| stop, model?, device?}` | R1's `halo local serve --stt \| --tts` with the cost line in `lines` (409 with the one line when it does not start), or `halo local stop <kind>` |
| `POST local/voice/download {model, yes?}` | without `yes`: `confirm`, the size line; with `yes`: the download job's view (`download` frames); a model on disk answers `present` |
| `POST local/voice/loop {session, op: on \| off \| ptt}` | `/voice <op>` in that session through its control socket; its lines |
| `POST local/voice/talk {pcm_b64, rate, session}` | 202 `{job, session, seconds}`; refused first with one line: past 30 s, no session, a rate outside 8,000-48,000 Hz |
| `GET local/voice/talk?job=` | the job's view (a page that opened late catches up) |
| `POST local/voice/dictate {pcm_b64, rate}` | 3.6.0.51 dictation: `{text, ms, model, device, where, release_s}`; the stt server alone is started when none runs (never tts); nothing goes to a session, the audio is never written and the text never logged; refused with one line and its `cause`: `bad` (not base64), `limit` (past 30 s), `empty` (too short, nothing heard), `missing` (the model or the extra: its download or install line), `server` |

The `talk` frames (`session_id: "local"`, `event: "talk"`): `{job, seq, session, done, state}` with `state` `start`
(the seconds heard), `note` (a cost line, a tts failure), `heard` (`text`: the transcript), `audio` (`audio_b64`,
`rate`, `bytes` so far: about 0.25 s of audio a frame), `done` (`transcript`, `reply`, `line`, `card`, `bytes`) or
`error` (`error`: the one line). Each Talk turn's card lands in `<state>/voice/turns.jsonl` with `via: studio`.

The page's shell serves `media-src 'self' blob:` in its CSP so the sink can play the reply's WAV; nothing else
changed in what a Studio page may load.
