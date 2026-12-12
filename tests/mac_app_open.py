"""The Mac app opened as the Finder opens it, on a Mac with no Sidenote running (the desktop workflow's macOS runner):
LaunchServices starts it, and the environment it gets is the system's, plus what `open --env` adds here: a data folder
and a port of its own, and a browser that writes down each address it is given.

  - the server, the capture program and its menu bar icon come up, and the panel is opened once;
  - on CI only: the agent's CLI is found in a folder that only the login shell's start-up files put on PATH, as an
    installer's line in ~/.zprofile does (the files are put back afterwards);
  - on CI only: until Screen Recording is allowed no screen and no sound is sent, and the server is told why; once it is,
    both come with nothing restarted (the permission is written where macOS keeps it, which a runner lets a test do);
  - on CI only: a private window of Chrome stops the screen once Accessibility is allowed, and until then the server is told
    that it cannot be told from another;
  - on CI only: an https request finds its certificates with none of the files of the Python the app was built with;
  - opened again while it runs, the app starts no second copy, and the panel is opened again;
  - quit and opened again at once, as macOS's Quit & Reopen does, it runs again;
  - a quit sent the way the system sends one (as at log out) ends the app and all it started.

    python tests/mac_app_open.py dist/Sidenote.app
"""
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

BUNDLE_ID = "io.github.kanggu12.sidenote"
LOGIN_FILES = (".zprofile", ".bash_profile")   # what zsh and bash read as login shells
# A stand-in for Claude Code's CLI, signed in: before an answer, all the server asks of it is whether it is
STAND_IN_CLAUDE = """#!/bin/sh
if [ "$1" = auth ] && [ "$2" = status ]; then
  printf '{"loggedIn": true, "authMethod": "stand-in"}\\n'
fi
"""
PASS, FAIL = [], []


def check(name, ok, detail=""):
    (PASS if ok else FAIL).append(name)
    print(f"  {'ok' if ok else 'FAIL'} {name}" + (f": {detail}" if detail and not ok else ""))


def wait_for(ready, timeout, every=0.5):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if ready():
            return True
        time.sleep(every)
    return bool(ready())


def free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def health(port):
    """The server's /health, or None."""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(f"http://127.0.0.1:{port}/health", timeout=1.5) as r:
            return json.loads(r.read() or b"{}")
    except (OSError, ValueError):
        return None


def on_login_path(home, folder, kept):
    """`folder` put on PATH by the login shell's start-up files alone. What each file held goes into `kept` before the
    file is changed, so that a failure part way leaves nothing behind once `kept` is put back."""
    for name in LOGIN_FILES:
        f = home / name
        kept[f] = f.read_bytes() if f.exists() else None
        with open(f, "a", encoding="utf-8") as out:
            out.write(f'\nexport PATH="{folder}:$PATH"\n')


def put_back(kept):
    for f, held in kept.items():
        if held is None:
            f.unlink(missing_ok=True)
        else:
            f.write_bytes(held)


def running(app):
    """The processes started from this bundle's executable: pid and command line."""
    out = subprocess.run(["ps", "-axo", "pid=,command="], capture_output=True, text=True).stdout
    mark = f"{app}/Contents/MacOS/"
    return [(int(line.split(None, 1)[0]), line.split(None, 1)[1]) for line in out.splitlines()
            if mark in line and len(line.split(None, 1)) == 2]


def allow(service):
    """Screen Recording or Accessibility allowed for the app, as the switch in System Settings writes it (a runner has
    system integrity protection off)."""
    done = subprocess.run(["sudo", "sqlite3", "/Library/Application Support/com.apple.TCC/TCC.db",
                           "INSERT OR REPLACE INTO access (service, client, client_type, auth_value, auth_reason, auth_version, "
                           "indirect_object_identifier, flags, last_modified) VALUES "
                           f"('{service}', '{BUNDLE_ID}', 0, 2, 3, 1, 'UNUSED', 0, strftime('%s', 'now'))"], capture_output=True, text=True)
    # the switch says so to every program as well, which keeps its answer about Accessibility until it hears of a change
    import Foundation
    Foundation.NSDistributedNotificationCenter.defaultCenter().postNotificationName_object_userInfo_deliverImmediately_(
        "com.apple.accessibility.api", None, None, True)
    return done.returncode == 0, done.stderr


