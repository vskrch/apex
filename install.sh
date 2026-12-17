#!/usr/bin/env bash
# Install the Apex skill for every agent tool found under $HOME.
# usage: install.sh [--solo | --restore | --uninstall] [--dry-run]
set -euo pipefail

die() { echo "install.sh: $*" >&2; exit 1; }
usage() { echo "usage: install.sh [--solo | --restore | --uninstall] [--dry-run]" >&2; exit 2; }
exists() { [[ -e "${1}" || -L "${1}" ]]; }

src=${BASH_SOURCE[0]}
while [[ -L "${src}" ]]; do
  l=$(readlink "${src}")
  case ${l} in /*) src=${l} ;; *) src=$(dirname "${src}")/${l} ;; esac
done
REPO=$(cd "$(dirname "${src}")" && pwd -P)
SKILL_SRC="${REPO}/skills/apex"

MODE="" DRY=0
for a in "$@"; do
  case ${a} in
    --dry-run) DRY=1 ;;
    --solo | --restore | --uninstall)
      [[ -z "${MODE}" ]] || usage
      MODE=${a#--} ;;
    *) usage ;;
  esac
done
MODE=${MODE:-install}

BACKUP_ROOT="${HOME}/.apex-backup"
BK="${BACKUP_ROOT}/$(date -u +%Y%m%dT%H%M%SZ)-$$" # pid keeps same-second runs apart
SOLO_REC="${BACKUP_ROOT}/solo-settings.json"
SETTINGS="${HOME}/.claude/settings.json"
MARK_B='<!-- apex:begin -->'
MARK_E='<!-- apex:end -->'
BLOCK=""
trap 'if [[ -n "${BLOCK}" ]]; then rm -f "${BLOCK}"; fi' EXIT

# Records are "a|b[|c]", split by rec into R1 R2 R3.
# skills: label|skills-dir (the tool's home is the dir's parent)
SKILLS=(
  "agents|${HOME}/.agents/skills"
  "claude|${HOME}/.claude/skills"
  "codex|${HOME}/.codex/skills"
  "cursor|${HOME}/.cursor/skills"
  "kiro|${HOME}/.kiro/skills"
  "opencode|${HOME}/.config/opencode/skills"
  "antigravity|${HOME}/.gemini/antigravity/skills"
  "antigravity-config|${HOME}/.gemini/config/skills"
  "continue|${HOME}/.continue/skills"
  "cline|${HOME}/.cline/skills"
)
# pointers: host|file|tool-home (hosts/<host>/pointer.md overrides hosts/pointer.md)
POINTERS=(
  "claude|${HOME}/.claude/CLAUDE.md|${HOME}/.claude"
  "codex|${HOME}/.codex/AGENTS.md|${HOME}/.codex"
  "opencode|${HOME}/.config/opencode/AGENTS.md|${HOME}/.config/opencode"
  "gemini|${HOME}/.gemini/GEMINI.md|${HOME}/.gemini"
  "kiro|${HOME}/.kiro/steering/apex.md|${HOME}/.kiro"
  "qwen|${HOME}/.qwen/QWEN.md|${HOME}/.qwen"
  "copilot|${HOME}/.copilot/copilot-instructions.md|${HOME}/.copilot"
  "crush|${HOME}/.config/crush/CRUSH.md|${HOME}/.config/crush"
  "amp|${HOME}/.config/amp/AGENTS.md|${HOME}/.config/amp"
  "zed|${HOME}/.config/zed/AGENTS.md|${HOME}/.config/zed"
  "junie|${HOME}/.junie/AGENTS.md|${HOME}/.junie"
  "goose|${HOME}/.config/goose/.goosehints|${HOME}/.config/goose"
  "devin|${HOME}/.devin/global_rules.md|${HOME}/.devin"
  "kilo|${HOME}/.config/kilo/AGENTS.md|${HOME}/.config/kilo"
  "factory|${HOME}/.factory/AGENTS.md|${HOME}/.factory"
  "augment|${HOME}/.augment/rules/apex.md|${HOME}/.augment"
)
# host_header <host>: sets HDR to the front matter a new pointer file needs to be always-on ("" for most hosts)
HDR=""
host_header() {
  case ${1} in
    kiro) HDR=$'---\ninclusion: always\n---\n\n' ;;
    *) HDR="" ;;
  esac
}
R1="" R2="" R3=""
rec() { IFS='|' read -r R1 R2 R3 <<<"${1}"; }

CHANGED=0 SAME=0 SKIPPED=0
# act <message> <cmd...>: print the action, run it unless --dry-run.
act() {
  local msg=${1}
  shift
  if [[ "${DRY}" == 1 ]]; then printf 'would  %s\n' "${msg}"; else printf 'do     %s\n' "${msg}"; "$@"; fi
  CHANGED=$((CHANGED + 1))
}
ok() { printf 'ok     %s\n' "$*"; SAME=$((SAME + 1)); }
skip() { printf 'skip   %s\n' "$*"; SKIPPED=$((SKIPPED + 1)); }
# blocked <path>: true when the path or a parent below $HOME is a link to nothing (that
# component is left in BAD); writing there would fail.
BAD=""
blocked() {
  local p=${1}
  while [[ "${p}" != "${HOME}" && "${p}" != / && "${p}" != . ]]; do
    if [[ -L "${p}" && ! -e "${p}" ]]; then BAD=${p}; return 0; fi
    p=$(dirname "${p}")
  done
  return 1
}
# dangling <path>: sets GONE=1 and reports a skip when blocked, else GONE=0. Run it before any write there.
GONE=0
dangling() {
  GONE=0
  # shellcheck disable=SC2310 # pure predicate; set -e is not needed inside it
  if blocked "${1}"; then GONE=1; fi
  if [[ "${GONE}" == 0 ]]; then return 0; fi
  if [[ "${BAD}" == "${1}" ]]; then skip "${1}: dangling link"; else skip "${BAD} (dangling link): ${1} left alone"; fi
}

mkdir_mv() { mkdir -p "${2}" && mv "${1}" "${2}/"; } # mv never follows a symlink source
cp_into() { mkdir -p "${2}" && cp -p "${1}" "${2}/"; }
overwrite() { cat "${1}" >"${2}"; } # writes through, keeping perms and symlinks
points_in_repo() { case $(readlink "${1}") in "${REPO}"/*) return 0 ;; *) return 1 ;; esac; }
# Plain rmdir only removes an empty dir; symlinked dirs are the user's, so they are never touched.
# Not previewed by --dry-run: emptiness is only known after the unlinks.
rm_empty_dir() {
  if [[ ! -d "${1}" || -L "${1}" || "${DRY}" == 1 ]]; then return 0; fi
  rmdir "${1}" 2>/dev/null || true
  if [[ ! -d "${1}" ]]; then
    printf 'do     rmdir %s (was empty)\n' "${1}"
    CHANGED=$((CHANGED + 1))
  fi
}

# Portable realpath for a file that may not exist yet (BSD has no realpath -e).
real_path() {
  local p=${1} l d b n=0
  while [[ -L "${p}" && "${n}" -lt 40 ]]; do
    l=$(readlink "${p}")
    case ${l} in /*) p=${l} ;; *) p=$(dirname "${p}")/${l} ;; esac
    n=$((n + 1))
  done
  d=$(dirname "${p}")
  if [[ -d "${d}" ]]; then d=$(cd "${d}" && pwd -P); fi
  b=$(basename "${p}")
  printf '%s/%s\n' "${d}" "${b}"
}
# Two hosts may share one file through a symlink: the first host in list order owns it.
SEEN=$'\n'
seen_before() {
  local r
  # shellcheck disable=SC2311 # helper is a pure printer; a failure shows as bad output, not silence
  r=$(real_path "${1}")
  case ${SEEN} in *$'\n'"${r}"$'\n'*) return 0 ;; *) ;; esac
  SEEN="${SEEN}${r}"$'\n'
  return 1
}

backup() { act "backup ${2} -> ${BK}/${1}/" mkdir_mv "${2}" "${BK}/${1}"; }
backup_file() { act "backup ${2} -> ${BK}/${1}/" cp_into "${2}" "${BK}/${1}"; } # copy, file stays

link() { # label target path
  # shellcheck disable=SC2312 # inner command status is irrelevant to the test
  if [[ -L "${3}" && "$(readlink "${3}")" == "${2}" ]]; then ok "${3}"; return 0; fi
  # shellcheck disable=SC2310 # pure test predicate in a condition
  if exists "${3}"; then backup "${1}" "${3}"; fi
  act "link ${3} -> ${2}" ln -s "${2}" "${3}"
}

# none: no markers; ok: one begin line before one end line; bad: anything else.
marker_state() {
  awk -v b="${MARK_B}" -v e="${MARK_E}" '
    $0==b { nb++; if (!bl) bl=NR }
    $0==e { ne++; if (!el) el=NR }
    END { if (!nb && !ne) print "none"; else if (nb==1 && ne==1 && bl<el) print "ok"; else print "bad" }' "${1}"
}
replace_block() {
  awk -v b="${MARK_B}" -v e="${MARK_E}" -v blk="${BLOCK}" '
    !d && !s && $0==b { while ((getline l < blk) > 0) print l; close(blk); s=1; next }
    s { if ($0==e) { s=0; d=1 }; next }
    { print }' "${1}"
}
strip_block() { # print the file without the block and one adjacent blank line
  awk -v b="${MARK_B}" -v e="${MARK_E}" '
    { a[NR]=$0 }
    END {
      for (i=1; i<=NR; i++) { if (!B && a[i]==b) B=i; if (B && !E && i>B && a[i]==e) E=i }
      s=B; t=E
      if (s>1 && a[s-1]=="") s--; else if (t<NR && a[t+1]=="") t++
      for (i=1; i<=NR; i++) if (i<s || i>t) print a[i]
    }' "${1}"
}
only_scaffold() { # file: true when what is left is empty or exactly the host's header (HDR) minus its trailing blank
  local r
  r=$(cat "${1}"; printf x)
  r=${r%x}
  [[ -z "${r}" || "${r}" == "${HDR%$'\n'}" ]]
}
write_new() { mkdir -p "$(dirname "${1}")" && { printf '%s' "${2}"; cat "${BLOCK}"; } >"${1}"; }
append_block() {
  if [[ -s "${1}" ]]; then
    # shellcheck disable=SC2312 # inner command status is irrelevant to the test
    if [[ -n "$(tail -c1 "${1}")" ]]; then printf '\n' >>"${1}"; fi
    printf '\n' >>"${1}"
  fi
  cat "${BLOCK}" >>"${1}"
}

upsert() { # host file home
  local host=${1} f=${2} hdr='' t st pm="${REPO}/hosts/${1}/pointer.md"
  [[ -d "${3}" ]] || return 0
  dangling "${f}"
  if [[ "${GONE}" == 1 ]]; then return 0; fi
  # shellcheck disable=SC2310 # pure predicate; set -e is not needed inside it
  if seen_before "${f}"; then skip "${f}: same file as an earlier host"; return 0; fi
  if [[ -e "${f}" && ! -f "${f}" ]]; then skip "${f}: not a regular file"; return 0; fi
  [[ -f "${pm}" ]] || pm="${REPO}/hosts/pointer.md"
  if [[ -n "${BLOCK}" ]]; then rm -f "${BLOCK}"; fi
  BLOCK=$(mktemp "${TMPDIR:-/tmp}/apex-block.XXXXXX")
  { echo "${MARK_B}"; awk '{print}' "${pm}"; echo "${MARK_E}"; } >"${BLOCK}"
  host_header "${host}"
  hdr=${HDR}
  if [[ ! -e "${f}" ]]; then
    act "create ${f} (pointer block)" write_new "${f}" "${hdr}"
    return 0
  fi
  # shellcheck disable=SC2311 # helper is a pure printer; a failure shows as bad output, not silence
  st=$(marker_state "${f}")
  case ${st} in
    none)
      backup_file "${host}" "${f}"
      act "append pointer block to ${f}" append_block "${f}" ;;
    ok)
      t=$(mktemp "${TMPDIR:-/tmp}/apex-ptr.XXXXXX")
      replace_block "${f}" >"${t}"
      if cmp -s "${t}" "${f}"; then
        ok "${f}"
      else
        backup_file "${host}" "${f}"
        act "update pointer block in ${f}" overwrite "${t}" "${f}"
      fi
      rm -f "${t}" ;;
    *) skip "${f}: malformed apex markers" ;;
  esac
}

do_install() {
  local s label dir f p agents_ok=0
  [[ -f "${SKILL_SRC}/SKILL.md" ]] || die "missing ${SKILL_SRC}/SKILL.md"
  [[ -f "${REPO}/hosts/pointer.md" ]] || die "missing ${REPO}/hosts/pointer.md"
  for s in "${SKILLS[@]}"; do
    rec "${s}"
    label=${R1} dir=${R2}
    # ~/.agents is the canonical home the pointers name, so it is always created
    if [[ "${label}" != agents && ! -d "$(dirname "${dir}")" ]]; then continue; fi
    dangling "${dir}"
    if [[ "${GONE}" == 1 ]]; then continue; fi
    if [[ ! -d "${dir}" ]]; then act "mkdir ${dir}" mkdir -p "${dir}"; fi
    link "${label}" "${SKILL_SRC}" "${dir}/apex"
    if [[ "${label}" == agents ]]; then agents_ok=1; fi
  done
  GONE=1
  if [[ -d "${HOME}/.claude" ]]; then dangling "${HOME}/.claude/agents"; fi
  if [[ "${GONE}" == 0 ]]; then
    for f in "${REPO}"/hosts/claude/agents/*.md; do
      # shellcheck disable=SC2310 # pure test predicate in a condition
      exists "${f}" || continue
      if [[ ! -d "${HOME}/.claude/agents" ]]; then act "mkdir ${HOME}/.claude/agents" mkdir -p "${HOME}/.claude/agents"; fi
      link claude-agents "${f}" "${HOME}/.claude/agents/$(basename "${f}")"
    done
  fi
  if [[ "${agents_ok}" == 0 ]]; then echo "warn: ~/.agents/skills/apex missing; the pointer's fallback path will not resolve"; fi
  for p in "${POINTERS[@]}"; do
    rec "${p}"
    upsert "${R1}" "${R2}" "${R3}"
  done
}

edit_settings() { # jq args (filter last); validates before replacing
  local t
  t=$(mktemp "${TMPDIR:-/tmp}/apex-set.XXXXXX")
  if jq "$@" "${SETTINGS}" >"${t}" && jq -e . "${t}" >/dev/null; then
    mkdir -p "${BK}/claude" && cp "${SETTINGS}" "${BK}/claude/settings.${MODE}.json" && overwrite "${t}" "${SETTINGS}"
    rm -f "${t}"
  else
    rm -f "${t}"
    die "could not safely edit ${SETTINGS} (left untouched)"
  fi
}
KEYS_FILTER='with_entries(select(.key=="syncClaudeAiSkills" or .key=="syncClaudeAiPlugins"))'
save_rec() { # prior state of the two keys, written once so a second --solo keeps the original
  local t
  t=$(mktemp "${TMPDIR:-/tmp}/apex-rec.XXXXXX")
  if jq "${KEYS_FILTER}" "${SETTINGS}" >"${t}" && jq -e 'type=="object"' "${t}" >/dev/null; then
    mkdir -p "${BACKUP_ROOT}" && mv "${t}" "${SOLO_REC}"
  else
    rm -f "${t}"
    die "could not read sync keys from ${SETTINGS}"
  fi
}
restore_keys() {
  edit_settings --slurpfile rec "${SOLO_REC}" "del(.syncClaudeAiSkills, .syncClaudeAiPlugins) + \$rec[0]"
  rm -f "${SOLO_REC}"
}
write_empty_json() { printf '{}\n' >"${1}"; }

solo_settings() {
  [[ -d "${HOME}/.claude" ]] || return 0
  if [[ ! -f "${SETTINGS}" ]]; then act "create ${SETTINGS}" write_empty_json "${SETTINGS}"; fi
  [[ -f "${SETTINGS}" ]] || return 0 # dry-run: the file is not written
  if [[ ! -f "${SOLO_REC}" ]]; then act "record prior sync keys in ${SOLO_REC}" save_rec; fi
  if jq -e '.syncClaudeAiSkills==false and .syncClaudeAiPlugins==false' "${SETTINGS}" >/dev/null 2>&1; then
    ok "${SETTINGS}"
  else
    act "set sync keys false in ${SETTINGS}" edit_settings '.syncClaudeAiSkills=false | .syncClaudeAiPlugins=false'
  fi
}

do_solo() {
  local s dir dis e n
  for s in "${SKILLS[@]}"; do
    rec "${s}"
    dir=${R2} dis="${R2}.disabled"
    [[ -d "${dir}" ]] || continue
    dangling "${dis}"
    if [[ "${GONE}" == 1 ]]; then continue; fi
    for e in "${dir}"/*; do
      # shellcheck disable=SC2310 # pure test predicate in a condition
      exists "${e}" || continue
      n=${e##*/}
      case ${n} in apex | synced) continue ;; *) ;; esac
      # shellcheck disable=SC2310 # pure test predicate in a condition
      if exists "${dis}/${n}"; then skip "${e} (already in ${dis}, left in place)"; continue; fi
      act "park ${e} -> ${dis}/" mkdir_mv "${e}" "${dis}"
    done
  done
  # no usable ~/.claude: settings are absent, quietly, as for install and uninstall
  if [[ -d "${HOME}/.claude" ]]; then dangling "${SETTINGS}"; else GONE=0; fi
  if [[ "${GONE}" == 1 ]]; then echo "note   sync keys left unchanged"; else solo_settings; fi
}

