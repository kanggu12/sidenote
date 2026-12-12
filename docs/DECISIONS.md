# Sidenote design decisions

These notes record the decisions behind Sidenote's design: what each part does, why it is that way, and the measurement
behind it where there is one. They are numbered in order, so a later note can narrow or replace an earlier one, and each
is filed under the first of its topics below. Figures come from measurement runs on the project's test PC (Windows 11,
RTX 4090); the scripts and their data are not published. The suites that check what the notes describe are in `tests/`
([tests/README.md](../tests/README.md)). The overview of the system is in [ARCHITECTURE.md](ARCHITECTURE.md).

| Topic | Notes |
|:---|:---|
| [Capture, change detection and when an analysis runs](#capture-change-detection-and-when-an-analysis-runs) | [1](#note-1), [3](#note-3), [6](#note-6), [11](#note-11), [14](#note-14), [16](#note-16), [21](#note-21), [22](#note-22), [26](#note-26), [30](#note-30), [34](#note-34), [35](#note-35), [40](#note-40), [44](#note-44), [51](#note-51), [55](#note-55), [56](#note-56), [57](#note-57), [64](#note-64), [69](#note-69), [71](#note-71), [88](#note-88), [91](#note-91), [93](#note-93), [97](#note-97), [103](#note-103), [126](#note-126), [128](#note-128), [130](#note-130), [145](#note-145), [146](#note-146) |
| [Choosing who answers (routing, handoff, spend) and what is sent](#choosing-who-answers-routing-handoff-spend-and-what-is-sent) | [2](#note-2), [10](#note-10), [10b](#note-10b), [48](#note-48), [49](#note-49), [50](#note-50), [53](#note-53), [54](#note-54), [71](#note-71), [77](#note-77), [78](#note-78), [81](#note-81), [88](#note-88), [89](#note-89), [117](#note-117), [127](#note-127), [140](#note-140), [141](#note-141), [142](#note-142) |
| [The local model and the answer prompt](#the-local-model-and-the-answer-prompt) | [3](#note-3), [15](#note-15), [41](#note-41), [66](#note-66), [71](#note-71), [76](#note-76), [80](#note-80), [94](#note-94), [100](#note-100), [107](#note-107), [108](#note-108), [109](#note-109), [110](#note-110), [111](#note-111), [115](#note-115), [117](#note-117), [127](#note-127), [135](#note-135), [139](#note-139), [140](#note-140) |
| [The agents](#the-agents) | [5](#note-5), [7](#note-7), [8](#note-8), [9](#note-9), [19](#note-19), [23](#note-23), [29](#note-29), [67](#note-67), [68](#note-68), [71](#note-71), [86](#note-86), [87](#note-87), [89](#note-89), [90](#note-90), [139](#note-139) |
| [Code checks](#code-checks) | [42](#note-42), [43](#note-43), [47](#note-47), [68](#note-68), [69](#note-69), [71](#note-71), [75](#note-75), [79](#note-79), [82](#note-82), [83](#note-83), [84](#note-84), [139](#note-139) |
| [The panel](#the-panel) | [4](#note-4), [18](#note-18), [20](#note-20), [27](#note-27), [28](#note-28), [33](#note-33), [44](#note-44), [45](#note-45), [52](#note-52), [58](#note-58), [59](#note-59), [60](#note-60), [61](#note-61), [62](#note-62), [63](#note-63), [65](#note-65), [70](#note-70), [72](#note-72), [75](#note-75), [83](#note-83), [90](#note-90), [91](#note-91), [92](#note-92), [93](#note-93), [95](#note-95), [96](#note-96), [97](#note-97), [98](#note-98), [99](#note-99), [101](#note-101), [102](#note-102), [104](#note-104), [105](#note-105), [114](#note-114), [116](#note-116), [118](#note-118), [120](#note-120), [122](#note-122), [126](#note-126), [128](#note-128), [132](#note-132), [133](#note-133), [134](#note-134) |
| [Speech](#speech) | [12](#note-12), [13](#note-13), [17](#note-17), [31](#note-31), [32](#note-32), [46](#note-46), [106](#note-106), [129](#note-129), [131](#note-131), [136](#note-136), [137](#note-137), [143](#note-143), [144](#note-144) |
| [Security and isolation](#security-and-isolation) | [18](#note-18), [28](#note-28), [37](#note-37), [38](#note-38), [39](#note-39), [43](#note-43), [47](#note-47), [85](#note-85), [87](#note-87), [116](#note-116), [124](#note-124) |
| [Deployment and packaging](#deployment-and-packaging) | [23](#note-23), [24](#note-24), [25](#note-25), [36](#note-36), [39](#note-39), [73](#note-73), [74](#note-74), [87](#note-87), [90](#note-90), [112](#note-112), [113](#note-113), [119](#note-119), [121](#note-121), [123](#note-123), [124](#note-124), [125](#note-125), [138](#note-138), [143](#note-143), [147](#note-147) |

A note that a later one replaces starts with "Superseded by note N". Its text is kept as it was: it says how that part
worked before note N and why, which is often the reason for what replaced it. What holds now is in note N.

## Capture, change detection and when an analysis runs

### <a id="note-1"></a>1. Debouncing is everything

A call on every frame would blow up cost and latency, so the capture program sends only when "the screen changed and
stayed stable for a few polls", and the server filters again by the distance from the last analyzed screen. Analyses
keep a minimum interval between them. The server waits for the screen to come to rest as well (`SIDENOTE_SETTLE_SEC`):
the frame waiting there is replaced by each newer one, so what is asked about is the screen the user stopped on rather
than the first frame of a burst, and a screen that never rests still goes after `SIDENOTE_SETTLE_MAX_SEC`. In one day of
use, 214 of 515 analyses started on a screen that moved again within 1.2 s. One rest is not like another, so there are
two of these waits. A frame whose predecessor arrived less than `SIDENOTE_BUSY_GAP` ago is part of a screen being driven
and has to rest `SIDENOTE_SETTLE_BUSY`; a frame arriving on a screen that had gone quiet is somebody reaching something,
and goes at the short `SIDENOTE_SETTLE_SEC`. With one wait for both, 50 of 122 analyses over 14 minutes of real use were
canceled by the next frame, 37 of them within two seconds of starting; replaying that stretch's frames against the two
waits leaves 138 starts instead of 203. After a run of answers that all find nothing (`SIDENOTE_QUIET_AFTER`) the
watching quiets down: a small change then waits `SIDENOTE_QUIET_SEC`, while a new window or page, a question,
**Reanalyze** or a drawn region is never held back. In one hour of that day's use the local model answered 293 times and
said "nothing to solve" 291 times, for 954,784 input tokens and 522 s of the GPU.

### <a id="note-3"></a>3. One analysis at a time, and cancellation

With a single worker, calls never overlap. When another screen arrives during an analysis, the call in progress is
canceled (`analysis_cancelled`) and starts over on the new screen (capped by [note 22](#note-22)). Loading the local
model is not part of the call: a model that is not on the GPU is loaded by a request of its own, which a cancel does not
close, and the next call waits for the same load; a pause or giving the GPU back stops it (a call still waiting for it
then fails), and the local time limit (`SIDENOTE_LOCAL_TIMEOUT`) bounds it. Ollama aborts a load whose request goes
away: with the load inside the call, two screen changes and then a spoken question canceled three analyses in a row
while the model was loading, the last 71 s into its load, and the spoken question waited 41.7 s for a load from the
start.

### <a id="note-6"></a>6. Swappable gate

Pixel signature by default. A different problem on the same template is caught by comparing the problem region
([note 21](#note-21)). The OCR gate remains as an option.

### <a id="note-11"></a>11. Scroll stitching first finds "the area that scrolls"

Coding test screens are split, so treating the whole screen as one vertical move fails on the fixed editor and header.
Two frames are cut into 40 px bands, the bands that moved by the same dy are found, the row range is settled first, and
the columns are judged inside it. The comparison is the normalized edge-energy mismatch `Σ|a−b|/Σ(a+b)`, so blank
margins do not sway it. A long result is split by the server into 1500 px tiles (40 px overlap): the model shrinks an
image whose long side exceeds its limit, so one tall image would smear the text.

### <a id="note-14"></a>14. Scroll stitching at native resolution

Browsers draw scroll positions on physical pixels, so the shift between native frames is an exact integer. Shrinking 4K
to 1600 wide turns it into a subpixel shift and the matching falls apart, so the stitcher takes native frames and only
the image sent out is shrunk.

### <a id="note-16"></a>16. Follow-up questions are separate tasks

A question being answered is not canceled when the screen changes. Context: the last real analysis and its screen, and
the three latest follow-up questions. When no image goes with a follow-up to the agent (the problem went as text, or was
a question heard), the problem goes again as the words it first went as (`words`), or the agent would be asked to fix an
answer to a problem it is not shown; it is dropped with the screen or the sound switched off, as everything else read
off them is.

### <a id="note-21"></a>21. The problem region decides whether to solve again

The answer's third line `REGION: x0 y0 x1 y1` (percent of the screen) is where the problem is. The server stores it
pulled in by 1 point on each edge (at most 20% of the box). Windows are often placed right against the problem, and a
box that takes in even a little of the neighboring window would solve the same problem again every time that window
scrolls. Boxes under 2% and values out of range are dropped. After that, a frame counts as new only by the signature
distance inside the region (`SIDENOTE_REGION_THRESHOLD` 0.25) (measured: using another window, whole screen 7.08, region
0.000; Q7 to Q8, whole screen 0.318, region 1.06 to 2.87). With no region known it falls back to the whole-screen
distance (`SIDENOTE_CHANGE_THRESHOLD`). Because of this rule the capture program sends even small changes (0.1).

### <a id="note-22"></a>22. A cap on consecutive cancels

An analysis in progress is canceled by screen changes at most `SIDENOTE_SUPERSEDE_LIMIT` (2) times in a row, and after
that runs to the end. On a real screen, 6 minutes of using another window canceled all 79 analyses, with 0 answers. With
the cap, the same reproduction answered at 55 s after two cancels, and did not analyze again while the other window kept
changing. An analysis that has run `SIDENOTE_SUPERSEDE_KEEP_SEC` (20 s) is in its long pass and is let finish too: of 16
analyses stopped after 30 s or more, 9 were followed by screens with nothing to solve, while a stopped analysis runs
1.35 s at the median.

### <a id="note-26"></a>26. The capture switches are enforced on both sides and survive restarts

The panel's `capture_set` changes the server state (`screen_on`, `audio_on`), and the server sends `control` to every
connected capture program (also when one connects). The capture program stops capturing the screen and closes the sound
device. Data that still arrives (from an older capture program) is dropped by the server. Switching the screen off also
deletes the last screen held. Switching sound off empties the buffer, utterances and transcript, so sound from while it
was off is never analyzed later. The switches and pause are kept in `/data/logs/.switches.json` and survive a server
restart: kept only in memory, a single `./sidenote login` turned a screen switched off for privacy back on. Tests: the
real `Sender` and both loops with only fake devices put in, 20 items (capture stops, the device closes, switching on
sends the current screen, the start state of a capture program that connects late, the caps display, records), and a
real container restart, 10 items (switches and pause kept, reconnection of a capture program with both switches off, new
analysis numbers, the screen from just before switching off, speech during pause). The capture program's tray menu has
the same two switches and sends the same `capture_set` over `/ingest`, so the server keeps them, every panel is told and
the program gets them back as `control`; they are grayed out while no server is connected, and the menu is built again
whenever what it shows changes (pystray builds a Windows menu again only after a click). Test: `tests/tray_switch.py`.

### <a id="note-30"></a>30. A failed screen is not solved again automatically

Failed frames are recorded as seen too, so that a usage limit or a broken CLI does not ask about the same screen every
1.5 seconds and pile up error cards (7 times in 10 seconds without it). Repeated failures rest automatic analysis: 60
seconds on a limit, otherwise from 5 seconds, doubling up to 60 seconds. Rests of 20 seconds or more are announced in
the panel. The **Reanalyze** button does not wait.

### <a id="note-34"></a>34. The capture program reconnects even with nothing to send

With both switches off, or a still screen, there is nothing to send, so without this the capture program would never
reconnect after a server restart (the panel would show it as off and the switches could not reach it). On every pass of
the screen loop, and every 0.5 s for a loop that is off, `keepalive()` checks the connection at 2-second intervals. A
connection failure is printed once, when the connection drops. Failures to grab the screen (the lock screen and the
like) and sound device errors do not end the loops; they retry, and a change of the default speaker is followed within 5
seconds. A sound device is reported as "open" only after it has actually recorded once.

### <a id="note-35"></a>35. Windows capture processes are found by command line

PowerShell `-like` does not treat backslashes as escapes, so the path goes in as it is: with the backslashes doubled it
finds nothing, and then `capture-stop`, `down`, the cleanup after Ctrl+C and the duplicate-run guard all do nothing. The
searching PowerShell has that path in its own command line too, so it is left out by its name: only the programs that
run the client are matched, by their whole names (cmd.exe, py.exe, pyw.exe, python.exe and pythonw.exe; a `py*.exe`
pattern also matches pycharm64.exe). A query that prints nothing is reported as unknown, not as a program running, and
the duplicate-run guard then asks the server whether a capture program is connected. After stopping, the processes left
are counted again, and "stopped" is printed only at 0. Tests use a fake capture process that captures nothing (a Windows
Python sleep).

### <a id="note-40"></a>40. The capture program starts capturing after it receives the switches

The capture program connects first, receives the switches (waiting up to 3 seconds), and then starts: loops started
right away record a second of sound before the server's `control` arrives, even when switched off in the panel (the
server drops it). Test: started with both switched off, 0 screens and 0 seconds of sound.

### <a id="note-44"></a>44. Pause and screen off also stop the analysis in progress

Pausing or switching the screen off cancels not only the automatic triggers but also the analysis running now
(`request_stop`), so that no late answer turns up after stopping. What stops depends on the reason: pause stops both
running analyses and follow-up questions, screen off stops analyses and follow-up questions that include a screen
(problems given only by voice go on), and sound off stops problems given by voice. Switching the screen off also drops
the screen being prepared (`screen_epoch`), later follow-up questions do not send the old screen, and the panel deletes
the screen thumbnails it holds (only hidden, they would come back when switched on). A cancellation reaches the panel
with its reason (`reason`), and a half-written answer stopped by pause or a switch stays with a **Stopped** mark.
Answers replaced by a new screen, a new utterance or **Reanalyze** are removed. A cancellation during the sending of the
start notice is reported to the panel too, so the progress indicator does not stay forever. There are no letter
shortcuts (R, P, L and / were confusing): everything is done with buttons, and only Esc (close a menu) and scrolling up
(stop following) act without one. Test: pausing or switching the screen off during an analysis gives
`analysis_cancelled` and no `analysis_done`; switching the screen off deletes the thumbnails; letter keys do nothing.

### <a id="note-51"></a>51. The capture program is one client, not half the program

Everything that reads the screen and the sound sits behind the `/ingest` protocol
([ARCHITECTURE.md](ARCHITECTURE.md#protocol)), and the server keeps no other way in: it counts clients, tells them what
to capture, and takes frames and audio from whichever one is connected. `client/capture.py` is the one that ships, and
the parts of it that use Windows (the window list that paints this tool's own panel out of the picture, the display
metrics that notice a monitor being plugged in, the notification icon) each return nothing anywhere else, so the screen
loop, the sound loop, the send gate and the scroll stitcher are plain Python on Pillow, numpy and mss. Checked rather
than claimed: that same file, run as a process on Linux against the running server with a fake grabber in place of a
display, is counted as a client and has its frame taken. The hello says which platform it came from (`capture/win32`,
`capture/linux`), so a second machine's client is told apart in the log. The server itself runs in a container and needs
nothing of the host but a port.

### <a id="note-55"></a>55. What keeps moving is left out of the change comparison while it moves

The change detector compares signatures (160x120 edge maps) by their mean difference, so a video call in a corner of an
otherwise still screen made every frame a new screen, and with no box for the answered problem (it was answered as text,
the GPU having been busy) the same problem went to Claude Code three times in two minutes, once cut off by the next
frame. Every frame marks the cells that moved by more than 12 in at least 2 of the last 4 steps from frame to frame;
those are left out of is_new, moved_on and jumped while frames keep coming. Once the screen has been still for 3 s
nothing is left out, so a scroll that has stopped is compared in full. A mask of "each of the last two steps" is not
enough, since a person in a call moves now and then: on a rehearsed call beside a problem page it held 21 to 236 of the
call's cells, the distance from the screen being analyzed reached 0.52, and the analysis was cut off with its Claude
turn under way. Counted over four steps the same frames stay under 0.26, and a problem that appears (one step of change)
is never left out (2.4). The settle reads the same mask (`stamp_frame`): a frame that changed nothing but what keeps
moving does not restart the wait for the screen to rest. Without that, the call's frames, one a second, kept the screen
from ever resting, so every analysis beside it waited `SIDENOTE_SETTLE_MAX_SEC` (8 s); rehearsed with it, the analysis
started in 1.6 s instead of 8.5 s (5.6 s with the margin of [note 71](#note-71)), with no cut-off, and its first words
came at 12 s instead of 37 s.

### <a id="note-56"></a>56. A drawn region is not saved

A drawn region lasts until the capture program starts again or the server restarts. Saved, a region drawn on one screen
hid every problem outside it in a later sitting, twice: once with a region of 16% of the screen, and once when a region
drawn the day before kept the models on a patch of desktop icons beside a problem; the alert at the top of the panel was
there both times and was missed. It is cleared when a capture program starts (its hello carries `flags`), not when one
reconnects after a dropped connection, which says nothing of the user's choice.

### <a id="note-57"></a>57. A problem scrolled together after its answer fills that answer out

The capture program joins a scrolled problem into pages (section 10 of [the guide](README.md)). When the last answer is
under 10 minutes old (SIDENOTE_CONTINUE_WINDOW_SEC), the joined pages go to the engine that wrote it as a follow-up
under the same card (app.CONTINUE_QUESTION): the answer is filled out from what the scroll revealed, the changed answer
first, or one line saying nothing changes. Solving it again from the start would put a second, full card for the same
problem under the first. It continues only an answer to a screen (not one to a problem heard) that is the last screen
analysis started, with no screen since that moved on from it: otherwise a problem the user scrolls right after moving to
the next one is filed under the old answer. Not while a region is drawn, not twice from the same pages, and not while
the agent's spend brake holds (then the pages are solved by the local model as a problem). The continuation and the
retry after a failed example have a slot each.

### <a id="note-64"></a>64. The capture program says why sound was lost only when it measured it

The minute line of the capture program's log does not say "this program fell behind reading it" for every WASAPI
discontinuity: a recorder with the same settings and nothing else to do got one too, never more than 60 ms behind its 2
s buffer, with the device position jumping 40 ms ahead, so Windows' side can lose sound by itself. The loop tracks its
own lag (time since the device opened less the sound read) and says it fell behind only when the lag rose far enough for
the buffer to have filled; otherwise the line says the sound was not lost by reading late. Over 25 minutes of real use
the minutes with drops were the ones with many screens sent (median 22.5 against 3), which fits both causes, so these
lines are what tells them apart.

### <a id="note-69"></a>69. A scrolled problem joined under a fixed bar, its continuation checked

scroll_shift compares each band over the rows that changed only, the mean taken out there, and reads 40, 80 and 120 px
as 9, 18 and 27 rows. With the mean taken out over all rows, a header that stays put moves with every change of the page
under it, and the right shift (18 rows) matched at 0.90 of the unshifted error against the 0.55 it needs, so nothing was
joined. The code a continuation ends with (its own when it wrote some, else the answer's) is run on the whole problem's
examples under the continuation, and a failure gets the retry a failed first check gets (app.check_continuation):
unchecked, a continuation said the three new examples came out right from working them by hand. Rehearsed with the whole
"String Compression" problem drawn as a page in a coding test site's layout (the site's header on top, the problem pane
scrolling under it, the editor beside it) and the screens of someone scrolling to its example table fed through the
capture program's own screen loop: the first answer was checked on the one example its screen showed, the continuation
on all five, 5/5. The check's log names the examples it left out.

### <a id="note-71"></a>71. A typed line holds the settle, and other server rules

Rules of the server, each a check in `tests/integ.py` (`test_server_examples_hold`):

- The screen being driven is a change of 0.08 or more outside the moving cells and two cells round them
  (`driven_threshold`, `LIVE_MARGIN`). At `change_threshold`, the mark of a new problem, a line typed into an editor
  (0.19 to 0.23) does not hold the settle, and an analysis began every three seconds while the user typed. The margin
  keeps a video's wandering edge out; its first frames still count, so the rehearsed corner call of [note 55](#note-55)
  starts at 5.6 s, not 1.6.
- The examples: a class problem's calls go through `seen_cases` too; a string is looked for with its spaces folded as
  the text's are, and a number by value ("2.00000"); a number read in quotes is a number only where the problem writes
  it bare (`pipeline._expected_as_shown`), and `_same` does not take "94" for 94.
- A head is lifted only as a word of its own with its ANSWER line, outside code. A written-out tool call has to begin a
  line and carry its parameter, so an answer explaining `<invoke>` is not cut.
- The web turn of [note 67](#note-67) is for a question about the present only (`present_question`: a version, a
  release, a price or the news as of now), so an error message searched keeps the warm session and the effort set, and
  its first word is not timed for the routing. The facts put the official release page first, each address once, with
  dates.
- A turn that ended in an error after it went out is paid for (`Spend.failed`: its cost, or a cut-short turn's) and
  keeps the row of empty answers, and what went out stays on the card's record.
- The busy-GPU hold doubles until the slow model itself answers at its usual rate (not the smaller one), its streak is
  bounded, and a hold made longer while it runs is told to the panel.

### <a id="note-88"></a>88. A problem seen again is known by its picture; an agent at its limit rests

`server/repeats.py` keeps gray pictures of the last six answered boxes (30 minutes) at 1600 work pixels, high-passed
(the image less its 9 px box blur), and looks for them in the box the first pass gives a hard problem, before the agent
or the thinking pass: the picture is cut in bands of about 24 px (3 to 8), each correlated (normalized cross-correlation
by FFT) over the new box with a 12% margin and the other way round; it is the same problem when every band (all but one
from four up) scores 0.70 or more at one common place, and fewer than three bands with any detail decide nothing;
[note 93](#note-93) adds a comparison in pieces and [note 97](#note-97) a search of the whole screen and a floor on
glyph agreement. The kinds need not agree ([note 91](#note-91)). Calibrated on the bench's 40 real screens with the
local model's boxes: without the high-pass, unrelated screens of the same layout (a white pane beside a dark one)
matched at 0.95; with it, the 1,560 pairs of different problems score at most 0.525 and none passes 0.70, while 89 of
140 simulated repeats (the box redrawn, scrolled 37 or 121 px at 4K, scrolled with code typed beside it) are found; the
rest are thin boxes or heavy typing and are solved again, the safe side. A look costs about 0.3 s. A repeat ends the
analysis (pipeline.Repeat), the change watch moves to the new box, and the panel is told once per answer; **Reanalyze**
always solves. Without it, in real use a knight-move problem was solved three times in nine minutes and a multiplication
twice: scrolled or come back to, the problem stood elsewhere, and the change watch only knew the old box had changed. An
error that names a usage limit (or a rate limit) rests the agent until the time it gives (pipeline.limit_until reads
"resets Nov 3, 3am", "resets 5pm", "try again in 2 hours 13 minutes"; an hour without one, two minutes for a rate
limit), for the watching and the user alike, with an agent_limit event and one notice: Claude Code was otherwise asked
15 times in 17 minutes after "You've hit your weekly limit". Checks: tests/repeats_check.py.

### <a id="note-91"></a>91. Answers are kept, and a problem seen again is also known by its words

`server/history.py` keeps each answer in SQLite (`history.sqlite` in the log folder) with its follow-ups, its code check
and the small picture of its screen, under an age and a size limit; the panel restores them on load and filters by day,
kind and words. The answer keeps a yellow highlighter on every kind, and alert bands are sticky under the bar. The
picture check of [note 88](#note-88) runs whatever kind the first pass reads (the 1,560 pairs of [note 88](#note-88)
held across kinds), and the words about to go to the agent are compared with those of recent answers (difflib 0.85 and
the same numbers, `repeats.same_words`, which [note 93](#note-93) makes stricter): the same ten questions were solved
twice in real use when, on a busy GPU, the small model called the essay "other" and gave no box, so the picture check
was skipped twice over. The look is Classic ([note 98](#note-98)), and the right column moves as [note 102](#note-102)
says.

### <a id="note-93"></a>93. A repeat matches glyph by glyph, and history writes never wait

- Calling a new problem the same loses its answer, while calling the same one new only solves it again, so the repeat
  check refuses what it cannot tell apart. Once the bands of [note 88](#note-88) agree, the picture is compared in
  pieces of 36 by 24 work pixels at that place: a scroll landing between pixels blurs every piece about alike (min over
  median 0.86 at worst, 4K renders drawn at 1600) and a changed glyph falls away from the rest, so a piece may lose at
  most 1.25 times the median's own loss plus 0.015. On bands alone a changed number scored 0.999. With no band tolerated
  this also refuses a typed-over line, the safe side: it is solved again.
- The words need the same numbers and operators in order, the same counts of the words that turn a question round, and
  no run of six changed letters: without that, "128 + 57" and "128 - 57" passed the words at over 0.96.
- History writes go to one thread and are never awaited, since each await is a place a cancel can land (a follow-up
  stayed "analyzing"; an answer lost its check). The size cap counts pages, not characters. The limit and the hour's
  spend survive a restart (`.spend.json`).
- In the panel, history is fetched on every connection, a card the drop cut off is replaced by the whole answer, a page
  opens on the newest answer, the view stays on the entry read while crossing a gap, filters count and say when nothing
  matches, and Export writes what is listed.
- Performance, by measure: from 4,000 characters a live answer freezes finished blocks and draws only its tail (30,000
  characters: main thread 91% to 31%, the stream's last third 21 to 59 fps), a folded answer's body is drawn when opened
  (200 restored: 560 to 285 ms, 80,000 to 23,000 nodes), the listening bars animate a transform, a check replaces only
  its row, and New's bar and question box are solid rather than blurred (about 60% of a scroll's CPU in software
  rendering).
- Left as they are, by measure: content-visibility (scrolling got slower and scrollHeight misleading), a thumbnail route
  (18 ms at 200 rows on loopback), the output guard's rescan (0.46 ms a delta at 30,000 characters), and the index
  rebuild on a status message (21 ms at 200 rows, 0.1 a second).
- Checks: tests/panel_new.py, tests/repeats_check.py.

### <a id="note-97"></a>97. Red for what is marked, every detail shown, a moved repeat found

The right column shows every detail it holds ([note 102](#note-102)). A capture program that is off is gray and its
switches disabled, not red. The agent card names the model, the effort, the thinking mode and the output limit as they
are: `agents.probe_cli` starts the CLI as for an answer with its API address on a listener here and reads them from its
first request, which nothing else says (0.4 s, no API call). The account it is signed in as is added only to what the
panel gets (`panel_engines`), not to `/health`, `/stats` or the logs. Averages of TTFT and TPS are in the sums
(`telemetry.totals`), and each answer's meta line has its own. A code check lists every run (`rows`): input, expected,
output, verdict. Every kind of answer is set in blocks; every kind is in the ink, and the red pen is left to what is
marked on the page (the margin, a label, a question's number), since a page with every heading in it was all red.
Tables, pictures, programs and commands are numbered and captioned (`captionFigures`). Chart series put red late,
validated on both themes. The panel draws what a crop takes (`shown_box`), not the model's first box: once the box was a
third of the problem while the crop held it all. The repeat check also searches the whole screen for the latest problem,
for a window dragged across it, and a glyph-agreement floor (`TILE_MEDIAN` 0.6) stops problems that share only blank
layout: on 29 real screens, different pairs called the same went from 18 of 812 to 0, and a window moved 10% and down 2%
was found on 15 of 29, from 6. A look ends as soon as a second band is found nowhere, which took a new problem's look
from 0.58 s to 0.25 s. The start window has no acrylic, which painted over everything Tk drew. The tray's right-click
menu is drawn by a small program of its own (`TRAY_MENU` in `client/capture.py`, run for as long as it is open,
answering in its exit code), since Tk in a thread of the capture program can bring it down when Python frees it from
another thread. Windows' own menu, in its dark style (uxtheme ordinals 135, 136), stays for a Python without tkinter.

### <a id="note-103"></a>103. The tray's right-click menu is drawn with the panel's own parts

So the capture program reads as part of the same tool as the panel. Each item wears the panel's own mark (the screen and
the sound as on the capture card, lit green while on; the turn of **Reanalyze** for **Restart capture**; a box with an
arrow for **Open the panel**; the power mark for **Quit**), the state line is the panel's pill (green taking, gray
taking nothing, red with no server), and the switches are the panel's, with their rim and the knob's shadow. Tk draws
its shapes unsmoothed on Windows (the switch's edge stepped at 100%), so everything but the words is one picture drawn
three times over in Pillow and brought down, under Tk's own words. It is checked where Tk and a virtual display are at
hand, with Windows' calls stubbed and every row under the pointer in turn (tests/tray_switch.py), since a slip there
would otherwise show only as the tray falling back to Windows' plain menu.

The desktop shortcut's windows (`client/launch.pyw`) are made the same way: the menu's colours and fonts (Malgun Gothic
for Korean) and its language, where the start's window had kept older colours and spoke English only. A failed start,
or a second click while one is going, says so in that window: a red or a grey mark before a short title, the launcher's
last lines to select and copy with the end in view, and a **Close** key. Windows' own message box is left for a Python
with no tkinter. The shortcut runs the Windows Python the capture packages go into, Pillow among them, so the windows
are drawn as the menu is: the glass, the steps' pills, the groove and the key three times over and brought down, under
Tk's words; plain Tk shapes are left for a Python without Pillow. The window goes once the click on **Close** has been
dealt with: taken away inside the canvas's own handling of that click, Tcl ended the program on a virtual display.
Checked in `tests/launch_window.py`, with the colours read out of the menu so the two cannot drift apart again.

### <a id="note-145"></a>145. On a Mac the screen and the sound come under one permission, and its absence is said

Without Screen Recording, macOS refuses nothing: a grab returns the desktop picture with no windows on it, and the window
list comes without titles. The capture program sent that picture as the screen, so the panel showed a working capture that
never found a problem. Measured on CI's macOS 15 and 26:

- `CGPreflightScreenCaptureAccess` keeps its first answer for the life of a process, while a process started later gets
  the new one at once, and the grabs of the old process become right at the same moment. So the program asks through a
  short-lived copy of itself every few seconds while it is refused, sends no screen meanwhile (`caps.screen_denied`), and
  goes on by itself once it is allowed.
- The sound library records inputs alone on a Mac, and refused even those: Core Audio takes blocks of 512 frames at most,
  where the program asked for two seconds of them. The speakers' sound needed a driver that makes an input of it.
  ScreenCaptureKit hands the Mac's own output over from macOS 13 on, at 16 kHz in one channel, under the permission the
  screen has already, and goes on with silence while nothing plays. A source that sends nothing at all for 5 s has ended
  without a word, and is opened again.
- The screen's grabber keeps the size a display had when it was made, so a changed resolution or a display plugged in gave
  a cut or stretched picture. The displays' places and sizes are compared before each grab.

`tests/mac_capture.py` checks these on a Mac, and `tests/mac_app_open.py` the built app before and after the permission.

### <a id="note-146"></a>146. A Mac's private browser windows are told through Accessibility

**Skip windows** goes by titles, and its default list names the browsers' private windows. The titles the window server
gives on a Mac hold the page's name alone for Chrome, Edge and Safari, so none of their private windows was ever skipped
there; Firefox writes it in its title. The title Accessibility gives has it: "Page - Google Chrome (Incognito)", "Page -
Microsoft Edge (InPrivate)", "Page, Private Browsing" in Safari, each in the browser's own language.

- The program asks a browser for its windows once for each new window, 5 to 70 ms, and keeps the answer with the window's
  number: a window does not become private or stop being so.
- A window in one list is found in the other by its place and the start of its title. Safari opens a private window right
  over the one before it, where both showed one page with one title in one place, or one title began as the other did: both
  lists come front first, so their order tells the two apart. Where even that does not say which, the window that may be the private one counts as it.
- Only an answer whose title and place both agree is kept. The two lists are read some milliseconds apart, and a private
  window that went on to another page in between matched an ordinary one that had its old title: kept, that had the window
  sent for as long as it was open. Any other answer counts for the moment, and the browser is asked again.
- Until its browser has answered, a new window holds the screen back, for up to 3 s: the screen that goes out late is the
  smaller loss.
- The permission is asked for from the menu bar icon alone, never at a start. Without it the rest of **Skip windows** works
  and the panel says what cannot be told (`caps.skip_limit` `private`).

## Choosing who answers (routing, handoff, spend) and what is sent

The routing as a whole, with its picture and the conditions that send a problem to the agent, is in
[ARCHITECTURE.md](ARCHITECTURE.md#who-answers).

Also on this topic:

- [71. A typed line holds the settle, and other server rules](#note-71)
- [88. A problem seen again is known by its picture; an agent at its limit rests](#note-88)

### <a id="note-2"></a>2. A vision model reads and solves, with no OCR

The pipeline goes straight from capture to a vision model: the local model first, and the agent for the problems that
need reasoning ([note 48](#note-48)). One vision call does detection, classification and solving: the fast pass for what
it can answer at once, and the agent's call or the thinking pass for the rest.

### <a id="note-10"></a>10. Problem-region crop (optional, only with OCR on)

Superseded by [note 10b](#note-10b).

With `SIDENOTE_CROP` set and OCR on, the screen is cropped to the text area (plus a margin) to drop the background.
Change detection never reads that crop, so the crop cannot make it miss a new screen. The crop that goes out to the
agent is cut from the model's own box ([note 10b](#note-10b)).

### <a id="note-10b"></a>10b. Growing the model's box to its block of writing

This is `grow_to_block` (`SIDENOTE_CROP_SNAP`). The model places its box by eye and often lands inside a paragraph, so
the crop that goes out holds part of the problem and the answer is to a question nobody asked. The box is walked out to
the gutters around it; the ink is read either way from the page's own color, because an editor is usually light letters
on a dark page and reading only "darker than the page" there marks the background as ink and never finds a gutter.
Measured on the 102 boxes four runs of the known-answer set recorded: the box with its margin alone holds the whole
problem on 95 of them and keeps as little as 36 per cent of one; this takes it to 99 with the worst at 63 per cent. A
line that runs unbroken across nearly the whole window (a toolbar's edge, a pane divider) is taken for the window's
frame and left out of the test across it: one such line in the box's rows put ink in every column, the walk sideways ran
to both edges of the window, the guard below refused a growth that wide, and a 4K crop kept 87 per cent of its problem.
The text detector can be asked as well (`SIDENOTE_CROP_SNAP=detector`), and was measured rather than assumed: it is
reached on 18 of the 102 recorded boxes, where the walk ran out of room rather than meeting a gutter, and holds the
whole problem on none more than the walk does, for about 1.2 s of CPU each time, so it is not the default and is not in
the image. Every growth is refused unless it is free, because a crop is shrunk to `CROP_MAX_SIDE` before it goes out:
unguarded, one 4K crop came back with its text at less than half the size, and three screens came back as the whole
desktop, which would also have walked past the check for personal data that the whole screen has. It is off for anything
that already means what it says: the halves of a screen, the whole view, and the region the user drew.

### <a id="note-48"></a>48. The local model answers first, and every stage has a switch

A vision model on this PC (gemma4:26b through Ollama on the GPU, on a network with no internet) reads every problem: a
fast pass answers what it can at once and hands the rest to a thinking pass, which also gets the problem cut out at the
screen's own resolution, and web search through SearXNG covers current facts. The cloud agent is an assist given only
the problem (by default a crop of the problem part): in the default `hard` mode it solves the problems that need
reasoning of the types chosen in the panel, and of any type when the local model would be 1.5 times as slow to start
([note 53](#note-53)); `verify` has it check each local answer instead, `all` gives it every problem, and `off` keeps it
out. A reply from the agent with no header line at all is it declining rather than answering. When the agent declines a
screen, the local model answers it instead (**The local model answers when the agent declines**, `local_on_decline`, on
by default): what did leave the PC stays on the card, and what the agent wrote is cleared from the card first (`restart`
on the stage message) so the new answer is not written underneath it. With the switch off, with no local model, or when
the local model fails on it or writes nothing, the agent's own reply is the card, so the problem always ends with an
answer of one or the other. Every stage has a setting in **Solver settings** (`settings.py`) that applies to the next
analysis and survives restarts, and each answer lists what left the PC. Switching the agent off also reaches an analysis
already under way: it is asked again once the payload is made and again after a confirm, so the problem does not go out
on a setting read before the switch. Design, decisions and measurements:
[`DESIGN-local-first.md`](DESIGN-local-first.md). Test: 35 of 36 on the known-answer set with the local model alone,
code tests 3 of 3.

### <a id="note-49"></a>49. Several problems on one screen

The prompt says to solve every problem that is there in number order, to put the answers on one `ANSWER` line
(`1) ③  2) X`) and to give a `REGION` that wraps all of them. Seven screens of the known-answer set are built to measure
it (a quiz of three questions, a test page of two, one problem with three sub-questions, two questions in a messenger,
two output-prediction snippets, three work questions on a wiki page, and two problems in two separate windows). The
local model answered 14 and then 15 of the 15 problems over two runs (the one miss was a misread character in a code
snippet, not a skipped problem) and listed them on the ANSWER line on every screen; Claude Code answered 13 of 15 and
declined one screen. What makes the crop whole is the margin around the box, not the box: the `REGION` line itself wraps
54 to 91 per cent of the problems' text, while the crop cut from it holds all of it on 4 of 6 screens for the local
model and 6 of 6 for Claude Code. Two problems in two windows are both answered because the thinking pass sees the whole
screen beside the crop. The region the duplicate check watches is left as the model drew it rather than widened to the
crop: on a screen of several problems the one thing that changes inside an unwatched problem is the user writing their
own answer into it, and re-solving the screen for that is the waste the watch exists to avoid.

### <a id="note-50"></a>50. The agent is told the editor's language

The problem box is kept off the code editor on purpose (typing there must not read as a new problem), so a crop of it
has no editor, and the agent is given the crop and a fixed request. Sent the problem part of ten screens whose editor
holds a C++, Java, Kotlin, Go or JavaScript template, Claude Code answered in Python on all ten, and in the editor's
language on all ten with the editor in the picture. So for a coding or algorithm problem that goes as the problem part
or as text, the local model, which has the whole screen, is asked for the language by name (`analyzer.EXTRACT_EDITOR`,
about 0.9 s, at most `EDITOR_WAIT` before the agent goes on without it), and that one word goes with the request and is
listed with what was sent. It named the editor's language on all 14 known screens that have one; on 11 of 39 without one
it named the language of the code they show (a traceback, a Java question), which is where an answer's code belongs
there too, so the sentence says "the editor or the code" and claims no editor. No more of the screen goes out for it:
widening the crop to the editor would shrink the problem's own text, which the crop guard refuses everywhere else.

### <a id="note-53"></a>53. The agent takes what the local model would be slow on

The rule: a problem the local model would take 1.5 times as long as the agent to start answering goes to the agent,
whatever its type, and the local model answers only when the agent declines, fails, is offline, signed out or over its
spending limit. The first pass stays local: it starts in about a second, faster than the agent, and most screens hold
nothing. When it says a problem needs reasoning, the pipeline compares the thinking pass's time to the first word of its
answer with the agent's (pipeline.Speed: the median of the last 15 of each, kept in the log folder; before anything is
measured 20 s and 8 s, from six runs over the 56 known screens and from real use of Claude Code) and sends it to the
agent when the ratio is 1.5 or more (SIDENOTE_LOCAL_SLOW_RATIO), or while another program has the GPU. The type list
(**Types the agent solves**) still sends its types to the agent when the ratio does not hold; by default it holds work,
essay and other beside algorithm, coding and math, since the local answers to those three were found shallow. Measured
on 46 recent LeetCode problems with the editor's template given: Claude Code passed the examples of all 46 (median 14,
22 and 27 s for easy, medium and hard), the local model 42 (16, 53 and 104 s, one at 448 s).

### <a id="note-54"></a>54. A first pass that brings nothing in 6 seconds hands the screen on

The first pass normally starts within a second or two (p90 2.0 s over a week of screens); nothing by
local_first_token_sec (6 s) means another program has the GPU. When the agent could take the screen, it gets it then,
instead of after the first pass's 45 s limit (`SIDENOTE_LOCAL_FAST_TIMEOUT`), which every busy screen otherwise waits
out (13 times in a week of screens, and once a problem on screen took 83 s to answer, 45 of them waiting). The GPU is
counted busy, so the smaller model reads the next screens for the hold. Without the agent the pass waits out its limit,
there being nothing else to answer with. A first token is any token: an answer, thinking or a tool call (a search can
come first). The pass that brought nothing has not read where the problem is, which the crop and the problem text both
start from, so it is asked once more, with the same deadline, on the model used while the GPU is held: a screen with
nothing on it ends there, a problem goes to the agent as its crop, rather than the busy GPU writing out the whole screen
with no time limit and an empty screen ending in a toast and a thinking pass. When that look brings nothing either,
nothing leaves the PC; a screen the watching asked about then leaves no card (a quiet back-off of 15 s to a minute and
one note per busy stretch), while **Reanalyze** and a spoken problem still get theirs. A wait behind this server's own
request does not count the GPU busy.

### <a id="note-77"></a>77. Which engine answers, and why, is in the log

Pipeline.solve logs, for every problem it routes, the engine and the fast pass's type and route, whether it counts as
hard, a handoff, the GPU slow here, the agent on, the mode and a brake when one holds, and `NotSent` logs and records
(`agent_not_sent`) why nothing went ([note 78](#note-78)). Without that, a coding problem answered by the local model's
thinking pass in 169 s on a busy GPU, while the agent (Claude Code) was on and set to take such problems, left no record
of which condition sent it there. Its events narrowed it to the agent's branch ending before anything was sent: no
brake, no refusal, no error, no outbound record, and the thinking pass under way 7 s in. That left `NotSent`, the
problem written out from the whole 4K screen coming back as nothing or with numbers shaped like personal data in it, a
path that had no record of its own.

### <a id="note-78"></a>78. Where a problem is written out from when its box places nothing

The fast pass's box that runs into the next window places nothing, so nothing is cut for the agent, and the problem goes
as words written out on this PC. On a landscape screen 3200 px or wider whose box keeps at least 1.2 times the screen
image's resolution (`pipeline.box_first`) the words are read from the box, and from the whole screen only when it gives
nothing; any other screen is written out from the whole screen, once, which the model gets 1600 px across. Measured on
the multi-window screens of DESIGN-local-first.md section 11 (63 real fast passes, 11 boxes that placed nothing, and a
box the size of the one in [note 77](#note-77)): on the 4K desktops the whole screen came back with nothing 6 times of 6
at 100 and 125 per cent scaling and lost 2 or 3 of 7 key phrases each time at 150 per cent, where the box (its crop at
0.66 of the resolution, the screen at 0.42) gave all 7, 9 times of 9. At 1440p and 1080p the whole screen gave the
problem whole, and the box, half in another window, lost the middle of a statement it ran off (`roi_corner_1440`) or
wrote out the code in the editor beside the problem (`roi_split_editor`), which the agent is never given. The box is cut
as the model gave it (`read_images`, as the thinking pass reads it), stays on this PC, and what is read from it goes
through the same check for numbers shaped like personal data. On the large screen the code check and **Problem text**
then read the same box (`Outcome.local_view`).

### <a id="note-81"></a>81. The verify mode reads the problem where the answer's own path reads it

The answer carries the model's own box, placed or not (`Outcome.seen`, the fast pass's box), and the verify mode passes
it on as the answer's path does ([note 78](#note-78)); smaller screens read the whole screen once
(`tests/agent_first.py`, verify). Made from the placed box alone, the payload on a 4K screen whose box ran into another
window went from the whole screen, which there comes back empty, and nothing was sent (`NotSent`), where the agent's own
answer on the same screen read the words from the box. Only the fast pass's box counts: a direct pass (no thinking, no
first pass) writes its REGION y first at times, so it gives none. **Confirm before sending** previews the problem's
words, not the end of the request, which in this mode is this PC's own answer and would hide them behind a long one. The
log line of what the agent gets says when its words were written out from the box, so whether the route is taken in real
use is one search of the log. Rehearsed on the real server with a 4K desktop at 150 per cent and the problem's window
listed as two: the box placed nothing, 528 characters of the problem went to Claude Code with the editor's language, its
first word came at 10.6 s, and the example check read both examples from the same box and passed them.

### <a id="note-89"></a>89. The local model stands in at the agent's limit, and the record says why

The rule for the agent's limit: answers come from the local model where they can, not from another agent. With that
model switched on that is so already; switched off, it stands in (`Pipeline.standing_in`: a used-up plan, a lost
sign-in, the hourly cost ceiling; the setting `local_fallback`, **The local model stands in at a limit**, on by default)
through `Settings.stand_in`, which makes `on("local_llm")` true without changing the switch the panel shows, so the
thinking, the web search and the smaller model on a busy GPU work as when it is on. A two-minute rate limit
(`Spend.limit_kind` "rate") and the cool-down after empty answers in a row (the screens hold nothing) do not load it.
The limit is armed in `_agent_solve` itself, so it holds on the agent-only path too, and the problem that met it is
answered by the stand-in. engine_watch tells the panel when it starts and ends and takes the model off the GPU at the
end, once nothing is running. At the ceiling, **Reanalyze** still goes to the agent whatever its kind, as with the model
off; the watching's own screens keep the mode chosen in the panel, so easy ones stay on the fast pass. The rest comes
from two weeks of the event log:

- `events` prints reason, after, of, score, engine, via and sent, and `report` breaks the cancels, the repeats
  ([note 88](#note-88)) and the agent's turns that found nothing down by those. Every cancel had its reason in the log,
  but with none of those fields printed it read as unrecorded: 358 of 486 cancels were a newer screen, 49 of those after
  more than 10 s (2,137 s in all).
- analysis_done says what went (`sent`) and why the agent got it (`via`: handoff, unknown, slow, kind, all, only), so a
  look at what the agent was sent needs no server log. The agent's "nothing to solve" turns cost $15.97 in 401 turns,
  almost all on two days, and after them about $0.4 a day, from stitched pages, crops and first passes too slow to read
  the screen.
- The card shows the thinking pass's last finished sentence (`pipeline.thought_line`, from the reasoning stream the
  analyzer reads for the character count), not only the count: in real use the local model took 30 s to its first word
  on a screen at the median and 100 s for the slowest tenth. The fast pass is not asked to write a line for this, since
  one more form in a prompt costs the other readings (`EXTRACT_DESIGN`).
- With no examples to check, the local model is asked on its own for three inputs the problem allows, without answers
  (`EXTRACT_PROBES`), and the code runs on them to see that it ends without an error (`codecheck.run_cases` with
  "probe"): 12 of 17 code checks had run nothing for want of examples. No retry is asked from such a run: the input may
  be the one at fault.
- The agents' edges: Codex 0.165's "try again at 12:26 PM" is read, as is the form with a day; Codex's canceled turns
  are not priced, since it reports no prices (at $0.04 each, 50 of them tripped the $2 ceiling; `Spend.priced`); Codex
  sends its answer whole, so a quiet stream is one still working, which only the turn budget bounds. The Anthropic API
  agent has a turn bound and reads `stop_reason` (a refusal goes to the local model, a cut answer says so), and it
  streams with a limit of 64,000 tokens (`STREAM_MAX_TOKENS`, or `SIDENOTE_MAX_TOKENS` when that is larger), since its
  thinking cannot be turned off and counts against the limit; `SIDENOTE_MAX_TOKENS` (8,000) stays the local model's
  limit. "401" inside a request id is not read as a rejected sign-in. A chart rendered without a cluster keeps one
  runner token (`runner.token`, `runner.existingSecret`), with a checksum that rolls both pods when a given token
  changes.
- In the panel, a jump to an answer stops the following of the newest one, a countdown never says "3 h 60 min", and a
  search does not match an answer's head lines.

### <a id="note-117"></a>117. What this PC's model cannot answer goes to the agent

A problem the local model took ended in an error when its thinking pass failed, with the agent on: the agent took a
problem over only before the local model had it, and the local model the agent's only after the agent failed. On a GPU
that a video call was using, the thinking pass's pictures were read in 5 to 45 s each, where 0.3 to 2.3 s is usual; a
request the runtime had been told to drop went on with its picture for over two minutes, the next request waited
behind it, and the problem waited out `local_timeout` (180 s) and ended in an error. Now the agent takes a problem
whose thinking pass fails, as the local model takes the agent's: on the same card, cleared of what the local model
wrote, with a note saying so. A follow-up the local model cannot answer goes the same way. And the pass is not
waited on that long when the agent can take it: no token of any kind (thinking counts) by
`local_think_first_token_sec` (30 s; 45 s for a model not yet warm), or its stream silent for `local_stuck_sec`
(60 s), gives it up, and the GPU is counted busy (GpuPace), unless another request of this server was streaming,
which the silence may have been the wait behind.

Measured on the 43 screens of the known-answer set with the video call on the GPU, the 35 thinking passes brought their
first token at a median of 9.4 s, and after 30 s in 7 (40 to 131 s), each of those then taking minutes to answer. A
model just started reads its first picture as fast as later ones (0.6 to 2.2 s over four starts, the call still on), so
nothing is warmed ahead: the slowness comes and goes with the other program. Run through the pipeline with the agent
there to take over, under the same call, 15 of the screens were answered with no error: 13 by the agent at a median of
4.0 s, the first pass's deadline and the busy GPU's hold (notes 53 and 54) sending them before a thinking pass began,
and two by the local model, in 72 s and in 206 s (a 4K screen whose problem could not be placed, which may not go to the
agent as its problem area). What the new deadline catches is the case those miss, a first pass that starts in time and a
thinking pass that then waits, which is how the problems that ended in errors went.

Nothing is handed over with the agent off, over its spending limit, kept from the problem (not sent: **Confirm before
sending** not given, numbers like personal data), or when it has had the problem already (it failed or declined);
the pass then waits as before, there being nothing else to answer with. When the agent fails too, the card says that
both could not answer, each in the panel's words for its kind of failure.

## The local model and the answer prompt

Also on this topic:

- [3. One analysis at a time, and cancellation](#note-3)
- [71. A typed line holds the settle, and other server rules](#note-71)

### <a id="note-15"></a>15. Answers by type, with a one-line answer

The prompt sets how to answer for each type (mcq, short, essay, coding, algorithm, work, math, diagram, other). Graded
with the real model on 10 screens that are not coding tests: 10/10; on 13 adding the same quiz and a real split screen,
every answer was right as well. It also says what each type owes beyond the answer (why the other options are wrong, why
the complexity comes out that way, what command would confirm the diagnosis, what to check the arithmetic with), because
without it the answers were thin: over the 56 known-answer cases the body went from 669 characters to 941, the ones that
say why another option is wrong from 1 to 6, and the ones that name an edge case from 0 to 5, with the answers
themselves unchanged at 55 of 56 and the header lines at 55 of 56. Asked case by case which of the two answers is the
better technical answer, blind to which prompt wrote it, Claude (as the judge) chose the fuller one 34 times against 16
with 6 ties. It costs time: the median case went from 17.9 s to 23.1. Saying it the other way round, by replacing the
line that asks for brevity instead of adding to it, was measured first and is worse: 53 of 56, with one answer coming
back as three header lines and no body at all and another giving up on a search it makes otherwise. The agent writes to
the same prompt, and with Claude Code it lands the same way there: on ten screens of the kinds a day's log showed it
answering, the answers and the header lines are unchanged (8 of 10 and 9 of 10 either way, the same two cases), the body
goes from 734 characters to 1,790, the median case from 8.5 s to 15.1, and the blind judge takes the fuller answer 9
times out of 10. Measured with no local model at all, so the whole screen goes to Claude Code and no GPU is involved;
ten screens twice cost $1.81.

### <a id="note-41"></a>41. Technical and knowledge problems only

Personal questions such as motivation, strengths or self-introduction, speaking and answering strategy, and advice on
attitude are not solved; they pass as `TYPE: none`. An analysis of the question's intent, the structure of an answer or
speaking tips is never written. Taking such questions would make answers drift into coaching, so the scope is stated in
the prompt. If the model now and then puts an explanation before `TYPE:`, the server and the panel strip the preamble
before the first `TYPE:` line so it does not leak into the answer. Test (real model): career, self-introduction and
motivation questions give `none`; questions about technical terms are solved. A technical question is solved wherever it
shows: one line in the local model's prompt names a list of technical questions in a picture, a poster, a video
thumbnail or a slide, small on the screen or beside other windows, as a problem to answer. Without it, a screen with
such a list in a video thumbnail was read as nothing to solve by the 26b and the e4b alike, in the first pass and the
thinking pass, with a weaker added line and with the halves, while the picture cropped alone was read (type other). With
the line, on 37 screens read twice each, that screen was answered both times, the 8 screens with nothing technical to
answer (food, games, a travel FAQ, an FAQ about oneself, a course ad, a bare desktop, a blog, a chat) stayed none, and
no other screen lost.

### <a id="note-66"></a>66. The idle release gives the GPU back once per idle stretch

The release comes once, and again only after this server uses the model. Looking only at this server's own last use,
while another client of the same runtime kept the model loaded (a benchmark container, for 19 minutes), every status
check saw it listed and released it again: 40 releases in 14 minutes and 15 reloads of that client's model.

### <a id="note-76"></a>76. Where the local model's GPU memory goes, and why it stays as it is

Measured with the 26b loaded on the 24 GB card with the desktop's 1.1 GB: 21.6 GB in use, 1.5 GB free. The weights 16.3
GB; the KV cache 1.5 GB in f16 (5 full-attention layers over 16384 cells and 25 sliding-window layers over 2304, for 2
slots; the other layers share theirs); the vision encoder 1.3 GB at most; a second small model with its own cache and
buffers 0.8 GB; compute 0.4 GB. Flash attention is on already (auto). A q8_0 KV cache would free about 0.9 GB, where a
video call that takes 5.8 GB needs over 4 GB: the rest would have to come from a smaller quant of the weights, one slot
instead of two (the fast pass's prompt then goes with each thinking pass, 0.7 s becoming 1.0 to 1.7 s, see the compose
file), or fewer image tokens (small code text blurs), each a loss of quality or speed. So the memory is left as it is,
and a busy GPU is met by the smaller model and the doubling hold (GpuPace).

Measured again with the desktop holding 1.8 to 2.1 GB of the card, the 26b loaded afresh in a new container for each
of three rounds in turn: its highest use was 22.2 to 22.4 GB of the 23.0 the card shows with the f16 cache, 21.7 to
21.8 GB with q8_0. Generating 800 tokens after a prompt of 5,600, f16 gave 49 to 92 tokens a second (median 66) and q8_0
66 to 81 (median 76), f16 the faster of the two in the last round; the first request of each container read its
prompt at 164 to 180 tokens a second with f16 and at 90 to 119 with q8_0. The cache stays f16.

### <a id="note-80"></a>80. A model server that answers nothing is started again

A request that has brought no token for `local_stuck_sec` (60 s), while the server streamed nothing to any other request
of this one either, is checked with a one-token request (`local_probe_sec`, 20 s). One that comes back means a slow or
busy runtime, and the request waits on; silence means stuck, and the model is taken off (keep_alive 0, `local_stuck` in
the event log, counted by `./sidenote report`). The case behind it: a thinking pass with two images stopped inside the
second image's encoding, and the runtime answered nothing more, not even a one-line request, for 8 minutes, until the
model was taken off the GPU; each request waited out `local_timeout` (180 s) and ended in an error (eight analyses had
ended so on two earlier days, with nothing on record to say why). Measured on a test instance of the same Ollama with
its runner frozen: the one-token request gets nothing, keep_alive 0 is taken at once with the stuck request still open,
Ollama ends that runner (in 10 s: a stopped process takes no SIGTERM) and starts another, and hands it the request that
waited, which the server's own thinking pass then answered (67.6 s from the request, with its thinking). A request that
fails instead, with nothing streamed, is sent once more. Ollama restarts a runner whose process answers nothing at all
by itself, after about 22 s; what this catches is the runner whose own server still answers while its work stands still,
as in that case. The limits keep clear of a runtime that is only slow: the longest first token seen from one that was
not stuck is 45 s, the first request a newly created container serves (its kernels built on first use); a runner started
again in a warm container gave its first image pass's first token in 1.9 to 4.7 s, and the one-token request beside it
came back in 1.5 to 4.2 s. With the limits cut to 5 s the check took that first slow image for a stuck runtime, which is
why they are not shorter. The first pass has its own deadlines, which end it first. The check's own rules, each a check
in `tests/integ.py` (stuck runtime): when the one-token request gets no slot, the request it watches is looked at again
first, since it may have begun to stream meanwhile; a model not on the GPU, being loaded, is not checked at all; the
mark that the check took the model off goes before the unload, which runs to its end and is recorded even when the
request ends meanwhile; a request that fails after the user gave the GPU back or switched models is not sent again (it
would load the model back); and the request is watched on, on the runner that takes it over, so one stuck again is taken
off again, twice at most (with 5 s limits a runtime only slow to start was taken off four times running).

### <a id="note-94"></a>94. A cold model is not a busy GPU

Until a model has answered once since it was loaded, the first pass's limit is SIDENOTE_LOCAL_COLD_FIRST_TOKEN_SEC (45
s), not the six seconds of [note 54](#note-54), and the wording says the GPU was slow to answer, which is what is known.
The six seconds were measured on a model with the prompt in its cache (0.7 s in use). A model just loaded reads the
whole prompt, about 8 s at 520 tokens a second on an idle GPU, so under the six-second limit each first pass after a
load was stopped and called "another program on the GPU", the smaller model swapped in and met the same, and nothing
ever warmed up. 16 of the 44 first-token "busy" events on record fall within ten minutes of a server start.

### <a id="note-100"></a>100. The prompt asks for the panel's shapes; programs print answers only

The body is asked in the shapes the panel draws (a table for two or more compared, numbered steps, `- **name**: words`
for terms, `A → B → C` for a flow), and a program that reads standard input prints its answer only: without that line it
ran the examples itself and printed their expected values into its output (2 of 4 made-up inputs). On the 56-screen
bench with the local model: answers 51/56 as before (the infographic line alone gave 50/56, and 9/10 against 10/10 on
five corner screens run twice, within the runs' spread), answers with a picture 38 → 43, term cards 18 → 33, the median
time 30.9 → 30.8 s; the made-up inputs ran 4/4 with only the answers printed. Both lines are in SYSTEM_PROMPT, so the
agent's and the local model's prompts carry them (tests/integ.py).

### <a id="note-107"></a>107. A box standing on end is read the other way round

The first pass is asked for `REGION: x0 y0 x1 y1`, and now and then Gemma writes y first, its own order. The crop then lands
somewhere else on the screen, the thinking pass reads the wrong part of it, and the agent is given that part. What each box
would do was worked out as the pipeline decides it (`located`, then the margin and the window), on five rounds of the
known-answer screens with the 26b in each language, about 390 boxes a run:

| | Asked x first, three runs | Asked y first | Asked x first, a box on end turned |
|:---|---:|---:|---:|
| The crop holds the problem | 203 to 225 | 228 | 218 to 233 |
| The crop holds the wrong part | 28 to 33 | 11 | 15 to 24 |
| No crop: the box places nothing | 115 to 120 | 112 | 115 to 120 |

Asking for y first and reading it so took the most wrong crops away, and was not kept, for three reasons. On a screen with a
private chat beside the problem, the crop landed in the chat in 3 of 9 first passes and in both runs of the known-answer set;
asked x first, in none, as the model's box there is a wide one that spans both windows, which places nothing, and read y
first the same numbers stand inside the chat. A smaller model went the other way: the `e2b` wrote its boxes in the order it
was not asked for 0 times of 88 asked x first and 8 of 91 asked y first, and the `e4b` went from no wrong crop of 81 to 4 of
83. And it is a change to the prompt, with what that costs elsewhere: on the known-answer set 51 of 56 stayed 51 in Korean and
50 went to 51 in English, but one coding answer of 7 went wrong, and each screen's reading moved.

The other order has a shape. A problem is lines of writing, so its box is wide or not much taller than wide: the tallest
whole problem of the set stands 1.07 times its width, and in one run all 16 boxes over 1.2 times their width were the wrong
part. So a box more than `TALL_BOX` times as tall as wide, in the pixels of the picture it was written on, is read the other
way round. The prompts stay as they were measured, and every model gets the same rule. At 2 no box that held its problem was
turned in five runs; at 1.5 and below, a box down the left of a coding site was (`code_lc_jobs`). The smaller models write
no box that tall, so nothing moves for them.

What it cannot tell is a box written y first that is still wide enough, as on the 2160p screen of note 106: 0.77 times as
tall as wide, a shape a long problem in a pane can have too.

Between once and twice as tall as wide, the picture tells it instead (`upright` in `server/pipeline.py`). Read as written, a
strip of a wide problem stands on end and its left and right edges run down through the lines of text; turned, they lie
in the margins. So such a box is turned when the edges of the turned one cross less than `UPRIGHT_CUT` (0.6) as much
writing as its own, each counted against the writing inside it. A box with a side on the screen's own edge is left as
written: nothing can be crossed there, and a pane down the left of the screen, turned, runs from edge to edge and looked
as if it cut through nothing. Measured through the server's own path (the fast pass's REGION line, the screen as the
server holds it, `Pipeline._seen_upright`) over the 559 first-pass boxes kept from earlier runs of the known-answer set,
it turned 6, each from 3 to 24 per cent of its problem to 35 to 100, and no box that held its problem; the panes of the
coding sites stayed as they were. The first version of it, in 0.1.7, was measured on the screens as pictures, and in the
server, which holds a screen as the PNG that arrived, it turned nothing.

### <a id="note-115"></a>115. The one-line answer of an explanation is its answer

The prompt said what the ANSWER line holds for every type but other, and for a question of that kind the local model
filled it with the question's topic. A spoken question asking which of two tools had been used came back as the two
tools' difference and use, and run again as a question about which one was used; a folded answer showed that line alone,
as if the answer had been cut off. The line now asks essay, work and other for the point of the answer in one sentence,
and not the question restated as a title, with an example on a subject none of the measured questions is about. Measured
on the local model with the panel in Korean, on 21 spoken questions twice each (the 13 of the known-answer set, and 8
that ask for a difference or about the speaker's own setup): the same answers are right, 40 of 42, the two left being a
question about the speaker's own setup, which both prompts leave as `TYPE: none`; the lines that name a topic go from 2
to none; the median case goes from 10.4 s to 10.1. The question about two tools now goes through the thinking pass, 61 s
where its title took 3. The language of the answer is the server's (`in_answer_language`): run with none set, the same
bench answered in English, and a Korean question about processes and threads came back as `Explain the differences
between processes and threads`.

With the panel in English the same 21 questions twice each give the same: the old line and the new one are right on the
same 38 of 42, the four left being the two questions about the speaker's own setup, which both leave as `TYPE: none`;
the lines that name a topic go from 3 (`Comparison of Kubernetes Deployment and StatefulSet regarding characteristics
and use cases.`) to none; the median case stays at 7.9 s. There the line's example is turned to English with the
prompt's other rules on the answer's language (`ENGLISH_RULES`), as the example of an approach is. Run beside the Korean
example on the same questions, the English one changed no answer's rightness and no topic line, and neither brought a
word of Korean into any of the 42 answers, so what it holds off was not seen here: it is turned so that no English
answer is shown a Korean line to follow.

On screens the line holds as well: the ten screens of the known-answer set that are answered as an essay or a work
problem, run twice each with the old line and with the new in each language, came out right on the same 18 of 20 in
Korean, case by case, and 17 of 20 in English, where two cases traded places once each; the one line that named its
topic was the old line's, in Korean; the English answers held no Korean and every answer its ASKED line; the median
screen took 38.0 s and 38.6 s in Korean, 39.7 s and 36.7 s in English. Two of those wrong for each line, in each
language, are a question about a current release, which wants the web search the bench runs without; the third in
English is one of the two cases that traded places.

## The agents

Also on this topic:

- [71. A typed line holds the settle, and other server rules](#note-71)
- [89. The local model stands in at the agent's limit, and the record says why](#note-89)

### <a id="note-108"></a>108. Another model server is told when to think, and goes on without tools it will not take

`SIDENOTE_LOCAL_URL` can name any OpenAI-compatible server. Two things kept one other than Ollama from working as Ollama
does. Ollama is sent the model's own field for turning thinking off; another server was sent nothing, so each did what its
chat template does by default. Gemma 4's template reads `enable_thinking`, which llama.cpp's server turns on by default and
vLLM leaves off. On llama.cpp every pass thought, and a screen with nothing on it took 7 to 8 s instead of under one; on vLLM
a pass meant to think did not. Such a server is now sent `chat_template_kwargs` with `enable_thinking` set both ways, which
a template without the switch leaves alone. And vLLM started without `--enable-auto-tool-choice` turns down with a 400 any
request that offers tools, which the web search does on every request, so nothing was answered there. A 400 that names
tools now has the request sent again without them, and the model there answers without the web search from then on.

Measured on the known-answer set with Gemma 4 E4B, the agent off and web search on, the same code on each server (RTX 4090):

| Server | Right, of 56 | Empty screen | Median time |
|:---|---:|---:|---:|
| Ollama, `sidenote-gemma4:e4b` | 38 | 0.4 to 0.6 s | 14.8 s |
| llama.cpp's server, the Q8_0 GGUF | 35 | 0.3 to 0.4 s | 24.1 s |
| vLLM 0.33, BF16, with its reasoning parser and tool calling | 30 | 0.1 to 0.3 s | 19.7 s |
| vLLM without the reasoning parser | 8 | 0.1 s | 19.7 s |
| vLLM 0.33, as above, with Gemma 4's picture budget at 1120 tokens | 39 | 0.4 s | 22.0 s |

Before the change, llama.cpp's server, thinking on every pass, got 41 of 56 at a median of 37.4 s. Without its reasoning
parser, vLLM brought no answer back from any pass that thought, so the guide starts it with `--reasoning-parser gemma4`.

What was left between vLLM and Ollama was the picture. Gemma 4 reads an image as up to 1120 tokens; Sidenote gives Ollama
that budget (`LLAMA_ARG_IMAGE_MAX_TOKENS` in `compose.yaml`, the chart and the app), and vLLM's processor takes 280 unless
told otherwise, which blurs the small text of a screenshot. Started with `--mm-processor-kwargs '{"max_soft_tokens": 1120}'`,
the same model on vLLM got 39 of 56, against 30 at 280 and Ollama's 38. The guide starts it so, and llama.cpp's server with
`--image-max-tokens 1120`, the same budget (not measured there again).

### <a id="note-109"></a>109. Think before answering stays on Auto

**Think before answering** decides which problems the local model reasons through before it answers: Auto for the ones
that call for it (multiple choice, calculation, code), Always for every one. Measured again on the 56 screens and spoken
questions of the known-answer set with the 26b, one run each, the agent off:

| | Right | Known answers, of 40 | Current facts, of 8 | Code passing, of 7 | Thinking passes |
|:---|---:|---:|---:|---:|---:|
| Auto | 54 | 38 | 8 | 7 | 47 |
| Always | 49 | 38 | 6 | 6 | 51 |

The current facts are graded against the releases out on the day of the runs: four of the set's answers dated from ten days
before, and three of Auto's that the old answers marked wrong (Ollama 0.40.15, Docker 29.9.3, Terraform 1.17.1) were the
newest. Always, which went to the same search engines, gave two releases that had been replaced (Node.js 26.12.1, Docker
29.9.2). Auto run again on those 8 got 7. So the default stays Auto. The times are not compared: other work shared the PC's
processor during the Auto run.

### <a id="note-110"></a>110. Qwen3-VL is not suggested for a GPU

Measured against Gemma 4 on the same known-answer set, the agent off: `qwen3-vl:30b-a3b-instruct` through Ollama, in a
copy with Sidenote's context and batch, as the Gemma models are run. The instruct build, because Sidenote turns thinking on
and off per pass and Qwen3-VL has no such switch: its thinking build thinks on every pass, and a screen with nothing on it
has to be called empty in about a second.

| | Right, of 56 | Known answers, of 40 | Current facts, of 8 | Code passing, of 7 | Screens of several windows, of 12 | Median time |
|:---|---:|---:|---:|---:|---:|---:|
| `gemma4:26b` (note 109) | 50 | 38 | 4 | 7 | 10 | 49.4 s |
| `qwen3-vl:30b-a3b-instruct` | 18 | 18 | 0 | 3 | 0 | 5.1 s |

It wrote Sidenote's head lines (`TYPE`, `ANSWER`, `REGION`) as asked, and its boxes held their problems. What it got wrong
was the problems: it called a quiz screen empty, answered without working through what needed it (two dice summing to 8
or more: 1/2, where 15 of 36 is 5/12), and answered none of the screens with several windows. So it gets no profile among
the suggested models; it can still be chosen in the panel like any vision model the local server has.

### <a id="note-111"></a>111. Gemma 4's MTP head on llama.cpp's server: about a tenth faster

Gemma 4 ships a small head that guesses the next few tokens for the model to check (multi-token prediction), which
llama.cpp's server runs with `--spec-type draft-mtp -md <the mtp GGUF>`. Ollama, which Sidenote starts, has no such
switch. Measured on the test PC with the 26b (`gemma-4-26B-A4B-it-Q4_0.gguf` and its `mtp-…-Q8_0.gguf`, ggml-org's), six
questions of up to 700 tokens each, greedy:

| | Tokens a second, median | The six, in all |
|:---|---:|---:|
| Without the head | 83.3 | 49.8 s |
| With it | 91.2 | 44.0 s |

The head's guesses were taken 49 per cent of the time, and the 26b, a mixture of experts that runs about 4B of its weights
for each token, was quick to begin with. So the guide names the switch for those who run llama.cpp's server, and nothing
in Sidenote depends on it.

### <a id="note-5"></a>5. Streaming

Every engine's text is relayed to `/panel` as it comes: the local model's stream, Claude Code's `text_delta`, Codex's
agent messages (passed on as they grow, or whole at their end) and the Anthropic API's `text_stream`. Tokens, cost and
elapsed time are sent with the completion.

### <a id="note-7"></a>7. The agent's CLI in a container, this PC's login

Claude Code and Codex run as subprocesses with no separate API key or token, signed in with this PC's own login
([note 23](#note-23)). Claude Code takes the images inline as base64 in the stream-json input, which avoids file paths
and tool permissions and finishes in one turn; Codex takes them as PNG files in a temporary folder of the run's own
([note 86](#note-86)). Canceling kills the subprocess, and `SIDENOTE_CLI_TIMEOUT` bounds it.

### <a id="note-8"></a>8. A persistent session, for speed

Keeping a `claude` process up and reusing it every turn makes Claude Code's first token fast (measured with the default
model: warm first token about 1.4 s, cold about 2.7 s). `--tools ""` drops the tool schemas. To keep history from piling
up it restarts every 8 turns, and each turn is told to analyze independently. Codex has no such session: `codex exec`
answers one request and ends, so each answer starts a process of its own.

### <a id="note-9"></a>9. The speed levers are the model and the effort

By measurement (with Claude Code) the model and the effort are the only two that move latency. `SIDENOTE_FAST=1`
(measured on Sonnet 5.5 at low effort; it takes the newest Sonnet, and Codex at low effort) gave a warm first token of
about 0.6 s and about 3.0 s in total on a standard coding problem, with no loss of quality (about 46% less than the
default). Shrinking the image only cut tokens, not latency.

### <a id="note-19"></a>19. CLI session cost as the difference per turn

Claude Code's warm session reports `total_cost_usd` as a running total for the process (measured: 0.039, 0.061, 0.083
for the same question three times). The session remembers the previous total and reports the difference as that turn's
cost. Tokens are shown with cache reads and writes added.

### <a id="note-23"></a>23. The server in a container, signed in with this PC's own agent login

The server and test servers both run as containers to keep the host clean. The tool works together with the agent that
is already signed in on this PC, so this PC's `~/.claude` is bound to `/root/.claude` (and `~/.codex` to `/root/.codex`,
for Codex) and the CLI in the container signs in as one more session of this PC. Claude Code itself handles several
processes on one login: token refresh takes `~/.claude/.oauth_refresh.lock`, the holder updates the lock's modification
time every 5 seconds, and another process takes over only after 60 seconds without an update (the modification time, not
a PID, so containers in another PID namespace interlock too). If another process refreshed first, its token is picked
up. That is why the whole folder is bound, not one file (Claude Code replaces the file by writing a new one, so a file
bind keeps seeing the old content). `./sidenote up` builds both CLIs at this PC's versions when it has them
(`SIDENOTE_CLAUDE_VERSION`, `SIDENOTE_CODEX_VERSION`). Claude Code reads none of this PC's settings, hooks, plugins, MCP
servers or skills, and keeps no sessions (`--setting-sources ""`, `--strict-mcp-config`, `--disable-slash-commands`,
`--no-session-persistence`, `--tools ""`); Codex reads none of its config or rules and keeps no session
(`--ignore-user-config`, `--ignore-rules`, `--ephemeral`, with a read-only sandbox and no approval asked). Measured, the
container writes the login file and two other things in `~/.claude`: config backups and the process registry. Only the
latest 5 config backups are kept, so every container start would push one of the PC's real backups out. So `backups` and
`sessions` are covered with container scratch space (with that, three analyses and a restart left the test PC's backups
as they were). The login file is mode 600 and the PC user's, so `./sidenote` runs the container as that user, and
drops privileges as well ([note 39](#note-39)). A root that could read the file would turn a refreshed token into root's
file, out of reach of the PC's own CLI. A long-lived token from `claude setup-token`, passed as a secret, would add a separate sign-in
step, so the login folder is shared instead. The port is opened on `127.0.0.1` only (the panel has no login and shows
screen thumbnails). The port and address inside the container are fixed in compose, so `.env` cannot change them.

On a Mac the folder holds no login: Claude Code keeps it in the Keychain, which a container cannot read. A copy taken
out of the Keychain would be the Mac's own refresh token with no lock shared between the two, so a refresh on one side
could end the session on the other (the chart's README weighs the same for a copied login). There the token is the
way in, so `./sidenote login` makes one with `claude setup-token` and keeps it in `.env` as `CLAUDE_CODE_OAUTH_TOKEN`,
which compose hands to the server. With it `claude auth status --json` in the container says
`"authMethod": "oauth_token"`, and without it `"none"`.

### <a id="note-29"></a>29. Sign-in state and error classification

`loggedIn` from `claude auth status --json` does not know whether the token is valid, and neither does
`codex login status`. So a CLI result with `is_error` is raised as an error, not shown as an answer, and its message is
sorted into auth, limit or timeout so the panel can say how to fix it. An auth error stops automatic analysis and shows
an alert, and a success brings it back. The sorting is by phrase ("not logged in", "/login", "oauth", "401" and so on).
Sorting by the bare words "token" or "auth" turned output limits such as "output token maximum" into a rejected login
and stopped automatic analysis. A CLI that ends without a result line (a crash, a kill) is not a sign-in problem but
"ended without an answer (exit code N)", and a timeout is classified as timeout instead of an empty message.

### <a id="note-67"></a>67. A question about the present: the search results and web search

When the first pass searched (the local model calls the web search for a current version, a release, a price), its
results (up to 8, `searched_facts`) go to the agent after the problem with today's date, and Claude Code gets the web
search alone (`--tools WebSearch --allowedTools WebSearch`, at `--effort low`) in a process of its own: it answers from
the results when they hold the fact and searches when they are missing, old or at odds. Codex and the Anthropic API
agent get the results and no search of their own (`codex exec` takes no search switch), so they answer from them and
from what they know. The agent otherwise runs with no tools: given the question as its words alone, Claude Code got none
of three spoken questions right (the latest Kubernetes, Python and Docker Engine), and declined, wrote Bash `curl` calls
out as text with "cannot confirm" (in Korean) under them (on the card as they were), or ran past the scene. The local
results alone gave 4 right answers of 5 over two runs (one run of SearXNG returned only 3.14.8 for Python); with the
search allowed the three were right in both runs, the first words 17 to 35 s from the question. At the CLI's own effort
the searched ones took 31 to 35 s to their first word. Tool calls written out as text are dropped from an answer
(outside code blocks), and a note run into the head on its line is cut off at `TYPE:`; a reply with nothing left counts
as declined, so the local model answers. Asking how many ("how many is it", in Korean) or asking to be told ("please
tell me") counts as a question word, so such a question does not wait out the 6 s gap.

### <a id="note-68"></a>68. A retry only on the problem's own examples; a tool call stops the turn

An example counts only when its inputs are written after an example heading in the problem's own text (the same images
written out: the Korean headings for input/output examples, example input and input example, Example, For example, and a
bare Korean "e.g.:"), as whole words; with no such heading nothing is checked. An expected number in quotes is that
number. The agent's stream goes through `guarded`: a written-out call never reaches the card, and a complete one stops
the turn, which kills the CLI's process (the first answer then goes to the local model, a retry ends with the reason).
The retry says that code cannot be run here. Code answers come runnable: the function as it is submitted, and under it
the problem's examples run and printed beside what they should give (`if __name__ == "__main__":`, a main, or the calls
at the end in JavaScript), which the check's harnesses step over. The case behind these rules: in live use a picture of
the KAKAO "String Compression" problem (a blog image: its example table nowhere on screen) went wrong four ways in a
row. The examples came back as the model's own ("aabbbcccc" -> 4) or as the statement's illustration ("aabbaccc" ->
"2a2ba3c", the compressed string, where the function returns its length 7), and an expected "5" in quotes did not equal
a returned 5; the right answer failed all of them, the retry they asked for went to Claude Code with no tools, and it
wrote the same Bash `echo test` call out as text for 108 s, to the card, until the user paused (in another run the retry
rewrote the right answer to fit them and "passed"). With the rules, the same screen gets one answer, right on all five
of the problem's examples, its code printing `7 7`, `9 9`, ..., and no retry.

### <a id="note-86"></a>86. The cloud agent is a choice: Claude Code, Codex or the Anthropic API

The tool should work with the coding agents people already pay for, Codex among them, and describe itself without naming
one vendor. The agents live in server/agents.py behind one shape: `run(images, text, on_delta, web)` returns an
AnalysisResult, `auth_status()` says whether it can answer, and each has a `label` for the panel and a sign-in command
(LOGIN_HINTS). SIDENOTE_AGENT picks one: `claude-code` (the Claude Code CLI on this PC's login, the default, and the
agent of every measurement in the notes before this one), `codex` (the Codex CLI on this PC's login), `anthropic-api`,
or `off`. The rest of the server speaks of "the agent": the engine slot, the settings (agent_mode, agent_payload,
agent_hard_types, agent_model_name, agent_effort, agent_hourly_usd, agent_confirm), the protocol (`engine: "agent"`,
`to: "agent"`, the stage, `agent_confirm`), the status the panel draws (with the agent's `label` and `login`), and the
log. What was written under the old names still reads: SIDENOTE_CLAUDE and SIDENOTE_CLAUDE_BIN, _MODEL, _EFFORT and the
brake's settings are read when the new ones are not set, a settings file's `claude_*` keys move to `agent_*`, the
first-word times kept as `claude` in .speed.json become the agent's, and the report counts old `engine: "claude"` events
with the new ones. Codex runs as
`codex exec --json --ephemeral --skip-git-repo-check --ignore-user-config --ignore-rules --sandbox read-only` with
approvals never asked, the request on stdin and the pictures as PNG files in a temporary folder of the run's own; its
JSON events are read as they come (an agent message passed on as it grows or whole at its end), and turn.completed's
usage is mapped onto the same fields (the cached input counted apart). A ChatGPT login reports no price, so a Codex
answer's cost stays unknown and the hourly ceiling counts only the agents that report one; the brake on empty answers in
a row applies to all. Models follow new releases: the panel offers Claude's families (`opus`, `sonnet`, `haiku`, which
the CLI takes as the newest of each) instead of versions, a version chosen before moves to its family, the Anthropic API
agent looks the family's newest model up in the API's model list when it starts, and a release newer than the price
table is priced as its family's newest. Codex's own default is used unless SIDENOTE_AGENT_MODEL names one. Checks:
`tests/codex_agent.py` (against a fake CLI, `tests/fake_codex.py`, that streams, sends whole, fails, dies and signs
out), `tests/integ.py` and the panel suites under the new names.

### <a id="note-87"></a>87. One rule for every agent's model and effort; Kubernetes guards

- `agents.chosen()` is the one rule for every agent's model and effort: the panel's choice, which the environment
  starts; empty, a CLI's own default or, for the API, SIDENOTE_MODEL and SIDENOTE_EFFORT. The Anthropic API agent takes
  the panel's choice like the others. The agent's card shows what `chosen()` returns, not the environment's effort after
  the panel changed it, and a family name is resolved by release date, once per family, not by the model list's first
  entry.
- `./sidenote events --errors` shows the spend brake and a stuck model server besides the `*_error` events, since that
  is where to look for why nothing was solved.
- On Kubernetes, where the runner listens on TCP, a run must carry RUNNER_TOKEN (the server sends SIDENOTE_RUNNER_TOKEN;
  the chart keeps one in a Secret across upgrades), which the runner takes out of its environment before any run starts,
  so neither a run in its own pod nor the node can queue code. The server can be told to trust loopback alone
  (SIDENOTE_TRUST_GATEWAY=0, which the chart sets, as the pod's gateway is the node's bridge). The runner cleans up at
  start as after a run, since an emptyDir outlives a restarted container; the server sets its own core-dump limit to 1
  (compose's `ulimits: core: 1`, which a pod cannot set); and Codex's login is copied into the pod's writable home
  rather than mounted read-only, as Codex writes there.
- The runner refuses to start where its root filesystem is writable: its cleanup empties /tmp, /work and /dev/shm, which
  on a host are other programs' files.
- `tests/run.sh` passes a suite only on a zero exit status and a tally that says nothing failed: going by the exit
  status alone, `report_period`, still expecting the engine name of before [note 86](#note-86), failed unseen.
- Checks: integ (the peer guard with the gateway not trusted, the runner's token over a real HTTP server, the container
  guard), codex_agent (chosen(), release dates, the panel's family and effort), report_period (`events --errors`), and
  the chart rendered 20 ways and validated with kubeconform.

### <a id="note-90"></a>90. Small rules across the server, the launcher and the panel

The panel's were checked with the panel rendered in 45 states at six widths in both themes:

- An answer's picture is kept by a task of its own, not with an await after the answer is done, where a cancel would
  leave its card running for ever.
- `gpu off` switches `local_fallback` off too, and `gpu on` back on, so the stand-in of [note 89](#note-89) does not
  take the GPU back.
- A problem seen again sends questions to the answer it points to, read from the screen it stands on now, not to the
  newest answer.
- A local server's 500 hands the problem on (`LocalServerError`) rather than ending in an error card, and head lines
  written before a search are kept in the result.
- `./sidenote up` looks for a quiet server after a build of minutes too, not only before it ([note 73](#note-73)), and a
  capture program that restarts itself is not a new sitting, so the drawn region stays.
- In the panel, a toast is not held to half the window at 360 px or hidden under the settings sheet, and a search left
  in the field does not hide later answers.
- Korean particles after a Latin word or a number are attached to it in everything the user sees; they are left in the
  model's prompts, which were tuned by measurement, and after a command that has to stay copyable.
- Codex signed in with an API key is priced from its tokens for the hourly ceiling (a figure, not a bill); a JavaScript
  answer that is an async function is judged by what it resolves to; a model slow at eight tries in a row has that rate
  taken as its usual one.

## Code checks

Also on this topic:

- [68. A retry only on the problem's own examples; a tool call stops the turn](#note-68)
- [69. A scrolled problem joined under a fixed bar, its continuation checked](#note-69)
- [71. A typed line holds the settle, and other server rules](#note-71)

### <a id="note-42"></a>42. Code solutions are checked by actually running them

Superseded by [note 47](#note-47).

Code boxes in coding and algorithm solutions get a **Run** button that shows, in place, the real output of running that
code (Python, C, C++, JavaScript, TypeScript, Java, Kotlin, Go, Bash, optional standard input). The panel takes the code
out of the box and sends it to the server (`run`), and the server passes it to the isolated `runner` container
(`run_started`, `run_result`) and returns the result to the panel. The runner has no network at all and is reached
through a Unix socket in a volume the two containers share ([note 43](#note-43)); every run gets CPU, memory and file
size rlimits and a time limit (going over ends the whole process group), and what it leaves is removed afterwards. Test:
4 languages, standard input, exit code, runtime error, compile error, time limit, memory cap, output truncation and no
network (11 items), plus 6 panel round trips.

### <a id="note-43"></a>43. The runner is a separate container with no network

Superseded by [note 47](#note-47).

The `runner` service has no network at all (`network_mode: none`): the server reaches it through `/sock/runner.sock`, a
socket only the runner and the server's group may open, in the `runner-sock` volume the two share. It is root of its container with four
capabilities, for itself alone (SETUID, SETGID, CHOWN, KILL), and starts every compile and every run as a user of its
own. A read-only root, `no-new-privileges`, caps of 128 processes, 1 GB of memory and 2 CPUs. The only writable places
are the tmpfs `/work` (`exec`, mode 1777, because compiled programs run from there), `/tmp`, and `/out` (mode 0700: the
runs' output files, which only the runner may open). Code run in the server container could go out over its network to
claude.ai, so it runs here instead. An empty `SIDENOTE_RUNNER_URL` turns the feature off and the button disappears from
the panel.

### <a id="note-47"></a>47. The runner is isolated and does not break

The runner has no network at all (`network_mode: none`); the server reaches it through `/sock/runner.sock`, a socket
only the runner and the server's group may open, in the `runner-sock` volume the two share (on Kubernetes it listens on TCP and a run must carry its
token, [note 87](#note-87)). It is root of its container with four capabilities, for itself alone (SETUID, SETGID,
CHOWN, KILL), and takes one request at a time: it starts every compile and every run as a user of its own, one of
`RUN_UIDS` in turn, which can neither signal nor read it (`runner/runner.py`). Output goes to files in `/out`, a tmpfs
only the runner may open, instead of the runner's memory, and a run stops on the spot after writing more than 8 MB, so
that one endless output cannot kill the runner by running out of memory (with `restart: "no"` it would stay dead); one
that catches the write error and carries on is reported as stopped there too. After each run every process of those
users is killed, by user rather than by a marker in the environment, which `setsid env -i sleep` outlives; `/work`,
`/tmp`, `/dev/shm` and `/dev/mqueue` are emptied, walked by file descriptor, and System V IPC objects removed. Each of
these is there for a case met in a run: a background process left behind changes the next run's output, a file left in
`/dev/shm` and a shared memory segment stay for the next run, and a folder 1,500 deep makes a recursive removal fail in
every run after it. An init in the container reaps orphan processes (twenty runs of a test problem that forks piled up
zombies until C/C++ could no longer compile, since the process cap is shared by the host's processes with the same uid).
node gets a heap cap instead of an address space limit (sorting an array of 500,000 elements died under a 512 MB address
space). Core dumps are off in the server, the runner, the local model and the search engine (`ulimits: core: 1`): WSL
writes dumps into the Windows temp folder (240 MB for one node), and they are skipped only when the limit is exactly 1
(0 does not work). A run killed by the CPU time limit is reported as a timeout too, JavaScript with `import` syntax runs
as a module, and C links the math library. The server returns a run's result only to the panel that sent it, so another
panel never receives someone else's result under the same number, checks the runner's health every 3 to 15 seconds and
hides the panel's run button when it is down, lets at most two runs wait on the runner at once (`MAX_RUNS`; the runner
itself does one at a time), and rejects code that is too long instead of cutting it.

### <a id="note-75"></a>75. Tables, charts and the answer's foot; the runner reads the input box

A table stands in a rounded hairline frame as wide as it is, its head on the code bar's gray, air in every cell, every
other row a shade apart and the first column a little stronger; a chart sits on a plate of its own with bars up to 40
px. The foot is 13 px in the second ink with the engine lit as the header's signals are; the tokens, the cost and the
search words and pages sent out open from a worded button (**Details**) and stay open through a redraw, and the asks are
raised buttons. The right column's values are in the first ink, the GPU's state lit, the agent's effort on a line of its
own. **Run** and **Input** sit in a bar of their own at the foot of the code ([note 83](#note-83)). The agent's runner
reads the input box (a value a line, as the examples write it) and runs the examples when it is empty, under a comment
that names the problem's input/output examples, by which the panel lets an empty box run (runsExamples), so that a
runner with its examples written in does not print nothing when run on values typed into its input. The local model
keeps the runner that prints the examples, its answers kept short of max_tokens. Each rule is a check in
`tests/panel_run.py` or of the panel's measurement runs.

### <a id="note-79"></a>79. The example check gives way to the next analysis

An answer's example check goes on into the next analysis, since most of them find nothing, but it reads with the same
model, one request at a time. So each of its reads with the model runs only while no analysis runs
(`app.between_analyses`, passed to `check_code` as `gap`): an analysis that begins stops that request, and that read
alone starts over when none runs. Without the gap, a check once read its examples for 84 s on a busy GPU (and found none
written after a heading, so it checked nothing), and the first passes of the two screens that came meanwhile waited
behind it, gave up at 6 s, and were taken up again 15 and 30 s later. The runs on the code runner are left alone: they
use no model, and a run cut there goes on in the runner's thread while the check sends it again, as it did with the
whole check put through the wrapper. A class problem's examples are two requests (`local.cases`), so one cut in the
second reads the first again too, which costs only time. A newer answer stops the check for good, and screen-off stops
the continuation's check too, which reads that screen as the first check does. `tests/server_review.py gap`: with the
model serving one request at a time, the next screen's first pass waited 8 s behind the check without the gap and starts
at once with it, and the check finishes after that analysis without reading again what it had, nor cutting or resending
a run.

### <a id="note-82"></a>82. The example check's reading is on record, and a short text is read again

A check records how many examples were read off the screen, how many the problem's text shows, the text's length and
whether it has an example heading, and `./sidenote report` counts the ones left out apart from those where none were
read. Of nine checks in real use six ended with no examples, and the record could not tell a screen without examples
from examples read and then left out by the cross-check (`seen_cases`): in one of them three were left out, all of them
what the statement illustrates on a picture of the problem with no example table, which is the cross-check doing its
job. A text with no example heading and nothing of the examples read written anywhere in it is read once more and judged
by that reading: on the bench's 17 coding screens (183 readings in all) the cross-check left out real examples once,
where the text, read with sampling, ended at 305 characters with the example table left out, while the next reading of
the same crop gave 418 with it. A picture whose statement illustrates them is not read again, since what it illustrates
is in its text. What counts as written is a string of two characters or more, a line of standard input, or the numbers
of a list, three or more found in a row (`missed_examples`): seen_cases' own rule keeps an example made only of numbers
in lists once any heading is there, so over a text cut short such examples look written and it would never be read
again. A class problem's statement names its calls, so it is never read again for them. The Korean headings for example
input and example output with no number after them are example headings too.

### <a id="note-83"></a>83. Runner input one argument a line, Run at the code's foot, tables copy

The runner an answer carries for a function problem reads one argument a line and runs the examples when it reads
nothing ([note 75](#note-75)), and typed any other way it goes wrong without a word: run again through the runner, the
Java runner of a Programmers problem from real use printed AA where FBABD was right for the matrix pasted over five
lines (it read the first row alone), and ran the examples instead of the value typed under a blank line. So the server
lays the input of such a runner (known by the comment its first line carries, RUNNER_MARK) out as it reads it
(codecheck.args_lines): a value ends at a line end, a tab or a comma outside brackets and quotes (no value of an example
has a bare comma of its own), a line end inside brackets is a space, labels and names (`Input:`, `nums =`) come off,
blank lines go, and a pasted example stops at its Output. A program that reads the problem's own input gets what was
typed as it is. The record of a run carries how much went in (stdin_chars, stdin_lines) and whether it was laid out,
since a record of only the language and the code's size cannot tell which of these was met in use. **Run** and **Input**
sit in a bar of their own at the foot of the code, over the input and the output they open, not in the head bar beside
**Copy**: the reason for the head bar, a one-line shell command made three times its height, is gone since such a block
outside a coding answer gets no run box. A table has the code block's bar: **Table**, and once the answer is done a copy
button that puts the table on the clipboard twice, as a bare HTML table that a spreadsheet or a document keeps as rows
and columns and as tab-separated lines for a plain paste (a formula as its TeX, inline code bare). The table scrolls
sideways in a scroller of its own under the bar, so the button stays in view. Checks: `tests/integ.py`
(`test_run_args`), `tests/panel_run.py`, and the panel's measurement runs.

### <a id="note-84"></a>84. The example check's crop reaches down to the last example

A crop that is read on this PC and never sent may go on down past blank runs shorter than READ_REACH (0.04), over the
columns the crop is cut across, as far as its letters stay as large as they were; the guard's area cap is not asked of
it, since it is about what leaves the PC. The model's box sometimes ends above the last example: of 170 code-check
readings of the bench's coding screens, 2 lost one (Baekjoon's second sample, LeetCode's Example 2), because the ink
walk that grows a crop ([note 10b](#note-10b)) stops at the first blank band deeper than 0.008 of the screen, and the
blank between two examples is 0.02 to 0.03. The code check asks for the reach; the panel's problem text does not, since
a crop carried past the problem picks up the panes under it (a run's output, a test-case box) and that text would be
shown as the problem. On the 102 recorded boxes the crop holds the whole problem on 100 instead of 99, with no crop's
letters smaller and no more reaching into the editor. Read again from the very boxes the runs recorded, the 28 crops it
changes gave one example fewer 4 times in 56 readings without the reach and once with it, with none made up and none
left out.

## The panel

Also on this topic:

- [44. Pause and screen off also stop the analysis in progress](#note-44)
- [75. Tables, charts and the answer's foot; the runner reads the input box](#note-75)
- [83. Runner input one argument a line, Run at the code's foot, tables copy](#note-83)
- [90. Small rules across the server, the launcher and the panel](#note-90)
- [91. Answers are kept, and a problem seen again is also known by its words](#note-91)
- [93. A repeat matches glyph by glyph, and history writes never wait](#note-93)
- [97. Red for what is marked, every detail shown, a moved repeat found](#note-97)

### <a id="note-4"></a>4. Header line contract

The first line `TYPE:` gives the type, the second `ANSWER:` the one-line answer, and the third `REGION:` the problem's
location. The panel hides these lines from the body, even while streaming. `TYPE: none` is left as a single "nothing to
solve" line.

### <a id="note-18"></a>18. The panel does not trust model output

The model can repeat strings from the screen. Markdown HTML goes in only after DOMPurify. Math is taken out before the
markdown conversion and, after sanitizing, put back into text nodes only, as `<span class="math">`, and only those spots
are drawn with KaTeX. Put back into the sanitized HTML string instead, a placeholder that lands inside an attribute
value lets the quotes in the math break the attribute and run a script. KaTeX auto-render is not used either: it pairs
the two `$` of prices such as "$20 ... $240" as math. Inline math has to touch its `$`, and the closing `$` must not be
followed by a digit. Loading and styling: [note 28](#note-28). Charts and diagrams: [note 52](#note-52).

### <a id="note-20"></a>20. Korean bold through a CJK-friendly extension

CommonMark does not close bold text that ends in punctuation when a Korean particle follows it directly, as with a bold
"virtualization (VM)" written in Korean with its topic particle right after it. `marked-cjk-friendly` fixes that, and
the rules it relies on required marked 18.

### <a id="note-27"></a>27. The notebook thread

Solutions pile up downward, oldest first. Only the latest 3 stay expanded and the rest fold to their answer line, but
the solution being read is never folded. A short answer, a multiple choice and a math result never fold: their answer line
is a value (`Yes.`, `③`, `9`), and folded to it they kept nothing of why; a summary or an approach reads on its own. The view follows new answers down only while the end of the notebook is on
screen (or just below it), and scrolling up by wheel, key or touch, even one step, stops following at once and only
shows the **New answer** button, so that one wheel step within the 140 px tolerance is not dragged down by the next
characters. Stopped following turns on again only when a new answer enters the notebook 8 seconds after the last manual
scroll (in either direction). It does not pull down while the same answer grows or finishes, or after a move through the
contents. Scrolling the panel does by itself does not count as the user's. A follow-up answer keeps its end in view
while it is written, rather than being pushed off screen when a new problem streams in below. Wheel events while the
right column or the transcript box scroll by themselves do not count. A finished solution is not redrawn, so a scheduled
redraw cannot overwrite the finished render, and code highlighting and math stay. The highlight is inline so that it
paints line by line (as a flex child it painted the whole box). The right column never scrolls inside itself
([note 102](#note-102)). A follow-up question attaches below the solution the server names with `about` (not below an
error card or a new problem being streamed).

### <a id="note-28"></a>28. Solution HTML can load nothing and cannot imitate the panel

DOMPurify forbids image, media, svg, iframe, form and style tags and the `style`, `srcset`, `id`, `name` and `data-*`
attributes, and `class` keeps only the `language-*` that marked puts on code blocks. An `<img>` repeated from the screen
could make external requests, style could redraw the panel, `id="ask"` or `id="thread-tail"` could take over panel
elements (new answers stopped being appended), and `class="btn" data-copy="..."` could make a real-looking copy-command
button. Links open in a new tab with `target=_blank rel=noopener`. Test: on hostile answers (`onerror`, `<script>`,
`javascript:` links, `<svg onload>`, math inside attributes, fake buttons, id takeover): 0 images, 0 on* attributes, 0
scripts, 0 fake buttons.

### <a id="note-33"></a>33. Analysis numbers start from the clock

The numbers start at the server's start time in milliseconds and go up by 1. Counting from 1 again made new answers
overwrite the oldest solutions in an open panel. When disconnected, the panel marks the solution being written as
interrupted, and on reconnecting follows the server's `can_ask`.

### <a id="note-45"></a>45. Header lines are looked for only in the first few lines

A `TYPE:` line counts only as the first line, or after at most three lines of the preamble the model now and then adds.
A `TYPE:` after a code block or further down is content (YAML `type: none` inside a Spring configuration answer was read
as "nothing to solve" and blocked follow-up questions). The server (`head_start`) and the panel (`headStart`) use the
same rule, and `REGION:` is also looked for right after the header lines.

### <a id="note-52"></a>52. The panel draws an answer's pictures from text the model writes

The answer prompt asks for a `` ```chart `` block (a JSON spec: bar, line, stack, gantt) when values of one unit are
compared or change or a schedule runs over time, and for a `` ```mermaid `` block for an exchange, a flow, a state
machine, an architecture or the relations of tables, with values only as the problem states them or the solution
computes them. The panel draws a chart itself as SVG (`panel/app.js`, drawChart), every word set as text, with the marks
of the data-viz method: bars at most 24px thick with the value end rounded, a 2px gap of the sheet between touching
marks, words in text colors, a legend from two series up, and every value in a table under it that **View as a table**
opens (three of the eight series colors sit under 3:1 on white). A diagram is drawn by mermaid 11 (loaded the first time
one is needed, 3.5 MB, `securityLevel: "strict"`, labels as SVG text) and shown as an `<img>` of its SVG, where nothing
in it can run, restyle the panel or load anything; it is drawn again when the theme changes. A spec or a diagram that
cannot be drawn stays the code block it came as, with the reason over it. Measured on twelve spoken questions, eight
that call for a picture and four that do not: Claude Code drew the right kind for all eight (a Gantt chart, three
charts, four diagrams) and none for the four, $1.18 for the twelve. The local model drew three of the four diagrams and
none of the four charts, with the cases spelled out or not: it wrote the schedule as a table or an ASCII drawing and the
numbers as tables and lists. Asking it for a picture in a pass of its own after the answer drew all five it should have,
in 1 to 2 s, but also a diagram for all four questions that needed none, and moved a p95 of 450 ms to 600, so that is
not done. All sixteen pictures the two models wrote were drawn. On the 56 known screens no answer held a picture, and
the answers stayed in the range of earlier runs (52/56 with the final wording and 50/56 with the first, against 51 to 54
in five runs before; the misses were the current-version questions that come and go, the narrow window on a 4K screen,
and one misread line of code).

### <a id="note-58"></a>58. Code is shown the way an editor shows it

After highlight.js colors a block, lineCode cuts its output into one element per line (a span open at a line break is
closed there and opened again on the next line), so each line has its number, its long rows wrap and hang from its
indentation (padding and a negative text-indent of that many columns), and its indentation is drawn as guides every step
(the smallest indentation above zero, usually 4). The block's text holds the numbers, so copying and running read the
code kept apart as written (codeText). The hover over built-in and library functions reads panel/code-docs.json, written
by runner/make_code_docs.py: the Python entries are the code runner's own Python's signatures and docstrings, the other
languages' the most used functions of a coding test. Every entry also carries what it does, what goes in and what comes
out in Korean (runner/code-docs-ko.json, merged by the script, which stops when an entry it writes has none), and the
box shows those first and the reference's English line last, smaller: the English alone was one more thing to translate
before it said anything. Python names are resolved through the block's imports (`from collections import deque` makes
`deque` collections.deque).

### <a id="note-59"></a>59. The right column follows the scroll

Superseded by [note 102](#note-102).

Sticking only while all its cards fit the window, the column would stay at the top of the page with a long index. The
index's list gives way (scrolls inside its card, four rows at the least) so the cards fit; when even that is too tall
for the window, the column moves with the scroll between the bound that shows its bottom and the one that shows its top,
so every card can be brought into view and scrolling back up brings the switches and the screen card down at once.

### <a id="note-60"></a>60. A neutral palette for the light and the dark theme

The page, the sheets, the levels of text, the borders, the accent and the signal colors form one neutral palette for
each theme; the values worked out from others say so in index.html. Nothing glows behind the page, and the kind colors
stand at the lightness of colored text rather than as pastels. Every text was measured on the rendered page in both
themes (636 per run), none under 4.5:1.

### <a id="note-61"></a>61. The frame round the sheets

The dark page is #161719, near black but not black (L* about 8, black being 0), with a faint blue cast, and every gray
above it keeps its step (sheets +3.5 L*). The page is a frame: a step lighter at the top of the window than at the
bottom, with the notebook's dot grid over it fading out toward the bottom, both on layers fixed to the window
(body::before and ::after, which the compositor moves; a background-attachment: fixed would repaint the page on every
scroll). At the top of the page the top bar has no surface or edge of its own on that frame ([note 65](#note-65)); once
the thread scrolls under it, it is glass, with a hairline and a soft shadow. The scrolled bar's blur is on its
`::before`, since a `backdrop-filter` on the bar itself leaves the menu inside it nothing to see through. The five
signals sit in one sunken well, with presence marks (a filled dot for working, a ring for off or unknown), and the brand
keeps its highlighter stroke, slanted, in the dark theme brighter, thinner and lower so it does not turn brown on the
near black.

### <a id="note-62"></a>62. The question box has two shapes

Where the question box rests at the end of the thread (nothing to scroll, or scrolled to the bottom) it is the thread's
width with the sheet's corners, so the column reads as one piece. While the thread runs on below the window it floats
over it, 16 px above the bottom edge, narrower and centered, with a shadow (a strip glued to the bottom at the thread's
width looked wrong while it moved). app.js tells the two apart from where the column ends: sticky positioning moves the
box but not the column, so the column's lower edge less the box's margin is where the box stands at rest.

### <a id="note-63"></a>63. The watching's own work stays out of the user's way

Live, while the user works, an automatic analysis starts every few seconds and most find nothing within a second or are
stopped by the next change of the screen. So an automatic look is said only once it has run 2 s (REVEAL_MS; a spoken
problem and **Reanalyze** at once), rather than each one drawing a "looking" line, moving the thread 15 px, flipping the
right column's screen card and rebuilding the index, which drops the keyboard focus. An analysis that never reached the
thread redraws nothing when it goes, and the foot of the thread is written only when it changed. Whole-entry redraws (a
check starting or ending, the next answer finishing) keep the focus and its caret on the same control and wait for a
press under way to end, and the page does not scroll under a press, so that a **Copy**, **Run** or **Send** pressed
across a redraw is not lost. The continuation and the retry are broadcast as the watching's own turns (`trigger`
"continue", "retry"): they never take the view, and one stopped before it wrote anything leaves no stub. On the server
an analysis that merely starts does not stop the last answer's example check, the agent's check or continuation; they
stop when a new answer replaces it (a retry or continuation on the local model still stops at the start, since the GPU
is what the new analysis needs).

### <a id="note-65"></a>65. States in plain words, with the controls where the state is

The **Local model** card says whether the model is on the GPU and answers at once (**On GPU**, "Solves at once") or the
GPU was given back and the model goes on again by itself with the next problem (**Idle**, "Empty · Loads by itself when
a problem comes"), where "unloaded (loads on the next problem)" did not say what it meant. It offers **Load onto the
GPU** (`gpu_load`, which loads the main model as the next problem would and counts as a use for the idle release). A
load the server refused is read back with `loaded()` and reported as failed, and a cancel unloads only when it stopped a
live load and no problem is waiting on it. The agent has its own switch on its card; off keeps the mode it had
(sidenote.agentMode in the browser), so on restores it. The signals are lit like lamps (a bright center and a halo of
their color), and a source's mark takes the color of its state. The GPU gauge goes when its readings stop
(`{"type": "gpu", "none": true}`, the socket closing, or ten quiet seconds). The dark theme's text and kind colors are
lifted (text #e3e4e5, kinds at OKLCH L .78 up to C .15), since on the near-black page they read as dim, and at the top
of the page the bar has no surface of its own (as glass it blurred the dot grid into a band).

### <a id="note-70"></a>70. An answer reads the same while it is written as at its end

While an answer streams, its code blocks are highlighted, numbered and barred as a finished block is (liveCode: finished
blocks kept by language and text, the one being written redone each frame and not kept, with the cursor at the end of
its last line and **Writing** in its bar alone), and textStyle sets the step headings, number columns, table scrollers
and short inline code every frame, as enhance does at the end; otherwise a code box being written has no line numbers or
other styles until the answer is finished. Measured on the rendered page, and each held by a check: Korean in code is
Pretendard (--mono), not the browser's own fixed-width font (GulimChe on a Korean Windows); comments are JetBrains
Mono's own italic (vendored) at .9em, as comments are meant to be italic, not the upright face slanted by the browser at
11.6 px; the dark answer band is a brighter stroke under the letters as the brand mark has (--hl-mix, --hl-top,
--hl-bot), level in both themes, since a kind color at 40% over black went brown and olive (and 178deg drifted 22 px
over a long line); prose stops at 42em (about 60 characters) on a wide window; nothing is under 12 px; line numbers are
4.5:1 in light; a failed example of standard input is shown as written; tables and diagrams fit a 420 px window; math is
at the size of the text in a table cell; the faded chart bars are at 3:1; and a shell block in an answer that is not a
coding problem gets no **Run**.

### <a id="note-72"></a>72. Code keeps its dollars and columns, and other panel rules

Rules of the panel, each a check of the panel's measurement runs:

- Dollars inside code that is not a ``` block (a ~~~ block, an indented one, ``code``) are put back as written, not set
  as math on screen, in the copy or in what **Run** runs.
- A block with no language is plain text while it is written and guessed once at the end, since highlight.js's guess,
  run over it every frame, changes its mind as lines come. A block of 150 lines or more being written is lined again at
  most every 150 ms.
- An answer stopped by the pause is not the last one answered, so the asks and **Problem text** stay under the answer
  the server holds.
- A press on a button while a follow-up streams holds the page still until it ends, as the following does.
- A line's indentation stands outside its color spans, so the next lines of a comment set a size smaller stand at their
  column.
- The Korean in code is Pretendard for Hangul only ("Pretendard Hangul"), so without JetBrains Mono code is still
  fixed-width.

### <a id="note-92"></a>92. New and Classic: a design is its parts

New (`panel/new.css`, not loaded; [note 98](#note-98)) follows the parts of three MIT-licensed Hallmark themes, credited
in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Changed tokens and a picture laid under the page, with every part
left as it was, do not make a design, so New takes the parts themselves: a floating pill bar and ringed selection,
machined pills, recessed beds, hairline lists and switch rows, lit panels, run heads, ruled lists with a dot and flagged
strips. The one sheet with its margin column becomes one panel per answer with its labels above the content. A
connection's details fold under its name, unless it is in trouble. Hangul carries the display lines, and Instrument
Sans' narrow word space closes them up, so Pretendard sets them and Instrument Sans keeps the wordmark. The panels hold
every row to one grid: one inset in every panel and the bar, a connection's state in its own column with or without a
switch, the answer as the panel's title with its kind and time under it, and code, tables and charts ending on one edge
(tests/panel_new.py, rows and columns). Classic is the tokens and rules of index.html, untouched by any New rule. The
yellow highlighter is shared: bold in prose wears it, a line that is only bold is a heading and does not, and the
welcome's headline carries it on its key phrase.

### <a id="note-95"></a>95. Classic is the notebook

Superseded by [note 97](#note-97).

Classic is the default; New (Beta) is switched off ([note 98](#note-98)). Classic keeps its grays. Its frame stays
graphite and white, with no blue or navy; what is written on the page is in the ink, with the red pen for what is marked
on it ([note 97](#note-97)); gauges take blue, green and red, and charts put red late among their series. Yellow is the
highlighter and orange means take care (a warning, giving the GPU back), and neither is used for anything else. On is
green. A screen or sound switch turned off is red, so that it is not forgotten; what is at rest (the agent switched off,
the model off the GPU, a capture program that is not running) is gray, and red otherwise marks a fault
([note 97](#note-97)). Everything is squared. Paper grain, a dot grid, holes down the margin and a stack of pages under
the thread; the right column is frosted glass, its contents a ruled index page with the red margin. A right column
taller than the window goes with the page's scroll, with no scroller, snap or fade of its own ([note 102](#note-102)).

### <a id="note-96"></a>96. What the right column gives up, one thing at a time

Superseded by [note 102](#note-102).

`fitRail` measures after every step: the contents list to four rows, small print, the sums, the list to three, the
picture to 140 px, the agent card, the picture to 120 px, the list to two, the words heard, and only then the GPU gauge;
a very short window then loses the rest of the words but keeps the search box. Whatever the last step freed goes back to
the list. Hiding a whole tier at once left up to 262 px blank with the gauge gone.

### <a id="note-98"></a>98. New (Beta) is switched off

`theme.js` sets Classic before the first paint whatever was stored, the menu has no Design choice, and `index.html` does
not load `new.css`. The file and its rules (all under `data-skin="new"`) stay in the repository for when the design is
taken up again; the checks that were written for it run on Classic (tests/panel_new.py), and one checks that a New
picked before opens Classic. The Auto theme is written out as `data-theme` (light or dark) in `theme.js`, so every rule
naming a theme holds for it. The menu's heading marks go by the buttons under each heading (`h3:has(+ #theme-seg)`), not
by place (`h3:nth-of-type`), which with Design gone would slide onto the wrong headings and leave Motion's with none (a
filled square).

### <a id="note-99"></a>99. Panel rules for states, meters, captions, bands and the question box

Each rule below is a check in tests/panel_layout.py (`group_controls`) or tests/server_scenarios.py:

- The agent switched off is gray, its card at rest; the GPU key's words are green; the highlighter is on what is meant
  to stand out.
- The plan's meters: a window past its reset reads as not started, an old reading is faint, another account empties them
  and a read begun before it is dropped, and the watcher reads in a task of its own.
- The 20 s after which a screen change no longer stops an analysis ([note 22](#note-22)) counts no wait on the user's
  **Send** (`analysis_age`).
- A backup of Claude Code's config that names no account is a sign-out.
- A program's caption does not take a step comment, an include or a shebang.
- The menu's headings stand on its items' columns, a band's mark is level with its words in the bar, and a notice stands
  in the bar, over none of the bands ([note 122](#note-122)).
- A failed answer's date stands in every date's place, and its command is a chip.
- A particle after a key's name follows its last letter, the agent's **Review** row is named on one line with no lone
  colon, and the working line is said one way.
- The panel says to start the capture program on the capture PC (replaced in [note 128](#note-128): the server's
  terminal), and a limit band does not ask to turn on a model that is on.
- With a day chosen, the kind filter offers that day's kinds, and a dropdown is placed by its laid-out size.
- The question box grows to six lines: Enter sends, Shift+Enter adds a line, and an input method's Enter stays its own.
- Left as they are, by choice: bands over the head of the thread at the top of a narrow window (toasts above the thread,
  the thread level with the right column), and Export saying when there is nothing to save.

### <a id="note-101"></a>101. The question box's off look, the empty GPU line, and what is left out

The question box is a textarea ([note 99](#note-99)), and its off look (a fainter edge, the glass blur, a gray hint)
names `#ask`, since the rules written for an input match nothing on a textarea. An empty GPU's line keeps its words,
"Loads by itself when a problem comes", which are meant to stay in view. What was sent to the agent is not written under
an answer: in the details it read "sent to the agent: problem area 1344×1600", which says nothing useful. The search
words and pages read stay in the details, and the screen card says when only the marked part went. Left as they are: on
one row, the session's and the week's meters are as long as their halves of the card's grid allow (54 and 30 px at
1920), and at 1366 a model name too long for the first half puts the effort on a row of its own rather than cut the
name. Checks: tests/panel_layout.py, `group_recheck`.

### <a id="note-102"></a>102. The right column shows everything at every size

Nothing in the right column folds, shrinks or hides to fit the window: folded step by step to fit under the bar
([note 96](#note-96)), it hid the GPU's gauges and their words on a real 1920x1040 window. `fitRail` folds nothing, and
the 151 rules and 52 selectors in `index.html` that only those steps used are gone (the computed style of every element,
in six states, is the same without them), as are the figures on the GPU's line and the cost beside the count that stood
in for what was folded. Shown whole, the column is about 1,770 px at 1920x1040, nearly twice the window, and it moves
the way the body text does: while it fits under the bar it follows the scroll, one gap under it; taller, it drifts with
the page ([note 104](#note-104)), and the page is as tall as it is, so its foot is always reached. It never scrolls
inside itself. The contents' list shows nine lines (rows and day tabs) and scrolls inside its card; a column that
follows gives the room it leaves to the list, in whole lines and then air in each, so its foot stays level with the
question box's. The pause key's mark is what pressing it does, as its tooltip says (the two bars while watching, the
triangle while paused); its color stays the state's. A column taller than the thread makes the page longer than the
thread, so the thread's column runs the page's height (`.stage` stretched, a growing `.stage-fill` above the question
box): the box stands at the column's foot and floats at the window's foot until the page's end, not in the window's
middle under a notice, or above the window once scrolled further, as it did resting at the thread's end. Short answers
show that case and long ones hide it, so CI's short fake answers are what check it. `stageEnd` leaves the fill out, so
following a new answer goes to the thread's end, not to the foot of the page.

### <a id="note-104"></a>104. A right column taller than the window follows too

Flowing with the page ([note 102](#note-102)) left the column out of sight down a long thread on every window under 2400
px wide, where its cards stand in one column of about 1,800 px. It drifts instead: going down it moves with the page
until its foot is in the window and stays there; going up it moves back until its head is one gap under the bar and
stays there. Every card is reached by scrolling toward it, nothing is folded or cut, and it still never scrolls inside
itself. `fitRail` sets the two bounds from the window and the column's height (its foot level with the question box's,
as when it fits), and a scroll listener moves it between them through the sticky `top` (`--drift-top`). Near the page's
ends the page holds it where the sticky `top` cannot, so it goes on from where it really stands. It starts from where it
is seen, or from its foot when the page is already scrolled past its own place (it grew while the page followed the
newest answer). Held up by the page's end after a move the panel made itself (following the newest answer) or a change
of its cards, its foot shows whole; a column held at its foot keeps it in view as its cards grow, except while it is in
use (typed into or pointed at), when it does not move by itself. Checks: tests/panel_new.py, tests/panel_limits.py,
tests/panel_design.py.

### <a id="note-105"></a>105. The panel's language is picked in its menu

The panel follows the browser's first language. A choice in the address (`?lang=`) is hard to find, so the settings menu
has **Language** (**Auto**, **English**, **한국어**), each language named in its own words. A pick is kept in the browser
(`sidenote-lang`), the page opens again in it, and the server's messages follow, as the panel tells the server its
language when it connects (`ui_lang`). `?lang=` still picks one for a single page, and a pick drops it from the address.
Checks: tests/panel_lang.py, `group_menu`.

### <a id="note-114"></a>114. The setup guide is drawn from the cards and the settings sheet

A new install met an empty notebook with a list of states and commands beside it, and the settings to look at first were
spread over three sections of **Solver settings**. The setup guide puts them in four steps and has nothing of its own to say
about how things stand: each step draws the states its cards draw (`localState`, `agentState`, `screenState`,
`audioState`), and its settings are the rows of **Solver settings** (`settingRow`), pressed and typed into through the
same listeners. A state the cards learn to say is said in the guide with it, and a setting changed in one shows in the
other.

- It opens by itself once, on a new install: the server says `fresh` in its first status while its history holds no
  answer, and the browser keeps that it opened (`sidenote.setupSeen`). A server with **Keep answers** off says `fresh`
  every time, which the browser's memory holds to once; a browser that refuses its storage is not shown the guide
  unasked, which would be at every page.
- The sample problem is a page of the panel (`panel/sample.html`) opened in a tab of its own, so the step tries the
  whole way: a problem on the screen, the capture, the model, and the answer in the notebook. Typed into the question
  box it would have tried the model alone, and the question box is for follow-ups, refused while nothing has been
  answered. The page's title never starts with the panel's own, which the capture paints over.
- The screen the guide shows is the one the server holds (`thumb`), which drawing a region asks for too; while the guide
  waits for it, the reply goes to the guide and no drawing starts on the screen card.

Checks: tests/panel_setup.py, and the four steps in the layout audit at six window sizes (tests/panel_layout.py).

### <a id="note-116"></a>116. The API runs the panel's own messages

Everything the panel does is open to a program over HTTP (`/api/v1`, [API](API.md)). Its changes are not a second way
to the same switches: each route runs one of the panel's messages through the function the panel's socket runs them
through (`panel_command`), and answers with what the panel would have been told, so a route can do nothing the panel
cannot, and cannot drift from it later. The tests hold the panel's messages, the routes and the API's page together. The
reads give what a panel is shown as it opens, and `GET /api/v1/events` streams what the panels are sent as Server-Sent
Events, which a script reads over plain HTTP where the panel's socket would need a WebSocket client; a reader that falls
2,000 messages behind loses the oldest and is told how many. The API is reached as the panel is (from this PC, at a Host
of this PC's, from no other site's page), with no key of its own, and a change has to send JSON: a page of another site
cannot send JSON without asking the server first, which this server never answers, and a plain form post sends none.
Of the panel's messages, the two whose answer comes later (a code run, a problem written out) are waited for, so the
API answers with what they give.

### <a id="note-118"></a>118. One answer is deleted to Recently deleted, for a week

**Clear history** was the only way to take an answer away, and it takes all of them, starred ones too. An answer can now
be deleted alone, from the bin at the end of its head. A delete pressed by mistake costs nothing: every panel takes the
card away, the one it was pressed in says so with **Undo** (and `z`) for as long as its notice shows, and the answer
waits in **Recently deleted** for 7 days (`SIDENOTE_DELETED_DAYS`), with its star and its follow-ups, where **Restore**
puts it back in its place. **Delete for good** and **Empty** each take a second press, as **Clear history** does, and
remove the answer from the file at once: SQLite's secure delete overwrites its words, and the log beside the file is
folded back, so they are not left readable in either. The days, and not a count, decide how long one is held, as for
the history itself; past the history's size cap what was deleted goes first, the longest deleted first, before any
answer still shown. **Clear history** stays the wipe of everything, **Recently deleted** with it.

The row stays in `history.sqlite` with when it was deleted, and every listing leaves it out; a deleted answer takes no
star. The answer the questions are about is held aside with its follow-ups when it is deleted, so **Undo** makes it the
one asked about again if nothing newer was answered meanwhile; a follow-up still being written about it stops. A card
the history never held (an error, an answer stopped part way, any with **Keep answers** off) is deleted the same way and
leaves every panel, and only a panel that showed it can put it back, from what it kept of the card: the server has no
words of it to give. What the server still held in memory of a deleted answer (its picture and words for a problem seen
again) goes when it is deleted for good. A message still on its way about a deleted answer draws no card. A program does
all of it through the API (`DELETE /api/v1/answers/{seq}` and the routes beside it), as the panel does.

### <a id="note-120"></a>120. Each panel has its own line out

The server sent each message to the panels one after the other and waited for each. A panel that stopped reading (a
browser tab frozen in the background, a socket half gone) held every broadcast from then on: every panel's updates, every
API write that sends one, the analysis worker at its next message, and the server's shutdown, which waited on that
connection for good (measured: the eighth settings change hung, and SIGTERM did not end the server in 30 s). Now each panel
has its own line out (`PanelOut`): a broadcast puts the message in every panel's line and waits on none, and one writer a
panel sends them in order, the replies to that panel among them. A message that has waited 5 s on a panel, or 1,000
messages or 16 MB waiting, closes that panel with `1013` (try again later): the page connects again and is sent the state
afresh, as after any drop. The server's start gives uvicorn a 5 s shutdown wait (`--timeout-graceful-shutdown`, and
`timeout_graceful_shutdown` in the app), so a connection that never closes no longer holds the server's end, which
still writes what a restart takes up.

## Speech

### <a id="note-12"></a>12. Speech languages are Korean and English

`auto` picks between those two only (a detection of another language is transcribed again with the likelier of Korean
and English), and the session votes on which of the two it is hearing. Whisper decides the language from the utterance
in front of it, and a short one does not hold enough of it: of 126 spans cut out of real recordings, 32 of the 108
Korean ones were read as English and none of the 18 English ones was read as Korean, so English is where it lands when a
clip is too short to tell. The confidence it returns does not mark the wrong ones (median `p(en)` 0.96 on them), length
does (15 of 42 spans of 0.8 s wrong against 6 of 42 of 2 s), and picking by which language the decoder scores the sound
higher is worse still (38 of 126). So each utterance adds its length times those odds to a decayed vote, and one read as
English in a session that has been speaking Korean is decoded again as Korean; only that direction, since letting the
vote push Korean into English made things worse than doing nothing. Over a sitting that goes Korean, then English, then
Korean, that is 32 of 126 read as the wrong language without it against 16 with, and 19 against 12 among the ones long
enough to be sent on as a question. Those 126 spans were all 2 s or shorter, and a whole sentence is another matter. Of 73
English sentences read by people (a LibriSpeech sample), 30 came back in Korean when held to Korean, with what was said lost,
12 of them as one phrase over and over, while Whisper gave every one of the 73 a `p(en)` of 0.97 or more (0.94 or more over
its first 3 s). 457 Korean sentences (the test split of Zeroth-Korean), clean and with noise over a phone's band, each cut
at lengths from 3 s up to the whole, made 1830 clips: 13 were read as English and none of those reached 0.6, while cut to
2 s one reached 0.9. So an utterance of 3 s or more with `p(en)` of 0.8 or more, between those two, stays English. One still
held to Korean is read once with no retries when it is 12 s or shorter, and if that reading goes round on one phrase, only
the words before it are kept. Pinning the language in the panel is still the whole fix. With `en` pinned, Korean
speech is translated into English by Whisper (measured). Continuous transcription judges new audio by the total
received, not by the rolling buffer length, since once the buffer fills its window its length stops growing. The VAD
decides whether the live window is written down at all: without it the loop held 1.5 cores of the test PC for as long as
the server ran, on a locked screen with nobody speaking, because writing down `SIDENOTE_TRANSCRIPT_WINDOW` of silence
costs 2.30 s of CPU every `SIDENOTE_TRANSCRIBE_INTERVAL` and returns "". The VAD answers the same question over the same
audio in 0.016 s. Idle server CPU went from 158% to under 4%, which is also the CPU the capture program was losing its
sound to.

### <a id="note-13"></a>13. Problems given by voice

Every pass runs Silero VAD over the last 20 seconds, and `UtteranceTracker` cuts utterances; a closed utterance is
transcribed whole and starts an analysis. Pauses are also found between speech spans inside the tail, so a pass that
runs late on a busy CPU does not fuse two utterances. Spans straddling a point already closed count as the old
utterance, so that VAD edge jitter does not open new utterances. Utterances less than 6 seconds apart are grouped into
one problem.

### <a id="note-17"></a>17. The voice trigger filters by question phrases

An utterance with a question or task phrase is analyzed at once; one without is analyzed once after the speaker pauses
for the gap. Analyzing every utterance flooded a lecture video with superseded analyses. The phrase has to be in the
utterance itself, or in an earlier sentence of the same unbroken run of speech, not anywhere in `recent_speech()`, which
holds up to `SIDENOTE_SPEECH_CONTEXT` (two minutes) of what was heard: looked for there, one "why" (in Korean) in a
video's dialogue made every sentence for the next two minutes queue a problem of its own, 43 in one hour, against two
answers worth reading. One unbroken run may start `SIDENOTE_SPEECH_GROUP_TRIES` analyses, because a video's dialogue is
also one unbroken run and it goes on for minutes; whatever is still being read is solved whole once the speaker stops. A
span shorter than `SIDENOTE_UTTER_MIN` is not transcribed at all. The speech model does not come back empty-handed from
noise: of 313 utterances in one day of use 178 were under 0.8 s, 172 of those came back as English on a Korean speaker's
machine, and one held 70 characters from 0.3 s of sound.

### <a id="note-31"></a>31. Discarded speech does not come back

Sound off, pause and resume clear all the speech heard and bump `speech_epoch`. A pass that was transcribing in the
executor drops its result when it ends if the number has changed, so speech from before switching off is not analyzed
after it. Utterances pushed out of the buffer are skipped, so a 160-second utterance is not built after a long pause.
Live transcription is cleared once it goes quiet, so a sentence from minutes ago is not attached to every later screen
analysis.

### <a id="note-32"></a>32. The screen comes first, and a problem heard is asked again after it

What the microphone hears is mostly whatever the PC is playing, so a spoken problem never stops an analysis of the
screen: it waits and starts as soon as that answer is written. A screen that has clearly moved on stops a spoken problem
on the same terms as any other analysis (`supersede_now`, with the cap of [note 22](#note-22)), and the spoken problem
it stopped is asked once more after that screen (`voice_retake`). Once only, so the PC's own sound cannot keep itself
going against a changing screen.

### <a id="note-46"></a>46. If what was heard is not a problem, the screen is left alone

Even when a remark in a lecture or a meeting matches a question phrase and starts a voice analysis, an answer of
"nothing to solve" does not mark the screen as seen. So the problem on the screen that the remark pushed aside is solved
again. Such "nothing to solve" answers are common, since only technical questions are solved ([note 41](#note-41)).

### <a id="note-106"></a>106. What is heard is mostly somebody talking

One hour of English speech heard in real use gave 60 utterances and 47 analyses: 33 found nothing to solve, 8 were
stopped by newer speech 7 to 81 s after they started, 3 could not go to the agent because no question could be picked
out, and 7 answered. The speech was mostly one person telling long technical stories, and five of the seven answers
answered questions nobody had asked the listener: a question the speaker reported others asking, a tag at the end of a
clause, a rhetorical one. Each got a report of several kilobytes. The words of that hour are not published. What follows
was measured on sentences made up for the purpose, as text with the 26b and the panel in Korean, three rounds, unless it
says otherwise.

**The trigger.** The question words counted anywhere in a sentence, and a story is full of them ("that is why", "we had
to write", ", which was"). An English question word or task now counts at the start of a clause and a Korean task word
in the form that asks for the task, and `question_kind` first takes out what only sounds like a question: a tag at the
end of a clause, a question the speaker reports, a stock rhetorical one, a Korean verb's ending that asks for agreement.
Of 57 sentences of made-up stories, 25 started an analysis at once before and 4 after; of 30 written after the patterns
stood, 24 before and 2 after. All 50 questions, tasks and quizzes still start at once. A sentence that misses still goes
once the speaker pauses, so being strict costs seconds and never a question.

**The rule.** The request told the models that all of what was heard was the problem to solve. It now says what is asked
of the listener and what is not (`SPEECH_RULE`), the same for the first pass and the agent.

| 24 texts that ask the listener nothing, 20 that do, three rounds | Before | After |
|:---|---:|---:|
| Stories ended as nothing to solve | 49 of 72 | 72 of 72 |
| With a reported question | 16 of 18 | 18 of 18 |
| With tags | 9 of 18 | 18 of 18 |
| With a rhetorical question | 6 of 18 | 18 of 18 |
| Real questions answered, with their key in the answer | 60 of 60 | 60 of 60 |
| Median time to the first word of a real question | 1.27 s | 0.57 s |
| Median time to nothing to solve | 0.50 s | 0.37 s |

The real questions are terms from a few characters up, questions after a long explanation or a story, quizzes read aloud
and tasks. With the panel in English, two rounds: stories 36 of 48 before and 48 of 48 after, real questions 40 of 40
both times. With a screen behind the speech, as in real use, one round: stories 11 of 24 before and 24 of 24 after, real
questions 20 of 20 both times. With the smaller models, one round: `e4b`, the one used while the GPU is busy, ended 22
of 24 stories before and 24 of 24 after and answered 19 and 20 of 20 real questions; `e2b` ended 3 and 8 of 24 and
answered 19 and 18 of 20, too small to tell a story from a question either way. The rule cost something, as one more
rule in a prompt does: the route's word appeared where the type goes (`TYPE: fast`) in 4 or 5 answers of 60 against none
before, with the answers right, whether the rule named `TYPE: none` or not. `without_route` reads it as `other`.

The agent itself was not run on these. The same requests were put by hand to the agent's model with the same system
prompt, once each: 12 of 12 stories ended as nothing to solve and 9 of 9 real questions were answered, before and after,
so that model reads this right already and the rule tells it what the first pass is told. The reading that picks the
question out for the agent (`EXTRACT_SPEECH`) found nothing in 36 of 72 stories before and 66 after, and in none of the
60 real questions either time. So finding nothing now ends the analysis as nothing to solve, where it went on to the
thinking pass, which wrote the report on the story.

**An answer being written.** A newer spoken problem stopped the running one, whatever it had written. It now replaces
only one that has written nothing, and once the first words are out the answer finishes and the newest speech waits
behind it. That run first read what had its answer as marked context. The model answered it again whatever the mark
said: of four stories told after an answered question, three brought the old answer back in nearly every round, in two
wordings of the mark (20 and 21 of 30 cases right). Given only what came after, 30 of 30. What means nothing alone goes
with what it belongs to, as one problem: the options of a quiz, and a question that leans on the one before it ("and
when does it fail?"), which then answers both. What has its answer is known by where it was said in the sound, so the
same words said later are asked again. After a pause a newer problem takes the place of the one waiting, as it always
took the place of a run stopped: one question can go unanswered that way, when two runs of speech fall inside one long
answer.

**Technical terms.** One list for each speech language, chosen by the language each utterance is decoded in (on auto,
once it is detected; a call that detects decodes nothing yet, so asking again adds no decode). Whisper keeps the last
223 tokens of what it is given, half its context less one; the lists take 173 (Korean) and 156 (English), and the
person's words go in front, so what is cut is the end of the list. Measured on 38 made-up sentences spoken by two neural
voices each, 146 mentions of a term, and the 14 spoken questions of the bench:

| | Terms written right, `small` | `medium` | Character errors on the 14, `small` | `medium` |
|:---|---:|---:|---:|---:|
| No hint | 99 | 101 | 4.6% | 4.1% |
| The one text before this | 103 | 105 | 2.6% | 2.6% |
| The lists | 124 | 133 | 3.1% | 2.2% |
| The lists, four product names in front | 129 | 131 | 3.8% | 1.8% |

With no hint, `small` wrote "Kubernetes" said in Korean as "number nine's diss", a sound-alike, and it came back on that
one question with English product names in front of the Korean list on `small`: words of your own have a price, which
`medium` did not pay. Nothing was invented on silence, noise, tones or a beat, with any arm, in either language or on
auto, and on auto no sentence of the 38 went to the wrong language. The lists cost a decode about 14% more CPU than no
hint, and 8% more than the old text.

**The speech model.** What a pass costs, with the lists on, four threads, int8, on the test PC (Ryzen 9 9950X), the
median of five:

| | `small`, Korean | `small`, English | `medium`, Korean | `medium`, English |
|:---|---:|---:|---:|---:|
| The last 15 s of steady speech, CPU | 7.1 s | 8.1 s | 18.4 s | 13.8 s |
| The same, on the clock | 3.6 s | 4.2 s | 8.5 s | 6.2 s |
| A sentence of 5 s, CPU | 4.0 s | 3.8 s | 10.2 s | 9.3 s |
| The same, on the clock | 1.8 s | 1.6 s | 4.3 s | 3.8 s |

Passes follow one another while somebody speaks, so either model takes about two cores then, and with `medium` the live
words come less often and a closed sentence comes about 2.5 s later. `small` stays the default for that, and `medium` is
there for whoever hears mostly terms. A choice in the panel loads beside the model in use, which goes on hearing: while
`medium` downloaded, 31 s here, a pass of `small` took 3.9 s against 3.7 s before. The speech loop reads the transcriber
at each pass, so the sentence being cut is not lost. A model that cannot be had leaves the choice on the old one: left
on it, the next start of the server would have no speech.

**One answer language.** Both system prompts said that a question heard in English gets its answer line and answer
paragraph in English, and its explanation in Korean. The agent did that. The local model drifted either way, with
everything around the words in Korean: for English speech with the panel in Korean, of 33 answers its answer line was
Korean in 10 and English in 19, and its body Korean in 23 and English in 10. A problem on the screen keeps that rule,
since what you write down goes back where it came from. A question heard is now answered in the panel's language whole,
said in the system prompts and again where the words are: answer line Korean in 26 and English in 2 (the other 5 are a
value or a symbol), body Korean in all 33. With the system prompts alone it was 23, 5 and 27, and with the request alone
23, 4 and 31 (the other two had no body), which is why it is said in both. The agent's model, given the same requests by
hand, wrote English answer lines before and Korean ones after. With the panel in English nothing moved: all 22 answers
to English speech and all 18 to Korean speech came in English, before and after. With a screen behind the speech and the
panel in Korean, one round: answer line Korean in 2 of 11 before and 6 of 11 after (the others are a value or a symbol),
body Korean in 7 of 11 before and 11 of 11 after.

**What it cost on screens.** A screen's request is as it was, so of all this only the system prompts' language lines
reach a screen. On the 56 screens and spoken questions of the known-answer set, in Korean: 50 before and 51 after, all 8
spoken ones and all 7 code answers right both times. In English: 51 before and 50 after, the spoken ones 7 of 8 before
(one of them right in words the grader does not read) and 8 of 8 after, the code 7 of 7 both times. The six screens that
went the other way were run three times more on each side, and five of them are the spread this set has always had (50
to 54 on the same code). The sixth is a 2160p screen in Korean, right 3 times of 3 before and once after: the first pass
wrote its box with x and y swapped, and the thinking pass was given the wrong part of the screen. On that screen, the
first pass alone, 40 rounds: 3 swapped boxes of 40 before and 22 of 38 after. The swap is a habit of the model's that
comes with any wording, and which screens it hits moves with each edit. Over every screen of the set, the first pass
alone, five rounds in each language: 25 swapped boxes of 387 before and 20 of 393 after. With the system prompts as they
were, less the words that sent English speech to English, and the language said only in the request: 22 of 380, that
screen kept (0 of 39), and a quiz in English swapped 5 times of 5. That costs as much on screens and more on the answer
line, so the wording stays, and the swap is a matter for the REGION line on its own.

**Emoji.** The local model put an emoji before a title now and then, 1 to 6 answers of 56 a run and mostly the smaller
models, and in a bold line that stands as a heading. A rule is one more rule, for something too rare to measure, so the
stream takes them from the front of those lines (`_HeadingMarks`). Anywhere else a mark can be all a cell or an answer
says, a check mark or a cross in a table for one, and code is code.

**Keep what is heard.** A table of its own in `history.sqlite`, off by default, since everything heard passes through.
It goes by the answers' age and has its own limit. The answers' cap counts the file's pages, so the table's bytes come
off them as the starred answers' do, and it is counted high: a row at its words twice and 96 bytes, since rows fill a
page in the order they come and sentences of 3 KB left a fifth of each page unused. Counted low, a long transcript would
push answers out by the difference; counted high, the answers get a little more room.

**The live line holds nothing up.** It is read from whatever the last seconds hold, a sentence cut in mid-word among them, in
the same loop as the utterances. With Whisper's defaults a few cuts sent it round on one sound ("the database kept
ffffffff") to its limit of tokens and through its retries at each higher temperature: 26 s of a quiet CPU, 67 s of a busy
one, for a sentence that takes 1.5 s at any other cut. What was said meanwhile fell out of the tail, and on the whole spoken
path with the real models that lost a sentence or more each run, the question after a story among them. Read with no
retries and no more tokens than speech makes, the same cut takes 5 s, and over a stream of sentences cut every 2 s the
median and the worst pass are unmoved (1.8 s, 2.2 s). A window held to the Korean vote against steady English took 14 s for
words of no use, so the live line goes by the language the window sounds like. An utterance is still held to the vote; a
sentence held so is decoded once, as Whisper's retries took it from 1 s to 5 to 8 s for the same words. Over a long stretch
the first try goes round on a phrase, so longer speech keeps them. On that same path, afterwards, all ten sentences said
came through in their own words and languages, and the question was answered.

**A short question, and what is not taken.** A spoken "GTID가 뭔가요?", 11 characters as it was written down, was dropped
as under 12 while the live words on the card showed it. A sentence that looks like a question is now taken from 6. A
sentence that ended and was not taken says why under it: too short at once, and nothing asked, or told rather than
asked, when the first pass ends it. Those two come from the server (`utterance` with `why`), since it alone knows what
the patterns found. Sound under 0.8 s is not written down at all, and the VAD measures a span anew on each pass: a
"그렇군요." of 0.87 s alone was cut as shorter on the way, while the live words showed it. When nothing is being said after
it, the card's last sentence, if short and not already a sentence that ended, then says it was too short.

**Other voices under a sentence, and what is not changed.** Under three other voices at 3 dB a sentence that ended
sometimes takes Whisper round its retries: over 14 sentences and 3 mixes each, the median stays at 1.7 s but one in ten
takes 5.4 s or more, up to 9.9 s (small, CPU). White noise at 8 dB does not do it (p90 1.9 s). Blocking repeated
4-grams or a repetition penalty of 1.1 brings that tenth down to 2.5 s, and both cost clean speech: the penalty split
"재시작" and changed "when you would" to "when would", and the 4-gram block wrote "정렐" for the fourth "정렬" of a
question that lists four sorts, where a repeat is the point. Fewer retry temperatures were faster and much worse
(character error 0.61 against 0.84 to 0.93). A token cap changed nothing. So the defaults stay: a few seconds late on a
sentence said over a crowd beats wrong words on one said in a quiet room.

## Security and isolation

Also on this topic:

- [18. The panel does not trust model output](#note-18)
- [28. Solution HTML can load nothing and cannot imitate the panel](#note-28)
- [43. The runner is a separate container with no network](#note-43)
- [47. The runner is isolated and does not break](#note-47)
- [87. One rule for every agent's model and effort; Kubernetes guards](#note-87)

### <a id="note-37"></a>37. Who can reach the server

The server listens on `127.0.0.1` only, but any web page open in the browser can open `ws://127.0.0.1:8777/panel`
(browsers do not block WebSockets to other sites). Left like that, such a page could read the screen thumbnails and
transcribed speech, and even change the switches. So a WebSocket is accepted only with no Origin (the capture program,
curl) or with an Origin equal to the request's Host (the panel itself), and any request only with the Host `127.0.0.1`
or `localhost` (against DNS rebinding: resolving someone else's domain to 127.0.0.1 to pass as the same origin).
Rejections are recorded as `refused` events. Test: in a real browser, a page on another site (`http://evil.test`) cannot
open the panel WebSocket (1006), and the panel itself opens it and receives the state. Code in the code runner is a
client without an Origin too and can send any Host, and the example check runs code a model wrote from the screen, so
the server takes connections, before either check, only from the gateway of the network its default route goes through
(Docker's proxy for the published port connects from there) and from inside its own container. Nothing is looked up by
name: finding the runner's network from its name made every request wait 2 s on a resolver that hung, and let everything
through until it answered. Test: a run in the runner opening `/panel` and `/ingest` and asking for `/stats` and `/` got
101, 101, 200 and 200 without the guard and 403 for all four with it; a container beside the server on its default
network, with `X-Forwarded-For: 127.0.0.1`, got 403; the published port got 101, 101 and 200 (`/health`, 1.6 to 2.3 ms)
either way, and the container's own loopback 200. Under compose the runner has no network at all ([note 47](#note-47)),
and on Kubernetes the server trusts loopback alone ([note 87](#note-87)), so the guard is a second wall against any
other client beside the server.

### <a id="note-38"></a>38. The panel loads nothing from outside the server

The five libraries and the fonts are fetched at pinned versions when the image is built, sha256-checked, put in
`panel/vendor`, and served by the server. There are no inline scripts (they are in `app.js` and `theme.js`), so the CSP
allows only `script-src 'self'` (`default-src 'none'`, `connect-src` for the server and the 127.0.0.1 WebSocket,
`frame-ancestors 'none'`). Inline styles are allowed because KaTeX uses them to draw math (style attributes in answer
HTML are removed by DOMPurify). Also nosniff, no framing, no referrer, COOP and CORP, and headers that forbid the camera
and microphone. Loaded from a CDN, the libraries would change or break with a change or block at the CDN, and every
panel load would leave access records at three outside sites. Measured: 12 to 15 requests per panel load, all to
127.0.0.1.

### <a id="note-39"></a>39. The containers run with privileges dropped

Every container drops all capabilities and runs with `no-new-privileges`. The server runs as the PC's user, as `./sidenote`
passes it (`SIDENOTE_UID`; 0 under rootless Docker, where the container's root is that user). A one-off `server-init`,
root with CHOWN alone and no network, hands the log folder and the speech model's volume to that user first. The server
keeps one capability, CHOWN (of use only when it is root, to hand folders left by the old uid 10001 image back), a read-only root filesystem (writes go only to the `/tmp`
and `/root` scratch space and the log, model, `~/.claude` and `~/.codex` binds), and caps of 512 processes, 8 GB and 8
CPUs. The code runner keeps SETUID, SETGID, CHOWN and KILL, to start each run as a user of its own, with a read-only
root filesystem, no network, 128 processes, 1 GB and 2 CPUs. The local model keeps no capability and its root filesystem
is writable (256 processes, 24 GB, `SIDENOTE_LLM_CPUS` CPUs); the search engine runs as user 977 on a read-only root
filesystem (128 processes, 512 MB, no CPU cap); the model download has the local model's CPU cap and no other limit.

### <a id="note-85"></a>85. Faces on the screen are covered before anything reads it

Covering them is for people's portrait rights: a video call beside the problem, a video, a photo or a profile picture
shows somebody's likeness, and a screen goes to the local model, to the cloud agent when it answers, and into the
panel's thumbnail. Each screen that comes in (and each scrolled page) has its faces found and painted over in
prepare_frame, in the dark gray with the name and its highlighter stroke that the capture program covers the panel's own
window with (a plain gray box read as a window), so the change signature, the model's picture, the crops and the
thumbnail are all made from the covered screen (server/faces.py; the **Cover faces** switch, on by default; the
analysis's record carries how many were covered). The finder is YuNet (OpenCV Zoo, MIT license, 232 KB of ONNX) on
onnxruntime, single-threaded so that no native thread pool sits beside a fork (forksafe). Its input is fixed at 640 x
640, so a screen is read whole and in overlapping tiles (2 x 2 up to 2560 wide, 3 x 3 above). A finder trained on photos
takes some drawn circles for faces (a graph's node, a lamp on a grid): on the public corpus's 2,279 problem pictures it
boxed one on 116 at score 0.6. A box is therefore kept only when its middle looks like a face in a photo: 30% or more of
it in skin's chroma, 30 or more colors at 16 levels a channel, and a brightness spread of 70 or less (no black digits on
a pale fill). Measured: 0 boxes on the bench's 67 screens; 3 of the 2,279 pictures keep one, each a node drawn with a
pale skin-like fill; faces pasted onto a 4K screen are covered 17 of 18 at 96 px wide and 18 of 18 at 320, onto a 1080p
one 14 of 18 at 64 px and 16 of 18 at 96, and 116 of 117 pass the color test. Smaller faces (a 32 px avatar) are covered
about half the time. A face in a black-and-white photo is not covered, the price of leaving the problems' figures alone.
The cost is one read of the screen, 48 ms at 1080p and 123 ms at 4K on one core, and the screen is written again (fast
PNG) only when something was covered.

## Deployment and packaging

Also on this topic:

- [23. The server in a container, signed in with this PC's own agent login](#note-23)
- [39. The containers run with privileges dropped](#note-39)
- [87. One rule for every agent's model and effort; Kubernetes guards](#note-87)
- [90. Small rules across the server, the launcher and the panel](#note-90)

### <a id="note-24"></a>24. Logs are capped by size and age

`server.log` and `events.jsonl` are replaced every 5 MB, keeping up to 4 old files (`SIDENOTE_LOG_MAX_MB`,
`SIDENOTE_LOG_FILES`), and old files replaced more than 14 days ago are deleted at server start and every 6 hours
(`SIDENOTE_LOG_DAYS`). `capture.log` is written by the windowless capture program itself, which keeps it under 4 MB by
dropping the older half; with `--console`, `./sidenote` writes it, checks its size every 100 lines and replaces it by
the same rule. Docker's json-file copy of each container's output is capped too (`logging` in `compose.yaml`): the
server's at 3 files of 5 MB, the local model's at 2 of 5 MB, the runner's and the search engine's at 2 of 2 MB, and the
model download's at one of 2 MB. Test: with small caps (0.1 MB, 2 old files), writing 4.4 MB leaves 0.5 MB, and prune
deletes only old files past 14 days.

### <a id="note-25"></a>25. History is kept per event

`telemetry.event()` writes one line per event to `events.jsonl`: the start and end of an analysis (type, one-line
answer, time to the first character, elapsed time, region, tokens, cost), cancellations, errors (with their class),
follow-up questions, panel actions, capture connections and caps, and sign-in changes. The totals since start stay in
memory and go to `/stats` and the panel's `usage`. `events.jsonl` holds no screen images. The answers kept for the
panel's contents carry a small thumbnail of their screen, in `history.sqlite` in the log folder, under its age and size
limits (`SIDENOTE_HISTORY_DAYS`, 90, and `SIDENOTE_HISTORY_MB`, 200); with **Keep answers** off no new answer is kept
([note 91](#note-91)). `SIDENOTE_DEBUG_FRAMES`, unset by default, keeps the last eight screens read as nothing to solve
in the log folder, for working out why.

### <a id="note-36"></a>36. Lenient settings, caps that cannot be turned off

An empty or non-numeric value falls back to the default for that setting only, with a warning, rather than the server
not starting at all and `./sidenote up` reporting no response only after 3 minutes. `SIDENOTE_LOG_FILES=0` and
`SIDENOTE_LOG_MAX_MB=0` would turn off RotatingFileHandler's rotation, so they are raised to at least 1 file and 64 KB.
`./sidenote` reads `.env` with the same rules as compose (export, quotes, ` # comment`, trailing spaces) (test: 12 cases
compared with `docker compose config`). `up` reports a compose failure, Docker being off, and an exit while starting
right away. Capture output is passed on line by line with `sed -u` instead of `tr` (`tr` holds 4 KB and throws it away
on Ctrl+C).

### <a id="note-73"></a>73. A deploy waits while the server is in use

`./sidenote up` and `restart` restart the server, which drops what runs and the last answer a follow-up is asked about
(a deploy that restarted it under someone using it had the same problem solved twice). So /health says what runs
(app.activity(): analyses, follow-ups, the code check, the agent's check, runs) and when the last answer came, and the
script waits (in_use, wait_idle, polled every 15 s) while anything runs, an answer came in the last 10 minutes, or the
screen is watched (not paused, a capture program connected) and changed in the last 5. `--now` restarts at once. A
server that does not answer, or is not running, is not waited for.

### <a id="note-74"></a>74. A deploy brings the capture program onto its new code

The capture program runs this checkout's client/capture.py, read when it starts, so after a deploy it would run the old
code until restarted by hand. It says which code it runs (code_mark, the file's sha256, in its hello); `./sidenote up`
compares that with the file it deployed (capture_follow) and, when they differ, asks it through the server to restart at
a quiet moment (POST /capture/restart?quiet=1). The program does so the way its tray's **Restart capture** does (the
same command line again, then it ends and takes its tray icon), once the screen has rested for 20 s and the server is
quiet (activity(): nothing running, nobody being listened to, no answer in the last minute), and never into a file that
does not compile. The deploy decides, not the file: watching the file would restart the program into a change still
being made in the checkout. `./sidenote capture-restart` restarts it at once. A capture program that does not report its
code (an older one) has to be restarted once by hand, and the deploy says so.

### <a id="note-112"></a>112. On macOS the app is the process with the menu bar icon

A Mac app opened again while it runs gets no second process: LaunchServices sends the copy that runs a reopen event, and
a quit (at log out, or from AppleScript) comes the same way. Sidenote.app is several processes of one executable: the
first, which starts the others and runs no AppKit loop, the server, and the capture program, whose menu bar icon runs
AppKit's loop. Two small apps laid out the same way, measured on CI's macOS 15 runner, show which process macOS takes
for the app:

- With no AppKit loop in the first process, macOS counts one app, the process with the loop, and sends it the reopen
  and the quit alike. Sidenote.app is laid out this way: the capture program answers the reopen by opening the panel,
  as a second start does on Windows and Linux, and a quit ends it as **Quit Sidenote** does, after which the first
  process stops the rest.
- With an AppKit loop in the first process as well, macOS counts two copies: the reopen went to the first process and
  the quit to the other, which ended while the first ran on.

So the first process stays without AppKit. `tests/mac_app_open.py` opens the built app on the runner as the Finder
does, opens it again and quits it as macOS does at log out.

The two also have to end in an order. LaunchServices starts an app again only once the process it started first is gone as
well, and until then it drops the open with no error: the capture program ended first and the first process a second later,
once the server had closed down, and the app opened in that second, as **Quit & Reopen** in System Settings opens it, did not
start. So on macOS the capture program says that it was quit (SIGUSR1) and ends after the first process has (`leave_last`).
A quit of the system's ends a process inside AppKit, before the program's own end is reached, so there it is done in
AppKit's question whether the app may end (`applicationShouldTerminate:`).

### <a id="note-113"></a>113. The app's server ends as soon as its close-down is done

uvicorn.run closes its loop with asyncio.run, which first waits for every job still running on the loop's threads, and
Python waits again before a process ends, for threads a library started. Jobs there do not stop when the server closes
down: the agent's CLI being asked which model it runs on (up to 20 s), a screen being read, speech being decoded, and on
a first start the speech model's download (about 460 MB for `small`). The app gives its server 10 s and then ends it the
hard way, so a quit could take that long: 10.7 s on CI's Mac, whose stand-in CLI never answers that question, and 11.1 s
here during the first download. The app's server role therefore runs its loop itself (desktop/app.py `serve`). Once the
close-down has run, what it left running is cancelled, as asyncio.run cancels it, so that an answer being written ends
its agent's CLI and deletes the screens it was given (skipped, the CLI wrote on after the server had ended). Then, once
the answers' writer is done, it ends without waiting for either: 0.4 s during the download, and 0.4 to 0.5 s with
screens and sound coming in and the CLI still being asked. A download cut off this way left an empty partial file, and
the next start downloaded the model again and loaded it. The image's server is left as it was: there `docker stop` ends
it after 10 s.

### <a id="note-119"></a>119. A program that ends by itself is started again inside its container

Superseded by [note 123](#note-123).

Under compose nothing started a server that ended by itself (the watchdog ending a stalled loop, an out-of-memory kill)
until someone typed `./sidenote up`; the desktop app starts its server again (its watch, `desktop/app.py`). Docker's own restart
policies are not used: they start a container at Docker's own start too, and a PC switched off with Sidenote running
would bring it up at the next boot unasked (`restart: "no"` stays). The server, the model server and the code runner run
in a small loop instead (`docker/keep-running.sh`), which lives only as long as its container: a program that ends in
failure is started again a second later, at most 5 starts in 10 minutes (the first included), after which the container
stays ended. A stop that was asked for (`docker stop`, `./sidenote down`) is not a failure, and `USR1` still reaches the
server, which writes its threads' stacks on it (`server/watchdog.py`). Each end of the server nobody asked for is
written to `.ended` in the log folder (one line, the last end), which `./sidenote status` reads to say why the server is
off. A code runner that could not clean up after a run reported itself unhealthy and refused runs until someone
restarted it; it now ends with exit code 3 a second after, and the loop (on Kubernetes the kubelet, where the runner
runs without it) starts a clean one, which cleans up first.

### <a id="note-121"></a>121. The capture's windows draw their glass from the desktop behind them

The desktop shortcut's window (client/launch.pyw) was a dark board made a little see-through by the window's own alpha,
which Tk on Windows offers for a whole window only: the words went see-through with the glass and read washed out on a
light desktop. Windows 11's own acrylic paints over what Tk draws, which carries no alpha: the window showed its tint
with no words on it. So the glass is drawn. Before the window is shown, the screen where it is to stand and a little round it is read once (Pillow's
`ImageGrab`): blurred 7 px at 100%, the glass's own colour laid over it at 80%, its colours brought up 1.6 times, a fine
grain over that, and the words, strokes and keys on top. At 80% a white desk under it comes out a grey the quieter
words keep 4.5:1 on, and a dark one nearly as dark as it is; the tint was 55 to 90% at first, and over a light desk the
window read as a grey board with nothing behind it. The picture is not live: a window moved under it in the few seconds
it stands there is not seen through it. Excluding the window from screen reads (`WDA_EXCLUDEFROMCAPTURE`) would let it
read the screen again while shown, and would also take it out of every screenshot and of the capture program's own
frames; it is not done. Where the screen cannot be read, or Pillow is missing, the glass is its own dark colour. The tray
icon's menu is drawn the same way, read on whichever screen it opens. The logo at the top of both is a picture
(`client/logo.png`): Sidenote's own wordmark as `docs/assets/logo-dark.svg` has it, with "capture" after it in the same
face, drawn as outlines of Bricolage Grotesque, which Windows does not have.

### <a id="note-122"></a>122. The panel's top layers lie over no box

A passing notice, the bands and the gear menu floated over the page: the notice under the bar over the thread's column,
the bands under the bar once the page was scrolled, the menu hung from its key at a width of its own. Each lay over
cards whose edges ran under its glass and crossed its own. Each now stands where it covers no box. A notice stands in
the bar (`placeToast`), in the first of three rooms its words fit in on one line: the free middle beside the name; over
the signals where they stand beside the name, which fade out while it shows; the signals' own row where the bar takes
two. Where none of them holds it on a window 600 px wide or less, or on a touch screen, it stands under the bar instead
(under the bands' strip where that is in view), in the sheet's own colour, its words on up to five lines: cut short in
the bar, it gave a phone no pointer to rest on it for the rest. On a wider window with a pointer it is cut short in the
widest room, its whole on the pointer. The bands go in the bar wherever they fit, scrolled too, and fade out while a
notice stands in their place, unless one of them is a fault (the server gone, a capture that failed): the notice then
takes the bar's room beside them, or stands under the bar, as one too long for the bar does, with the bands left drawn. Where
they do not fit they head the thread's column as wide as its cards, and once scrolled they stick to the bar's foot with
the bar's surface under them, the thread passing under them as the page passes under the bar. On a phone they go with
the page instead, unless one is a fault: stuck there, the capture program's band took a sixth of the screen. The gear menu is a sheet from the bar's foot to the
window's, on the right column's edges, or the window's width in one column, in the sheet colour the settings'
dropdowns share. tests/panel_layout.py checks it at six widths, at the top and scrolled, with no band and with two: no
visible box straddles the edge of a notice or of the menu, what passes under the header aside.

### <a id="note-123"></a>123. Each program a container serves is started again, and what is left of its run's group ends with it

Under compose nothing started a program that ended by itself (the watchdog ending a stalled server, an out-of-memory
kill) until someone typed `./sidenote up`; the desktop app starts its server again (its watch, `desktop/app.py`).
Docker's own restart policies are not used: they start a container at Docker's own start too, and a PC switched off with
Sidenote running would bring it up at the next boot unasked (`restart: "no"` stays). The server, the model server, the
code runner and SearXNG run in a small loop instead (`docker/keep-running.sh`), which lives only as long as its
container: a program that ends in failure is started again a second later, at most 5 starts in 10 minutes (the first
included), after which the container stays ended. A stop that was asked for (`docker stop`, `./sidenote down`) is not a
failure, and `USR1` still reaches the server, which writes its threads' stacks on it (`server/watchdog.py`). Each end of
the server nobody asked for is written to `.ended` in the log folder (one line, the last end), which `./sidenote
status` reads to say why the server is off. A code runner that could not clean up after a run ends with exit code 3 a
second after, and the loop (on Kubernetes the kubelet, where the runner runs without it) starts a clean one, which
cleans up first.

Each run is a process group of its own (`setsid`, which every image the loop runs in has), and what is left of the group
when the run ends is ended with it. A child that starts a session of its own leaves the group and is not ended so (the
server starts the agents' CLIs that way, and the code runner each run, which it cleans up itself when it starts). A
program killed outright left its own children running beside the next run: with
its main process killed (`kill -9`), SearXNG's worker went on serving on the same port while the next run started beside
it, and each such end would have added one more inside the container's memory cap; Ollama's model runners would hold
the GPU's memory the same way. SearXNG ran outside the loop before 0.6.4, and stayed ended until `./sidenote up`.
`tests/entrypoint_loop.sh` checks both with stand-ins, that compose.yaml runs the other three in the loop, and that the
server's entrypoint runs it there.

### <a id="note-124"></a>124. What a server takes at once

Sidenote serves one person, and its server answers this PC alone: what comes at it at once is that person's panels and
programs, and a program gone wrong among them. Each kind has a cap, past which one more is refused at once while the
server goes on with what it has, with a status a program can act on (a panel refused connects again by itself):

- 512 connections (uvicorn's `--limit-concurrency`, in `docker/entrypoint.sh` and in the desktop app's server): one more
  request is answered `503`, and uvicorn's warning for it is written once a minute (`OncePerMinute`). uvicorn counts a
  WebSocket only once it is accepted and never refuses one, so the server caps its sockets itself. uvicorn also has no
  time limit on a connection's first request, so a program that holds 512 connections open and sends nothing on them
  keeps every request out (`/health` too) until it lets them go; before, it held as many as it liked. Only a program on
  this PC can, and the server is not harmed by it.
- 32 panels (`MAX_PANELS`) and 8 capture connections (`MAX_INGEST`). Each takes its place before its handshake's first
  await, so handshakes that come together cannot pass the count; past it the handshake gets `403`.
- 32 readers of events (`429`), 2 code runs waiting on the runner (`MAX_RUNS`), and 8 questions answered at once
  (`MAX_ASKS`): one more question is refused before it takes an id, `429` from the API and a warning in the panel that
  asked.
- 2 MB in a request's body or a panel's message (`MAX_BODY`). A body is read a piece at a time and refused (`413`) as
  soon as it passes the cap, its connection closed after it; a panel's message past it closes the socket (`1009`)
  unparsed. Read whole, a body of
  gigabytes went into the server's memory; parsed on the loop, a message of 64 MB (what a socket takes, for a 4K
  screen) held the loop that serves everyone for seconds, and the watchdog ends a server whose loop stops.

One capture program feeds a server: the newest to say hello takes over, and the one before is asked to quit
([Architecture](ARCHITECTURE.md), the capture program's messages). `tests/many_clients.py` checks each cap against a
server started as `docker/entrypoint.sh` starts it, and `tests/api_check.py` the bodies.

### <a id="note-125"></a>125. Whoever starts the server stops it

The desktop shortcut started the server when it was off (`./sidenote capture --up`), then the capture program; **Quit**
in the tray ended the capture program alone. The server the shortcut had started stayed up, with its model on the GPU
until the idle release, until someone typed `./sidenote down`: starting tied the two together, and ending did not.

The server is a service of its own, and the capture program, the panel and the API are its clients, none of which
starts or stops it. The launcher does, so the launcher that brings the server up for a session also ends it with the
session. It hands the capture program its checkout (`--stop-server-on-quit`: the checkout's WSL path on Windows, its
folder elsewhere), and the person's **Quit Sidenote** from the tray runs that checkout's `./sidenote down`. Nothing
else the program is told runs it: not `./sidenote capture-stop` or `down`, which ask through the server, not another
capture program taking over, not a restart of its own, not an end under the desktop app, which ends its own server.
A server that was up before the start (`./sidenote up`, another session) is left to whoever started it, and there the
menu says **Quit**. Ctrl+C in a terminal (`--console`) ends the capture program alone, as before.

A start brought the server up when its container was not running before (`brought_up`). A busy server can let
`/health` wait past its 3 s, and read as off, the session would have claimed a server someone else started. A start
that finds a capture program running opens the panel and hands nothing on: that program's own start decided. A
checkout on a Windows drive (`/mnt/c`) has no WSL path to hand on, so there Quit ends the capture program alone.

The value names a checkout and no command, and it must be the checkout the program runs from. The shortcut's starter
on Windows passes the launcher's lines on, so whatever a line says, the program runs its own checkout's `./sidenote
down` and nothing else (`server_down_command`). On Windows that runs in a login shell, as the shortcut runs the
launcher (`bash -lc`, so `~/.profile` sets the same port and Docker), with the checkout as the shell's argument and
never in its script. A down holds a lock until it ends, and a start with `--up` waits for it: a shortcut clicked again
right after a Quit then finds the server off and starts a session of its own, where the down would otherwise have
ended the program it started. `tests/session_end.py` runs the capture program through each of these ends, from a
checkout of its own, and `tests/launcher_args.sh` checks what the launcher hands on and when it waits.

### <a id="note-126"></a>126. The capture connection is the panel's

The capture program was a command in a note. With none connected the panel said "./sidenote capture on the capture PC",
the same words for a server in a cluster, where that command is not the way; with one connected it said nothing of it:
not which PC it ran on, nor its release, nor how it was started, nor that its Quit would end the server too
([125](#note-125)). The setup guide began with what solves, though nothing works before a program connects, and the tray
had no way from the program to what the server knew of it.

The program is a client of the server, and the panel is where a person connects it. As it connects, the program says
what it is in its hello (`who`): its PC's name and system, its release, how it was started (the app, the desktop shortcut,
a terminal's `./sidenote capture`, or by hand: the launcher passes `--started`), the address it was given, and whether
its Quit ends the server. The server cleans each word (no terminal codes, no marks that turn or hide text, a release of
three numbers or none) and keeps them with that connection: the capture message carries them and when it connected
(`since`), a `--once` run beside it never replaces them, a newer program that takes over brings its own and the notice
names its PC, and they go when the connection ends.

**Capture connection** shows them, with **Restart capture** and **Quit** (the tray's, by their names, through the server) and the
settings the program carries out. With none connected it waits with its seconds and gives the way to start one for where
the server runs, which the server now says (`where`: the app, a container of `./sidenote`, a cluster, by hand), each
command with this page's port, as a program on the browser's PC reaches the server where the browser does; for a cluster,
the `kubectl port-forward` with the chart's own names. It is the setup guide's first step, and the tray's item of the
same name opens it (`?open=capture`).

What it does not do, and why:

- Start a program. The program runs outside the server's container, on Windows for a server in WSL: a link the browser
  hands to Windows would need a URL scheme registered there and a prompt in every browser. The launcher, the shortcut and
  the app start it, and the sheet says how.
- End the server. The panel is served by it, and the launcher ends what it started ([125](#note-125)): **Quit the
  program** ends the program alone, and says that the tray's **Quit Sidenote** would end the server too. Under the app a
  program that quits ends the app (`desktop/app.py`), so there the key is **Quit Sidenote** and says so.
- Pair with a code. The server takes connections from this PC only, through its own port or a forward to it, and the
  panel has no login: a code would keep out nothing that the port does not.
- Choose the sound device. The default speaker is followed as it changes, headphones included; `--audio-device` names
  another, as it did.

A program of a release other than the server's turns the card amber: one started from the server's checkout runs the
server's code once restarted; one elsewhere is replaced from that release's `sidenote-capture` zip. A program before 0.8.0
says nothing of itself, and the card says its release is not known. `tests/panel_capture.py` checks the sheet,
`tests/panel_setup.py` the guide's first step, `tests/api_check.py` what the server keeps, `tests/session_end.py` the real
program's hello, `tests/tray_switch.py` the tray's item and `tests/launcher_args.sh` what the launcher hands on.

### <a id="note-127"></a>127. A model just loaded is not a busy GPU past its limit either

[Note 94](#note-94) gave a model just loaded 45 s for its first token. On the test PC a model of 26b needed more than that
after a load while the smaller one had just left the GPU, and the first pass that missed the 45 s counted the GPU busy:
the smaller model went on the GPU, which took the large one off (one model at a time), and after the hold of 30 s the next
question loaded the large one again, cold. In a day of 47 spoken questions that came to 27 loads, about 17 of 80 minutes.
The hold never grew: its doubling was measured from the verdict that came after the retry's own load and wait, which was
always past the two minutes in which a verdict counts as the same spell, so each verdict started a new spell at 30 s.

Now:

- A cold model that brings no first token within its limit hands the pass on as before (to the agent, or the thinking
  pass), but the GPU is not counted busy and no smaller model is put on it: the event says `local_cold`. The model is warm
  from then on, its cache holding what the cut let it read, and its next silence counts as before. The thinking pass the
  same.
- A pass that waited while the GPU was given back (**Free GPU**, the local model switched off) is not counted busy either.
- The spell of a hold is measured from the first try of the slow model after the hold ran out, not from the verdict, so
  a retry that loads and waits and misses again doubles the hold (30, 60, 120 s up to the ten minutes).
- **Load to GPU** in the panel reads the first pass's instructions once, one token asked for, so the first problem after
  it meets a warm model and the warm limit. A warm-up that fails leaves the model loaded and cold.
- **Free GPU** while the model loads for a problem ends that analysis as stopped (`gpu_released`): it was the agent
  failing in the log before, and the problem went on to this PC's model, which loaded again what the person had just
  taken off.

Left as it was, by choice: a spoken question with the agent on still loads the local model to read the question out
(`extract`), and nothing hands that load off. Without it the agent would have only the words heard, which are the
question's own words but not its options and figures as written on the screen. `./sidenote report` counts the loads
(`model_load`, with their seconds) and the cold silences, so a day of swaps shows as a number. `tests/gpu_swap.py`
checks each of these against a stand-in model server, and fails 11 of its 19 checks on the code before.

### <a id="note-128"></a>128. What does not fit says so, and each thing is said one way

Looked at on a day of real answers at six sizes, the panel had things that were there but not seen, and things said two
ways:

- The contents' list shows nine lines and scrolls inside its card for the rest. Its scrollbar is thin and overlaid on
  some systems, and a day head said five answers over three rows with the card's edge cut straight under the third.
  Solver settings at 1366x768 left three settings of the agent's section under the pane's edge the same way. Each box that
  scrolls inside itself now fades its last lines while more is below, and not once its end is in view. A search hit past
  a row's ellipsis is brought into the row.
- The capture program not connected was "off" on the card and the band and "not connected" in the sheet; the server
  cannot tell one that is off from one that is gone, so it is "not connected" everywhere. It was started "on the capture
  PC" on the card and "in the server's terminal" in the sheet. `./sidenote capture` connects to the server on its own PC,
  so it is the server's terminal everywhere, where every other `./sidenote` command is run; a program on another PC is
  the sheet's **From another PC**. This replaces the rule in [note 99](#note-99)'s list that said the capture PC.
- A switch for something the server was started without (speech recognition, the search server) was drawn at its kept
  value, on, under "Off on the server": it read as on and locked. It is drawn off, not pressable, and the card is grey:
  how the server was started is no fault. The kept value comes back with the feature.
- The chosen chips of a row were told from the others by a bolder word on a darker well. The others' words are muted
  now, and a ticked type carries a tick.
- The setup guide's last step said "a solving engine and the screen come first" with either one done; it names the
  steps still to do, each a key to its step. The sound step asked to play a video into a server that does not listen.
- The capture program's console lines were English under `SIDENOTE_LANG=ko` though the program said they were
  translated. They go through its table now; the lines of measurements alone (a frame's size, what the looks cost) stay
  English, numbers for a report as the server's log is. The lines on lost sound say why it was lost, by the device, by
  the program reading late or on the way out, and are translated with the rest, as are the reasons a line gives inside it
  (why the windows cannot be read, what a Mac needs to record its sound).

Practice switched gets no notice of its own: one in the bar hides the bands there for its seconds (note 122), and the
menu's **On** and **Off** say it. `tests/panel_cues.py` checks each of these, and fails 23 of its 29 checks on the panel
before.

### <a id="note-129"></a>129. Each sentence is written down by large-v3-turbo, with today's terms in its lists

What was heard in real interviews came out wrong where it matters most to a question: the English technical terms inside
Korean speech. A bench made for it shows the same. 44 interview questions in Korean and 12 in English, written for it and
full of such terms, read by three Korean and three English neural voices and passed through what a meeting app sends the
speakers (Opus at 16 kbps, with a little noise). `small`, the default until now, wrote vLLM as "PLLM", SGLang as "s질랭",
"Dify나 n8n" as "DP나 NADN", gRPC as "지하우 PC" and 임베딩 as "인베딩". Each sentence is scored by its character errors (a
term written in Latin letters where the line has it in Hangul, or the other way, counts as written) and by how many of
its terms are written right. On the 88 Korean sentences of two voices:

| | Character errors | Terms right |
|:---|---:|---:|
| `small`, the lists before | 5.7% | 79% |
| `small`, the new lists | 4.5% | 86% |
| `large-v3-turbo`, the lists before | 4.0% | 87% |
| `large-v3-turbo`, the new lists | 3.1% | 89% |

English was already right with `small`: 0.7% and 96% on its 36 sentences. Voices made by a machine are easier than
people, so the same was measured on HiKE, Korean and English mixed as people speak them and read by people (Apache-2.0;
81 of its sentences on software development, an English word written in Hangul taken as written where HiKE lists it):

| | Character errors | English words right |
|:---|---:|---:|
| `small`, the lists before | 22.9% | 73% |
| `small`, the new lists | 20.2% | 75% |
| `large-v3-turbo`, the new lists | 15.9% | 83% |

On people the larger model counts for more than on the made voices, a third fewer errors, and the new lists cost
nothing where their words are not said (HiKE's are everyday ones: bug, session, deploy).

The new lists end on the names Whisper most often gets wrong, today's AI and infrastructure tools, and start on words a
model mostly writes right unaided. They take 209 (Korean) and 191 (English) of the 223 tokens Whisper keeps, so a list cut
for the person's own words now loses its first words. Longer is not better: the 140 terms of the whole bench given as the
person's words, cut to fit, came to 4.6% and 81% on one voice, where the new lists came to 4.5% and 85%. The person's
words stay in front: put after the list, nearest the sound, which a study of Whisper's prompts found better, they came to
5.6% against 4.6%, the terms the same.

The cost, on the clock, four threads and int8 on the test PC with other work running, for sentences of 6.9 s on average
in a language pinned: 1.9 s with `small`, 5.5 s with `medium` and 5.5 s with `large-v3-turbo`. turbo has large-v3's encoder
and a decoder of four layers, so it costs what `medium` does on the CPU and hears better than it. A sentence is written
down once, when it is over, but the live line is read again from the last 15 s every two seconds while somebody speaks:
the sentences go to `large-v3-turbo` and the live line stays on `small` (`SIDENOTE_WHISPER_LIVE_MODEL`), so the live words
cost what they did. On auto a model asked to tell the language reads the sound twice, its encoder once to tell and once
to write, and turbo's encoder is what costs: through the running server, fed five questions as a capture program feeds
it, a sentence was written down 14 to 18 s after it ended. `small`, which told the language of every utterance before
(the vote's figures are its odds, [note 12](#note-12)), now tells it for turbo, which then reads the sound once: 8.5 to
13.4 s, 10 s in the middle, against 6.2 to 11.4 s, 6.5 s in the middle, with `small` alone; on a quieter PC, 7.0 s in the
middle against 4.2 s. A spoken question reaches the engines some 3 s later, written down with a third fewer errors. The two models
read in turn in the one speech loop and take 2.1 GB of downloads and 1.8 GB of memory between them (`small` alone, 0.6 GB). `small` and
`medium` stay in the panel's choices; a model no heavier than the live line's is one model for both.

Nothing was written for silence, two kinds of noise, tones, a beat or a hum with a keyboard, by either model in Korean,
English or auto, with the new lists. The GPU is not used: beside the 26b about 1.5 GB is left ([note 76](#note-76)),
which `large-v3-turbo` needs on its own, and past it WSL lends system memory and slows the GPU's every user; the CUDA
libraries would also add some 1.3 GB of wheels to the image. A sound-alike the model still writes ("BLM이나 SGLang" for vLLM, "지하어
PC" for gRPC) is for the engine reading the question to set right from its context; that needs the local model to measure,
and is left for that.

### <a id="note-130"></a>130. Following the changing screen on several monitors

The capture program reads the monitor chosen in the panel, and a problem that comes up on another monitor is never read:
the choice has to be made again by hand, or **All monitors** taken, which reads them as one wide picture and shrinks
everything on it. **Follow the changing screen** (**Capture**, off by default: most people set one monitor and keep it)
has the program look at the other monitors too, read the one where a new screen settled, and come back to the chosen one
the same way.

What counts as a new screen had to be measured. The program's own mark, a signature change of 0.1 (what it sends on),
would take every notification and chat line on another monitor. Over the whole screen the signature does not tell those
from a new screen either: on the bench's 29 rendered screens at 1920x1080 and 3840x2160, a notification of the size
Windows draws changed it by up to 0.87 (0.58 and 0.84 in the middle at the two sizes), and the next problem on the same
site by 0.17 to 1.31, about 0.9 in the middle. Where the change is tells them apart: a notification reached 14% of the
signature's rows at the most, three chat lines 16%, five lines typed 12%, where the next slide reached 30% or more and
the next problem 34% in the middle. A chat that takes a message moves its whole pane up by that message, a change of 1.2
to 5.6 over 70% to 95% of the rows. The program's scroll reading finds that move, but between two looks seconds apart it
also found one between 140 to 142 of 383 pairs of unrelated pages, two of their bands lining up by chance. Asking two
thirds of the bands that changed to agree tells them apart: 5 of 8 at the most for unrelated pages, two thirds or more
for a chat's pane in 71 of 72 at the three sizes below.

So a new screen is a change of 0.5 or more over the whole screen (the server's mark of a new problem,
`SIDENOTE_CHANGE_THRESHOLD`), by as much over a fifth of its rows, that is not the same content moved; it has settled
once the two looks after the last one that moved each come no further than 0.1 from the one before (three looks in all,
about 3 s). On the same cases at 1920x1080, 3840x2160 and 1440x2560, another
site is a new screen in 372 or 373 of 383 pairs, the next problem on the same site in 19 or 20 of 23 and the next slide
in 11 of 11 (7 of 11 for a 16:9 slide on the upright monitor). No notification coming or going, chat message, typing or
clock change is one, but for two messages at once in a narrow chat window on the upright monitor (1 of 4). A slide of a
title alone is missed. A video of a face moving slowly, a quarter of a landscape screen wide, changed by 0.13 or more
from one look to the next, so it never settles; on the upright monitor that box is small enough to count as still, and
too small to be a new screen.

The reading moves to the monitor where the newest new screen settled since the last move, unless one settled on the
monitor read after that change began (somebody is working there), and 10 s after the last move at the earliest, unless a
window of **Skip windows** shows on the monitor read, where there is nothing to read and so nothing to stay for. The
chosen monitor is one of the others once the reading has moved, and it comes back the same way. A scrolled problem
being joined holds the reading where it is, joined by the program's own move or by **Join scrolled screens**. Off, with one monitor, or with **All monitors**, the chosen monitor is read
at once, and the panel greys the row out with the reason, counting the monitors the **Monitor** row offers. The rules
are a class of their own (`ScreenFollow`), fed signatures and times.

Nothing of a monitor not read leaves the program. One that shows a window of **Skip windows** is not looked at, and a
look is let go when one came up while it was grabbed. While one shows on the monitor read, nothing of that monitor is
grabbed either, and the others are still looked at: a new screen that settles on one of them, the chosen one too, takes
the reading there. Following that stopped at the skip would hold the reading, and with it the capture, on a monitor that
cannot be read for as long as the window stays. This tool's panel is painted over before the signature is taken,
so an answer written there is no new screen; that takes the window list that finds the panel, which the program reads on
Windows and macOS. Elsewhere (Linux) an answer streaming into the panel on another monitor would be a new screen to move
to, the panel read as the problem, so the program does not follow there and says so (`follow_ok`), and the panel greys
the switch out with the reason. The program
tells the server the monitor it reads (`following` in caps, `null` for the chosen one), which the capture card shows
("2번 1440x2560 · 따라감"), and a drawn region is cleared when that changes, as when another monitor is chosen: it is a part
of the screen it was drawn on.

Each other monitor is grabbed every 1.5 s, and every monitor is read for it shrunk by whole steps to about 1280 pixels
on its longer side, straight off the grabbed bytes (`follow_reading`): the signature and the row profile need no more,
and turning a 4K grab into an image at full size first, as a look at the monitor read does, cost more than the grab.
The figures above are read that way. On the test PC a look at its 1440x2560 monitor took 26 ms of CPU, 15 ms of it the
grab, about 1 s a minute, and a look at its 3840x2160 one about 40 ms, 34 ms the grab, about 1.6 s a minute; read at
full size they took 51 and 98 ms. The program's screen loop on the two monitors, a minute at a time with other work
running on the PC, used 12.9 to 18.4 s of CPU a minute with following off and 14.5 to 17.4 with it on, so the looks are
within what the program's own polls vary by.

Left out: following the window in front or the pointer, which would not follow a presentation on the other monitor while
notes are typed on this one, the case this is for; and telling a new screen by its words, which would take the local
model on every look. A screen that redraws as a whole by itself (a dashboard turning its pages, a terminal program that
redraws) is a new screen by every reading here: on the test PC, in four minutes of measuring, something on the upright
monitor changed over half its rows twice with nothing in it moved, and following went there, as it would for a slide.

`tests/monitor_follow.py` checks the rules, the screen loop on two made-up monitors and the server's half, and fails all
22 of its checks on the code before (the parts it needs are missing there); the row and the card in
`tests/panel_capture.py` fail 11 of 13 there, the other two being its checks for page errors.

### <a id="note-131"></a>131. Extra terms picked from a job posting or a resume

**Extra terms** ([note 129](#note-129)) gives speech recognition the person's own words in front of the built-in lists,
and they had to be typed one by one, by someone who cannot know which words a recognizer gets wrong. The words an
interview is about are written down already, in the job posting, the resume and the notes. On the speech bench of note
129 (its spoken interview questions through a meeting app's codec, `small`, the 44 Korean sentences of one voice), the
bench's own terms given as Extra terms in front of the built-in lists of the time, those before note 129's, cut the
character errors from 6.1% to 4.6% and raised the terms written right from 78% to 81%. Today's lists hold 55 of the bench's
130 Korean terms where those held 29, and alone reach 4.5% and 85% on that voice (note 129): what Extra terms add now is
the words no built-in list holds, the products and names of one posting.

**Pick from text**, under the box in the Speech section, opens an area in the row: a text is pasted, and **Find terms**
asks the server for its technical terms (`terms_find`, or `POST /api/v1/speech/terms`). They come back as keys, the most
frequent first, then the first to appear, at most 60, in three groups: new ones, pressed in; those the built-in lists
speech recognition is given now hold, not pressed; and those Extra terms holds, shown pressed and not to be pressed again.
**Add to Extra terms** puts the pressed ones after the box's words with the box's own setting message. The box never
goes past its 50 words: the terms with no room are not pressed, the keys left cannot be pressed until one comes out, and
the line under them says the box is full and how many were left out.

A term is found by how it is written, in an English text and a Korean one alike: a capital inside it (LangGraph, gRPC),
all capitals of 2 to 10 letters (AWS, HPA), letters with digits (K8s, H100), a mark inside or at its end (C++, .NET,
CI/CD, TensorRT-LLM, Node.js), a capitalized word inside a sentence, in a list or beside Korean (Kafka), and in Korean
text a lowercase word too (pandas, kubectl), as Korean writes names in Latin letters and little else. A capital at the
head of a sentence or a line, or after another capital (a title, a person's name), says nothing and is no term. Two words
are one name when the second is never written without the first: a technical shape and a word (GitHub Actions), two
capitalized words standing as a name does (Apache Kafka, Spring Boot), or a word and an abbreviation of one or two letters
(Argo CD); two technical shapes stay two terms (AWS EKS). A stoplist of some 600 words leaves out the words of any English
sentence, what every posting and resume says (Team, Experience, Developed, Required, Korea, Seoul), a posting's culture and
perks, which Korean postings write in English too (Remote First, Culture Fit, Flexible Hours), the first verbs of a
resume's lines and the generic words of every technical posting (Cloud, Server, Data). Numbers, years, numbers with units
(16GB, 100ms), versions, e-mail and web addresses and domains go too; a name shaped like a domain stays (Node.js, ASP.NET).
The same word in other capitals is one term, written the way it is written most often; an abbreviation's plural is the
abbreviation (APIs). On the 56 questions of note 129's bench, written for it, every name they write in Latin letters is
found, four in a shorter form (GPU for GPUs, KV for KV cache, REST and API, PD for PD disaggregation), and nothing that is
no term; the everyday words of its English questions (salary, workflow, latency) are not taken, as no lowercase word of
an English text is.

The words the built-in lists hold are shown apart, not pressed, rather than left out. A posting's most frequent words are
often among them (Kubernetes, Kafka), and missing from the keys they read as words the search missed; pressed in they would
take places of the 50 for words the lists give already, and note 129 found that more words is not better: the 140 terms of
the whole bench, cut to fit, wrote fewer terms right than the lists made for them. One pressed in all the same goes in
front of the list, which a cut to the 223 tokens Whisper keeps takes from first.

The text is read and let go. The reply goes to the panel that asked alone, never to the other panels or the readers of
`/api/v1/events`; no log line, event or file holds the text or the terms found in it, and those added to Extra terms are
kept as words typed there are; the panel holds the text while the area is open, and drops it once the terms are added, as
the area closes and as the sheet does. A text holds at most 64 KB of UTF-8, some
21,000 Korean characters or 65,000 English ones: the panel says so beside **Find terms** and sends nothing longer, since a
message past the socket's own 2 MB would close it, and the server answers a longer one with the same words (`413` from
the route). An e-mail address looked for from each letter of a long run of letters read the rest of the run each time,
and 16 KB of letters took 0.4 s, 64 KB seconds; it is looked for from the head of a run only, and 64 KB of each made-up
text, a run of letters among them, is read in 0.11 s or less, in a thread off the server's loop.

Left out: a dictionary of products, which would date as the built-in lists do while the shapes find today's names
unaided; a lowercase word in an English text, as often an ordinary word as a name; and words in Hangul, which the Korean
list keeps for itself. A company or a school named inside a sentence can come up as a term, and is left out with its key.
`tests/speech_terms.py` checks the finding on made-up postings and resumes, `tests/api_check.py` the route and that nothing
of the text reaches a panel, a reader of events, a log line or a file, and `tests/panel_terms.py` the area. Each of their
new checks fails on the code before; the four that look for the text where it must not be fail on a server made to write
it to the log, to an event and to every panel, and the timing of a long text fails with the address looked for from each
letter (6.9 s).

### <a id="note-132"></a>132. An answer is marked right or wrong, and the report counts how often each engine is

Nothing said how often the answers were right. The report counted answers, their times and their cost, and the star
keeps an answer without saying whether it was right. Now a finished answer's head has **Right** and **Wrong**, the tick a
copy key wears once it worked and the cross of the settings sheet's close key, just before the star, so the star, **Copy
all** and **Delete** keep their places from the end of the row. The one pressed stays pressed in, its mark in the colour
of what worked or of what failed; pressed again it takes the mark off, and the other one changes it. As with the star, the
panel draws nothing until the server says it kept the mark, and then every panel open shows it. The mark is a column of
the answer's row in `history.sqlite` (`verdict`: `right`, `wrong`, or empty), added once to an older file, so a reload and
a reconnect bring it back, a row written again keeps it, and a delete and its **Undo** keep it. An answer being written, an
error, a stopped one and one **Practice** keeps back have no keys: an answer not seen is not judged, and a mark given to it
on another panel shows once it is opened. A program marks one with `PUT /api/v1/answers/{seq}/verdict`.

Each mark writes a `verdict` event with the answer's engine, model, type and how it came, so `./sidenote report` counts the
marks from the event log alone, as it counts everything else, and with the server down too. An answer marked more than
once counts once, as its last mark, on the day that mark was given; one whose mark was taken off is written `none` and
counts as not judged. The period's summary says how many answers were judged and how many were right, all of them and by
engine on one line, then by screen or speech and by type, and each day has a right/judged column. The event names the
answer's kind `type`, as `analysis_done` does.

On a phone the head held the kind, the time and four keys on one line, with 21 px to spare in English (Algorithm, 04:42 AM)
and 42 in Korean at 390 px; two more keys of 28 px took it to two lines. Three ways were drawn at 390 and 360 px in both
themes. Keys of 26 px left 1 px in English. Right and Wrong joined into one key of two narrow halves made the row's keys two
sizes, which the layout audit holds against. Keys of 24 px were taken, the smallest target WCAG 2.2 asks for and the audit's
floor for these keys. A sweep of the heads from 340 to 1100 px in both languages against the panel before (the newest
answer's, a folded one's, an open one's, an older day's, a spoken problem's and a scrolled one's) found more: from 421 to 516
px, above the 420 px the phone's rules stopped at, six keys took two lines beside today's date, and from 370 to 376 px (an
iPhone SE's 375) English was 2 px short. Now up to 540 px, where six keys of 28 px first fit beside an older day's date, today's
date goes as it went below 420 px, and so do the kind's own margin and 2 px each side of its word, the time's calendar mark,
and the keys' gaps down to 3 px. The sweep then finds no head whose keys leave the date's line where they kept it, but a
spoken problem's at 340 px in English; English heads at 368 px and from 422 to 446 px, on two lines before, now take one.

In the wide layout, how a problem came (heard by voice, gathered by scrolling) now takes the room the keys leave and wraps its
words there. From 1002 to 1064 px in English a spoken problem's two keys more put its keys on a line of their own; now its
words take two lines beside them, the head 44 px tall where it was 28, and its keys stay on the date's line, as a scrolled
problem's and a folded spoken one's do now where theirs went under their words before. At 1366 and 1920 px nothing moved but
the two keys coming in.

Left out: a choice of the contents by mark, a mark on a follow-up (a turn of its answer's row, with no key of its own),
and the report by model, which the events carry for later. `tests/history_verdict.py` and `tests/panel_verdict.py` fail all
40 and all 43 of their checks on the code before, and so do the 10 new checks of `tests/report_period.py` and the 10 of
`tests/api_check.py`.

### <a id="note-133"></a>133. Maintenance: what the commands tell, in the panel

How the parts stood, what had failed, which models the local server held and a copy of the history were the launcher's
alone: `./sidenote doctor`, `status`, `events --errors`, `logs`, `llm list` and `rm`, `backup`. The panel showed a card a
part and said nothing of the disk, the speech model that did not load, the errors of the last day or the models it did
not use, and someone on the panel had to go to a terminal for each.

**Maintenance** in the gear menu has them in the settings sheet's form, a section a tab:

- **Checks**: one row a part, in the setup guide's order, worked out by the server from what it already holds (the
  engines' and the capture program's state, the speech model, the release check) and from two things it reads for it,
  the free space of the data folder's disk and the failures of the last day in the events. Each says how it stands,
  what was found and what to do: a command with **Copy**, or a key to the section where the fix is. The words are the
  server's, so `GET /api/v1/check` reads what the panel shows. A part switched off on purpose is no fault, and a part
  not known yet is waiting, not wrong. The disk turns to a warning under 5 GB free and a fault under 1 GB: a speech
  model is 1.6 GB, and the history's next writes and a model download fail on a full disk.
- **Report**: what `./sidenote report` counts, for today, 7 or 30 days. `report_data` in server/report.py gives the
  command's `--json` and `GET /api/v1/report` the same numbers, the events read once for the days and the whole period
  (they were read twice). The first tokens come as well with the engine and the way in as keys, so the panel names the
  agent by its name, as the marks name it; a cancel's reason comes in the server's words (`names`). The days are a
  table of five columns, the date, the answers, the right of the marked, the median response and the spend, which
  stays inside a phone's width in English; the rest of a day's numbers are the terminal's, which has the room.
- **Log**: the latest events, the failures first as `./sidenote events --errors` picks them, and the last 200 lines of
  the server's log. Both are read from the end of their files, a block at a time and across a rotated file, so a long
  events.jsonl costs a request no more than its last lines.
- **Models**: Ollama's models with their sizes, which this server answers with, and which are on the GPU; **Remove**
  asks twice. The ones the panel downloads and the server lacks have the local card's **Download** and its bar.
- **Backup**: **Download** saves the file `./sidenote backup` writes, made by the server through SQLite's own backup
  of the file it holds open, with **Recently deleted** left out and the copy rebuilt so none of those answers is left in
  its pages. `./sidenote restore` takes it, and takes a backup made by the launcher; one made here is the same file.

Left out, and why: putting a backup back. It replaces the history under the server that has it open, with its settings,
its switches and the problems it remembered across a restart; the launcher stops the server for the swap, keeps what
was there in a before-restore folder and starts it again (`cmd_restore`), and the panel, served by that server, can do
none of that. The sheet gives the command, and under the app the data folder the files go into. The checks of the host
itself (Docker's version, the GPU's toolkit) stay `./sidenote doctor`'s: the server in its container cannot see them.

The screen's check reads no fault into a still screen: the capture program sends a screen when a change settles and
none while nothing changes, so a minute without one says nothing. It warns when a program connected for a minute has
sent none since it connected (its first comes in seconds), and waits while a window of **Skip windows** holds the
screen back. A backup goes out in blocks from its file, which is removed after the last or when the download stops
first; a backup a stopped server was making is removed as the next one starts, so no copy of the history, with its
deleted answers, stays in the log folder. `tests/maintenance_check.py` checks the server's side and
`tests/panel_maint.py` the sheet; on the code before, the first stops at its import of `server.maintenance` and the
second finds no **Maintenance** in the menu.

### <a id="note-134"></a>134. The blue pen for what is chosen

Classic kept its frame graphite and white ([note 95](#note-95)), and a settings sheet read in one grey: a pressed
choice differed from the others by a darker well and bold words, the open tab by a grey band, and the keyboard's ring
was the ink. The blue pen, already the classic notebook's for short answers and algorithms, now marks what is chosen in
the frame, faintly. A pressed choice (in the settings, the gear menu, Maintenance, Pick from text's terms) is drawn in
its tint with its line round it and its words in it, the well kept; the open tab of a sheet and the open step of the
setup guide have the tint and a short stroke of the pen down the tab's inner edge; the keyboard's ring is the pen; and
one key on a sheet that takes it forward (the setup guide's Next, Add to Extra terms, Download a backup) is outlined in
it over its tint, the other keys staying graphite. The tint is 8% of the pen over the sheet in the light theme and 15%
in the dark, its line 45% and 55%; the words on it measure 5.9:1 in both, and 5.1:1 at the least, on the gear menu's
dark glass. The cloud agent's name on an answer's foot takes the same pen, as the user guide's diagrams draw it. Red for
off is the screen and sound switches' alone, as note 95 has it, so that one turned off is not forgotten; a switch at
rest (the agent's, a setting off by default such as Follow the changing screen) is the grey well, where red read as a
fault in every settings sheet. The gear menu's Maintenance had no mark of its own, and its square showed filled in: it
has a wrench, drawn as the others are, and `tests/panel_maint.py` checks every item of the menu has its mark.

### <a id="note-135"></a>135. A first pass still writing its answer goes on past its limit

Without the agent to take a problem, the first pass has 45 s (`local_fast_timeout`), and one that ran out was counted as
a busy GPU: the smaller model was put on the GPU and the problem handed to the thinking pass. The limit is for a pass that
brings nothing. One that answers the problem itself (an essay with `ROUTE: fast`) writes for longer where the GPU is
slow: on the test PC, with the desktop holding 3.5 GB of the card, the 26b wrote at about 46 tokens a second, and the
first spoken essay question of a sitting was still being written at 45 s. Cut there, it was thought again from the
start by the e4b, loaded in the 26b's place (145 s in all), and the 26b was loaded again for the next question.

Now a first pass that is writing its answer onto the card at the limit goes on to its end, up to `local_timeout`, while
it writes at no less than half the rate GpuPace calls busy for that model (at any rate before one is known): finishing
is sooner than starting again on the other model, and under half of that rate an answer of a usual length would not be
done by `local_timeout`. Its rate is measured when it ends, as any answer's is, so a slow one still puts the smaller
model in for the next problems. One under half the busy rate, one with nothing on the card yet, and one the agent can
take are cut at the limit as before. The event log says `local_writes_on`, with the rate. Sixteen spoken questions
after that first one, on the same sitting, were all answered by the 26b with no model loaded in between.

The same limit met by a model just loaded, with no agent and nothing at all from it, is its first silence, as
[note 127](#note-127) has it with the agent: the screen goes to the thinking pass on the same model, the GPU is not
counted busy (`local_cold` in the event log), and the model is warm from then on, so its next silence counts. Measured
with no agent on the test PC, the first screen a newly created container served took 42 of these 45 s, the load outside
them: its first request builds the runtime's kernels. On a slower card or a 4K screen it would have run out, and the
smaller model would have been loaded in the larger one's place at the first screen of a sitting.

### <a id="note-136"></a>136. The speech model stays on the processor

Measured on the test PC's card (24 GB, 23.0 of it shown under WSL) with the bench's 88 Korean sentences in call quality:
large-v3-turbo on the GPU wrote a sentence in 0.47 s with `int8_float16` (1.7 GB of the card) and 0.46 s with `float16`
(2.7 GB); on the processor, as the server runs it (int8, 4 threads), the same reading took 12.3 s, and the server itself,
where the live line's model tells the language, wrote a spoken question down 7.7 s (median) after it was said. The words
were as good: with the same lists, the GPU's readings differed from the processor's on 5 sentences, each in writing a
term in Latin letters or in Hangul (Helm or 헬름, Paged Attention or 페이즈드 어텐션), and held 233 of the 260 terms
against 232.

Beside the 26b, which is what the default setup puts on such a card, there is no room for it. With the 26b loaded and
the speech model kept on the GPU reading a sentence every 4 s, the 26b's generation went from 68 to 74 tokens a second
to 21, 13 and then 6 over three requests, the card staying at 22.5 GB while WSL moved what did not fit to the PC's
memory, and one sentence took 76 s. So the speech model stays on the processor. Where the card does have room beside
the local model (a smaller model, a larger card, the agent alone) the GPU would write each spoken question down several
seconds sooner; that needs the server's container on the GPU, the CUDA libraries in its image (2.1 GB as pip installs
them), and the choice made again whenever the local model changes. It is not done.

### <a id="note-137"></a>137. Terms the speech model mishears are put right by the reading as it is

The speech model writes some terms as other words that sound alike (vLLM as `BLM`, gRPC as `지하어 PC`). Before a spoken
question is solved, the local model reads out of what was heard the question alone (`EXTRACT_SPEECH`), and it was to be
measured whether giving that reading the speech model's list of terms helps. On the 26b, with what large-v3-turbo wrote
for the bench's 88 spoken questions, the 81 sentences of HiKE and 12 things said that ask nothing, three ways: the
reading as it is (A), the list put before what was heard (B), and the list with a line saying to correct to it (C).
A already wrote `vLLM`, `gRPC`, `Dify` and `n8n` where the speech model had not, 14 terms in all, and lost 4. B brought
back 15 and lost 5, C 13 and 5: B wrote `TensorRT-LLM` once where A kept `CancerRT-LLM`, C turned `vLLM` into `LLM`
once, and both read the two readings of a question ending in `하셨던 거죠?` as asking nothing, which A had kept. What
asks nothing was read as a question once in A and B and never in C, and HiKE's readings stayed as they were but for 3.
The reading stays as it is.

### <a id="note-138"></a>138. The release's files are the server's and the capture program's, each for its system

A release had the app for three systems, the capture program as Python and the Helm chart, under names that said neither
which part a file was nor, for the app, which release (`Sidenote-windows-x64.zip`, `sidenote-capture-0.10.1.zip`,
`sidenote-0.10.1.tgz`). Now each is named for its part, the release and the system, every letter lowercase:

| Part | Files |
|:---|:---|
| The server (the app: the server, its panel and this PC's capture program) | `sidenote-server-<version>-windows-x64.zip`, `-macos-arm64.zip`, `-linux-x64.zip`, and `sidenote-server-<version>-helm-chart.tgz` |
| The capture program alone | `sidenote-capture-<version>-windows-x64.zip`, `-macos-arm64.zip`, `-linux-x64.zip`, and `sidenote_capture-<version>-py3-none-any.whl` |
| Both | `sidenote-<version>-sha256sums.txt` |

0.11.0 wrote the names with capitals where a word has them (`Sidenote-Server-0.11.0-macOS-arm64.zip`); from 0.11.1 they
are lowercase, since a name with both cases is one more thing to get right when it is typed, and on Linux a wrong case is
another file. The capture program's Python source was `-Python.zip` in 0.11.0, which read as a build for Python itself, and
`-python-any-os.zip` in 0.11.1: a zip of its files, unpacked, its packages installed by hand and `capture.py` started.
From 0.11.2 it is a wheel, the format pip installs: `pip install` with its address installs the packages it needs with
it and gives it a `sidenote-capture` command, and its name is the format's own (an underscore, and `py3-none-any` for
any Python 3 on any system). `.github/capture_wheel.py` writes it with the standard library alone, so it builds the
same with no build tools and no network, and `tests/version_check.py` builds one, installs it with pip and starts it.

The capture program alone used to be Python only, the same file for every system, so it had no system in its name and
needed Python 3.10 and its packages on the PC with the screen. It is now also built for each system as the app is, by
`desktop/build.py` after the app, from `desktop/capture_main.py`, which runs `client/capture.py` as it is and stands in
for `python -c` (its tray menu on Windows). The modules the program imports are named to PyInstaller from its own
source, since its entry imports almost nothing. Zipped, it is 30 MB for Windows, 18 MB for macOS and 53 MB for Linux,
where the app is 106, 73 and 208 MB. On macOS it is a bundle of its own (`io.github.kanggu12.sidenote.capture`), which macOS asks for
Screen Recording as a program of its own. The Python one stays, for the systems with no build (an Intel Mac, Windows or
Linux on ARM). The README downloads the server by name, so its links name the release (version_check fails when one of
the guides names another).

Building the capture program alone showed what the app's check had missed on Linux: the speaker sound's library reads
its C declarations from a file beside it as it is imported, PyInstaller loads the library's own hook for that file by
importing the package, which on Linux connects to a sound server a build machine lacks, and the hook was dropped. The
Linux app of 0.10.2 had no `pulseaudio.py.h`, where the Windows and Mac ones had theirs, and its capture program never
heard the speakers. The file is now collected by name on every system, and both checks look for it: the app's check only
looks the capture program's packages up off Windows (importing them connects to the display and the sound server), and
a package found is not a package that imports.

### <a id="note-139"></a>139. The code's language when nothing says which

The models chose the language of a code answer themselves. A code editor on the screen decided it: the local model
answered a C++ template in C++ (6 of 6 times on two screens), and the agent, given the problem part alone, is told the
editor's language ([note 50](#note-50)). With nothing to go by, both wrote Python: Claude Code on all ten problem parts
sent without the language, and the 26b on all eight of the measurement below where it did not take the rule. Someone who
practises in Java got Python for every problem asked aloud or cut out alone, and had no setting to ask for another.

**Default code language**, first in the **Code** section, is the language for that case. It is Python unless changed,
the language the models chose by themselves, or Java, C++, JavaScript, TypeScript, Kotlin, Go or C, the languages the
example check runs; Bash is left out, as no algorithm is asked for in it. A saved value the list does not hold is read
as Python.

Where the line goes decided whether the model followed it. Measured with the 26b on the problem part of two coding
screens (no editor, nothing naming a language), Java or C++ chosen, the answer's language being its first code fence's:
as a rule among the system prompt's rules for code it was followed 0 times in 4, at the very end of the system prompt 0
in 4, as the same rule at the end of the request 2 in 4, and as a line saying this answer's code is in that language, at
the end of the request, 8 in 8 with Korean answers and 8 in 8 with English ones. Said that way, it also won over
everything else: on screens whose editor held a C++, Java or Kotlin template, Python chosen, the answer was Python 3
times in 3, and a problem asked aloud "in Python" or "in Java" got the chosen language 2 times in 2. A line that named
the editor and the words as exceptions changed none of that. The same choice said as the language to use unless the
screen or the words show another was followed 16 times in 16 with nothing naming one, and also won over a language the
problem's own text set, 4 times in 4.

So the line goes only where nothing names a language, and the pipeline looks first (`Pipeline._code_line`, the line
itself `analyzer.code_language_line`). Only a coding or algorithm problem gets it; an SQL query or a command is not this
setting's, and a problem whose kind is not known gets the form that leaves the screen and the words first. A language
named in the words asked or heard (`analyzer.named_language`: "파이썬으로", "씨 플러스 플러스로", "in Java", "C++로 구현"; one name
only, a comparison names none) leaves it out, and words asked alone get it as the answer's language. For a screen, this
PC's model first reads the language of an editor, of code shown or of the problem's own text (`EXTRACT_EDITOR`, about
1.1 s, at most `EDITOR_WAIT`), once per screen, the same reading the agent's editor note takes ([note 50](#note-50));
one found leaves the line out. The sentence for the problem's text is new: without it two problems that set their
language in their text read as none, and the line put the setting over the text 4 times in 4, where with no line they
were answered in the text's language 4 times in 4; with it both are named, and the 53 known screens read as before. A
screen read as none gets the form that leaves the screen and the words first, as an agent given the whole screen does,
which sees any editor itself. When the reading gives no answer in time, an agent sent part of the screen gets that form
too, and this PC's model gets none and goes by the screen it sees, as before the setting. The first pass, which does not
know the kind yet and seldom writes code, gets no line, nor does a single pass with no thinking on a screen, the verify
mode's check, whose answer is in its language already, or a follow-up, which goes on in the language of the answer it
follows. **Confirm before sending** shows the line with the problem text. The system prompts do not change with the
setting, so the API agent's cached prompt stays the same, and the language's name stands in brackets, `[코드 언어: Java]`,
so no Korean particle has to agree with it.

Measured with all of it and the 26b, the answer's language being its first code fence's: with nothing naming a language,
the chosen one 20 times in 20 (Python, Java, C++ and Go, with Korean and English answers); with a C++, Java, Kotlin, Go
or JavaScript template in the editor, its language 12 times in 12, Python or Java chosen; with the language set in the
problem's text, that one 4 times in 4, Python or Go chosen; asked aloud, the language said 2 times in 2, and the chosen
one 2 times in 2 when none was said. The agent was not measured again: when [note 50](#note-50) was measured, Claude
Code wrote the language its request named on all ten screens (the problem part, the editor's language named in the
request).

### <a id="note-140"></a>140. When the GPU under this PC's model fails, the agent answers

Once, the GPU under the local model (an RTX 4090 with ECC on) gave an error in its memory it could not correct.
Its driver marked the row for remapping and asked for the GPU to be reset (its recovery action, "Drain and Reset"), and
until it was, every load of the model failed in about 2 s: the model's server answered HTTP 500, "llama-server process
has terminated: CUDA error: uncorrectable ECC error encountered". The server still counted the model usable, as its
server answered. So every problem of the sitting tried the model first; its first pass broke off and handed the problem
to the agent, as it should; then the agent's request asked the same model to read the question out of what was heard,
which failed, and that failure was taken as the agent's; then the model was tried for the answer and failed again. 76
problems ended in an error that day with the agent signed in, each after four loads of the broken model.

The rule now: while either engine can answer, the problem is answered. The model's server's error is read for the GPU
failing (`analyzer.gpu_fault`: an uncorrectable memory error, a CUDA error, the runner gone; a GPU short of memory is
busy, not broken), and the load says it at once instead of as a time limit. Found by a request, it keeps the model
unused for three minutes (`LOCAL_FAULT_HOLD`), after which the next problem tries it again. The llm container also reads
the driver's recovery action with the GPU's other figures (`gpu_recovery_action`, where the driver knows the field), and
while it asks for anything, the model stays unused (`app.local_fault`), from the server's start on. Unused, it is not
usable for the pipeline, so the agent answers every problem as it does with no local model; the problem that found the
fault goes to the agent too, whatever the mode, its request made as with no local model (no reading out by the broken
model), and a reading out that fails on its own sends the problem the same way. When the agent fails as well, the
analysis ends saying both rather than trying the model again. The agent switched off is still off: then nothing answers,
and the card's hint is the GPU's.

Everything that shows the model's state says what it is: the model's card shows **GPU error**, with the fix (restarting
the PC resets the GPU) and who answers meanwhile, and the band, **Maintenance**'s checks (the model's row and the GPU's,
which says its driver asks for a reset) and `./sidenote status` say the same, with no command, none of the server's
helping; before, they said the model's server did not respond and gave `./sidenote doctor` or `./sidenote up`. The other
direction was already so: the agent declining, failing, at its limit or signed out leaves the problem to this PC's model
(`local_on_decline` and `local_fallback`, both on by default). Checked against the day's own answer from the model's
server (tests/local_fallback.py): before, a spoken problem ended in that error, with the agent's failure reported as the
model's and the broken model loaded 4 times and asked 3 times; now the agent answers it, and the model is loaded once.

### <a id="note-141"></a>141. Why the other engine answered, on the answer's card

When the agent declined, failed or was not sent a problem and this PC's model answered it, or the other way round, the
panel said so once, in a notice that passed in a few seconds, and the reason it gave for a failure was "error" unless it
was a limit, a sign-in or a timeout. The card itself named only the engine that answered, so an answer read later gave
no sign the other had been asked, or why it did not answer. The server already kept what happened with the answer
(`stages`), which the panel did not read.

Now the reason is kept with the answer and drawn on its card, under the line of who answered: that the agent declined,
or gave no answer at all; what failed when it failed, as its kind where it has one (a usage limit, a sign-in rejected,
no answer in time, the GPU) and as the error's own first words where it has none (a server's JSON reduced to its
message, `pipeline.failure_briefly`); why the problem was not sent; what failed of this PC's model; then which engine
solved it. A refusal is said as a refusal and no more: the agent's own words on why ("it looks like an exam in
progress") are not the card's to repeat. The line stays through a reload, as the history keeps `stages` with the answer.
An answer with no reason kept (one kept before 0.12.2, or held back by the spending brake, whose band said why at the
time) says what happened and leaves the reason out: "failed: Error" told nothing the word failed did not.

### <a id="note-142"></a>142. What the owner's own use asked of a spoken sitting

A sitting of spoken questions, with the screen off and the agent at its weekly limit, showed where the time and the
answers went, and each of these is fixed where it went.

- **Continue loads the model.** The first question after Continue waited out the whole load (51 s for the 26b, 56 s for
  the e4b), and a Pause pressed between two Continues had stopped a load already under way. Continue now loads this PC's
  model as Load to GPU does, when it is not on the GPU and something can start an analysis; a pause still stops a load,
  but not one a Continue after it started (`app.warm_on_resume`, the worker reading `STATE.paused`).
- **A spoken problem being worked out is let finish.** A thinking pass writes no answer words for 20 to 80 s, and in that
  time any later run of speech replaced it, as the longer version of the same problem would (note 106): a question went
  unanswered after 31 s for a few words after it that had nothing to solve. Only the same run read on, whose words carry
  the running one's, replaces it now; another run waits its turn, as one behind an answer being written does.
- **A follow-up is answered while either engine can.** One about the agent's answer ended in an error, or showed the
  agent's refusal, with this PC's model on and never asked; and one about a spoken question this PC's model answered
  went with no question in it, nothing of a screen going either. Both are answered as a problem is (note 140).
- **The meters end a rest on the plan's limit.** The rest came from the agent's own "resets Nov 26" and stood for days
  beside meters that showed the week 10% used. Meters with room in every window end it; a limit that comes back after
  that keeps its rest to its own time (`Spend.meters_doubted`), or every reading would send one more question to a
  limit the meters cannot see.
- **The large model stays for a hold nearly over.** After one busy verdict it was taken off the GPU with 10 s of a 30 s
  hold left and loaded again for the next question (11.6 s); it is given back only with at least the wait itself left.
- **Thinking answers are counted over their whole time.** Their reasoning comes before the first word shown, as the
  agent's does, and over the time after that word the card read 236 tokens/s for answers written at 31 to 100.

What it did not change: the thinking pass on spoken explanations. It is most of those answers' time (20 to 40 s, where
the same model without it answered others in 6 s), so the sitting's 16 spoken questions were asked again on the 26b, as
the pipeline asks them (the first pass, then the answering pass on its conversation), with the thinking pass and
without it. The first pass answered 8 of them by itself in 4 to 8 s and found nothing in 3. Of the 5 it sent on,
without thinking the first word came in 1 to 3.5 s and the answer ended in 10 to 12 s, against 10 to 19 s and 19 to 27 s
with it, and the answers read alike where both came (the thinking one's answer line a little more exact). But one of
the 5, a question on keeping an infrastructure design open to what comes later, ended as nothing to solve without
thinking, and was answered with it. A question lost in a live interview costs more than 10 s of waiting, so the
thinking pass stays (by the harm of each case, not the average: the first pass's own quick answers already take half).

### <a id="note-143"></a>143. The speech model is a service of its own

Three things the speech model did to the server it ran in:

- **Its threads and a fork.** The decoder runs native threads in the process that holds it, and a fork from that process
  while they ran wedged the server for 95 minutes (`server/forksafe.py`), so every decode and every start of an agent's
  CLI took a lock around the other.
- **Its memory and CPU.** Its two models take about 1.8 GB of the server's 8 GB, and loading another one (**Speech
  model** in the panel) took the server's CPU while answers were being written.
- **Its end.** Out of memory, or a model that would not load, took the server with it, and every panel and the answer
  being written.

So it runs as a program of its own: `server/speech_service.py`, in the server's image (`SIDENOTE_ROLE=speech`), with
`GET /health`, `POST /load`, `POST /segments`, `POST /transcribe`, `PUT /language` and `PUT /hints`
([ARCHITECTURE.md](ARCHITECTURE.md#speech-service)). The server asks it through `RemoteTranscriber`, the in-process
model's own calls over HTTP, from the same threads of the speech loop. Under compose it is the `speech` service: no port
on the PC, 6 CPUs and 5 GB of its own (`SIDENOTE_SPEECH_CPUS`, `SIDENOTE_SPEECH_MEMORY`), started again inside its
container as the server is. In the chart it is a Deployment with a Service only the server's pods reach and a claim of
its own for the models. What the server does with what was heard stays in the server: the utterances, the questions, the
answers and what is kept. The service keeps nothing, and writes nothing heard to its log.

What its ends do now, measured with the two containers on the test PC (whisper `tiny`, a question synthesized and sent as
the capture program sends sound): the question came back written down on the panel through the service. The service
started again, with no model, answered the next call with 409; the server's client loaded its model there again, gave it
the language and the terms back, and the same question came through, with no restart of the server. A service that is
gone hears nothing for that call, with one line in the log a minute, and the speech loop goes on. A first load waits up
to 2 minutes for a service still starting beside the server. A model chosen while another loads is the one that stays:
the earlier load is answered 409 and dropped.

What it does not do, for one person's tool: no database server (the history stays SQLite in the server, one writer), no
message queue (the speech loop asks and waits, one decode at a time, as before), no discovery beyond compose's and the
cluster's own names, and one copy of each service. The desktop app keeps the model in its server's process
(`SIDENOTE_SPEECH_URL` empty), where a second program would add only another start. Every service of Sidenote's own
answers `GET /health` with `ok` and `service` (the server and the speech service with `version` too), so one probe reads
them all. The agent's CLI is the next one this would fit (it forks for every question, the same reason as the first
above); its login files, shared with the PC's own CLI under its lock, make it a larger move, and it waits.

### <a id="note-144"></a>144. A speech model is asked for, then followed

What a load held in one request did:

- **A long download.** The server stopped waiting after 30 minutes and put its choice back, and the service went on and
  put the model in use: the two ran different models.
- **A restart.** A service that started again while the panel's choice loaded lost it, and the client of the model in
  use, finding the service without a model, asked for its own back: taken as a later choice, it dropped the panel's. The
  server's first load, waiting for a service that was late, did the same to a choice made meanwhile, and took that for a
  saved model that could not be had.
- **Its memory.** Each model put in use left the memory of the one before it with the C library: twelve changes took the
  service from 1.4 GB to its 5 GB limit.

So `POST /load` says which model is wanted and answers at once (202), and one loader in the service loads the model asked
for last, beside the one in use. The server follows the load in `GET /health` (`wanted`, `loading`, `failed`, `error`),
asks again when the service started again meanwhile, and fails with the service's own reason. A client's model back in a
service found without one (`restore`), and the server's first load (`defer`), are taken only while no other model is
asked for. While no one speaks the server looks at the service every 10 seconds: one that does not answer is speech down
on the panel, in Maintenance and in `./sidenote status`, and one running another model than the server's gets the
server's again. After each change the memory of the model replaced goes back to the system (`malloc_trim`), and a model
the old one held under the same name, the live line's `small`, is shared: eight changes stayed at 1.2 GB where they had
reached 4.1 GB.

The server's first load gives way to a choice made while it waited; when that choice cannot be had, the setting goes back
to the saved model and the server loads it as its start does, where nothing loaded it and speech stayed off until the
server started again. A look that finds the service without the server's model loads it in a thread of its own, so the
look goes on saying what speech is while that load is followed. A chart's upgrade can meet either side at 0.14.1: an old
server asks with the model alone and is answered as that release's service answered, once the load is settled; an old
service, which loads in the request (no `wanted` in its health), is waited for as long as a load may take.

### <a id="note-147"></a>147. The Mac apps carry one signature from release to release

macOS keeps a permission for the program that was given it, and knows the program by what its signature asks of it. An app
signed by no one (ad hoc, as PyInstaller leaves it) is known by the hash of its code, which every build changes: after an
update Screen Recording looked on in System Settings and was off, and had to be taken out of the list and given again.
Signed with a certificate, it is known by its identifier and that certificate. Measured on CI's macOS 15 with two builds
of different code: the permission outlived the second build with the certificate, and was gone without it.

The certificate is the project's own, self-signed, since Apple's costs a yearly membership. It does not change what
Gatekeeper says of an app a browser downloaded; that takes Apple's certificate and a notarized build. It is kept as two
secrets of the repository, which only the desktop workflow reads (`.github/mac_identity.sh`), in a keychain that ends with
the run. A fork, or a pull request from one, has none and builds ad hoc, as before; a release of this repository's fails
without it. Losing it, or a new one, costs each user the permission once more.
