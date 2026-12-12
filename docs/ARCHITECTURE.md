# Sidenote architecture

Sidenote reads the screen and the speaker sound, finds the problem in front of the user and writes the answer beside it
in a browser panel. The capture program sends frames, sound and the window list to the server. The server covers faces,
decides whether the screen holds a new problem, and has the local vision model on the GPU read every problem first; a
problem that needs reasoning goes to the agent (Claude Code, Codex or the Anthropic API) when the agent would answer
sooner or its type is set for the agent. One worker runs one analysis at a time. The panel shows each answer as it is
written, and the code in an answer runs on the problem's examples in a code runner with no network.

The same code runs in three ways. The app (`Sidenote.exe` on Windows, `Sidenote.app` on macOS, or the Linux app; each is
`desktop/app.py`)
starts the server, the capture program and the PC's own Ollama as child processes and starts again what stops; it has no
code runner and no web search, since both are containers. With Docker, `./sidenote up` starts the server, the speech
service, the local model, the code runner and SearXNG as containers (`compose.yaml`), and the capture program runs on the
desktop. On Kubernetes, the Helm chart (`deploy/helm/sidenote/`) runs the same five as pods, and the capture program on the PC
reaches the server through `kubectl port-forward`. In all three, the panel and the capture program reach the server at
`127.0.0.1:8777`.

## The pieces

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/diagram-pieces-dark.svg">
  <img alt="The capture program sends frames, sound and the window list to the Sidenote server. The server sends every
    screen to the local vision model on the GPU, the hard problems to the cloud agent, code answers to the code
    runner and the sound to the speech service, which writes down what is said; the panel in the browser shows the
    answers as they are written"
    src="assets/diagram-pieces-light.svg" width="100%">
</picture>

Four programs work together: the capture program, the server, the panel and the code runner. The local model (Ollama)
and the web search (SearXNG) are services the server calls. Inside the server, `app.py` owns the connections and the one
analysis worker, and everything about a single problem happens in `pipeline.py`.

## One screen

The capture program sends a frame once the screen has changed and settled. The server covers faces, waits for the screen
to rest and compares it with the last one inside the last answer's problem region. A new problem goes to the local
model's fast pass, which answers at once, or the problem goes on to the agent (its crop or its text) or to the thinking
pass; the answer streams to the panel as `delta` messages. With **Check the examples** on, a coding answer then runs on
the problem's own examples in the code runner, with one retry after a failed example.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/diagram-screen-flow-dark.svg">
  <img alt="One screen problem, across the capture program, the server, the local model, the agent, the code runner
    and the panel. The capture program sends a settled screen; the server covers faces, checks whether the problem is
    new and sends analysis_start with the thumbnail to the panel; the local model runs the fast pass. Answered at once,
    or nothing to solve: the answer comes back. Needs reasoning and the agent takes it: the agent gets the problem's
    crop or its text and streams the answer. Needs reasoning on this PC: the thinking pass streams the answer. The
    panel gets the answer as it is written, then analysis_done. For a code answer with Check the examples on, the
    server posts the problem's examples to the code runner, gets each example's output and sends the check, passed of
    total" src="assets/diagram-screen-flow-light.svg" width="100%">
</picture>

## One spoken question