rmdir_quiet() { rmdir "${1}" 2>/dev/null || echo "keep   ${1} (not empty)"; }
restore_settings() {
  [[ -d "${HOME}/.claude" ]] || return 0 # settings absent, quietly, as for install and uninstall
  dangling "${SETTINGS}"
  if [[ "${GONE}" == 1 ]]; then
    echo "note   sync keys left unchanged"
  elif [[ ! -f "${SOLO_REC}" ]]; then
    echo "note   no solo record (${SOLO_REC}): sync keys left untouched"
  elif [[ ! -f "${SETTINGS}" ]] || ! jq -e 'type=="object"' "${SOLO_REC}" >/dev/null 2>&1; then
    skip "${SETTINGS} missing or ${SOLO_REC} unreadable: sync keys left untouched"
  else
    act "restore prior sync keys in ${SETTINGS}" restore_keys
  fi
}
do_restore() {
  local s dir dis e n left
  for s in "${SKILLS[@]}"; do
    rec "${s}"
    dir=${R2} dis="${R2}.disabled"
    [[ -d "${dis}" ]] || continue
    dangling "${dir}"
    if [[ "${GONE}" == 1 ]]; then continue; fi
    if [[ ! -d "${dir}" ]]; then act "mkdir ${dir}" mkdir -p "${dir}"; fi
    left=0
    for e in "${dis}"/*; do
      # shellcheck disable=SC2310 # pure test predicate in a condition
      exists "${e}" || continue
      n=${e##*/}
      # shellcheck disable=SC2310 # pure test predicate in a condition
      if exists "${dir}/${n}"; then skip "${e} (collides with ${dir}/${n})"; left=1; continue; fi
      act "restore ${e} -> ${dir}/" mv "${e}" "${dir}/"
    done
    if [[ "${left}" == 0 ]]; then act "remove ${dis}" rmdir_quiet "${dis}"; fi
  done
  restore_settings
}

