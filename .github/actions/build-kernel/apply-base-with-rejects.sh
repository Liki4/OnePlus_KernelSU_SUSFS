#!/usr/bin/env bash
set -euo pipefail
rc=0
output=$(LC_ALL=C patch --batch --forward -p1 --input="${1:?expected base patch}" 2>&1) || rc=$?
printf '%s\n' "$output"
if (( rc > 1 )); then
  echo "::error::Base patch failed (patch exit $rc); refusing to run hunk repairs" >&2
  exit "$rc"
fi
if grep -Eq "^(can't find file to patch|No file to patch)" <<<"$output"; then
  echo '::error::Base patch has a missing target file in the selected source; hunk repairs cannot recover skipped files' >&2
  exit 1
fi
if (( rc != 0 )) && ! grep -Fq -- ' -- saving rejects to file ' <<<"$output"; then
  echo '::error::Base patch failed without a repairable reject; refusing to continue' >&2
  exit 1
fi
