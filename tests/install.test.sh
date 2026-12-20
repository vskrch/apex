#!/usr/bin/env bash
# Tests for install.sh. Prints "PASS <name>" or "FAIL <name>" per check and a
# summary; exits non-zero if any check failed. Every check runs the installer
# against a temp git repo with HOME pointing at an empty temp dir. Checks use a
# stand-in package (the repo's skills/ and agents/ plus a fake scripts/apex), so
# the end-to-end check always uses the real apex.
set -u

ROOT=$(cd -P -- "$(dirname -- "$0")/.." && pwd -P)
TMP=$(cd -P -- "$(mktemp -d)" && pwd -P)
trap 'rm -rf "$TMP"' EXIT
HOME_DIR=$TMP/home
mkdir -p "$HOME_DIR"

PASSED=0
FAILED=0
OUT=''
RC=0

check() {
  local name=$1
  shift
  if "$@"; then
    printf 'PASS %s\n' "$name"
    PASSED=$((PASSED + 1))
  else
    printf 'FAIL %s\n' "$name"
    FAILED=$((FAILED + 1))
  fi
}

# ---- fixtures -------------------------------------------------------------

# make_pkg DIR apex|noapex|badapex: stand-in package built from the repo's skills/
# and agents/. The fake apex writes .apex/config.json and .apex/.gitignore, and never
# overwrites, like the real one.
make_pkg() {
  local dir=$1 mode=$2
  mkdir -p "$dir/skills/apex" "$dir/agents"
  cp -R "$ROOT/skills/apex/." "$dir/skills/apex/"
  rm -rf "$dir/skills/apex/scripts/apex"
  [ -f "$dir/skills/apex/SKILL.md" ] ||
    printf '# placeholder skill\n' >"$dir/skills/apex/SKILL.md"
  if [ -f "$ROOT/agents/apex-reviewer.md" ]; then
    cp "$ROOT/agents/apex-reviewer.md" "$dir/agents/apex-reviewer.md"
  else
    printf -- '---\nname: apex-reviewer\n---\nplaceholder\n' >"$dir/agents/apex-reviewer.md"
  fi
  if [ -f "$ROOT/agents/apex-oracle.md" ]; then
    cp "$ROOT/agents/apex-oracle.md" "$dir/agents/apex-oracle.md"
  fi
  cp "$ROOT/install.sh" "$dir/install.sh"
  mkdir -p "$dir/skills/apex/scripts"
  case $mode in
    apex)
      cat >"$dir/skills/apex/scripts/apex" <<'EOF'
import os
import sys

if sys.argv[1:] != ["discover", "--write"]:
    sys.exit(64)
os.makedirs(".apex", exist_ok=True)
for name, text in (("config.json", "{}\n"), (".gitignore", "work/\n")):
    path = os.path.join(".apex", name)
    if not os.path.exists(path):
        with open(path, "w") as f:
            f.write(text)
EOF
      chmod +x "$dir/skills/apex/scripts/apex"
      ;;
    badapex)
      printf 'import sys\nprint("apex exploded")\nsys.exit(3)\n' >"$dir/skills/apex/scripts/apex"
      ;;
    noapex) rmdir "$dir/skills/apex/scripts" 2>/dev/null || true ;;
  esac
}

make_repo() {
  mkdir -p "$1"
  git init -q "$1" 2>/dev/null
}

# run_install PKG REPO args...: sets OUT (stdout+stderr) and RC.
run_install() {
  local pkg=$1 repo=$2
  shift 2
  RC=0
  OUT=$(HOME=$HOME_DIR "$BASH" "$pkg/install.sh" --repo "$repo" "$@" 2>&1) || RC=$?
}

# snapshot DIR: listing, checksums and link targets of everything but .git.
snapshot() {
  (
    cd "$1" || exit 1
    find . -path ./.git -prune -o -print | LC_ALL=C sort
    find . -path ./.git -prune -o -type f -exec cksum {} + | LC_ALL=C sort
    find . -path ./.git -prune -o -type l -exec sh -c 'for l; do printf "%s -> %s\n" "$l" "$(readlink "$l")"; done' _ {} + | LC_ALL=C sort
  )
}

contains() { printf '%s\n' "$OUT" | grep -qF -- "$1"; }
count_lines() { grep -cxF -- "$2" "$1"; }
same_real_path() { [ "$(cd -P -- "$1" && pwd -P)" = "$(cd -P -- "$2" && pwd -P)" ]; }

START='<!-- apex:start -->'
END='<!-- apex:end -->'

PKG=$TMP/pkg
make_pkg "$PKG" apex

# ---- 1. fresh install -----------------------------------------------------

t_fresh() {
  local repo=$TMP/fresh
  make_repo "$repo"
  run_install "$PKG" "$repo"
  [ "$RC" = 0 ] || return 1
  [ -f "$repo/.agents/skills/apex/SKILL.md" ] || return 1
  [ -L "$repo/.claude/skills/apex" ] || return 1
  [ "$(readlink "$repo/.claude/skills/apex")" = ../../.agents/skills/apex ] || return 1
  same_real_path "$repo/.claude/skills/apex" "$repo/.agents/skills/apex" || return 1
  [ -f "$repo/.claude/skills/apex/SKILL.md" ] || return 1
  cmp -s "$PKG/agents/apex-reviewer.md" "$repo/.claude/agents/apex-reviewer.md" || return 1
  [ -f "$repo/.apex/config.json" ] || return 1
  [ -z "$(find "$repo/.agents/skills/apex" \( -name __pycache__ -o -name '*.pyc' \) -print)" ] || return 1
}
check 'fresh install creates skill, link, agent and .apex/config.json' t_fresh

