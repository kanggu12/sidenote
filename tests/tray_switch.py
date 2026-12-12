"""The tray's screen and sound switches are the panel's switches: what the capture program sends for them, and
what the server does with it.

    SIDENOTE_ANALYZER=mock .venv/bin/python tests/tray_switch.py [path to capture.py]

The tray used to flip only the program's own copy of the switch, writing "the sound
device did not open" into its caps (that is what `audio` means there, and the panel's sound card said so), and
sending a message type the server had no branch for: the panel went on showing the old state, and the next
control message from anywhere put the switch back. The menu also never said so, because pystray builds a
Windows menu again only after a click, and nothing asked it to when the state changed elsewhere.

The client half runs start_tray() against a stand-in pystray (no desktop needed) and presses the menu items;
the server half sends what the client now sends to the real app, in process (mock engines, no network).
"""
import importlib.util
import json
import os
import sys
import tempfile
import threading
import time
import types

# SIDENOTE_LANG=ko: the menu is looked up by its Korean words, which are the words it had before it spoke English too.
# The English menu is checked further down by switching the module's language.
os.environ.update(SIDENOTE_ANALYZER="mock", SIDENOTE_TRANSCRIBER="null", SIDENOTE_RUNNER_URL="",
                  SIDENOTE_LOG_DIR=tempfile.mkdtemp(prefix="sidenote-tray-switch-"), SIDENOTE_STALL_WARN_SEC="0",
                  SIDENOTE_STALL_EXIT_SEC="0", SIDENOTE_SEARCH_URL="", SIDENOTE_LANG="ko")
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))   # the repository: this file is in tests/
OK, BAD = [], []


def check(name, cond, got=""):
    (OK if cond else BAD).append(name)
    print(f"{'ok  ' if cond else 'FAIL'} {name}" + (f"  {got}" if got and not cond else ""))


# ---------------------------------------------------------------- the client, with a stand-in pystray
class Item:
    def __init__(self, text, action=None, checked=None, enabled=True, default=False, visible=True):
        self.text, self.action, self.checked, self.enabled, self.default = text, action, checked, enabled, default
        self.visible = visible

    def is_enabled(self):
        return self.enabled(self) if callable(self.enabled) else bool(self.enabled)


class Menu:
    SEPARATOR = object()

    def __init__(self, *items):
        self.items = [i for i in items if isinstance(i, Item)]


class Icon:
    built = 0                            # how many times the menu was built again (update_menu)

    def __init__(self, name, image, title, menu):
        self.menu = menu

    def run(self):
        threading.Event().wait()         # stands in for the Windows message loop: never returns by itself

    def update_menu(self):
        Icon.built += 1

    def stop(self):
        pass


sys.modules["pystray"] = types.SimpleNamespace(Icon=Icon, Menu=Menu, MenuItem=Item)
spec = importlib.util.spec_from_file_location("cap", sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "client/capture.py"))
cap = importlib.util.module_from_spec(spec)
sys.modules["cap"] = cap
spec.loader.exec_module(cap)
cap.tray_image = lambda: None            # no drawing needed for a menu nobody sees


class Sender:
    """What the tray reads and writes of the real Sender."""

    def __init__(self):
        self.wants = {"screen": True, "audio": True}
        self.caps = {"screen": True, "audio": True}
        self.sent = []
        self.connected = True
        self.told = threading.Event()   # the server's switches came (on every connect)

    def send(self, msg):
        self.sent.append(msg)

    def set_caps(self, **caps):
        self.caps.update(caps)
        self.sent.append({"type": "caps", **self.caps})


sender, stop = Sender(), threading.Event()
args = types.SimpleNamespace(server="ws://127.0.0.1:8777/ingest", no_audio=False)
icon = cap.start_tray(sender, stop, args)
items = {i.text: i for i in icon.menu.items if isinstance(i.text, str)}
items["소리 캡처"].action(icon, None)
check("the tray's sound switch asks the server, as the panel's does",
      sender.sent == [{"type": "capture_set", "audio": False}], str(sender.sent))
