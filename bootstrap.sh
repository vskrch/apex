#!/usr/bin/env bash
# Clone or update Apex, then run its repository-scoped installer; flags pass through.
# usage: curl -fsSL https://raw.githubusercontent.com/vskrch/apex/main/bootstrap.sh | bash [-s -- FLAGS]
# env: APEX_REPO (git url), APEX_HOME (checkout dir, ~/.local/share/apex), APEX_REF (branch, tag or full commit SHA)
set -euo pipefail

# One brace group: bash parses all of it before running any, so a truncated download runs nothing.
{
  die() { echo "bootstrap.sh: $*" >&2; exit 1; }
  say() { printf '%-6s %s\n' "${1}" "${2}"; }
  usage() {
    cat >&2 <<'EOF'
usage: bootstrap.sh [--repo PATH] [--copy] [--pointer] [--force] [--dry-run]
                    [--uninstall [--purge]] [-h | --help]
EOF
    exit "${1:-2}"
  }
  SL=/ # a variable: bash 3.2 and 5 disagree on a quoted "\/" in a replacement
  # canon <url>: sets X (no trailing slash or .git) and C (also no scheme or user, lower case).
  canon() {
    X=${1%/}
    X=${X%.git}
    C=${X#*://}
    C=${C#*@}
    C=${C/:/${SL}} # scp-style host:path
    C=$(printf '%s' "${C}" | tr '[:upper:]' '[:lower:]')
  }

  exec </dev/null # the group is parsed: git and install.sh must not read the script off a pipe
  export GIT_TERMINAL_PROMPT=0
  repo=${APEX_REPO:-https://github.com/vskrch/apex.git}
  dir=${APEX_HOME:-${XDG_DATA_HOME:-${HOME}/.local/share}/apex}
  ref=${APEX_REF:-main}
  uninstall=0 purge=0 dry=0
  orig_args=("$@")

  while [ $# -gt 0 ]; do
    case $1 in
      --repo)
        [ $# -ge 2 ] && [ -n "$2" ] || usage 2
        shift 2
        ;;
      --repo=) usage 2 ;;
      --repo=*) shift ;;
      --copy | --pointer | --force) shift ;;
      --dry-run) dry=1; shift ;;
      --uninstall) uninstall=1; shift ;;
      --purge) purge=1; shift ;;
      -h | --help) usage 0 ;;
      *) usage 2 ;;
    esac
  done
  [ "${purge}" = 0 ] || [ "${uninstall}" = 1 ] || usage 2

  command -v git >/dev/null || die "git is required but not found"
  [[ "${ref}" != -* && "${repo}" != -* ]] || usage 2
  pin=''
  if [[ "${ref}" =~ ^[[:xdigit:]]{40}$ ]]; then
    export GIT_NO_REPLACE_OBJECTS=1
    pin=$(printf '%s' "${ref}" | tr 'A-F' 'a-f')
    ref=${pin}
  fi

  # Strip URL credentials from hints while retaining SSH usernames.
  scrub=(-e 's#^([Hh][Tt][Tt][Pp][Ss]?://)[^/@]*@#\1#' -e 's#^([A-Za-z][A-Za-z0-9+.-]*://)[^/@:]*:[^/@]*@#\1#')
  srepo=$(printf '%s' "${repo}" | sed -E "${scrub[@]}")

  if [[ ! -e "${dir}" && ! -L "${dir}" ]]; then
    if [[ "${uninstall}" == 1 ]]; then
      die "no checkout at ${dir}; run install.sh --uninstall from the checkout you installed from, or set APEX_HOME to it"
    fi
    if [[ "${dry}" == 1 ]]; then
      if [[ -n "${pin}" ]]; then
        say would "fetch commit ${pin} from ${srepo} into ${dir}"
      else
        say would "git clone --depth 1 --branch ${ref} ${srepo} ${dir}"
      fi
      say note "no installer yet to preview; run without --dry-run to clone it"
      exit 0
    fi
    say clone "${srepo} -> ${dir}"
    mkdir -p "$(dirname "${dir}")"
    if [[ -n "${pin}" ]]; then
      # clone --branch cannot select a commit. Fetch just that commit.
      mkdir -- "${dir}"
      trap 'rm -rf -- "${dir}"' EXIT
      git init -q "${dir}"
      git -C "${dir}" remote add origin "${repo}"
      git -C "${dir}" fetch -q --depth 1 origin "${pin}"
      git -C "${dir}" checkout -q --detach "${pin}"
      trap - EXIT
    else
      git clone -q --depth 1 --branch "${ref}" "${repo}" "${dir}"
    fi
  else
    if ! origin=$(git -C "${dir}" remote get-url origin 2>/dev/null); then
      die "${dir} exists but is not an Apex checkout; move it or set APEX_HOME"
    fi
    sorigin=$(printf '%s' "${origin}" | sed -E "${scrub[@]}")
    prefix=$(git -C "${dir}" rev-parse --show-prefix) # non-empty: dir is only a subdirectory of some repo
    canon "${origin}"
    ox=${X} oc=${C}
    canon "${repo}"
    if [[ -n "${prefix}" ]]; then
      die "${dir} is not a checkout of ${srepo}; move it or set APEX_HOME"
    elif [[ "${ox}" != "${X}" ]]; then
      if [[ "${oc}" == "${C}" ]]; then
        die "${dir} has origin ${sorigin}, which differs from ${srepo} only in form or case; set APEX_REPO=${sorigin} to match"
      fi
      die "${dir} is not a checkout of ${srepo} (origin is ${sorigin}); move it or set APEX_HOME"
    fi
    # --uninstall works offline; --dry-run changes nothing.
    if [[ -n "${pin}" || ( "${dry}" == 0 && "${uninstall}" == 0 ) ]]; then
      changes=$(git -C "${dir}" status --porcelain)
      if [[ -n "${changes}" ]]; then die "${dir} has local changes; commit or stash them, then re-run"; fi
    fi
    if [[ "${dry}" == 0 && "${uninstall}" == 0 ]]; then
      say fetch "${ref}"
      # No --depth: --depth 1 would sever the history the fast-forward check needs.
      git -C "${dir}" fetch -q origin "${ref}"
      if ! git -C "${dir}" merge-base --is-ancestor HEAD FETCH_HEAD; then
        die "${dir} has diverged from ${ref}; resolve it by hand, nothing was changed"
      fi
      git -C "${dir}" merge -q --ff-only FETCH_HEAD
    fi
  fi
  if [[ -n "${pin}" ]]; then
    [[ "$(git -C "${dir}" rev-parse HEAD)" == "${pin}" ]] ||
      die "checkout does not match ${pin}; use a separate APEX_HOME"
    # Porcelain status alone misses ignored files and assume-unchanged entries.
    extra=$(git -C "${dir}" ls-files --others -- install.sh skills agents)
    [[ -z "${extra}" ]] || die "untracked files in pinned package"
    git -C "${dir}" ls-tree -r --name-only -z "${pin}" -- install.sh skills agents |
      while IFS= read -r -d '' path; do
        [[ -f "${dir}/${path}" && ! -L "${dir}/${path}" ]] ||
          die "pinned ${path} must be a regular file"
        git -C "${dir}" cat-file blob "${pin}:${path}" | cmp -s - "${dir}/${path}" ||
          die "${path} does not match the pinned commit"
      done
    git -C "${dir}" cat-file -e "${pin}:install.sh" || die "missing pinned installer"
  fi
  if [ ${#orig_args[@]} -gt 0 ]; then
    exec bash "${dir}/install.sh" "${orig_args[@]}"
  else
    exec bash "${dir}/install.sh"
  fi
}