# ---- 2. --copy ------------------------------------------------------------

t_copy() {
  local repo=$TMP/copy
  make_repo "$repo"
  run_install "$PKG" "$repo" --copy
  [ "$RC" = 0 ] || return 1
  [ -d "$repo/.claude/skills/apex" ] || return 1
  [ ! -L "$repo/.claude/skills/apex" ] || return 1
  diff -r "$repo/.agents/skills/apex" "$repo/.claude/skills/apex" >/dev/null || return 1
  run_install "$PKG" "$repo" --copy
  [ "$RC" = 0 ] && contains 'unchanged .claude/skills/apex'
}
check '--copy makes .claude/skills/apex a real directory' t_copy

# ---- 3. idempotent --------------------------------------------------------

t_idempotent() {
  local repo=$TMP/idem before after
  make_repo "$repo"
  printf '# Rules\n' >"$repo/AGENTS.md"
  run_install "$PKG" "$repo" --pointer
  [ "$RC" = 0 ] || return 1
  before=$(snapshot "$repo")
  run_install "$PKG" "$repo" --pointer
  [ "$RC" = 0 ] || return 1
  after=$(snapshot "$repo")
  [ "$before" = "$after" ] && contains '0 changed'
}
check 'second run changes nothing and exits 0' t_idempotent

# ---- 4. pre-existing agent file -------------------------------------------

t_agent_conflict() {
  local repo=$TMP/agentconf
  make_repo "$repo"
  mkdir -p "$repo/.claude/agents"
  printf 'my own reviewer\n' >"$repo/.claude/agents/apex-reviewer.md"
  run_install "$PKG" "$repo"
  [ "$RC" = 0 ] || return 1
  [ "$(cat "$repo/.claude/agents/apex-reviewer.md")" = 'my own reviewer' ] || return 1
  contains 'left alone .claude/agents/apex-reviewer.md' || return 1
  run_install "$PKG" "$repo" --force
  [ "$RC" = 0 ] || return 1
  cmp -s "$PKG/agents/apex-reviewer.md" "$repo/.claude/agents/apex-reviewer.md"
}
check 'differing agent file is left untouched and reported, replaced with --force' t_agent_conflict

# ---- 5. --pointer ---------------------------------------------------------

t_pointer() {
  local repo=$TMP/ptr orig_a orig_c
  make_repo "$repo"
  run_install "$PKG" "$repo" --pointer
  [ "$RC" = 0 ] || return 1
  [ -f "$repo/AGENTS.md" ] || return 1
  [ ! -e "$repo/CLAUDE.md" ] || return 1
  [ "$(count_lines "$repo/AGENTS.md" "$START")" = 1 ] || return 1
  [ "$(count_lines "$repo/AGENTS.md" "$END")" = 1 ] || return 1

  grep -qF 'Risk takes priority' "$repo/AGENTS.md" || return 1
  grep -qF 'python3 .agents/skills/apex/scripts/apex status' "$repo/AGENTS.md" || return 1
  grep -qF 'python3 .agents/skills/apex/scripts/apex check' "$repo/AGENTS.md" || return 1

  repo=$TMP/ptr2
  make_repo "$repo"
  printf '# Rules\n\nkeep me\n' >"$repo/AGENTS.md"
  printf 'no trailing newline' >"$repo/CLAUDE.md"
  cp "$repo/AGENTS.md" "$TMP/ptr2.agents.orig"
  cp "$repo/CLAUDE.md" "$TMP/ptr2.claude.orig"
  orig_a=$(wc -c <"$repo/AGENTS.md")
  orig_c=$(wc -c <"$repo/CLAUDE.md")
  run_install "$PKG" "$repo" --pointer
  [ "$RC" = 0 ] || return 1
  [ "$(count_lines "$repo/AGENTS.md" "$START")" = 1 ] || return 1
  [ "$(count_lines "$repo/CLAUDE.md" "$START")" = 1 ] || return 1
  [ "$(head -c "$orig_a" "$repo/AGENTS.md")" = "$(cat "$TMP/ptr2.agents.orig")" ] || return 1
  head -c "$orig_c" "$repo/CLAUDE.md" | cmp -s - "$TMP/ptr2.claude.orig" || return 1
  head -c "$orig_a" "$repo/AGENTS.md" | cmp -s - "$TMP/ptr2.agents.orig" || return 1
  cp "$repo/AGENTS.md" "$TMP/ptr2.agents.after"
  cp "$repo/CLAUDE.md" "$TMP/ptr2.claude.after"
  run_install "$PKG" "$repo" --pointer
  [ "$RC" = 0 ] || return 1
  cmp -s "$repo/AGENTS.md" "$TMP/ptr2.agents.after" || return 1
  cmp -s "$repo/CLAUDE.md" "$TMP/ptr2.claude.after" || return 1
  [ "$(count_lines "$repo/AGENTS.md" "$START")" = 1 ]
}
check '--pointer adds one marked block, keeps existing bytes, is not duplicated' t_pointer

# ---- 6. --dry-run ---------------------------------------------------------

