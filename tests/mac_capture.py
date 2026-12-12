"""What only a real Mac answers of the capture program (client/capture.py), run from a checkout with client/requirements.txt
installed, in a program that may record the screen (GitHub's macOS runners may):

  - the sound the Mac plays is heard with no driver: a tone goes in at its pitch, silence comes as silence, and the
    capture ends when it is asked to;
  - an input opened by name records: Core Audio refuses the block size the other systems are given;
  - a display that changes its size is noticed, and the next grab is of the new one;
  - whether the screen may be read, and whether it is locked, as macOS says it;
  - a private window of Chrome, Edge and Safari is told from an ordinary one, which their titles on a Mac do not say (where
    this program is allowed Accessibility, as it is on the runners).

    python tests/mac_capture.py
"""
import faulthandler
import math
import os
import subprocess
import sys
import tempfile
import time
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "client"))
import capture  # noqa: E402

SR, HZ = 16000, 440
PASS, FAIL = [], []


def check(name, ok, detail=""):
    (PASS if ok else FAIL).append(name)
    print(f"  {'ok' if ok else 'FAIL'} {name}" + (f": {detail}" if detail and not ok else ""), flush=True)


def tone(path, seconds=40, sr=48000):
    t = np.arange(sr * seconds) / sr
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(sr)
        out.writeframes((np.sin(2 * math.pi * HZ * t) * 12000).astype("<i2").tobytes())


def pitch(sound):
    """The loudest pitch in it, in Hz, and how loud it is; 0 for silence."""
    mono = np.asarray(sound, dtype="float64").mean(axis=1)
    loud = float(np.sqrt((mono ** 2).mean()))
    if loud < 1e-4:
        return 0.0, loud
    return float(np.argmax(np.abs(np.fft.rfft(mono * np.hanning(len(mono))))) * SR / len(mono)), loud


def heard(source, seconds=3):
    with source as rec:
        rec.record(numframes=SR)                    # the first second may begin before the sound does
        began = time.monotonic()
        got = np.concatenate([rec.record(numframes=SR) for _ in range(seconds)])
        return got, time.monotonic() - began


def the_sound(folder):
    print("[the sound this Mac plays]")
    played = folder / "tone.wav"
    tone(played)
    player = subprocess.Popen(["afplay", str(played)])
    try:
        time.sleep(1)
        source, name = capture.mac_recorder("", SR)
        check("it is read with no driver and no device named", type(source) is capture.MacSound and name == capture.MAC_SOUND_NAME, name)
        got, took = heard(source)
        hz, loud = pitch(got)
        check("a tone that plays comes in at its own pitch", abs(hz - HZ) < 2 and loud > 0.01, f"{hz:.1f} Hz at {loud:.4f}")
        check("...as fast as it plays", got.shape == (3 * SR, 1) and 2.0 < took < 4.5, f"{got.shape} in {took:.2f} s")
    finally:
        player.terminate()
        player.wait()
    time.sleep(1)
    began = time.monotonic()
    got, took = heard(capture.MacSound(SR))
    check("with nothing playing it goes on, as silence", pitch(got)[0] == 0 and 2.0 < took < 4.5, f"{pitch(got)} in {took:.2f} s")
    check("...and ends when it is closed", time.monotonic() - began < 12, f"{time.monotonic() - began:.1f} s")
    quiet = capture.MacSound(SR)                    # never started: nothing will come
    was, capture.MAC_SOUND_QUIET = capture.MAC_SOUND_QUIET, 0.5
    try:
        quiet.record(SR)
        said = "a sound"
    except RuntimeError as exc:
        said = str(exc)
    finally:
        capture.MAC_SOUND_QUIET = was
    check("a source that sends nothing any more is given up on, not waited for", "0.5 s" in said, said)


def an_input():
    print("[an input by its name]")
    import soundcard
    names = [m.name for m in soundcard.all_microphones()]
    if not names:
        print("  skipped: this Mac has no input")
        return
    try:
        rec, name = capture.mac_input(names[0], SR)
        with rec as opened:
            got = opened.record(numframes=SR)
        check("its recorder opens and records", len(got) == SR, f"{name}: {got.shape}")
    except Exception as exc:
        check("its recorder opens and records", False, f"{names[0]}: {type(exc).__name__}: {exc}")


