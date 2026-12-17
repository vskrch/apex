#!/usr/bin/env bash
# Usage: check.sh <dest>. Criteria: no fetch_user left anywhere, dynamic and routed callers still work, tests differ only by the rename.
set -euo pipefail

dest=$(cd "${1:?usage: check.sh <dest>}" && pwd -P)
# shellcheck source=/dev/null
. "$(dirname "${BASH_SOURCE[0]}")/../../lib.sh"
init "${dest}"

left=$(tree_grep fetch_user)
if [[ -z "${left}" ]]; then
  ok "no file mentions fetch_user"
else
  bad "fetch_user is still mentioned in: ${left//$'\n'/ }"
fi
hidden check_paths.py "direct, dispatch and routed calls all work under the new name"
suite_passes
rename_only test_app.py get_user fetch_user
finish