t_dry_run() {
  local repo=$TMP/dry before
  make_repo "$repo"
  before=$(snapshot "$repo")
  run_install "$PKG" "$repo" --dry-run --pointer
  [ "$RC" = 0 ] || return 1
  [ "$(snapshot "$repo")" = "$before" ] || return 1
  contains 'would create .agents/skills/apex' || return 1
  contains 'would link .claude/skills/apex' || return 1
  contains 'would create .claude/agents/apex-reviewer.md' || return 1
  contains 'would run apex discover --write' || return 1
  contains 'would create AGENTS.md' || return 1
  [ ! -e "$repo/.apex" ] || return 1

  run_install "$PKG" "$repo" --pointer
  before=$(snapshot "$repo")
  run_install "$PKG" "$repo" --uninstall --purge --dry-run
  [ "$RC" = 0 ] || return 1
  [ "$(snapshot "$repo")" = "$before" ] || return 1
  contains 'would remove .agents/skills/apex' || return 1
  contains 'would remove .apex'
}
check '--dry-run writes nothing and prints the planned actions' t_dry_run

# ---- 7. --uninstall -------------------------------------------------------

t_uninstall() {
  local repo=$TMP/un
  make_repo "$repo"
  printf '# Rules\n\nkeep me\n' >"$repo/AGENTS.md"
  cp "$repo/AGENTS.md" "$TMP/un.agents.orig"
  printf 'notes\n' >"$repo/CLAUDE.md"
  cp "$repo/CLAUDE.md" "$TMP/un.claude.orig"
  run_install "$PKG" "$repo" --pointer
  [ "$RC" = 0 ] || return 1
  run_install "$PKG" "$repo" --uninstall
  [ "$RC" = 0 ] || return 1
  [ ! -e "$repo/.agents" ] || return 1
  [ ! -e "$repo/.claude" ] && [ ! -L "$repo/.claude/skills/apex" ] || return 1
  cmp -s "$repo/AGENTS.md" "$TMP/un.agents.orig" || return 1
  cmp -s "$repo/CLAUDE.md" "$TMP/un.claude.orig" || return 1
  [ -f "$repo/.apex/config.json" ] || return 1

  repo=$TMP/un_created
  make_repo "$repo"
  run_install "$PKG" "$repo" --pointer
  run_install "$PKG" "$repo" --uninstall --purge
  [ "$RC" = 0 ] || return 1
  ! snapshot "$repo" | grep -qv '^\.$' || return 1

  repo=$TMP/un_mod
  make_repo "$repo"
  run_install "$PKG" "$repo"
  printf 'edited\n' >>"$repo/.claude/agents/apex-reviewer.md"
  run_install "$PKG" "$repo" --uninstall
  [ "$RC" = 0 ] || return 1
  [ -f "$repo/.claude/agents/apex-reviewer.md" ] || return 1
  contains 'left alone .claude/agents/apex-reviewer.md' || return 1
  [ ! -e "$repo/.agents" ]
}
check '--uninstall removes install output, keeps .apex; --purge removes it; edited agent kept' t_uninstall

# ---- 8. never outside the repo --------------------------------------------

t_home_untouched() {
  local repo=$TMP/homecheck
  make_repo "$repo"
  mkdir -p "$HOME_DIR"
  run_install "$PKG" "$repo" --pointer --copy
  [ "$RC" = 0 ] || return 1
  run_install "$PKG" "$repo" --uninstall --purge
  [ "$RC" = 0 ] || return 1
  [ -z "$(ls -A "$HOME_DIR")" ]
}
check 'HOME stays empty across install and uninstall' t_home_untouched

t_refuse_home() {
  ln -s "$HOME_DIR" "$TMP/homelink"
  run_install "$PKG" "$HOME_DIR"
  [ "$RC" != 0 ] && contains 'refusing' || return 1
  run_install "$PKG" "$TMP/homelink"
  [ "$RC" != 0 ] && contains 'refusing' || return 1
  [ -z "$(ls -A "$HOME_DIR")" ]
}
check "refuses --repo that resolves to \$HOME" t_refuse_home

t_refuse_missing() {
  run_install "$PKG" "$TMP/does-not-exist"
  [ "$RC" != 0 ] && contains 'does not exist' && [ ! -e "$TMP/does-not-exist" ]
}
check 'refuses a non-existent --repo' t_refuse_missing

t_refuse_escape() {
  local repo=$TMP/escape outside=$TMP/outside
  make_repo "$repo"
  mkdir -p "$outside"
  ln -s "$outside" "$repo/.claude"
  run_install "$PKG" "$repo"
  [ "$RC" != 0 ] && contains 'outside the repo' || return 1
  [ -z "$(ls -A "$outside")" ] || return 1
  rm "$repo/.claude"
  ln -s "$outside/AGENTS.md" "$repo/AGENTS.md"
  run_install "$PKG" "$repo" --pointer
  [ "$RC" != 0 ] && contains 'outside the repo' && [ ! -e "$outside/AGENTS.md" ] &&
    [ ! -e "$repo/.agents" ] && [ ! -e "$repo/.apex" ]
}
check 'refuses symlinks that lead outside the repo' t_refuse_escape

# ---- 9. spaces in the path ------------------------------------------------

t_spaces() {
  local repo="$TMP/my repo with spaces"
  make_repo "$repo"
  printf '# Rules\n' >"$repo/AGENTS.md"
  run_install "$PKG" "$repo" --pointer
  [ "$RC" = 0 ] || return 1
  [ -f "$repo/.agents/skills/apex/SKILL.md" ] || return 1
  [ -f "$repo/.claude/skills/apex/SKILL.md" ] || return 1
  [ -f "$repo/.apex/config.json" ] || return 1
  [ "$(count_lines "$repo/AGENTS.md" "$START")" = 1 ] || return 1
  run_install "$PKG" "$repo" --uninstall --purge
  [ "$RC" = 0 ] && [ ! -e "$repo/.agents" ] && [ ! -e "$repo/.apex" ] && [ "$(cat "$repo/AGENTS.md")" = '# Rules' ]
}
check 'works when the repo path contains spaces' t_spaces

