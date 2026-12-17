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
run_rc() { # like run, but the exit status is the point: left in RC
  if bash "${R}/install.sh" "$@" >"${T}/out" 2>&1; then RC=0; else RC=$?; fi
}
# shellcheck disable=SC2312 # readlink status is irrelevant to the comparison
link_to() { [[ -L "${1}" && "$(readlink "${1}")" == "${2}" ]]; }
# shellcheck disable=SC2312 # grep -c exits 1 on a zero count, which the comparison handles
one_block() { [[ "$(grep -c '^<!-- apex:begin -->$' "${1}")" == 1 && "$(grep -c '^<!-- apex:end -->$' "${1}")" == 1 ]]; }
any() { compgen -G "${1}" >/dev/null; }
snap() {
  (
    cd "${HOME}"
    find . -ls | sort
    # shellcheck disable=SC2312 # a snapshot line is just text; failures show up as a diff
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
backed_up_link() { # backup-root target: a backed-up apex symlink to target exists
  local l found
  found=$(find "${1}" -type l -name apex)
  while IFS= read -r l; do
    # shellcheck disable=SC2312 # readlink status is irrelevant to the comparison
    if [[ "$(readlink "${l}")" == "${2}" ]]; then return 0; fi
  done <<<"${found}"
  return 1
}
out_has() { grep -q -- "${1}" "${T}/out"; }
# shellcheck disable=SC2310 # pure test predicate negated on purpose
out_lacks() { ! out_has "${1}"; }
lacks() { ! grep -q -- "${1}" "${2}"; }
backup_equals() { # glob of backups must contain a file byte-equal to $2
  local f found
  found=$(compgen -G "${1}" || true)
  while IFS= read -r f; do
    if cmp -s "${f}" "${2}"; then return 0; fi
  done <<<"${found}"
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

echo "== 17. dangling pointer link is skipped, other hosts still done"
seed
mkdir "${HOME}/.gemini"
ln -s "${HOME}/gone/AGENTS.md" "${HOME}/.codex/AGENTS.md"
run --solo
check "dangling link reported" out_has 'AGENTS.md: dangling link'
check "counted as skipped" out_has ', 1 skipped'
check "dangling link unchanged" link_to "${HOME}/.codex/AGENTS.md" "${HOME}/gone/AGENTS.md"
check "nothing created behind it after --solo" absent "${HOME}/gone"
check "gemini still gets its block" one_block "${HOME}/.gemini/GEMINI.md"
check "kiro still gets its block" one_block "${HOME}/.kiro/steering/apex.md"
run --restore
run --uninstall
check "dangling link still unchanged after restore and uninstall" link_to "${HOME}/.codex/AGENTS.md" "${HOME}/gone/AGENTS.md"
check "nothing created behind it" absent "${HOME}/gone"
check "uninstall also reports it" out_has 'AGENTS.md: dangling link'

echo "== 18. dangling skills dirs are skipped"
seed
mkdir "${HOME}/.cursor"
ln -s "${HOME}/gone-skills" "${HOME}/.cursor/skills"
rm -rf "${HOME}/.claude/agents"
ln -s "${HOME}/gone-agents" "${HOME}/.claude/agents"
run
check "install reports the dangling dir" out_has 'cursor/skills: dangling link'
check "install reports the dangling agents dir" out_has '.claude/agents: dangling link'
check "cursor skills link untouched" link_to "${HOME}/.cursor/skills" "${HOME}/gone-skills"
check "claude agents link untouched" link_to "${HOME}/.claude/agents" "${HOME}/gone-agents"
check "nothing created behind the links" absent "${HOME}/gone-skills" "${HOME}/gone-agents"
check "other tools still installed" link_to "${HOME}/.codex/skills/apex" "${R}/skills/apex"
mkdir "${HOME}/.cursor/skills.disabled"
run --solo
run --restore
check "nothing created behind any dangling link after restore" absent "${HOME}/gone-skills" "${HOME}/gone-agents"
run --uninstall
check "still untouched after solo, restore, uninstall" link_to "${HOME}/.cursor/skills" "${HOME}/gone-skills"

echo "== 19. a dangling apex link is backed up and replaced"
seed
rm -rf "${HOME}/.claude/skills/apex"
ln -s "${HOME}/old-checkout/skills/apex" "${HOME}/.claude/skills/apex"
run
check "apex link replaced" link_to "${HOME}/.claude/skills/apex" "${R}/skills/apex"
check "old dangling link backed up" backed_up_link "${HOME}/.apex-backup" "${HOME}/old-checkout/skills/apex"

echo "== 20. dangling ~/.agents"
seed
rm -rf "${HOME}/.agents"
ln -s "${HOME}/gone-agents-home" "${HOME}/.agents"
run --solo
check "reports the dangling component" out_has '.agents (dangling link): .*/.agents/skills left alone'
check "warns that the pointer fallback will not resolve" out_has "warn: ~/.agents/skills/apex missing; the pointer's fallback path will not resolve"
check "link untouched, nothing created behind it" link_to "${HOME}/.agents" "${HOME}/gone-agents-home"
check "other hosts still installed" link_to "${HOME}/.codex/skills/apex" "${R}/skills/apex"
check "other hosts still parked" test -d "${HOME}/.codex/skills.disabled/bar"
run --restore
run --uninstall
check "nothing created behind it after restore and uninstall" absent "${HOME}/gone-agents-home"

echo "== 21. dangling ~/.kiro/steering does not stop --solo"
seed
ln -s "${HOME}/gone-steering" "${HOME}/.kiro/steering"
run --solo
check "reports the dangling component" out_has 'steering (dangling link): .*steering/apex.md left alone'
check "link untouched" link_to "${HOME}/.kiro/steering" "${HOME}/gone-steering"
check "nothing created behind it" absent "${HOME}/gone-steering"
check "parking still happened" test -d "${HOME}/.agents/skills.disabled/foo"
check "sync keys still set" settings '.syncClaudeAiSkills==false and .syncClaudeAiPlugins==false'
run --restore
check "nothing created behind it after restore" absent "${HOME}/gone-steering"

echo "== 22. dangling skills.disabled link"
seed
ln -s "${HOME}/gone-disabled" "${HOME}/.codex/skills.disabled"
run --solo
check "reports it" out_has 'codex/skills.disabled: dangling link'
check "that dir is not parked" test -d "${HOME}/.codex/skills/bar"
check "link untouched" link_to "${HOME}/.codex/skills.disabled" "${HOME}/gone-disabled"
check "nothing created behind it" absent "${HOME}/gone-disabled"
check "other dirs still parked" test -d "${HOME}/.agents/skills.disabled/foo"
run --restore
check "link untouched after restore" link_to "${HOME}/.codex/skills.disabled" "${HOME}/gone-disabled"
check "nothing created behind it after restore" absent "${HOME}/gone-disabled"
check "other dirs restored" test -d "${HOME}/.agents/skills/foo"

echo "== 23. dangling settings.json"
seed
rm "${HOME}/.claude/settings.json"
ln -s "${HOME}/gone-dir/settings.json" "${HOME}/.claude/settings.json"
run --solo
check "reports it" out_has 'settings.json: dangling link'
check "says sync was left unchanged" out_has 'sync keys left unchanged'
check "parking still happened" test -d "${HOME}/.agents/skills.disabled/foo"
check "link untouched" link_to "${HOME}/.claude/settings.json" "${HOME}/gone-dir/settings.json"
run --restore
check "restore says sync keys were left unchanged" out_has 'sync keys left unchanged'
check "restore still restores skills" test -d "${HOME}/.agents/skills/foo"
check "nothing created behind the link" absent "${HOME}/gone-dir"

echo "== 24. dangling ~/.apex-backup stops the run before any change"
seed
rm -rf "${HOME}/.agents/skills/apex"
ln -s "${HOME}/gone-backups" "${HOME}/.apex-backup"
snap >"${T}/s1"
run_rc
check "install exits non-zero" test "${RC}" != 0
check "install explains why" out_has 'backup root is a dangling link'
run_rc --solo
check "--solo exits non-zero" test "${RC}" != 0
check "--solo explains why" out_has 'backup root is a dangling link'
snap >"${T}/s2"
check "HOME is byte-for-byte identical" same "${T}/s1" "${T}/s2"
check "nothing created behind the link" absent "${HOME}/gone-backups"

echo "== 25. a dangling tool home is treated as absent, quietly"
seed
rm -rf "${HOME}/.claude"
ln -s "${HOME}/gone-claude" "${HOME}/.claude"
run
check "install prints no skip for it" out_lacks 'dangling link'
run --uninstall
check "uninstall prints no skip for it" out_lacks 'dangling link'
check "link untouched, nothing created behind it" absent "${HOME}/gone-claude"
run --solo
check "--solo prints no skip for it" out_lacks 'dangling link'
check "--solo creates nothing behind it" absent "${HOME}/gone-claude"
run --restore
check "--restore prints no skip for it" out_lacks 'dangling link'
check "--restore creates nothing behind it" absent "${HOME}/gone-claude"
echo "-- and ~/.claude is a plain file"
rm -f "${HOME}/.claude"
echo notadir >"${HOME}/.claude"
run --solo
check "--solo ignores a non-directory ~/.claude" out_lacks 'dangling link'
run --restore
check "--restore ignores a non-directory ~/.claude" out_lacks 'dangling link'
check "the file is untouched" grep -qx notadir "${HOME}/.claude"

echo "== 26. more hosts: pointers and skills links only where the tool home exists"
NEW_PTRS=(
  "${HOME}/.qwen/QWEN.md" "${HOME}/.copilot/copilot-instructions.md" "${HOME}/.config/crush/CRUSH.md"
  "${HOME}/.config/amp/AGENTS.md" "${HOME}/.config/zed/AGENTS.md" "${HOME}/.junie/AGENTS.md"
  "${HOME}/.config/goose/.goosehints" "${HOME}/.devin/global_rules.md" "${HOME}/.config/kilo/AGENTS.md"
  "${HOME}/.factory/AGENTS.md" "${HOME}/.augment/rules/apex.md"
)
NEW_LINKS=("${HOME}/.continue/skills/apex" "${HOME}/.gemini/config/skills/apex" "${HOME}/.cline/skills/apex")
all_blocks() { # every file named has exactly one apex block
  local f
  for f in "$@"; do
    # shellcheck disable=SC2310 # pure test predicate in a condition
    one_block "${f}" || return 1
  done
}
first_lines_are_marker() { # line 1 of every file is the begin marker
  local f l
  for f in "$@"; do
    IFS= read -r l <"${f}"
    [[ "${l}" == '<!-- apex:begin -->' ]] || return 1
  done
}
kiro_header_exact() { # lines 1-5: Kiro's header, a blank line, then the begin marker
  awk 'NR==1 && $0!="---" { e=1 } NR==2 && $0!="inclusion: always" { e=1 } NR==3 && $0!="---" { e=1 }
       NR==4 && $0!="" { e=1 } NR==5 && $0!="<!-- apex:begin -->" { e=1 } END { exit (e || NR<5) }' "${1}"
}
all_links() {
  local f
  for f in "$@"; do
    # shellcheck disable=SC2310 # pure test predicate in a condition
    link_to "${f}" "${R}/skills/apex" || return 1
  done
}
seed
for x in .qwen .copilot .config/crush .config/amp .config/zed .junie .config/goose .devin .config/kilo .factory .augment .continue .cline .gemini/config; do
  mkdir -p "${HOME}/${x}"
done
printf 'qwen notes\nsecond line\n' >"${HOME}/.qwen/QWEN.md"
cp "${HOME}/.qwen/QWEN.md" "${T}/QWEN.orig"
printf 'devin rules\n' >"${HOME}/.devin/global_rules.md"
cp "${HOME}/.devin/global_rules.md" "${T}/devin.orig"
run
check "every new pointer has exactly one block" all_blocks "${NEW_PTRS[@]}"
check "continue, antigravity-config and cline skills links" all_links "${NEW_LINKS[@]}"
check "pointer files created new start with the marker (no front matter)" first_lines_are_marker \
  "${HOME}/.copilot/copilot-instructions.md" "${HOME}/.config/crush/CRUSH.md" "${HOME}/.config/amp/AGENTS.md" \
  "${HOME}/.config/zed/AGENTS.md" "${HOME}/.junie/AGENTS.md" "${HOME}/.config/goose/.goosehints" \
  "${HOME}/.config/kilo/AGENTS.md" "${HOME}/.factory/AGENTS.md" "${HOME}/.augment/rules/apex.md"
check "only kiro gets the kiro header" lacks 'inclusion: always' "${HOME}/.junie/AGENTS.md"
check "existing qwen text kept" grep -q '^qwen notes$' "${HOME}/.qwen/QWEN.md"
check "no pointer for hosts whose home is absent" absent "${HOME}/.cursor" "${HOME}/.config/opencode" "${HOME}/.roo"
snap >"${T}/s1"
run
snap >"${T}/s2"
check "reinstall changes nothing" same "${T}/s1" "${T}/s2"
check "reinstall reports no changes" out_has ', 0 changed'
run --uninstall
check "new blocks removed, apex-only files deleted" absent "${HOME}/.augment/rules/apex.md" "${HOME}/.junie/AGENTS.md" "${HOME}/.config/crush/CRUSH.md" "${HOME}/.copilot/copilot-instructions.md"
check "new links removed" absent "${NEW_LINKS[@]}"
check "empty skills dirs apex made are removed" absent "${HOME}/.continue/skills" "${HOME}/.gemini/config/skills" "${HOME}/.cline/skills"
check "qwen file byte-identical after install x2 + uninstall" same "${HOME}/.qwen/QWEN.md" "${T}/QWEN.orig"
check "devin file byte-identical after install x2 + uninstall" same "${HOME}/.devin/global_rules.md" "${T}/devin.orig"
echo "-- homes absent: none of the new files appear"
seed
run
check "no new pointers" absent "${NEW_PTRS[@]}"
check "no new links" absent "${NEW_LINKS[@]}"
echo "-- two new hosts sharing one file through a symlink"
seed
mkdir -p "${HOME}/.junie" "${HOME}/.factory"
ln -s ../.junie/AGENTS.md "${HOME}/.factory/AGENTS.md"
run
check "shared file has one block" one_block "${HOME}/.junie/AGENTS.md"
check "second host reports same file" out_has 'same file as an earlier host'
run --uninstall
check "shared file removed with its link kept" test -L "${HOME}/.factory/AGENTS.md"
check "nothing left behind the link" absent "${HOME}/.junie/AGENTS.md"

echo "-- whitespace-only and empty pointer files, installer-created files, Kiro, non-regular files"
seed
mkdir -p "${HOME}/.junie" "${HOME}/.qwen" "${HOME}/.copilot" "${HOME}/.config/goose" "${HOME}/.config/crush"
printf '  \n\n' >"${HOME}/.junie/AGENTS.md"
printf '\n' >"${HOME}/.qwen/QWEN.md"
printf ' \t \n' >"${HOME}/.copilot/copilot-instructions.md"
: >"${HOME}/.config/crush/CRUSH.md"
cp "${HOME}/.junie/AGENTS.md" "${T}/junie.orig"
cp "${HOME}/.qwen/QWEN.md" "${T}/qwen.orig"
cp "${HOME}/.copilot/copilot-instructions.md" "${T}/copilot.orig"
mkdir "${HOME}/.config/goose/.goosehints"
run
check "block added to a whitespace-only file" one_block "${HOME}/.junie/AGENTS.md"
check "a directory where the pointer file belongs is skipped with a message" out_has '.goosehints: not a regular file'
check "install still finished the other hosts" one_block "${HOME}/.kiro/steering/apex.md"
check "the directory is untouched" absent "${HOME}/.config/goose/.goosehints/"*
check "kiro file has its exact header" kiro_header_exact "${HOME}/.kiro/steering/apex.md"
run --uninstall
check "whitespace-only file survives byte-identical" same "${HOME}/.junie/AGENTS.md" "${T}/junie.orig"
check "newline-only file survives byte-identical" same "${HOME}/.qwen/QWEN.md" "${T}/qwen.orig"
check "space-and-tab file survives byte-identical" same "${HOME}/.copilot/copilot-instructions.md" "${T}/copilot.orig"
check "an empty file may be removed (block was all that remained)" absent "${HOME}/.config/crush/CRUSH.md"
check "installer-created kiro file removed" absent "${HOME}/.kiro/steering/apex.md"
check "installer-created codex file removed" absent "${HOME}/.codex/AGENTS.md"
check "directory still there after uninstall" test -d "${HOME}/.config/goose/.goosehints"

if [[ "${FAILS}" == 0 ]]; then echo "ALL PASS"; else echo "${FAILS} FAILED"; exit 1; fi
