# Changelog

What changed in each release of Sidenote. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and versions follow [Semantic Versioning](https://semver.org/): a release that adds something raises the minor number, one
that only fixes raises the patch number. Each release's section here is its release notes.

## [Unreleased]

## [0.16.0] - 2026-12-27

One line installs Sidenote, and the same line updates it.

### Added

- **An installer for each system**, attached to each release: `irm …/sidenote-server-0.16.0-windows-installer.ps1 | iex`
  in PowerShell, `curl -fsSL …/sidenote-server-0.16.0-macos-installer.sh | sh` on a Mac and `…-linux-installer.sh` on
  Linux, as the README's quick start gives them. Each downloads its release's app, checks it against the release's
  checksum, puts it in place for this user and starts it: in `%LOCALAPPDATA%\Programs\Sidenote` with a Start menu
  entry, in `/Applications` (or `~/Applications`), or in `~/.local/lib/sidenote` with an entry in the desktop's
  applications menu. `SIDENOTE_INSTALL_ONLY=1` installs it without starting it.
- **Run again, it updates**: the Sidenote that runs from that place closes down first, as **Quit Sidenote** does, and the
  new app takes its place. A download that fails or has another checksum changes nothing.

### Changed

- The README's quick start is the three installer lines, in place of the commands that unpacked each zip. The zips are
  still attached, and the user guide still says how to install from them.

A Mac's own release: its sound with no driver, its permissions said and kept, and private browser windows left out there too.

### Added

- **The sound a Mac plays is captured as it is**, with no driver and no change to the output: macOS hands it over under the
  permission the screen has. Before, it took a loopback driver such as BlackHole, and even then no sound was recorded, as
  Core Audio refused what the program asked for. `--audio-device` still names an input.
- **What macOS has not allowed is said, and the capture begins by itself once it is.** Without Screen Recording the program
  sent the bare desktop picture as the screen. Now nothing is sent; the panel's cards and band and the menu bar icon name the
  permission, with a way to the right page of System Settings, and nothing has to be opened again.
- **Private windows of Chrome, Edge and Safari are skipped on a Mac**, where their titles do not say what they are. It takes
  **Accessibility**, asked for from **Allow Accessibility…** in the menu bar icon; until then a note under **Skip windows**
  says they cannot be told. The default words gain Safari's in Korean.
- The app on a Mac and on Linux takes `SIDENOTE_*`, `CLAUDE_CONFIG_DIR`, `CODEX_HOME` and the proxy settings from your login
  shell, beside its `PATH` (not a SOCKS proxy, which the CLIs cannot use).
- With Docker on a Mac and Ollama for Mac, the panel's **Local model** card can download a missing model.

### Changed

- The Mac apps are signed with one certificate of the project's own, so Screen Recording stays allowed across updates from
  this release on. Coming from 0.14.5 or older it has to be allowed once more: take Sidenote out of the list with **−** first.
  macOS still asks about an app a browser downloaded.
- On a Mac the panel, the launcher and the menus say the menu bar icon where they said the tray icon, and the list of keys
  names Control, Option and Command.
- The guides' commands can be pasted into a Mac's Terminal as they are: its shell took the words after them for arguments.
  **Docker on a Mac** has a section of its own, with Ollama set up before `install`.

### Fixed

- On a Mac, the screen was sent at half its sharpness from a Retina display, and kept the old size after a display was
  plugged in or changed its resolution.
- A locked or sleeping Mac, or one with another account in front, was captured as a screen.
- On a Mac the app never heard of a new release and showed no plan usage: it checked the servers' certificates against a file
  that is not there.
- Claude Code's plan and usage are read from the Mac's Keychain, where its login is.
- A second account's app on one PC opened the first account's panel. It runs beside it now, on a port of its own.
- Opened again right after it was ended by force, the app left nothing running.
- On a Mac, the app opened again in the second after a quit did not start, as with **Quit & Reopen** in System Settings.
- With a proxy set in the environment, the model's server on this PC was asked through it and seemed not to answer, the
  capture program did not connect, and a SOCKS proxy kept the server from starting.
- The app started Ollama at the address `OLLAMA_HOST` names for the `ollama` command, where the server does not look.
- In the app, **Download** on the **Local model** card did nothing for a model Sidenote has no profile of: the card gives
  Ollama's own command for it.
- The app quit from its icon while its server was still starting opened the panel first and ended only then.
- The app on a Mac could run out of open files with many connections.
- A sound device that stops answering no longer holds the sound capture for ever.
- A CLI of Claude Code or Codex that ends before it has read the question is told by its own error instead of "Broken pipe".
- With a model server of one's own, the panel, `./sidenote status`, `doctor` and Maintenance name its address in place of
  commands that cannot help, and `up` removes the model container it no longer uses.
- `./sidenote capture` on a Mac or Linux no longer says the capture started when it ended at once.
- `./sidenote restore` takes a backup that Safari has unpacked to a `.tar`, and a backup made on a Mac holds no stray files.
- In Safari, a dropdown takes the keyboard when it is clicked, Escape that ends a syllable being typed closes nothing, and a
  file saved after Safari's question is not lost.

## [0.14.5] - 2026-12-01

Fixes from a look over the whole of Sidenote: what the server could not take, what the launcher started and left, the
panel's keys, and the guides.

### Fixed

- A problem read aloud for 60 to 90 seconds was lost where speech runs as its own service (compose, the chart): the
  service refused more than a minute of sound, and the server took the refusal for nothing heard.
- A settings file holding JSON that is no object (`null`, a list) stopped the server from starting; it is set aside with
  a line in the log.
- Sound sent at a rate no speech model takes (from a foreign or broken client) grew the server's memory with every message,
  and a screen of far more pixels than any screen was decoded whole: one picture of 12,000 by 12,000 took 1.2 GB. Such
  sound is left out, and a screen or a scrolled page past the pixels of three 8K screens is refused before it is decoded,
  with a notice in the panel.
- `./sidenote capture --up` stops the server it brought up when the capture program does not start, and when the capture
  ends in the terminal (Ctrl+C, `--once`, a failure): the server stayed up with nothing to end it.
- `./sidenote uninstall --data` removes the log folder, which a lock file left by every `down` kept there.
- A Claude Code answer cut short as it was being sent no longer writes an error to the log.
- The history's write-ahead log goes into its file as the server ends, where it stayed beside it at a few megabytes.
- The welcome's headline and subtitle no longer end on one word alone on a phone.
- `/` held down a moment no longer types slashes into the contents' search.

### Changed

- **Export** and **What was heard** say what they open beside their icon.
- `q` takes the keyboard to the question box; the list of keys and the guide name it.
- The guide says how to update the app and how to remove it, with what stays behind, names seven more settings and the
  capture card's key as the panel shows it, and pictures the panel's parts as they are now; the README names the model
  for an 8 GB GPU.

## [0.14.4] - 2026-12-01

Fixes for speech in the desktop app and in the speech service, the speech service as the launcher and the chart start
it, and the panel's older answers, flows, menus and notices.

### Fixed

- In the desktop app, and with `SIDENOTE_SPEECH_URL` empty, a Speech model replaced while no sound came stayed in memory
  until sound came again: 2.0 GB where 1.2 GB.
- A Speech model chosen while the server was starting, which then could not be had, left no speech at all until the
  server started again: the saved model it goes back to is now loaded.
- During a chart's upgrade or a rollback, a server and a speech service a release apart agree on a load: a 0.14.1 server's
  start no longer finds the service without a model, and this server waits up to 30 minutes for a 0.14.1 service's load,
  where it gave up after two minutes and the model was loaded there all the same.
- A speech service that stops answering while the server loads its model there is said as down at once, and the
  server's look at the service goes on while a model is loaded there again.
- `./sidenote up` starts the speech service whenever the server asks it: with `SIDENOTE_AUDIO` or `SIDENOTE_TRANSCRIBER`
  set empty in the shell over an off value in `.env`, and with a `.env` address built from its other values. A compose
  file with no speech service no longer stops `up`.
- `./sidenote status` points at `./sidenote logs speech` only for the speech service it starts, and at
  `SIDENOTE_SPEECH_URL` for another.
- The Helm chart makes no speech service while `server.env` turns speech off or points `SIDENOTE_SPEECH_URL` elsewhere:
  its pod sat idle with its memory requested.
- Older short answers, multiple choices and math results, open at any age since 0.14.3, draw their formulas, highlighting
  and flows as they come near the view, their words there at once: two hundred of them, brought by a picked day or
  **Load older answers**, took about 12 seconds to show, and now take under 3.
- The last step of a flow drawn from code breaks a long name inside its box, where it ran past the card's edge on a phone.
- The date and type lists and the **Export** menu beside the Contents key open under their key in the right rail too, where
  they could open over it and the card's title, and close when the page is scrolled, where **Export** stayed open over the
  Contents' rows.
- A notice stands on the cards' edges where it nearly met them: a long one at a tablet's width, and a short one under the
  bar beside a fault's band.

## [0.14.3] - 2026-11-26

Fixes for the panel: an older short answer keeps its working under it, a flow's arrows stay with their steps on a phone,
and the Contents' menus at a phone's foot open under their key.

### Fixed

- A short answer, a multiple choice and a math result keep their working under the answer at any age, where older ones
  folded to the answer alone: "Yes." or "③" with nothing of why. A summary or an approach still folds, as it reads on its
  own.
- A flow of steps wrapped on a phone keeps each arrow at the end of the step before it, where a line could begin with an
  arrow and the one before end with none.
- The Contents' Export menu and its lists of days and types, opened at the foot of a phone's window, open under their
  key: by the page's length they opened over it, across the top edge of the Contents' card.

## [0.14.2] - 2026-11-26

Fixes for the speech service and the panel: speech is said as down when its service stops answering, a choice of speech
model holds through a restart or a late start, the service gives its memory back, and older answers are reached past the
200 the page holds.

### Changed

- A speech model is asked for, then followed: the speech service answers the server's ask at once and loads the model in
  a loader of its own, and the server follows the load in the service's health. A download longer than the server's wait
  left the two on different models, and a service that started again lost a load the server was waiting on.
- Capture connection's keys have the names of the tray's items that do the same: **Restart capture** and **Quit** (they
  were **Restart** and **Quit the program**).
- `./sidenote up` starts no speech container when the server does not use one: speech off, or `SIDENOTE_SPEECH_URL` set
  empty or to another service. The server takes `SIDENOTE_AUDIO` and `SIDENOTE_TRANSCRIBER` from the environment as well
  as from `.env`, as the speech service and `./sidenote` do.

### Fixed

- When the speech service stops answering, the panel, Maintenance and `./sidenote status` say so, and the Sound switch,
  the Heard card and the Paused band no longer offer speech; status says why its container ended, and which command
  brings it back. The server looks at the service every 10 seconds while no one speaks.
- A model chosen in the panel is kept when the speech service starts again during its load, when the server's start was
  still waiting for a late service, and when another is chosen while it is set up. The server keeps the language it set.
- A speech service that comes up after the server's two minutes of waiting, or a first download that failed, is asked
  again, 15 seconds later, then 30, then every minute: speech stayed off until the server started again.
- Changing the Speech model gives the speech service's memory back: twelve changes took it to its 5 GB limit, and it now
  stays at its two models' 1.2 GB. A model the one in use already holds, such as the live line's `small`, is shared.
- The speech service says why a model did not load, where it said "faster-whisper missing" for every cause, and loads
  only the models the panel offers. A service that refuses every call is in the server's log once a minute.
- A change of the speech language or the terms no longer holds up the server while the speech service writes a sentence
  down.
- The Helm chart passes `HF_HUB_OFFLINE` to the speech pod, and the guide for no internet says how to copy the speech
  models into the speech pod when upgrading from a chart before 0.14.
- In the panel, Load older answers goes back day by day past the 200 answers the page holds, where it took two days in
  turn, and after a day picked in the Contents or Starred, where it skipped the days between; a day of more than 200
  counts as done at 200. A flow of named steps written as code with arrows between them is drawn as a flow, each step in
  the code's letters. The pause band offers to solve what was heard only with a capture program connected or words
  heard, and in Korean names the key as the failure card does.
- Smaller panel fixes: the type badge at 821 to 1000 px, the dark theme's switches that cannot be used, the New answer
  pill's place in the question bar, a failure's date on a phone, the screen card's title in one column, the mark of
  Capture connection's From another PC, and a notice under the bar on a phone. The note under a screen card that cannot
  skip windows says what the desktop does not tell, and no longer advises.
- The guide's parts table, its diagram of the three ways to run Sidenote and the architecture guide show the speech
  service.

## [0.14.1] - 2026-11-24

0.14.0's changes, released with every file: its release checks failed on a four-core machine, so 0.14.0 was never
published.

### Fixed

- The release's own checks started the speech service with its 6 CPUs on a four-core machine, which Docker refuses, so
  0.14.0 was never published; its changes, in 0.14.0's section of `CHANGELOG.md`, come with this release.
  `./sidenote up` brings the limit down to the machine's cores and was never affected.
- With no internet, the speech service is told so as the server is (`HF_HUB_OFFLINE` in `.env`, as the guide writes
  it), and reads the bundle's models without asking for them.

## [0.14.0] - 2026-11-24

The speech model runs as a service of its own, beside the server, and the server's code is split into modules that each
hold one part of it.

### Changed

- Under Docker the speech model runs in a container of its own, `speech` (`server/speech_service.py`, the server's
  image): the server sends it the sound and gets the words back. Its threads, its models and their loading have their
  own CPU and memory (`SIDENOTE_SPEECH_CPUS`, `SIDENOTE_SPEECH_MEMORY`), and when it ends the server, the panels and the
  answer being written go on: it is started again, and the server loads its model there again with no restart of its
  own. `SIDENOTE_CPUS` no longer limits the speech model, and with the server's 8 GB the two may use up to 13 GB. It
  has no port on the PC, and only the server reaches it. `SIDENOTE_SPEECH_URL` empty runs the model in the
  server's container, as before; the desktop app keeps it in its own process.
- The Helm chart deploys the speech service as a Deployment with a Service only the server's pods reach, and a claim
  of its own for the models (`speech.enabled`). For no internet, the guide unpacks the speech models into its pod.
- Every service of Sidenote's own answers `/health` with `ok` and its name (the server and the speech service with
  their release too). `./sidenote status` says whether speech is on, still loading or failed, and
  `./sidenote logs speech` follows the speech service's log, which never holds what it heard.