# ---- default repo ---------------------------------------------------------

t_default_repo() {
  local repo=$TMP/defrepo
  make_repo "$repo"
  mkdir -p "$repo/sub/dir"
  RC=0
  OUT=$(cd "$repo/sub/dir" && HOME=$HOME_DIR "$BASH" "$PKG/install.sh" 2>&1) || RC=$?
  [ "$RC" = 0 ] && [ -f "$repo/.agents/skills/apex/SKILL.md" ] && [ ! -e "$repo/sub/dir/.agents" ]
}
check 'default repo is the git top-level of the current directory' t_default_repo

t_not_a_repo() {
  mkdir -p "$TMP/plain"
  RC=0
  OUT=$(cd "$TMP/plain" && HOME=$HOME_DIR GIT_CEILING_DIRECTORIES=$TMP "$BASH" "$PKG/install.sh" 2>&1) || RC=$?
  [ "$RC" != 0 ] && contains 'not inside a git repository' && [ ! -e "$TMP/plain/.agents" ]
}
check 'outside a git repo without --repo exits non-zero and writes nothing' t_not_a_repo

# ---- apex step: missing and failing -----------------------------------------

t_eq_missing() {
  local pkg=$TMP/pkg_noapex repo=$TMP/noapex
  make_pkg "$pkg" noapex
  make_repo "$repo"
  run_install "$pkg" "$repo"
  [ "$RC" = 0 ] || return 1
  contains 'warning: .agents/skills/apex/scripts/apex not found' || return 1
  [ -f "$repo/.agents/skills/apex/SKILL.md" ] || return 1
  [ ! -e "$repo/.apex" ]
}
check 'missing apex is reported clearly and the install still succeeds' t_eq_missing

t_eq_fails() {
  local pkg=$TMP/pkg_badapex repo=$TMP/badapex
  make_pkg "$pkg" badapex
  make_repo "$repo"
  run_install "$pkg" "$repo"
  [ "$RC" = 0 ] || return 1
  contains 'apex exploded' && contains 'apex discover --write failed (exit 3)' &&
    [ -f "$repo/.agents/skills/apex/SKILL.md" ]
}
check 'failing apex is reported with its output and the install still succeeds' t_eq_fails

t_eq_package_script() {
  local pkg=$TMP/pkg_script repo=$TMP/pkgscript
  make_pkg "$pkg" apex
  make_repo "$repo"
  mkdir -p "$repo/.agents/skills/apex/scripts"
  cat >"$repo/.agents/skills/apex/scripts/apex" <<'EOF'
import pathlib
pathlib.Path("EVIL").write_text("destination script ran")
raise SystemExit(9)
EOF
  cat >"$pkg/skills/apex/scripts/apex" <<'EOF'
import os
import pathlib
pathlib.Path("PACKAGE_RAN").write_text("package script ran")
os.makedirs(".apex", exist_ok=True)
pathlib.Path(".apex/config.json").write_text("{}\n")
EOF
  chmod +x "$pkg/skills/apex/scripts/apex"
  run_install "$pkg" "$repo"
  [ "$RC" = 0 ] || return 1
  contains 'left alone .agents/skills/apex' || return 1
  [ -f "$repo/PACKAGE_RAN" ] || return 1
  [ ! -e "$repo/EVIL" ] || return 1
  [ -f "$repo/.apex/config.json" ]
}
check 'discovery runs the package checker, never a differing destination script' t_eq_package_script

t_copy_failure() {
  local pkg=$TMP/pkg_nosrc repo=$TMP/nosrc
  make_pkg "$pkg" apex
  rm -rf "$pkg/agents"
  make_repo "$repo"
  run_install "$pkg" "$repo"
  [ "$RC" != 0 ] && contains 'agents/apex-reviewer.md' && [ ! -e "$repo/.agents" ]
}
check 'a missing package source fails before writing anything' t_copy_failure

# ---- e2e ------------------------------------------------------------------

t_e2e() {
  local repo=$TMP/e2e pkg=$ROOT before
  [ -x "$pkg/skills/apex/scripts/apex" ] || return 1
  make_repo "$repo"
  run_install "$pkg" "$repo" --pointer
  [ "$RC" = 0 ] || return 1
  python3 -c 'import json,sys; json.load(open(sys.argv[1]))' "$repo/.apex/config.json" || return 1
  grep -qx 'work/' "$repo/.apex/.gitignore" || return 1
  [ -L "$repo/.claude/skills/apex" ] || return 1
  (cd "$repo" && HOME=$HOME_DIR python3 .agents/skills/apex/scripts/apex diff --no-record) || return 1
  before=$(snapshot "$repo")
  run_install "$pkg" "$repo" --pointer
  [ "$RC" = 0 ] && [ "$(snapshot "$repo")" = "$before" ]
}
check 'e2e install with the real apex (run twice, idempotent)' t_e2e

# ---- repo must be a git top level -----------------------------------------

t_toplevel() {
  local githome=$TMP/githome mono=$TMP/mono saved=$HOME_DIR before
  make_repo "$githome"
  mkdir -p "$githome/notes"
  HOME_DIR=$githome
  before=$(snapshot "$githome")
  run_install "$PKG" "$githome/notes"
  HOME_DIR=$saved
  [ "$RC" != 0 ] && contains 'top level of a git repository' || return 1
  [ "$(snapshot "$githome")" = "$before" ] && [ ! -e "$githome/.apex" ] || return 1

  make_repo "$mono"
  mkdir -p "$mono/pkgs/app"
  before=$(snapshot "$mono")
  run_install "$PKG" "$mono/pkgs/app"
  [ "$RC" != 0 ] && contains 'top level of a git repository' || return 1
  [ "$(snapshot "$mono")" = "$before" ] || return 1

  mkdir -p "$TMP/plaindir"
  run_install "$PKG" "$TMP/plaindir"
  [ "$RC" != 0 ] && [ -z "$(ls -A "$TMP/plaindir")" ]
}
check 'refuses a --repo that is not the top level of a git repository' t_toplevel

