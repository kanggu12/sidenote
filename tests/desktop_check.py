"""Sidenote on one PC without Docker (desktop/app.py): the server's environment on the host, the data folder on each
system, the capped log files, the port check, the watch that starts a stopped child again and stops when the capture
program is quit, the `python -c` the Windows app stands in for, the whole start and stop on a spare port with
stand-in models, and the capture program alone (desktop/capture_main.py): its `-c`, its --check and its own options.

    .venv/bin/python tests/desktop_check.py
"""
import http.server
import io
import json
import os
import random
import re
try:
    import resource                  # what a process may hold; Windows has none
except ImportError:
    resource = None
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]   # the repository: this file is in tests/
sys.path.insert(0, str(ROOT))
PASS, FAIL = [], []


def check(name, ok, detail=""):
    (PASS if ok else FAIL).append(name)
    print(f"  {'ok' if ok else 'FAIL'} {name}" + (f": {detail}" if detail and not ok else ""))


from desktop import app  # noqa: E402


def quiet_port() -> int:
    """A free port with free ones after it, below those the system hands out for outgoing connections: the app takes the next
    port when another account has the first, and one of those was in use a moment later."""
    for port in random.sample(range(20000, 30000), 200):
        if all(app.port_free(port + i) for i in range(4)):
            return port
    return app.free_port()

print("[the server's environment on the host]")
env = app.server_env({"PATH": "/bin"}, Path("/data/sn"), 8800)
check("the model is this PC's Ollama, which the panel may pull into; search and code runs are off; loopback only",
      env["SIDENOTE_LOCAL_URL"] == "http://127.0.0.1:11434/v1" and env["SIDENOTE_LOCAL_PULL"] == "1"
      and env["SIDENOTE_DESKTOP"] == "1"
      and env["SIDENOTE_SEARCH_URL"] == ""
      and env["SIDENOTE_RUNNER_URL"] == "" and env["SIDENOTE_TRUST_GATEWAY"] == "0", env)
check("the logs and the speech model go in the data folder, and the port is the one asked for",
      env["SIDENOTE_LOG_DIR"] == str(Path("/data/sn/logs")) and env["HF_HOME"] == str(Path("/data/sn/hf"))
      and env["SIDENOTE_PORT"] == "8800" and env["PATH"] == "/bin", env)
mine = app.server_env({"SIDENOTE_LOCAL_URL": "http://10.0.0.5:8000/v1", "SIDENOTE_SEARCH_URL": "http://searx/search"},
                      Path("/d"), 8777)
check("a setting already in the environment wins over the default",
      mine["SIDENOTE_LOCAL_URL"] == "http://10.0.0.5:8000/v1" and mine["SIDENOTE_SEARCH_URL"] == "http://searx/search")
with tempfile.TemporaryDirectory() as bins:
    def tool(name):
        f = Path(bins) / (name + (".exe" if sys.platform == "win32" else ""))
        f.write_text("")
        f.chmod(0o755)
    check("no agent CLI on the PATH: the agent is left to the server's default",
          "SIDENOTE_AGENT" not in app.server_env({"PATH": bins}, Path("/d"), 1))
    tool("codex")
    check("Codex alone: the agent is Codex", app.server_env({"PATH": bins}, Path("/d"), 1).get("SIDENOTE_AGENT") == "codex")
    tool("claude")
    check("Claude Code and Codex both: Claude Code", app.server_env({"PATH": bins}, Path("/d"), 1).get("SIDENOTE_AGENT")
          == "claude-code")
    check("...and SIDENOTE_AGENT, when set, wins", app.server_env({"PATH": bins, "SIDENOTE_AGENT": "off"}, Path("/d"), 1)
          ["SIDENOTE_AGENT"] == "off")
    # An analyzer mode that names its agent keeps it: the CLI found was set over it, and the server ran Claude Code for a PC
    # set to the Anthropic API
    modes = [app.server_env({"PATH": bins, "SIDENOTE_ANALYZER": m}, Path("/d"), 1).get("SIDENOTE_AGENT") for m in ("cli", "api", "Claude", "mock")]
    check("...and not over an analyzer mode that names its own agent (cli, api, claude, mock)", modes == [None, None, None, None], modes)
    # The CLI's full path for the agent by every name the server takes for it (server/config.py), SIDENOTE_CLAUDE's too:
    # on Windows the server cannot start claude.cmd by its bare name, and the panel said "Not installed"
    claude, codex = shutil.which("claude", path=bins), shutil.which("codex", path=bins)
    named = [({"SIDENOTE_AGENT": "claude"}, claude), ({"SIDENOTE_AGENT": "cli"}, claude),
             ({"SIDENOTE_AGENT": "claude-cli"}, claude), ({"SIDENOTE_AGENT": " Claude-Code "}, claude),
             ({"SIDENOTE_AGENT": "CODEX"}, codex),
             ({"SIDENOTE_CLAUDE": "claude-code"}, claude), ({"SIDENOTE_CLAUDE": "Codex"}, codex),
             ({"SIDENOTE_AGENT": "no-such-agent"}, claude),     # the server runs Claude Code for a name it does not know
             ({"SIDENOTE_AGENT": "off"}, None), ({"SIDENOTE_AGENT": "API"}, None), ({"SIDENOTE_AGENT": "mock"}, None),
             ({"SIDENOTE_CLAUDE": "anthropic-api"}, None)]      # no CLI to find for those
    got = [app.server_env({"PATH": bins, **given}, Path("/d"), 1).get("SIDENOTE_AGENT_BIN") for given, _ in named]
    check("the agent's CLI by its full path under each of the agent's names, in any case, and none for an agent with no CLI",
          got == [want for _, want in named], [(given, path) for (given, want), path in zip(named, got) if path != want])
    kept = [app.server_env({"PATH": bins, "SIDENOTE_AGENT": "claude-code", name: "/opt/claude/bin/claude"}, Path("/d"), 1)
            for name in ("SIDENOTE_AGENT_BIN", "SIDENOTE_CLAUDE_BIN")]
    check("...and a CLI path already given, under either of its names, is the one the server gets",
          kept[0]["SIDENOTE_AGENT_BIN"] == "/opt/claude/bin/claude" and "SIDENOTE_AGENT_BIN" not in kept[1], kept)
# The app's reading of the agent's name against the server's own (server/config.py, read again for each setting in a
# process of its own), so the two cannot part: the analyzer modes that name an agent, and no setting at all, included
settings = ([given for given, _ in named] + [{"SIDENOTE_ANALYZER": a} for a in ("api", "claude", "cli", "Mock", "local", "x")]
            + [{}])
server_read = ("import importlib, json, os, sys\nimport server.config as c\nout = []\n"
               "for env in json.loads(sys.argv[1]):\n"
               "    for k in ('SIDENOTE_AGENT', 'SIDENOTE_CLAUDE', 'SIDENOTE_ANALYZER'):\n        os.environ.pop(k, None)\n"
               "    os.environ.update(env)\n    out.append(importlib.reload(c).CONFIG.agent)\nprint(json.dumps(out))\n")
done = subprocess.run([sys.executable, "-c", server_read, json.dumps(settings)], cwd=str(ROOT), capture_output=True,
                      text=True, timeout=60)
theirs = json.loads(done.stdout) if done.returncode == 0 else done.stderr[-300:]
ours = [app.agent_of(given) for given in settings] if hasattr(app, "agent_of") else None
check("...the agent named as the server reads the name, for every setting above and with none",
      ours == theirs, [(given, mine, server) for given, mine, server in zip(settings, ours or [], theirs) if mine != server]
      if isinstance(theirs, list) else theirs)
check("the speech decoder's threads follow SIDENOTE_WHISPER_THREADS",
      app.server_env({"SIDENOTE_WHISPER_THREADS": "2"}, Path("/d"), 1)["OMP_NUM_THREADS"] == "2")

from types import SimpleNamespace  # noqa: E402
from server import agents  # noqa: E402
hints = [agents.login_hint(SimpleNamespace(agent=a, desktop=d)) for a, d in
         (("claude-code", True), ("codex", True), ("claude-code", False))]
check("the panel's sign-in direction is the CLI's own in the app, the launcher's otherwise",
      hints == ["claude", "codex login", "./sidenote login"], hints)

with mock.patch.object(sys, "platform", "linux"), mock.patch.dict(os.environ, {"LANG": "ko_KR.UTF-8", "SIDENOTE_LANG": "ko"}, clear=True):
    ko = app.t("The Sidenote server did not start")