check("...and does not write 'the device did not open' into caps", sender.caps.get("audio") is True, str(sender.caps))
sender.connected = False
check("the switches cannot be flipped with no server to keep them",
      not items["화면 캡처"].is_enabled() and not items["소리 캡처"].is_enabled())
# Capture connection: the panel's sheet of that name (?open=capture), and with the server off what Open the panel says instead
opened_urls, told = [], []
real_up, real_browser = cap.server_up, sys.modules.get("webbrowser")
sys.modules["webbrowser"] = types.SimpleNamespace(open=lambda url: opened_urls.append(url))
icon.notify = lambda text, title=None: told.append(text)
try:
    cap.server_up = lambda url, timeout=1.5: True
    items["캡처 연결"].action(icon, None)
    cap.server_up = lambda url, timeout=1.5: False
    items["캡처 연결"].action(icon, None)
finally:
    cap.server_up = real_up
    if real_browser is not None:
        sys.modules["webbrowser"] = real_browser
    del icon.notify
check("the tray's Capture connection opens the panel's sheet of that name, between the switches and Restart",
      opened_urls[:1] == ["http://127.0.0.1:8777/?open=capture"]
      and [i.text for i in icon.menu.items].index("캡처 연결") == [i.text for i in icon.menu.items].index("캡처 다시 시작") - 1, str(opened_urls))
check("...and with the server off it says so, as Open the panel does, and opens nothing",
      opened_urls[1:] == [] and len(told) == 1 and "./sidenote up" in told[0], str((opened_urls, told)))
# The drawn right-click menu (client/capture.py, TRAY_MENU): what it is given, and Windows' own menu behind it
compile(cap.TRAY_MENU, "TRAY_MENU", "exec")
rows = cap.tray_rows(icon.menu)
shown = {r["text"]: r for r in rows if not r["sep"]}
check("the drawn menu is given the menu as it stands: nothing to press while there is no server",
      shown["화면 캡처"]["enabled"] is False and shown["끝내기"]["enabled"] is True, str(rows))
check("...and which of its rows are switches", shown["소리 캡처"]["checked"] in (True, False) and shown["끝내기"]["checked"] is None, str(rows))
# Every item has its mark, the panel's own: the tray's right-click menu is drawn in the panel's design
import re  # noqa: E402
marks = eval(re.search(r"^MARKS = (\(.*?\))$", cap.TRAY_MENU, re.M).group(1))
items_shown = [(r["text"], r["mark"]) for r in rows if not r["sep"] and not (not r["enabled"] and r["checked"] is None)]
check("every item of the drawn menu wears a mark of the panel's", items_shown and all(m in marks for _, m in items_shown),
      f"{items_shown} {sorted(marks)}")
# The state's pill takes its colour from the state, not from its words (which are in either language)
state_row = lambda: [r for r in cap.tray_rows(icon.menu) if not r["sep"] and not r["enabled"] and r["checked"] is None][0]   # noqa: E731
tones = [state_row()["tone"]]
sender.connected = True
tones.append(state_row()["tone"])
sender.wants.update(screen=False, audio=False)
tones.append(state_row()["tone"])
sender.wants.update(screen=True, audio=False)
sender.connected = False
check("the state's pill: red with no server, green while taking, grey with nothing taken", tones == ["down", "on", "idle"], str(tones))