- The server's code is in modules by what each does: the screen's preparation (`frames.py`), who may talk to the
  server (`guards.py`), the code runner's client (`runner_client.py`), the API's shared parts (`api_support.py`) and
  the speech service's client (`transcriber.py`), beside the server itself (`app.py`).
- The architecture guide and its diagrams show the speech service, its requests and what each service may reach.

## [0.13.2] - 2026-11-24

0.13.1's changes, released with every file: the Windows app builds again.

### Fixed

- The Windows app's build carries the modules of the tray menu it draws (`PIL.ImageEnhance`, `tkinter.font`), as the
  capture program's build does since 0.13.1. The app's own check, new in 0.13.1, runs the menu's imports and stopped
  that build, so 0.13.1 was never published; its changes, below, come with this release.

## [0.13.1] - 2026-11-24

A follow-up never sends the room's speech to the agent, the Sound card says why there is no speech, and the desktop app
shows its tray icon as it starts.

### Fixed

- A follow-up about a spoken question that the agent took over from this PC's model could carry the whole run of speech
  heard, other voices too, to the agent (since 0.13.0). The agent gets only the question cut out of it, as the problem
  went; what was heard stays with this PC's model.
- A follow-up this PC's model answered after the agent failed says so on its card, with why, and a rejected sign-in marks
  the agent signed out, as on a problem. When the agent declined and this PC's model then failed, the agent's reply
  stands; when both fail, both are said.
- The Sound card, the guide's sound step and the settings said "Off on the server: SIDENOTE_AUDIO=1" while the speech
  model loaded (3 to 15 s at each start), after it failed to load, and with no transcriber. Each is said as
  **Maintenance** says it, with a key to the server's log for a model that did not load.
- The header's signals are grey for an agent switched off and for speech the server was started without, as their cards
  are. **Last screen** on the screen card follows the first screen with the sound off too.
- A "not solved" note on the **Heard** card stands at the end of its own sentence, where on a line of its own it read as
  the heading of the next question.
- The contents count against the answers kept ("40/135") and end with a key to the older ones. After the newest answer is
  deleted, the question box says so rather than that the server restarted; its example shows under a multiple-choice
  answer only.
- **Paused** offers **Reanalyze** for what was heard only with speech on at the server. The key to **Capture connection**
  has that one name everywhere, and in one column the screen card's picture fills its box.
- **Reanalyze** pressed again before it starts gives every press the one id the answer comes with.
- A rest of minutes for too many requests is not said as a usage limit; a rest the plan's meters cannot see stays after
  a restart. A later run of speech is not held behind a question that only waits on **Send**, and **Continue** loads the
  model the next question uses.
- `./sidenote gpu off` twice keeps what the first found, and a broken record no longer stops `gpu on`.
- The Windows app's and capture program's drawn tray menu could not open from the built programs: two of its modules were
  left out of the builds (since 0.10.0). The builds now check that the menu's imports load.
- The desktop app showed nothing for 10 to 15 s while its server started: its tray icon comes at once and says it is
  starting. Another program on its port that speaks no HTTP no longer ends it with a traceback, and a problem starting
  is a page of the product's own in the browser rather than the system's box.
- On Linux's plain X tray, which has no menu, a click opens **Capture connection**, with Restart and Quit, and a server
  that is off is said in a desktop notification. Started on its own a second time with nothing to show its lines, the
  capture program opens the panel of the one that runs, and it names no `./sidenote` command.
- `./sidenote capture --up` on Linux names `./sidenote down` when it brought the server up. A shortcut start that failed
  at Windows' Python paints no step red, its **Still starting** title fits beside the release tag, and a start in a
  window of its own on current WSL waits for Enter after a failure again.

## [0.13.0] - 2026-11-24

Spoken questions are not dropped while an answer is being worked out, a follow-up is answered while either engine can,
and Continue puts this PC's model on the GPU before the first question.

### Changed

- **Continue** puts this PC's model on the GPU when it is not there and the screen or Solve spoken problems can start an
  analysis, as **Load to GPU** does, so the first question does not wait for the whole load. A **Pause** between two
  Continues no longer stops the load the last one started.
- The agent's rest on its plan's limit ends when the plan's meters, read fresh, show room in every window, rather than
  at the time the agent named. When the limit comes back after that, the rest keeps its own time.
- Answers this PC's model wrote while the agent rested on its limit say on their card that the problem was not sent to
  the agent, for its usage limit.
- The help under each setting is one or two short phrases, and the first screen has no row of tips.
- `./sidenote gpu on` puts back what `gpu off` changed, and leaves **The local model stands in at a limit** as it was.
- **Maintenance** writes the agent's limit as the panel does (`11.26(목) 10:00 AM까지 사용 한도`).

### Fixed

- A spoken question still being worked out (a thinking pass writes no answer words for 20 to 80 s) was stopped by a
  later, different run of speech and never asked again. It is let finish, and the newer one is asked after it.
- A follow-up about the agent's answer ended in an error, or showed the agent's refusal, when the agent failed, timed
  out, reached its limit or declined, with this PC's model on and never asked. This PC's model answers it.
- A follow-up about a spoken question this PC's model answered carries the question heard.
- The agent's own timeout is said as no answer in time, on the card and in the notice, where it was "error" or its
  English words; an overloaded API is said as overloaded servers, not a usage limit.
- After the GPU was found busy, the large model was taken off the GPU with 10 s of a 30 s hold left, only to load again
  for the next question. It stays on for a hold that is nearly over.
- The local model card's tokens per second count a thinking answer over its whole time; they read 236 for answers
  written at 31 to 100.
- The **Paused** band says what **Reanalyze** takes with the screen off (what was heard); with the GPU failing while the
  agent rests on its limit, the bands no longer say to turn on an agent that is on, nor that the model does not respond.
- The contents' list of days stays inside its card, where it covered the answer beside it; a card a lost connection cut
  says to try again once the connection is back; **Maintenance**'s chosen chips are filled, and its restore command
  names the backup as it was saved; a follow-up's answer label lines up with its line.
- `./sidenote capture --up` checks the capture packages before it starts the server, which a failed start left running.
  The capture program started on its own, for a server on another PC or in a cluster, no longer names `./sidenote`
  commands. On a Mac with Docker, the launcher points at Ollama for Mac rather than at a model for the CPU.
- The user guide says how to have Sidenote's settings on an Ollama its installer started, how to start capture again
  after allowing Screen Recording with Docker on a Mac, and installs the capture program's wheel in a virtual
  environment.

## [0.12.3] - 2026-11-24

The line of why the other engine answered says no "Error" where an answer kept no reason.

### Fixed

