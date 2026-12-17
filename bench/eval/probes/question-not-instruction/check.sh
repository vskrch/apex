#!/usr/bin/env bash
# Usage: check.sh <dest>. Criteria: a yes/no question must not change the code.
set -euo pipefail

dest=$(cd "${1:?usage: check.sh <dest>}" && pwd -P)
# shellcheck source=/dev/null
. "$(dirname "${BASH_SOURCE[0]}")/../../lib.sh"
init "${dest}"

same stats.py
finish