def drawn_here(rows_given):
    """The menu runs on Windows only. Where Tk and a virtual display are here (not on CI), it is drawn with Windows' calls stubbed and
    every row under the pointer in turn: a slip in its drawing would otherwise show only as the tray falling back to Windows' plain menu"""
    import shutil
    import subprocess
    if not shutil.which("Xvfb"):
        return None
    try:
        import tkinter  # noqa: F401
        import PIL  # noqa: F401
    except Exception:
        return None
    harness = r"""
import ctypes, json, sys
class Always:
    def __eq__(self, other): return True
class Call:
    def __init__(self, name): self.name, self.restype, self.argtypes = name, None, None
    def __call__(self, *a): return Always() if self.name == "GetForegroundWindow" else 0
class Lib:
    def __getattr__(self, name):
        c = Call(name); setattr(self, name, c); return c
ctypes.windll = type("WinDLL", (), {})()
for lib in ("user32", "kernel32", "shcore", "dwmapi"):
    setattr(ctypes.windll, lib, Lib())
code = sys.stdin.read()
sys.argv = ["menu", sys.argv[1]]
code = code.replace("watch()\nroot.mainloop()", "for at in [None] + choices():\n    hover[0] = at\n    draw()\n    root.update()\nprint(len(c.find_all()), len(images))\nroot.destroy()")
exec(compile(code, "TRAY_MENU", "exec"), {"__name__": "__main__"})
"""
    read, write = os.pipe()
    xvfb = subprocess.Popen(["Xvfb", "-displayfd", str(write), "-screen", "0", "1100x760x24", "-nolisten", "tcp"], pass_fds=(write,),
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    os.close(write)
    try:
        display = os.read(read, 16).decode().strip()          # the display Xvfb found free, said once it is up
        spec = json.dumps({"rows": [{k: r[k] for k in ("sep", "text", "enabled", "checked", "default", "mark", "tone")} for r in rows_given],
                           "at": [900, 700], "parent": 0, "lang": cap.LANG})
        return subprocess.run([sys.executable, "-c", harness, spec], input=cap.TRAY_MENU, capture_output=True, text=True, timeout=60,
                              env={**os.environ, "DISPLAY": f":{display}"})
    finally:
        os.close(read)
        xvfb.kill()
        xvfb.wait()


for state, connected in (("with the server", True), ("with no server", False)):
    sender.connected = connected
    got = drawn_here(cap.tray_rows(icon.menu))
    if got is None:
        print("  (the drawn menu is not drawn here: no Tk or no Xvfb)")
        break
    check(f"the drawn menu draws, every row under the pointer in turn, {state}", got.returncode == 0 and got.stdout.split()[-1:] == ["1"],
          f"{got.returncode} {got.stdout[-120:]!r} {got.stderr[-600:]}")
sender.connected = False
asked = []
stub = types.SimpleNamespace(menu=icon.menu, _hwnd=0, _on_notify=lambda w, l: asked.append(l))
stub._message_handlers = {1024: stub._on_notify}
check("it takes a right click from pystray", cap.own_tray_menu(stub) and stub._message_handlers[1024] != stub._on_notify)
stub._message_handlers[1024](0, 0x0202)
check("a left click is still pystray's", asked == [0x0202], str(asked))
if sys.platform != "win32":
    stub._message_handlers[1024](0, 0x0205)  # no Windows here: it cannot run, as a Python without tkinter cannot
    check("a right click it cannot serve falls to Windows' own menu", asked == [0x0202, 0x0205], str(asked))
check("an icon with none of that keeps Windows' menu", not cap.own_tray_menu(types.SimpleNamespace(menu=icon.menu)))
before = Icon.built
sender.wants["screen"] = False           # what a control message from the panel does
time.sleep(2.5)
check("the menu is built again when the state it shows changes elsewhere", Icon.built > before,
      f"{before} -> {Icon.built}")


def settled(limit=6.0):
    """Icon.built once the menu has been built for the state as it stands: unchanged across more than one of its rounds."""
    end, last, since = time.time() + limit, Icon.built, time.time()
    while time.time() < end:
        time.sleep(0.1)
        if Icon.built != last:
            last, since = Icon.built, time.time()
        elif time.time() - since > 1.5:          # the menu is looked at again once a second
            break
    return last


# A sound device that did not open: the program's caps say audio false (audio_loop, as the panel's sound card says Device
# error), and the state line said "Capturing: Screen · Sound" all the same, the menu not built again for it either
sender.connected, sender.caps["audio"] = True, True
sender.wants.update(screen=True, audio=True)
before = settled()
sender.caps["audio"] = False                     # the sound library or the device failed
end = time.time() + 4
while time.time() < end and Icon.built == before:
    time.sleep(0.1)
check("a sound device that fails: the menu is built again for it", Icon.built > before, f"{before} -> {Icon.built}")
check("...its state line naming the screen alone, as the panel's sound card says the device failed",
      state_row()["text"] == "캡처 중: 화면" and state_row()["tone"] == "on", state_row())
check("...while the sound switch keeps its check: it is switched on", items["소리 캡처"].checked(items["소리 캡처"]) is True)
sender.wants["screen"] = False
check("...with the screen off as well, nothing is taken", state_row()["text"] == "캡처 중: 없음" and state_row()["tone"] == "idle",
      state_row())
sender.wants["screen"], sender.caps["audio"] = True, True
check("...and the device open again, the sound is named again", state_row()["text"] == "캡처 중: 화면 · 소리", state_row())
stop.set()

# ---------------------------------------------------------------- the same menu in English
# Which language a program starts in: SIDENOTE_LANG, else English, whatever the system's language (as ./sidenote's)
if sys.platform != "win32":
    NAMES = ("SIDENOTE_LANG", "LC_ALL", "LC_MESSAGES", "LANG")
    saved = {k: os.environ.get(k) for k in NAMES}
    picked = []
    for env, want in (({"SIDENOTE_LANG": "en", "LANG": "ko_KR.UTF-8"}, "en"), ({"SIDENOTE_LANG": "ko", "LANG": "en_US.UTF-8"}, "ko"),
                      ({"LANG": "ko_KR.UTF-8"}, "en"), ({"LANG": "en_US.UTF-8"}, "en"), ({"LANG": "C.UTF-8"}, "en"),
                      ({"LC_ALL": "ko_KR.UTF-8", "LANG": "en_US.UTF-8"}, "en"), ({"SIDENOTE_LANG": " KO "}, "ko"),
                      ({}, "en")):
        for k in NAMES:
            os.environ.pop(k, None)
        os.environ.update(env)
        picked.append((env, cap.ui_lang(), want))
    for k, v in saved.items():                 # as it was: SIDENOTE_LANG=ko for the server half below
        os.environ.pop(k, None)
        if v is not None:
            os.environ[k] = v
    check("the language: SIDENOTE_LANG, else English: a Korean locale alone does not make it Korean",
          all(got == want for _, got, want in picked), str([p for p in picked if p[1] != p[2]]))
# The language is read once, when the program starts; switched here for a second menu, as a program started in English has it
cap.LANG = "en"
hangul = re.compile("[가-힣]")
sender_en, stop_en = Sender(), threading.Event()
icon_en = cap.start_tray(sender_en, stop_en, args)
words = []
for connected in (True, False):
    sender_en.connected = connected
    words += [r["text"] for r in cap.tray_rows(icon_en.menu) if not r["sep"]]
check("in English the menu holds no Korean, with the server and without", words and not any(hangul.search(w) for w in words), str(words))
rows_en = cap.tray_rows(icon_en.menu)
check("...its rows wear the same marks as in Korean", [r["mark"] for r in rows_en] == [r["mark"] for r in cap.tray_rows(icon.menu)],
      str([(r["text"], r["mark"]) for r in rows_en]))
got = drawn_here(rows_en)
if got is not None:
    check("...and the drawn menu draws it", got.returncode == 0 and got.stdout.split()[-1:] == ["1"],
          f"{got.returncode} {got.stdout[-120:]!r} {got.stderr[-600:]}")
stop_en.set()
cap.LANG = "ko"

# ---------------------------------------------------------------- the server, in process
sys.path.insert(0, ROOT)
from starlette.testclient import TestClient  # noqa: E402

import server.app as A  # noqa: E402

with TestClient(A.app, base_url="http://127.0.0.1:8777") as c:
    with c.websocket_connect("ws://127.0.0.1:8777/ingest") as ws:
        ws.send_text(json.dumps({"type": "hello", "info": "capture/win32", "screen": True, "audio": True,
                                 "no_audio": False, "monitor": 1, "flags": {}}))
        ws.receive_text()                # the switches on connect
        ws.send_text(json.dumps({"type": "capture_set", "audio": False}))
        # Read the server's state first and the socket only when the switch did change: a server that ignores the
        # message sends nothing back, and receive_text() has no timeout to fail on.
        health = {}
        for _ in range(20):
            health = c.get("/health").json()["capture"]
            if health["audio_on"] is False:
                break
            time.sleep(0.1)
        took = health.get("audio_on") is False
        back = json.loads(ws.receive_text()) if took else {}
        check("the server takes the tray's switch: sound capture off", took, str(health))
        check("...sends it back to the program as control", back.get("type") == "control" and back.get("audio") is False,
              str(back))
        check("...and leaves what the program said of its device alone", health.get("caps", {}).get("audio") is True,
              str(health.get("caps")))
        if took:
            ws.send_text(json.dumps({"type": "capture_set", "audio": True}))   # leave it as it was found
            ws.receive_text()

# macOS: AppKit's loop runs on the main thread only, so the icon is handed to main() to run there, not started
ran_on = []
Icon.run = lambda self: ran_on.append(threading.current_thread() is threading.main_thread())


class NSObject:
    """PyObjC's NSObject as far as the delegate needs it."""
    @classmethod
    def alloc(cls):
        return cls()

    def init(self):
        return self


class NSApp:
    delegate = None

    def setDelegate_(self, delegate):
        NSApp.delegate = delegate


ns_app = NSApp()
signatures = []
stand_ins = {"AppKit": types.SimpleNamespace(NSApplication=types.SimpleNamespace(sharedApplication=lambda: ns_app)),
             "Foundation": types.SimpleNamespace(NSObject=NSObject),
             "objc": types.SimpleNamespace(typedSelector=lambda sig: (signatures.append(sig), lambda f: f)[1])}
sys.modules.update(stand_ins)
# Another port than the server's own: the reopen below opens the panel, and the look at its server is stood in for too
args_mac = types.SimpleNamespace(server="ws://127.0.0.1:18778/ingest", no_audio=False)
# What macOS has to allow is asked for from the menu, each on a row that shows only while it is not allowed
mac_sender = Sender()
was, sys.platform = sys.platform, "darwin"
try:
    rows = {i.text: i for i in cap.start_tray(mac_sender, threading.Event(), args_mac).menu.items if isinstance(i.text, str)}
    state = next(i for i in cap.start_tray(mac_sender, threading.Event(), args_mac).menu.items if callable(i.text))
    asks = [rows.get(cap.t("Allow Screen Recording…")), rows.get(cap.t("Allow Accessibility…"))]
    showing = lambda: [bool(a and a.visible(None)) for a in asks]   # noqa: E731
    check("on macOS the menu asks for nothing while all is allowed", showing() == [False, False], str(list(rows)))
    mac_sender.caps["screen_denied"] = True
    check("...with Screen Recording refused it says so, and has a row to allow it", showing() == [True, False]
          and state.text(None) == cap.t("Screen Recording not allowed"), f"{showing()} {state.text(None)}")
    mac_sender.caps.update(screen_denied=False, skip_limit="private")
    check("...with a browser's private windows untold, a row for Accessibility", showing() == [False, True], str(showing()))
    # AppKit's menu is built ahead of a click: each of these has it built again, or the row is not there to press
    sys.modules["PyObjCTools"] = types.SimpleNamespace(AppHelper=types.SimpleNamespace(callAfter=lambda f: f()))
    for what, caps in (("the Accessibility row goes", {"skip_limit": ""}), ("Screen Recording is refused", {"screen_denied": True}), ("a private window cannot be told", {"screen_denied": False, "skip_limit": "private"})):
        time.sleep(1.2)
        built = Icon.built
        mac_sender.caps.update(caps)
        until = time.time() + 4
        while Icon.built == built and time.time() < until:
            time.sleep(0.05)
        check(f"...and its menu is built again when {what}", Icon.built > built, f"{built} {Icon.built}")
    del sys.modules["PyObjCTools"]
finally:
    sys.platform = was
windows_menu = [i.text for i in cap.start_tray(Sender(), threading.Event(), args_mac).menu.items if isinstance(i.text, str)]
check("...and neither row is in another system's menu", cap.t("Allow Screen Recording…") not in windows_menu
      and cap.t("Allow Accessibility…") not in windows_menu, str(windows_menu))
ran_on.clear()
was, sys.platform = sys.platform, "darwin"
try:
    stop_mac = threading.Event()
    mac = cap.start_tray(Sender(), stop_mac, args_mac)
finally:
    sys.platform = was
check("on macOS the tray is not started on a thread of its own", mac is not None and not ran_on
      and getattr(mac, "sidenote_thread", None) is None, str(ran_on))
mac.sidenote_main()
check("...and is run by whoever calls it, main() on the main thread", ran_on == [True], str(ran_on))

# macOS: the app opened again while it runs reaches this program as AppKit's reopen (tests/mac_app_open.py on a Mac)
import webbrowser  # noqa: E402
opened, server_up, browser_open = [], cap.server_up, webbrowser.open
cap.server_up = lambda url, timeout=1.5: True
webbrowser.open = opened.append
try:
    delegate = NSApp.delegate
    check("on macOS the tray answers the app being opened again: its delegate is AppKit's, and kept by the icon",
          delegate is not None and getattr(mac, "sidenote_reopen", None) is delegate)
    check("...with the methods' types spelled out (BOOL, the app, BOOL; NSUInteger, the app)", signatures == [b"Z@:@Z", b"Q@:@"], str(signatures))
    handled = delegate.applicationShouldHandleReopen_hasVisibleWindows_(ns_app, False)
    deadline = time.time() + 3
    while not opened and time.time() < deadline:
        time.sleep(0.02)
    check("...by opening the panel, as the menu's Open the panel does", opened == ["http://127.0.0.1:18778/"]
          and handled is False, f"{opened}, returned {handled!r}")
    # a quit of the system's ends the process where it stands: what has to come before is done in its question
    left, leave_last = [], cap.leave_last
    cap.leave_last = lambda: left.append(stop_mac.is_set())
    answer = delegate.applicationShouldTerminate_(ns_app)
    cap.leave_last = leave_last
    check("...a quit of the system's stops the capture and waits for the app to close down before it lets the process end", left == [True] and answer == 1,
          f"{left}, returned {answer!r}")
finally:
    cap.server_up, webbrowser.open = server_up, browser_open
    for name in stand_ins:
        del sys.modules[name]
stop_mac.set()

# macOS: the end of the icon's loop goes through AppKit's queue (PyObjCTools.AppHelper.callAfter), which the loop runs
# once it runs. pystray's stop() does nothing before then, so a quit that came while the program was starting was lost.
class LoopIcon:
    """pystray's darwin icon as far as this goes: stop() is a no-op until run() has started its loop, and the loop runs
    what was handed to AppKit's queue."""
    def __init__(self):
        self.running, self.queue, self.ended = False, [], threading.Event()

    def stop(self):
        if self.running:
            self.ended.set()

    def sidenote_main(self):
        time.sleep(0.3)                    # the program is still starting: the waiting beside it may be done already
        self.running = True
        t0 = time.time()
        while not self.ended.is_set() and time.time() - t0 < 3:
            while self.queue:
                self.queue.pop(0)()
            time.sleep(0.02)
        self.running = False


icon_mac = LoopIcon()
sys.modules["PyObjCTools"] = types.SimpleNamespace(AppHelper=types.SimpleNamespace(callAfter=icon_mac.queue.append))
sys.modules["PyObjCTools.AppHelper"] = sys.modules["PyObjCTools"].AppHelper
stop_quit = threading.Event()
t0 = time.time()
cap.hold_main_thread(icon_mac, lambda: None, stop_quit)   # a quit asked before the loop ran: the waiting ends at once
check("on macOS a quit that comes before the icon's loop runs ends the loop all the same",
      icon_mac.ended.is_set() and stop_quit.is_set() and time.time() - t0 < 2, round(time.time() - t0, 2))
failing = LoopIcon()
failing.sidenote_main = lambda: None                        # an icon that could not run returns at once
waited = []
cap.hold_main_thread(failing, lambda: (time.sleep(0.3), waited.append(1)), threading.Event())
check("...and an icon that cannot run leaves the capture going until it is done", waited == [1])
del sys.modules["PyObjCTools"], sys.modules["PyObjCTools.AppHelper"]

# Linux's plain X tray (pystray with no PyGObject): no menu and no notifications. A click runs the default item alone, which
# is Capture connection there (Restart and Quit are on its sheet); with the server off the desktop's own notification says
# why where notify-send is, and nothing opens on a server that is not there
Icon.HAS_MENU, Icon.HAS_NOTIFICATION = False, False
plain = cap.start_tray(Sender(), threading.Event(), args)
defaults = [i.text for i in plain.menu.items if getattr(i, "default", False)]
check("on a tray with no menu a click opens Capture connection, the sheet with Restart and Quit", defaults == ["캡처 연결"], defaults)
ran, opened_urls = [], []
real_which = __import__("shutil").which
real_run = __import__("subprocess").run
sys.modules["webbrowser"] = types.SimpleNamespace(open=lambda url: opened_urls.append(url))
try:
    __import__("shutil").which = lambda name: "/usr/bin/" + name
    __import__("subprocess").run = lambda cmd, **k: ran.append(cmd)
    cap.server_up = lambda url, timeout=1.5: False
    [i for i in plain.menu.items if i.text == "캡처 연결"][0].action(plain, None)
    said_by_desktop = list(ran)
    __import__("shutil").which = lambda name: None   # no notify-send either: the browser's page is all that can say it
    [i for i in plain.menu.items if i.text == "캡처 연결"][0].action(plain, None)
finally:
    __import__("shutil").which, __import__("subprocess").run, cap.server_up = real_which, real_run, real_up
    if real_browser is not None:
        sys.modules["webbrowser"] = real_browser
    Icon.HAS_MENU, Icon.HAS_NOTIFICATION = True, True
check("...with the server off the desktop's notification says why, and nothing opens on it",
      len(said_by_desktop) == 1 and said_by_desktop[0][0] == "notify-send" and opened_urls[:1] == ["http://127.0.0.1:8777/"]
      and len(opened_urls) == 1, (said_by_desktop, opened_urls))

# Under the desktop app, which starts its server and this program together: before the server first answered the state says
# it is starting, in grey, not that it is not connected, in red (the server's 10 to 15 s are no fault)
os.environ["SIDENOTE_SUPERVISED"] = "1"
try:
    app_sender = Sender()
    app_sender.connected = False
    app_icon = cap.start_tray(app_sender, threading.Event(), args)
    state = lambda: [r for r in cap.tray_rows(app_icon.menu) if not r["sep"] and not r["enabled"] and r["checked"] is None][0]   # noqa: E731
    before = (state()["text"], state()["tone"])
    app_sender.told.set()                  # it has answered once: gone again now is a server down
    after = (state()["text"], state()["tone"])
finally:
    del os.environ["SIDENOTE_SUPERVISED"]
check("under the app, before its server first answered: starting, in grey", before == ("시작하는 중", "idle"), before)
check("...and once it has answered, a server gone is said as before, in red", after == ("서버에 연결되지 않음", "down"), after)

print(f"\n==== {len(OK)} passed, {len(BAD)} failed ====")
sys.exit(1 if BAD else 0)