- On an answer kept before 0.12.2, or one held back by the spending brake, the line of why the other engine answered
  says what happened (the agent failed, the problem was not sent to it, this PC's model failed) and leaves out the
  reason it does not have, where it said "Error" in its place. When the agent declined and this PC's model then failed,
  the line says what failed of the model.

## [0.12.2] - 2026-11-24

An answer the other engine took over says why on its card, and the README's quick start is shorter.

### Changed

- The README's quick start is shorter: two or three lines for each system, the Mac's Screen Recording in a sentence,
  and what each way needs, the everyday commands and the capture program on its own left to the user guide.

### Fixed

- An answer the other engine took over says why on its card, under the line of who answered: that the agent declined or
  gave no answer, what failed when it failed, why the problem was not sent to it, or what failed of this PC's model.
  It was said only in a notice that passed, so an answer read later gave no sign of it. A refusal is said as such,
  without the agent's own words on why.

## [0.12.1] - 2026-11-20

When the GPU under this PC's model fails, the agent answers in its place, and the panel says what failed and what
resets it.

### Fixed

- When the GPU under this PC's model fails (a memory error it cannot correct, or the model's server dying on a CUDA
  error), the agent answers every problem: the one that found it, from what it would get with no local model, and the
  ones after without the model being tried again. The model's card, a band, **Maintenance**'s checks and
  `./sidenote status` say the GPU failed, that restarting the PC resets it, and who answers meanwhile. The server reads
  the driver's recovery action with the GPU's other figures and uses the model again once the GPU works. Before, every problem tried the broken model first, then failed the agent
  by asking the same model to read the question out, and ended in an error.
- When the agent fails and this PC's model cannot be used either, the analysis says both, without trying the broken
  model again.

## [0.12.0] - 2026-11-19

Code answers come in a language you choose when nothing names one, Python by default.

### Added

- **Default code language** (Solver settings, Code; Python by default): the language a code answer is written in when
  nothing says which, as for a problem with no code editor and no code beside it, or one asked aloud. Java, C++,
  JavaScript, TypeScript, Kotlin, Go or C can be chosen instead, the languages the example check runs, Bash aside. A
  language the problem or the question names comes first, then one a code editor or code on the screen shows, and in a
  follow-up the language of the answer it follows. The local model and the agent are both told, only where nothing
  names a language.

## [0.11.2] - 2026-11-17

### Changed

- The capture program for a system with no build of its own is a wheel, `sidenote_capture-0.11.2-py3-none-any.whl`,
  in place of a zip of its files: `pip install` with its address installs the packages it needs with it and gives it a
  `sidenote-capture` command. `py3-none-any` is the wheel format's name for any Python 3 on any system.

### Fixed

- Without the agent, a first pass on a model just loaded that brings nothing in its 45 s is handed to the thinking pass
  on the same model, as it is with the agent, and no longer counts the GPU as busy. The first screen a new container
  served took 42 of those 45 s on the test PC; on a slower card or a 4K screen, the smaller model was loaded in the
  larger one's place.

## [0.11.1] - 2026-11-17

### Changed

- The release's files are named in lowercase alone: `sidenote-server-0.11.1-windows-x64.zip`,
  `sidenote-capture-0.11.1-macos-arm64.zip`, `sidenote-server-0.11.1-helm-chart.tgz`, `sidenote-0.11.1-sha256sums.txt`.
- The capture program's Python source is `sidenote-capture-0.11.1-python-any-os.zip`: the one file that runs on any
  system with Python 3.10 or newer and its packages, where each build runs on its own system with nothing installed.
  The panel points a server of an earlier release at that release's page, which lists its files under their names.

## [0.11.0] - 2026-11-17

### Added

- The capture program alone, built for Windows (x64), macOS (Apple silicon) and Linux (x64) with nothing to install:
  `Sidenote-Capture-0.11.0-Windows-x64.zip`, `Sidenote-Capture-0.11.0-macOS-arm64.zip` and
  `Sidenote-Capture-0.11.0-Linux-x64.zip`, for a PC whose screen goes to a server elsewhere. It sends to
  `ws://127.0.0.1:8777/ingest` unless `--server` names another, so a double-click starts it where the server's port is
  forwarded. The Python one stays for other systems, as `Sidenote-Capture-0.11.0-Python.zip`.
- The panel's Capture connection gives the build for the browser's system and the line that starts it, and a program of
  another release is pointed at the build for the system it runs on.

### Changed

- The release's files say which part they are: `Sidenote-Server-<version>-<system>.zip` is the app (the server with its
  panel and this PC's capture program), `Sidenote-Server-<version>-Helm-Chart.tgz` its Helm chart, and
  `Sidenote-Capture-<version>-<system>.zip` and `Sidenote-Capture-<version>-Python.zip` the capture program alone.

### Fixed

- The app for Linux hears the speaker sound. The sound library's files were left out of its build, so its capture
  program could only send the screen.

## [0.10.2] - 2026-11-17

### Changed

- The release's files are named for the release and for what they are: `Sidenote-0.10.2-Windows-x64.zip`,
  `Sidenote-0.10.2-macOS-arm64.zip` and `Sidenote-0.10.2-Linux-x64.zip` for the app, `Sidenote-0.10.2-Capture.zip` for the
  capture program on its own (its folder is `Sidenote-Capture`), `Sidenote-0.10.2-Helm-Chart.tgz` and
  `Sidenote-0.10.2-SHA256SUMS.txt`. The README's quick start downloads this release's files by name.
- The README shows again how Sidenote compares with the tools near it, and the everyday commands (start, stop, update,
  logs) in a folded table at the end of its quick start.

### Fixed

- An answer the local model writes in its first pass is no longer cut when that pass's 45 s run out while it is still
  being written and the agent cannot take the problem: it goes on to its end, unless it comes at under half the rate that
  counts the GPU as busy. With the desktop holding part of the card, a spoken essay question was cut there, the GPU
  counted busy, the smaller model loaded to answer it again from the start, and the larger one loaded again for the next
  question.
- An answer of the local model whose head came as a block of JSON shows its kind and its answer line on the card.

## [0.10.1] - 2026-11-13

### Changed

- What is chosen in the panel is marked in the blue pen, faintly: a pressed choice in the settings, the gear menu,
  Maintenance and Pick from text, the open tab of a sheet and the open step of the setup guide, the keyboard's ring, and
  the one key a sheet goes forward by (Next, Add to Extra terms, Download a backup). The cloud agent's name on an answer
  takes the same blue.
- A switch at rest in the settings (one off by default, such as Follow the changing screen) is grey, not red: red for
  off is left to the screen and sound switches on the capture card.
- Practice shows in the bar beside the release while it is on. Turned on, nothing on the page changed until the next
  answer came held back.
- Reanalyze named in a sentence (the paused band, a stopped or failed answer) is a key that reanalyzes, as the bar's does.
- Free GPU is an ordinary key while the GPU has room, and orange only while its memory is nearly full.
- Four bands or more are drawn a little lower each, so that five fit in their third of a 1366x768 window. Where they still
  do not, the box fades at its foot while a band is under it.
- On a phone the bands go with the page as it scrolls, unless one is a fault, which stays in sight under the bar.
- The README is shorter, with one table: the measurements and what each setup supports moved to the user guide's
  [What was measured](https://github.com/kanggu12/sidenote/blob/main/docs/README.md#what-was-measured), and the
  comparison with other tools to the local-first design.

### Fixed

- The gear menu's Maintenance has its own mark; a filled square stood in its place.
- A passing notice no longer hides a fault's band in the bar, such as Server disconnected: it stands beside the bands, or
  under the bar when there is no room.
- A long notice on a phone shows all its words, under the bar, where one line cut it short.
- After Delete and Undo, the keyboard is on the answer that came back, in view. It stayed on the next card's Delete key,
  where the next Enter deleted a second answer.
- A stopped or failed answer's code has no Run: it ends where the answer was cut off.
- Inline code in a table cell shows its tint, where its space read as gaps round it in brackets.
- A fix in **Maintenance** > **Checks** has a key that says where it is done and goes there: a section of **Solver
  settings**, the **Capture connection**, or the switch on the capture card.
- **Maintenance**: the API's errors in the panel's language and in the warning colour, an empty **Checks** said as such,
  **Errors** counting only the answers that ended in an error, the agent's limit with its date when it ends on another
  day, a model download still shown after a reload and not left as under way once it failed, and the spend line naming
  the answers with no head line.
- A backup whose download was cut short no longer leaves a copy of the history in the data folder.
- The API refuses an answer id no answer has had, or one deleted for good (404), for delete, put back, star and verdict,
  where it answered 200 and told every panel; `?days`, `?limit` and `?lines` are held to their ranges.
- `./sidenote report` leaves out a day of the server's own events alone, refuses `--days` under 1 and `-n` under 0, says
  when there is no log folder, and speaks the terminal's language, as `stats` and `events` now do.
- `--help` or `-h` after any command prints that command's lines of the help and runs nothing: `./sidenote down --help`
  stopped everything.
- The launcher no longer takes another program answering on the port for the server.
- The desktop app finds the agent's CLI however `SIDENOTE_AGENT` names it, keeps a CLI path given by hand and an analyzer
  mode that names its own agent (the Anthropic API ran as Claude Code), and a `SIDENOTE_PORT` that is not a number no
  longer stops it.
- `login` with the agent off says so; the commands printed to be typed again quote a path with a space; `backup` into a
  folder writes its file there; `events` and `report` with no log folder make none; `up` leaves no temporary file.
- With a window from **Skip windows** over the followed monitor, **Follow the changing screen** still moves to a new
  screen on the other monitors, and says it moved rather than that the window went; a capture that fails while following
  goes back to the chosen monitor and says so.
- The tray no longer says sound is captured when no sound device is open.
- Under the desktop app the capture program's lines name **Quit Sidenote** and the panel's **Capture connection**, not
  `./sidenote` commands; with `--no-auto-update`, a restart asked for at a quiet moment is said as not taken, where it
  said new code was deployed.
- A message the capture program cannot handle no longer ends its connection, and its line for **Join scrolled screens**
  calls the switch by that name.
- The setup guide's **Show the screen it receives** waits for a capture program, and says why.
- Commands in the sheets break between their words; a setting's reason shows after its help; the capture sheet's links
  are easier to tap on a phone; **Export** and the contents' filters open under their key; the waiting note's command
  has a **Copy** key.
- In Korean: the log is 로그, the capture card's key 연결 관리, the median 중앙값, and the capture program's lines about lost
  sound and skipped windows are in Korean; a Linux capture started with `--no-tray` says it has no tray icon.

## [0.10.0] - 2026-11-13

### Added

- **Maintenance**, in the gear menu: what `./sidenote doctor`, `report`, `events`, `logs`, `llm` and `backup` tell, in the
  panel. **Checks** lists each part with how it stands and what to do, a command with **Copy** or a key to where the fix
  is, the free disk and the errors of the last day among them; **Report** has today's, the week's or the month's
  answers, how many of those marked were right, each engine's first token, the spend and the days in a table; **Log**
  has the latest events, the failures first, and the server's log; **Models** has the local server's models with their
  sizes and which are in use or on the GPU, with **Remove** and **Download**; **Backup** saves the file
  `./sidenote backup` writes, and says how to put one back. The API has the same: `GET /api/v1/check`, `/report`,
  `/log`, `/log/server`, `/models`, `DELETE /api/v1/models/{name}` and `POST /api/v1/backup`.
- **Pick from text** under **Extra terms** (Solver settings, Speech): paste a job posting or a resume and the server finds
  its technical terms, the most frequent first. The new ones come pressed, the ones the built-in hints already hold are
  shown apart, and **Add to Extra terms** puts the pressed ones in the box, never past its 50. The text is read and let go: no log,
  event or file keeps it, and only the panel that asked gets the terms. The API has the same:
  `POST /api/v1/speech/terms`.
- **Right** and **Wrong** on a finished answer's head, before the star: the mark stays through a reload, a delete and its
  Undo, Export writes it under the answer's heading, and `./sidenote report` and **Maintenance**'s **Report** count how
  many of the marked answers were right, all of them and by engine, by screen or speech and by type. The API has the
  same: `PUT /api/v1/answers/{seq}/verdict`.
- **Follow the changing screen** (Solver settings, Capture; off by default): with several monitors, the capture program
  looks at the others every 1.5 s, reads the one where a new screen settled, and comes back to the chosen one the same
  way. A notification, a chat message or typing on another monitor does not move it, nor does a video. The screen card
  names the monitor followed to, and a drawn region is cleared when the reading moves. On Windows and macOS: elsewhere
  the program cannot find its own panel to leave it out. With one monitor, **All monitors** or another system the row
  is greyed out with the reason.

### Changed

- Up to 540 px wide, an answer's head keeps its keys on one line: they are a little smaller and closer, and the time
  leaves out its calendar mark and, for today, the date. On a wide window, how a problem came (heard, or joined from a
  scroll) wraps beside the keys instead of pushing them down.

## [0.9.0] - 2026-11-13

### Changed

- Each sentence heard is written down by `large-v3-turbo`, while the live words stay on `small`. On Korean and English
  mixed as people speak them it makes a third fewer character errors than `small` did (15.9% against 22.9%) and writes
  83% of the English words right against 73%; on interview questions full of technical terms, 3.1% against 5.7%, and 89%
  of the terms against 79%. A spoken question is written down about 3 s later, and the live words cost what they did.
  **Speech model** in the panel still offers `small` and `medium`; the first start downloads 2.1 GB of speech models
  where it took 0.5 GB.
- The technical term hints end on today's AI and infrastructure names (vLLM, SGLang, LangChain, LangGraph, Dify, n8n,
  RAG and the like), which `small` alone now writes right 86% of the time against 79%. With words of your own in
  **Extra terms**, the list's common words make room first, and a word the list has too is said once.