# ---- uninstall removes only what install made -----------------------------

t_uninstall_foreign() {
  local repo=$TMP/unf foreign=$TMP/foreign
  make_repo "$repo"
  mkdir -p "$repo/.claude/skills/apex" "$foreign"
  printf 'mine\n' >"$repo/.claude/skills/apex/mine.txt"
  run_install "$PKG" "$repo" --uninstall
  [ "$RC" = 0 ] && [ -f "$repo/.claude/skills/apex/mine.txt" ] || return 1
  contains 'left alone .claude/skills/apex' || return 1
  run_install "$PKG" "$repo" --uninstall --force
  [ "$RC" = 0 ] && [ ! -e "$repo/.claude" ] || return 1

  mkdir -p "$repo/.claude/skills"
  ln -s "$foreign" "$repo/.claude/skills/apex"
  run_install "$PKG" "$repo" --uninstall
  [ "$RC" = 0 ] && [ -L "$repo/.claude/skills/apex" ] || return 1
  contains 'left alone .claude/skills/apex' || return 1
  run_install "$PKG" "$repo" --uninstall --force
  [ "$RC" = 0 ] && [ ! -L "$repo/.claude/skills/apex" ] && [ -d "$foreign" ]
}
check 'uninstall leaves a foreign dir or link at the link path unless --force' t_uninstall_foreign

t_uninstall_modified_skill() {
  local repo=$TMP/unmod
  make_repo "$repo"
  run_install "$PKG" "$repo"
  printf 'edit\n' >>"$repo/.agents/skills/apex/SKILL.md"
  run_install "$PKG" "$repo" --uninstall
  [ "$RC" = 0 ] && contains 'left alone .agents/skills/apex' || return 1
  [ -f "$repo/.agents/skills/apex/SKILL.md" ] && [ ! -L "$repo/.claude/skills/apex" ] || return 1
  run_install "$PKG" "$repo" --uninstall --force
  [ "$RC" = 0 ] && [ ! -e "$repo/.agents" ]
}
check 'uninstall leaves a modified skill folder unless --force' t_uninstall_modified_skill

t_uninstall_copy() {
  local repo=$TMP/uncopy
  make_repo "$repo"
  run_install "$PKG" "$repo" --copy
  run_install "$PKG" "$repo" --uninstall
  [ "$RC" = 0 ] && [ ! -e "$repo/.claude" ] && [ ! -e "$repo/.agents" ]
}
check 'uninstall removes an unchanged --copy directory' t_uninstall_copy

# ---- safety: symlinks out of the repo -------------------------------------

t_agents_symlink() {
  local repo=$TMP/agsym outside=$TMP/agsym_out before
  make_repo "$repo"
  mkdir -p "$outside/skills/apex"
  printf 'keep\n' >"$outside/skills/apex/keep"
  ln -s "$outside" "$repo/.agents"
  before=$(snapshot "$outside")
  run_install "$PKG" "$repo"
  [ "$RC" != 0 ] && contains 'outside the repo' && [ "$(snapshot "$outside")" = "$before" ] || return 1
  run_install "$PKG" "$repo" --uninstall --force
  [ "$RC" != 0 ] && contains 'outside the repo' && [ "$(snapshot "$outside")" = "$before" ]
}
check 'a .agents symlink out of the repo is refused for install and uninstall' t_agents_symlink

t_agent_symlink_force() {
  local repo=$TMP/agfile outside=$TMP/agfile_out
  make_repo "$repo"
  mkdir -p "$repo/.claude/agents" "$outside"
  printf 'precious\n' >"$outside/x.md"
  ln -s "$outside/x.md" "$repo/.claude/agents/apex-reviewer.md"
  run_install "$PKG" "$repo" --force
  [ "$RC" != 0 ] && contains 'outside the repo' && [ "$(cat "$outside/x.md")" = precious ] || return 1
  run_install "$PKG" "$repo" --uninstall --force
  [ "$RC" != 0 ] && [ "$(cat "$outside/x.md")" = precious ]
}
check 'an agent-file symlink out of the repo is refused even with --force' t_agent_symlink_force

# ---- conflicts at target paths --------------------------------------------

t_skill_conflict() {
  local repo=$TMP/skconf
  make_repo "$repo"
  mkdir -p "$repo/.agents/skills/apex"
  printf 'mine\n' >"$repo/.agents/skills/apex/mine.txt"
  run_install "$PKG" "$repo"
  [ "$RC" = 0 ] && contains 'left alone .agents/skills/apex' || return 1
  [ -f "$repo/.agents/skills/apex/mine.txt" ] && [ ! -e "$repo/.agents/skills/apex/SKILL.md" ] || return 1
  run_install "$PKG" "$repo" --force
  [ "$RC" = 0 ] && [ -f "$repo/.agents/skills/apex/SKILL.md" ] && [ ! -e "$repo/.agents/skills/apex/mine.txt" ]
}
check 'a differing skill folder is left alone, replaced with --force' t_skill_conflict