def its_https(app):
    """What an https request of the server's, asked by the built app, comes to, with the certificate file of the Python it
    was built with out of the way: a person's Mac has none there."""
    exe = str(app / "Contents" / "MacOS" / "Sidenote")
    where = subprocess.run([exe, "-c", "import ssl; print(ssl.get_default_verify_paths().openssl_cafile)"],
                           capture_output=True, text=True, timeout=60).stdout.strip()
    hidden = where + ".hidden"
    moved = bool(where) and os.path.lexists(where) and subprocess.run(["sudo", "mv", where, hidden]).returncode == 0
    try:
        # the repository's own page: any answer at all means the certificate was checked and held
        got = subprocess.run([exe, "-c", "from server import updates; print('status', updates.fetch('https://github.com/robots.txt')[0])"],
                             capture_output=True, text=True, timeout=60)
        return got.stdout.strip(), got.stderr[-300:]
    finally:
        if moved:
            subprocess.run(["sudo", "mv", hidden, where])


def text(path):
    return path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""


def main(argv):
    app = Path(argv[0]).resolve()
    if sys.platform != "darwin" or not (app / "Contents" / "Info.plist").is_file():
        print("usage, on a Mac: python tests/mac_app_open.py path/to/Sidenote.app")
        return 2
    if running(app):
        print(f"{app} is running already; quit it first")
        return 2
    with tempfile.TemporaryDirectory(prefix="sidenote-open-") as d:
        d = Path(d)
        opened = d / "opened.txt"
        browser = d / "browser.sh"          # Python's webbrowser runs $BROWSER with the address
        browser.write_text(f'#!/bin/sh\nprintf "%s\\n" "$1" >> "{opened}"\n', encoding="utf-8")
        browser.chmod(0o755)
        data, port = d / "data", free_port()
        logs = data / "logs"
        env = {"SIDENOTE_DATA_DIR": str(data), "SIDENOTE_PORT": str(port), "BROWSER": str(browser)}
        # the app opens the panel's address without its last slash, the menu bar icon with it
        lines = lambda: [line.rstrip("/") for line in text(opened).split()]   # noqa: E731
        url = f"http://127.0.0.1:{port}"
        # On CI only, as it changes the login shell's start-up files: a CLI on no PATH but the login shell's
        kept, on_ci = {}, os.environ.get("GITHUB_ACTIONS") == "true"
        try:
            if on_ci:
                folder = d / "login-bin"
                folder.mkdir()
                (folder / "claude").write_text(STAND_IN_CLAUDE, encoding="utf-8")
                (folder / "claude").chmod(0o755)
                on_login_path(Path.home(), folder, kept)
            print("[opened as the Finder opens it]")
            subprocess.run(["open", *[a for k, v in env.items() for a in ("--env", f"{k}={v}")], str(app)],
                           check=True, timeout=60)
            check("the server comes up", wait_for(lambda: health(port) is not None, 240), text(logs / "app.log"))
            check("...and the capture program, its menu bar icon about to run",
                  wait_for(lambda: any(m in text(logs / "capture.log") for m in ("[main] capturing", "[main] 캡처 중")), 60), text(logs / "capture.log")[-800:])
            check("the panel is opened once", wait_for(lambda: len(lines()) >= 1, 30) and lines() == [url],
                  str(lines()))
            if on_ci:
                signed = (health(port) or {}).get("auth") or {}
                check("the agent's CLI, on the login shell's PATH alone, is found and asked whether it is signed in",
                      signed.get("ok") is True and signed.get("method") == "stand-in", str(signed))
            else:
                print("  skipped off CI: the agent's CLI on the login shell's PATH (it changes ~/.zprofile)")
            capture = lambda: (health(port) or {}).get("capture") or {}   # noqa: E731
            if on_ci:
                print("[Screen Recording, before it is allowed and after]")
                check("not allowed yet, the server is told so and gets no screen and no sound",
                      wait_for(lambda: (capture().get("caps") or {}).get("screen_denied") is True, 60)
                      and not capture().get("last_frame") and not capture().get("last_audio"), str(capture()))
                allowed, why = allow("kTCCServiceScreenCapture")
                check("...allowed while it runs, both come with nothing restarted", allowed
                      and wait_for(lambda: capture().get("last_frame") and capture().get("last_audio"), 60)
                      and (capture().get("caps") or {}).get("screen_denied") is False, f"{why} {capture()}")
                check("...the sound from the system itself", (capture().get("caps") or {}).get("audio_device") == "System audio", str(capture().get("caps")))
                chrome = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
                if chrome.is_file():
                    print("[a browser's private window, before Accessibility is allowed and after]")
                    caps = lambda: capture().get("caps") or {}   # noqa: E731
                    window = subprocess.Popen([str(chrome), f"--user-data-dir={Path(d) / 'chrome'}", "--no-first-run", "--no-default-browser-check",
                                               "--incognito", f"http://127.0.0.1:{port}/health"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    try:
                        check("it cannot be told yet, and the server is told that", wait_for(lambda: caps().get("skip_limit") == "private", 60), str(caps()))
                        allowed, why = allow("kTCCServiceAccessibility")
                        check("...allowed while the app runs, no screen is sent while it is open", allowed
                              and wait_for(lambda: caps().get("skipping") is True and caps().get("skip_limit") == "", 60), f"{why} {caps()}")
                    finally:
                        window.terminate()
                        window.wait(timeout=30)
                    check("...and once it is closed the screen goes out again", wait_for(lambda: caps().get("skipping") is False, 60), str(caps()))
                print("[https, with no certificate file of the build's Python]")
                got, err = its_https(app)
                check("a request of the server's has its certificate checked against the Mac's own", got.startswith("status "), f"{got} {err}")
            time.sleep(3)                    # the icon's loop running, to take what comes next
            first = sorted(pid for pid, _ in running(app))

            print("[opened again while it runs]")
            subprocess.run(["open", str(app)], check=True, timeout=60)
            check("the panel is opened again", wait_for(lambda: len(lines()) >= 2, 30) and lines() == [url, url],
                  f"{lines()}; capture.log: {text(logs / 'capture.log')[-600:]}")
            time.sleep(2)
            check("...and no second copy starts", sorted(pid for pid, _ in running(app)) == first,
                  f"{first} then {running(app)}")

            print("[quit and opened again at once]")
            quit_it = ["osascript", "-e", f'tell application id "{BUNDLE_ID}" to quit']
            subprocess.run(quit_it, capture_output=True, timeout=60)
            # macOS opens it again as soon as the process with its icon is gone (System Settings' Quit & Reopen does)
            here = ["osascript", "-e", f'application id "{BUNDLE_ID}" is running']
            wait_for(lambda: subprocess.run(here, capture_output=True, text=True, timeout=60).stdout.strip() == "false", 30)
            left = running(app)
            reopened = subprocess.run(["open", *[a for k, v in env.items() for a in ("--env", f"{k}={v}")], str(app)], capture_output=True, text=True, timeout=60)
            up = lambda: text(logs / "app.log").count("the server is up")   # noqa: E731
            check("it runs again, with a server and a capture program of its own", wait_for(lambda: up() >= 2 and capture().get("clients"), 120),
                  f"macOS said {reopened.returncode} {reopened.stderr!r}, with these still there: {left}\n{text(logs / 'app.log')[-1500:]}")
            time.sleep(3)

            print("[quit as the system quits it]")
            ready = "speech model ready" in text(logs / "server.log")
            print(f"  the speech model is {'loaded' if ready else 'still downloading or loading'} as the quit comes")
            asked = time.monotonic()
            done = subprocess.run(quit_it, capture_output=True, text=True, timeout=60)
            ended = wait_for(lambda: not running(app), 60)
            took = time.monotonic() - asked
            print(f"  everything it started ended {took:.1f} s after the quit")
            check("the quit is taken", done.returncode == 0, done.stderr)
            check("...and ends the app with everything it started, within 15 s", ended and took < 15,
                  f"left after {took:.0f} s: {running(app)}")
            said = text(logs / "app.log")
            check("...the way Quit in its menu does", "the capture program was quit; stopping" in said
                  and said.rstrip().endswith("stopped"), said[-600:])
            server = text(logs / "server.log")
            check("...with the server's own close-down run", "asked to close down by the app" in server, server[-600:])
        finally:
            put_back(kept)
            for pid, _ in running(app):      # nothing left behind on the runner, whatever failed
                try:
                    os.kill(pid, 9)
                except OSError:
                    pass
            if FAIL:
                for name in ("app.log", "capture.log", "server-console.log"):
                    print(f"---- {name}\n{text(logs / name)[-2000:]}")
    print(f"\n==== {len(PASS)} passed, {len(FAIL)} failed ====")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
