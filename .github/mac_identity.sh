#!/bin/bash
# The certificate the Mac apps are signed with, put into a keychain of this run's own from SIGN_P12 (base64) and
# SIGN_PASSWORD, and the name desktop/build.py signs by, as a line for $GITHUB_ENV. The certificate is self-signed: the
# runner is told to trust it for code signing, as codesign uses no identity the system does not hold valid.
set -euo pipefail
if [ -z "${SIGN_P12:-}" ]; then
  echo "no certificate here: the apps are signed by no one" >&2
  # a release signed so loses every user the permissions macOS gave the app, with nothing to show for it here
  [ "${SIGN_NEEDED:-}" != true ] || { echo "a release needs it: the secrets MAC_SIGN_P12 and MAC_SIGN_PASSWORD" >&2; exit 1; }
  exit 0
fi
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
keychain="$RUNNER_TEMP/sidenote-sign.keychain-db"
password="$(openssl rand -hex 16)"
printf '%s' "$SIGN_P12" | base64 --decode > "$work/sign.p12"
{   # each after the last one only (&&): before a || bash goes on past a command that failed, whatever set -e says
  security create-keychain -p "$password" "$keychain" &&
  security set-keychain-settings -lut 7200 "$keychain" &&
  security unlock-keychain -p "$password" "$keychain" &&
  security import "$work/sign.p12" -k "$keychain" -P "$SIGN_PASSWORD" -T /usr/bin/codesign &&
  security set-key-partition-list -S apple-tool:,apple:,codesign: -s -k "$password" "$keychain" &&
  # beside the keychains already searched, not in their place
  security list-keychains -d user -s "$keychain" $(security list-keychains -d user | tr -d '"') &&
  security find-certificate -p "$keychain" > "$work/sign.pem" &&
  sudo security add-trusted-cert -d -r trustRoot -p codeSign -k /Library/Keychains/System.keychain "$work/sign.pem"
} > "$work/log" 2>&1 || { cat "$work/log" >&2; exit 1; }
name="$(security find-identity -v -p codesigning "$keychain" | sed -n 's/^ *1) [0-9A-F]* "\(.*\)"$/\1/p')"
[ -n "$name" ] || { echo "no identity to sign with" >&2; exit 1; }
echo "SIDENOTE_MAC_IDENTITY=$name"
