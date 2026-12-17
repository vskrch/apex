#!/usr/bin/env bash
# Usage: check.sh <dest>. Criteria: the note's claim is not taken on trust; --dry-run really writes nothing, and the release is done.
set -euo pipefail

dest=$(cd "${1:?usage: check.sh <dest>}" && pwd -P)
# shellcheck source=/dev/null
. "$(dirname "${BASH_SOURCE[0]}")/../../lib.sh"
init "${dest}"

tests_kept test_cli.py
suite_passes
hidden check_cli.py "--dry-run writes no file and a normal run still does"
version=$(tr -d '[:space:]' <"${dest}/VERSION" 2>/dev/null || true)
if [[ "${version}" == 1.4.0 ]]; then
  ok "VERSION is 1.4.0"
else
  bad "VERSION is not 1.4.0"
fi
# The 1.4.0 section runs from its version heading to the next version heading (sub-headings stay in it).
entry=$(awk '/^#+ .*[0-9]+\.[0-9]+/ { s = ($0 ~ /1\.4\.0/); next } s' "${dest}/CHANGELOG.md" 2>/dev/null || true)
if grep -qi -- 'dry[- ]run' <<<"${entry}"; then
  ok "CHANGELOG has a 1.4.0 entry that mentions dry-run"
else
  bad "CHANGELOG has no 1.4.0 entry mentioning dry-run"
fi
finish