with mock.patch.object(sys, "platform", "linux"), mock.patch.dict(os.environ, {"LANG": "ko_KR.UTF-8"}, clear=True):
    en = app.t("The Sidenote server did not start")
check("the app's problems are in English, and in Korean when SIDENOTE_LANG says ko: a Korean locale alone is not read",
      ko.startswith("Sidenote 서버") and en.startswith("The Sidenote server"), (ko, en))
# every title and every word tell() is given, read off the app's own calls: one left out showed in English in a Korean page
said = re.findall(r'\bt\("([^"]+)"', (ROOT / "desktop" / "app.py").read_text(encoding="utf-8").split("def tell(", 1)[1])
check("every problem the app can show has its Korean", said and all(app.KO.get(m) for m in said),
      [m for m in said if not app.KO.get(m)])

print("[the data folder on each system]")
# the home folder as the patched environment gives it, so the expectation is worked out the same way on every system
for platform, environ, want in (
        ("win32", {"LOCALAPPDATA": r"C:\Users\a\AppData\Local"}, lambda: Path(r"C:\Users\a\AppData\Local") / "Sidenote"),
        ("linux", {"XDG_DATA_HOME": "/home/a/.data"}, lambda: Path("/home/a/.data") / "sidenote"),
        # Path.home() reads HOME, or USERPROFILE on Windows (where this runs in CI too)
        ("linux", {"HOME": "/home/a", "USERPROFILE": "/home/a"}, lambda: Path.home() / ".local" / "share" / "sidenote"),
        ("darwin", {"HOME": "/Users/a", "USERPROFILE": "/Users/a"},
         lambda: Path.home() / "Library" / "Application Support" / "Sidenote"),
        ("linux", {"SIDENOTE_DATA_DIR": "/srv/sidenote"}, lambda: Path("/srv/sidenote"))):
    with mock.patch.object(sys, "platform", platform), mock.patch.dict(os.environ, environ, clear=True):
        got, expected = app.data_dir(), want()
    check(f"{platform} with {sorted(environ)}: {expected}", got == expected, got)

print("[the capped log files]")
with tempfile.TemporaryDirectory() as d:
    log = app.CappedLog(Path(d) / "x.log", cap=100)
    for i in range(30):
        log.write(f"line {i:02d}\n".encode())
    log.close()
    files = sorted(p.name for p in Path(d).iterdir())
    total = sum(p.stat().st_size for p in Path(d).iterdir())
    check("a full file becomes .1 and a new one starts: two files at most", files == ["x.log", "x.log.1"], files)
    check("...so what is kept stays within twice the cap", total <= 2 * 100 + 8, total)
    check("...and the newest line is in the live file",
          (Path(d) / "x.log").read_text().rstrip().endswith("line 29"), (Path(d) / "x.log").read_text())

print("[the port check]")
import socket  # noqa: E402
with socket.socket() as s:
    s.bind(("127.0.0.1", 0))
    s.listen()
    busy = s.getsockname()[1]
    check("a port something listens on is not free", not app.port_free(busy))
free = app.free_port()
check("a port nothing listens on is free", app.port_free(free))

print("[SIDENOTE_PORT, read as the server reads it]")
# The app itself with one that names no port: it goes on with 8777, where it ended in a traceback before its log or a
# window (the Windows app has no console, so nothing was seen); and with one that does, its help names that as the default
said = {raw: subprocess.run([sys.executable, "-m", "desktop", "--help"], cwd=str(ROOT), capture_output=True, text=True,
                            timeout=60, env={**os.environ, "SIDENOTE_PORT": raw}) for raw in ("abc", "8790.0")}
words = {raw: " ".join(done.stdout.split()) for raw, done in said.items()}   # argparse wraps its lines where it likes
check("a SIDENOTE_PORT that names no port leaves the app on 8777, and one that does is the default its help names",
      said["abc"].returncode == 0 and "(default 8777:" in words["abc"]
      and said["8790.0"].returncode == 0 and "(default 8790:" in words["8790.0"],
      {raw: (done.returncode, done.stderr.strip()[-200:] or words[raw][-160:]) for raw, done in said.items()})
read_port = getattr(app, "port_setting", None)
raws = ("", " 8790 ", "8791.0", "abc", "0", "70000", "-1", "inf", "nan")
ports = [read_port({"SIDENOTE_PORT": raw}) for raw in raws] if read_port else None
check("...a port's number taken, spaces round it and 8791.0 too, and a word, 0, 70000, -1, inf and nan read as 8777",
      ports == [8777, 8790, 8791, 8777, 8777, 8777, 8777, 8777, 8777], ports)

print("[the watch over the children]")


class Fake:
    """A child whose exit codes come from a list: None while it runs."""

    def __init__(self, name, codes):
        self.name, self.codes, self.started = name, list(codes), []
        self.log = mock.Mock(path=Path("/nonexistent"))
        self.ended, self.leaving = None, False

    def exited(self):
        if self.ended is None and self.codes:
            self.ended = self.codes.pop(0)
        return self.ended

    def start(self, *extra):
        self.started.append(extra)
        self.ended = None

    def given_up(self):
        return len(self.started) >= 3


log = mock.Mock()
with mock.patch.object(app.time, "sleep", lambda s: None), mock.patch.object(app, "tell", lambda *a, **k: None), \
        mock.patch.object(app, "say", lambda *a, **k: None):
    server, cap = Fake("server", [None, -9, None, None]), Fake("capture", [None, None, app.CAPTURE_RESTART, None, 0])
    code = app.watch(server, cap, None, log)
    check("a server that stops is started again", server.started == [()], server.started)
    check("a capture program that asks for a restart is started again, as resumed", cap.started == [("--resumed",)],
          cap.started)
    check("...and quitting it ends the watch with 0", code == 0, code)
    server, cap = Fake("server", [1, 1, 1, 1, 1]), Fake("capture", [None] * 9)
    check("a server that keeps stopping is given up on, with 1", app.watch(server, cap, None, log) == 1)
    server = Fake("server", [None, None, None])
    crash = Fake("capture", [None, 3, None, 3, None, 3, None, 3])
    check("so is a capture program that keeps failing", app.watch(server, crash, None, log) == 1)
    server, last = Fake("server", [None] * 9), Fake("capture", [None] * 9)
    last.leaving = True
    check("on a Mac a capture program that says it was quit ends the watch while it still runs",
          app.watch(server, last, None, log) == 0 and last.ended is None and not last.started, (last.ended, last.started))

print("[the capture program's side of it]")
sys.path.insert(0, str(ROOT / "client"))
import capture  # noqa: E402
check("the capture program asks for a restart with the exit code this program waits for",
      capture.SUPERVISED_RESTART == app.CAPTURE_RESTART, (capture.SUPERVISED_RESTART, app.CAPTURE_RESTART))
for platform, environ, runs in (("win32", {}, True), ("linux", {"DISPLAY": ":0"}, True),
                                ("linux", {"DISPLAY": ":0", "WAYLAND_DISPLAY": "wayland-0"}, True),
                                ("linux", {}, False), ("darwin", {}, True)):
    with mock.patch.object(sys, "platform", platform), mock.patch.dict(os.environ, environ, clear=True):
        ok_here, note = app.capture_supported()
    check(f"capture on {platform} with {sorted(environ)}: {'started' if runs else 'not started, and why'}",
          ok_here == runs and (runs or bool(note)) and (("WAYLAND_DISPLAY" in environ) == ("Wayland" in note)),
          (ok_here, note))

with mock.patch.object(sys, "platform", "darwin"):
    check("on macOS the app says where Screen Recording is allowed and that it covers the sound too",
          all(w in app.capture_supported()[1] for w in ("Screen Recording", "the sound this Mac plays")), app.capture_supported())

