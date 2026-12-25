# Sourced by the reviewed installer; fixed production paths are supplied by caller.
write_pin() {
  local rev="$1" dest="$2" exe
  [[ "$rev" =~ ^[0-9a-f]{40}$ ]] || return 2
  exe="/opt/melquisedec/releases/$rev/bin/liturgia-mcp"
  printf '{"source_id":"liturgia","revision":"%s","executable":"%s","argv":["%s"]}\n' "$rev" "$exe" "$exe" > "$dest"
}

check_provider() {
  local exe="$1" mode="${2:-current}"
  [[ -f "$exe" && -x "$exe" && ! -L "$exe" ]] || return 1
  printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"tools/list"}' |
    timeout 20 "$exe" | python3 -c '
import json, sys
tools = json.load(sys.stdin)["result"]["tools"]
names = {tool["name"] for tool in tools}
old = {"readings", "translations", "books", "analytics", "verse", "search"}
current = old | {"hours", "hours_coverage"}
valid = names == current or (sys.argv[1] == "previous" and names == old)
if not valid or len(names) != len(tools) or not all(
    tool["annotations"]["readOnlyHint"] is True for tool in tools
):
    sys.exit(1)
' "$mode"
}

# All callers serialize with the installer lock. Existing releases are immutable.
# No unlink/create window for a migration; the previous file is pre-staged.
pin_swap() (
  set -euo pipefail
  local manifest="$1" desired="$2" previous="$3" staged="" backup=""
  local dir
  dir="$(dirname "$manifest")"
  cleanup() {
    [[ -z "$staged" ]] || privileged rm -f -- "$staged"
    [[ -z "$backup" ]] || privileged rm -f -- "$backup"
  }
  trap cleanup EXIT
  [[ ! -L "$manifest" ]]
  if [[ -f "$previous" ]]; then
    [[ -f "$manifest" ]] && cmp -s "$previous" "$manifest" || return 3
    backup="$(privileged mktemp "$dir/.liturgia.rollback.XXXXXX")"
    privileged install -m 0644 "$previous" "$backup"
    cmp "$previous" "$backup"
  else
    [[ ! -e "$manifest" ]] || return 3
  fi
  staged="$(privileged mktemp "$dir/.liturgia.next.XXXXXX")"
  privileged install -m 0644 "$desired" "$staged"
  cmp "$desired" "$staged"
  if [[ -f "$previous" ]]; then
    [[ ! -L "$manifest" && -f "$manifest" ]] && cmp -s "$previous" "$manifest" || return 3
  else
    [[ ! -e "$manifest" && ! -L "$manifest" ]] || return 3
  fi
  privileged mv -T "$staged" "$manifest"
  staged=""
  if cmp -s "$desired" "$manifest" && verify_current; then
    return 0
  fi
  # Never overwrite a third-party changed pin on rollback.
  if [[ ! -L "$manifest" ]] && cmp -s "$desired" "$manifest"; then
    if [[ -n "$backup" ]]; then
      privileged mv -T "$backup" "$manifest"
      backup=""
      cmp "$previous" "$manifest"
    else
      privileged rm -f -- "$manifest"
    fi
  else
    echo 'Manifest changed during verification; manual reconciliation required' >&2
  fi
  return 4
)
