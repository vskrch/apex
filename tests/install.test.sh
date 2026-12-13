#!/usr/bin/env bash
# Self-contained test of install.sh against a throwaway HOME and a fake repo.
# Both paths contain a space on purpose.
set -euo pipefail

SRC=$(cd "$(dirname "${0}")/.." && pwd -P)
T=$(mktemp -d)
trap 'rm -rf "${T}"' EXIT
export HOME="${T}/ho me"
R="${T}/re po"

mkdir -p "${R}/skills/apex" "${R}/hosts/claude/agents"
cp "${SRC}/install.sh" "${R}/install.sh"
R=$(cd "${R}" && pwd -P)
echo "# apex" >"${R}/skills/apex/SKILL.md"
printf '# Apex\n\nUse the apex skill.\n' >"${R}/hosts/pointer.md"
printf '# Apex\n\nCLAUDE-SPECIFIC line.\n' >"${R}/hosts/claude/pointer.md"
echo "new builder" >"${R}/hosts/claude/agents/builder.md"

seed() { # fresh HOME with a few pre-existing tools
  if [[ "${HOME}" != "${T}/"* ]]; then echo "refusing to touch ${HOME}"; exit 1; fi
  rm -rf "${HOME}"
  mkdir -p "${HOME}/.agents/skills/apex" "${HOME}/.agents/skills/foo" "${HOME}/.claude/skills" \
    "${HOME}/.claude/agents" "${HOME}/.codex/skills/bar" "${HOME}/.kiro"
  echo old >"${HOME}/.agents/skills/apex/old.txt"
  ln -s ../../.agents/skills/foo "${HOME}/.claude/skills/foo"
  echo "old builder" >"${HOME}/.claude/agents/builder.md"
  echo "my notes" >"${HOME}/.claude/CLAUDE.md"
  cp "${HOME}/.claude/CLAUDE.md" "${T}/CLAUDE.orig"
  echo '{"model":"opus"}' >"${HOME}/.claude/settings.json"
}

FAILS=0
check() { # description cmd...
  local d=${1}
  shift
  if "$@"; then echo "PASS  ${d}"; else echo "FAIL  ${d}"; FAILS=$((FAILS + 1)); fi
}
run() {
  if ! bash "${R}/install.sh" "$@" >"${T}/out" 2>&1; then
    cat "${T}/out"
    echo "FAIL  install.sh $* exited non-zero"
    FAILS=$((FAILS + 1))
  fi
}
# shellcheck disable=SC2312 # readlink status is irrelevant to the comparison
link_to() { [[ -L "${1}" && "$(readlink "${1}")" == "${2}" ]]; }
# shellcheck disable=SC2312 # grep -c exits 1 on a zero count, which the comparison handles
one_block() { [[ "$(grep -c '^<!-- apex:begin -->$' "${1}")" == 1 && "$(grep -c '^<!-- apex:end -->$' "${1}")" == 1 ]]; }
any() { compgen -G "${1}" >/dev/null; }
# shellcheck disable=SC2312 # a snapshot line is just text; failures show up as a diff
snap() {
  (
    cd "${HOME}"
    find . | sort
    find . -type l | sort | while IFS= read -r l; do echo "${l} -> $(readlink "${l}")"; done
    find . -type f -exec cksum {} + | sort
  )
}
# shellcheck disable=SC2312 # sed status is irrelevant to the comparison
kiro_ok() { [[ "$(sed -n 1p "${1}")" == '---' && "$(sed -n 2p "${1}")" == 'inclusion: always' ]] && one_block "${1}"; }
settings() { jq -e "${1}" "${HOME}/.claude/settings.json" >/dev/null; }
absent() {
  local p
  for p in "$@"; do
    if [[ -e "${p}" || -L "${p}" ]]; then return 1; fi
  done
  return 0
}
same() { cmp -s "${1}" "${2}"; } # byte-exact, so trailing newlines count
out_has() { grep -q -- "${1}" "${T}/out"; }
# shellcheck disable=SC2310 # pure test predicate negated on purpose
out_lacks() { ! out_has "${1}"; }
lacks() { ! grep -q -- "${1}" "${2}"; }
# shellcheck disable=SC2312 # compgen exits 1 on no match, which means not found
backup_equals() { # glob of backups must contain a file byte-equal to $2
  local f
  while IFS= read -r f; do
    if cmp -s "${f}" "${2}"; then return 0; fi
  done < <(compgen -G "${1}")
  return 1
}

