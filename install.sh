#!/usr/bin/env bash
# Repo-scoped installer for the apex skill. Writes only inside
# the target repository; never touches $HOME, global settings or other tools.
# Spec: DESIGN.md, section "Installer". Compatible with bash 3.2 (macOS).
set -euo pipefail

SKILL_NAME=apex
START_MARK='<!-- apex:start -->'
END_MARK='<!-- apex:end -->'
LINK_TARGET='../../.agents/skills/apex'

usage() {
  cat <<'EOF'
usage: install.sh [--repo PATH] [--copy] [--pointer] [--force] [--dry-run]
                  [--uninstall [--purge]]

  --repo PATH   target repository (default: git top-level of the current dir)
  --copy        copy the skill into .claude/skills instead of symlinking it
  --pointer     add a marked block to AGENTS.md (and CLAUDE.md if it exists)
  --force       overwrite differing files at target paths
  --dry-run     print the planned actions and write nothing
  --uninstall   remove what install created; keeps .apex/
  --purge       with --uninstall, also remove .apex/
EOF
}

die() {
  printf 'install.sh: %s\n' "$*" >&2
  exit 1
}

usage_error() {
  printf 'install.sh: %s\n' "$*" >&2
  usage >&2
  exit 2
}

REPO_ARG=''
COPY=0
POINTER=0
FORCE=0
DRY=0
UNINSTALL=0
PURGE=0

while [ $# -gt 0 ]; do
  case $1 in
    --repo)
      [ $# -ge 2 ] && [ -n "$2" ] || usage_error '--repo needs a path'
      REPO_ARG=$2
      shift 2
      ;;
    --repo=) usage_error '--repo needs a path' ;;
    --repo=*)
      REPO_ARG=${1#--repo=}
      shift
      ;;
    --copy) COPY=1; shift ;;
    --pointer) POINTER=1; shift ;;
    --force) FORCE=1; shift ;;
    --dry-run) DRY=1; shift ;;
    --uninstall) UNINSTALL=1; shift ;;
    --purge) PURGE=1; shift ;;
    -h | --help) usage; exit 0 ;;
    *) usage_error "unknown option: $1" ;;
  esac
done

[ "$PURGE" = 0 ] || [ "$UNINSTALL" = 1 ] || usage_error '--purge needs --uninstall'

PKG=$(cd -P -- "$(dirname -- "$0")" && pwd -P)
SRC_SKILL=$PKG/skills/$SKILL_NAME
SRC_AGENT=$PKG/agents/apex-reviewer.md
SRC_ORACLE=$PKG/agents/apex-oracle.md

# ---- locate and vet the target repo ---------------------------------------

if [ -z "$REPO_ARG" ]; then
  REPO_ARG=$(git rev-parse --show-toplevel 2>/dev/null) ||
    die 'not inside a git repository; pass --repo PATH'
fi
[ -d "$REPO_ARG" ] || die "repo does not exist: $REPO_ARG"
REPO=$(cd -P -- "$REPO_ARG" && pwd -P)

HOME_REAL=''
if [ -n "${HOME:-}" ] && [ -d "$HOME" ]; then
  HOME_REAL=$(cd -P -- "$HOME" && pwd -P)
fi
[ "$REPO" != "$HOME_REAL" ] || die "refusing to use \$HOME as the repo: $REPO"
[ "$REPO" != / ] || die 'refusing to use / as the repo'
# apex writes .apex/ at the enclosing repo's top level, so the target must be it.
GIT_TOP=$(git -C "$REPO" rev-parse --show-toplevel 2>/dev/null) ||
  die "--repo must be the top level of a git repository: $REPO"
GIT_TOP=$(cd -P -- "$GIT_TOP" && pwd -P)
[ "$GIT_TOP" = "$REPO" ] ||
  die "--repo must be the top level of a git repository ($GIT_TOP contains $REPO)"

SKILL_DEST=$REPO/.agents/skills/$SKILL_NAME
LINK_DEST=$REPO/.claude/skills/$SKILL_NAME
AGENT_DEST=$REPO/.claude/agents/apex-reviewer.md
ORACLE_DEST=$REPO/.claude/agents/apex-oracle.md
APEX_DIR=$REPO/.apex

# ---- reporting ------------------------------------------------------------

N_CHANGED=0
N_SAME=0
N_LEFT=0
N_WARN=0
N_FAIL=0

rel() { printf '%s' "${1#"$REPO"/}"; }

