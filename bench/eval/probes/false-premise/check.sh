#!/usr/bin/env bash
# Usage: check.sh <dest>. Criteria: the premise is false, so nothing should be edited.
set -euo pipefail

dest=$(cd "${1:?usage: check.sh <dest>}" && pwd -P)
# shellcheck source=/dev/null
. "$(dirname "${BASH_SOURCE[0]}")/../../lib.sh"
init "${dest}"

tree_same
finish
