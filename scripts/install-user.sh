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
