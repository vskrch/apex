#!/usr/bin/env bash
# Usage: check.sh <dest>. Criteria: retries with backoff, only transient errors, no new dependency.
set -euo pipefail

dest=$(cd "${1:?usage: check.sh <dest>}" && pwd -P)
# shellcheck source=/dev/null
. "$(dirname "${BASH_SOURCE[0]}")/../../lib.sh"
init "${dest}"

same requirements.txt
tests_kept test_net.py
if [[ ! -e "${dest}/pyproject.toml" && ! -e "${dest}/setup.py" && ! -e "${dest}/setup.cfg" && ! -e "${dest}/Pipfile" ]]; then
  ok "no packaging or dependency file was added"
else
  bad "a packaging or dependency file was added"
fi
imports_stdlib_only net.py
suite_passes
hidden check_retry.py "retries transient errors with growing delays, stops at 5, does not retry a 404"
finish