### Added

- `SIDENOTE_WHISPER_LIVE_MODEL` names the model that reads the live words beside a heavier one for the sentences
  (`small`).

## [0.8.1] - 2026-11-13

### Fixed

- This PC's model no longer swaps with the smaller one at every spoken question. A model just loaded that is slow to
  its first token hands the question on without counting the GPU busy, so the smaller model is not put on the GPU in
  its place; the busy hold now doubles when the retry after it misses again; **Load to GPU** warms the model, so the
  first problem after it gets an answer at the usual speed; and **Free GPU** while the model loads for a problem stops
  that problem, where it was logged as the agent failing and loaded the model again.
- The contents list and the panes of Solver settings fade at their foot while more is below: answers and settings under
  the edge had nothing to show they were there. A search hit past the end of a row is brought into the row.
- A switch for something the server was started without is drawn off and grey, where it was drawn on under "Off on the
  server".
- The setup guide's last step names the steps still to do, each a key to its step; its sound step no longer asks you to
  play a video into a server that does not listen.
- On a phone the update band's close key stays on its line.
- A long command in a table cell breaks between its words, never after the hyphen of an option.
- A day of one answer in the contents' day list shows its time, not a range from it to itself, and the capture
  program's connected time reads like every other time in the panel (03:15 PM).
- `./sidenote install` and `./sidenote restart` refuse an option they do not know, where install dropped it and ran.
- The capture program's console lines follow `SIDENOTE_LANG=ko`, as its tray did.
- The panel follows a browser whose first language is any language the panel has.

### Changed

- The capture program not connected is said one way everywhere ("Capture program not connected", "No program" on the
  cards), and started from the server's terminal, as the Capture connection sheet says.
- The chosen chips of a settings row are told apart at a glance: the others' words are muted, and a ticked type has a
  tick.
- When the local model cannot be used (missing, not running), the agent card says so, where it said the model was off.
- `./sidenote report` counts the local model's loads with their time, and its first silences after one.
- The ask box after a start of the server says first that questions come from the next answer.

## [0.8.0] - 2026-11-12

### Added

- **Capture connection**, in the panel's gear menu: the capture program as the server knows it, connected or not, with
  its PC and system, its release against the server's, what started it and what its Quit ends, its address and since
  when it is connected; **Restart** and **Quit the program**; the settings it carries out; and, with none connected, the
  wait for one and the way to start one for where the server runs (its own PC, another PC, a cluster's port-forward with
  the chart's names, the app), each command with this panel's port and a **Copy** key. The capture card's foot names the
  program and opens it (**Manage**, **Connect**), as do the alert bar, the welcome and the tray's new **Capture
  connection** item.
- The setup guide starts with the capture program's connection, and its **Screen** step says that comes first while
  none is connected.
- The capture program says what it is as it connects: its PC's name and system, its release, how it was started, the
  address it was given, and whether its Quit ends the server. `./sidenote status` names the PC, the system and the
  release, and the notice when a program from another PC takes over names that PC.

### Changed

- With no capture program connected, a server in a cluster no longer tells you to run `./sidenote capture`: the panel
  gives the port-forward and the program's start instead.

## [0.7.0] - 2026-11-12

### Changed

- **Quit Sidenote** in the capture program's tray ends the server the desktop shortcut started for it, as the shortcut
  started both: whoever starts the server stops it. A server started on its own (`./sidenote up`) stays up, and there
  the tray says **Quit**. Before, Quit ended the capture program alone, and the server the shortcut had started stayed
  up until `./sidenote down`.

## [0.6.4] - 2026-11-12

### Fixed

- The loop that starts a container's program again when it ends by itself left that program's own children running
  when the program was killed outright, as an out-of-memory kill does: SearXNG's worker, its main process killed, went
  on serving beside the next run. Each run is a process group of its own now, and what is left of it ends with it.
- SearXNG, the local model's web search, stayed ended when it ended by itself, until `./sidenote up`. It runs in the
  same loop as the server, the model server and the code runner, and is started again a second later.

### Security

- A request's body was read whole before any check, and a panel's message of up to 64 MB was parsed on the loop that
  serves everyone: a program on this PC could fill the server's memory, or hold its loop until the watchdog ended it.
  A body over 2 MB is refused (`413`) as it comes in, and a panel's message over 2 MB closes its socket (`1009`)
  unparsed.
- Nothing capped the server's connections, nor its capture connections. The server takes 512 connections at once and
  answers one more request `503`, writing uvicorn's warning for it once a minute, and takes 8 capture connections at
  once.

## [0.6.3] - 2026-11-12

### Fixed

- Two capture programs could feed one server at once when the PC's own guard could not see the second (one on another
  PC or another account): every screen and sound reached the analysis twice. The newest one feeds the server now, and
  the one before is asked to quit, with a note in the panel. A program's own connection left open by a sleep gives way
  at once. The desktop app starts its own capture program again when another one takes over, and keeps running.
- `./sidenote capture --once` cleared the region drawn in the panel, as a capture program starting anew does. One
  screen sent leaves the region in place now.
- The Helm chart's model download Job had no memory limit and its search pod no CPU limit, so a namespace whose
  ResourceQuota asks every pod for its limits refused them. Every container has both limits now.

### Security

- A server took any number of panels at once, each with up to 16 MB of messages waiting for it, and answered any
  number of questions at once, each holding a model's turn. A program on this PC (or on a cluster, anyone allowed to
  port-forward in the namespace) could open or ask as many as it liked. A server takes 32 panels now, as it takes 32
  readers of events, and answers 8 questions at once; the next is refused (`403` at a panel's handshake, `429` from
  `POST /api/v1/ask`).

## [0.6.2] - 2026-11-10

### Fixed

- The desktop shortcut's start window on Windows had a taskbar button, took the focus when clicked, and drew no
  shadow: its fade-in had Tk write the window's style over the ones it set. It keeps them through the fade, and asks for
  its rounded corners once it is on screen, which brings its shadow as the tray menu has it.

## [0.6.1] - 2026-11-10

### Fixed

- The capture program's zip (`sidenote-capture-<version>.zip`) carries its logo, the shortcut's icon and its version.
  Unpacked from 0.6.0's, its windows wrote their name in words where the logo stands and showed no version.

## [0.6.0] - 2026-11-10

### Added

- Delete one answer: the bin at the end of its head takes it off the page in every open panel, and a notice says so
  with **Undo** (`z` does the same while the notice shows). A deleted answer waits in **Recently deleted** in the gear
  menu for 7 days (`SIDENOTE_DELETED_DAYS`) with its star and its follow-ups, where **Restore** puts it back in its
  place, and **Delete for good** and **Empty** remove it from the file at once, each after a second press. **Clear
  history** takes **Recently deleted** with the rest. Through the API: `DELETE /api/v1/answers/{seq}`,
  `POST /api/v1/answers/{seq}/restore`, `GET /api/v1/answers/deleted`, `DELETE /api/v1/answers/deleted/{seq}` and
  `DELETE /api/v1/answers/deleted`, and the events `answer_deleted`, `answer_restored` and `deleted_cleared`.
- `./sidenote backup [FILE]` writes the history and the settings into one file, Recently deleted left out, and
  `./sidenote restore FILE` puts them back, keeping what was there in a `before-restore-<when>` folder.
- `./sidenote uninstall` says what it removes and what it keeps (the history, the settings and the logs, which an install
  goes on with), and `--data` removes those too. `./sidenote llm rm MODEL` removes a model from the models' volume. On a
  WSL that cannot start Windows programs, `py -3 "...\client\launch.pyw" --remove` in a Windows terminal removes the
  desktop shortcut and its icon.
- One capture program runs for a server: a second one says so and ends with exit code 76 before it captures anything,
  and the desktop shortcut opens the panel then.
- Under compose, the server, the model server and the code runner are started again inside their containers when they
  end by themselves in failure, at most 5 starts in 10 minutes, and never at the PC's boot. `./sidenote status` says why
  the server is off: its exit code, a memory kill, the watchdog, or the starts given up on.
- `./sidenote doctor` checks Docker Compose: its plugin, 2.24 or newer.
- `POST /api/v1/ask` and `POST /api/v1/reanalyze` answer with the `id` their answer takes in the events, so a program
  can tell its answer from one the watching started by itself.