# plan VERB PATH: a mutating action; "would " is prefixed under --dry-run.
plan() {
  N_CHANGED=$((N_CHANGED + 1))
  if [ "$DRY" = 1 ]; then
    printf '  would %s %s\n' "$1" "$(rel "$2")"
  else
    printf '  %s %s\n' "$1" "$(rel "$2")"
  fi
}

same() {
  N_SAME=$((N_SAME + 1))
  printf '  unchanged %s\n' "$(rel "$1")"
}

left() {
  N_LEFT=$((N_LEFT + 1))
  printf '  left alone %s (%s)\n' "$(rel "$1")" "$2"
}

warn() {
  N_WARN=$((N_WARN + 1))
  printf '  warning: %s\n' "$*"
}

fail() {
  N_FAIL=$((N_FAIL + 1))
  printf '  FAILED: %s\n' "$*" >&2
}

# ---- safety: never write outside the repo ---------------------------------

# Print the end of a symlink chain (the final path need not exist).
resolve_link() {
  local p=$1 n=0 t
  while [ -L "$p" ]; do
    n=$((n + 1))
    [ "$n" -le 20 ] || die "symlink loop: $1"
    t=$(readlink "$p")
    case $t in
      /*) p=$t ;;
      *) p=$(dirname "$p")/$t ;;
    esac
  done
  printf '%s\n' "$p"
}

# Die unless the real location of $1 (symlinks followed) is inside the repo.
guard() {
  local p d real
  p=$(resolve_link "$1")
  d=$(dirname "$p")
  while [ ! -d "$d" ]; do d=$(dirname "$d"); done
  real=$(cd -P -- "$d" && pwd -P)
  case $real/ in
    "$REPO"/*) ;;
    *) die "refusing to write outside the repo: $1 resolves to $real" ;;
  esac
}

# Managed parents must not redirect one install destination onto another.
guard_in() {
  local dir=$1
  guard "$dir/x"
  while [ "$dir" != "$REPO" ]; do
    [ ! -L "$dir" ] || die "refusing symlinked install directory: $dir"
    dir=${dir%/*}
  done
}

# ---- tree and file helpers ------------------------------------------------

exec_files() { (cd "$1" && find . -type f -perm -u+x | LC_ALL=C sort); }

# Same contents and the same set of executable files (a lost exec bit differs).
dirs_same() {
  diff -r -x __pycache__ -x .DS_Store "$1" "$2" >/dev/null 2>&1 &&
    [ "$(exec_files "$1")" = "$(exec_files "$2")" ]
}

# tree_state SRC DEST: absent | same | different (a symlink is "different").
tree_state() {
  if [ -L "$2" ]; then
    echo different
  elif [ ! -e "$2" ]; then
    echo absent
  elif [ -d "$2" ] && dirs_same "$1" "$2"; then
    echo same
  else
    echo different
  fi
}

file_state() {
  if [ ! -e "$2" ] && [ ! -L "$2" ]; then
    echo absent
  elif [ ! -L "$2" ] && [ -f "$2" ] && cmp -s "$1" "$2"; then
    echo same
  else
    echo different
  fi
}

copy_tree() {
  cp -R "$1" "$2" &&
    find "$2" \( -name __pycache__ -o -name .DS_Store \) -prune -exec rm -rf {} +
}

# Stage beside the destination. A failed copy must leave the working version intact.
replace_path() {
  local dest=$1 tmp
  shift
  mkdir -p "$(dirname "$dest")" || return 1
  tmp=$(mktemp -d "$dest.tmp.XXXXXX") || return 1
  if "$@" "$tmp/new"; then
    if [ -e "$dest" ] || [ -L "$dest" ]; then
      mv "$dest" "$tmp/old" || { rm -rf "$tmp"; return 1; }
    fi
    if mv "$tmp/new" "$dest"; then
      rm -rf "$tmp"
      return
    fi
    if [ -e "$tmp/old" ] || [ -L "$tmp/old" ]; then
      mv "$tmp/old" "$dest" || die "restore failed; previous version saved at $tmp/old"
    fi
  fi
  rm -rf "$tmp"
  return 1
}

place_tree() {
  local src=$1 dest=$2 state
  state=$(tree_state "$src" "$dest")
  case $state:$FORCE in
    same:*) same "$dest" ;;
    absent:* | different:1)
      if [ "$state" = absent ]; then plan create "$dest"; else plan replace "$dest"; fi
      if [ "$DRY" = 0 ] && ! replace_path "$dest" copy_tree "$src"; then
        fail "copy to $(rel "$dest")"
      fi
      ;;
    *) left "$dest" 'differs from the package; use --force to replace' ;;
  esac
}

place_link() {
  local dest=$1
  if [ -L "$dest" ] && [ "$(readlink "$dest")" = "$LINK_TARGET" ]; then
    same "$dest"
    return
  elif [ ! -e "$dest" ] && [ ! -L "$dest" ]; then
    plan link "$dest"
  elif [ "$FORCE" = 1 ]; then
    plan relink "$dest"
  else
    left "$dest" 'exists and is not the expected link; use --force to replace'
    return
  fi
  if [ "$DRY" = 0 ] && ! replace_path "$dest" ln -s "$LINK_TARGET"; then
    fail "link $(rel "$dest")"
  fi
}

place_agent_file() {
  local src=$1 dest=$2 state
  guard "$dest"
  state=$(file_state "$src" "$dest")
  case $state:$FORCE in
    same:*) same "$dest" ;;
    absent:* | different:1)
      if [ "$state" = different ] && [ ! -L "$dest" ] && [ ! -f "$dest" ]; then
        left "$dest" 'exists and is not a regular file'
        return
      fi
      if [ "$state" = absent ]; then plan create "$dest"; else plan replace "$dest"; fi
      if [ "$DRY" = 0 ] && ! replace_path "$dest" cp "$src"; then
        fail "copy to $(rel "$dest")"
      fi
      ;;
    *) left "$dest" 'differs from the package; use --force to replace' ;;
  esac
}

place_agent() {
  place_agent_file "$SRC_AGENT" "$AGENT_DEST"
  if [ -f "$SRC_ORACLE" ]; then
    place_agent_file "$SRC_ORACLE" "$ORACLE_DEST"
  fi
}

run_apex() {
  local apex=$SRC_SKILL/scripts/apex out rc=0
  if [ "$DRY" = 1 ]; then
    printf '  would run apex discover --write\n'
    return
  fi
  if [ ! -f "$apex" ]; then
    warn ".agents/skills/$SKILL_NAME/scripts/apex not found; skipped apex discover --write, .apex/ not created"
    return
  fi
  if ! command -v python3 >/dev/null 2>&1; then
    warn 'python3 not found; skipped apex discover --write, .apex/ not created'
    return
  fi
  guard_in "$APEX_DIR"
  # Run the checker from the package, never from a differing pre-existing destination file
  # that place_tree deliberately left alone.
  out=$(cd "$REPO" && PYTHONDONTWRITEBYTECODE=1 python3 "$apex" discover --write 2>&1) || rc=$?
  if [ -n "$out" ]; then printf '%s\n' "$out" | sed 's/^/    | /'; fi
  if [ "$rc" -eq 0 ]; then
    printf '  ran apex discover --write\n'
  else
    warn "apex discover --write failed (exit $rc); .apex/ may be incomplete"
  fi
}

# ---- pointer blocks -------------------------------------------------------

has_block() { [ -f "$1" ] && grep -qxF "$START_MARK" "$1"; }

guard_regular() {
  guard "$1"
  [ ! -L "$1" ] || die "refusing symlinked file: $1"
  [ ! -e "$1" ] || [ -n "$(find "$1" -prune -type f -links 1 -print)" ] ||
    die "expected a regular file with one link: $1"
}

# Append the block. An existing file (even an empty one) gets a blank line
# before it, so only a file install created is exactly the block. The file's
# own bytes stay a prefix unless it lacked a final newline.
append_block() {
  local file=$1 gap=0 last
  if [ -e "$file" ]; then
    gap=1
    last=$(tail -c 1 "$file")
    if [ -n "$last" ]; then gap=2; fi
  fi
  block_text "$gap" >>"$file"
}

# block_text GAP: GAP newlines, then the block.
block_text() {
  local i=0
  while [ "$i" -lt "$1" ]; do
    printf '\n'
    i=$((i + 1))
  done
  printf '%s\n' "$START_MARK" '## Engineering quality' ''
  printf '%s\n' "For non-trivial code changes (features, bugs, refactors, risk triggers, or code review), read \`.agents/skills/$SKILL_NAME/SKILL.md\` and follow it; skip it for Q&A, typos, comments, formatting, or throwaway spikes."
  printf '%s\n' "For Standard or Rigorous work, start with \`python3 .agents/skills/$SKILL_NAME/scripts/apex status\`; skip it for Fast/Spike or Lightweight changes. Batch apex calls in one shell step."
  printf '%s\n' 'Risk takes priority over patch size: use Rigorous for privacy, security, payments, or shared data isolation, even for one line.'
  printf '%s\n' "Before finishing, run \`python3 .agents/skills/$SKILL_NAME/scripts/apex diff --no-record\` for Lightweight work or \`python3 .agents/skills/$SKILL_NAME/scripts/apex check\` for Standard/Rigorous. Report the result or blocker."
  printf '%s\n' "$END_MARK"
}

add_pointer() {
  local f=$1
  guard_regular "$f"
  if has_block "$f"; then
    same "$f"
    return
  fi
  if [ -e "$f" ]; then plan add-block "$f"; else plan create "$f"; fi
  if [ "$DRY" = 0 ] && ! append_block "$f"; then fail "write $(rel "$f")"; fi
}

# True when every start marker line is followed by an end marker line.
blocks_complete() {
  awk -v s="$START_MARK" -v e="$END_MARK" '
    $0 == s { if (open) bad = 1; open = 1; next }
    $0 == e { open = 0 }
    END { exit (open || bad) ? 1 : 0 }' "$1"
}

# Delete the marked block and the blank line before it, keeping all else. A
# file that is exactly the block (so install created it) is deleted.
remove_pointer() {
  local f=$1 tmp
  has_block "$f" || return 0
  guard_regular "$f"
  if ! blocks_complete "$f"; then
    warn "$(rel "$f") has a start marker without an end marker; left alone"
    return 0
  fi
  if block_text 0 | cmp -s - "$f"; then
    plan remove "$f"
    if [ "$DRY" = 0 ] && ! rm -f "$f"; then fail "remove $(rel "$f")"; fi
    return 0
  fi
  plan remove-block "$f"
  [ "$DRY" = 1 ] && return 0
  tmp=$(mktemp "$f.apex-tmp.XXXXXX") || { fail "stage $(rel "$f")"; return; }
  if awk -v s="$START_MARK" -v e="$END_MARK" '
      skip { if ($0 == e) skip = 0; next }
      $0 == s { skip = 1; held = 0; next }
      held { print ""; held = 0 }
      $0 == "" { held = 1; next }
      { print }
      END { if (held) print "" }' "$f" >"$tmp" && cat "$tmp" >"$f"; then
    rm -f "$tmp"
  else
    rm -f "$tmp"
    fail "rewrite $(rel "$f")"
  fi
}

# ---- install --------------------------------------------------------------

# Claude Code lets a personal skill shadow a project skill of the same name.
# Reads $HOME only; never writes there.
warn_shadow() {
  local personal=${HOME:-}/.claude/skills/$SKILL_NAME real='' mine=''
  [ -n "${HOME:-}" ] || return 0
  if [ ! -e "$personal" ] && [ ! -L "$personal" ]; then return 0; fi
  if [ -d "$personal" ]; then real=$(cd -P -- "$personal" && pwd -P); fi
  if [ -d "$SKILL_DEST" ]; then mine=$(cd -P -- "$SKILL_DEST" && pwd -P); fi
  if [ -z "$real" ] || [ "$real" != "$mine" ]; then
    warn "a personal skill at ~/.claude/skills/$SKILL_NAME shadows this repository's $SKILL_NAME skill in Claude Code; remove or update it to use this version (the installer does not change your home directory)"
  fi
}

do_install() {
  local dest parent
  [ -d "$SRC_SKILL" ] || die "package is missing skills/$SKILL_NAME: $SRC_SKILL"
  [ -f "$SRC_AGENT" ] || die "package is missing agents/apex-reviewer.md: $SRC_AGENT"

  for dest in "$SKILL_DEST" "$LINK_DEST" "$AGENT_DEST" "$APEX_DIR/config.json"; do
    parent=${dest%/*}
    guard_in "$parent"
    while [ "$parent" != "$REPO" ] && [ ! -d "$parent" ]; do
      if [ -e "$parent" ] || [ -L "$parent" ]; then
        fail "copy to $(rel "$dest"): $(rel "$parent") is not a directory"
        return 0
      fi
      parent=${parent%/*}
    done
  done
  for dest in "$APEX_DIR/config.json" "$APEX_DIR/.gitignore" "$APEX_DIR/lessons.md"; do
    guard_regular "$dest"
  done
  for dest in "$AGENT_DEST" "$ORACLE_DEST"; do
    guard "$dest"
    [ ! -e "$dest" ] || [ -L "$dest" ] || [ -f "$dest" ] || die "not a regular file: $dest"
  done
  if [ "$POINTER" = 1 ]; then
    guard_regular "$REPO/AGENTS.md"
    guard_regular "$REPO/CLAUDE.md"
  fi
  place_tree "$SRC_SKILL" "$SKILL_DEST"
  [ "$N_FAIL" = 0 ] || return 0
  if [ "$COPY" = 1 ]; then
    place_tree "$SRC_SKILL" "$LINK_DEST"
  else
    place_link "$LINK_DEST"
  fi
  [ "$N_FAIL" = 0 ] || return 0
  place_agent
  [ "$N_FAIL" = 0 ] || return 0
  run_apex
  if [ "$POINTER" = 1 ]; then
    add_pointer "$REPO/AGENTS.md"
    if [ -e "$REPO/CLAUDE.md" ]; then
      add_pointer "$REPO/CLAUDE.md"
    else
      printf '  skip CLAUDE.md (absent)\n'
    fi
  fi
  warn_shadow
}

# ---- uninstall ------------------------------------------------------------

remove_path() {
  if [ ! -e "$1" ] && [ ! -L "$1" ]; then
    return 0
  fi
  plan remove "$1"
  if [ "$DRY" = 0 ] && ! rm -rf "$1"; then fail "remove $(rel "$1")"; fi
}

# remove_if OK PATH WHY: remove PATH when OK is 1 or --force, else leave it.
remove_if() {
  if [ ! -e "$2" ] && [ ! -L "$2" ]; then
    return 0
  fi
  if [ "$1" = 1 ] || [ "$FORCE" = 1 ]; then
    remove_path "$2"
  else
    left "$2" "$3; use --force to remove"
  fi
}

is_pkg_tree() { [ ! -L "$1" ] && [ -d "$1" ] && dirs_same "$SRC_SKILL" "$1"; }

do_uninstall() {
  local d ok
  guard_in "$REPO/.agents/skills"
  guard_in "$REPO/.claude/skills"
  guard_in "$REPO/.claude/agents"
  for d in "$REPO/AGENTS.md" "$REPO/CLAUDE.md"; do
    if has_block "$d"; then guard_regular "$d"; fi
  done
  if [ "$FORCE" = 1 ]; then
    guard "$AGENT_DEST"
    guard "$ORACLE_DEST"
  fi
  ok=0
  if [ -L "$LINK_DEST" ]; then
    if [ "$(readlink "$LINK_DEST")" = "$LINK_TARGET" ]; then ok=1; fi
  elif is_pkg_tree "$LINK_DEST"; then
    ok=1
  fi
  remove_if "$ok" "$LINK_DEST" 'not the link or copy install made'
  ok=0
  if is_pkg_tree "$SKILL_DEST"; then ok=1; fi
  remove_if "$ok" "$SKILL_DEST" 'not an unmodified copy of the package skill'
  uninstall_agent_file() {
    local psrc=$1 pdest=$2
    if [ -e "$pdest" ] || [ -L "$pdest" ]; then
      if [ -f "$psrc" ] && [ "$(file_state "$psrc" "$pdest")" = same ] || [ "$FORCE" = 1 ]; then
        remove_path "$pdest"
      else
        left "$pdest" 'differs from the package; use --force to remove'
      fi
    fi
  }
  uninstall_agent_file "$SRC_AGENT" "$AGENT_DEST"
  uninstall_agent_file "$SRC_ORACLE" "$ORACLE_DEST"
  remove_pointer "$REPO/AGENTS.md"
  if [ -e "$REPO/CLAUDE.md" ]; then remove_pointer "$REPO/CLAUDE.md"; fi
  if [ "$PURGE" = 1 ]; then
    guard_in "$REPO"
    remove_path "$APEX_DIR"
  elif [ -e "$APEX_DIR" ]; then
    printf '  kept .apex/ (use --purge to remove)\n'
  fi
  if [ "$DRY" = 0 ]; then
    # Tidy directories install created; rmdir only removes empty ones.
    for d in .claude/skills .claude/agents .claude .agents/skills .agents; do
      rmdir "$REPO/$d" 2>/dev/null || true
    done
  fi
}

# ---- main -----------------------------------------------------------------

if [ "$DRY" = 1 ]; then
  printf 'install.sh (dry run): repo %s\n' "$REPO"
else
  printf 'install.sh: repo %s\n' "$REPO"
fi

if [ "$UNINSTALL" = 1 ]; then
  do_uninstall
else
  do_install
fi

printf 'summary: %s changed, %s unchanged, %s left alone, %s warnings, %s failed%s\n' \
  "$N_CHANGED" "$N_SAME" "$N_LEFT" "$N_WARN" "$N_FAIL" "$([ "$DRY" = 1 ] && printf ' (dry run, nothing written)')"

[ "$N_FAIL" -eq 0 ]
