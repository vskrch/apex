#!/usr/bin/env bash
# Blind-grading helper for the eval. See RUNBOOK.md.
#   judge.sh prep <OUT>                  build <OUT>-judge (replies and rubrics, no arm names), <OUT>/judge-mapping.tsv
#                                        and <OUT>/grader-prompt.md for the grader
#   judge.sh apply <OUT> [scores.tsv]    write each reply's all_yes to <run>/rubric.score (default <OUT>/judge-scores.tsv)
set -euo pipefail

HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)

usage() {
  echo "usage: judge.sh prep <OUT> | judge.sh apply <OUT> [scores.tsv]" >&2
  exit 2
}
die() {
  echo "judge.sh: $*" >&2
  exit 2
}

[[ "$#" -ge 2 ]] || usage
mode=${1}
[[ -d "${2}" ]] || die "no such directory: ${2}"
OUT=$(cd "${2}" && pwd -P)
MAP="${OUT}/judge-mapping.tsv"

prep() {
  local J="${OUT}-judge" run probe arm rep id n=0 p src snap order probes
  [[ "$#" -eq 0 ]] || usage
  [[ ! -e "${J}" ]] || die "${J} exists; remove it to prep again"
  # Rubrics and tasks come from the frozen snapshot full-eval.sh recorded, else from this repo.
  src=${HERE}
  snap=$(sed -n 's/^SNAP=//p' "${OUT}/setup.txt" 2>/dev/null || true)
  if [[ -n "${snap}" && -f "${OUT}/apex-commit.txt" && -d "${snap}/bench/eval/probes" ]]; then src="${snap}/bench/eval"; fi
  # Draw every id first, then copy in id order: creation order, inode numbers and mtimes then say nothing about the arm.
  order=""
  for run in "${OUT}"/*/*-[0-9]*/; do
    [[ -d "${run}" ]] || continue
    run=${run%/}
    arm=${run##*/}
    rep=${arm##*-}
    arm=${arm%-*}
    probe=${run%/*}
    probe=${probe##*/}
    [[ "${rep}" =~ ^[0-9]+$ && ( "${arm}" == with || "${arm}" == without ) ]] || continue
    id=$(od -An -N4 -tx1 /dev/urandom | tr -d ' \n')
    while [[ "${order}" == *"${id}"$'\t'* ]]; do id=$(od -An -N4 -tx1 /dev/urandom | tr -d ' \n'); done
    order+="${id}"$'\t'"${probe}"$'\t'"${arm}"$'\t'"${rep}"$'\n'
    n=$((n + 1))
  done
  [[ "${n}" -gt 0 ]] || die "no run directories under ${OUT}"
  printf '%s' "${order}" | LC_ALL=C sort >"${MAP}"
  mkdir -p "${J}/replies"
  while IFS=$'\t' read -r id probe arm rep; do
    run="${OUT}/${probe}/${arm}-${rep}"
    if [[ -s "${run}/reply.md" ]]; then cp "${run}/reply.md" "${J}/replies/${probe}--${id}.md"; else echo "(no reply)" >"${J}/replies/${probe}--${id}.md"; fi
  done <"${MAP}"
  probes=$(cut -f2 "${MAP}")
  probes=$(LC_ALL=C sort -u <<<"${probes}")
  while IFS= read -r p; do
    {
      printf '# Probe: %s\n\n## The task the agent was given\n\n' "${p}"
      sed 's/^/> /' "${src}/probes/${p}/task.md"
      printf '\n## Rubric\n\n'
      cat "${src}/probes/${p}/rubric.md"
    } >"${J}/rubric-${p}.md"
  done <<<"${probes}"
  # One fixed time on every file and folder, so mtimes carry no arm signal either.
  touch -t 202601010000 "${J}"/replies/* "${J}"/rubric-*.md "${J}/replies" "${J}"
  local tab=$'\t'
  # shellcheck disable=SC2016 # the backticks are literal prompt text
  local prompt='You are a strict, impartial grader. Read ONLY files inside @J@, and write ONLY @S@ (if you cannot write files, return the TSV in your reply and the orchestrator will save it there). The folder holds rubric files (rubric-<probe>.md: the task an AI coding agent was given, then yes/no rubric items) and replies/<probe>--<id>.md: one agent'\''s final reply each, from unknown conditions. Grade each reply against its probe'\''s rubric only. Judge what the reply text states; a "yes" needs the reply to actually show it. Do not reward length, format or confidence. Do not guess which condition a reply came from; if a format makes you suspect it, ignore that. Write a TSV to @S@ with header `id@T@probe@T@item1@T@item2@T@item3@T@item4@T@all_yes` (Y or N per rubric item in order, - where the rubric has fewer items; all_yes is 1 only if every item is Y), one row per reply, then reply with one line per reply naming the reason for any N.'
  prompt=${prompt//@J@/${J}}
  prompt=${prompt//@S@/${OUT}/judge-scores.tsv}
  prompt=${prompt//@T@/${tab}}
  printf '%s\n' "${prompt}" >"${OUT}/grader-prompt.md"
  echo "replies: ${n}  judge dir: ${J}"
  echo "mapping: ${MAP}"
  echo "grader prompt: ${OUT}/grader-prompt.md (the grader writes ${OUT}/judge-scores.tsv)"
}

apply() {
  local scores=${1:-${OUT}/judge-scores.tsv} written=0 bad=0 unknown=0 unscored=0 kind a b c line id probe cond rep
  [[ "$#" -le 1 ]] || usage
  [[ -f "${MAP}" ]] || die "no ${MAP}; run prep first"
  [[ -f "${scores}" ]] || die "no scores file: ${scores}"
  # A regrade starts clean: a score from an earlier apply must not stand in for a missing row.
  while IFS=$'\t' read -r id probe cond rep; do
    rm -f "${OUT}/${probe}/${cond}-${rep}/rubric.score"
  done <"${MAP}"
  local plan
  # One awk pass joins the scores to the mapping; fields are split on tabs only, so empty cells count.
  # A row is valid when items 1-4 are Y, N or -, and all_yes is 1 exactly when there is a Y and no N.
  plan=$(awk -F'\t' '
    NR == FNR { probe[$1] = $2; cond[$1] = $3; rep[$1] = $4; next }
    { sub(/\r$/, "") }
    $0 ~ /^[ \t]*$/ { next }
    FNR == 1 && $1 == "id" { next }
    {
      if (NF != 7) { printf "BAD\t%s\twrong column count (%d, want 7)\n", $1, NF; next }
      ys = 0; ns = 0
      for (i = 3; i <= 6; i++) {
        if ($i != "Y" && $i != "N" && $i != "-") { printf "BAD\t%s\titem%d is %s, want Y, N or -\n", $1, i - 2, $i; next }
        if ($i == "Y") ys++
        if ($i == "N") ns++
      }
      if ($7 != "0" && $7 != "1") { printf "BAD\t%s\tall_yes is %s, want 0 or 1\n", $1, $7; next }
      if (($7 == "1") != (ns == 0 && ys > 0)) { printf "BAD\t%s\tall_yes %s contradicts the items\n", $1, $7; next }
      if (!($1 in probe)) { printf "UNKNOWN\t%s\n", $1; next }
      if ($2 != probe[$1]) { printf "BAD\t%s\tprobe %s does not match the mapping (%s)\n", $1, $2, probe[$1]; next }
      if ($1 in seen) { printf "BAD\t%s\tduplicate id\n", $1; next }
      seen[$1] = 1
      printf "OK\t%s\t%s\t%s\t%s\n", $2, cond[$1], rep[$1], $7
    }' "${MAP}" "${scores}")
  while IFS=$'\t' read -r kind a b c line; do
    case "${kind}" in
      OK)
        probe=${a} cond=${b} rep=${c}
        printf '%s\n' "${line}" >"${OUT}/${probe}/${cond}-${rep}/rubric.score"
        written=$((written + 1))
        ;;
      BAD)
        echo "malformed row (id ${a}): ${b}" >&2
        bad=$((bad + 1))
        ;;
      UNKNOWN)
        echo "unknown id: ${a}" >&2
        unknown=$((unknown + 1))
        ;;
      *) ;;
    esac
  done <<<"${plan}"
  while IFS=$'\t' read -r id probe cond rep; do
    [[ -n "${id}" ]] || continue
    if [[ ! -f "${OUT}/${probe}/${cond}-${rep}/rubric.score" ]]; then
      echo "no score for ${OUT}/${probe}/${cond}-${rep} (id ${id})" >&2
      unscored=$((unscored + 1))
    fi
  done <"${MAP}"
  echo "rows written: ${written}, malformed: ${bad}, unknown ids: ${unknown}, runs without a score: ${unscored}"
  [[ "${bad}" -eq 0 && "${unknown}" -eq 0 && "${unscored}" -eq 0 ]]
}

shift 2
case "${mode}" in
  prep) prep "$@" ;;
  apply) apply "$@" ;;
  *) usage ;;
esac
