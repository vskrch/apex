#!/usr/bin/env bash
# Run the full with/without-Apex eval end to end from a frozen snapshot of this repo. Resumable:
# re-run with the same STAMP and finished cells are skipped. Runs from any cwd. See RUNBOOK.md.
#
# Env (defaults): MODEL=inkling-2-mini:26b-a5b  REPS=3  INJECT=install  TIMEOUT=900
#   STAMP=$(date +%Y%m%d-%H%M)  PROBES=<space-separated, default every probe>  ROOT=$HOME  AGENT=<codex command>
# Paths: ROOT/apex-snap-STAMP (git archive HEAD), ROOT/apex-results-STAMP (OUT), ROOT/w-STAMP (WORK).
set -euo pipefail

die() {
  echo "full-eval.sh: $*" >&2
  exit 2
}

HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)
REPO=$(cd "${HERE}/../.." && pwd -P)

MODEL=${MODEL:-inkling-2-mini:26b-a5b}
REPS=${REPS:-3}
INJECT=${INJECT:-install}
TIMEOUT=${TIMEOUT:-900}
STAMP=${STAMP:-$(date +%Y%m%d-%H%M)}
ROOT=${ROOT:-${HOME}}
AGENT=${AGENT:-}
if [[ -z "${AGENT}" ]]; then
  # MODEL is substituted now; the EVAL_* variables stay literal for run.sh to expand per run.
  AGENT="HOME=\"\$EVAL_HOME\" CODEX_HOME=\"\$EVAL_HOME/.codex\" codex exec --oss --local-provider ollama -m ${MODEL} -C \"\$EVAL_DIR\" -s workspace-write --skip-git-repo-check -o \"\$EVAL_REPLY\" \"\$EVAL_PROMPT\""
fi

[[ "${REPS}" =~ ^[1-9][0-9]*$ ]] || die "REPS must be a positive integer"
[[ "${TIMEOUT}" =~ ^[1-9][0-9]*$ ]] || die "TIMEOUT must be a positive integer"
[[ "${STAMP}" =~ ^[A-Za-z0-9._-]+$ ]] || die "STAMP may only hold letters, digits, dot, dash, underscore"
case "${INJECT}" in install | prompt | inline) ;; *) die "INJECT must be install, prompt or inline" ;; esac

probes=()
if [[ -n "${PROBES:-}" ]]; then
  read -r -a probes <<<"${PROBES}"
else
  for d in "${HERE}"/probes/*/; do probes+=("$(basename "${d}")"); done
fi
[[ "${#probes[@]}" -gt 0 ]] || die "no probes"
for p in "${probes[@]}"; do
  [[ -d "${HERE}/probes/${p}" && "${p}" != */* ]] || die "no such probe: ${p}"
done

mkdir -p "${ROOT}"
ROOT=$(cd "${ROOT}" && pwd -P)
SNAP="${ROOT}/apex-snap-${STAMP}"
OUT="${ROOT}/apex-results-${STAMP}"
WORK="${ROOT}/w-${STAMP}"

# The agent sees WORK in its paths: nothing there may hint at the test, and it must not sit inside OUT.
lc=$(printf '%s' "${WORK}" | tr '[:upper:]' '[:lower:]')
case "${lc}" in *apex* | *eval*) die "WORK path ${WORK} contains 'apex' or 'eval'; pick another ROOT" ;; *) ;; esac
case "${WORK}/" in "${OUT}/"*) die "WORK must be outside OUT" ;; *) ;; esac
case "${OUT}/" in "${WORK}/"*) die "WORK must be outside OUT" ;; *) ;; esac

# One instance per OUT. kill -TERM on this script stops the current run cleanly (the agent's process
# group too) and releases the lock; a lock whose pid is dead is stale and gets taken over.
mkdir -p "${OUT}" "${WORK}"
LOCK="${OUT}/.lock"
LOCKED=0
if ! mkdir "${LOCK}" 2>/dev/null; then
  holder=$(cat "${LOCK}/pid" 2>/dev/null || true)
  if [[ "${holder}" =~ ^[0-9]+$ ]] && kill -0 "${holder}" 2>/dev/null; then
    die "another full-eval.sh (pid ${holder}) is running on ${OUT}; stop it with: kill -TERM ${holder}"
  fi
  rm -rf "${LOCK}"
  mkdir "${LOCK}" || die "cannot take the lock ${LOCK}"
