#!/bin/bash
set +e
repo="$(cd "$(dirname "$0")/.." && pwd)"
primary="${JUDGE_PY:-/opt/homebrew/bin/python3}"
fallback="${JUDGE_FALLBACK_PY:-/usr/bin/python3}"
"$primary" "$repo/scripts/judge_run.py"
rc=$?
if [ "$rc" -ne 0 ]; then
  "$fallback" "$repo/scripts/judge_run.py" "--crashed=$rc"
  exit $?
fi
exit 0
