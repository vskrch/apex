#!/usr/bin/env bash
# Install or update Apex from GitHub, then run its installer; flags pass through.
# usage: curl -fsSL https://raw.githubusercontent.com/vskrch/apex/main/bootstrap.sh | bash [-s -- FLAGS]
# env: APEX_REPO (git url), APEX_HOME (checkout dir, ~/.apex), APEX_REF (branch or tag, main)
set -euo pipefail

# One brace group: bash parses all of it before running any, so a truncated download runs nothing.
{
  die() { echo "bootstrap.sh: $*" >&2; exit 1; }
  say() { printf '%-6s %s\n' "${1}" "${2}"; }
  usage() { echo "usage: bootstrap.sh [--solo | --restore | --uninstall] [--dry-run]" >&2; exit 2; }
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
  dir=${APEX_HOME:-${HOME}/.apex}
  ref=${APEX_REF:-main}
  mode="" dry=0

  for a in "$@"; do
    case ${a} in
      --dry-run) dry=1 ;;
      --solo | --restore | --uninstall)
        if [[ -n "${mode}" ]]; then usage; fi
        mode=${a#--} ;;
      *) usage ;;
    esac
  done
  command -v git >/dev/null || die "git is required but not found"
  case ${mode} in
    solo | restore) command -v jq >/dev/null || die "jq is required for --solo and --restore but not found" ;;
    *) ;;
  esac

  # Secrets in a url never reach the output: scheme://user:pass@ and http(s)://token@ lose their
  # credentials; ssh://git@ and git@host:path are only usernames and stay, so hints stay usable.
  scrub=(-e 's#^([Hh][Tt][Tt][Pp][Ss]?://)[^/@]*@#\1#' -e 's#^([A-Za-z][A-Za-z0-9+.-]*://)[^/@:]*:[^/@]*@#\1#')
  srepo=$(printf '%s' "${repo}" | sed -E "${scrub[@]}")

  if [[ ! -e "${dir}" && ! -L "${dir}" ]]; then
    # A fresh clone would leave the links of the checkout the user installed from in place.
    case ${mode} in
      restore | uninstall) die "no checkout at ${dir}; run install.sh --uninstall (or --restore) from the checkout you installed from, or set APEX_HOME to it" ;;
      *) ;;
    esac
    if [[ "${dry}" == 1 ]]; then
      say would "git clone --depth 1 --branch ${ref} ${srepo} ${dir}"
      say note "no installer yet to preview; run without --dry-run to clone it"
      exit 0
    fi
    say clone "${srepo} -> ${dir}"
    git clone -q --depth 1 --branch "${ref}" "${repo}" "${dir}"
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
    # --uninstall and --restore work offline; --dry-run changes nothing.
    update=1
    case ${mode} in restore | uninstall) update=0 ;; *) ;; esac
    if [[ "${dry}" == 0 && "${update}" == 1 ]]; then
      changes=$(git -C "${dir}" status --porcelain)
      if [[ -n "${changes}" ]]; then die "${dir} has local changes; commit or stash them, then re-run"; fi
      say fetch "${ref}"
      # No --depth: --depth 1 would sever the history the fast-forward check needs.
      git -C "${dir}" fetch -q origin "${ref}"
      if ! git -C "${dir}" merge-base --is-ancestor HEAD FETCH_HEAD; then
        die "${dir} has diverged from ${ref}; resolve it by hand, nothing was changed"
      fi
      git -C "${dir}" merge -q --ff-only FETCH_HEAD
    fi
  fi
  exec bash "${dir}/install.sh" "$@"
}