With **Solve spoken problems** on, the capture program streams the speaker sound, one second of 16 kHz PCM a message.
Every 2 s Silero VAD reads the last 20 s; 1.5 s of quiet closes an utterance, which faster-whisper writes down whole as
Korean or English (a span under 0.8 s is skipped, and under 12 characters it is not a problem, under 6 when it looks
like a question). One that asks something is queued at once, up to 3 in one run of speech, and one that does not after a
6 s pause, behind any analysis of the screen: `question_kind` takes out a tag at the end of a clause, a reported
question and a stock rhetorical one before it looks ([note 106](DECISIONS.md#note-106)). The first pass and the agent
are told that a speaker telling a story asks the listener nothing (`SPEECH_RULE`). The agent gets the question part
written out, and the screen only with **Whole screen**.

A newer spoken problem replaces one that has written nothing yet. Once that one has written its first words it finishes,
and the newest speech waits behind it, reading what came after what was answered (`after_the_answer`). A sentence that
ended and was not taken tells the panel why (`utterance` with `why`). With **Keep what is heard** on, every closed
sentence also goes into `history.sqlite`.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/diagram-voice-flow-dark.svg">
  <img alt="One spoken question, across the capture program, the server, the transcriber, the local model, the agent
    and the panel. The capture program sends the speaker sound. Every 2 s the server asks the transcriber whether
    anyone is speaking in the last 20 s and gets the speech spans; 1.5 s of quiet ends an utterance, which the
    transcriber writes down with technical terms as hints, and the panel shows; with Keep what is heard on, the line
    is kept on this PC. Speech that asks the listener nothing, a story, a tag such as right? or under 6 characters,
    gets a muted note under its line saying why. A question is solved at once with a question word, otherwise after
    6 s, and waits behind an answer being written: the local model runs the fast pass on the words; answered at once,
    the answer comes back; when it needs reasoning and the agent takes it, the agent gets the question part written
    out and streams the answer. The panel gets the answer, then analysis_done" src="assets/diagram-voice-flow-light.svg" width="100%">
</picture>

## Who answers

`Pipeline.solve` picks the engine for each problem. The local model's fast pass reads every problem first, and on most
screens it finds nothing to solve in about a second (1.2 s median in use, with the 26b). The spend brake holds back only what the
watching sends by itself: **Reanalyze** and a question go through.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/diagram-answer-dark.svg">
  <img alt="The screen settles and the capture program sends one frame. The server covers faces and compares the
    problem with the last one. The local model's fast pass on the GPU says what kind of problem it is and where. Then:
    nothing to solve, decided on the GPU with no tokens; a short question answered at once; or a hard one, for the
    cloud agent when it would answer sooner, otherwise the thinking pass on the GPU. A code answer is then run on the
    problem's own examples" src="assets/diagram-answer-light.svg" width="100%">
</picture>

| Case | Who answers |
|:---|:---|
| Neither engine can answer | nobody: `NoSolver`, and the card says so |
| Only the agent can answer | the agent, from the drawn region, the whole screen or the words heard; nothing goes out (`NotSent`) while the spend brake holds a problem the watching sent |
| **Think before answering** is **Never**, and the agent is off or on **Check answers** | one direct pass on the local model |
| The fast pass finds nothing to solve, or answers at once | the fast pass |
| It needs reasoning, and **Problems the agent solves** is **All** | the agent; with **All** the fast pass hands on every problem, and only `TYPE: none` ends there |
| It needs reasoning, the mode is **Hard problems** (the default), and there was a handoff | the agent |
| It needs reasoning, the mode is **Hard problems**, it is `hard`, and it has no type, is `slow_here`, or has a type in **Types the agent solves** | the agent |
| It needs reasoning otherwise, or the spend brake holds | the thinking pass on the local model, with the crop at full resolution, or the screen's halves on a wide screen |
| The agent declines, nothing is sent (`NotSent`), it writes a tool call out as text, or it fails | the thinking pass; after a decline only with **The local model answers when the agent declines** on (the default), otherwise its reply is the card |
| No first token in 6 s, and none again when the fast pass is asked once more | nobody: `GpuBusy`, nothing read and nothing sent |
| **Check answers** | the local model answers, and the agent checks each answer (`app.run_verify`); a different answer adds the fixed solution |
| The agent is at a limit or signed out, and the local model is switched off | the local model stands in (**The local model stands in at a limit**, on by default) |

A problem is `hard` when the fast pass's type is algorithm, coding, math or mcq, or its `ROUTE` is not `fast`; a pass
that brought no type counts as hard, and as having none. It is `slow_here` when the thinking pass's usual time to its
first word is 1.5 times the agent's or more (`SIDENOTE_LOCAL_SLOW_RATIO`, `pipeline.Speed`), or while another program
has the GPU. Before a handoff on a single screen, the fast pass is asked once more, on the model for a busy GPU, for the
kind and the place. Asked for with **Reanalyze**, a screen the fast pass reads as empty is looked at once more in halves
(on a landscape screen 3200 px or wider) before the card says there is nothing to solve. Notes
[48](DECISIONS.md#note-48), [53](DECISIONS.md#note-53) and [54](DECISIONS.md#note-54) give the reasons and the
measurements.

## Components

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/diagram-modules-dark.svg">
  <img alt="The server's modules. app.py holds the panel's and the capture program's sockets and the one analysis
    worker. It calls the screen and sound modules (detector.py, faces.py, and transcriber.py, the speech service's client)
    and pipeline.py, which solves
    one problem with repeats.py. The pipeline uses the engines: analyzer.py for the local model, agents.py for the cloud
    agents, codecheck.py for code answers and search.py for web search. Settings and records: settings.py, config.py,
    models.py with hardware.py, history.py and telemetry.py" src="assets/diagram-modules-light.svg" width="100%">
</picture>

| Part | Path | What it does | Start reading at |
|:---|:---|:---|:---|
| Server | `server/app.py` | FastAPI: `/ingest` for the capture program, `/panel` for the panel, the HTTP routes, and the panel's files on every other path. One worker settles, dedupes, transcribes and analyzes, one analysis at a time. Follow-up questions run as tasks a screen change does not stop; the code check, the verify check and the retry are tasks too, which stop when a newer answer replaces theirs. `engine_watch` looks at the local model every 20 s and frees the GPU after the idle time | `analysis_worker`, `ingest`, `prepare_frame` |
| Screen intake | `server/frames.py` | Makes every screen the capture program sends into what the analyses take: the faces covered first, the model's image (pages for a tall one), the thumbnail, the change signature and the problem's crop. Nothing in it waits on the network or the server's state | `prepare_frame` |
| Guards | `server/guards.py` | Who may talk to the server (this machine's Host, the panel's own Origin, the published port or this container as the peer) and the headers every answer carries: ASGI middleware in front of everything | `PeerGuard`, `origin_ok` |
| API plumbing | `server/api_support.py` | What the API's routes share: the refusals, the body read with its cap, one reader's stream of the events, the replies a panel message sends back, the backup's download | `api_refused`, `EventStream` |
| Service clients | `server/runner_client.py`, `RemoteTranscriber` in `server/transcriber.py` | The server's side of the code runner (its Unix socket under compose, HTTP with its token in a cluster) and of the speech service (HTTP, its model loaded there again when it started again) | `_runner_call`, `RemoteTranscriber` |
| Pipeline | `server/pipeline.py` | One problem to an answer: the image the model looks at, the fast pass, the route, the crop and text payloads, the verify check, and the code check with its one retry. `Spend` is the spend brake, `Speed` the first-word times the route compares. `Outcome.sent` lists what left the PC | `Pipeline.solve` |
| Personal data | `server/personal.py` | Numbers shaped like someone's personal data, which hold a problem back and keep a web search from going out | `personal_data` |
| Local model client | `server/analyzer.py` | The local vision model over an OpenAI-compatible API (Ollama on the GPU): the fast and thinking passes, web search through tool calls, the prompts, the price table, error classification (`error_hint`) and the busy-GPU pace (`GpuPace`). `MockAnalyzer` streams fixed answers | `LocalLlmAnalyzer` |
| Agents | `server/agents.py` | The agents behind one shape (`run`, `auth_status`, `label`): Claude Code (`claude -p` with stream-json and a warm session), Codex (`codex exec --json`, one process an answer) and the Anthropic API; their sign-in checks | `make_agent` |
| Engines | `server/engines.py` | The engines this server can use, made once at its start: the local model (or none) and one cloud agent | `make_engines`, `Engines` |
| Code check | `server/codecheck.py`, `server/checklangs/` | Runs a coding answer on the problem's own examples in the language it was written in: Python, JavaScript, TypeScript, Java, Kotlin, Go and C++ called as a function, those and C and Bash fed standard input. Each language's harness is in `checklangs/<language>.py` | `run_cases`, and `check_code` in `pipeline.py` |
| Change detection | `server/gate.py`, `server/detector.py` | The high-pass signature (a 160x120 edge map) and its distance; whether a screen is new, measured inside the last answer's problem region once one is known, with the cells that keep moving left out | `ChangeDetector` |
| Repeats | `server/repeats.py` | Knows a problem seen again by its picture (bands, then pieces) or by its words, before anything is spent on it | `Recent.match` |
| Speech | `server/transcriber.py`, `server/speech_service.py`, `server/terms.py` | Silero VAD, faster-whisper, and the utterance splitter, in the speech service of their own or in the server's process (`RemoteTranscriber` asks the service, [note 143](DECISIONS.md#note-143)); the technical terms of a pasted job posting, resume or notes for **Extra terms** (**Pick from text**), found by how they are written | `UtteranceTracker`, `find` |
| Faces | `server/faces.py` | Finds faces (YuNet on onnxruntime) and paints them over, as the panel's own window is, before anything reads the screen | `find`, `cover` |
| Web search | `server/search.py` | `web_search` through SearXNG and `fetch_page` from public addresses only, for the local model; each shown on the panel and logged | `WebTools` |
| History | `server/history.py` | The answers kept in SQLite with their follow-ups, code check, thumbnail, star and verdict | `History` |
| Settings | `server/config.py`, `server/settings.py` | The `SIDENOTE_*` environment, and **Solver settings**: a default, a kind of control and the dependencies for each stage, kept in `.settings.json` and applied to the next analysis | `Config`, `Settings` |
| Answer head | `server/heads.py` | Reads the `TYPE`, `ANSWER` and `REGION` lines every answer starts with, the same way as the panel | `head_start` |
| Models and GPU | `server/models.py`, `server/hardware.py` | The model profiles, picked by the GPU's memory; finding the GPU and its readings. Standard library only, so the launcher can run them before anything is installed | `choose`, `detect` |
| Logs and reports | `server/telemetry.py`, `server/report.py` | Log rotation and retention, `event()` records, the totals for `/stats`; `./sidenote stats`, `events` and `report` | `event`, `totals` |
| Maintenance | `server/maintenance.py` | The **Maintenance** sheet's checks worked out from the server's facts, the events and the server's log read from their ends, the local server's models put together, and a backup as `./sidenote backup` writes it | `checks`, `recent_events`, `log_tail`, `model_rows`, `make_backup` |
| Safety nets | `server/forksafe.py`, `server/watchdog.py` | Keeps `fork()` away from the speech decoder's native threads (such a fork once wedged the server for 95 minutes); writes every thread's stack to `stall.txt` and ends the server when the event loop stops turning | `spawn_guard`, `start` |
| Translations | `server/i18n.py`, `server/locale/` | The server's words in English and Korean | `t` |
| Version and releases | `server/version.py`, `server/updates.py` | The one version (`VERSION`), which `/health`, the panel, `./sidenote version` and the release workflow read; the check for a newer release on GitHub, a minute after the start and then once a day | `ReleaseCheck.run` |
| Tools | `server/control.py`, `server/probe.py`, `server/mock_capture.py`, `server/ocr_gate.py` | `./sidenote gpu off`, `on` and `status` over the panel's own WebSocket; a check of a real engine with one image; a capture stand-in that sends made-up screens; the optional OCR gate, not in the image | `gpu`, `main` |
| Panel | `panel/` | Plain HTML, CSS and JavaScript with no build step: `index.html` (structure and style), `app.js`, `theme.js`, `i18n.js` and `i18n/ko.js`, and the pinned libraries in `vendor/`. `?demo=1` shows it with samples and no server | `handle` in `app.js` |
| Capture program | `client/capture.py`, `client/launch.pyw` | The screen, the speaker sound and the window list, on Windows, on macOS and on Linux with X11: `SendGate`, `ScrollStitcher`, `ScreenFollow` (which monitor to read while **Follow the changing screen** is on), `Sender` and the tray menu | `main` |
| Desktop app | `desktop/` | `Sidenote.exe`, `Sidenote.app` and the Linux app: starts and watches the server, the capture program and Ollama, with capped logs; `build.py` builds it with PyInstaller, and the capture program alone (`capture_main.py`) | `run` in `app.py` |
| Code runner | `runner/` | Runs code with no network, one run at a time, each compile and each run as a user of its own: Python, C, C++, JavaScript, TypeScript, Java, Kotlin, Go and Bash | `LANGS`, `run` in `runner.py` |
| Launcher | `sidenote` | The user commands (`install`, `up`, `down`, `status`, `capture`, `login`, `llm`, `gpu`, `doctor`, `report` and more); reads `.env` as compose does and adds the GPU's compose file | the `case` at its end |
| Images and compose | `docker/`, `compose.yaml` | The server image, its entrypoint and pinned packages, the panel's pinned libraries, and the GPU files compose adds (`docker/compose.{nvidia,amd,cpu}.yaml`) | `docker/Dockerfile`, `services` in `compose.yaml` |
| Helm chart | `deploy/helm/sidenote/` | The same five services as pods, with NetworkPolicies, the runner's token and the model download Job | its `README.md`, `values.yaml` |

## How it runs

Under Docker, compose runs five services and a one-off model download; the capture program and the panel stay on the PC.
Every container drops all capabilities except the few it needs and runs with `no-new-privileges`, and the five services
write no core dumps ([note 39](DECISIONS.md#note-39)).

| Part | Service, container | Port | Networks | May reach | Reached by |
|:---|:---|:---|:---|:---|:---|
| Server | `server`, `sidenote` | 8777, published on `127.0.0.1` only (`SIDENOTE_PORT` moves the host side) | `default`, `llmnet`, `speechnet` | the agent's service (claude.ai, chatgpt.com or the Anthropic API), the speech service, the local model, SearXNG, public web pages, the runner's socket, api.github.com for the latest release | the capture program and the panel through the published port; `PeerGuard` takes only that port's gateway and the container itself |
| Speech | `speech`, `sidenote-speech` (the server's image, `server/speech_service.py`) | 8779, not published | `speechnet` (`internal: true`, with the server alone), `speech-out` (its own) | the model's site, for a model's first download, through `speech-out` | the server (`SIDENOTE_SPEECH_URL`) |
| Local model | `llm`, `sidenote-llm` (Ollama) | 11434, not published | `llmnet` (`internal: true`) | nothing | the server |
| Web search | `searxng`, `sidenote-searxng` | 8080, not published | `default` | the search engines | the server |
| Code runner | `runner`, `sidenote-runner` | none: `/sock/runner.sock` in the `runner-sock` volume, which only the runner and the server's group may open | none (`network_mode: none`) | nothing | the server, through the socket |
| Model download | `llm-pull`, run by `./sidenote llm pull` | none | `default` | the internet, for the model's files | nobody; it writes the `llm-models` volume and ends |
| Capture program | on the PC, outside Docker | none | the PC's | `ws://127.0.0.1:8777/ingest` | nobody |
| Panel | in the browser | none | the PC's | `http://127.0.0.1:8777` and its `/panel` WebSocket | nobody |

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/diagram-network-dark.svg">
  <img alt="Sidenote under Docker. On this PC, the capture program (screen, sound and the window list) and the panel in
    the browser reach the server at 127.0.0.1:8777. The server is the only container with a port, published on
    127.0.0.1 only. The speech service, below it, writes down what the server hears, and only the server reaches it.
    The local model (Ollama on the GPU) is on llmnet, with no internet; SearXNG does the local model's
    web search; the code runner has no network at all and is reached through a socket in a volume. On the internet:
    the agent's service (Anthropic or OpenAI), which the server reaches, and the search engines SearXNG asks"
    src="assets/diagram-network-light.svg" width="100%">
</picture>

The search engines and the pages are reached by the server (`search.py`), never by the model, whose network has no way
out. A run's result goes only to the panel that sent the code. The app and the chart place the same parts this way:

| Part | The app | Kubernetes |
|:---|:---|:---|
| Server | a child process on `127.0.0.1:8777`, trusting loopback only (`SIDENOTE_TRUST_GATEWAY=0`) | a pod behind a ClusterIP Service on 8777; a NetworkPolicy lets no pod in, `kubectl port-forward` reaches it, and it trusts loopback alone |
| Speech | in the server's own process (`SIDENOTE_SPEECH_URL` empty) | a pod on 8779 that only the server reaches, the models on a claim of its own |
| Local model | the PC's Ollama on `127.0.0.1:11434`, started as a child when it is installed and not running | a pod on 11434 that only the server reaches and that reaches nothing |
| Web search | off | a pod on 8080 that only the server reaches |
| Code runner | off, so there is no code check and no **Run** | a pod on TCP 8000 with no egress, reached only by the server; every run carries the runner's token |
| Model download | **Download** on the Local model card | the chart's pull Job: DNS and HTTPS out, nothing in |
| Capture program | a child process | on the PC, through the port-forward |
| The agent's CLI | the PC's own `claude` or `codex` | Codex in the image; Claude Code fetched into the pod when it starts |

The server is a service, and the capture program, the panel and the API are its clients: none of them starts or stops
it. `./sidenote up` and `down` do, the app does for its child, and Kubernetes does for the pod. The desktop shortcut
starts a session (`./sidenote capture --up`): the server when it is off, then the capture program. A session that
brought the server up ends it too: the launcher hands the capture program its checkout (`--stop-server-on-quit`), and
**Quit Sidenote** in the tray runs that checkout's `./sidenote down` and nothing else. A server that was already up is
left to whoever started it, and **Quit** ends the capture program alone ([note 125](DECISIONS.md#note-125)).

## What is kept on disk

The server writes to its log folder: `~/.local/state/sidenote/logs` under Docker (bound to `/data/logs`), `logs/` in the
app's data folder (`%LOCALAPPDATA%\Sidenote` on Windows, `~/Library/Application Support/Sidenote` on macOS,
`~/.local/share/sidenote` on Linux), and a
PersistentVolumeClaim on Kubernetes.

| File | What it holds | How long | How big |
|:---|:---|:---|:---|
| `server.log` | the server's log | rotated files deleted after 14 days (`SIDENOTE_LOG_DAYS`, at least 1), at start and every 6 hours | 5 MB a file, 4 old files (`SIDENOTE_LOG_MAX_MB`, `SIDENOTE_LOG_FILES`; at least 64 KB and 1 file) |
| `events.jsonl` | one line per event: an analysis's start and end (type, one-line answer, time to the first character, elapsed time, region, tokens, cost), cancels, errors, follow-ups, panel actions, capture connections, sign-in changes, the local model's loads and its first silences after one, an answer marked right or wrong in the panel (`verdict`: the mark, `none` once taken off, and the answer's engine, model, type and trigger, which `./sidenote report` counts by); no screen images | as `server.log` | as `server.log` |
| `capture.log` | the capture program's log | deleted after 14 days without a line | under 4 MB, the older half dropped |
| `history.sqlite` | the answers with their follow-ups, code check, a small thumbnail of their screen, whether each is starred and its `verdict` (`right`, `wrong`, or empty while it is not marked); nothing new with **Keep answers** off. A file from 0.1.0 gains the `starred` column when the server opens it, its rows kept, and a file from before the verdicts gains `verdict` the same way, none of its rows judged. An answer deleted stays in it with when it was deleted (**Recently deleted**), listed nowhere else; a file from before 0.6.0 gains that `deleted` column the same way, none of its rows deleted, and a 0.5.2 server opening a 0.6.0 file lists the deleted rows again. With **Keep what is heard** on, a table of its own (`heard`): one row a closed sentence, with its time, its length and its language | 90 days (`SIDENOTE_HISTORY_DAYS`); a starred answer until it is unstarred; a deleted one 7 days from its deletion (`SIDENOTE_DELETED_DAYS`, `0` until emptied), starred or not, and none once removed for good (secure delete, the log folded back); what was heard goes by the same age | 200 MB (`SIDENOTE_HISTORY_MB`) for the answers that are not starred, what was deleted going first, the longest deleted first, counted in pages less the starred ones' bytes and what was heard; the starred ones stay beside them, and the log says once when they alone are over it. What was heard has its own 20 MB (`SIDENOTE_HEARD_MB`), the oldest going first |
| `.settings.json` | the values changed in **Solver settings** | until changed | a few values |
| `.switches.json` | the screen and sound switches and pause | until changed | a few values |
| `.speed.json` | the last 15 times to the first word of the thinking pass and of the agent (`pipeline.Speed`) | rolling | a few values |
| `.pace.json` | each local model's recent generation rates, for the busy-GPU check (`GpuPace`) | rolling | a few values |
| `.spend.json` | the last hour's spend on the agent and a rest on its usage limit | across restarts | a few values |
| `.restart.npz` | the problems answered lately and the last screen's signature, written when the server stops | read and removed at the next start, which takes up problems under 30 minutes old and a last screen under 10 | the gray pictures of up to six boxes, compressed |
| `stall.txt` | every thread's stack when the event loop stalls (`watchdog.py`) | each dump added; the file starts over at a start once past 1 MB | under about 1 MB |
| `.ended` | under compose, the server's last end nobody asked for, as the loop it runs in saw it (`docker/keep-running.sh`): when, its exit code, its starts in the last 10 minutes, whether it was started again, and whether `stall.txt` was written in that run; `./sidenote status` reads it | removed when its container starts | one line |
| `.account.json` | under Docker, the address the agent is signed in with (`{"email"}`, copied from `~/.claude.json`, which the server does not mount), for the agent's card; readable by its owner alone | written at each `./sidenote up`, removed when no one is signed in | one address |
| `.down.lock` | under Docker, the lock that keeps two `./sidenote down` apart (the tray's **Quit Sidenote** runs one) | left behind, empty | empty |
| `before-restore-<when>/` | what `./sidenote restore` replaced: the history and the settings as they were | each, until `./sidenote uninstall --data` | the files it holds |
| `none_*.png` | with `SIDENOTE_DEBUG_FRAMES` set, the screens read as nothing to solve | the last eight | a few MB each |
| Docker's container logs | each container's output (json-file) | rotated | the server and the speech service 3 x 5 MB each, the local model 2 x 5 MB, the runner and SearXNG 2 x 2 MB, the model download 1 x 2 MB |
| `hf-cache` volume | the speech models, mounted by the speech service (and by the server, for its own when `SIDENOTE_SPEECH_URL` is empty) | until removed | about 2.1 GB for `large-v3-turbo` and `small`, the live words' model |
| `llm-models` volume | the local model's weights | until removed | tens of GB a model |

The app also keeps what each child printed (`server-console.log`, `capture.log`, `ollama.log`) and its own `app.log`,
each rotated at 5 MB with one older file.

## Protocol

Both WebSockets carry JSON messages with a `type`. The server takes messages up to 64 MiB (`--ws-max-size` in
`docker/entrypoint.sh`), since a 3840x2160 frame of a photo-like screen can be over uvicorn's default 16 MiB; a larger
one is logged as lost (code 1009).

### Capture program to server, on `/ingest`

| Type | When | Main fields |
|:---|:---|:---|
| `hello` | first, on every connection | `info` (`capture/win32`, `capture/linux`, `capture/darwin`), `screen`, `audio`, `no_audio`, `monitor`, `monitors` (what the panel offers), `flags` (the options it was started with, which win over the panel's last choice, sent once per start), `code` (the sha256 of the `capture.py` it runs), `run` (a random word for this run of the program, kept through a restart of its own: by it the server tells the program's own earlier connection from another capture program's), `once` (true for a `--once` run, which sends one screen beside the program that runs), `following` (`null`: the chosen monitor is read, as at every start), `who` (what the program is, for the panel's **Capture connection**: its PC's name `host` and `system`, its release `version`, how it was `started`, the `server` address it was given and whether its Quit `ends_server`; the server cleans each word and keeps them with the connection) |
| `caps` | when it knows whether the sound device opened, when a skip starts or ends, and when following moves the reading | `screen`, `audio`, `audio_device`, `no_audio` (started with `--no-audio`), `monitors`, `skipping` (a window named in **Skip windows** is on screen, so no frame comes; never which window), `screen_denied` (macOS has not allowed the program Screen Recording, so neither screen nor sound comes), `skip_limit` (`none` or `front`: what **Skip windows** can go by on this desktop; `private`: on a Mac with no Accessibility, every window but not which ones are private; empty when it can read all the windows), `following` (the monitor read while **Follow the changing screen** has moved off the chosen one, `null` on the chosen one; a change of it clears a drawn region, as a monitor chosen in the panel does), `follow_ok` (whether it can follow at all: it cannot where the window list that finds this tool's panel cannot be read, off Windows and macOS; the panel greys the switch out then) |
| `frame` | when the screen changed and settled, and no window named in **Skip windows** is on screen | `data` (PNG, base64), `windows` (the visible top-level windows over the captured area, front to back, in fractions of it, without the desktop, the taskbar and tool windows), `extra` (with `--stitch`: the joined problem) |
| `audio` | each second while sound is on | `sr` (16000), `data` (16-bit mono PCM, base64) |
| `capture_set` | a switch in the tray menu, taken as the panel's are | `screen` or `audio` |

### Server to capture program, on `/ingest`

| Type | When | Main fields |
|:---|:---|:---|
| `control` | on connect and on every change | `screen`, `audio`, `stitch`, `monitor`, `monitor_follow` (**Follow the changing screen**; an older server sends none, and the program keeps it off), `skip_windows` (the words of **Skip windows**: no frame is sent while a window on screen has one in its title or its program's name) |
| `quit` | `./sidenote capture-stop` (`POST /capture/quit`, `POST /api/v1/capture/quit`), the panel's **Quit**, and when another capture program connects | `reason` (`panel` for the panel's, `taken_over` for the latter), `by` (the newer one's PC and system, or its `info` where it says none) |
| `restart` | `./sidenote capture-restart` (`POST /capture/restart`, `POST /api/v1/capture/restart`), the panel's **Restart capture**, and a deploy with new code for it | `reason` (`panel` for the panel's), `quiet` (a deploy's: at a quiet moment) |

One capture program feeds a server. The PC's own guard keeps a second one off that PC (it ends with exit code 76); one
that connects from elsewhere, another PC or another account, takes over when its hello comes. The one before is sent `quit` with
`reason: taken_over`, nothing more it sends is taken, and its connection is closed if it has not ended 10 s on
(`TAKEN_OVER_SEC`): closed any sooner, its sound thread would connect again on its way out and take the server back. A
capture program asked to quit never connects again, and ends with exit code 77: on it the desktop app starts its own
again, since that app's server listens on the PC alone and is its own capture program's. A program's own earlier
connection, one a sleep left open on the server, says the same `run` and is closed at once, with nothing said to the
panels. A connection that never says hello takes nothing over, nor does one taken over before its hello came. A
`--once` run neither takes over nor is taken over: it sends its screen beside the program that runs and leaves the
card and the drawn region to it.

What the program that feeds the server said of itself (`who`) and when it connected go to the panels in the `capture`
message, and with its connection when it ends. The panel shows them on **Capture connection** with the way to start one
for where the server runs, which the server says in its status (`where`, and in a cluster its port-forward's names,
`forward`); the image sets `SIDENOTE_WHERE=container` and the Helm chart `cluster` with its namespace, service and port.

### Server to panel, on `/panel`

| Type | When | Main fields |
|:---|:---|:---|
| `status` | everything on connect, then the keys that changed | `analyzer`, `paused`, `lang`, `audio`, `speech` (what speech is: `state` `on`; when there is none, `loading`, `failed`, `off` with `turn_on`, the variable that turns it on, or `down`, a speech service that does not answer; `remote`, whether the model runs in the speech service), `voice`, `can_ask`, `ask_off` (`deleted` when the last answer was deleted, rather than a server started after it), `run_enabled` (the runner configured and responding, and **Run button** on), `runner`, `engines` (each engine's state; for the agent its `provider`, `label`, `short`, `login`, `effective` mode, payload, model, effort, `brake` and `limit_until`; for the local model `stand_in`), `version`, `update_check` (false when `SIDENOTE_UPDATE_CHECK=0` or mock mode leaves the check nothing to do), `update` (a newer release, `version` and `url`, or null; sent again when the check or **Check for new versions** changes it) |
| `settings` | `meta` and `values` on connect, then the changed `values` | `meta` (sections and items), `values`, `options` (a list of choices that changed: the pulled models, the monitors) |
| `capture` | on connect, on a change, and at most every 5 s while frames and sound arrive | `clients`, `info`, `last_frame`, `last_audio`, `screen_on`, `audio_on`, `caps`, `empty_run` and `quiet_sec` (the watching slowed by answers that found nothing) |
| `usage` | on connect and after each answer | `answers`, `empty` (analyses with nothing to solve), `tokens_in`, `tokens_out`, `cost_usd`, `errors`, `elapsed_p50`, `first_token_p50`, `first_token_avg`, `tps_avg`, `last_error` |
| `gpu` | every two seconds while a panel is open; `none` once when the readings stop | `util`, `used`, `total`, `temp`, `power` |
| `llm_pull` | while a model downloads from the panel | `model`, `status` (`pulling`, `tuning`, `done`, `failed`), `completed`, `total`, `error` |
| `analysis_start` | an analysis begins | `id`, `ts`, `thumb`, `transcript`, `pages`, `trigger` (`screen`, `voice`, `ask`, `retry`, `continue`), `roi` (the drawn box), `about` (for a follow-up: the answer it is about) |
| `stage` | the card's status line changes | `id`, `stage` (`think`, `local`, `extract`, `confirm`, `agent`, `halves`), `detail`, `thought` (the thinking pass's last finished sentence), `restart` (another engine starts the answer over, so the card is cleared) |
| `delta` | as the answer is written | `id`, `text` |
| `analysis_done` | the answer is complete | `id`, `text`, `usage`, `cost_usd` (null for the local model and for an agent with no price, such as a Codex login), `model`, `engine` (`local`, `agent`), `sent` (`to`: `search`, `page`, `agent`, and `what`), `stages`, `elapsed`, `region` |
| `analysis_cancelled` | an analysis stops | `id`, `reason` (`pause`, `screen_off`, `sound_off`, `local_off`, `reanalyze`, `voice`, `superseded`, `not_sent`, `gpu_busy`, `gpu_released` (**Free GPU** while the model loaded for it), `deleted` (a follow-up whose answer was deleted), `repeat` with `of`, the answer it repeats, left out when that answer was deleted) |
| `check` | the example check starts, then ends | `id` (a retry's number for the check of its fixed code), `running`; then `passed`, `total`, `how` (`function`, `stdin`), `rows` and `fails` (`input`, `expected`, `got`), or `none`, `error`, `cancelled` |
| `verify` | the **Check answers** check of an answer starts, then ends | `id`, `running`; then `verdict` (`ok`, `fix`, `other`), `text`, `model`, `usage`, `cost_usd`, `sent`, or `not_sent` (with `why`), `error`, `cancelled` |
| `agent_confirm`, `agent_confirm_done` | **Confirm before sending** asks, then the question ends | `id`, `cid`, `what`, `text`, `thumb`, `timeout` (120 s), `ts` |
| `problem_text`, `thumb` | the answer to the panel's request, to that panel only | `id` and `text` or `error`; `url` (the current screen to draw a box on), `ts`, `live` |
| `terms_found` | the answer to **Find terms** in **Pick from text**, to the panel that asked only | `terms` (each `word`, `count`, `listed`: the built-in lists given now hold it, `have`: **Extra terms** holds it), `limit` (50), or `error` for a text over 64 KB; `ask`, the request's own number |
| `run_started`, `run_result` | a run from a code box, to the panel that sent it only | `id`, `lang`, `ok`, `stage` (`run`, `compile`), `exit`, `stdout`, `stderr` (each with a `_truncated` flag), `timed_out`, `output_limited`, `elapsed`, or `error` |
| `error` | an analysis fails | `id`, `text`, `hint` (`auth`, `limit`, `timeout`, `nosolver`) |
| `transcript` | the live window is written down | `text`, `lang` (`ko`, `en`), `waiting`, `pending` |
| `utterance` | a sentence ended, or the first pass found nothing to solve in what was heard | `text`, `lang`; `why` when it was not taken: `short` (under the limit, or sound too short to write down that the live words show), `told` (it only sounds like a question), `none` (nothing asked) |
| `notice` | a short notice | `text`, `level`, `of` (the answer it is about, brought into view when the notice is pressed) |
| `star` | an answer is starred or unstarred, from any panel, to every panel | `id`, `starred`, `n` (how many answers are starred now) |
| `verdict` | an answer is marked right or wrong, or its mark is taken off, from any panel or a program, to every panel | `id`, `verdict` (`right`, `wrong`, or null) |
| `answer_deleted` | an answer is deleted, from any panel or a program, to every panel | `id`, `kept` (**Recently deleted** holds it; else only a panel that showed it can put it back), `until` (when it goes by itself, or null), `n` (how many **Recently deleted** holds), `can_ask` (whether a question has an answer to be about) |
| `answer_restored` | an answer is put back, to every panel | `id`, `answer` (as `GET /history` gives it, or null for one the history never held), `n`, `can_ask` |
| `deleted_cleared` | one answer deleted for good (`id`), or **Recently deleted** emptied (`id` null), to every panel | `id`, `gone` (how many went), `n` |
| `history_cleared` | **Clear history**, from any panel or a program, to every panel | |

An answer streams as `{"type":"delta","id":N,"text":"..."}` messages between its `analysis_start` and its
`analysis_done`.

Each panel has its own line out (`PanelOut` in `server/app.py`): a broadcast puts a message in every panel's line and
waits on none, and one writer a panel sends them in order. A panel that stops reading (a frozen tab, a socket half
gone) is closed with `1013` once a message has waited 5 s on it, or 1,000 messages or 16 MB wait; the page connects again
and is sent the state afresh. One such panel used to hold every broadcast, and the server's shutdown with it.
At most 32 panels are open at once (`MAX_PANELS`): the next is refused at its handshake (`403`) until one closes,
as the API's readers of events are past 32 (`429`). A panel's place is taken before its handshake waits, so panels
opening together cannot pass the count. At most 8 questions are answered at once (`MAX_ASKS`): one more is refused
before it takes an id, with a warning to the panel that asked (`429` from `POST /api/v1/ask`). A panel's message over
2 MB (`MAX_BODY`) closes its socket with `1009`, unparsed. The server takes 512 connections at once (uvicorn's
`--limit-concurrency`) and answers one more request `503`, and 8 capture connections at once (`MAX_INGEST`, `403`
past them); [note 124](DECISIONS.md#note-124) has each cap and why.

### Panel to server, on `/panel`

The server runs each of these in one place (`panel_command` in `server/app.py`), which the API runs them through as
well: every message here has a route under `/api/v1` ([API](API.md)), and `tests/api_check.py` holds the two together.

| Type | Sent for | Fields |
|:---|:---|:---|
| `pause`, `resume` | the pause key | |
| `reanalyze` | **Reanalyze** | |
| `ask` | a follow-up question | `text` |
| `capture_set` | the screen and sound switches | `screen` or `audio` |
| `setting`, `settings_reset` | a change in **Solver settings**, or all of them back to their defaults | `key`, `value` |
| `set_lang` | the speech language, as the setting `speech_lang` sets it (for programs; the panel sends `setting` with `speech_lang`) | `lang` (`auto`, `ko`, `en`) |
| `ui_lang` | the panel's own language, once it connects; the server's words follow it | `lang` |
| `run` | **Run** on a code box | `id` (`<per-panel prefix>-N`), `lang` (`python`, `c`, `cpp`, `javascript`, `typescript`, `java`, `kotlin`, `go`, `bash`), `code`, `stdin` |
| `agent_confirm_reply` | the answer to **Confirm before sending** | `cid`, `send` |
| `thumb`, `problem_text` | a screen to draw a region on; **Problem text** of an answer | `id` for `problem_text` |
| `gpu_release`, `gpu_load`, `gpu_load_cancel` | giving the GPU back, **Load to GPU**, stopping that load | |
| `llm_pull` | **Download** on the Local model card | `model` |
| `history_clear` | **Clear history** | |
| `answer_delete`, `answer_restore` | **Delete** on an answer's head; **Undo**, or **Restore** in **Recently deleted** | `id` |
| `answer_purge`, `deleted_clear` | **Delete for good** on one answer in **Recently deleted**; **Empty** | `id` for `answer_purge` |
| `star` | **Star** on an answer; refused with a `notice` to that panel alone when `history.sqlite` does not hold the answer | `id`, `starred` |
| `terms_find` | **Find terms** in **Pick from text**, under **Extra terms**; answered with `terms_found` | `text` (up to 64 KB of UTF-8, read and let go), `ask` (a number the answer says back, so that a late answer to an earlier **Find terms** is not shown for a new text) |
| `verdict` | **Right** or **Wrong** on an answer; refused as `star` is | `id`, `verdict` (`right`, `wrong`, or null to take the mark off; a message without it changes nothing) |

### HTTP

| Route | What it gives |
|:---|:---|
| `GET /` | the panel, and its files on every other path |
| `GET /health` | the state: `version`, the analyzer, the agent and its label, sign-in, capture, pause, `runner` (configured and responding), `activity` (what runs) |
| `GET /stats` | totals, recent response times and log size |
| `GET /heard` | what was heard and kept: `days` (each with `day`, `n`, `first`, `last`), `day`, and the `lines` of that day or the newest (`ts`, `secs`, `lang`, `text`; of a longer day its last 20,000) |
| `GET /history`, `GET /history/days` | the answers kept, newest first (`day`, `q`, `kind`, `starred=1` for the starred ones only, `limit`), each with its `starred` and its `verdict`; and the days that have some, with how many answers are `starred`, whether anything heard is kept (`heard`), how many **Recently deleted** holds (`deleted`) and for how many days (`deleted_days`) |
| `GET /history/deleted` | **Recently deleted**, the latest deleted first: each answer as `GET /history` gives it, with `deleted` and `until`; and `days` |
| `POST /capture/quit`, `POST /capture/restart` | asks the capture program to end or to restart (`./sidenote capture-stop`, a deploy); refused from a page |
| `POST /server/stop` | asks the server to close down by itself, as the app does when it quits (Windows has no SIGTERM); only with the token the app started the server with, in `X-Sidenote-Stop` |
| `/api/v1/...` | the API: what the panel shows, each of its messages as a route, and what the panels are sent as Server-Sent Events (`GET /api/v1/events`); its routes are listed at `GET /api/v1` and in [API](API.md) |

### Code runner

The server reaches it through `/sock/runner.sock` under compose, and over TCP with a token on Kubernetes.

| Request | Answer |
|:---|:---|
| `POST /run` with `lang`, `code`, `stdin`, `timeout` | `ok`, `stage`, `exit`, `stdout`, `stdout_truncated`, `stderr`, `stderr_truncated`, `timed_out`, `output_limited`, `elapsed`; or `{ok: false, busy: true}` when the previous run does not end within 15 s |
| `POST /run` with `stdins` (1 to 8 inputs) in place of `stdin` | one compile and a run on each input: `runs` (one result as above per input) beside the last run's fields, or the compile's failure |
| `GET /health` | `ok` (false once a run's leftovers could not be removed: the runner then ends with exit code 3 a second later, and what starts it starts a clean one), `service` (`runner`), `busy` |

### Speech service

`server/speech_service.py` ([note 143](DECISIONS.md#note-143)), which the server reaches at `SIDENOTE_SPEECH_URL`
(`http://speech:8779` under compose, the chart's Service under Kubernetes) and nothing else does. The sound is 16-bit
mono PCM in the body, a minute at most (413 past that). Nothing heard is written to its log.

| Request | Answer |
|:---|:---|
| `GET /health` | `ok`, `service` (`speech`), `version`, `available`, `model`, `live_model`, `language`, `wanted` (the model asked for last), `loading` (the one being loaded), `error` and `failed` (the last failure to load, and its model) |
| `POST /load` with `model` (`""`: `SIDENOTE_WHISPER_MODEL`, else one the panel offers or the environment names), `restore` and `defer` | at once, the health's fields and `asked` (the model's name there): 200 when it is in use already, else 202, and the service's one loader fetches it (the first time) and loads it beside the one in use, which goes on hearing. The client follows the load in `GET /health` until the model is in use, `failed` names it (the reason in `error`, the one in use staying), or another is `wanted`. 400 for a model not offered. `restore`: a client's model back in a service found without one, taken only while none is in use, loading or asked for; `defer`: the server's start, taken only while no other model is loading or asked for. Either one not taken answers 200 with the health as it is: the model in use, and the one `wanted` there. A server of 0.14.1 asks with `model` alone and is answered as that release's service answered: once the load is settled, the health, 500 with the reason, or 409 when a later model was asked for |
| `POST /segments?sr=16000` | `spans`: the speech in the sound, as `[start, end]` sample pairs; 409 with no model loaded |
| `POST /transcribe?sr=16000&live=0` | `text`, `last_language` (what it was read as), `language`; `live=1` reads it with the live line's model; 409 with no model loaded |
| `PUT /language` with `value` (`auto`, `ko`, `en`) | `language` |
| `PUT /hints` with `hint` (the built-in term lists, or null) and `extra` (the person's **Extra terms**) | `ok` |

A 409 for no model is a service that started again: the server's client loads its own model there again (`restore`),
gives it the language and the terms again, and asks once more. A load the service lost by starting again while the client
followed it (nothing in use, loading or asked for) is asked for again. While no one speaks the server looks at `GET /health`
every 10 seconds: a service that does not answer is speech `down`, one with no model gets the client's back (loaded in a
thread of its own, the look going on meanwhile), and one
running another model than the server's (a load the server stopped waiting for) gets the server's again. Every one of Sidenote's own services answers `GET /health` with `ok`
and `service`: the server (`server`, with `version`), this one and the code runner.

## Security

| What is protected | Against | How | Where |
|:---|:---|:---|:---|
| The screen thumbnails, the speech heard and the switches | any page open in the browser, which can open `ws://127.0.0.1:8777/panel`; DNS rebinding | a WebSocket only with no Origin or an Origin equal to its Host; any request only with the Host `127.0.0.1` or `localhost`; refusals recorded as `refused` events | `same_origin`, `PeerGuard` in `server/guards.py` ([37](DECISIONS.md#note-37)) |
| The server | a client beside it: code in the runner, another container or pod | connections only from the published port's gateway and from its own container, with nothing looked up by name; loopback alone on Kubernetes and in the app | `PeerGuard` ([37](DECISIONS.md#note-37), [87](DECISIONS.md#note-87)) |
| The panel page | an answer that repeats hostile text from the screen | DOMPurify keeps out images, media, svg, iframes, forms, styles and the `style`, `srcset`, `id`, `name` and `data-*` attributes, and `class` keeps only `language-*`; math goes back as text nodes; a diagram is mermaid's SVG (`securityLevel: "strict"`) shown as an `<img>` | `panel/app.js` ([18](DECISIONS.md#note-18), [28](DECISIONS.md#note-28), [52](DECISIONS.md#note-52)) |
| What the panel loads | a CDN that changes, breaks or records each load | the libraries and fonts pinned and sha256-checked when the image is built, then served by the server; CSP `default-src 'none'` with `script-src 'self'` and `frame-ancestors 'none'`; nosniff, no referrer, COOP and CORP, no camera or microphone | `docker/vendor.json`, `docker/fetch_vendor.py`, `SecurityHeaders` in `server/guards.py` ([38](DECISIONS.md#note-38)) |
| The PC and its network | code a model wrote, run for a check or by **Run** | the runner has no network and takes one run at a time, each compile and run as a user of its own, under rlimits and a time limit; output over 8 MB stops a run; what a run leaves is removed; a read-only root, 128 processes, 1 GB, 2 CPUs; a token for every run on Kubernetes | `runner/runner.py`, `compose.yaml` ([47](DECISIONS.md#note-47), [87](DECISIONS.md#note-87)) |
| The screens and speech the local model reads | leaving the PC | the local model is on `llmnet` (`internal: true`), with no route out; models come in through `llm-pull` | `compose.yaml` ([48](DECISIONS.md#note-48)) |
| People's likeness on the screen | going to a model, the agent or a thumbnail | faces found and painted over before anything reads the screen (**Cover faces**, on by default) | `server/faces.py`, `prepare_frame` ([85](DECISIONS.md#note-85)) |
| A password manager or a private browser window on screen | being sent at all | no screenshot is taken while a window on screen has a word of **Skip windows** in its title or its program's name; the title and the name stay in the capture program, and only `skipping` and `skip_limit` go out | `FrontWindow`, `screen_loop` in `client/capture.py` |
| Personal data on the screen | a search, a page address or a problem written out from the screen | a number shaped like personal data stops the search, the page read or the written-out problem; the local model solves instead | `personal_data` in `server/personal.py`, read by `server/pipeline.py` and `server/analyzer.py` |
| A resume, a job posting or notes pasted into **Pick from text** | being kept, or passed on | read on the server and let go: no file, log line or event holds it or its terms, and the terms go to the panel that asked alone, never to the other panels or the readers of events; the panel drops the text once its terms are added, or as the area or the sheet closes | `terms_find` in `server/app.py`, `server/terms.py`, `termsPick` in `panel/app.js` ([131](DECISIONS.md#note-131)) |
| The private network | the server reading a page for the model | pages are read from public addresses only: the name is resolved once, every address it gives must be public, and the connection goes to one of those addresses (a name that resolves elsewhere by the time of the connect gets no request) | `allowed_url`, `public_backend` in `server/search.py` |
| This PC's agent setup | the CLI in the container | Claude Code reads none of the PC's settings, hooks, plugins, MCP servers or skills and keeps no sessions; Codex reads none of its config or rules; the container's config backups and process registry stay in its own scratch space | `claude_args`, `codex_args` in `server/agents.py`, `compose.yaml` ([23](DECISIONS.md#note-23)) |
| The host | a container gone wrong | all capabilities dropped but the few each needs, `no-new-privileges`, read-only roots, caps on processes, memory and CPUs, no core dumps | `compose.yaml`, the chart's `values.yaml` ([39](DECISIONS.md#note-39)) |
| The settings, the capture program and the server itself | a page in the browser posting to the server | the API's changes take only a JSON body (`Content-Type: application/json`), which another site's page cannot send without a preflight this server refuses (a `403`, with no CORS headers), and refuse any Origin but the server's own (403); `/capture/quit` and `/capture/restart` refuse such an Origin too; `/server/stop` takes only the token the app gave the server | `api_refused` in `server/api_support.py`, `ask_captures` in `server/app.py` |
| The account the agent signs in as | the logs and the status pages | it goes only to the panel (`panel_engines`), not to `/health`, `/stats` or the logs | `server/app.py` ([97](DECISIONS.md#note-97)) |
| The panel, and what this PC tells GitHub | a reply to the release check that is not a release, or a page it links to elsewhere | the request carries no token and only Sidenote's version; of the reply only the tag's three numbers reach the panel, and its page only when it is under this repository's releases (checked by the server and again by the panel); drafts and pre-releases never count; `SIDENOTE_UPDATE_CHECK=0` makes no request | `server/updates.py`, `releaseLink` in `panel/app.js` |

## Limits and next steps

| Limit | What it means |
|:---|:---|
| Capture is started and stopped by hand | while it runs, the capture program keeps reading the screen and sound; nothing starts by itself and nothing stays resident |
| The duplicate check reads no text | it compares inside the problem region, so the next problem on the same template is caught, but a new problem outside the region while the old one stays in view is not solved by itself (**Reanalyze** solves it) |
| Cost is not optimized yet | most of a Claude Code call's cost is its own cache creation, so the model's price is the only lever; a Codex login reports no price at all |
| Real-model tests need this PC's login | the regression tests that call Claude Code run in a container with this PC's `~/.claude` bound, and are skipped when it is not signed in |
| The local model wants the GPU to itself | under WSL2 the runtime does not see other programs' GPU memory, so a busy GPU shows as slowness (the 26b generated 4.6 times slower beside another program writing 8 GiB of GPU memory); an answer under half its model's usual rate (`.pace.json`) moves to **Model when the GPU is busy** for 30 s (`SIDENOTE_LOCAL_BUSY_HOLD_SEC`), doubling up to 10 minutes while the GPU stays as busy |
| The problem box | the agent's crop and the thinking pass's zoom are cut from `REGION` with a margin of 15% on the left and 6% elsewhere, inside the window that shows most of it; a box of 80% of the screen or more, one mostly over the wallpaper, or one more than a fifth covered by other windows places nothing. Over 3 runs of 30 screens, 63 of 66 cut boxes held the whole problem and none held a pixel of another window. On a landscape screen 3200 px or wider with no usable box, the thinking pass gets the screen's two halves (the 4K desktop right 8 of 8 times, against 0 of 4 without). A box standing on end was written y first, and is read the other way round ([note 107](DECISIONS.md#note-107)). |
| A screen with nothing to solve takes about a second | 1.2 s median in use with the 26b, and 0.7 s on an idle GPU, with two runtime slots (`SIDENOTE_LOCAL_SLOTS`, about 740 MiB of GPU memory each); one slot took 0.98 to 1.49 s after a thinking pass, and three made every request slower in a later run |
| A thinking pass can reach the output limit | `SIDENOTE_MAX_TOKENS` (8,000) covers the local model's thinking and answer together; a pass that ends there with little answer is answered once more with thinking off, from the end of its reasoning, and labeled `cut` |
| Next | horizontal scrolling and 2D stitching |

## Terms

| Term | Meaning |
|:---|:---|
| Fast pass (also the first pass) | the local model's first look at a problem: it writes the `TYPE`, `ROUTE`, `ANSWER` and `REGION` lines and answers at once what it can (`LocalLlmAnalyzer.fast`) |
| Thinking pass | the local model's second pass, with thinking on and the problem cut out at full resolution, for a problem the fast pass says needs reasoning (`LocalLlmAnalyzer.deep`) |
| Handoff | the fast pass brought no token within `SIDENOTE_LOCAL_FIRST_TOKEN_SEC` (6 s) while the agent could take the problem, so the agent gets it ([note 54](DECISIONS.md#note-54)) |
| The watching | the analyses Sidenote starts by itself when the screen changes or speech is heard, as against what the user asks for (**Reanalyze**, a question, a drawn region) |
| Problem region | the `REGION` line of an answer, `x0 y0 x1 y1` in percent of the screen: where the problem is, and what the change watch compares ([note 21](DECISIONS.md#note-21)) |
| Payload | what is sent to the agent, chosen with **What is sent to the agent**: **Problem area** (a crop), **Problem text** (the problem written out by the local model) or **Whole screen**; `Outcome.sent` lists it |
| Spend brake | `pipeline.Spend`, which holds back what the watching sends to the agent: for five minutes after six empty answers in a row, and while the last hour's cost is at **Hourly cost limit**; what the user asks for goes through |
| Stand-in | the local model answering while it is switched off, because the agent is at a limit or signed out (**The local model stands in at a limit**, [note 89](DECISIONS.md#note-89)) |
| Repeat | a problem seen again, known by its picture or its words, which ends the analysis without solving it again ([note 88](DECISIONS.md#note-88)) |
| Example check | running a coding answer on the problem's own examples, with one retry after a failed example (`codecheck.py`) |
| Right column | the cards beside the thread (the connections, the screen, the contents, the sums); the code calls it the rail (`.rail`, `fitRail`) |
| Thread (also the notebook) | the answers in the panel, oldest first ([note 27](DECISIONS.md#note-27)) |
| Known-answer set (also the bench) | real screens and spoken questions with known answers, run against the engines to measure a change ([DESIGN-local-first.md](DESIGN-local-first.md), sections 2 and 11) |

## Design decisions

The reasons behind the design, with the measurements, are in [DECISIONS.md](DECISIONS.md): numbered notes, each under
the first of its topics. A note that a later one replaces says so on its first line.

- [Capture, change detection and when an analysis runs](DECISIONS.md#capture-change-detection-and-when-an-analysis-runs)
- [Choosing who answers (routing, handoff, spend) and what is sent](DECISIONS.md#choosing-who-answers-routing-handoff-spend-and-what-is-sent)
- [The local model and the answer prompt](DECISIONS.md#the-local-model-and-the-answer-prompt)
- [The agents](DECISIONS.md#the-agents)
- [Code checks](DECISIONS.md#code-checks)
- [The panel](DECISIONS.md#the-panel)
- [Speech](DECISIONS.md#speech)
- [Security and isolation](DECISIONS.md#security-and-isolation)
- [Deployment and packaging](DECISIONS.md#deployment-and-packaging)
