#!/usr/bin/env bash
# Host helper: never installs, reboots, pushes files or runs the optional probe.
set -euo pipefail
if [[ $# -gt 1 || ${1-report} != report ]]; then
  echo "Usage: bash test-r5.sh [report] > fresh-phone-report.txt" >&2
  exit 2
fi
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
sha256sum --check --strict SHA256SUMS >&2
exec adb shell -T 'su -c sh' < ./adb-r5-report.sh