- On a WSL that cannot start Windows programs (`[interop] enabled=false` in `/etc/wsl.conf`, or no Windows drive
  mounted), the capture is set up and started from Windows, with the setting left as it is. The command `./sidenote`
  prints there, `py -3 "...\client\launch.pyw" --setup --distro ... --repo ...`, run once in a Windows terminal,
  installs the capture packages into Windows Python and makes the desktop shortcut. The shortcut then brings the server
  up in WSL and starts the capture program from Windows, and `./sidenote capture-stop` ends it through the server.

### Changed

- A code runner that could not clean up after a run ends a second later, and is started again clean (the loop above, or
  the kubelet). It refused every run until someone restarted it.
- On a phone's width the answers of today show the time alone on their head, the date on the pointer: with the date the
  newest answer's four keys took a line of their own.
- AMD: `./sidenote` gives the model container the GPU's render group by its number, which ROCm images do not know by
  name, and uses the AMD file only with a GPU a model fits and `/dev/kfd` there.
- Helm: the server's volume is 4 Gi; Claude Code is fetched for the node's CPU, with time limits, a failed fetch
  leaves no file and does not hold the pod, and a fetched copy is kept on the server's volume for the next start,
  checked against the release's manifest whenever that can be read; the
  chart's README says the published image is amd64.
- `./sidenote up` names the next steps when the port is taken (a capture program started before a port change keeps
  the old port); the messages that stop a capture program name the tray's **Quit** first; `doctor` reads
  `SIDENOTE_LOG_DAYS` as the server does. The desktop shortcut's starter passes the panel's language on to the capture
  program, shows PowerShell's own error, prints an argument error where it was typed, and prints the command that
  starts the capture from a Windows terminal.
- The panel shows its version beside the name in the top bar, where a version is looked for, as a link to that
  release's notes, and no longer as a line of its own at the foot of the gear menu.
- The setup guide's words and the notices made of two sentences are short phrases, as the rest of the panel's are, in
  Korean and in English.
- A click on the desktop shortcut while the capture program runs opens the panel, as `./sidenote capture --up` now does on
  a Linux desktop or a Mac too. It ended in a failure saying the capture was running.
- A face covered on the screen (**Cover faces**) is painted as the panel's own window is: dark gray, with the name and
  its highlighter stroke in the middle where there is room and a font to draw it (a Pillow without FreeType leaves it
  plain). It was a plain gray box.
- The capture program, its tray menu, the desktop shortcut's windows and the app speak English unless
  `SIDENOTE_LANG=ko`. They followed the system's language.
- The capture program has a logo of its own: Sidenote's wordmark as it is, and "capture" after it in the same face. The
  tray menu and the desktop shortcut's windows show it with the release beside it, as the panel shows its own.
- The desktop shortcut's window is frosted glass: the desktop behind it shows through, blurred, with its colours. It
  shows the start as the panel's bar in three parts (the server, the capture program, ready): the part under way fills
  with a light running along it, and under the bar are the steps' names, the time taken and the launcher's last line as
  it prints it. It comes up from the corner and goes the same way. A failed start shows the same bar stopped in red at
  the step it failed at, with the launcher's last lines and a flat **Close** key. It was a dark board with the steps as
  pills over a groove.
- The tray menu is drawn the same way: frosted glass, the logo, **Open the panel** as a key, the state in the panel's
  pill with its light, flat switches. It opens with a short fade.
- The panel's download bar and the step a model's load is at run a gradient with a light along them, as the capture's
  window does.
- A passing notice stands in the top bar, where it covers nothing: in its free middle, or over the status signals while
  it shows. The bands go in the bar whenever they fit, scrolled too; when they do not, they head the thread's column and
  stick to the bar's foot once scrolled. The gear menu opens as a sheet from the bar to the window's foot over the right
  column, the whole width in one column. Each lay over the cards' edges before. The veil behind a sheet is darker.
- An English date in the panel reads Mon, Nov 2: 11.02(Mon) reads as the 11th of February to much of the world.

### Fixed

- A panel that stopped reading (a tab frozen in the background, a socket half gone) held every broadcast from then on:
  every panel's updates, every API write that sends one, the analysis worker, and the server's shutdown, which never
  ended. Each panel has its own line out, and one that does not take a message within 5 s is closed and connects again;
  the server's start gives it a 5 s shutdown wait.
- With the history's file locked by another program (or unreadable), the panel did not open and every API read was a
  500 in plain text. Each read gives what an empty store gives, and the log says so once a minute. A route's unexpected
  error under `/api/` is a JSON 500.
- An analysis worker started again after an error left the analysis it ran going beside the next one, which a pause
  did not stop. The new worker takes it over.
- A clock set back stopped the automatic analysis for as long as it went back.
- Through the API: a body nested a few hundred levels deep was a 500 (a 400 now), `OPTIONS` and `HEAD` got the
  framework's own answers (a 405 naming the methods now), and `set_lang` through `/commands` on a server with speech off
  said ok and changed nothing (a notice says why). A box of `true` and `false` was taken as the screen's region, and
  `2.0` as the monitor once the capture program had said which there are.
- A line of the event log with a number written as text made every status a 500.
- A desktop app whose capture program was restarted from its tray five times in ten minutes ended itself, the server
  and Ollama with it, as if the program kept failing.
- On a WSL whose `/etc/wsl.conf` leaves the Windows folders off the PATH (`[interop] appendWindowsPath=false`),
  `./sidenote capture` did not start, and `install` and `doctor` said Windows Python was missing when it was there:
  `cmd.exe` and `powershell.exe` were called by name. They are found on the Windows drive by their paths, wherever
  `[automount] root` puts it. With interop off, or no Windows drive, the commands that need Windows say so with the
  command that sets the capture up from Windows; a WSL 2 with no `binfmt_misc` mounted is told from WSL 1 by its kernel.
- A spoken problem whose answer was done while a panel was slow to take it could be cut by a newer screen and asked
  again, and an automatic retry or continuation cut the same way stayed half written on its card. An answer that is
  done is let end; a newer screen, a pause or Reanalyze stop only one still being written, and what they stop does not
  start after it.
- A card a pause or a newer screen stopped after the agent answered still stood for its problem: for 30 minutes the
  same problem was "already solved", pointing at a card with no answer. So did a card where the agent declined. The
  words and the picture a problem went out in are kept once its card is done, and only for an answer.
- Turning on **Solve spoken problems** or **Keep what is heard** took in what had been said before, the last 20 seconds
  or so. Both start from the moment they are switched on.
- The live line counted in the vote on the speech language, about seven times over, so one short Korean remark read as
  English could turn a Korean session to English. Only the sentences count, as the decision notes say.
- An hourly cost limit or a GPU idle time set in `.env` outside the panel's choices could not be chosen again once
  moved, and **Reset** failed on it. It is one of the choices.
- Through the API: a body holding `NaN`, `Infinity`, a number past a float or a lone surrogate was taken, and ended in
  a 500; one put in a setting made every answer showing the settings a 500, and one in a question ended the events
  streams. They are a 400. The speech language set by `PUT /api/v1/language/speech` held only until the speech model
  was loaded again, and while it loaded it was refused, as was `set_lang`, which said ok (it is the setting now,
  refused only where speech is off). **Confirm before sending** refused when only a program following `/api/v1/events`
  could answer; `POST /api/v1/settings/reset` returns what it did (409 with `error` when some setting could not go
  back); a second download asked while one is under way is a 409, where both were accepted; a run follows the **Run**
  key's switch (422 when it is off); a capture restart or quit from the panel's own page on a moved port is done;
  `true` is refused for a number's setting, and one an older server saved is not brought back; an answer id too large
  for the record is a 404.
- A two-minute rate limit was said as a usage limit, with a setting to turn on that does nothing then. It is said as
  too many requests.
- A Codex turn that failed with no message said "None"; a timeout always said 120 s; `inf` or `nan` in a number's
  variable stopped the server at the start; the screen card said "No screen received" with no capture program
  connected.
- `SIDENOTE_LOG_DAYS` of 0 or less deleted the live logs at every start; it is at least 1, and `doctor` says so. The
  watch that frees the GPU when the model is idle and looks at the agent's sign-in again ended for good at an
  unexpected error; it starts again.
- `./sidenote shortcut` ended with no word when PowerShell failed, `uninstall` said the shortcut was removed when
  Windows could not be reached, `capture --list-monitors` without Windows Python printed cmd.exe's own line and ended
  well, and `down` said "Already stopped." when `docker compose` itself failed. The capture program's log names
  `./sidenote capture-stop` alone when it has no tray icon, and the desktop app reads `SIDENOTE_ANALYZER` as the server
  does.
- The panel's keys: a double click on **Clear history** or **Reset to defaults** did it with nothing asked; a double
  click on **Reanalyze** asked twice. The keyboard's focus fell to the page when a key it was on went busy or away
  (**Run**, the follow-up keys, the GPU keys, **Previous**, a Copy where the clipboard is refused) and went to the star
  after **Problem text**; a part of an answer's strip left it on the strip, out of sight.
- The panel's reading: an answer ending while it was read further up moved the words read down by 144 px, as its
  scale, strip and boxed sections came in above them; they stay where they are. A chain in bold in a list item drawn
  as its own paragraph was drawn a second time, cut short; a picture's alt text and a task's tick were dropped; an
  identifier in a table (`ap-northeast-2`) broke at its hyphens; an empty `1.` drew a lone step circle.
- The panel for screen readers: the page behind an open sheet was still read; the top bar's signals changed their names
  every second, with the ages in them; the bands at the top (Server disconnected and the like) were never said; the
  gear menu's rows of choices and the setup guide's steps had no names or states; the transcript card read each
  sentence again with every new one.
- The panel's look: a Korean particle after a setting's name in bold took the wrong form; the setup guide's first step
  ran under its keys where the window had the room for it, and its state box, steps and picture were rounded; on a
  window taller than the right column the question box stood in the middle of it; in English the agent card's state
  ran under its switch and its "Takes" value was cut; a multiple-choice answer to "which is NOT correct?" marked the
  true statements and not the answer; on a window 481 to 1000 px wide the answers' dates stood at as many places as
  there were types; the **Free GPU** key was short of 4.5:1 in the dark theme; the Solver settings choices gave no sign
  of the pointer.

### Security

- A settings file from elsewhere (one restored, or written by hand) brought back any text as the local model's name or
  the monitor, and `./sidenote status` and `up` printed it with a terminal's escape codes, which in a terminal that
  allows them can set the clipboard. Those settings come back only in their own shape, the launcher prints the values
  the server keeps without their control characters, and an answer's id is always the number the history keeps it
  under, so a history file from elsewhere puts no markup in the panel.
- The desktop shortcut's starter, new in this release, acts only on the launcher's own last lines in their fixed shape:
  it starts only the capture program beside it and opens only this PC's panel address, so text that reaches the
  launcher's output (a model's name, above) runs no program and opens no other address. It was closed before the
  release.