def the_screen():
    print("[the screen]")
    import Quartz
    check("macOS lets this program read the screen, and it is seen", capture.RECORDING.refused() is False)
    check("...and it is neither locked nor asleep", capture.screen_away() is False)
    main = Quartz.CGMainDisplayID()
    now = Quartz.CGDisplayCopyDisplayMode(main)
    size = lambda mode: (Quartz.CGDisplayModeGetWidth(mode), Quartz.CGDisplayModeGetHeight(mode))   # noqa: E731
    other = next((m for m in Quartz.CGDisplayCopyAllDisplayModes(main, None) or () if size(m) != size(now)), None)
    before = capture.display_signature()
    check("the displays are told by their place and size", before and before[0][2:] == size(now), f"{before} for {size(now)}")
    if other is None:
        print("  skipped: this display has one size")
        return
    try:
        Quartz.CGDisplaySetDisplayMode(main, other, None)
        time.sleep(2)
        after = capture.display_signature()
        check("a display of another size is noticed", after != before and after[0][2:] == size(other), f"{before} then {after}")
        with capture._grabber()() as sct:
            shot = sct.grab(sct.monitors[1])
        check("...and the next grab is of that size, at the display's own pixels",
              shot.size.width % size(other)[0] == 0 and shot.size.width >= size(other)[0], f"{shot.size} for {size(other)}")
    finally:
        Quartz.CGDisplaySetDisplayMode(main, now, None)


def private_windows(folder):
    print("[the browsers' private windows]")
    import HIServices
    if os.environ.get("CI") != "true":
        print("  skipped: it opens the browsers and quits Safari, which a person may be using")
        return
    if not HIServices.AXIsProcessTrusted():
        print("  skipped: this program is not allowed Accessibility")
        return
    page = folder / "page.html"
    page.write_text("<title>My bank</title>My bank", encoding="utf-8")
    words, screen = capture.skip_words(capture.SKIP_WINDOWS), {"left": 0, "top": 0, "width": 100000, "height": 100000}

    def told(want, seconds=25):
        """Whether the screen is held back as it should be, once the window has come up and its browser has answered."""
        front, end, stack = capture.FrontWindow(), time.monotonic() + seconds, None
        while time.monotonic() < end:
            stack = [w[:2] for w in front.stack() or ()]
            if any("My bank" in w[0] for w in stack) and not capture.BROWSERS.waiting():
                return capture.skip_now(front, words, screen) is want, f"{stack} {front.why}"
            time.sleep(0.3)
        return False, f"no such window: {stack}"

    for name, flag in (("Google Chrome", "--incognito"), ("Microsoft Edge", "--inprivate")):
        exe = Path(f"/Applications/{name}.app/Contents/MacOS/{name}")
        if not exe.is_file():
            print(f"  skipped: no {name} here")
            continue
        for want, args in ((False, []), (True, [flag])):
            run = subprocess.Popen([str(exe), f"--user-data-dir={folder / (name + str(want))}", "--no-first-run", "--no-default-browser-check",
                                    *args, page.as_uri()], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            try:
                ok, detail = told(want)
                check(f"{name}: a private window stops the screen" if want else f"{name}: an ordinary window does not stop the screen", ok, detail)
            finally:
                run.terminate()
                try:
                    run.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    run.kill()
            time.sleep(1)
    subprocess.run(["open", "-a", "Safari", str(page)], timeout=30)
    ok, detail = told(False)
    check("Safari: an ordinary window does not stop the screen", ok, detail)
    # by its keys, as a person opens one: a script's own words to Safari would wait for a permission nobody is here to give
    keys = [f'tell application "System Events" to {k}' for k in
            ('keystroke "n" using {command down, shift down}', "delay 3", f'keystroke "{page.as_uri()}"', "key code 36")]
    try:
        subprocess.run(["osascript", *[a for k in keys for a in ("-e", k)]], capture_output=True, text=True, timeout=40)
        time.sleep(3)
        front = capture.FrontWindow()
        stack, deadline = front.stack() or [], time.monotonic() + 10
        while capture.BROWSERS.waiting() and time.monotonic() < deadline:
            time.sleep(0.5)
            stack = front.stack() or []
        # two windows alike in all that the window server says of them, the private one in front
        names = [w[0] for w in stack if w[1] == "Safari"]
        check("Safari: a private window stops the screen", capture.skip_now(front, words, screen) and not capture.BROWSERS.waiting(), f"{names}")
        check("...and it is the one in front, not the ordinary one of the same page behind it", names and "Private Browsing" in names[0]
              and not any("Private Browsing" in n for n in names[1:]), f"{names}")
        subprocess.run(["osascript", "-e", 'tell application "System Events" to keystroke "w" using {command down}'], capture_output=True, timeout=40)
        time.sleep(2)
        check("...so once it is closed the screen goes out again", not capture.skip_now(front, words, screen), f"{[w[:2] for w in front.stack() or ()]}")
    except subprocess.TimeoutExpired:
        print("  skipped: Safari could not be driven here")
    subprocess.run(["pkill", "-x", "Safari"])


def main():
    if sys.platform != "darwin":
        print("this one runs on a Mac")
        return 2
    faulthandler.dump_traceback_later(420, exit=True)   # a system that never answers ends here, with where it waited
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:   # a browser on its way out still writes there
        the_sound(Path(d))
        an_input()
        the_screen()
        private_windows(Path(d))
    print(f"\n==== {len(PASS)} passed, {len(FAIL)} failed ====")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
