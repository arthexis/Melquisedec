"""Exercise the exact pin transaction without sudo or production paths."""
import pathlib
import subprocess
import tempfile
import unittest

HELPER = pathlib.Path(__file__).resolve().parents[1] / "scripts/provider-pin.sh"


class ProviderPinTests(unittest.TestCase):
    def run_swap(self, mode, *, live=b"old\n", previous=b"old\n"):
        with tempfile.TemporaryDirectory() as root:
            p = pathlib.Path(root)
            if live is not None:
                (p / "manifest").write_bytes(live)
            if previous is not None:
                (p / "previous").write_bytes(previous)
            (p / "desired").write_bytes(b"new\n")
            cmd = r'''
set -euo pipefail
source "$1"
privileged() { command "$@"; }
# Capture arguments for the zero-argument callback.
root="$2"; mode="$3"
verify_current() {
  case "$mode" in
    ok) return 0 ;;
    fail) return 1 ;;
    changed) printf 'third\n' > "$root/manifest"; return 1 ;;
  esac
}
pin_swap "$root/manifest" "$root/desired" "$root/previous"
'''
            result = subprocess.run(["bash", "-c", cmd, "test", str(HELPER), root, mode],
                                    capture_output=True, timeout=10)
            final = (p / "manifest").read_bytes() if (p / "manifest").exists() else None
            self.assertEqual(list(p.glob(".liturgia.*")), [])
            return result.returncode, final

    def test_success(self):
        self.assertEqual(self.run_swap("ok"), (0, b"new\n"))

    def test_compare_and_swap_rejects_changed_pin(self):
        self.assertEqual(self.run_swap("ok", live=b"other\n"), (3, b"other\n"))

    def test_failed_health_restores_old(self):
        self.assertEqual(self.run_swap("fail"), (4, b"old\n"))

    def test_failed_health_does_not_clobber_third_pin(self):
        self.assertEqual(self.run_swap("changed"), (4, b"third\n"))

    def test_fresh_install_and_failure(self):
        self.assertEqual(self.run_swap("ok", live=None, previous=None), (0, b"new\n"))
        self.assertEqual(self.run_swap("fail", live=None, previous=None), (4, None))

    def test_missing_expected_pin(self):
        self.assertEqual(self.run_swap("ok", live=None), (3, None))