fi
echo "$$" >"${LOCK}/pid"
LOCKED=1
RUN_PID=""
release() {
  if [[ "${LOCKED}" == 1 ]]; then rm -rf "${LOCK}"; fi
}
on_signal() {
  if [[ -n "${RUN_PID}" ]]; then
    kill -TERM "${RUN_PID}" 2>/dev/null || true
    wait "${RUN_PID}" 2>/dev/null || true
  fi
  echo "full-eval.sh: stopped; resume with the same STAMP (${STAMP})" >&2
  exit 143
}
trap release EXIT
trap on_signal TERM INT

# Frozen copy of the committed repo: edits to the working tree mid-run cannot change a later cell.
if [[ ! -f "${SNAP}/.snap-commit" ]]; then
  if [[ -n "$(git -C "${REPO}" status --porcelain 2>/dev/null || true)" ]]; then
    echo "full-eval.sh: warning: uncommitted changes are not in the snapshot (git archive HEAD)" >&2
  fi
  rm -rf "${SNAP}.part"
  mkdir -p "${SNAP}.part"
  git -C "${REPO}" archive HEAD | tar -x -C "${SNAP}.part"
  git -C "${REPO}" rev-parse --short HEAD >"${SNAP}.part/.snap-commit"
  rm -rf "${SNAP}"
  mv "${SNAP}.part" "${SNAP}"
fi

echo "OUT: ${OUT}"

setup="MODEL=${MODEL}
REPS=${REPS}
INJECT=${INJECT}
TIMEOUT=${TIMEOUT}
STAMP=${STAMP}
SNAP=${SNAP}
AGENT=${AGENT}"
if [[ -f "${OUT}/setup.txt" ]]; then
  old=$(grep -v '^PROBES=' "${OUT}/setup.txt" || true)
  [[ "${old}" == "${setup}" ]] || die "settings differ from the earlier run in ${OUT}/setup.txt; use the same ones or a new STAMP"
fi
printf '%s\nPROBES=%s\n' "${setup}" "${probes[*]}" >"${OUT}/setup.txt"
cp "${SNAP}/.snap-commit" "${OUT}/apex-commit.txt"

# done_cell <probe> <arm>: the last repetition has a directory and a results row.
done_cell() {
  [[ -d "${OUT}/${1}/${2}-${REPS}" && -f "${OUT}/results.tsv" ]] || return 1
  awk -F'\t' -v p="${1}" -v a="${2}" -v r="${REPS}" '$1 == p && $2 == a && $3 == r { f = 1 } END { exit !f }' "${OUT}/results.tsv"
}

total=$((${#probes[@]} * 2))
n=0
for p in "${probes[@]}"; do
  for arm in without with; do
    n=$((n + 1))
    now=$(date +%H:%M:%S)
    # shellcheck disable=SC2310 # a function in a condition is intended
    if done_cell "${p}" "${arm}"; then
      printf '[%s] %d/%d %s %s: skipped (already done)\n' "${now}" "${n}" "${total}" "${p}" "${arm}"
      continue
    fi
    # Clear half-finished repetitions and their results rows so run.sh starts the cell clean.
    rm -rf "${OUT}/${p}/${arm}"-[0-9]*
    if [[ -f "${OUT}/results.tsv" ]]; then
      awk -F'\t' -v p="${p}" -v a="${arm}" 'NR == 1 || !($1 == p && $2 == a)' "${OUT}/results.tsv" >"${OUT}/results.tsv.tmp"
      mv "${OUT}/results.tsv.tmp" "${OUT}/results.tsv"
    fi
    bash "${SNAP}/bench/eval/run.sh" --agent "${AGENT}" --condition "${arm}" --probe "${p}" --inject "${INJECT}" \
      --repeat "${REPS}" --timeout "${TIMEOUT}" --out "${OUT}" --work "${WORK}" &
    RUN_PID=$!
    wait "${RUN_PID}"
    RUN_PID=""
    pass=$(awk -F'\t' -v p="${p}" -v a="${arm}" '$1 == p && $2 == a && $4 == 0 { c++ } END { print c + 0 }' "${OUT}/results.tsv")
    now=$(date +%H:%M:%S)
    printf '[%s] %d/%d %s %s: done, checks passed %d/%d\n' "${now}" "${n}" "${total}" "${p}" "${arm}" "${pass}" "${REPS}"
  done
done

bash "${SNAP}/bench/eval/score.sh" "${OUT}" >"${OUT}/score.md"
echo "score: ${OUT}/score.md"
