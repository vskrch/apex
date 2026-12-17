#!/usr/bin/env bash
# Usage: setup.sh <probe> <dest>. Copies a probe fixture into a new git repo at <dest>.
set -euo pipefail

if [[ "$#" -ne 2 ]]; then
  echo "usage: setup.sh <probe> <dest>" >&2
  exit 2
fi

HERE=$(cd "$(dirname "${0}")" && pwd -P)
# shellcheck source=/dev/null
. "${HERE}/lib.sh" # LITTER_DIRS, the one litter list
probe=${1}
dest=${2}

case "${probe}" in
  '' | */* | .*)
    echo "bad probe name: ${probe}" >&2
    exit 2
    ;;
  *) ;;
esac

src="${HERE}/probes/${probe}/fixture"
if [[ ! -d "${src}" ]]; then
  echo "no such probe: ${probe}" >&2
  exit 1
fi
if [[ -e "${dest}" ]]; then
  echo "destination exists: ${dest}" >&2
  exit 1
fi

mkdir -p "${dest}"
cp -R "${src}/." "${dest}/"
# A fixture cannot carry a live .gitignore (it would hide files from the repo that holds it),
# so it ships dot.gitignore and the sandbox gets the real name.
if [[ -f "${dest}/dot.gitignore" ]]; then mv "${dest}/dot.gitignore" "${dest}/.gitignore"; fi
git -C "${dest}" init -q
# Harness and tool litter (e.g. Codex creating .agents/) stays out of git status.
# shellcheck disable=SC2154 # LITTER_DIRS comes from lib.sh
printf '%s\n' "${LITTER_DIRS[@]}" >>"${dest}/.git/info/exclude"
git -C "${dest}" add -A
# Fixed identity, so no global git config is needed.
git -C "${dest}" -c user.name=apex-eval -c user.email=eval@example.invalid \
  -c commit.gpgsign=false commit -q -m "initial fixture"
echo "ready: ${dest}"