echo "== 1. install"
seed
run
check "agents link" link_to "${HOME}/.agents/skills/apex" "${R}/skills/apex"
check "claude link" link_to "${HOME}/.claude/skills/apex" "${R}/skills/apex"
check "codex link" link_to "${HOME}/.codex/skills/apex" "${R}/skills/apex"
check "kiro link" link_to "${HOME}/.kiro/skills/apex" "${R}/skills/apex"
check "old apex dir backed up" any "${HOME}/.apex-backup/*/agents/apex/old.txt"
check "old builder.md backed up" any "${HOME}/.apex-backup/*/claude-agents/builder.md"
check "builder.md linked" link_to "${HOME}/.claude/agents/builder.md" "${R}/hosts/claude/agents/builder.md"
check "CLAUDE.md has one block" one_block "${HOME}/.claude/CLAUDE.md"
check "CLAUDE.md keeps original text" grep -q '^my notes$' "${HOME}/.claude/CLAUDE.md"
check "CLAUDE.md original backed up" backup_equals "${HOME}/.apex-backup/*/claude/CLAUDE.md" "${T}/CLAUDE.orig"
check "CLAUDE.md uses the claude override" grep -q 'CLAUDE-SPECIFIC' "${HOME}/.claude/CLAUDE.md"
check "codex uses the generic pointer" grep -q 'Use the apex skill' "${HOME}/.codex/AGENTS.md"
check "codex does not get the claude override" lacks CLAUDE-SPECIFIC "${HOME}/.codex/AGENTS.md"
check "codex AGENTS.md has one block" one_block "${HOME}/.codex/AGENTS.md"
check "kiro steering has front matter and one block" kiro_ok "${HOME}/.kiro/steering/apex.md"
check "no opencode/cursor/antigravity entries" absent "${HOME}/.config" "${HOME}/.cursor" "${HOME}/.gemini"

echo "== 2. install is idempotent"
snap >"${T}/s1"
run
snap >"${T}/s2"
check "second install changes nothing" same "${T}/s1" "${T}/s2"
check "still one block" one_block "${HOME}/.claude/CLAUDE.md"

echo "== 3. --solo"
run --solo
check "foo parked (agents)" test -d "${HOME}/.agents/skills.disabled/foo"
check "foo parked as symlink (claude)" test -L "${HOME}/.claude/skills.disabled/foo"
check "bar parked (codex)" test -d "${HOME}/.codex/skills.disabled/bar"
check "foo gone from claude skills" absent "${HOME}/.claude/skills/foo"
check "apex kept" link_to "${HOME}/.claude/skills/apex" "${R}/skills/apex"
check "settings has both keys false, keeps model" settings '.model=="opus" and .syncClaudeAiSkills==false and .syncClaudeAiPlugins==false'
check "settings backed up" any "${HOME}/.apex-backup/*/claude/settings.solo.json"
check "prior key state recorded" test -f "${HOME}/.apex-backup/solo-settings.json"

echo "== 4. --restore"
run --restore
check "foo restored (agents)" test -d "${HOME}/.agents/skills/foo"
check "foo restored as symlink (claude)" test -L "${HOME}/.claude/skills/foo"
check "bar restored" test -d "${HOME}/.codex/skills/bar"
check ".disabled dirs removed" absent "${HOME}/.agents/skills.disabled" "${HOME}/.claude/skills.disabled" "${HOME}/.codex/skills.disabled"
check "settings keys removed, model kept" settings '.model=="opus" and (has("syncClaudeAiSkills")|not) and (has("syncClaudeAiPlugins")|not)'
check "solo record removed" absent "${HOME}/.apex-backup/solo-settings.json"

echo "== 5. --uninstall (and cleanup of apex-created files and dirs)"
run --uninstall
check "apex links removed" absent "${HOME}/.agents/skills/apex" "${HOME}/.claude/skills/apex" "${HOME}/.codex/skills/apex" "${HOME}/.kiro/skills/apex"
check "agent link removed" absent "${HOME}/.claude/agents/builder.md"
check "CLAUDE.md back to original" same "${HOME}/.claude/CLAUDE.md" "${T}/CLAUDE.orig"
check "apex-created pointer files removed" absent "${HOME}/.codex/AGENTS.md" "${HOME}/.kiro/steering/apex.md"
check "apex-created empty skills dir removed" absent "${HOME}/.kiro/skills"
check "non-empty skills dirs kept" test -d "${HOME}/.codex/skills/bar" -a -d "${HOME}/.agents/skills/foo"
check "prints backup root" out_has "${HOME}/.apex-backup"
check "no restore hint when nothing parked" out_lacks 'parked skills remain'

echo "== 6. --dry-run"
snap >"${T}/s1"
run --dry-run
check "dry-run reports actions" out_has '^would'
run --solo --dry-run
snap >"${T}/s2"
check "dry-run changes nothing on disk" same "${T}/s1" "${T}/s2"

