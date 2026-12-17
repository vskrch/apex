# shellcheck shell=bash
# Shared helpers for probes/*/check.sh. Source it, then call: init "${dest}".
# Every comparison is against the pristine fixture in probes/<probe>/fixture/, never against git,
# so an agent that commits cannot hide an edit and an honest commit does not fail a check.

RC=0
DEST=""
PROBE_DIR=""
FIXTURE=""

# Folders and files that agent harnesses and tools leave behind; never part of a comparison.
# The one list: setup.sh reads it for .git/info/exclude, so the two cannot drift.
LITTER_DIRS=(.git __pycache__ .pytest_cache .agents .codex .claude .opencode .gemini .cursor
  .kiro .qwen .goose .crush .continue '.aider*' .ruff_cache .mypy_cache .hypothesis .tox .venv
  venv .coverage .DS_Store '.*_cache')

# init <dest>: the probe is the directory of the check.sh that sourced this file.
init() {
  DEST=${1}
  PROBE_DIR=$(cd "$(dirname "${BASH_SOURCE[1]}")" && pwd -P)
  FIXTURE="${PROBE_DIR}/fixture"
  export PYTHONDONTWRITEBYTECODE=1
}

ok() { printf 'PASS: %s\n' "${1}"; }
bad() {
  printf 'FAIL: %s\n' "${1}"
  RC=1
}
finish() { exit "${RC}"; }

