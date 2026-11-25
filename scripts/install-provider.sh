#!/usr/bin/env bash
# Operator-only gway-001 deployment of reviewed, merged source; no DB/timer changes.
set -euo pipefail
[[ "$(hostname)" == gway-001 && $# == 1 && "$1" =~ ^[0-9a-f]{40}$ && "$(id -u)" != 0 ]] || exit 2
revision="$1"
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
git -C "$root" merge-base --is-ancestor "$revision" refs/remotes/origin/main
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
"$root/scripts/build-provider.sh" "$revision" "$tmp/bundle"
# Sanity-check the exact artifact before publishing a manifest.
printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"tools/list"}' |
 "$tmp/bundle/bin/liturgia-mcp" | python3 -c 'import json,sys; t=json.load(sys.stdin)["result"]["tools"]; assert len(t)==6 and all(x["annotations"]["readOnlyHint"] is True for x in t)'
base=/opt/melquisedec/releases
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
exe="$release/bin/liturgia-mcp"
printf '{"source_id":"liturgia","revision":"%s","executable":"%s","argv":["%s"]}\n' "$revision" "$exe" "$exe" > "$tmp/manifest.json"
manifest=/etc/gway-mcp-providers/liturgia.json
# Do not replace a different live pin without a reviewed migration/rollback plan.
if [[ -e "$manifest" ]]; then
  cmp "$tmp/manifest.json" "$manifest"
else
  staged="$(sudo mktemp /etc/gway-mcp-providers/.liturgia.XXXXXX)"
  sudo install -o root -g root -m 0644 "$tmp/manifest.json" "$staged"
  sudo mv -T "$staged" "$manifest"
fi
printf 'Installed Liturgia provider %s\n' "$revision"