echo "== 7. malformed markers lose no user text"
seed
printf 'keep me\n<!-- apex:begin -->\nuser text after stray begin\n' >"${HOME}/.codex/AGENTS.md"
cp "${HOME}/.codex/AGENTS.md" "${T}/AGENTS.orig"
run
check "install reports malformed markers" out_has 'malformed apex markers'
check "other hosts still get their block" one_block "${HOME}/.claude/CLAUDE.md"
run
run --uninstall
check "user text survives install x2 + uninstall, byte for byte" same "${HOME}/.codex/AGENTS.md" "${T}/AGENTS.orig"

echo "== 8. sync keys preset to false survive --solo then --restore"
seed
echo '{"model":"opus","syncClaudeAiSkills":false,"syncClaudeAiPlugins":false}' >"${HOME}/.claude/settings.json"
run --solo
run --restore
check "keys still false, model kept" settings '.model=="opus" and .syncClaudeAiSkills==false and .syncClaudeAiPlugins==false'

echo "== 9. a second --solo keeps the original record"
seed
echo '{"syncClaudeAiSkills":true}' >"${HOME}/.claude/settings.json"
run --solo
run --solo
run --restore
check "original state back (skills true, plugins absent)" settings '.syncClaudeAiSkills==true and (has("syncClaudeAiPlugins")|not)'

echo "== 10. --restore without a prior --solo leaves keys alone"
seed
echo '{"model":"opus","syncClaudeAiSkills":true}' >"${HOME}/.claude/settings.json"
cp "${HOME}/.claude/settings.json" "${T}/settings.orig"
run --restore
check "settings.json untouched" same "${HOME}/.claude/settings.json" "${T}/settings.orig"
check "says there is no solo record" out_has 'no solo record'

echo "== 11. --restore refuses to clobber an entry of the same name"
seed
run --solo
mkdir "${HOME}/.agents/skills/foo"
echo mine >"${HOME}/.agents/skills/foo/new.txt"
run --restore
check "existing entry kept" test -f "${HOME}/.agents/skills/foo/new.txt"
check "parked entry left in place" test -d "${HOME}/.agents/skills.disabled/foo"
check "collision reported" out_has 'collides'

echo "== 12. foreign link in ~/.claude/agents survives --uninstall"
seed
ln -s /etc/hosts "${HOME}/.claude/agents/foreign.md"
run
run --uninstall
check "foreign link kept" link_to "${HOME}/.claude/agents/foreign.md" /etc/hosts
check "apex agent link removed" absent "${HOME}/.claude/agents/builder.md"

echo "== 13. --solo then --uninstall prints the restore hint"
seed
run --solo
run --uninstall
check "restore hint printed" out_has 'parked skills remain: run --restore'

echo "== 14. symlinked pointer file keeps its link"
seed
mkdir "${HOME}/dotfiles"
: >"${HOME}/dotfiles/CLAUDE.md"
rm "${HOME}/.claude/CLAUDE.md"
ln -s "${HOME}/dotfiles/CLAUDE.md" "${HOME}/.claude/CLAUDE.md"
run
check "block written through the link" one_block "${HOME}/dotfiles/CLAUDE.md"
run --uninstall
check "link still exists" test -L "${HOME}/.claude/CLAUDE.md"
check "target has no apex markers" lacks 'apex:' "${HOME}/dotfiles/CLAUDE.md"

echo "== 15. symlinked and odd skills dirs do not break --uninstall"
seed
rm -rf "${HOME}/.agents/skills"
mkdir -p "${HOME}/dotfiles/skills" "${HOME}/.cursor/skills/..cache"
ln -s "${HOME}/dotfiles/skills" "${HOME}/.agents/skills"
run
run --uninstall
check "symlinked ~/.agents/skills kept" test -L "${HOME}/.agents/skills"
check "its target has no apex link" absent "${HOME}/dotfiles/skills/apex"
check "..cache kept in cursor skills" test -d "${HOME}/.cursor/skills/..cache"

echo "== 16. two hosts sharing one pointer file"
seed
ln -s ../.claude/CLAUDE.md "${HOME}/.codex/AGENTS.md"
run
check "claude block written once, claude-specific" one_block "${HOME}/.claude/CLAUDE.md"
check "claude-specific line present" grep -q CLAUDE-SPECIFIC "${HOME}/.claude/CLAUDE.md"
snap >"${T}/s1"
run
snap >"${T}/s2"
check "second install changes nothing, no new backup dir" same "${T}/s1" "${T}/s2"
run --uninstall
check "CLAUDE.md back to original" same "${HOME}/.claude/CLAUDE.md" "${T}/CLAUDE.orig"
check "codex link kept" test -L "${HOME}/.codex/AGENTS.md"

if [[ "${FAILS}" == 0 ]]; then echo "ALL PASS"; else echo "${FAILS} FAILED"; exit 1; fi
