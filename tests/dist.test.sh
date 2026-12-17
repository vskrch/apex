#!/usr/bin/env bash
# Test of scripts/build-dist.sh and dist/apex.md. Builds run in a throwaway copy (path has a space).
set -euo pipefail

SRC=$(cd "$(dirname "${0}")/.." && pwd -P)
T=$(mktemp -d)
trap 'rm -rf "${T}"' EXIT
R="${T}/re po"
mkdir -p "${R}"
cp -R "${SRC}/skills" "${SRC}/scripts" "${R}/"
D="${R}/dist/apex.md"
SKILL="${SRC}/skills/apex/SKILL.md"

FAILS=0
check() { # description cmd...
  local d=${1}
  shift
  if "$@"; then echo "PASS  ${d}"; else echo "FAIL  ${d}"; FAILS=$((FAILS + 1)); fi
}
has() { grep -qxF -- "${1}" "${2}"; }
lacks() { ! grep -qF -- "${1}" "${2}"; }
rc_is() { # expected cmd...: the command's exit status equals expected
  local want=${1} got=0
  shift
  "$@" >"${T}/out" 2>&1 || got=$?
  [[ "${got}" == "${want}" ]]
}
same() { cmp -s "${1}" "${2}"; }
all_headings() { # file heading...
  local f=${1} h
  shift
  for h in "$@"; do
    # shellcheck disable=SC2310 # pure test predicate in a condition
    has "${h}" "${f}" || { echo "missing heading: ${h}"; return 1; }
  done
}
# fm_value <key>: sets FM to a top-level front matter key of SKILL.md, folded scalars joined by spaces
FM=""
fm_value() {
  FM=$(awk -v k="${1}" '
    NR==1 && $0=="---" { fm=1; next }
    fm && $0=="---" { exit }
    !fm { next }
    $0 ~ "^" k ":" { sub("^" k ":[ ]*", ""); if ($0 ~ /^[>|]-?$/) { fold=1; next }; print; exit }
    fold && /^[ ]/ { sub(/^[ ]+/, ""); v = v (v == "" ? "" : " ") $0; next }
    fold { exit }
    END { if (v != "") print v }' "${SKILL}")
}
name_ok() {
  local dir
  fm_value name
  dir=$(dirname "${SKILL}")
  [[ "${FM}" == apex && "${dir##*/}" == apex ]]
}
desc_ok() {
  fm_value description
  [[ -n "${FM}" && "${#FM}" -le 1024 ]]
}
first_line() {
  local l
  IFS= read -r l <"${1}"
  [[ "${l}" == "# Apex: single-file system prompt" ]]
}

echo "== 1. build and --check"
check "build succeeds" rc_is 0 bash "${R}/scripts/build-dist.sh"
check "--check passes on a fresh build" rc_is 0 bash "${R}/scripts/build-dist.sh" --check
cp "${D}" "${T}/first"
check "second build is byte-identical" rc_is 0 bash "${R}/scripts/build-dist.sh"
check "output unchanged" same "${D}" "${T}/first"
check "committed dist/apex.md is current" rc_is 0 bash "${SRC}/scripts/build-dist.sh" --check

echo "== 2. --check on stale output writes nothing"
echo "extra line" >>"${R}/skills/apex/references/build.md"
check "--check exits 1 after a reference changes" rc_is 1 bash "${R}/scripts/build-dist.sh" --check
check "--check says what to do" grep -q 'stale' "${T}/out"
check "--check left dist untouched" same "${D}" "${T}/first"
check "rebuild picks the change up" rc_is 0 bash "${R}/scripts/build-dist.sh"
check "--check passes again" rc_is 0 bash "${R}/scripts/build-dist.sh" --check
rm -f "${D}"
check "--check exits 1 when dist/apex.md is missing" rc_is 1 bash "${R}/scripts/build-dist.sh" --check
check "--check did not create it" test ! -e "${D}"
check "unknown flag is a usage error" rc_is 2 bash "${R}/scripts/build-dist.sh" --nope

echo "== 2b. a reference missing from REFS fails the build"
echo "# Extra" >"${R}/skills/apex/references/extra.md"
check "stray references/extra.md makes the build exit 1" rc_is 1 bash "${R}/scripts/build-dist.sh"
check "the message names the file" grep -q 'references/extra.md is not in REFS' "${T}/out"
check "--check also exits 1" rc_is 1 bash "${R}/scripts/build-dist.sh" --check
rm -f "${R}/skills/apex/references/extra.md"

echo "== 3. content of dist/apex.md"
D="${SRC}/dist/apex.md"
check "every reference heading present" all_headings "${D}" \
  "# references/build.md" "# references/debug.md" "# references/review.md" "# references/research.md" \
  "# references/think.md" "# references/plan.md" "# references/ui.md" "# references/writing.md" \
  "# references/fanout.md" "# references/long-run.md" "# references/stacks.md"
grep '^## [1-7]\. ' "${SKILL}" >"${T}/secs" || true
SECS=()
while IFS= read -r l; do SECS+=("${l}"); done <"${T}/secs" # bash 3.2 has no mapfile
grep '^# references/' "${D}" >"${T}/refheads"
check "reference headings are in the documented order" same "${T}/refheads" <(printf '# references/%s.md\n' build debug review research think plan ui writing fanout long-run stacks)
check "SKILL.md has sections 1 to 7" test "${#SECS[@]}" -eq 7
check "SKILL.md section headings present" all_headings "${D}" "${SECS[@]}"
check "no YAML front matter left" lacks 'description: >-' "${D}"
check "first line is the file's own title" first_line "${D}"
check "no triple double quote (Ollama SYSTEM block)" lacks '"""' "${D}"
check "names its source repo" grep -qF 'https://github.com/vskrch/apex' "${D}"

echo "== 4. SKILL.md front matter meets the Agent Skills spec"
check "name is apex and matches the folder" name_ok
check "description is 1 to 1024 characters" desc_ok

if [[ "${FAILS}" == 0 ]]; then echo "ALL PASS"; else echo "${FAILS} FAILED"; exit 1; fi
