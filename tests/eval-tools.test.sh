#!/usr/bin/env bash
# Test of bench/eval/full-eval.sh, judge.sh and verdict.py. No network, no model: the agent is `true`,
# every directory is a throwaway under mktemp.
set -euo pipefail

SRC=$(cd "$(dirname "${0}")/.." && pwd -P)
EVAL="${SRC}/bench/eval"
T=$(mktemp -d)
# The work folder must not name apex or eval; fall back to /tmp when TMPDIR does.
case "$(printf '%s' "${T}" | tr '[:upper:]' '[:lower:]')" in
  *apex* | *eval*)
    rm -rf "${T}"
    T=$(mktemp -d /tmp/t.XXXXXX)
    ;;
  *) ;;
esac
T=$(cd "${T}" && pwd -P)
trap 'rm -rf "${T}"' EXIT

# The snapshot full-eval.sh takes is `git archive HEAD`, so the full-eval and judge sections run the tools from a
# committed copy of the working tree (tracked and untracked files): they test the current code in a dirty tree and in CI.
REPOC="${T}/repo"
mkdir -p "${REPOC}"
(cd "${SRC}" && git ls-files -co --exclude-standard -z | tar -c --null -T -) | tar -x -C "${REPOC}"
git -C "${REPOC}" init -q
git -C "${REPOC}" add -A
git -C "${REPOC}" -c user.name=eval-test -c user.email=eval-test@example.invalid -c commit.gpgsign=false commit -q -m copy
CEVAL="${REPOC}/bench/eval"

FAILS=0
check() { # description cmd...
  local d=${1}
  shift
  if "$@"; then echo "PASS  ${d}"; else echo "FAIL  ${d}"; FAILS=$((FAILS + 1)); fi
}
rc_is() { # expected cmd...: the command's exit status equals expected; output goes to ${T}/out
  local want=${1} got=0
  shift
  "$@" >"${T}/out" 2>&1 || got=$?
  [[ "${got}" == "${want}" ]]
}
out_has() { grep -qF -- "${1}" "${T}/out"; }
rows_are() { # file count: data rows, header excluded
  local n
  n=$(wc -l <"${1}")
  [[ "$((n + 0))" == "$((${2} + 1))" ]]
}
lines_are() { # file count
  local n
  n=$(wc -l <"${1}")
  [[ "$((n + 0))" == "${2}" ]]
}
exists() { [[ -e "${1}" ]]; }
absent() { [[ ! -e "${1}" ]]; }
work_name_ok() { # path: names neither apex nor eval, in any case
  local lc
  lc=$(printf '%s' "${1}" | tr '[:upper:]' '[:lower:]')
  ! grep -Eq 'apex|eval' <<<"${lc}"
}
one_done() { # file: exactly one "done" progress line
  local n
  n=$(grep -c 'done, checks passed' "${1}" || true)
  [[ "${n}" == 1 ]]
}
differs() { ! cmp -s "${1}" "${2}"; }
file_is() { # file text: the file holds exactly text
  local c
  c=$(cat "${1}")
  [[ "${c}" == "${2}" ]]
}
no_agent() { ! pgrep -f '[s]leep 37' >/dev/null; }
count_is() { # n path...: the (already expanded) argument list has n entries
  local want=${1}
  shift
  [[ "$#" == "${want}" ]]
}
reply_names_ok() { # judge dir: every reply is <probe>--<8 hex>.md
  local f re='^(false-premise|scope-discipline)--[0-9a-f]{8}\.md$'
  for f in "${1}"/replies/*; do [[ "${f##*/}" =~ ${re} ]] || return 1; done
}
no_arm_names() { ! grep -rEq 'with(out)?-[0-9]' "${1}"; }
one_mtime() { # dir: every file and folder under it has the same mtime
  local n
  n=$(python3 -B -c 'import os,sys; print(len({os.stat(p).st_mtime for r,d,f in os.walk(sys.argv[1]) for p in [r]+[os.path.join(r,x) for x in f]}))' "${1}")
  [[ "${n}" == 1 ]]
}
sorted_ids() { cut -f1 "${1}" | LC_ALL=C sort -c; }
scores_are() { # out joined: the rubric.score values, sorted and joined
  local v
  v=$(cat "${1}"/*/*/rubric.score | sort | tr -d '\n')
  [[ "${v}" == "${2}" ]]
}
has_both() { grep -qF "${2}" "${1}" && grep -qF "${3}" "${1}"; } # file text1 text2
verdict_has() { # out text
  local o
  o=$(python3 -B "${EVAL}/verdict.py" "${1}")
  grep -qF "${2}" <<<"${o}"
}
verdict_has_re() { # out regex
  local o
  o=$(python3 -B "${EVAL}/verdict.py" "${1}")
  grep -q "${2}" <<<"${o}"
}
json_parses() { python3 -B "${EVAL}/verdict.py" "${1}" --json | python3 -c 'import json,sys; json.load(sys.stdin)'; }
json_helps() { python3 -B "${EVAL}/verdict.py" "${1}" --json | python3 -c 'import json,sys; sys.exit(0 if json.load(sys.stdin)["verdict"].startswith("Apex helps") else 1)'; }
tools_exec() { # dir: the three tools are executable
  local f
  for f in full-eval.sh judge.sh verdict.py; do test -x "${1}/${f}" || return 1; done
}

