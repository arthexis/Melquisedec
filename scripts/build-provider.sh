#!/usr/bin/env bash
# Create a standalone, revision-pinned provider bundle; no Bible data included.
set -euo pipefail
[[ $# == 2 ]] || { echo 'Usage: build-provider.sh MEL_SHA NEW_DIRECTORY' >&2; exit 2; }
revision="$1"
dest="$2"
[[ "$revision" =~ ^[0-9a-f]{40}$ && ! -e "$dest" ]] || exit 2
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
clible="$HOME/Repos/clible-v2"
clible_pin=29cd72ca592edb6f07211df20d1aa237afed5334
[[ "$(git -C "$root" rev-parse "$revision^{commit}")" == "$revision" ]]
[[ "$(git -C "$clible" rev-parse "$clible_pin^{commit}")" == "$clible_pin" ]]
mkdir -m 0755 "$dest"
git -C "$root" archive "$revision" src/melquisedec | tar -xf - -C "$dest"
git -C "$clible" archive "$clible_pin"  src/clible/__init__.py src/clible/db/__init__.py  src/clible/db/repositories/verse_repo.py src/clible/services/__init__.py  src/clible/services/search_query.py | tar -xf - -C "$dest"
mkdir "$dest/bin"
cat > "$dest/bin/liturgia-mcp" <<'PY'
#!/usr/bin/python3 -I
import sys
from pathlib import Path
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from melquisedec.provider import main
raise SystemExit(main())
PY
chmod 0755 "$dest/bin/liturgia-mcp"
printf '{"melquisedec":"%s","clible":"%s"}\n' "$revision" "$clible_pin" > "$dest/PROVENANCE.json"
test -z "$(find "$dest" -type l -print -quit)"