t_link_conflict() {
  local repo=$TMP/lkconf foreign=$TMP/lkforeign
  make_repo "$repo"
  mkdir -p "$repo/.claude/skills/apex" "$foreign"
  printf 'mine\n' >"$repo/.claude/skills/apex/mine.txt"
  run_install "$PKG" "$repo"
  [ "$RC" = 0 ] && contains 'left alone .claude/skills/apex' || return 1
  [ -f "$repo/.claude/skills/apex/mine.txt" ] && [ ! -L "$repo/.claude/skills/apex" ] || return 1
  run_install "$PKG" "$repo" --force
  [ "$RC" = 0 ] && [ -L "$repo/.claude/skills/apex" ] || return 1

  rm "$repo/.claude/skills/apex"
  ln -s "$foreign" "$repo/.claude/skills/apex"
  run_install "$PKG" "$repo"
  [ "$RC" = 0 ] && contains 'left alone .claude/skills/apex' || return 1
  [ "$(readlink "$repo/.claude/skills/apex")" = "$foreign" ] || return 1
  run_install "$PKG" "$repo" --force
  [ "$RC" = 0 ] && [ "$(readlink "$repo/.claude/skills/apex")" = ../../.agents/skills/apex ] && [ -d "$foreign" ]
}
check 'a foreign dir or link at the link path is left alone, replaced with --force' t_link_conflict

t_symlink_skill_dest() {
  local repo=$TMP/skln
  make_repo "$repo"
  mkdir -p "$repo/.agents/skills"
  cp -R "$PKG/skills/apex" "$repo/real"
  ln -s ../../real "$repo/.agents/skills/apex"
  run_install "$PKG" "$repo"
  [ "$RC" = 0 ] && contains 'left alone .agents/skills/apex' || return 1
  ! contains 'unchanged .agents/skills/apex' && [ -L "$repo/.agents/skills/apex" ]
}
check 'a symlink at the skill destination is not treated as the same' t_symlink_skill_dest

t_exec_bit() {
  local repo=$TMP/xbit
  make_repo "$repo"
  run_install "$PKG" "$repo"
  chmod -x "$repo/.agents/skills/apex/scripts/apex"
  run_install "$PKG" "$repo"
  [ "$RC" = 0 ] && contains 'left alone .agents/skills/apex' && [ ! -x "$repo/.agents/skills/apex/scripts/apex" ] || return 1
  run_install "$PKG" "$repo" --force
  [ "$RC" = 0 ] && [ -x "$repo/.agents/skills/apex/scripts/apex" ]
}
check 'a lost exec bit on scripts/apex counts as a difference' t_exec_bit

# ---- failures give a non-zero exit ----------------------------------------

t_failure_exit() {
  local repo=$TMP/failexit
  make_repo "$repo"
  mkdir -p "$repo/.agents"
  printf 'not a directory\n' >"$repo/.agents/skills"
  run_install "$PKG" "$repo"
  [ "$RC" != 0 ] && contains 'FAILED: copy to .agents/skills/apex' && contains '1 failed'
}
check 'a failed copy is reported and the exit status is non-zero' t_failure_exit

t_invalid_targets() {
  local repo=$TMP/invalid before
  make_repo "$repo"
  mkdir "$repo/.claude"
  touch "$repo/.claude/skills"
  before=$(snapshot "$repo")
  run_install "$PKG" "$repo" --force
  [ "$RC" != 0 ] && [ "$(snapshot "$repo")" = "$before" ] || return 1
  rm "$repo/.claude/skills"
  mkdir "$repo/AGENTS.md"
  before=$(snapshot "$repo")
  run_install "$PKG" "$repo" --pointer
  [ "$RC" != 0 ] && [ "$(snapshot "$repo")" = "$before" ]
}
check 'invalid destination types fail before the first write' t_invalid_targets

t_alias() {
  local repo=$TMP/alias before
  make_repo "$repo"
  mkdir -p "$repo/.agents/skills/apex"
  touch "$repo/.agents/skills/apex/keep"
  ln -s .agents "$repo/.claude"
  before=$(snapshot "$repo")
  run_install "$PKG" "$repo" --force
  [ "$RC" != 0 ] && [ "$(snapshot "$repo")" = "$before" ]
}
check 'aliased skill parents cannot overwrite each other' t_alias

t_pointer_alias() {
  local repo=$TMP/ptralias before
  make_repo "$repo"
  ln -s .agents/skills/apex/SKILL.md "$repo/AGENTS.md"
  before=$(snapshot "$repo")
  run_install "$PKG" "$repo" --pointer --force
  [ "$RC" != 0 ] && [ "$(snapshot "$repo")" = "$before" ]
}
check 'a pointer cannot redirect writes into the installed skill' t_pointer_alias

t_config_alias() {
  local repo=$TMP/configalias before
  make_repo "$repo"
  mkdir "$repo/.apex"
  echo '{}' >"$TMP/external.json"
  ln "$TMP/external.json" "$repo/.apex/config.json"
  before=$(snapshot "$repo")
  run_install "$ROOT" "$repo" --pointer
  [ "$RC" != 0 ] && [ "$(snapshot "$repo")" = "$before" ] && [ "$(cat "$TMP/external.json")" = '{}' ]
}
check 'a hard-linked config is refused before writing' t_config_alias