unpoint() { # host file home: remove the block, and the file when only Apex scaffolding was in it
  local t st scaffold=0
  [[ -d "${3}" ]] || return 0
  dangling "${2}"
  if [[ "${GONE}" == 1 ]]; then return 0; fi
  [[ -f "${2}" ]] || return 0
  # shellcheck disable=SC2311 # helper is a pure printer; a failure shows as bad output, not silence
  st=$(marker_state "${2}")
  case ${st} in
    none) return 0 ;;
    ok) ;;
    *) skip "${2}: malformed apex markers"; return 0 ;;
  esac
  # shellcheck disable=SC2310 # pure predicate; set -e is not needed inside it
  if seen_before "${2}"; then skip "${2}: same file as an earlier host"; return 0; fi
  host_header "${1}"
  t=$(mktemp "${TMPDIR:-/tmp}/apex-ptr.XXXXXX")
  strip_block "${2}" >"${t}"
  backup_file "${1}" "${2}"
  # a symlinked pointer file is the user's link: write through it, never delete it
  # shellcheck disable=SC2310 # pure predicate; set -e is not needed inside it
  if [[ ! -L "${2}" ]] && only_scaffold "${t}"; then scaffold=1; fi
  if [[ "${scaffold}" == 1 ]]; then
    act "remove ${2} (only apex content was left)" rm -f "${2}"
  else
    act "remove pointer block from ${2}" overwrite "${t}" "${2}"
  fi
  rm -f "${t}"
}

