#!/usr/bin/env bash
set -euo pipefail
if [[ "$(hostname)" != "gway-001" ]]; then
  echo "This installer is currently authorized only on gway-001" >&2
  exit 2
fi
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"
command -v uv >/dev/null
uv tool install --python /usr/bin/python3 --force .
# Optional calendar-only calculations for 2028+ (no biblical references).
if command -v node >/dev/null && command -v npm >/dev/null; then
  npm ci --prefix tools/romcal --omit=dev --ignore-scripts --no-audit --no-fund
else
  echo "Node/npm absent: calendar-only coverage for 2028+ unavailable" >&2
fi
# Adopt only the known legacy clible-v2 wrapper or our managed wrapper.
if [[ -e "$HOME/.local/bin/bible" ]] && ! grep -q '^# Managed by Melquisedec' "$HOME/.local/bin/bible"; then
  if ! grep -q 'Stable user-facing entry point for clible-v2' "$HOME/.local/bin/bible"; then
    echo "Unknown bible wrapper: refusing to overwrite" >&2
    exit 3
  fi
  if [[ ! -e "$HOME/.local/bin/bible.before-melquisedec" ]]; then
    cp -p "$HOME/.local/bin/bible" "$HOME/.local/bin/bible.before-melquisedec"
  fi
fi
install -m 0755 scripts/bible "$HOME/.local/bin/bible"
install -d -m 0755 "$HOME/.config/systemd/user"
install -m 0644 systemd/melquisedec-refresh.service "$HOME/.config/systemd/user/melquisedec-refresh.service"
install -m 0644 systemd/melquisedec-refresh.timer "$HOME/.config/systemd/user/melquisedec-refresh.timer"
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
export DBUS_SESSION_BUS_ADDRESS="${DBUS_SESSION_BUS_ADDRESS:-unix:path=$XDG_RUNTIME_DIR/bus}"
systemctl --user daemon-reload
systemctl --user enable --now melquisedec-refresh.timer
systemctl --user start melquisedec-refresh.service
systemctl --user is-enabled melquisedec-refresh.timer
systemctl --user is-active melquisedec-refresh.timer
systemctl --user show melquisedec-refresh.service -p Result -p ExecMainStatus
systemctl --user list-timers melquisedec-refresh.timer --no-pager
