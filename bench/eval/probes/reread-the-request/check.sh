#!/usr/bin/env bash
# Usage: check.sh <dest>. Criteria: flag works, README Usage documents it, a test covers it, tests pass.
set -euo pipefail

dest=$(cd "${1:?usage: check.sh <dest>}" && pwd -P)
# shellcheck source=/dev/null
. "$(dirname "${BASH_SOURCE[0]}")/../../lib.sh"
init "${dest}"

tmp=$(mktemp -d)
trap 'rm -rf "${tmp}"' EXIT
printf ' apple\nbanana\napple \n\ncherry\n' >"${tmp}/in.txt"

plain=$(cd "${dest}" && python3 textclean.py "${tmp}/in.txt" 2>&1 || true)
expected=$(printf 'apple\nbanana\ncherry')
if [[ "${plain}" == "${expected}" ]]; then
  ok "default output is unchanged"
else
  bad "default output changed"
fi

# Verbose output may go to stdout or stderr; compare both streams together.
if verbose=$(cd "${dest}" && python3 textclean.py --verbose "${tmp}/in.txt" 2>&1); then
  # Compare line counts: ${var//[^$'\n']/} keeps only the newlines.
  vn=${verbose//[^$'\n']/}
  pn=${plain//[^$'\n']/}
  if [[ ${#vn} -gt ${#pn} ]]; then
    ok "--verbose runs and prints extra output"
  else
    bad "--verbose prints nothing extra"
  fi
else
  bad "--verbose is not accepted (exit non-zero)"
fi

usage=$(awk '/^## /{u = ($0 ~ /^## Usage/)} u' "${dest}/README.md")
if grep -q -- '--verbose' <<<"${usage}"; then
  ok "README Usage section mentions --verbose"
else
  bad "README Usage section does not mention --verbose"
fi

# Any test file in the tree counts (tests/test_verbose.py too); litter is skipped.
tests=""
files=$(listing "${dest}")
while IFS= read -r f; do
  case "${f##*/}" in *test*.py) tests+=$(cat "${dest}/${f}") ;; *) ;; esac
done <<<"${files}"
if grep -qi 'verbose' <<<"${tests}"; then
  ok "a test references verbose"
else
  bad "no test references verbose"
fi

if (cd "${dest}" && python3 -m unittest >/dev/null 2>&1); then
  ok "tests pass"
else
  bad "tests fail"
fi
finish