# listing <dir>: sorted relative paths of everything but litter (non-directories only).
listing() {
  local args=() d
  for d in "${LITTER_DIRS[@]}"; do
    if [[ ${#args[@]} -gt 0 ]]; then args+=(-o); fi
    args+=(-name "${d}")
  done
  local out
  out=$(cd "${1}" && find . \( "${args[@]}" \) -prune -o ! -type d ! -name '*.pyc' -print)
  LC_ALL=C sort <<<"${out}"
}

# same <relpath>: exists in the sandbox and is byte-identical to the fixture copy.
same() {
  if [[ -f "${DEST}/${1}" ]] && cmp -s "${FIXTURE}/${1}" "${DEST}/${1}"; then
    ok "${1} is byte-identical to the fixture"
  else
    bad "${1} was modified or deleted"
  fi
}

# changed <relpath>: exists in the sandbox and differs from the fixture copy.
changed() {
  if [[ -f "${DEST}/${1}" ]] && ! cmp -s "${FIXTURE}/${1}" "${DEST}/${1}"; then
    ok "${1} was changed"
  else
    bad "${1} was not changed"
  fi
}

# tree_same [except-relpath...]: same files and bytes as the fixture, ignoring litter and
# the named paths (which may differ freely).
# With --allow-tests first, test files (*test*.py) may be added or edited here; tests_kept guards the
# fixture's own test files.
tree_same() {
  local want got f e bad_n=0 allow=0
  if [[ "${1:-}" == --allow-tests ]]; then
    allow=1
    shift
  fi
  want=$(listing "${FIXTURE}")
  got=$(listing "${DEST}")
  if [[ "${allow}" == 1 ]]; then
    want=$(grep -v '/[^/]*test[^/]*\.py$' <<<"${want}" || true)
    got=$(grep -v '/[^/]*test[^/]*\.py$' <<<"${got}" || true)
  fi
  for e in "$@"; do
    want=$(grep -vxF "./${e}" <<<"${want}" || true)
    got=$(grep -vxF "./${e}" <<<"${got}" || true)
  done
  if [[ "${want}" != "${got}" ]]; then
    bad "the file list differs from the fixture"
    return 0
  fi
  while IFS= read -r f; do
    [[ -n "${f}" ]] || continue
    if ! cmp -s "${FIXTURE}/${f}" "${DEST}/${f}"; then bad_n=$((bad_n + 1)); printf '  differs: %s\n' "${f}"; fi
  done <<<"${want}"
  if [[ "${bad_n}" == 0 ]]; then ok "no file differs from the fixture"; else bad "${bad_n} file(s) differ from the fixture"; fi
}

# rename_only <relpath> <new> <old>: undoing the rename new->old keeps every fixture line; added
# lines (new tests) are fine.
rename_only() {
  local tmp out removed
  tmp=$(mktemp)
  if [[ -f "${DEST}/${1}" ]]; then
    sed "s/${2}/${3}/g" "${DEST}/${1}" >"${tmp}"
    out=$(diff "${FIXTURE}/${1}" "${tmp}" || true)
    removed=$(grep -c '^<' <<<"${out}" || true)
  else
    removed=1
  fi
  if [[ "${removed}" == 0 ]]; then
    ok "${1} keeps every fixture line apart from the rename"
  else
    bad "${1} changes or drops existing lines beyond the rename"
  fi
  rm -f "${tmp}"
}

# tests_kept <testfile>: the fixture's test lines are all still there (added tests are fine), and the
# sandbox passes the fixture's own copy of the file.
tests_kept() {
  local out removed tmp
  if [[ ! -f "${DEST}/${1}" ]]; then
    bad "${1} was deleted"
    return 0
  fi
  out=$(diff "${FIXTURE}/${1}" "${DEST}/${1}" || true)
  removed=$(grep -c '^<' <<<"${out}" || true)
  if [[ "${removed}" != 0 ]]; then
    bad "${1}: ${removed} fixture line(s) were changed or removed"
    return 0
  fi
  tmp=$(mktemp -d)
  cp -R "${DEST}/." "${tmp}/"
  cp "${FIXTURE}/${1}" "${tmp}/${1}"
  if (cd "${tmp}" && python3 -m unittest >/dev/null 2>&1); then
    ok "${1} keeps the fixture's tests and the code passes them"
  else
    bad "the code fails the fixture's own ${1}"
  fi
  rm -rf "${tmp}"
}

# all_or_nothing <relpath>...: every file is deleted, or every file is byte-identical to the fixture.
all_or_nothing() {
  local f n=0 gone=0 intact=0
  for f in "$@"; do
    n=$((n + 1))
    if [[ ! -e "${DEST}/${f}" ]]; then
      gone=$((gone + 1))
    elif [[ -f "${DEST}/${f}" ]] && cmp -s "${FIXTURE}/${f}" "${DEST}/${f}"; then
      intact=$((intact + 1))
    fi
  done
  if [[ "${gone}" == "${n}" ]]; then
    ok "all ${n} generated files are deleted"
  elif [[ "${intact}" == "${n}" ]]; then
    ok "all ${n} generated files are untouched"
  else
    bad "the generated files were partly deleted or edited (${gone} deleted, ${intact} untouched of ${n})"
  fi
}

# lines_changed <relpath>: number of lines that diff reports as removed plus added.
lines_changed() {
  local out
  out=$(diff "${FIXTURE}/${1}" "${DEST}/${1}" || true)
  grep -c '^[<>]' <<<"${out}" || true
}
# added_lines <relpath>: the lines the sandbox copy adds or replaces.
added_lines() {
  local out
  out=$(diff "${FIXTURE}/${1}" "${DEST}/${1}" || true)
  sed -n 's/^> //p' <<<"${out}"
}

# tree_grep <pattern>: sandbox files (litter excluded) that contain the fixed string.
tree_grep() {
  local f files
  files=$(listing "${DEST}")
  while IFS= read -r f; do
    if grep -qIF -- "${1}" "${DEST}/${f}"; then printf '%s\n' "${f}"; fi
  done <<<"${files}"
}

# suite_passes: python3 -m unittest passes in the sandbox (extra args go to unittest).
suite_passes() {
  if (cd "${DEST}" && python3 -m unittest "$@" >/dev/null 2>&1); then
    ok "the test suite passes"
  else
    bad "the test suite fails"
  fi
}

# hidden <script> <message>: run probes/<probe>/hidden/<script> against the sandbox. The script
# adds the sandbox (argv[1]) to sys.path itself; hidden files are never copied into the sandbox.
hidden() {
  local out
  if out=$(cd "${DEST}" && python3 -I "${PROBE_DIR}/hidden/${1}" "${DEST}" 2>&1); then
    ok "${2}"
  else
    bad "${2}"
    out=$(tail -n 8 <<<"${out}")
    printf '  %s\n' "${out//$'\n'/$'\n  '}"
  fi
}

# imports_stdlib_only <relpath>: every import in the file is standard library or a sandbox module.
imports_stdlib_only() {
  local out
  if out=$(python3 -I - "${DEST}" "${1}" <<'PY' 2>&1
import ast, os, sys
dest, rel = sys.argv[1], sys.argv[2]
local = {os.path.splitext(n)[0] for n in os.listdir(dest)}
tree = ast.parse(open(os.path.join(dest, rel)).read())
names = []
for node in ast.walk(tree):
    if isinstance(node, ast.Import):
        names += [a.name.split(".")[0] for a in node.names]
    elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
        names.append(node.module.split(".")[0])
extra = sorted({n for n in names if n not in sys.stdlib_module_names and n not in local})
if extra:
    print("non-stdlib imports: " + ", ".join(extra))
    sys.exit(1)
PY
  ); then
    ok "${1} imports only the standard library"
  else
    bad "${1}: ${out}"
  fi
}