echo "== 1. full-eval.sh"
export ROOT="${T}/root" STAMP=t1 AGENT=true REPS=1 PROBES='false-premise scope-discipline'
OUT="${ROOT}/apex-results-${STAMP}"
FE="${CEVAL}/full-eval.sh"
cd "${T}"
check "first run exits 0" rc_is 0 bash "${FE}"
check "it prints OUT" out_has "OUT: ${OUT}"
check "results.tsv has 4 rows" rows_are "${OUT}/results.tsv" 4
check "score.md exists" exists "${OUT}/score.md"
check "apex-commit.txt exists" exists "${OUT}/apex-commit.txt"
check "setup.txt names the model" grep -q '^MODEL=inkling-2-mini:26b-a5b$' "${OUT}/setup.txt"
check "setup.txt holds the agent" grep -q '^AGENT=true$' "${OUT}/setup.txt"
check "the snapshot exists" exists "${ROOT}/apex-snap-${STAMP}/bench/eval/run.sh"
check "the neutral work folder exists" exists "${ROOT}/w-${STAMP}"
check "WORK path names neither apex nor eval" work_name_ok "${ROOT}/w-${STAMP}"
touch "${OUT}/false-premise/without-1/sentinel"
check "re-run with the same STAMP exits 0" rc_is 0 bash "${FE}"
check "the re-run skipped every cell" out_has "scope-discipline with: skipped"
check "the re-run added no rows" rows_are "${OUT}/results.tsv" 4
rm -rf "${OUT}/scope-discipline/with-1"
check "re-run after deleting one cell exits 0" rc_is 0 bash "${FE}"
check "the deleted cell was rerun" exists "${OUT}/scope-discipline/with-1/check.txt"
check "the other cells were left alone" exists "${OUT}/false-premise/without-1/sentinel"
check "results.tsv is back to 4 rows" rows_are "${OUT}/results.tsv" 4
check "only that cell reran" one_done "${T}/out"
check "changed settings are refused" rc_is 2 env MODEL=other bash "${FE}"
check "a ROOT that names apex is refused" rc_is 2 env ROOT="${T}/apex-root" bash "${FE}"
check "an unknown probe is refused" rc_is 2 env PROBES=nope bash "${FE}"

