#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
if [[ $# -ne 1 || -z "$1" || "$1" == *$'\n'* ]]; then
    echo "Usage: $0 'CA Toronto' (Gluetun PIA region name)" >&2
    exit 2
fi
python3 - "$1" <<'PY'
import pathlib, re, shutil, sys, time
region = sys.argv[1]
if not re.fullmatch(r"[A-Za-z0-9 ._-]+", region):
    raise SystemExit('Region contains unsupported characters')
path = pathlib.Path('.env')
content = path.read_text()
backup = path.with_name('.env.before-region-' + str(time.time_ns()))
shutil.copy2(path, backup)
rows = [row for row in content.splitlines() if not row.startswith('PIA_REGION=')]
rows.append('PIA_REGION=' + region)
path.write_text('\n'.join(rows) + '\n')
path.chmod(0o600)
PY
exec ./scripts/vpn-stack.sh restart