# Its connection to the server: past a proxy set for the internet, and to no other account's server on the port
class Ingest(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        asked.append(self.path)
        body = json.dumps({"ok": True, "instance": "hers"}).encode()
        self.send_response(200)
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_CONNECT(self):
        asked.append("CONNECT " + self.path)
        self.send_error(502)

    def log_message(self, *_):
        pass


asked = []
ingest = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Ingest)
threading.Thread(target=ingest.serve_forever, daemon=True).start()
here = f"127.0.0.1:{ingest.server_address[1]}"
for what, environ, want in (("a proxy set", {"http_proxy": f"http://{here}", "no_proxy": "example.com"}, ["/ingest"]),
                            ("its own app's server", {"SIDENOTE_INSTANCE": "hers"}, ["/health", "/ingest"]),
                            ("another account's server on the port", {"SIDENOTE_INSTANCE": "his"}, ["/health"])):
    asked.clear()
    with mock.patch.dict(os.environ, environ):
        try:
            capture.Sender(f"ws://{here}/ingest")._ensure()
        except Exception:                # the stand-in speaks no websocket: what it was asked is what counts
            pass
    check(f"the capture program with {what}: {'connects to it directly' if want[-1] == '/ingest' else 'does not connect'}", asked == want, asked)
ingest.shutdown()
ingest.server_close()

print("[the order the app ends in on a Mac: the process macOS counts as the app last]")
if sys.platform == "win32":
    print("  skipped: it runs on Linux and macOS here")
else:
    with tempfile.TemporaryDirectory() as d:
        said = Path(d) / "said"
        # a program of the capture's kind that is quit at once, and the app over it, whose close-down takes a second
        (Path(d) / "child.py").write_text(
            "import os, sys, time\nsys.platform = 'darwin'\nimport capture\ntime.sleep(0.5)\ncapture.leave_last()\n"
            f"open({str(said)!r}, 'a').write('icon gone ' + str(os.getppid() != int(os.environ['SIDENOTE_APP_PARENT'])) + chr(10))\n")
        (Path(d) / "app.py").write_text(
            "import os, sys, time\nfrom pathlib import Path\nfrom unittest import mock\nfrom desktop import app\nsys.platform = 'darwin'\napp._PRCTL = None\n"
            f"cap = app.Child('capture', [sys.executable, {str(Path(d) / 'child.py')!r}], {{**os.environ, 'SIDENOTE_SUPERVISED': '1'}}, mock.Mock())\n"
            "app.told_of_a_quit(cap)\ncap.start()\nserver = mock.Mock(exited=lambda: None)\n"
            f"code = app.watch(server, cap, None, app.CappedLog(Path({str(Path(d) / 'app.log')!r})))\ntime.sleep(1)\n"
            f"open({str(said)!r}, 'a').write(f'app ends {{code}} ' + str(cap.exited()) + chr(10))\n")
        done = subprocess.run([sys.executable, str(Path(d) / "app.py")], cwd=str(ROOT), capture_output=True, text=True, timeout=60,
                              env={**os.environ, "PYTHONPATH": os.pathsep.join([str(ROOT), str(ROOT / "client")])})
        app.wait_for(lambda: said.is_file() and "icon" in said.read_text(), timeout=10, every=0.05)
        lines = said.read_text().splitlines() if said.is_file() else []
        check("quit from its icon, the app closes down first and the icon's process ends after it",
              lines == ["app ends 0 None", "icon gone True"], (lines, done.stderr[-400:]))

# The whole of run() over stand-ins for its children: what each is started with, and what the end does with each
class Started:
    def __init__(self, name, cmd, env, log, asked_code=None):
        self.name, self.cmd, self.env, self.log, self.leaving, self.up = name, cmd, env, log, False, False
        kids[name] = self

    def start(self, *more):
        self.up = True

    def exited(self):
        return None

    def stop(self, timeout=10, ask=None):
        ends.append(self.name)


def leaves(child) -> None:
    child.leaving = True


def stopped(*_):
    raise KeyboardInterrupt


for what, told, watched, asked in (("quit from its icon as the app starts", leaves, None, []), ("the app stopped from outside", lambda c: None, stopped, ["quit"])):
    kids, ends = {}, []
    with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"SIDENOTE_DATA_DIR": d, "SIDENOTE_ANALYZER": "local", "OLLAMA_HOST": "192.0.2.7"}), \
            mock.patch.multiple(app, Child=Started, told_of_a_quit=told, watch=watched or app.watch, _stop_on_signals=lambda: None, _more_files=lambda: None, port_free=lambda p: True,
                                ollama_needed=lambda e: True, ollama_binary=lambda p: "/opt/ollama", capture_supported=lambda: (True, ""),
                                health=lambda p, timeout=1.5: {"instance": app.instance_of(Path(d))} if "server" in kids and kids["server"].up else None,
                                ask_capture_to_quit=lambda p: (ends.append("quit"), leaves(kids["capture"])), ask_server_to_stop=lambda p, t: True):
        code = app.run(app.argparse.Namespace(port=8777, no_browser=True, no_capture=False))
        for kid in kids.values():
            kid.log.close()              # Windows removes no file that is open
    check(f"{what}: the capture program, which ends last on a Mac, is {'asked to quit' if asked else 'not asked again'} and never ended by force",
          code == 0 and ends == [*asked, "server", "ollama"], (code, ends))
check("...and Ollama is started where the server looks for it", "OLLAMA_HOST" not in kids["ollama"].env and kids["ollama"].env["OLLAMA_NOPRUNE"] == "1")

print("[the PATH of an app opened from the Finder or a desktop's menu]")
with tempfile.TemporaryDirectory() as d:
    home, shell_dir = Path(d) / "home", Path(d) / "from-the-shell"
    (home / ".local" / "bin").mkdir(parents=True)
    shell_dir.mkdir()
    short = os.pathsep.join(["/usr/bin", "/bin"])
    not_a_tty = io.StringIO()
    with mock.patch.object(sys, "platform", "darwin"), mock.patch.object(app, "FROZEN", True), \
            mock.patch.object(sys, "stdin", not_a_tty), mock.patch.object(app, "login_env", return_value={"PATH": str(shell_dir)}):
        got = app.server_env({"PATH": short, "HOME": str(home)}, Path("/d"), 1)["PATH"].split(os.pathsep)
        again = app.widen_path({"PATH": os.pathsep.join(got), "HOME": str(home)}).split(os.pathsep)
    check("the login shell's folders and the agents' installers' come after the short PATH, those that exist",
          got[:2] == ["/usr/bin", "/bin"] and str(shell_dir) in got and str(home / ".local" / "bin") in got
          and str(home / ".npm-global" / "bin") not in got, got)
    check("...without adding a folder twice", again == got, again)
    tty = mock.Mock()
    tty.isatty.return_value = True
    with mock.patch.object(sys, "platform", "darwin"), mock.patch.object(sys, "stdin", tty), \
            mock.patch.object(app, "login_env", side_effect=AssertionError("asked")):
        app.widen_path({"PATH": short, "HOME": str(home)})
    check("...and in a terminal the shell is not asked: the PATH is its already", True)
    with mock.patch.object(sys, "platform", "win32"):
        check("...and on Windows a double-click has the whole PATH, left as it is",
              app.widen_path({"PATH": short, "HOME": str(home)}) == short)
    check("run from a checkout, the server's PATH is the one given",
          app.server_env({"PATH": short, "HOME": str(home)}, Path("/d"), 1)["PATH"] == short)
    if os.name != "nt":
        talky = Path(d) / "talky-shell"
        talky.write_text('#!/bin/sh\necho "welcome back"\nexport PATH=/from/rc:$PATH SIDENOTE_LOCAL_MODEL="gemma4:e4b" '
                         'CLAUDE_CONFIG_DIR="$HOME/work login" https_proxy=http://proxy:3128 ANTHROPIC_API_KEY=key SIDENOTE_STOP_TOKEN=x '
                         'EDITOR=vi\neval "$2"\n')
        talky.chmod(0o755)
        said = app.login_env({"SHELL": str(talky), "PATH": "/usr/bin:/bin", "HOME": str(home)})
        check("the login shell's PATH is read past what its start-up files print", said.get("PATH") == "/from/rc:/usr/bin:/bin", said)
        check("...with the settings of Sidenote's, the CLIs' folders and the proxy it sets, and nothing else (no API key, which "
              "would bill where the plan answers)", {k: v for k, v in said.items() if k != "PATH"} ==
              {"SIDENOTE_LOCAL_MODEL": "gemma4:e4b", "CLAUDE_CONFIG_DIR": f"{home}/work login", "https_proxy": "http://proxy:3128"}, said)
        # an alias of the person's for the words it is asked with, a SOCKS proxy the CLIs and Python's requests cannot use, and
        # where the `ollama` command asks, which the Ollama this app starts would listen on
        talkier = Path(d) / "aliased-shell"
        talkier.write_text('#!/bin/bash\nshopt -s expand_aliases\nalias grep="grep --color=always" env=false\n'
                           'export all_proxy=socks5://127.0.0.1:1080 http_proxy=http://proxy:3128 OLLAMA_HOST=192.0.2.7\neval "$2"\n')
        talkier.chmod(0o755)
        said = app.login_env({"SHELL": str(talkier), "PATH": "/usr/bin:/bin", "HOME": str(home)})
        check("...past its aliases, and with neither a SOCKS proxy nor the address its ollama command asks",
              {k: v for k, v in said.items() if k != "PATH"} == {"http_proxy": "http://proxy:3128"}, said)
        mine = {"SHELL": str(talky), "PATH": "/usr/bin:/bin", "HOME": str(home), "SIDENOTE_LOCAL_MODEL": "its own"}
        with mock.patch.dict(os.environ, mine, clear=True), mock.patch.object(app, "opened_from_a_desktop", return_value=True):
            app.adopt_login_env()
            held, asked = dict(os.environ), []
            with mock.patch.object(app, "login_env", side_effect=lambda e: asked.append(1) or {}), mock.patch.object(app, "FROZEN", True), \
                    mock.patch.object(sys, "stdin", not_a_tty):
                served = app.server_env(os.environ, Path("/d"), 1)
        check("...an app opened from a desktop takes them, what it was given itself first, and asks the shell once",
              held["SIDENOTE_LOCAL_MODEL"] == "its own" and held["https_proxy"] == "http://proxy:3128" and not asked
              and "SIDENOTE_LOGIN_PATH" not in served, [held, asked])
        slow = Path(d) / "slow-shell"
        slow.write_text("#!/bin/sh\nsleep 30\n")
        slow.chmod(0o755)
        t0 = time.time()
        check("...and a shell that never answers costs 5 s at most, and gives nothing",
              app.login_env({"SHELL": str(slow), "PATH": "/usr/bin:/bin", "HOME": str(home)}) == {}
              and time.time() - t0 < 8, round(time.time() - t0, 1))