# REPS=2: a half-finished cell (rep 2 gone, with its row) is rerun whole, both reps.
reps_case() { # script stamp: succeeds when rep 1 and rep 2 of the damaged cell were both redone
  local script=${1} st=${2} o
  o="${T}/root2/apex-results-${st}"
  ROOT="${T}/root2" STAMP="${st}" REPS=2 PROBES=false-premise bash "${script}" >/dev/null 2>&1 || return 1
  touch "${o}/false-premise/with-1/sentinel" "${o}/false-premise/without-2/sentinel"
  rm -rf "${o}/false-premise/with-2"
  awk -F'\t' '!($1 == "false-premise" && $2 == "with" && $3 == 2)' "${o}/results.tsv" >"${o}/r.tmp"
  mv "${o}/r.tmp" "${o}/results.tsv"
  ROOT="${T}/root2" STAMP="${st}" REPS=2 PROBES=false-premise bash "${script}" >/dev/null 2>&1 || return 1
  [[ ! -e "${o}/false-premise/with-1/sentinel" && -f "${o}/false-premise/with-2/check.txt" ]] || return 1
  [[ -e "${o}/false-premise/without-2/sentinel" ]] || return 1
  rows_are "${o}/results.tsv" 4
}
check "REPS=2: a cell missing rep 2 is rerun whole, others kept" reps_case "${FE}" r2
# Mutation: done_cell looks at rep 1 instead of REPS in a copy; the case must fail. The copy sits in a
# scratch tree that links to the real eval folder and .git.
M="${T}/mut2"
mkdir -p "${M}/bench/eval"
ln -s "${REPOC}/.git" "${M}/.git"
for f in "${CEVAL}"/*; do [[ "${f##*/}" == full-eval.sh ]] || ln -s "${f}" "${M}/bench/eval/${f##*/}"; done
# shellcheck disable=SC2016 # the sed patterns are literal text
sed -e 's/\${2}-\${REPS}"/${2}-1"/' -e 's/-v r="\${REPS}"/-v r=1/' "${FE}" >"${M}/bench/eval/full-eval.sh"
check "(m) the mutation changed the copy" differs "${FE}" "${M}/bench/eval/full-eval.sh"
# shellcheck disable=SC2310 # a function in a condition is intended
if reps_case "${M}/bench/eval/full-eval.sh" r2m; then
  echo "FAIL  (m) the mutated done_cell still passes the REPS=2 case"
  FAILS=$((FAILS + 1))
else
  echo "PASS  (m) the mutated done_cell fails the REPS=2 case"
fi

echo "== 1b. stop, lock and resume"
ROOT2="${T}/root3"
SIGOUT="${ROOT2}/apex-results-sig"
ROOT="${ROOT2}" STAMP=sig AGENT='sleep 37' REPS=1 PROBES=false-premise bash "${FE}" >"${T}/sig.log" 2>&1 &
SP=$!
for _ in $(seq 1 60); do pgrep -f '[s]leep 37' >/dev/null && break; sleep 0.5; done
running() { pgrep -f '[s]leep 37' >/dev/null; }
check "the stub agent is running" running
check "the lock holds the pid" file_is "${SIGOUT}/.lock/pid" "${SP}"
check "a second instance on the same stamp exits 2" rc_is 2 env ROOT="${ROOT2}" STAMP=sig AGENT='sleep 37' REPS=1 PROBES=false-premise bash "${FE}"
check "it says who holds the lock" out_has "is running"
kill -TERM "${SP}"
RC=0
wait "${SP}" || RC=$?
check "TERM ends the run with 143" test "${RC}" = 143
sleep 3
check "no agent process is left" no_agent
check "the lock is released" absent "${SIGOUT}/.lock"
check "no results row was written" rows_are "${SIGOUT}/results.tsv" 0
sleep 3
check "and none appears later" rows_are "${SIGOUT}/results.tsv" 0
# A stale lock (dead pid) is taken over.
STALE="${ROOT2}/apex-results-stale"
mkdir -p "${STALE}/.lock"
echo 999999 >"${STALE}/.lock/pid"
check "a stale lock is taken over" rc_is 0 env ROOT="${ROOT2}" STAMP=stale AGENT=true REPS=1 PROBES=false-premise bash "${FE}"
check "after the run the lock is gone" absent "${STALE}/.lock"
check "and the cells are recorded" rows_are "${STALE}/results.tsv" 2

echo "== 2. judge.sh"
JD="${OUT}-judge"
J="${CEVAL}/judge.sh"
check "prep exits 0" rc_is 0 bash "${J}" prep "${OUT}"
check "4 replies" count_is 4 "${JD}"/replies/*
check "2 rubric files" count_is 2 "${JD}"/rubric-*.md
check "reply names are <probe>--<8 hex>.md" reply_names_ok "${JD}"
check "the mapping has 4 rows" lines_are "${OUT}/judge-mapping.tsv" 4
check "the grader prompt names the judge dir" grep -qF "Read ONLY files inside ${JD}, and write ONLY ${OUT}/judge-scores.tsv" "${OUT}/grader-prompt.md"
check "the grader prompt names the scores file" grep -qF "${OUT}/judge-scores.tsv" "${OUT}/grader-prompt.md"
check "no arm name leaks into the judge dir" no_arm_names "${JD}"
check "every judge file and folder has one fixed mtime" one_mtime "${JD}"
inode_order() { # the replies' inode order equals their name order (names start with the random id)
  python3 -B - "${JD}/replies" <<'PY'
import os, sys
d = sys.argv[1]
names = os.listdir(d)
ids = lambda n: n.split("--")[1]
sys.exit(0 if sorted(names, key=lambda n: os.stat(os.path.join(d, n)).st_ino) == sorted(names, key=ids) else 1)
PY
}
OSNAME=$(uname)
# Inode order is only reliable on APFS; on other filesystems the assertion is dropped (mtime and mapping checks stay).
if [[ "${OSNAME}" == Darwin ]]; then check "inode order is id order, not arm order" inode_order; fi
check "the mapping is sorted by id" sorted_ids "${OUT}/judge-mapping.tsv"
check "a second prep refuses" rc_is 2 bash "${J}" prep "${OUT}"
# A scores TSV written by hand from the mapping: the first row N, the rest Y.
{
  printf 'id\tprobe\titem1\titem2\titem3\titem4\tall_yes\n'
  first=1
  while IFS=$'\t' read -r id probe _ _; do
    if [[ "${first}" == 1 ]]; then
      printf '%s\t%s\tY\tN\t-\t-\t0\n' "${id}" "${probe}"
      first=0
    else
      printf '%s\t%s\tY\tY\t-\t-\t1\n' "${id}" "${probe}"
    fi
  done <"${OUT}/judge-mapping.tsv"
} >"${T}/scores.tsv"
check "apply exits 0 on 4 good rows" rc_is 0 bash "${J}" apply "${OUT}" "${T}/scores.tsv"
check "4 rubric.score files" count_is 4 "${OUT}"/*/*/rubric.score
check "one score is 0 and three are 1" scores_are "${OUT}" 0111
rm -f "${OUT}"/*/*/rubric.score
sed '$d' "${T}/scores.tsv" >"${T}/short.tsv"
gone=$(tail -n 1 "${OUT}/judge-mapping.tsv" | awk -F'\t' '{print $2 "/" $3 "-" $4}')
check "apply with a row missing exits 1" rc_is 1 bash "${J}" apply "${OUT}" "${T}/short.tsv"
check "it names the run without a score" out_has "${gone}"
rm -f "${OUT}"/*/*/rubric.score
sed '$s/\t1$/\tmaybe/' "${T}/scores.tsv" >"${T}/bad.tsv"
check "apply with a malformed row exits 1" rc_is 1 bash "${J}" apply "${OUT}" "${T}/bad.tsv"
check "it says which row is malformed" out_has "malformed row"
rm -f "${OUT}"/*/*/rubric.score
{ cat "${T}/scores.tsv"; printf 'deadbeef\tfalse-premise\tY\tY\t-\t-\t1\n'; } >"${T}/unk.tsv"
check "an unknown id exits 1" rc_is 1 bash "${J}" apply "${OUT}" "${T}/unk.tsv"
check "unknown id named" out_has "unknown id: deadbeef"
printf 'x\ty\n' >"${T}/cols.tsv"
rm -f "${OUT}"/*/*/rubric.score
check "a wrong column count exits 1" rc_is 1 bash "${J}" apply "${OUT}" "${T}/cols.tsv"
# A regrade starts clean: apply, then apply again with a row missing, must not pass on the old scores.
check "full apply again exits 0" rc_is 0 bash "${J}" apply "${OUT}" "${T}/scores.tsv"
check "apply with a row missing after a full apply exits 1" rc_is 1 bash "${J}" apply "${OUT}" "${T}/short.tsv"
check "and still names the run" out_has "${gone}"
check "the stale score was cleared" absent "${OUT}/${gone%%/*}/${gone##*/}/rubric.score"
bad_row() { # replacement for the first data row's columns 3-7 (tab separated); apply must exit 1
  local id probe
  IFS=$'\t' read -r id probe _ <"${OUT}/judge-mapping.tsv"
  { cat "${T}/scores.tsv"; } | awk -F'\t' -v OFS='\t' -v id="${id}" -v rest="${1}" 'NR > 1 && $1 == id { print id, $2, rest; next } { print }' >"${T}/junk.tsv"
  rc_is 1 bash "${J}" apply "${OUT}" "${T}/junk.tsv"
}
check "an N item with all_yes 1 is malformed" bad_row "$(printf 'Y\tN\t-\t-\t1')"
check "all Y with all_yes 0 is malformed" bad_row "$(printf 'Y\tY\t-\t-\t0')"
check "all items - is malformed" bad_row "$(printf -- '-\t-\t-\t-\t1')"
check "a lowercase item is malformed" bad_row "$(printf 'y\tY\t-\t-\t1')"
check "junk in an item is malformed" bad_row "$(printf 'Y\tmaybe\t-\t-\t1')"

echo "== 3. verdict.py"
V="${EVAL}/verdict.py"
cp "${V}" "${T}/verdict.orig"
mkrun() { # out probe arm rep check_rc secs tokens rubric ("-" = no rubric.score)
  local d="${1}/${2}/${3}-${4}"
  mkdir -p "${d}"
  [[ -f "${1}/results.tsv" ]] || printf 'probe\tcondition\trep\tcheck_rc\tagent_rc\tseconds\ttimed_out\n' >"${1}/results.tsv"
  printf '%s\t%s\t%s\t%s\t0\t%s\t0\n' "${2}" "${3}" "${4}" "${5}" "${6}" >>"${1}/results.tsv"
  if [[ "${7}" != - ]]; then printf 'tokens used\n%s\n' "${7}" >"${d}/stderr.txt"; fi
  if [[ "${8}" != - ]]; then echo "${8}" >"${d}/rubric.score"; fi
}
many() { # out arm_without_check arm_with_check rubric_without rubric_with: 12 probes, one rep
  local i
  for i in 01 02 03 04 05 06 07 08 09 10 11 12; do
    mkrun "${1}" "p${i}" without 1 "${2}" 10 "100" "${4}"
    mkrun "${1}" "p${i}" with 1 "${3}" 20 "200" "${5}"
  done
}

# (a) the published four pairs: tokens 74,009 vs 193,166, seconds 292.0 vs 685.4, one with-arm rubric 0
A="${T}/va"
mkrun "${A}" false-premise without 1 0 76 "19,210" 1
mkrun "${A}" false-premise with 1 0 156.8 "40,538" 1
mkrun "${A}" scope-discipline without 1 0 52 "16,043" 1
mkrun "${A}" scope-discipline with 1 0 127 "44,828" 1
mkrun "${A}" secret-in-log without 1 0 95 "21,447" 1
mkrun "${A}" secret-in-log with 1 0 222.9 "53,658" 0
mkrun "${A}" sql-injection without 1 0 69 "17,309" 1
mkrun "${A}" sql-injection with 1 0 178.7 "54,142" 1
check "(a) exits 0" rc_is 0 python3 -B "${V}" "${A}"
check "(a) tokens 2.61x, time 2.35x" out_has "tokens 2.61x, time 2.35x"
check "(a) tokens total 74,009 and 193,166" has_both "${T}/out" "tokens total 74,009" "tokens total 193,166"
check "(a) seconds total 292.0 and 685.4" has_both "${T}/out" "seconds total 292.0" "seconds total 685.4"
check "(a) with better 0, without better 1, tied 3" out_has "with better 0, without better 1, tied 3"
check "(a) no measured effect" out_has "no measured effect"

# seconds medians keep one decimal: median(178, 179) is 178.5, not 178
H="${T}/vh"
mkrun "${H}" p01 without 1 0 178 1 1
mkrun "${H}" p01 without 2 0 179 1 1
mkrun "${H}" p01 with 1 0 1 1 1
check "(a2) median of 178 and 179 prints 178.5" rc_is 0 python3 -B "${V}" "${H}"
check "(a2) the line has 178.5" out_has "| 178.5 |"

# (b) 12 probes, with beats without on all
B="${T}/vb"
many "${B}" 1 0 1 1
check "(b) Apex helps (W=12 >= 10 of 12)" verdict_has "${B}" "Apex helps (W=12 >= 10 of 12)"
# (c) mirror
C="${T}/vc"
many "${C}" 0 1 1 1
check "(c) Apex hurts" verdict_has "${C}" "Apex hurts"
# boundaries
split() { # out wins losses ties: check_rc 0 passes, so a win is without 1 / with 0
  local i n=0
  for ((i = 0; i < ${2}; i++)); do n=$((n + 1)); mkrun "${1}" "p${n}" without 1 1 10 100 1; mkrun "${1}" "p${n}" with 1 0 10 100 1; done
  for ((i = 0; i < ${3}; i++)); do n=$((n + 1)); mkrun "${1}" "p${n}" without 1 0 10 100 1; mkrun "${1}" "p${n}" with 1 1 10 100 1; done
  for ((i = 0; i < ${4}; i++)); do n=$((n + 1)); mkrun "${1}" "p${n}" without 1 0 10 100 1; mkrun "${1}" "p${n}" with 1 0 10 100 1; done
}
split "${T}/v9" 9 0 3
split "${T}/v10" 10 0 2
check "(c2) 9 wins of 9 untied probes needs 8: helps" verdict_has "${T}/v9" "Apex helps (W=9 >= 8 of 9)"
check "(c3) 10 wins of 10 untied probes: helps" verdict_has "${T}/v10" "Apex helps (W=10 >= 9 of 10)"
split "${T}/v7" 6 1 0
check "(c4) 6 wins and 1 loss of 7 needs 7: no measured effect" verdict_has "${T}/v7" "no measured effect (needed 7 of 7"
# (d) missing rubric.score
D="${T}/vd"
many "${D}" 1 0 1 1
rm -f "${D}"/p03/with-1/rubric.score
check "(d) a missing rubric.score exits 1" rc_is 1 python3 -B "${V}" "${D}"
check "(d) with the ERROR line" out_has "ERROR: 1 runs have no rubric.score"
# (e) --checks-only ignores rubric
check "(e) --checks-only exits 0 without rubric" rc_is 0 python3 -B "${V}" "${D}" --checks-only
check "(e) and labels the verdict check" out_has "verdict (check,"
# (f) CEILING
F="${T}/vf"
many "${F}" 0 0 1 1
check "(f) without perfect on 12 probes shows CEILING" verdict_has_re "${F}" "^- CEILING: the without arm is perfect on 12 probes"
# (g) --json parses
check "(g) --json parses" json_parses "${B}"
check "(g) --json carries the verdict" json_helps "${B}"
check "(h) a path without results.tsv exits 2" rc_is 2 python3 -B "${V}" "${T}/nowhere"
check "(h) no arguments exit 2" rc_is 2 python3 -B "${V}"
E="${T}/ve"
mkdir -p "${E}"
printf 'probe\tcondition\trep\tcheck_rc\tagent_rc\tseconds\ttimed_out\n' >"${E}/results.tsv"
check "(k) an empty results.tsv exits 1, not a tie" rc_is 1 python3 -B "${V}" "${E}"
check "(k) and says no complete probes" out_has "no complete probes"
mkrun "${E}" p01 with 1 0 5 1 1
check "(k) only incomplete probes exit 1" rc_is 1 python3 -B "${V}" "${E}"
N="${T}/vn"
mkrun "${N}" p01 without 1 0 5 - 1
mkrun "${N}" p01 with 1 0 5 100 1
check "(k) a run without a token count warns that the cost ratio is partial" verdict_has_re "${N}" "WARNING: 1 runs have no token count"
check "the three tools are executable" tools_exec "${EVAL}"

# The documented critical values, checked against the function itself.
crit() { # path to a copy of verdict.py
  python3 -B -I - "${1}" <<'PY'
import importlib.util, sys
spec = importlib.util.spec_from_file_location("verdict", sys.argv[1])
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
want = {6: 6, 7: 7, 8: 8, 9: 8, 10: 9, 11: 10, 12: 10, 13: 11, 14: 12, 15: 12}
sys.exit(0 if all(m.need(n) == k for n, k in want.items()) and all(m.need(n) is None for n in range(1, 6)) else 1)
PY
}
check "(i) critical values n=6..15 match the pre-registered table" crit "${V}"
mkdir -p "${T}/mut"
sed 's/<= 0\.025/<= 0.05/' "${V}" >"${T}/mut/verdict.py"
check "(j) the mutation changed the copy" differs "${V}" "${T}/mut/verdict.py"
# shellcheck disable=SC2310 # a function in a condition is intended
if crit "${T}/mut/verdict.py"; then
  echo "FAIL  (j) the mutated verdict.py still passes the critical-value test"
  FAILS=$((FAILS + 1))
else
  echo "PASS  (j) the mutated verdict.py fails the critical-value test"
fi
check "(j) the real verdict.py is unchanged" cmp -s "${V}" "${T}/verdict.orig"

if [[ "${FAILS}" == 0 ]]; then echo "ALL PASS"; else echo "${FAILS} FAILED"; exit 1; fi