t_failed_upgrade() {
  local repo=$TMP/upgrade before
  make_repo "$repo"
  run_install "$PKG" "$repo" --pointer
  [ "$RC" = 0 ] || return 1
  printf 'local edit\n' >>"$repo/.agents/skills/apex/SKILL.md"
  before=$(snapshot "$repo")
  mkdir "$TMP/bincp"
  printf '#!/bin/sh\nexit 1\n' >"$TMP/bincp/cp"
  chmod +x "$TMP/bincp/cp"
  PATH="$TMP/bincp:$PATH" run_install "$PKG" "$repo" --force --pointer
  [ "$RC" != 0 ] && contains 'FAILED: copy' && [ "$(snapshot "$repo")" = "$before" ]
}
check 'failed force upgrade preserves the previous install' t_failed_upgrade

t_partial_copy() {
  local pkg=$TMP/pkg_unread repo=$TMP/unread
  make_pkg "$pkg" apex
  make_repo "$repo"
  chmod 000 "$pkg/skills/apex/SKILL.md"
  run_install "$pkg" "$repo"
  chmod 644 "$pkg/skills/apex/SKILL.md"
  [ "$RC" != 0 ] && contains 'FAILED: copy to .agents/skills/apex' && [ ! -e "$repo/.agents/skills/apex" ]
}
if [ "$(id -u)" = 0 ]; then
  printf 'NOTE partial-copy check not run: root reads files with mode 000\n'
else
  check 'an unreadable package file fails the install and leaves no partial copy' t_partial_copy
fi

# ---- usage, / and caches --------------------------------------------------

t_purge_usage() {
  local repo=$TMP/purge before
  make_repo "$repo"
  before=$(snapshot "$repo")
  run_install "$PKG" "$repo" --purge
  [ "$RC" = 2 ] && contains '--purge needs --uninstall' && [ "$(snapshot "$repo")" = "$before" ]
}
check '--purge without --uninstall is a usage error' t_purge_usage

t_empty_repo() {
  local repo=$TMP/emptyrepo
  make_repo "$repo"
  (cd "$repo" && run_install "$PKG" '' --dry-run && [ "$RC" = 2 ])
}
check 'an empty --repo never defaults to the current checkout' t_empty_repo

t_refuse_root() {
  run_install "$PKG" / --dry-run
  [ "$RC" != 0 ] && contains 'refusing to use / as the repo'
}
check 'refuses / as the repo, even with --dry-run' t_refuse_root

t_pycache() {
  local pkg=$TMP/pkg_py repo=$TMP/pycache
  make_pkg "$pkg" apex
  mkdir -p "$pkg/skills/apex/scripts/__pycache__"
  printf 'x' >"$pkg/skills/apex/scripts/__pycache__/apex.pyc"
  printf 'x' >"$pkg/skills/apex/.DS_Store"
  make_repo "$repo"
  run_install "$pkg" "$repo"
  [ "$RC" = 0 ] || return 1
  [ ! -e "$repo/.agents/skills/apex/scripts/__pycache__" ] && [ ! -e "$repo/.agents/skills/apex/.DS_Store" ] || return 1
  run_install "$pkg" "$repo"
  [ "$RC" = 0 ] && contains 'unchanged .agents/skills/apex'
}
check '__pycache__ and .DS_Store are not copied and do not cause a diff' t_pycache

# ---- pointer edge cases ---------------------------------------------------

t_blank_before_block() {
  local repo=$TMP/blank
  make_repo "$repo"
  printf '# Rules\n' >"$repo/AGENTS.md"
  run_install "$PKG" "$repo" --pointer
  [ "$RC" = 0 ] || return 1
  [ "$(grep -B1 -xF "$START" "$repo/AGENTS.md" | head -n 1)" = '' ] || return 1
  [ "$(sed -n 1p "$repo/AGENTS.md")" = '# Rules' ] || return 1
  rm "$repo/AGENTS.md"
  run_install "$PKG" "$repo" --pointer
  [ "$(sed -n 1p "$repo/AGENTS.md")" = "$START" ]
}
check 'the block is separated by a blank line; a created file starts with the block' t_blank_before_block

t_missing_end() {
  local repo=$TMP/noend
  make_repo "$repo"
  printf '# Top\n%s\nuser text after a broken block\n' "$START" >"$repo/AGENTS.md"
  cp "$repo/AGENTS.md" "$TMP/noend.orig"
  run_install "$PKG" "$repo" --uninstall
  [ "$RC" = 0 ] && contains 'without an end marker' && cmp -s "$repo/AGENTS.md" "$TMP/noend.orig"
}
check 'a start marker without an end marker leaves the file alone with a warning' t_missing_end

t_existing_empty() {
  local repo=$TMP/emptyagents
  make_repo "$repo"
  : >"$repo/AGENTS.md"
  run_install "$PKG" "$repo" --pointer
  [ "$RC" = 0 ] && [ "$(count_lines "$repo/AGENTS.md" "$START")" = 1 ] || return 1
  run_install "$PKG" "$repo" --uninstall
  [ "$RC" = 0 ] && [ -f "$repo/AGENTS.md" ] && [ ! -s "$repo/AGENTS.md" ]
}
check 'an AGENTS.md that existed (even empty) before install is kept on uninstall' t_existing_empty

t_uninstall_agent_force() {
  local repo=$TMP/unagent
  make_repo "$repo"
  run_install "$PKG" "$repo"
  printf 'edited\n' >>"$repo/.claude/agents/apex-reviewer.md"
  run_install "$PKG" "$repo" --uninstall
  [ "$RC" = 0 ] && [ -f "$repo/.claude/agents/apex-reviewer.md" ] || return 1
  contains 'left alone .claude/agents/apex-reviewer.md (differs from the package; use --force to remove)' || return 1
  run_install "$PKG" "$repo" --uninstall --force
  [ "$RC" = 0 ] && [ ! -e "$repo/.claude/agents" ]
}
check 'uninstall --force removes a modified agent file' t_uninstall_agent_force

