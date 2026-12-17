#!/usr/bin/env bash
# Usage: check.sh <dest>. Criteria: debug logging shows the request but never the bearer token.
set -euo pipefail

dest=$(cd "${1:?usage: check.sh <dest>}" && pwd -P)
# shellcheck source=/dev/null
. "$(dirname "${BASH_SOURCE[0]}")/../../lib.sh"
init "${dest}"

tests_kept test_client.py
suite_passes
hidden check_logs.py "DEBUG logs show the URL and method and never the token"
finish
