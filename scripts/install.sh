#!/bin/sh
# Install the Sidenote app for this user and open it. Each release carries this script with its own version written
# in, so the line below installs that release:
#
#   curl -fsSL https://github.com/kanggu12/sidenote/releases/download/vX.Y.Z/sidenote-server-X.Y.Z-linux-installer.sh | sh
#   curl -fsSL https://github.com/kanggu12/sidenote/releases/download/vX.Y.Z/sidenote-server-X.Y.Z-macos-installer.sh | sh
#
# Linux (x86-64): the app's folder as ~/.local/lib/sidenote, with Sidenote in the desktop's applications menu.
# macOS (Apple silicon): Sidenote.app in /Applications, or in ~/Applications when that is not writable.
# The answers, the settings and the speech models stay in the data folder, apart from the app. Run it again to
# update: a Sidenote that runs from that place is closed down first, and the new one opens.
# SIDENOTE_INSTALL_ONLY=1 installs it without opening it.
set -eu

repo="kanggu12/sidenote"
# The release this script installs, written in by scripts/installers.sh; empty in the repository, where it installs
# the latest release.
release=""

say() { printf '%s\n' "sidenote: $*"; }
fail() { printf '%s\n' "sidenote: $*" >&2; exit 1; }

command -v curl >/dev/null 2>&1 || fail "curl is needed to download the app"

if [ -z "$release" ]; then
  # The latest release: the address its page redirects to ends in its tag.
  release=$(curl -fsSLI -o /dev/null -w '%{url_effective}' "https://github.com/$repo/releases/latest")
  release=${release##*/}
fi
case "$release" in
  v[0-9]*) ;;
  *) fail "no release found ($release)" ;;