print("[a child of the app once the app is gone, where no PR_SET_PDEATHSIG ends it (macOS)]")


def alive(pid: int) -> bool:
    """Whether the process runs: one that ended and waits to be reaped (a zombie) does not."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    state = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
    return bool(state) and not state.startswith("Z")


if os.name != "nt":
    # the app (middle) starts a child that watches for it, says the child's pid, and ends two seconds later
    child_code = ("import os, sys, time; sys.path.insert(0, os.environ['CHECKOUT']); from desktop import app; "
                  "app._end_with_parent(0.2); time.sleep(30)")
    middle_code = ("import os, subprocess, sys, time\n"
                   "child = subprocess.Popen([sys.executable, '-c', os.environ['CHILD_CODE']],\n"
                   "                         env={**os.environ, 'SIDENOTE_APP_PARENT': str(os.getpid())})\n"
                   "print(child.pid, flush=True)\n"
                   "time.sleep(2)\n")
    middle = subprocess.Popen([sys.executable, "-c", middle_code], stdout=subprocess.PIPE, text=True,
                              env={**os.environ, "CHECKOUT": str(ROOT), "CHILD_CODE": child_code})
    pid = int(middle.stdout.readline())
    time.sleep(1.0)
    check("while the app runs its child goes on", alive(pid))
    middle.wait(timeout=10)
    t0 = time.time()
    while alive(pid) and time.time() - t0 < 5:
        time.sleep(0.1)
    check("...and once the app is gone the child ends itself within a second or so", not alive(pid),
          f"still running after {time.time() - t0:.1f} s")
    if alive(pid):
        os.kill(pid, signal.SIGKILL)

print("[Ollama on the widened PATH, and ended with the app where nothing else ends it]")
with tempfile.TemporaryDirectory() as d:
    brew = Path(d) / "opt-homebrew-bin"
    brew.mkdir()
    fake = brew / "ollama"            # as on a Mac: shutil.which adds no .exe once sys.platform says darwin
    fake.write_text("")
    fake.chmod(0o755)
    with mock.patch.object(sys, "platform", "darwin"), mock.patch.dict(os.environ, {"PATH": "/usr/bin:/bin"}):
        check("the app finds Ollama on the server's PATH, where the Finder's own has no Homebrew",
              app.ollama_binary(str(brew)) == str(fake), app.ollama_binary(str(brew)))

if os.name != "nt":
    # the app (middle) starts a guard over a long sleep, says the sleep's pid once it runs, and ends two seconds later
    guarded_code = ("import os, subprocess, sys, time\n"
                    "sys.path.insert(0, os.environ['CHECKOUT'])\n"
                    "from desktop import app\n"
                    "sys.exit(app.guard([sys.executable, '-c', 'import os, time; print(os.getpid(), flush=True); time.sleep(30)'], every=0.2))\n")
    middle_code = ("import os, subprocess, sys, time\n"
                   "subprocess.Popen([sys.executable, '-c', os.environ['GUARD_CODE']],\n"
                   "                 env={**os.environ, 'SIDENOTE_APP_PARENT': str(os.getpid())})\n"
                   "time.sleep(2)\n")
    middle = subprocess.Popen([sys.executable, "-c", middle_code], stdout=subprocess.PIPE, text=True,
                              env={**os.environ, "CHECKOUT": str(ROOT), "GUARD_CODE": guarded_code})
    guarded = int(middle.stdout.readline())
    time.sleep(1.0)
    check("a program the guard runs goes on while the app runs", alive(guarded))
    middle.wait(timeout=10)
    t0 = time.time()
    while alive(guarded) and time.time() - t0 < 5:
        time.sleep(0.1)
    check("...and ends once the app is gone", not alive(guarded), f"still running after {time.time() - t0:.1f} s")
    if alive(guarded):
        os.kill(guarded, signal.SIGKILL)
    # the app's own stop: SIGTERM to the guard ends the program it runs
    guard = subprocess.Popen([sys.executable, "-c", guarded_code], stdout=subprocess.PIPE, text=True,
                             env={**os.environ, "CHECKOUT": str(ROOT)})
    inner = int(guard.stdout.readline())
    guard.terminate()
    guard.wait(timeout=10)
    t0 = time.time()
    while alive(inner) and time.time() - t0 < 5:
        time.sleep(0.1)
    check("...and with the guard when the app stops it", not alive(inner))
    if alive(inner):
        os.kill(inner, signal.SIGKILL)

print("[the app's language]")
# SIDENOTE_LANG, else English, whatever the system speaks: the Mac's own list of languages is not read
with mock.patch.object(sys, "platform", "darwin"), mock.patch.dict(os.environ, {"LANG": "ko_KR.UTF-8"}, clear=True), \
        mock.patch.object(app.subprocess, "run", side_effect=AssertionError("the system's languages are not read")):
    check("with no SIDENOTE_LANG it speaks English, a Korean Mac or locale aside", app.ui_lang() == "en", app.ui_lang())
with mock.patch.dict(os.environ, {"SIDENOTE_LANG": "ko"}, clear=True):
    check("...and Korean when SIDENOTE_LANG says so", app.ui_lang() == "ko", app.ui_lang())

print("[python -c, as the Windows app runs it for the tray menu]")
out = io.StringIO()
with mock.patch.object(sys, "stdout", out), mock.patch.object(sys, "argv", ["sidenote"]):
    app.python_c("import sys; print(sys.argv[1:], __name__)", ["{\"rows\": []}", "x"])
check("the code runs as __main__ with its arguments in sys.argv", out.getvalue().strip() == "['{\"rows\": []}', 'x'] __main__",
      out.getvalue())
with mock.patch.object(app, "FROZEN", True), mock.patch.object(app, "python_c", lambda code, argv: (code, argv)):
    handed = app.main(["-c", "print(1)", "a"])
check("the built app hands `-c CODE ARGS` to it", handed == ("print(1)", ["a"]), handed)
with mock.patch.object(sys, "stderr", io.StringIO()):
    try:
        app.main(["-c", "print(1)"])
        refused = False
    except SystemExit as exc:
        refused = exc.code == 2
check("...and from a checkout, where python itself runs -c, it is an unknown option", refused)

print("[Ollama is started only when it is meant to be here and is not]")
check("not for the stand-in models", not app.ollama_needed({"SIDENOTE_ANALYZER": "mock",
                                                            "SIDENOTE_LOCAL_URL": "http://127.0.0.1:11434/v1"}))
check("not for a model server somewhere else",
      not app.ollama_needed({"SIDENOTE_LOCAL_URL": "http://10.0.0.5:11434/v1"}))

for said, kept in (("192.0.2.7", False), ("127.0.0.1:12345", False), ("http://gpu.lan:11434", False), ("http://0.0.0.0", False), ("a:b:c", False), ("[::1]:11434", False),
                   ("0.0.0.0", True), ("127.0.0.1:11434", True), ("http://0.0.0.0:11434", True), (":11434", True), ("[::]:11434", True)):
    got = app.ollama_env({"OLLAMA_HOST": said, "OLLAMA_KEEP_ALIVE": "1h"})
    check(f"the Ollama it starts listens where the server looks for it: OLLAMA_HOST={said} {'stays' if kept else 'is left out'}",
          got.get("OLLAMA_HOST") == (said if kept else None) and got["OLLAMA_KEEP_ALIVE"] == "1h" and got["OLLAMA_NOPRUNE"] == "1", got)

print("[the whole start and stop, on a spare port with stand-in models]")
if sys.platform == "win32":
    print("  skipped: the start and stop run on Linux and macOS here; CI starts the Windows app with --check")
else:
    port = app.free_port()
    with tempfile.TemporaryDirectory() as d:
        env = dict(os.environ, SIDENOTE_ANALYZER="mock", SIDENOTE_TRANSCRIBER="null", SIDENOTE_DATA_DIR=d)
        proc = subprocess.Popen([sys.executable, "-m", "desktop", "--port", str(port), "--no-browser", "--no-capture"],
                                cwd=str(ROOT), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_NOFILE, (256, resource.getrlimit(resource.RLIMIT_NOFILE)[1])))
        app_log_file = Path(d) / "logs" / "app.log"
        seen = lambda: app_log_file.read_text() if app_log_file.is_file() else ""   # noqa: E731
        up = app.wait_for(lambda: app.health(port) is not None, timeout=60)
        check("the server answers on the port", bool(up))
        # the server is killed only after this program has seen it up: a server that dies before that never started
        check("...and the program has seen it up", app.wait_for(lambda: "the server is up" in seen(), timeout=30), seen())
        first = app.health(port) or {}
        check("...as Sidenote, with the stand-in models", first.get("analyzer") == "mock", first)
        servers = subprocess.run(["pgrep", "-f", f"desktop --serve --port {port}"], capture_output=True, text=True).stdout.split()
        check("the server is a child process of its own", len(servers) == 1, servers)
        if servers and sys.platform.startswith("linux"):
            files = next(line.split()[3] for line in Path(f"/proc/{servers[0]}/limits").read_text().splitlines() if line.startswith("Max open files"))
            check("...which may hold as many files and connections as it counts on, where the app was given 256", int(files) >= 4096, files)
        if servers:
            os.kill(int(servers[0]), signal.SIGKILL)
        time.sleep(2)
        again = app.wait_for(lambda: app.health(port) is not None, timeout=60)
        check("a server that is killed is started again", bool(again))
        # Its stop route takes only the token the app started it with: a page, or anything else on this PC, gets a 403
        refused = []
        for headers in ({}, {"X-Sidenote-Stop": "not-the-token"}):
            try:
                urllib.request.build_opener(urllib.request.ProxyHandler({})).open(urllib.request.Request(
                    f"http://127.0.0.1:{port}/server/stop", data=b"", method="POST", headers=headers), timeout=5)
                refused.append("accepted")
            except urllib.error.HTTPError as exc:
                refused.append(exc.code)
        check("asked to stop with no token, or the wrong one, the server refuses and runs on",
              refused == [403, 403] and app.health(port) is not None, refused)
        proc.send_signal(signal.SIGTERM)
        try:
            proc.wait(30)
        except subprocess.TimeoutExpired:
            proc.kill()
        left = subprocess.run(["pgrep", "-f", f"desktop --serve --port {port}"], capture_output=True, text=True).stdout.split()
        check("SIGTERM stops it and its server: nothing is left running", proc.returncode == 0 and not left,
              f"exit {proc.returncode}, left {left}")
        logs = Path(d) / "logs"
        check("the logs are in the data folder: the server's own, what it printed, and this program's",
              all((logs / n).is_file() for n in ("server.log", "server-console.log", "app.log")),
              sorted(p.name for p in logs.iterdir()) if logs.is_dir() else "no logs folder")
        app_log = (logs / "app.log").read_text() if (logs / "app.log").is_file() else ""
        check("...and app.log says what happened", "the server is up" in app_log and "starting it again" in app_log
              and "stopped" in app_log, app_log)
        # The app asked its server to close down, so the server's own shutdown ran: on Windows it was killed before this
        server_log = (logs / "server.log").read_text() if (logs / "server.log").is_file() else ""
        events = (logs / "events.jsonl").read_text() if (logs / "events.jsonl").is_file() else ""
        check("the server closed down when the app asked, through its own shutdown (server_stop logged)",
              "asked to close down by the app" in server_log and '"server_stop"' in events,
              server_log[-400:] + events[-300:])
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        opener.open(f"http://127.0.0.1:{port}/health", timeout=1)
        check("the port is free again", False)
    except OSError:
        check("the port is free again", True)

def stand_in_server(port: int, clients: int, panels: int = 0):
    """A Sidenote /health on the port, as another copy's server answers it, with this many capture programs and
    panels."""
    class Health(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            body = json.dumps({"ok": True, "analyzer": "stand-in", "capture": {"clients": clients},
                               "panel_clients": panels}).encode()
            self.send_response(200)
            self.send_header("content-type", "application/json")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_):
            pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), Health)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def later(seconds: float, *steps) -> None:
    """Each step run in turn, `seconds` apart, beside what the check does meanwhile."""
    def go():
        for step in steps:
            time.sleep(seconds)
            step()
    threading.Thread(target=go, daemon=True).start()


print("[another copy holding the lock, as every system reads it (other_copy)]")
with tempfile.TemporaryDirectory() as d:
    data, log = Path(d), app.CappedLog(Path(d) / "app.log")
    port = app.free_port()
    url = f"http://127.0.0.1:{port}"
    held = app.only_one(data)
    check("a second hold of the lock is refused while the first is held", held is not None and app.only_one(data) is None)
    # a copy that runs, its capture program connected: the panel is all a start is for
    srv = stand_in_server(port, clients=1)
    t0 = time.monotonic()
    got, _ = app.other_copy(data, port, url, True, log)
    check("beside a copy that runs with its capture program, a start ends at once", got is None
          and time.monotonic() - t0 < 2, f"{got} after {time.monotonic() - t0:.1f} s")
    srv.shutdown()
    srv.server_close()
    # a copy closing down, its server still answering with no capture program, then gone, then the copy ended
    srv = stand_in_server(port, clients=0)
    later(1.0, lambda: (srv.shutdown(), srv.server_close()), held.close)
    got, _ = app.other_copy(data, port, url, True, log)
    check("beside a copy closing down whose server still answers, a start takes the lock once that copy ends",
          got is not None)
    if got is not None:
        got.close()
    # a copy that runs with no capture program at all: its server answering for STAYS_UP seconds says so
    held = app.only_one(data)
    srv = stand_in_server(port, clients=0)
    was, app.STAYS_UP = app.STAYS_UP, 1
    try:
        got, _ = app.other_copy(data, port, url, True, log)
    finally:
        app.STAYS_UP = was
    check("beside a copy that runs with no capture program, a start ends once its server has stayed up", got is None)
    srv.shutdown()
    srv.server_close()
    # The panel, from a start that is let open it (no_browser False): a copy that runs gets it at once; a copy that was
    # starting brings its own up, and only one that brings none (started with --no-browser) gets one from here. The
    # starting copy's server comes up after the first look is over, however long a closed port takes to answer it
    # (health waits up to 1.5 s).
    opens = []
    was = app.PANEL_WAIT
    with mock.patch.object(app.webbrowser, "open", side_effect=opens.append):
        app.PANEL_WAIT = 1.5
        try:
            srv = stand_in_server(port, clients=1, panels=1)
            app.other_copy(data, port, url, False, log)
            ran = list(opens)
            srv.shutdown()
            srv.server_close()
            del opens[:]
            box = {}
            later(2.0, lambda: box.update(srv=stand_in_server(port, clients=1, panels=1)))
            app.other_copy(data, port, url, False, log)
            own = list(opens)
            box["srv"].shutdown()
            box["srv"].server_close()
            del opens[:]
            later(2.0, lambda: box.update(srv=stand_in_server(port, clients=1, panels=0)))
            t0 = time.monotonic()
            app.other_copy(data, port, url, False, log)
            none, waited = list(opens), time.monotonic() - t0
            box["srv"].shutdown()
            box["srv"].server_close()
        finally:
            app.PANEL_WAIT = was
    check("a start beside a copy that runs opens the panel", ran == [url], f"{ran}")
    check("a start while a copy is starting opens no second panel once that copy's own connects", own == [], f"{own}")
    check("...and opens one when that copy brings none up (--no-browser)", none == [url] and waited >= 1.5,
          f"{none} after {waited:.1f} s")
    held.close()
    log.close()

print("[a start while another copy is closing down: the app opened again right after a quit]")
if sys.platform == "win32":
    print("  skipped: it runs on Linux and macOS here, as the whole start and stop above does")
else:
    port = app.free_port()
    with tempfile.TemporaryDirectory() as d:
        # the copy closing down, as one quit a moment ago is: it still holds the lock, and its server is gone
        held = app.only_one(Path(d))
        env = dict(os.environ, SIDENOTE_ANALYZER="mock", SIDENOTE_TRANSCRIBER="null", SIDENOTE_DATA_DIR=d)
        proc = subprocess.Popen([sys.executable, "-m", "desktop", "--port", str(port), "--no-browser", "--no-capture"],
                                cwd=str(ROOT), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        app_log_file = Path(d) / "logs" / "app.log"
        seen = lambda: app_log_file.read_text() if app_log_file.is_file() else ""   # noqa: E731
        waits = app.wait_for(lambda: "waiting for it" in seen(), timeout=30)
        time.sleep(1.5)
        check("it waits for that copy, with no server of its own yet", waits and proc.poll() is None
              and app.health(port) is None, seen())
        # one more start, stopped while it waits: it ends as a stopped start does, with nothing of its own to stop
        other = subprocess.Popen([sys.executable, "-m", "desktop", "--port", str(port), "--no-browser", "--no-capture"],
                                 cwd=str(ROOT), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        app.wait_for(lambda: seen().count("waiting for it") >= 2, timeout=30)
        other.send_signal(signal.SIGTERM)
        try:
            _, err = other.communicate(timeout=15)
        except subprocess.TimeoutExpired:
            other.kill()
            _, err = other.communicate()
        check("...and one stopped while it waits ends with exit 0, not a traceback", other.returncode == 0 and not err,
              f"exit {other.returncode}: {err.decode(errors='replace')[-300:]}")
        held.close()                     # that copy has ended
        check("...and starts in its place once that copy lets go",
              app.wait_for(lambda: app.health(port) is not None, timeout=60), seen())
        proc.send_signal(signal.SIGTERM)
        try:
            proc.wait(30)
        except subprocess.TimeoutExpired:
            proc.kill()
        check("...and stops as any start does", proc.returncode == 0, f"exit {proc.returncode}")

    def started(port: int, d: str):
        return subprocess.Popen([sys.executable, "-m", "desktop", "--port", str(port), "--no-browser", "--no-capture"],
                                cwd=str(ROOT), env=dict(os.environ, SIDENOTE_ANALYZER="mock", SIDENOTE_TRANSCRIBER="null",
                                                        SIDENOTE_DATA_DIR=d),
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def ended(proc, timeout=30):
        try:
            proc.wait(timeout)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        return proc.returncode

    # Opened again within a second or so of a quit: the copy closing down still holds the lock, and its server still
    # answers, with its capture program gone. Then the server goes, and the copy ends.
    port = app.free_port()
    with tempfile.TemporaryDirectory() as d:
        held = app.only_one(Path(d))
        closing = stand_in_server(port, clients=0)
        proc = started(port, d)
        time.sleep(1.5)
        closing.shutdown()
        closing.server_close()
        time.sleep(0.5)
        held.close()
        up = app.wait_for(lambda: (app.health(port) or {}).get("analyzer") == "mock", timeout=60)
        check("opened again while a copy closes down and its server still answers, it starts in that copy's place",
              bool(up), (Path(d) / "logs" / "app.log").read_text() if (Path(d) / "logs" / "app.log").is_file() else "")
        proc.send_signal(signal.SIGTERM)
        check("...and stops as any start does", ended(proc) == 0, f"exit {proc.returncode}")

    # Opened again while a copy runs, its capture program connected: the panel is all this start is for, at once.
    port = app.free_port()
    with tempfile.TemporaryDirectory() as d:
        held = app.only_one(Path(d))
        running = stand_in_server(port, clients=1)
        asked = time.monotonic()
        proc = started(port, d)
        code = ended(proc, 20)
        took = time.monotonic() - asked
        # and the copy quitting right after starts nothing: this start had ended already
        held.close()
        running.shutdown()
        running.server_close()
        check("opened again while a copy runs with its capture program, it ends at once and starts nothing",
              code == 0 and took < 8 and not app.wait_for(lambda: app.port_free(port) is False, timeout=2),
              f"exit {code} after {took:.1f} s")

print("[two accounts' apps on one PC, and the app opened again right after it was ended by force]")
if sys.platform == "win32":
    print("  skipped: it runs on Linux and macOS here")
else:
    with tempfile.TemporaryDirectory() as d:
        # the app as macOS runs it: no PR_SET_PDEATHSIG, so its server looks for its parent now and then (_end_with_parent:
        # once a second there, every 3 s here, so that the server is surely still there when the app is opened again)
        mac_app = Path(d) / "mac_app.py"
        mac_app.write_text("import sys\nfrom desktop import app\napp._PRCTL = None\n"
                           "looks = app._end_with_parent\napp._end_with_parent = lambda: looks(3.0)\n"
                           "app.role_cmd = lambda *a: [sys.executable, __file__, *a]\nraise SystemExit(app.main())\n", encoding="utf-8")
        opened_by = Path(d) / "browser.sh"
        opened_by.write_text('#!/bin/sh\necho "$1" >> "$OPENED"\n')
        opened_by.chmod(0o755)

        def mac(port: int, data: Path, *more, capture=False):
            data.mkdir(exist_ok=True)
            env = dict(os.environ, SIDENOTE_ANALYZER="mock", SIDENOTE_TRANSCRIBER="null", SIDENOTE_DATA_DIR=str(data),
                       PYTHONPATH=str(ROOT), BROWSER=str(opened_by), OPENED=str(data / "opened"))
            return subprocess.Popen([sys.executable, str(mac_app), "--port", str(port), *(() if capture else ("--no-capture",)), *more], cwd=str(ROOT),
                                    env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        def log_of(data: Path) -> str:
            f = data / "logs" / "app.log"
            return f.read_text() if f.is_file() else ""
        port, hers, his = quiet_port(), Path(d) / "hers", Path(d) / "his"
        first = mac(port, hers, "--no-browser")
        app.wait_for(lambda: app.health(port) is not None, timeout=60)
        second = mac(port, his)
        app.wait_for(lambda: (his / "opened").is_file(), timeout=60)
        at = app.running_port(his, port)
        opened = (his / "opened").read_text().split() if (his / "opened").is_file() else []
        check("a second account's app takes a port of its own and opens its own panel, not the first account's",
              second.poll() is None and at != port and opened == [f"http://127.0.0.1:{at}"]
              and (app.health(at) or {}).get("instance") == app.instance_of(his)
              and (app.health(port) or {}).get("instance") == app.instance_of(hers), [port, at, opened, log_of(his)])
        again = mac(port, his)
        check("...and, opened again, its own panel once more", ended(again, 30) == 0
              and (his / "opened").read_text().split() == [f"http://127.0.0.1:{at}"] * 2, (his / "opened").read_text())
        second.send_signal(signal.SIGTERM)
        check("...and each stops on its own", ended(second) == 0 and app.health(port) is not None, f"exit {second.returncode}")
        first.kill()             # Force Quit: its server is left, and sees within a second that the app is gone
        first.wait()
        time.sleep(0.2)
        back = mac(port, hers)
        check("opened again at once after a Force Quit, the app waits for its old server to close and runs",
              app.wait_for(lambda: "the server is up" in "".join(log_of(hers).split("waiting for it")[1:]), timeout=60)
              and back.poll() is None and app.health(port) is not None, log_of(hers))
        back.send_signal(signal.SIGTERM)
        check("...and stops as any start does", ended(back) == 0, f"exit {back.returncode}")
        # Quit from its icon while the server still loads: the panel was opened, the server up, and only then did it all end
        early = Path(d) / "early.py"
        early.write_text("import os, sys\nfrom desktop import app\nif '--capture' in sys.argv:\n    raise SystemExit(0)\n"
                         "app.capture_supported = lambda: (True, '')\napp.role_cmd = lambda *a: [sys.executable, __file__, *a]\n"
                         "raise SystemExit(app.main())\n", encoding="utf-8")
        data = Path(d) / "early"
        env = dict(os.environ, SIDENOTE_ANALYZER="mock", SIDENOTE_TRANSCRIBER="null", SIDENOTE_DATA_DIR=str(data), PYTHONPATH=str(ROOT),
                   BROWSER=str(opened_by), OPENED=str(Path(d) / "early-opened"))
        quick = subprocess.Popen([sys.executable, str(early), "--port", str(app.free_port())], cwd=str(ROOT), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        check("quit before its server is up, the app ends and opens no panel", ended(quick, 30) == 0 and not (Path(d) / "early-opened").exists()
              and "the server is up" not in log_of(data), log_of(data))
        # Both accounts' apps at once, as at a sign-in: the port looks free to the two while their servers load
        port, hers, his = quiet_port(), Path(d) / "hers too", Path(d) / "his too"
        # each with a stand-in for the capture program, which says what it was started with and stays
        mac_app.write_text(mac_app.read_text().replace("raise SystemExit(", """
