#!/usr/bin/env bash
# Operator-only gway-001 deployment of reviewed, merged source; no DB/timer changes.
set -euo pipefail
[[ "$(hostname)" == gway-001 && "$(id -u)" != 0 && $# -ge 1 ]] || exit 2
revision="$1"
[[ "$revision" =~ ^[0-9a-f]{40}$ ]] || exit 2
expected=""
if [[ $# == 3 && "$2" == --expected-current && "$3" =~ ^[0-9a-f]{40}$ ]]; then
  expected="$3"
elif [[ $# != 1 ]]; then
  echo 'Usage: install-provider.sh REVISION [--expected-current OLD_REVISION]' >&2
  exit 2
fi
# One owner-wide lock for all cooperating install and rollback invocations.
lockdir="$HOME/.local/state/melquisedec-provider"
umask 077
mkdir -p "$lockdir"
[[ ! -L "$lockdir" && "$(stat -c '%a:%u' "$lockdir")" == "700:$(id -u)" ]]
[[ ! -L "$lockdir/install.lock" ]]
exec 9>"$lockdir/install.lock"
flock -n 9
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
git -C "$root" merge-base --is-ancestor "$revision" refs/remotes/origin/main
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
# The private temp directory protects the staging files; bundle modes must
# remain readable by the existing unprivileged provider runner.
umask 022
source "$root/scripts/provider-pin.sh"
# Revisions through P1 predate the eight-tool contract. Permit rollback only
# to reviewed ancestors, never accept a truncated catalog on new builds.
catalog=current
if git -C "$root" merge-base --is-ancestor "$revision" a0c65fac030371a6873caf984a8f2fcb45858e61; then
  catalog=previous
fi
base=/opt/melquisedec/releases
manifest=/etc/gway-mcp-providers/liturgia.json
write_pin "$revision" "$tmp/manifest.json"
if [[ -e "$manifest" || -L "$manifest" ]]; then
  [[ -f "$manifest" && ! -L "$manifest" && "$(stat -c '%u:%a' "$manifest")" == 0:644 ]]
  if cmp -s "$tmp/manifest.json" "$manifest"; then
    echo "Liturgia provider already pinned to $revision"
    check_provider "$base/$revision/bin/liturgia-mcp" "$catalog"
    exit 0
  fi
  [[ -n "$expected" && "$expected" != "$revision" ]] || { echo 'Different live pin requires --expected-current' >&2; exit 3; }
  write_pin "$expected" "$tmp/previous.json"
  cmp "$tmp/previous.json" "$manifest"
  check_provider "$base/$expected/bin/liturgia-mcp" previous
else
  [[ -z "$expected" ]] || { echo 'Expected live pin missing' >&2; exit 3; }
fi
"$root/scripts/build-provider.sh" "$revision" "$tmp/bundle"
# Sanity-check the exact artifact before publishing a manifest.
check_provider "$tmp/bundle/bin/liturgia-mcp" "$catalog"
release="$base/$revision"
sudo install -d -o root -g root -m 0755 "$base"
if [[ -e "$release" ]]; then
  diff -qr "$tmp/bundle" "$release"
else
  incoming="$(sudo mktemp -d "$base/.incoming.XXXXXX")"
  sudo cp -R "$tmp/bundle/." "$incoming/"
  sudo chown -R root:root "$incoming"
  sudo chmod -R go-w "$incoming"
  sudo chmod 0755 "$incoming"
  sudo mv -T "$incoming" "$release"
fi
check_provider "$release/bin/liturgia-mcp" "$catalog"
# The helper stages same-directory files, checks the expected bytes immediately
# before rename, and restores the prior pin if post-commit local checks fail.
privileged() { sudo -n "$@"; }
verify_current() { check_provider "$release/bin/liturgia-mcp" "$catalog"; }
pin_swap "$manifest" "$tmp/manifest.json" "$tmp/previous.json"
printf 'Installed Liturgia provider %s\n' "$revision"