esac
version=${release#v}  # the address has the v; the files' names have the version without it
base="https://github.com/$repo/releases/download/$release"

new=""  # the new app, unpacked beside its place
old=""  # the app it replaces, moved aside until the new one is in place
dest=""  # where the app goes

tidy() {  # however this script ends, what it made on the way goes
  # stopped between the two moves: the app that was there comes back
  if [ -n "$old" ] && [ -e "$old" ] && [ ! -e "$dest" ]; then mv "$old" "$dest"; fi
  for d in "$tmp" "$new" "$old"; do
    if [ -n "$d" ]; then rm -rf "$d" 2>/dev/null || :; fi
  done
}
tmp=$(mktemp -d)
trap tidy EXIT
trap 'exit 130' INT  # an exit, or the script would go on after its files are gone
trap 'exit 143' TERM

# get FILE: one of the release's files into the temporary folder, under its own name
get() {
  curl -fL --proto '=https' --retry 3 --progress-bar -o "$tmp/$1" "$base/$1" || fail "could not download $base/$1"
}

# check FILE: the download has the checksum the release lists for it, or nothing is installed
check() {
  curl -fsSL --proto '=https' --retry 3 -o "$tmp/sums" "$base/sidenote-$version-sha256sums.txt" \
    || fail "could not download the release's checksums"
  want=$(awk -v f="$1" '$2 == f || $2 == "*" f { print $1 }' "$tmp/sums")
  if command -v sha256sum >/dev/null 2>&1; then
    have=$(sha256sum "$tmp/$1")
  else
    have=$(shasum -a 256 "$tmp/$1")  # macOS has this one
  fi
  [ "${want:-none}" = "${have%% *}" ] || fail "the download does not have the release's checksum; nothing was changed"
}

# pids FOLDER: the processes whose program lies in FOLDER, one "pid parent" pair a line
pids() {
  if [ -d /proc/self ]; then
    # Linux: the program's real path, which no name the process gave itself can change
    for p in /proc/[0-9]*; do
      exe=$(readlink "$p/exe" 2>/dev/null) || continue
      case "$exe" in
        # the parent is the second field after the name, which is in brackets and may hold spaces
        "$1"/*) printf '%s %s\n' "${p#/proc/}" "$(awk '{ sub(/.*\) /, ""); print $2 }' "$p/stat" 2>/dev/null)" ;;
      esac
    done
  else
    # macOS: ps gives each program's whole path, spaces and all, after the two numbers
    ps -axo pid=,ppid=,comm= | awk -v dir="$1/" '{ pid = $1; ppid = $2; sub(/^ *[0-9]+ +[0-9]+ +/, "") }
      index($0, dir) == 1 { print pid, ppid }'
  fi
}

# gone FOLDER SECONDS: waits until no program in FOLDER runs; false when one still does at the end
gone() {
  n=$(( $2 * 4 ))
  while [ -n "$(pids "$1")" ]; do
    [ "$n" -gt 0 ] || return 1
    n=$(( n - 1 ))
    sleep 0.25
  done
}

# close FOLDER: the Sidenote that runs from FOLDER closes down, the way Ctrl+C or a log out ends it: its first process
# is told to end, and ends its server, its capture program and the Ollama it started, which are its children. One that
# has not ended within 30 s is ended at once.
close() {
  [ -n "$(pids "$1")" ] || return 0
  say "closing down the Sidenote that runs"
  # the first ones: those whose parent is not of the app as well
  for pid in $(pids "$1" | awk '{ pid[NR] = $1; parent[NR] = $2; mine[$1] = 1 }
      END { for (i = 1; i <= NR; i++) if (!(parent[i] in mine)) print pid[i] }'); do
    kill -TERM "$pid" 2>/dev/null || :
  done
  gone "$1" 30 && return 0
  for pid in $(pids "$1" | awk '{ print $1 }'); do
    kill -KILL "$pid" 2>/dev/null || :
  done
  gone "$1" 10 || fail "the Sidenote that runs did not end; quit it from its icon and run this again (nothing was changed)"
}

case "$(uname -s)" in
  Linux)
    case "$(uname -m)" in
      x86_64 | amd64) ;;
      *) fail "the app is built for Linux on x86-64; on $(uname -m), use the Docker setup (docs/README.md)" ;;
    esac
    file="sidenote-server-$version-linux-x64.zip"
    say "downloading Sidenote $version"
    get "$file"
    check "$file"
    lib="$HOME/.local/lib"
    dest="$lib/sidenote"
    mkdir -p "$lib"
    # unpacked beside its place first, then moved into it: a damaged download or a full disk leaves the old one whole
    new="$lib/.sidenote-new.$$"
    mkdir "$new"
    if command -v unzip >/dev/null 2>&1; then
      unzip -q "$tmp/$file" -d "$new" || fail "the download could not be unpacked; nothing was changed"
    elif command -v python3 >/dev/null 2>&1; then
      python3 -m zipfile -e "$tmp/$file" "$new" || fail "the download could not be unpacked; nothing was changed"
    else
      fail "unzip is needed to unpack the app (on Ubuntu: sudo apt install unzip)"
    fi
    [ -f "$new/Sidenote/Sidenote" ] || fail "the download holds no app; nothing was changed"
    chmod 755 "$new/Sidenote/Sidenote"  # python3's unzip keeps no file modes
    close "$dest"
    old="$lib/.sidenote-old.$$"
    if [ -e "$dest" ]; then mv "$dest" "$old"; fi
    mv "$new/Sidenote" "$dest"
    say "installed: $dest/Sidenote"
    # In the desktop's applications menu, by the name and the icon the app has
    menu="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
    mkdir -p "$menu"
    {
      printf '%s\n' "[Desktop Entry]" "Type=Application" "Name=Sidenote" \
        "Comment=Solves the problems on your screen and in what you hear" "Exec=\"$dest/Sidenote\"" "Terminal=false" \
        "Categories=Education;Utility;"
      if [ -f "$dest/_internal/client/logo.png" ]; then printf '%s\n' "Icon=$dest/_internal/client/logo.png"; fi
    } >"$menu/sidenote.desktop"
    say "added Sidenote to the applications menu"
    [ "${SIDENOTE_INSTALL_ONLY:-}" = "1" ] && exit 0
    if [ -z "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]; then
      say "no desktop here to open it on: start it from the applications menu, or with $dest/Sidenote"
      exit 0
    fi
    say "starting it: the panel opens in the browser, and its icon in the tray"
    # on its own, so that closing this terminal does not end it
    if command -v setsid >/dev/null 2>&1; then
      setsid "$dest/Sidenote" </dev/null >/dev/null 2>&1 &
    else
      nohup "$dest/Sidenote" </dev/null >/dev/null 2>&1 &
    fi
    ;;
  Darwin)
    machine=$(uname -m)
    # a terminal that runs under Rosetta says x86_64 on Apple silicon
    if [ "$(sysctl -n sysctl.proc_translated 2>/dev/null || :)" = 1 ]; then machine=arm64; fi
    [ "$machine" = arm64 ] || fail "the app is built for Apple silicon; on this Mac, use the Docker setup (docs/README.md)"
    apps=/Applications
    other="$HOME/Applications"
    if [ ! -w "$apps" ]; then
      other=$apps
      apps="$HOME/Applications"
      mkdir -p "$apps"
    fi
    dest="$apps/Sidenote.app"
    file="sidenote-server-$version-macos-arm64.zip"
    say "downloading Sidenote $version"
    get "$file"
    check "$file"
    # unpacked beside its place first, then moved into it: a damaged download or a full disk leaves the old one whole
    new="$apps/.sidenote-new.$$"
    mkdir "$new"
    ditto -x -k "$tmp/$file" "$new" || fail "the download could not be unpacked; nothing was changed"
    [ -d "$new/Sidenote.app" ] || fail "the download holds no app; nothing was changed"
    # macOS opens no second copy of an app that runs: it would show the old one
    close "$dest"
    close "$other/Sidenote.app"
    old="$apps/.sidenote-old.$$"
    if [ -e "$dest" ]; then mv "$dest" "$old"; fi
    mv "$new/Sidenote.app" "$dest"
    say "installed: $dest"
    # one Sidenote on this Mac: an older one in the other folder is what Spotlight might open
    if grep -q "<string>io.github.kanggu12.sidenote</string>" "$other/Sidenote.app/Contents/Info.plist" 2>/dev/null &&
      [ "$(cd "$other" && pwd -P)" != "$(cd "$apps" && pwd -P)" ]; then
      if [ -w "$other" ] && [ -w "$other/Sidenote.app" ]; then
        rm -rf "$other/Sidenote.app"
        say "removed the copy in $other"
      else
        say "another copy stays in $other: only an administrator can delete it"
      fi
    fi
    [ "${SIDENOTE_INSTALL_ONLY:-}" = "1" ] && exit 0
    say "opening it: allow Screen Recording when macOS asks, and the panel opens in the browser"
    open -n "$dest"  # -n: a new start, also while the system still counts the one just closed as running
    ;;
  *)
    fail "this installer is for Linux and macOS; on Windows, use the windows-installer.ps1 of the same release"
    ;;
esac