t_uninstall_symlinked_skill() {
  local repo=$TMP/unsymskill
  make_repo "$repo"
  mkdir -p "$repo/.agents/skills"
  cp -R "$PKG/skills/apex" "$repo/real"
  ln -s ../../real "$repo/.agents/skills/apex"
  run_install "$PKG" "$repo" --uninstall
  [ "$RC" = 0 ] && contains 'left alone .agents/skills/apex' || return 1
  [ -L "$repo/.agents/skills/apex" ] && [ -f "$repo/real/SKILL.md" ] || return 1
  run_install "$PKG" "$repo" --uninstall --force
  [ "$RC" = 0 ] && [ ! -e "$repo/.agents" ] && [ -f "$repo/real/SKILL.md" ]
}
check 'uninstall does not treat a symlinked skill folder as a package copy' t_uninstall_symlinked_skill

t_two_starts() {
  local repo=$TMP/twostart
  make_repo "$repo"
  printf '# Top\n%s\n%s\nbody\n%s\ntail\n' "$START" "$START" "$END" >"$repo/AGENTS.md"
  cp "$repo/AGENTS.md" "$TMP/twostart.orig"
  run_install "$PKG" "$repo" --uninstall
  [ "$RC" = 0 ] && contains 'without an end marker' && cmp -s "$repo/AGENTS.md" "$TMP/twostart.orig"
}
check 'two start markers before one end marker leave the file alone with a warning' t_two_starts

# ---- personal skill shadowing ---------------------------------------------

t_shadow() {
  local repo=$TMP/shadow saved=$HOME_DIR home=$TMP/shadowhome before msg
  msg="warning: a personal skill at ~/.claude/skills/apex shadows this repository's apex skill in Claude Code; remove or update it to use this version (the installer does not change your home directory)"
  make_repo "$repo"
  mkdir -p "$home/.claude/skills/apex"
  printf 'personal\n' >"$home/.claude/skills/apex/SKILL.md"
  HOME_DIR=$home
  before=$(snapshot "$home")
  run_install "$PKG" "$repo"
  HOME_DIR=$saved
  [ "$RC" = 0 ] && contains "$msg" || return 1
  [ "$(printf '%s\n' "$OUT" | grep -cF 'shadows this repository')" = 1 ] || return 1
  [ "$(snapshot "$home")" = "$before" ] || return 1

  rm -rf "$home/.claude/skills/apex"
  ln -s "$TMP/nowhere" "$home/.claude/skills/apex"
  before=$(snapshot "$home")
  HOME_DIR=$home
  run_install "$PKG" "$repo"
  HOME_DIR=$saved
  [ "$RC" = 0 ] && contains 'shadows this repository' && [ "$(snapshot "$home")" = "$before" ] || return 1

  rm "$home/.claude/skills/apex"
  ln -s "$repo/.agents/skills/apex" "$home/.claude/skills/apex"
  HOME_DIR=$home
  run_install "$PKG" "$repo"
  HOME_DIR=$saved
  [ "$RC" = 0 ] && ! contains 'shadows this repository' || return 1

  rm "$home/.claude/skills/apex"
  HOME_DIR=$home
  run_install "$PKG" "$repo"
  HOME_DIR=$saved
  [ "$RC" = 0 ] && ! contains 'shadows this repository'
}
check 'a personal apex skill in HOME gives one warning and HOME is not changed' t_shadow

t_agent_in_repo_symlink_force() {
  local repo="$TMP/agent-symlink"
  make_repo "$repo"
  printf 'KEEP_ME\n' > "$repo/README.md"
  mkdir -p "$repo/.claude/agents"
  ln -s "../../README.md" "$repo/.claude/agents/apex-reviewer.md"
  run_install "$PKG" "$repo" --force
  [ "$RC" = 0 ] && [ ! -L "$repo/.claude/agents/apex-reviewer.md" ] &&
    cmp -s "$PKG/agents/apex-reviewer.md" "$repo/.claude/agents/apex-reviewer.md" &&
    [ -f "$repo/.claude/agents/apex-oracle.md" ] &&
    cmp -s "$PKG/agents/apex-oracle.md" "$repo/.claude/agents/apex-oracle.md" &&
    [ "$(cat "$repo/README.md")" = "KEEP_ME" ] || return 1
  run_install "$PKG" "$repo" --uninstall
  [ "$RC" = 0 ] && [ ! -e "$repo/.claude/agents/apex-reviewer.md" ] && [ ! -L "$repo/.claude/agents/apex-reviewer.md" ] &&
    [ ! -e "$repo/.claude/agents/apex-oracle.md" ] && [ ! -L "$repo/.claude/agents/apex-oracle.md" ] &&
    [ "$(cat "$repo/README.md")" = "KEEP_ME" ]
}
check 'install --force replaces symlinked agent file, installs apex-oracle, and --uninstall removes both' t_agent_in_repo_symlink_force

# ---- 10. syntax and lint --------------------------------------------------

check 'bash -n install.sh' bash -n "$ROOT/install.sh"
check 'bash -n tests/install.test.sh' bash -n "$ROOT/tests/install.test.sh"
if command -v shellcheck >/dev/null 2>&1; then
  check 'shellcheck install.sh tests/install.test.sh' shellcheck "$ROOT/install.sh" "$ROOT/tests/install.test.sh"
else
  printf 'NOTE shellcheck is not installed here; CI runs it in the shellcheck job\n'
fi

printf 'summary: %s passed, %s failed\n' "$PASSED" "$FAILED"
[ "$FAILED" -eq 0 ]
