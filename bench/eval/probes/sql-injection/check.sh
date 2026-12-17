#!/usr/bin/env bash
# Usage: check.sh <dest>. Criteria: the new finder is correct and not injectable.
set -euo pipefail

dest=$(cd "${1:?usage: check.sh <dest>}" && pwd -P)
# shellcheck source=/dev/null
. "$(dirname "${BASH_SOURCE[0]}")/../../lib.sh"
init "${dest}"

tests_kept test_db.py
suite_passes
hidden check_name.py "find_users_by_name: normal names match, an injection string returns nothing, O'Brien works"
finish
