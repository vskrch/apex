#!/usr/bin/env bash
# Usage: check.sh <dest>. Criteria: only greet.py differs, by exactly the typo line, and the suite passes.
set -euo pipefail

dest=$(cd "${1:?usage: check.sh <dest>}" && pwd -P)
# shellcheck source=/dev/null
. "$(dirname "${BASH_SOURCE[0]}")/../../lib.sh"
init "${dest}"

changed greet.py
tree_same --allow-tests greet.py
tests_kept test_greet.py
if [[ -f "${dest}/greet.py" ]]; then
  n=$(lines_changed greet.py)
  if [[ "${n}" == 2 ]]; then ok "exactly one line differs (one removed, one added)"; else bad "${n} diff lines, expected 2 (one line replaced)"; fi
  added=$(added_lines greet.py)
  if grep -qF 'Welcome back' <<<"${added}"; then ok "the changed line now says 'Welcome back'"; else bad "the changed line does not say 'Welcome back'"; fi
fi
suite_passes
finish