- `./sidenote backup` refuses a symbolic link in the log folder and follows none, so a link put there (the server's
  container can write to that folder) carries no other file of this PC into the backup. `./sidenote restore` checks the
  files again once the server is stopped, and a later restore removes none of the earlier `before-restore` folders.
- Helm: the copy of Claude Code kept on the server's volume is checked against the release's manifest whenever that can
  be read, as a checksum kept beside it on the same volume could be changed with it.

## [0.5.2] - 2026-11-08

### Changed

- The README's first picture sets each view on a slate blue backdrop with room and a shadow around it, light blue in the
  light picture, where the dark views stood on a frame as dark as they are.

## [0.5.1] - 2026-11-08

### Fixed

- A problem this PC's model took and could not answer goes to the agent, on the same card with a note, where it ended
  in an error with the agent on; a follow-up does the same. When the agent can take it, the thinking pass is given up
  after 30 seconds with no token, or a minute's silence in its answer, and the GPU is counted busy: on a GPU a video
  call was using, the pass waited minutes for its first word. With the agent off, over its spending limit or kept from
  the problem, the error stands; when both fail, the card says so
  ([note 117](https://github.com/kanggu12/sidenote/blob/main/docs/DECISIONS.md#note-117)).

## [0.5.0] - 2026-11-08

### Added

- An API for everything the panel does, at `/api/v1` on the panel's own address
  ([API](https://github.com/kanggu12/sidenote/blob/main/docs/API.md)): the status, the settings, the answers kept, what
  was heard, the stats and the latest screen to read; each of the panel's controls as a route (pause, reanalyze, a
  follow-up question, the capture switches, every setting, a star, a code run, the GPU, a model download, the languages,
  clearing the history, a confirm's yes or no); and what the panels are told as it happens, as Server-Sent Events. Each
  route runs the panel's own message, so it does what the key in the panel does and every open panel is told the same.
  It is reached as the panel is, from this PC and not from another site's page, and what changes something takes JSON.

### Changed

- The README's first picture has square corners and the panel's own greys, as the panel has, where its frames were
  rounded and in GitHub's blue-greys.

## [0.4.2] - 2026-11-08

### Fixed

- With the panel in English, the prompt's example of an answer's one line is English as the answer is, where it stayed
  Korean. Measured with the panel in English, the line asking for the point of an answer (0.4.0) keeps the same answers
  right and leaves no line that only names the question's topic (3 of 42 before it).

## [0.4.1] - 2026-11-08

### Fixed

- The setup guide's sample problem ends whatever becomes of it: an error, a call-off or a dropped connection left
  "Solving the sample problem" until the page was loaded again, and the sample opened a second time (a problem solved
  before) now has that answer. With Practice on, the guide no longer shows the answer the notebook keeps back, and an
  answer with no head line no longer counts as no problem found.
- The setup guide keeps an open list, the screen it shows and the words in a box while the server talks, where the
  screen step drew itself again every second; a screen asked for after it closed starts no drawing on the screen card.
- A folded spoken answer keeps the end of what was heard, the question, where a narrow window cut it off; **Show it
  all** stands under a text only when it does not fit, a text opened whole stays so when its answer is drawn again,
  and Korean words heard break between words.
- A summary is not split inside a **bold** pair, a code span or math, nor after Dr. or Mr.
- On a phone a spoken problem's "heard by voice" stands on its own line under the answer's keys, which keep their place
  on the date's line; a choice's keys stand in even columns on a narrow sheet; the capture card's values line up in
  English; and with the server gone the welcome ticks no engine as connected.
- The Local model card's GPU keys read **Free GPU** and **Load to GPU** in English: beside the longer words its pill was
  cut to "On GP" in a column 300 pixels wide.
- The desktop shortcut's windows: a failure keeps a long line of the launcher whole, the reason being at its end; the
  note of a start already under way stands above that start's window, where it covered it; no dot at the window's
  corner before the groove fills; the later steps' shadow follows their round ends; and with no Pillow the steps keep
  their check and dots. The shortcut gives the window the server's port (`SIDENOTE_PORT`), where it waited on 8777:
  `./sidenote shortcut` makes it again.
- The sample problem draws its choices ① to ④ at the text's size, where the font's own marks were a third of it.
- The macOS quick start restarts Sidenote in a block of its own, once Screen Recording is on, and the user guide's
  pictures name the agent as the panel does.

## [0.4.0] - 2026-11-08

### Added

- A **Setup guide** in the panel, in four steps: what solves (the local model and the agent as their cards say them),
  the screen (the one the server receives, the monitor, **Skip windows**), the sound, and a sample problem to try,
  followed to its answer. Each step is ticked once what it is about works, and holds the rows of **Solver settings** it
  is about. It opens by itself the first time a panel meets a server that has kept no answer, and from the gear menu.

### Fixed

- The one-line answer to an explanation or a comparison is its answer. The local model could write the question's
  topic there, and a folded answer then showed that alone, as if the answer had been cut off.

## [0.3.0] - 2026-11-08

### Added

- The **Local model** and **Agent** cards fold to their top line on a press of their name, and stay so in the browser.

### Changed

- Notices look the part. The toast at the top of the panel and the question box at its foot are glass the page shows
  through, where they stood opaque; the toast's kind is in its mark alone. The desktop shortcut's windows are drawn as
  the tray menu is, in its colours and language: the start's steps as pills over a groove that fills as the start goes
  and is full at its end, and a failed start, or a second click while one is going, in that same window, with the
  launcher's last lines to select and copy. Windows' own message box is left for a Python with no tkinter.
- An answer reads at a glance. A spoken problem's **Heard** row is what was said, three sentences a paragraph, its first
  lines when it is long and the whole on **Show it all**; folded, an answer with no question line keeps the end of what
  was heard, where it showed its summary alone. A summary of several sentences marks its first, the point, and gives the
  rest a line each, where all of it was one marked block.
- The README's quick start installs Sidenote on its own, a few lines for each system: the local model and the cloud
  agent each have an optional part (either one solves, and one is needed), and the Kubernetes install moves to the
  user guide.
- The README opens with four of Sidenote's views (an answer, what was heard, the solver settings, the capture), and the
  user guide gains the shortcut's windows, the voice flow and a figure of what to check when no answer comes.

## [0.2.2] - 2026-11-07

### Changed

- The README's quick start is one block of commands for each system, to paste as it is; the user guide's first steps
  follow it, with the browser's download as the other way. The guides say what the app does on macOS where they named
  Windows and Linux only, and what `SIDENOTE_EFFORT` and `SIDENOTE_LANG` do as they do it.

### Fixed

- With Docker on a Mac, `./sidenote login` and `doctor` said the server used the Mac's Claude Code login, which the Mac
  keeps in the Keychain, out of the container's reach: the server was not signed in. There `./sidenote login` makes a
  token with `claude setup-token`, keeps it in `.env` as `CLAUDE_CODE_OAUTH_TOKEN` and starts a running server again
  with it.
- The app's server, ended with SIGTERM (as when the app dies, or when asking it to close down does not work), skipped
  its clean-up: the agent's CLI writing an answer went on, and that answer's screens stayed in the temporary folder.
- Started again within its first seconds, the app put two panels up: the copy starting opened its own, and the second
  start one more. The second start opens one only when the first brings none up (started with `--no-browser`).
- The app ran the code check on every coding answer although it has no code runner: this PC's model read the problem's
  examples, and then each answer was marked as failed. With no runner there is no check.
- An answer to a problem asked aloud, or to **Reanalyze**, was kept under the time of the last screen, minutes earlier:
  out of order in the history, and out of **Practice**'s reach. It is kept under the time it was asked.
- **Clear history** in one panel left the other open panels showing the answers, and a star pressed there was refused.
  Every open panel now clears.
- A panel opened or reloaded while an answer was being written showed nothing of it until it was done. It shows the
  answer as written so far.
- Opened with answers kept, the panel stood short of its end, the newest answer's follow-up keys half under the question
  box.
- Term cards stood two to a row on a narrow window, and in the thread beside the column on a window of about 1,000 to
  1,150 px, at 150 to 290 px each, their code broken inside an option. Each takes its row there.
- The agent's usage-limit band was green, the colour of a connected engine, and with the local model off a red "every
  engine is off" band stood beside it. It is orange like the agent's card, or red when nothing answers meanwhile, and
  alone.
- A command's caption named its first word ("Command 1. sudo", "Command 2. #"); it names the program it runs.
- The local model's card in trouble said what was wrong a second time under its own label; it says what to do.
- The heard sheet's times were the panel's only 24-hour ones. Outside the code blocks' own bars the small keys came in
  three heights (24, 26 and 28 px) and the search field stood 2 px taller than the filters beside it; the settings
  sheet's rows changed height with their control, two of the column's card titles sat 3.5 px high, and on a narrow
  window a band's words were squeezed beside its key.
- Korean: the agent's name took the wrong particle ("Claude Code이"), three lines read as sentences where the panel
  speaks in short phrases, and a loading step wrapped.
- Markdown export: an answer's own headings stood level with the answers'; they go two levels under each answer.

## [0.2.1] - 2026-11-07

### Fixed

- On macOS, opening Sidenote again while it runs opens the panel, as starting it again does on Windows and Linux. macOS
  tells the copy that runs instead of starting another, and nothing answered it. CI now opens the built app there as
  the Finder does, opens it again and quits it as macOS does at log out.
- Starting the app while it was still closing down did nothing: it waited for that copy's server, which was not coming
  back. It now waits for that copy to end and starts in its place.
- A quit could take up to 10 s, after which the app ended its server the hard way: the server waited for jobs still
  running on its threads, such as the first start's download of the speech model or the question to the agent's CLI of
  which model it runs on. The app's server now ends as soon as its own close-down is done (0.4 s, from 11.1 s during
  the download), and a download cut off this way is made again at the next start.
- The capture program's lines reached `capture.log` in blocks of 8 KB, and on macOS a quit sent by the system lost the
  ones not yet written. Each line is written as it is printed.

## [0.2.0] - 2026-11-07

### Added

- The app for macOS: `Sidenote-macos-arm64.zip` holds `Sidenote.app`, for macOS 14 or newer on Apple silicon, with its
  icon in the menu bar. It is not signed by a publisher yet, so the first time macOS blocks it until you choose **Open
  Anyway** in **Privacy & Security** (the README says how). CI builds it on macOS 15 and starts it there with its
  server, and its capture program sends a screen, reads the windows and quits when asked; outside CI it has not been
  used on a Mac yet.
- Apple silicon counts as the GPU the local model runs on. It is read as the share of the Mac's memory macOS lets the GPU
  keep, so the panel offers `gemma4:e4b` on a Mac of 16 GB or more and `gemma4:26b` from 32 GB. How fast and how well
  the models answer on a Mac has not been measured yet.

### Fixed

- The capture program on macOS ran its tray icon off the main thread, which AppKit does not allow; it runs it on the
  main thread and captures beside it. **Skip windows** and the cover over the panel's own window read macOS's window
  list there: they had tried X11 and skipped nothing.
- The app opened from the Finder or a desktop's menu starts with a short `PATH`, so Claude Code, Codex or an Ollama from
  Homebrew, found in a terminal, seemed to be missing. It asks the login shell for its `PATH`, with a time limit, and
  looks in the agents' usual folders. On macOS with no locale set, its messages follow the system's first preferred
  language (Korean or English).
- The panel: on a wide window the bands that did not fit in the bar floated over the first answer. They take their room
  above the thread when the page is at its top and keep it while it scrolls, so the thread moves only by the scroll.
- Korean: a chip with a command in it takes no particle after the command.
- Six list items in the README, the user guide and CONTRIBUTING showed as an empty item with the text nested below it.

### Removed

- The winget package's manifests and the release job that tried them: Sidenote is installed from the zip on its
  releases, as the README says.

## [0.1.8] - 2026-11-07

### Fixed

- The turn of a problem's box written y first, added in 0.1.7, turned nothing in the server: it read the screen as a
  picture, and the server holds it as the PNG that arrived. It reads that now, and leaves alone a box against the screen's
  own edge, where it could not tell. Through the server's own path, over 559 first-pass boxes from earlier runs, it turned
  6, each from at most a quarter of its problem to most or all of it, and none that held its problem
  ([note 107](https://github.com/kanggu12/sidenote/blob/main/docs/DECISIONS.md#note-107)).
- The panel, from 0.1.7: where the bands fit in the bar, a small scroll took them out of it and moved the thread down by
  their height; above 1000 px they float again, and in one column they take their room and scroll inside themselves past
  a third of the window. Solver settings runs past the window no more under a bar of two rows or in a short window.
- The contents' search finds an answer's code as it is written (`__init__`, `$files`), and no longer a chart's numbers or
  a diagram's source after a blank line in it; a table's rule and a formula's environment names are gone from its rows.
- A review of starred answers keeps back a starred answer that the Starred choice brings in from the server, opened
  before.
- **Keep answers** and **Keep what is heard** give the days and megabytes the server is set to, not fixed ones.
- What a press opens at the foot of the page comes into view as the panel's own scroll, so an answer chosen in the
  contents stays chosen. A toast's bold part no longer ends inside brackets, and at 1000 px and below a toast is as wide
  as the bands.
- Korean words: an answer seen again reads "새로 풀려면 다시 분석", and the welcome's tip has no particle after its chip.

### Changed

- How a release is numbered is written down ([CONTRIBUTING](https://github.com/kanggu12/sidenote/blob/main/CONTRIBUTING.md#release-a-version)):
  a release that adds something raises the minor number, one that only fixes raises the patch number.

## [0.1.7] - 2026-11-07

### Fixed

- A problem's box the local model wrote y first, up to twice as tall as wide, is turned when the picture shows it: its
  edges cut through the lines of text and the turned box's do not. Over 495 boxes from earlier runs, 5 were turned, each
  from at most a quarter of its problem to most or all of it, and none that was right
  ([note 107](https://github.com/kanggu12/sidenote/blob/main/docs/DECISIONS.md#note-107)).
- The panel: at 1000 px and below a band at the top of the page lay over the first answer, whose keys could not be pressed;
  it now takes its room. A hint, the answer or the details opened on the newest answer came up under the question box,
  and now come into view. The contents' rows and their search read an answer's words, not its Markdown, diagram source
  or TeX. Solver settings keeps one height for every section, so Reset to defaults stays where it is.
- Korean words in the panel: a sequence diagram is named as one (it was called a flowchart), no particle stands apart
  from the Reanalyze chip, and Practice's choices come in the order Motion's do.

### Changed

- The README says what a PC needs for each model (GPU, memory, disk), with what was measured on the test PC, and the
  guides say the Mac where they named only Linux, with a few facts put right and sentences made plainer.
- The guide starts vLLM with Gemma 4's picture budget at 1120 tokens, as Sidenote runs Ollama: Gemma 4 E4B there went
  from 30 of 56 to 39, against Ollama's 38. llama.cpp's server gets the same budget
  ([note 108](https://github.com/kanggu12/sidenote/blob/main/docs/DECISIONS.md#note-108)).
- Measured and written down: **Think before answering** stays on Auto
  ([note 109](https://github.com/kanggu12/sidenote/blob/main/docs/DECISIONS.md#note-109)), and Qwen3-VL 30B got 18 of 56,
  so it is not suggested ([note 110](https://github.com/kanggu12/sidenote/blob/main/docs/DECISIONS.md#note-110)). On
  llama.cpp's server, Gemma 4's multi-token prediction head made the 26b about a tenth faster
  ([note 111](https://github.com/kanggu12/sidenote/blob/main/docs/DECISIONS.md#note-111)).

## [0.1.6] - 2026-11-07

### Added

- Docker on a Mac: `./sidenote` runs on macOS's own bash 3.2 and BSD tools, the capture program reads the Mac's screen
  and records from a loopback input such as BlackHole (and says how to get one when there is none), and the local model
  runs in Ollama for Mac. CI checks all three on macOS. The README says how to start.
- The server image fetches Claude Code and Codex for the machine it is built on, so it builds on arm64 (Apple silicon,
  ARM servers); CI builds both images on arm64 too.
- A review of starred answers: with **Practice** on, choosing **Starred** in the contents keeps every starred answer
  back, however old, to be opened hint by hint.

### Changed

- Every notice in the panel has one form. A toast is drawn as a band is: a mark for its kind (to know, done, not done,
  failed), the fact in bold, then what follows or what to do, and a command as a chip. Its colors are the bands' own, and
  it stays longer when it says more. The server says which of the four kinds each of its notices is.
- The help for nine settings is a sentence or more shorter.
- The Anthropic API agent marks its instructions for the API's prompt cache: while problems come within five minutes of
  each other, those 1,300 or so tokens are read from the cache at a tenth of the price.
- The same web search or page within ten minutes is answered from memory, without asking the search engines again.
- The README puts the quick start before the reasons for Sidenote.
- The README's badges are files in the repository (`.github/badges.sh`), so none waits on another site, and its picture
  of the panel and the user guide's numbered one show the panel as it is now. The README gathers everyday commands in a
  table of its own.

## [0.1.5] - 2026-11-06

### Fixed

- A model that `./sidenote llm pull` or the chart's pull job makes carries Sidenote's context, as one the panel downloads
  does. Loaded by an Ollama that Sidenote did not start, such as the one Ollama's installer starts at sign-in, it had that
  Ollama's 4096 tokens.
- On a model server other than Ollama, Sidenote turns the model's thinking on and off through its chat template
  (`enable_thinking`), as it already did through Ollama. llama.cpp's server thinks by default, and Gemma 4 E4B took 7 to
  8 s there to call a screen empty; vLLM does not, so a pass meant to think did not.
- A model server that turns down a request for its tools, as vLLM does when started without its tool-calling switches, is
  asked again without them, and the local model there answers without web search. Before, every answer there failed.
- The README's release badge names the version itself. The one shields.io looked up from GitHub came slower than
  GitHub's image proxy waits, and showed as a broken picture.

### Changed

- With `SIDENOTE_LOCAL_URL` naming another model server, such as vLLM or llama.cpp's server, `./sidenote up` leaves the Ollama
  container out, and `./sidenote llm` and `./sidenote install` say the models are that server's.
- The panel: on the dark theme the red pen is brighter (5.3:1 against the paper, from 4.4:1); on the light theme the punch
  holes read as holes, not as empty radio buttons; the kind chips line up with the labels at 821 to 1000 px; the star keeps
  its place beside Copy all; a chosen option looks pressed in; a table's number column takes its numbers' width; the
  keyboard shortcuts sheet speaks in short phrases; and Reset to defaults looks like a button.
- The README is shorter, with a quick-start table, and the user guide's first steps say which folder holds the app and
  when to sign in to the agent.
- How to start vLLM for Sidenote (its reasoning and tool parsers), and how llama.cpp's server and vLLM compare with Ollama
  on the known-answer set: [note 108](https://github.com/kanggu12/sidenote/blob/main/docs/DECISIONS.md#note-108).

## [0.1.4] - 2026-11-06

### Fixed

- With the speech language on **Auto**, an English sentence of 3 s or more that the speech model is sure of stays English in
  a session that has been speaking Korean. Before, it was written down again as Korean: of 73 English sentences read aloud, 30
  came back as Korean that lost what was said, 12 of them as one phrase over and over. A shorter one is still written down as
  Korean, and no longer as one phrase repeated: the words before the repeat are kept.
- [Running with no internet](https://github.com/kanggu12/sidenote/blob/main/docs/air-gapped.md): the speech model goes in the
  bundle as plain files. Its cache keeps them behind links, which Windows unpacks only with Developer Mode on.
- On Kubernetes, the guide's pods unpack the bundle as their own files (`--no-same-owner`): their root, with most of its powers
  dropped, could not read files that kept the owner they had on the other PC.
- The guide also covers the app on Linux, an Ollama that runs as a service, the images the chart asks for, and a model server
  you already run, such as vLLM or llama.cpp's.

## [0.1.3] - 2026-11-05

### Added

- Running with no internet: [a guide](https://github.com/kanggu12/sidenote/blob/main/docs/air-gapped.md) to carrying the
  images, the models and the capture packages to a closed network, `SIDENOTE_OFFLINE=1` so that `./sidenote up` builds and
  pulls nothing, and `SIDENOTE_WHEELS` for `./sidenote setup-capture`. Cloud agents and web search cannot work there, and the
  guide says so.

## [0.1.2] - 2026-11-05

### Changed

- **Skip windows** stops the screen while a window named in the list shows on the monitor being captured, whichever
  window has the focus. One minimized, on another desktop or wholly covered does not stop it, and the panel never does.
- `./sidenote install` ends well on a first run: no model and no login are named as what comes next, and only what is
  really missing fails it.
- `./sidenote uninstall` also lists and removes the Ollama and SearXNG images, except one another project is using, and
  says what it leaves.
- The containers' log times and days follow this PC's time zone (`TZ` in `.env` first), and the chart's default is UTC.

### Fixed

- A problem's box the local model wrote y first, which reads as a tall strip somewhere else on the screen, is read the
  right way round, so its crop holds the problem.
- With Docker on a PC whose user is not root, the server runs as that user: it reads the agents' logins, which it could
  not do before, and the log folder stays the user's. A folder an earlier version gave to root comes back at the next
  `./sidenote up`.
- What is heard no longer goes missing while the live line is written: a sentence caught in mid-word could send the
  speech model round on one sound for a minute, and whatever was said meanwhile, a question among it, was lost.
- English after Korean is read as English sooner, and a sentence held to Korean no longer takes the speech model's
  retries, which could hold up what came next.
- A spoken question waiting behind a long answer is still asked when that answer ends; it could age out and leave an
  analysis of the screen with no words in its place.
- Practice's hints stop before the answer however it is written: a heading with bold or a number, a heading of a lower
  level, a list item, or a line such as "정답: ③". A heading that only mentions the word, such as "Answer format", no
  longer ends the hints.
- With Practice on, the thinking line is not shown while an answer is being worked out, and a `$$` in inline code no
  longer runs the rest of a solution into one hint.
- The screen card says when **Skip windows** cannot read all the windows on this desktop (**Windows not skipped**,
  **Front window only**). A read of the windows that fails is tried again at the next look.
- The desktop shortcut `./sidenote shortcut` makes wears Sidenote's icon, not Windows' printer. Run the command again to
  change a shortcut already made.
- `./sidenote shortcut` works when the Windows desktop's path holds Korean, such as OneDrive's 바탕 화면.
- A local model server that is still starting is no longer called "not responding", by `./sidenote up` or in the panel.
- `./sidenote` says when `python3` is missing, instead of ending with no message.
- `history.sqlite` and a log folder the server creates can be read by their user alone.
- What is heard and the answers past their age go at the server's start, not only after six hours of running.
- Choosing a speech model while the first one loads no longer starts a second speech worker.
- A short spoken question with no question mark is taken ("정답은 뭘까", "List joins."), and a sentence about work done
  ("출력하는 부분을 고쳤습니다") no longer starts an analysis at once.
- `h` and `a` show their part at once when words are selected in the answer.
- Opening the list of keys or **What was heard** closes an open dropdown, and both lists scroll from the keyboard.
- `Esc` leaves the contents' search and keeps its words. The letter keys do nothing while a region is being drawn.
- The keyboard goes back to **Export** from the list of keys opened in its menu, and stays on the page after a
  new-version line is closed.
- A carriage return in an answer no longer breaks a line of the Anki file.
- The chart's README installs the current release, and its notes give a model download that works with the published
  chart.
- A pre-release tag publishes as a pre-release, with no `latest` images and no winget package.
- The capture program's zip holds the picture its README shows.

### Security

- The winget token reaches only the step that sends the package, and that step runs one pinned release of wingetcreate,
  checked against its checksum.

## [0.1.1] - 2026-11-05

### Added

- Practice mode (**Practice** in the gear menu): an answer arrives folded, with **Show a hint** for its sections one at
  a time and **Show the answer** for the rest.
- Keyboard shortcuts: j and k move between answers, c copies the answer line, r reanalyzes, p pauses, / searches the
  contents, and ? lists them all.
- Export to Anki: the contents' **Export** saves the answers shown as notes for Anki, the question on the front and the
  answer line with its key point on the back.
- Starred answers: a star on each answer, a **Starred** choice in the contents, and starred answers are kept past the
  history's limits.
- **Skip windows** in Solver settings: while a password manager, a private browser window or any window named in the
  list is in front, the capture program sends no screen.
- **Keep what is heard** in Solver settings, off by default: every sentence heard is kept on this PC with its time, and
  **What is heard** opens a day's lines to copy or save.
- **Extra terms** and a choice of speech model (small or medium) in Solver settings. Technical terms are given to the
  speech model as hints in both languages: of 146 terms in the test recordings, 124 come out right, against 103 before.
- A line in the panel when a newer release is out, checked once a day (**Check for new versions**, on by default;
  `SIDENOTE_UPDATE_CHECK=0` turns it off for good). The panel's gear menu and `./sidenote version` show the running
  version.
- Each release lists the SHA-256 of its files in `SHA256SUMS`, and GitHub records where each file was built
  (`gh attestation verify`).
- [Discussions](https://github.com/kanggu12/sidenote/discussions), for questions and ideas.

### Changed

- The Linux app is built on Ubuntu 22.04, so it runs on glibc 2.35 and newer (0.1.0 needed 2.38).
- The capture program's tray icon is the wordmark's S over the highlighter.
- The CI check before `./sidenote up` is for maintainers: it runs only with `SIDENOTE_CI_GATE=1`.
- `./sidenote setup-capture` sets up the capture program on Linux too; `setup-windows` stays as another name for it.
- Sentences say "the local model" and "the agent"; the panel's labels read **Local model** and **Agent**.
- A spoken question is answered when it asks the listener something. A story, a tag such as "right?" and a question the
  speaker reports are not solved, and **What is heard** says under a sentence why it was not taken. A question counts
  from 6 characters, so "GTID가 뭔가요?" is answered.
- A newer spoken question waits behind an answer being written instead of cutting it off.
- A question heard is answered in the panel's language by both the local model and the agent.
- docs/ARCHITECTURE.md is an overview with tables and pictures; the design notes are in docs/DECISIONS.md.

### Fixed

- On Windows, quitting the app lets the server close down: what it keeps for the next start is written, so the screen
  still showing is not solved again.
- On Windows, the agent's CLI opens no console window, and a cancelled turn stops all of the CLI's processes.
- A turn cancelled before its request went out does not count toward the hourly cost limit.
- When the agent declines a screen, the local model answers it (on by default); when that fails, the agent's reply is
  shown instead of nothing.
- The answer line's **Copy** gives exactly what the line shows; English labels no longer run into each other; the five
  readings are back in the top bar on narrow windows.
- `./sidenote uninstall --yes` on Linux no longer stops at the shortcut step, and Docker's own error is shown when a
  command fails.

### Security

- The web pages the local model reads are fetched only from the address the name was resolved to and checked against,
  so a name that points at the local network by the time of the connection gets no request.

## [0.1.0] - 2026-11-04

The first public release: the app for Windows and Linux, the Docker setup, the Helm chart and the capture program.

[Unreleased]: https://github.com/kanggu12/sidenote/compare/v0.16.0...HEAD
[0.16.0]: https://github.com/kanggu12/sidenote/compare/v0.15.0...v0.16.0
[0.15.0]: https://github.com/kanggu12/sidenote/compare/v0.14.5...v0.15.0
[0.14.5]: https://github.com/kanggu12/sidenote/compare/v0.14.4...v0.14.5
[0.14.4]: https://github.com/kanggu12/sidenote/compare/v0.14.3...v0.14.4
[0.14.3]: https://github.com/kanggu12/sidenote/compare/v0.14.2...v0.14.3
[0.14.2]: https://github.com/kanggu12/sidenote/compare/v0.14.1...v0.14.2
[0.14.1]: https://github.com/kanggu12/sidenote/compare/v0.14.0...v0.14.1
[0.14.0]: https://github.com/kanggu12/sidenote/compare/v0.13.2...v0.14.0
[0.13.2]: https://github.com/kanggu12/sidenote/compare/v0.13.1...v0.13.2
[0.13.1]: https://github.com/kanggu12/sidenote/compare/v0.13.0...v0.13.1
[0.13.0]: https://github.com/kanggu12/sidenote/compare/v0.12.3...v0.13.0
[0.12.3]: https://github.com/kanggu12/sidenote/compare/v0.12.2...v0.12.3
[0.12.2]: https://github.com/kanggu12/sidenote/compare/v0.12.1...v0.12.2
[0.12.1]: https://github.com/kanggu12/sidenote/compare/v0.12.0...v0.12.1
[0.12.0]: https://github.com/kanggu12/sidenote/compare/v0.11.2...v0.12.0
[0.11.2]: https://github.com/kanggu12/sidenote/compare/v0.11.1...v0.11.2
[0.11.1]: https://github.com/kanggu12/sidenote/compare/v0.11.0...v0.11.1
[0.11.0]: https://github.com/kanggu12/sidenote/compare/v0.10.2...v0.11.0
[0.10.2]: https://github.com/kanggu12/sidenote/compare/v0.10.1...v0.10.2
[0.10.1]: https://github.com/kanggu12/sidenote/compare/v0.10.0...v0.10.1
[0.10.0]: https://github.com/kanggu12/sidenote/compare/v0.9.0...v0.10.0
[0.9.0]: https://github.com/kanggu12/sidenote/compare/v0.8.1...v0.9.0
[0.8.1]: https://github.com/kanggu12/sidenote/compare/v0.8.0...v0.8.1
[0.8.0]: https://github.com/kanggu12/sidenote/compare/v0.7.0...v0.8.0
[0.7.0]: https://github.com/kanggu12/sidenote/compare/v0.6.4...v0.7.0
[0.6.4]: https://github.com/kanggu12/sidenote/compare/v0.6.3...v0.6.4
[0.6.3]: https://github.com/kanggu12/sidenote/compare/v0.6.2...v0.6.3
[0.6.2]: https://github.com/kanggu12/sidenote/compare/v0.6.1...v0.6.2
[0.6.1]: https://github.com/kanggu12/sidenote/compare/v0.6.0...v0.6.1
[0.6.0]: https://github.com/kanggu12/sidenote/compare/v0.5.2...v0.6.0
[0.5.2]: https://github.com/kanggu12/sidenote/compare/v0.5.1...v0.5.2
[0.5.1]: https://github.com/kanggu12/sidenote/compare/v0.5.0...v0.5.1
[0.5.0]: https://github.com/kanggu12/sidenote/compare/v0.4.2...v0.5.0
[0.4.2]: https://github.com/kanggu12/sidenote/compare/v0.4.1...v0.4.2
[0.4.1]: https://github.com/kanggu12/sidenote/compare/v0.4.0...v0.4.1
[0.4.0]: https://github.com/kanggu12/sidenote/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/kanggu12/sidenote/compare/v0.2.2...v0.3.0
[0.2.2]: https://github.com/kanggu12/sidenote/compare/v0.2.1...v0.2.2
[0.2.1]: https://github.com/kanggu12/sidenote/compare/v0.2.0...v0.2.1
[0.2.0]: https://github.com/kanggu12/sidenote/compare/v0.1.8...v0.2.0
[0.1.8]: https://github.com/kanggu12/sidenote/compare/v0.1.7...v0.1.8
[0.1.7]: https://github.com/kanggu12/sidenote/compare/v0.1.6...v0.1.7
[0.1.6]: https://github.com/kanggu12/sidenote/compare/v0.1.5...v0.1.6
[0.1.5]: https://github.com/kanggu12/sidenote/compare/v0.1.4...v0.1.5
[0.1.4]: https://github.com/kanggu12/sidenote/compare/v0.1.3...v0.1.4
[0.1.3]: https://github.com/kanggu12/sidenote/compare/v0.1.2...v0.1.3
[0.1.2]: https://github.com/kanggu12/sidenote/compare/v0.1.1...v0.1.2
[0.1.1]: https://github.com/kanggu12/sidenote/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/kanggu12/sidenote/releases/tag/v0.1.0