do_uninstall() {
  local s dir l p parked=0
  for s in "${SKILLS[@]}"; do
    rec "${s}"
    dir=${R2}
    if [[ "${R1}" != agents && ! -d "$(dirname "${dir}")" ]]; then continue; fi
    dangling "${dir}"
    if [[ "${GONE}" == 1 ]]; then continue; fi
    # shellcheck disable=SC2310 # pure test predicate in a condition
    if [[ -L "${dir}/apex" ]] && points_in_repo "${dir}/apex"; then act "unlink ${dir}/apex" rm "${dir}/apex"; fi
  done
  GONE=1
  if [[ -d "${HOME}/.claude" ]]; then dangling "${HOME}/.claude/agents"; fi
  if [[ "${GONE}" == 0 ]]; then
    for l in "${HOME}"/.claude/agents/*; do
      # shellcheck disable=SC2310 # pure test predicate in a condition
      if [[ -L "${l}" ]] && points_in_repo "${l}"; then act "unlink ${l}" rm "${l}"; fi
    done
  fi
  for p in "${POINTERS[@]}"; do
    rec "${p}"
    unpoint "${R1}" "${R2}" "${R3}"
  done
  for s in "${SKILLS[@]}"; do
    rec "${s}"
    rm_empty_dir "${R2}"
    if [[ -d "${R2}.disabled" ]]; then parked=1; fi
  done
  rm_empty_dir "${HOME}/.agents"
  if [[ "${parked}" == 1 ]]; then echo "parked skills remain: run --restore"; fi
  echo "backups (not restored automatically): ${BACKUP_ROOT}"
}

# shellcheck disable=SC2310 # pure predicate; set -e is not needed inside it
if blocked "${BACKUP_ROOT}"; then die "backup root is a dangling link (${BAD}); nothing was changed"; fi
case ${MODE} in
  install) do_install ;;
  solo) do_install; do_solo ;;
  restore) do_restore ;;
  uninstall) do_uninstall ;;
  *) usage ;;
esac
note=""
if [[ "${DRY}" == 1 ]]; then note=" (dry-run, nothing written)"; fi
printf 'summary: %s, %d changed, %d unchanged, %d skipped%s\n' "${MODE}" "${CHANGED}" "${SAME}" "${SKIPPED}" "${note}"
