#!/bin/sh
set -eu
cd "$(dirname "$0")"
if ! python3 -c 'import sqlite3, ssl, sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then
  echo "请先安装 Python 3.10 或更新版。" >&2
  exit 1
fi
exec python3 server.py --demo --open
