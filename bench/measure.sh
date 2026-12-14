#!/usr/bin/env bash
# Token-footprint report. Every number is an estimate: tokens ~ bytes / 4.
set -euo pipefail

REPO=$(cd "$(dirname "${0}")/.." && pwd -P)
SK="${REPO}/skills/apex/SKILL.md"
AG="${HOME}/.agents"
REPLACED="caveman ponytail tdd code-review diagnosing-bugs codebase-design domain-modeling research prototype writing-for-agents loop-engineering security-and-hardening source-driven-development karpathy-guidelines"

# Helpers return through globals (TOK SZ FM LB) so no function runs inside $(...).
tok() { TOK=$((($1 + 3) / 4)); }
fsize() { SZ=$(wc -c <"${1}"); SZ=$((SZ)); } # BSD wc pads with spaces; arithmetic trims them
row() { tok "${2}"; printf '  %-36s %8d B  ≈%6d tok\n' "${1}" "${2}" "${TOK}"; }
section() { printf '\n%s\n' "${1}"; }

# fm_get <file> <key>: front-matter value; folds YAML >, >-, | blocks into one line.
fm_get() {
  FM=$(awk -v k="${2}" -v q="'" '
    NR==1 { if ($0!="---") exit; next }
    $0=="---" { exit }
    cap { if ($0 ~ /^[ \t]/ || $0=="") { sub(/^[ \t]+/,""); if ($0!="") v = v (v==""?"":" ") $0; next } cap=0 }
    index($0,k":")==1 {
      s=substr($0,length(k)+2); sub(/^[ \t]+/,"",s); sub(/[ \t]+$/,"",s)
      if (s ~ /^[>|][-+]?$/) cap=1; else v=s
    }
    END {
      c=substr(v,1,1)
      if ((c=="\"" || c==q) && length(v)>1 && substr(v,length(v),1)==c) v=substr(v,2,length(v)-2)
      print v
    }' "${1}")
}
# listing_bytes <SKILL.md>: sets LB to bytes of name + description, what the per-turn listing carries.
listing_bytes() {
  local n
  fm_get "${1}" name
  n=${FM}
  fm_get "${1}" description
  LB=$(printf '%s%s' "${n}" "${FM}" | wc -c)
  LB=$((LB))
}

section "Apex (estimates, ≈ = bytes/4)"
apex_listing=0
if [[ -f "${SK}" ]]; then
  listing_bytes "${SK}"
  apex_listing=${LB}
  fm_get "${SK}" description
  db=$(printf '%s' "${FM}" | wc -c)
  row "always-on (description)" "$((db))"
  fsize "${SK}"
  row "core load (SKILL.md)" "${SZ}"
  rt=0
  for f in "${REPO}"/skills/apex/references/*.md; do
    [[ -f "${f}" ]] || continue
    fsize "${f}"
    row "  references/${f##*/}" "${SZ}"
    rt=$((rt + SZ))
  done
  row "references total" "${rt}"
else
  echo "  skills/apex/SKILL.md not found"
fi

section "Replaced skills (load-on-use equivalent, estimates)"
tot=0 missing=""
for n in ${REPLACED}; do
  f=""
  for d in "${AG}/skills" "${AG}/skills.disabled"; do
    if [[ -f "${d}/${n}/SKILL.md" ]]; then
      f="${d}/${n}/SKILL.md"
      break
    fi
  done
  if [[ -z "${f}" ]]; then
    missing="${missing} ${n}"
    continue
  fi
  fsize "${f}"
  row "${n}" "${SZ}"
  tot=$((tot + SZ))
done
row "total" "${tot}"
if [[ -n "${missing}" ]]; then echo "  missing (skipped):${missing}"; fi
v1=""
for f in "${HOME}"/.apex-backup/*/agents/apex/SKILL.md; do
  if [[ -f "${f}" ]]; then v1=${f}; fi # glob sorts by timestamp; keep the newest
done
if [[ -n "${v1}" ]]; then
  fsize "${v1}"
  row "apex-v1 (backup)" "${SZ}"
else
  echo "  apex-v1: no backup found"
fi

# scan_dir <dir>: sets CNT and BYT (name + description bytes of every resolvable SKILL.md)
CNT=0 BYT=0
scan_dir() {
  local e f n
  CNT=0 BYT=0
  for e in "${1}"/*; do
    f="${e}/SKILL.md"
    [[ -f "${f}" ]] || continue
    n=${e##*/}
    [[ "${n}" != synced ]] || continue
    CNT=$((CNT + 1))
    listing_bytes "${f}"
    BYT=$((BYT + LB))
  done
}

section "Skill listing per turn (Claude Code, name + description, estimates)"
scan_dir "${HOME}/.claude/skills"
ab=${BYT} ac=${CNT}
scan_dir "${HOME}/.claude/skills.disabled"
printf '  %-36s %8s  %10s\n' "" "skills" "≈tokens"
tok "${ab}"
printf '  %-36s %8d  %10d\n' "active" "${ac}" "${TOK}"
tok "${BYT}"
printf '  %-36s %8d  %10d\n' "parked (.disabled)" "${CNT}" "${TOK}"
if [[ "${CNT}" == 0 ]]; then
  tok $((ab > apex_listing ? ab - apex_listing : 0))
  printf '  %-36s %8s  %10d\n' "projected saving (active - apex)" "" "${TOK}"
else
  printf '  %-36s %8s  %10d\n' "measured saving (parked)" "" "${TOK}"
fi
exit 0