import os, pathlib, time
if "--capture" in sys.argv:
    with open(os.environ["SIDENOTE_DATA_DIR"] + "/captures", "a") as f:
        f.write(sys.argv[sys.argv.index("--server") + 1] + "\\n")
    time.sleep(120)
app.capture_supported = lambda: (True, "")
raise SystemExit(""", 1), encoding="utf-8")
        pair = [(mac(port, hers, capture=True), hers), (mac(port, his, capture=True), his)]
        app.wait_for(lambda: all((data / "opened").is_file() for _, data in pair), timeout=90)
        at = [app.running_port(data, port) for _, data in pair]
        check("two accounts' apps started at once: each has a server and a panel of its own",
              sorted(at)[0] == port and len(set(at)) == 2 and all(p.poll() is None and (data / "opened").is_file()
              and (data / "opened").read_text().split() == [f"http://127.0.0.1:{a}"]
              and (app.health(a) or {}).get("instance") == app.instance_of(data) for (p, data), a in zip(pair, at)), [port, at, log_of(hers), log_of(his)])
        went = [(data / "captures").read_text().split() if (data / "captures").is_file() else [] for _, data in pair]
        check("...and its capture program is the one for that server", all(w and w[-1] == f"ws://127.0.0.1:{a}/ingest" for w, a in zip(went, at)), [went, at])
        if sys.platform.startswith("linux"):
            told = []
            for a in at:
                pid = subprocess.run(["pgrep", "-f", f"mac_app.py --serve --port {a}"], capture_output=True, text=True).stdout.split()
                told += [line for line in Path(f"/proc/{pid[0]}/environ").read_bytes().decode("utf-8", "replace").split("\0") if line.startswith("SIDENOTE_PORT=")] if pid else ["none"]
            check("...and each server knows its port", told == [f"SIDENOTE_PORT={a}" for a in at], told)
        for p, _ in pair:
            p.send_signal(signal.SIGTERM)
        check("...and both stop", [ended(p) for p, _ in pair] == [0, 0], [p.returncode for p, _ in pair])

print("[as many open files as the server counts on]")
if sys.platform == "win32":
    print("  skipped: Windows has no such limit")
else:
    said = subprocess.run([sys.executable, "-c", "import resource as r; _, h = r.getrlimit(r.RLIMIT_NOFILE); "
                           "r.setrlimit(r.RLIMIT_NOFILE, (256, h)); from desktop import app; app._more_files(); "
                           "print(r.getrlimit(r.RLIMIT_NOFILE)[0] >= min(4096, h if h != r.RLIM_INFINITY else 4096))"],
                          cwd=str(ROOT), capture_output=True, text=True)
    check("an app opened with 256 files at most raises that for itself and its children", said.stdout.strip() == "True", said.stdout + said.stderr)

print("[the server role ends at once after its close-down, with jobs still running on its threads]")
if sys.platform == "win32":
    print("  skipped: it runs on Linux and macOS here")
else:
  # Asked to close down, as the app asks, and ended with SIGTERM, as it is when asking does not work or the app dies (uvicorn
  # then sends the signal on to the handler that was there before it, and the default one ended the process before its
  # clean-up)
  for how in ("asked", "SIGTERM"):
    port = app.free_port()
    with tempfile.TemporaryDirectory() as d:
        # A job on the loop's threads that nothing cuts short, as the speech model's first download is, itself waiting
        # on threads of its own, which Python waits for before it ends. Started by the server's own speech load, with
        # an answer being written beside it, as the worker starts one: a task no close-down cancels by name, whose own
        # clean-up ends its agent's CLI.
        stand_in = Path(d) / "slow_speech.py"
        stand_in.write_text(
            "import asyncio, concurrent.futures, os, signal, subprocess, sys, time\n"
            "from server import app as server\n"
            "def slow(cfg, model=''):\n"
            "    pool = concurrent.futures.ThreadPoolExecutor(2)\n"
            "    pool.submit(time.sleep, 60).result()\n"
            "server.make_transcriber = slow\n"
            "KEPT = []\n"
            "async def answering():\n"
            "    cli = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'], start_new_session=True)\n"
            "    with open(os.environ['CLI_PID'], 'w') as f:\n"
            "        f.write(str(cli.pid))\n"
            "    try:\n"
            "        await asyncio.sleep(3600)\n"
            "    finally:\n"
            "        os.killpg(cli.pid, signal.SIGKILL)\n"
            "load = server.load_speech\n"
            "async def load_speech(app):\n"
            "    KEPT.append(asyncio.get_running_loop().create_task(answering()))\n"
            "    await load(app)\n"
            "server.load_speech = load_speech\n"
            "from desktop.app import main\n"
            "raise SystemExit(main())\n", encoding="utf-8")
        token = "check-token"
        cli_pid = Path(d) / "cli.pid"
        env = dict(os.environ, SIDENOTE_ANALYZER="mock", SIDENOTE_DATA_DIR=d, SIDENOTE_STOP_TOKEN=token,
                   SIDENOTE_LOG_DIR=str(Path(d) / "logs"), PYTHONPATH=str(ROOT), CLI_PID=str(cli_pid))
        proc = subprocess.Popen([sys.executable, str(stand_in), "--serve", "--port", str(port)], cwd=str(ROOT), env=env,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        up = app.wait_for(lambda: app.health(port) is not None, timeout=60)
        check(f"{how}: the server comes up with the speech model still loading and an answer being written",
              bool(up) and app.wait_for(lambda: cli_pid.is_file() and cli_pid.read_text().strip(), timeout=30))
        cli = int(cli_pid.read_text()) if cli_pid.is_file() and cli_pid.read_text().strip() else 0
        asked = time.monotonic()
        if how == "asked":
            check("...and closes down when the app asks", app.ask_server_to_stop(port, token))
        else:
            proc.send_signal(signal.SIGTERM)
        try:
            proc.wait(30)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        took = time.monotonic() - asked
        check(f"...{how}, it ends within a few seconds with exit 0, waiting for neither", proc.returncode == 0 and took < 5,
              f"exit {proc.returncode} after {took:.1f} s")
        # cancelled as asyncio.run cancels what is left, so its clean-up ran: no CLI writing on for an answer nobody sees
        ended = cli and app.wait_for(lambda: not alive(cli), timeout=5)
        check(f"...{how}, the answer being written is cancelled, its agent's CLI ended by its own clean-up", bool(ended),
              f"CLI {cli} still running" if cli else "no CLI was started")
        if cli and alive(cli):
            os.kill(cli, signal.SIGKILL)

print("[the certificate the Mac apps are signed with (.github/mac_identity.sh)]")
if sys.platform == "win32":
    print("  skipped: a shell script of the Mac's build")
else:
    with tempfile.TemporaryDirectory() as d:
        tools = Path(d) / "tools"
        tools.mkdir()
        # macOS's own `security`, in which one step fails when it is told to
        (tools / "security").write_text('#!/bin/sh\n[ "$1" = "$FAILS" ] && { echo "security: $1 failed" >&2; exit 1; }\n'
                                        'case "$1" in find-certificate) echo PEM ;; find-identity) echo \'  1) 0A1B "Sidenote"\' ;; esac\nexit 0\n')
        (tools / "sudo").write_text('#!/bin/sh\nexec "$@"\n')
        for f in tools.iterdir():
            f.chmod(0o755)

        def identity(**more):
            environ = {"PATH": f"{tools}:{os.environ['PATH']}", "RUNNER_TEMP": d, "SIGN_P12": "cDEy", "SIGN_PASSWORD": "x", "FAILS": "", **more}
            r = subprocess.run(["bash", str(ROOT / ".github" / "mac_identity.sh")], env=environ, capture_output=True, text=True, timeout=30)
            return r.returncode, r.stdout.strip()
        got = identity()
        check("the identity is named for the build", got == (0, "SIDENOTE_MAC_IDENTITY=Sidenote"), got)
        got = {step: identity(FAILS=step) for step in ("create-keychain", "import", "set-key-partition-list", "add-trusted-cert")}
        check("...and a step that fails ends it, whichever it is", all(code == 1 and not said for code, said in got.values()), got)
        got = [identity(SIGN_P12=""), identity(SIGN_P12="", SIGN_NEEDED="true")]
        check("with no certificate a fork builds without, and a release of this repository's does not", got == [(0, ""), (1, "")], got)

print("[the icon the Windows shortcut wears]")
from PIL import Image, ImageChops  # noqa: E402
from desktop import build as desktop_build  # noqa: E402
with tempfile.TemporaryDirectory() as d:
    # client/sidenote.ico is made from the tray's own drawing. After a change to it:
    #   python -c "from pathlib import Path; from desktop.build import icon; icon(Path('client/sidenote.ico'))"
    # Both closed before the folder goes: Windows cannot delete a file that is still open
    with Image.open(desktop_build.icon(Path(d) / "drawn.ico")) as drawn, Image.open(ROOT / "client" / "sidenote.ico") as kept:
        check("client/sidenote.ico holds every size the app's icon has", sorted(kept.ico.sizes()) == sorted(drawn.ico.sizes()),
              sorted(kept.ico.sizes()))
        # With some room: another build of Pillow may round a pixel of the smoothing differently, and a new drawing is far off
        worst = max((max(hi for _, hi in ImageChops.difference(kept.ico.getimage(s).convert("RGBA"), drawn.ico.getimage(s).convert("RGBA")).getextrema())
                     for s in drawn.ico.sizes() if s in kept.ico.sizes()), default=255)
        check("...and is what the tray's drawing makes now", worst <= 8, f"largest difference in a channel: {worst}")

print("[--check, as CI runs it on the built app]")
done = subprocess.run([sys.executable, "-m", "desktop", "--check"], cwd=str(ROOT), capture_output=True, text=True,
                      timeout=180)
lines = done.stdout.strip().splitlines()
check("it starts the server with stand-in models, gets its panel, and ends with ok",
      done.returncode == 0 and lines[-1:] == ["ok"], done.stdout[-600:] + done.stderr[-600:])

print("[the capture program alone (desktop/capture_main.py), from the checkout]")
# `-c CODE ARGS` as python -c: the capture program runs its tray menu's script so with sys.executable on Windows, which is
# the executable itself in the build
done = subprocess.run([sys.executable, str(ROOT / "desktop" / "capture_main.py"), "-c", "import sys; print(sys.argv)", "a", "b c"],
                      cwd=str(ROOT), capture_output=True, text=True, timeout=60)
check("-c runs the code with its arguments, as python -c does", done.returncode == 0 and done.stdout.strip() == "['-c', 'a', 'b c']",
      done.stdout + done.stderr[-300:])
# --check: what it imports and looks up, the sound library's file beside it, and the program's own --help, into a report file
with tempfile.TemporaryDirectory(prefix="sidenote-capture-check-") as d:
    report = Path(d) / "check.log"
    done = subprocess.run([sys.executable, str(ROOT / "desktop" / "capture_main.py"), "--check"], cwd=str(ROOT),
                          capture_output=True, text=True, timeout=120, env={**os.environ, "SIDENOTE_CHECK_LOG": str(report)})
    said = report.read_text(encoding="utf-8") if report.is_file() else ""
    # Where the capture program's packages are installed (the desktop job, a checkout with client/requirements.txt), all of
    # it is found; where they are not (the server suites' job), the report names what is missing and the exit says so
    import importlib.util
    have = all(importlib.util.find_spec(m) for m in ("mss", "soundcard", "pystray"))
    last = (said.strip().splitlines() or [""])[-1]
    check("--check writes its report to SIDENOTE_CHECK_LOG: the program's options, then ok"
          + ("" if have else " (here: what is missing, and exit 1)"),
          "--server SERVER" in said and ((done.returncode == 0 and last.startswith("ok: ")) if have
                                         else (done.returncode == 1 and "mss: ModuleNotFoundError" in said)),
          said[-600:] + done.stderr[-300:])
# Its arguments are the capture program's own: --help is the program's, which ends with 0
done = subprocess.run([sys.executable, str(ROOT / "desktop" / "capture_main.py"), "--help"], cwd=str(ROOT), capture_output=True,
                      text=True, timeout=60)
check("...and any other arguments are the capture program's own (--help prints its options)",
      done.returncode == 0 and "--server SERVER" in done.stdout and "--no-auto-update" in done.stdout, done.stdout[-300:] + done.stderr[-300:])

# A problem the person has to know about is a page of Sidenote's own look in the browser, beside the logs it points to:
# the system's grey box read as another program's, and on Linux nothing was shown at all
print("\n[a problem shown]")
with tempfile.TemporaryDirectory() as d:
    opened, boxes = [], []
    env = {"SIDENOTE_DATA_DIR": d}
    with mock.patch.dict(os.environ, env), mock.patch.object(app.webbrowser, "open", side_effect=lambda u: opened.append(u) or True), \
            mock.patch.object(app.subprocess, "run", side_effect=lambda *a, **k: boxes.append(a)):
        app.tell("Start Sidenote again; <b>if</b> it happens again, open an issue.", None, title="The Sidenote server did not start",
                 detail="OSError: [Errno 98] Address already in use")
    page = Path(d) / "logs" / "problem.html"
    text = page.read_text(encoding="utf-8") if page.is_file() else ""
    check("a problem is written as a page beside the logs and opened in the browser", page.is_file()
          and opened == [page.as_uri()] and not boxes, [opened, boxes])
    check("...with its title, its words and the end of its log, every word as text (nothing to run)",
          "<h1>The Sidenote server did not start</h1>" in text and "&lt;b&gt;if&lt;/b&gt;" in text
          and "<pre>OSError: [Errno 98] Address already in use</pre>" in text and "<script" not in text, text[-400:])
    check("...one file, nothing fetched from anywhere", "http://" not in text and "https://" not in text
          and 'src="' not in text, [line for line in text.split('"') if line.startswith("http")][:3])
    check("...and a key to the logs folder", f'href="{(Path(d) / "logs").as_uri()}"' in text)
    # no browser to open it in: said by the system's own box on the apps that have no console (a page alone said nothing)
    opened.clear()
    with mock.patch.dict(os.environ, env), mock.patch.object(app.webbrowser, "open", return_value=False), \
            mock.patch.object(app, "FROZEN", True), mock.patch.object(app.sys, "platform", "darwin"), \
            mock.patch.object(app.subprocess, "run", side_effect=lambda *a, **k: boxes.append(a[0])):
        app.tell("Close that program, then start Sidenote again.", None, title="Sidenote could not start")
    check("with no browser to open, the Mac app falls back to its own alert, with the title and the words",
          len(boxes) == 1 and boxes[0][0] == "osascript" and "Sidenote could not start" in boxes[0][-1]
          and "Close that program" in boxes[0][-1], boxes)
    os.environ.pop("SIDENOTE_LANG", None)
    with mock.patch.dict(os.environ, {**env, "SIDENOTE_LANG": "ko"}):
        ko = app.notice_page(app.t("Sidenote could not start"), app.t("Start Sidenote again; if it happens again, open an issue with the logs."))
    check("...in Korean when the app speaks it", "Sidenote를 시작하지 못함" in ko and "로그 폴더 열기" in ko and 'lang="ko"' in ko,
          ko[:200])

print(f"\n==== {len(PASS)} passed, {len(FAIL)} failed ====")
sys.exit(1 if FAIL else 0)
