"""The installers a release carries (scripts/install.sh, install.ps1, installers.sh): each copy installs its own release,
and install.sh puts the app in place for this user, checks the download first, closes down a copy that runs from there, and
leaves the old app whole when anything fails. curl is a stand-in that serves a made-up release, so nothing reaches the
network. The macOS part runs here too, with stand-ins for the programs only a Mac has.

It moves and deletes folders and ends processes, so it runs only where nothing else lives: a throwaway container
(`docker run --rm`, the repository copied in) or a CI runner, which refuses it anywhere else.

    docker run --rm -v "$PWD:/src:ro" python:3.12-slim sh -c 'apt-get update -qq && apt-get install -qq -y unzip >/dev/null \
      && mkdir /w && cp -r /src/scripts /src/tests /w/ && python3 /w/tests/installer_check.py'
"""
import os
import sys

# A throwaway container, or a runner GitHub hosts: anywhere else this would be someone's machine
if not (os.path.exists("/.dockerenv") or os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"):
    sys.exit("installer_check: this runs in a throwaway container or a CI runner only")

import hashlib  # noqa: E402  (after the guard above, on purpose)
import shutil  # noqa: E402
import signal  # noqa: E402
import subprocess  # noqa: E402
import tempfile  # noqa: E402
import time  # noqa: E402
import zipfile  # noqa: E402
from pathlib import Path  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent   # the repository: this file is in tests/
SCRIPTS = ROOT / "scripts"
PASS, FAIL = [], []
WORK = Path(tempfile.mkdtemp(prefix="sidenote-installer-"))
RELEASE = WORK / "release"           # what the stand-in curl serves, by file name
BIN = WORK / "bin"                   # the stand-ins, first on the PATH
VERSION = "9.9.9"
STARTED = []                         # processes this suite started, ended at its end whatever happened


def check(name, ok, detail=""):
    (PASS if ok else FAIL).append(name)
    print(f"  {'ok' if ok else 'FAIL'} {name}" + (f": {detail}" if detail and not ok else ""), flush=True)


def write(path: Path, text: str, mode: int = 0o644) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    path.chmod(mode)
    return path


# The made-up app: a script that says it started, and with what, in the home it runs in
APP = "#!/bin/sh\necho \"started $*\" > \"$HOME/started\"\n"
PLIST = ('<?xml version="1.0" encoding="UTF-8"?>\n<plist version="1.0"><dict>\n<key>CFBundleIdentifier</key>'
         '<string>io.github.kanggu12.sidenote</string>\n</dict></plist>\n')


def make_zip(name: str, files: dict) -> None:
    """A zip of the release as desktop/build.py makes it, the app's program executable."""
    with zipfile.ZipFile(RELEASE / name, "w") as z:
        for path, text in files.items():
            info = zipfile.ZipInfo(path)
            info.external_attr = (0o755 if path.endswith(("/Sidenote", "MacOS/Sidenote")) else 0o644) << 16
            z.writestr(info, text)


def sums(**wrong) -> None:
    """The release's checksum file, as release.yml writes it; a file named in `wrong` gets someone else's checksum."""
    lines = []
    for f in sorted(RELEASE.glob("*.zip")):
        digest = hashlib.sha256(f.read_bytes()).hexdigest()
        lines.append(f"{'0' * 64 if f.name in wrong.values() else digest}  {f.name}")
    write(RELEASE / f"sidenote-{VERSION}-sha256sums.txt", "\n".join(lines) + "\n")


RELEASE.mkdir()
LINUX = f"sidenote-server-{VERSION}-linux-x64.zip"
MAC = f"sidenote-server-{VERSION}-macos-arm64.zip"
make_zip(LINUX, {"Sidenote/Sidenote": APP, "Sidenote/_internal/client/logo.png": "png"})
make_zip(MAC, {"Sidenote.app/Contents/MacOS/Sidenote": APP, "Sidenote.app/Contents/Info.plist": PLIST})
sums()

# curl for the test: the latest release's redirect, or one of the release's files, never the network. Each address it is
# asked for goes in $CALLS.
write(BIN / "curl", f"""#!/bin/sh
out=""; url=""; effective=0
while [ $# -gt 0 ]; do
  case "$1" in
    -o) out=$2; shift ;;
    -w) effective=1; shift ;;
    --proto|--retry) shift ;;
    -*) ;;
    *) url=$1 ;;
  esac
  shift
done
echo "$url" >> "$CALLS"
if [ "$effective" = 1 ]; then printf '%s' "https://github.com/kanggu12/sidenote/releases/tag/v{VERSION}"; exit 0; fi
case "$url" in
  https://github.com/kanggu12/sidenote/releases/download/v{VERSION}/*) ;;
  *) exit 22 ;;
esac
f="{RELEASE}/${{url##*/}}"
[ -f "$f" ] || exit 22
cp "$f" "$out"
""", 0o755)

# What a Mac has and this machine lacks, for the macOS part: uname says Darwin on arm64, ditto unpacks with unzip, open
# writes down what it was asked to open
MAC_BIN = WORK / "macbin"
write(MAC_BIN / "uname", "#!/bin/sh\ncase \"$1\" in -s) echo Darwin ;; -m) echo arm64 ;; *) echo Darwin ;; esac\n", 0o755)
write(MAC_BIN / "ditto", "#!/bin/sh\n# ditto -x -k ZIP FOLDER\nexec unzip -q \"$3\" -d \"$4\"\n", 0o755)
write(MAC_BIN / "sysctl", "#!/bin/sh\necho 0\n", 0o755)
write(MAC_BIN / "open", "#!/bin/sh\necho \"$*\" >> \"$HOME/opened\"\n", 0o755)


def home(name: str) -> Path:
    h = WORK / "homes" / name
    h.mkdir(parents=True)
    return h


def install(h: Path, script: Path | None = None, extra_path: str = "", **env) -> subprocess.CompletedProcess:
    """The installer as `curl ... | sh` runs it: read from its standard input, in a home of its own."""
    run_env = {k: v for k, v in os.environ.items() if k not in ("DISPLAY", "WAYLAND_DISPLAY", "XDG_DATA_HOME")}
    run_env.update(HOME=str(h), CALLS=str(h / "calls"), SIDENOTE_INSTALL_ONLY="1",
                   PATH=f"{extra_path}{BIN}:{os.environ['PATH']}")
    for k, v in env.items():
        if v is None:
            run_env.pop(k, None)
        else:
            run_env[k] = v
    text = (script or SCRIPTS / "install.sh").read_bytes()
    return subprocess.run(["sh"], input=text, env=run_env, capture_output=True, timeout=120)


def said(r: subprocess.CompletedProcess) -> str:
    return (r.stdout + r.stderr).decode(errors="replace")


def leftovers(folder: Path) -> list[str]:
    """What the installer leaves beside the app on the way: none of it may stay"""
    return sorted(p.name for p in folder.glob(".sidenote-*")) if folder.is_dir() else []


def start(program: Path, *args: str) -> subprocess.Popen:
    p = subprocess.Popen([str(program), *args], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)
    STARTED.append(p)
    return p


def old_app(h: Path, program: str) -> Path:
    """An installed app from before, whose program is a copy of `program` (a real executable, as the app's is: a process
    is found by the program it runs), with a file of its own to tell it by."""
    dest = h / ".local" / "lib" / "sidenote"
    dest.mkdir(parents=True)
    shutil.copy2(shutil.which(program), dest / "Sidenote")
    write(dest / "old-marker", "the app from before")
    return dest


try:
    print("installers.sh")
    out = WORK / "out"
    r = subprocess.run(["sh", str(SCRIPTS / "installers.sh"), "v1.2.3", str(out)], capture_output=True)
    names = sorted(p.name for p in out.iterdir()) if out.is_dir() else []
    check("writes the Linux, the macOS and the Windows installer, named for the part and the release",
          r.returncode == 0 and names == ["sidenote-server-1.2.3-linux-installer.sh", "sidenote-server-1.2.3-macos-installer.sh",
                                          "sidenote-server-1.2.3-windows-installer.ps1"], f"{names} {said(r)[:300]}")
    sh = (out / "sidenote-server-1.2.3-linux-installer.sh").read_text(encoding="utf-8") if names else ""
    ps = (out / "sidenote-server-1.2.3-windows-installer.ps1").read_text(encoding="utf-8") if names else ""
    check("...each with its release written in", '\nrelease="v1.2.3"\n' in sh and "\n  $release = 'v1.2.3'\n" in ps)
    check("...and with the line that fetches it",
          "/releases/download/v1.2.3/sidenote-server-1.2.3-linux-installer.sh | sh" in sh
          and "/releases/download/v1.2.3/sidenote-server-1.2.3-windows-installer.ps1 | iex" in ps)
    check("...the same script for Linux and macOS",
          names and sh == (out / "sidenote-server-1.2.3-macos-installer.sh").read_text(encoding="utf-8"))
    for bad in ("1.2.3", "v1.2.3;id", "v1.2.3'x", "v1.2.3/x"):
        r = subprocess.run(["sh", str(SCRIPTS / "installers.sh"), bad, str(WORK / "bad")], capture_output=True)
        check(f"refuses {bad!r} as a release", r.returncode != 0 and not (WORK / "bad").exists(), said(r)[:200])

    print("Linux")
    h = home("fresh")
    r = install(h)
    dest = h / ".local" / "lib" / "sidenote"
    check("installs the latest release when the script names none", r.returncode == 0 and (dest / "Sidenote").is_file(),
          said(r)[-400:])
    check("...asking GitHub which release is the latest", "https://github.com/kanggu12/sidenote/releases/latest"
          in (h / "calls").read_text(), (h / "calls").read_text() if (h / "calls").exists() else "")
    check("...the program executable", os.access(dest / "Sidenote", os.X_OK))
    entry = h / ".local" / "share" / "applications" / "sidenote.desktop"
    text = entry.read_text(encoding="utf-8") if entry.exists() else ""
    check("...Sidenote in the applications menu, with its icon",
          f'Exec="{dest}/Sidenote"' in text and f"Icon={dest}/_internal/client/logo.png" in text and "Name=Sidenote" in text, text)
    check("...nothing left beside it", leftovers(dest.parent) == [], leftovers(dest.parent))
    check("...and nothing started with SIDENOTE_INSTALL_ONLY", not (h / "started").exists())

    h = home("pinned")
    pinned = WORK / "pinned"
    subprocess.run(["sh", str(SCRIPTS / "installers.sh"), f"v{VERSION}", str(pinned)], check=True, capture_output=True)
    r = install(h, pinned / f"sidenote-server-{VERSION}-linux-installer.sh")
    calls = (h / "calls").read_text() if (h / "calls").exists() else ""
    check("a release's own copy installs that release without asking for the latest",
          r.returncode == 0 and (h / ".local/lib/sidenote/Sidenote").is_file() and "releases/latest" not in calls, calls)

    h = home("xdg")
    r = install(h, XDG_DATA_HOME=str(h / "data"))
    check("the menu entry goes to XDG_DATA_HOME when that is set",
          r.returncode == 0 and (h / "data" / "applications" / "sidenote.desktop").is_file())

    print("nothing changes when the download is wrong")
    for case, setup in (("checksum", lambda: sums(bad=LINUX)),
                        ("damaged", lambda: ((RELEASE / LINUX).write_bytes(b"not a zip"), sums())),
                        ("no app", lambda: (make_zip(LINUX, {"Sidenote/README": "x"}), sums()))):
        setup()
        h = home(f"wrong-{case}")
        dest = old_app(h, "true")
        r = install(h)
        check(f"{case}: fails, and the app from before stays as it was",
              r.returncode != 0 and (dest / "old-marker").is_file() and not (dest / "_internal").exists(), said(r)[-300:])
        check(f"{case}: ...says why", "nothing was changed" in said(r), said(r)[-300:])
        check(f"{case}: ...and leaves nothing beside it", leftovers(dest.parent) == [], leftovers(dest.parent))
        make_zip(LINUX, {"Sidenote/Sidenote": APP, "Sidenote/_internal/client/logo.png": "png"})
        sums()

    print("closing down a copy that runs")
    h = home("running")
    dest = old_app(h, "sleep")
    mine = start(dest / "Sidenote", "300")
    elsewhere_dir = WORK / "elsewhere"
    elsewhere_dir.mkdir()
    shutil.copy2(shutil.which("sleep"), elsewhere_dir / "Sidenote")
    other = start(elsewhere_dir / "Sidenote", "300")
    time.sleep(0.3)
    began = time.monotonic()
    r = install(h)
    took = time.monotonic() - began
    check("the copy that runs from the app's folder is closed down, and the new app put in place",
          r.returncode == 0 and mine.poll() is not None and not (dest / "old-marker").exists()
          and (dest / "_internal").is_dir(), said(r)[-300:])
    check("...asked to end (SIGTERM), at once", mine.returncode == -signal.SIGTERM and took < 10, f"{mine.returncode} {took:.1f}s")
    check("...and says so", "closing down the Sidenote that runs" in said(r))
    check("a Sidenote that runs from another folder is left alone", other.poll() is None)
    other.terminate()

    h = home("stubborn")
    dest = old_app(h, "python3")
    stubborn = start(dest / "Sidenote", "-c", "import signal, time; signal.signal(signal.SIGTERM, signal.SIG_IGN); time.sleep(300)")
    time.sleep(1)
    alive_before = stubborn.poll() is None
    began = time.monotonic()
    r = install(h)
    took = time.monotonic() - began
    check("one that does not end within 30 s is ended at once, and the new app put in place",
          alive_before and r.returncode == 0 and stubborn.poll() == -signal.SIGKILL and 29 < took < 60
          and (dest / "_internal").is_dir(), f"alive {alive_before}, {stubborn.poll()}, {took:.1f}s, {said(r)[-300:]}")

    print("stopped between the two moves")
    h = home("between")
    dest = old_app(h, "true")
    # an mv that fails on the second move, the new app into place, as a full disk or a stop there would
    write(WORK / "failmv" / "mv", "#!/bin/sh\ncase \"$1\" in */.sidenote-new.*) exit 1 ;; esac\nexec /bin/mv \"$@\"\n", 0o755)
    r = install(h, extra_path=f"{WORK / 'failmv'}:")
    check("the app from before comes back whole", r.returncode != 0 and (dest / "old-marker").is_file(), said(r)[-300:])
    check("...and nothing is left beside it", leftovers(dest.parent) == [], leftovers(dest.parent))

    print("unpacking without unzip")
    plain = WORK / "plainbin"            # every program the system has but unzip
    plain.mkdir()
    for folder in ("/usr/local/bin", "/usr/bin", "/bin"):
        for f in Path(folder).iterdir():
            if f.name != "unzip" and not (plain / f.name).exists():
                (plain / f.name).symlink_to(f)
    h = home("python-unzip")
    run_env = {k: v for k, v in os.environ.items() if k not in ("DISPLAY", "WAYLAND_DISPLAY", "XDG_DATA_HOME")}
    run_env.update(HOME=str(h), CALLS=str(h / "calls"), SIDENOTE_INSTALL_ONLY="1", PATH=f"{BIN}:{plain}")
    r = subprocess.run(["sh"], input=(SCRIPTS / "install.sh").read_bytes(), env=run_env, capture_output=True, timeout=60)
    dest = h / ".local" / "lib" / "sidenote"
    check("Python unpacks it where unzip is missing, and the program stays executable",
          r.returncode == 0 and os.access(dest / "Sidenote", os.X_OK), said(r)[-300:])

    print("opening it")
    h = home("open-none")
    r = install(h, SIDENOTE_INSTALL_ONLY=None)
    check("with no desktop to open it on, it says how to start it and starts nothing",
          r.returncode == 0 and "no desktop here" in said(r) and not (h / "started").exists(), said(r)[-300:])
    h = home("open")
    r = install(h, SIDENOTE_INSTALL_ONLY=None, DISPLAY=":9")
    for _ in range(50):
        if (h / "started").exists():
            break
        time.sleep(0.1)
    check("on a desktop it starts the app it installed", r.returncode == 0 and (h / "started").exists(), said(r)[-300:])

    print("other machines")
    h = home("arm")
    write(WORK / "armbin" / "uname", "#!/bin/sh\ncase \"$1\" in -s) echo Linux ;; -m) echo aarch64 ;; esac\n", 0o755)
    r = install(h, extra_path=f"{WORK / 'armbin'}:")
    check("Linux on another CPU: points to the Docker setup and downloads nothing",
          r.returncode != 0 and "Docker setup" in said(r) and LINUX not in ((h / "calls").read_text() if (h / "calls").exists() else ""),
          said(r)[-300:])
    h = home("bsd")
    write(WORK / "bsdbin" / "uname", "#!/bin/sh\necho FreeBSD\n", 0o755)
    r = install(h, extra_path=f"{WORK / 'bsdbin'}:")
    check("another system: says which systems it is for", r.returncode != 0 and "Linux and macOS" in said(r), said(r)[-300:])

    print("macOS, with stand-ins")
    h = home("mac")
    r = install(h, extra_path=f"{MAC_BIN}:")
    app = h / "Applications" / "Sidenote.app"     # this machine has no /Applications to write to
    check("installs Sidenote.app in ~/Applications when /Applications cannot take it",
          r.returncode == 0 and (app / "Contents" / "MacOS" / "Sidenote").is_file(), said(r)[-400:])
    check("...executable, and nothing left beside it",
          os.access(app / "Contents" / "MacOS" / "Sidenote", os.X_OK) and leftovers(h / "Applications") == [],
          leftovers(h / "Applications"))
    write(app / "old-marker", "the app from before")
    r = install(h, extra_path=f"{MAC_BIN}:", SIDENOTE_INSTALL_ONLY=None)
    opened = (h / "opened").read_text() if (h / "opened").exists() else ""
    check("run again: the new app takes the old one's place, and opens", r.returncode == 0
          and not (app / "old-marker").exists() and opened.strip() == f"-n {app}", f"{opened!r} {said(r)[-300:]}")
    sums(bad=MAC)
    h = home("mac-wrong")
    r = install(h, extra_path=f"{MAC_BIN}:")
    check("a Mac download without the release's checksum installs nothing",
          r.returncode != 0 and not (h / "Applications" / "Sidenote.app").exists(), said(r)[-300:])
    sums()
    write(MAC_BIN / "uname", "#!/bin/sh\ncase \"$1\" in -s) echo Darwin ;; -m) echo x86_64 ;; esac\n", 0o755)
    h = home("mac-intel")
    r = install(h, extra_path=f"{MAC_BIN}:")
    check("an Intel Mac: points to the Docker setup", r.returncode != 0 and "Apple silicon" in said(r), said(r)[-300:])
    write(MAC_BIN / "sysctl", "#!/bin/sh\necho 1\n", 0o755)
    h = home("mac-rosetta")
    r = install(h, extra_path=f"{MAC_BIN}:")
    check("...a terminal under Rosetta on Apple silicon installs the Apple silicon app",
          r.returncode == 0 and (h / "Applications" / "Sidenote.app").is_dir(), said(r)[-300:])
finally:
    for p in STARTED:
        if p.poll() is None:
            p.kill()
    shutil.rmtree(WORK, ignore_errors=True)

print(f"==== {len(PASS)} passed, {len(FAIL)} failed ====")
sys.exit(1 if FAIL else 0)
