#!/usr/bin/env bash
# Self-contained test of bootstrap.sh: throwaway HOME, local bare repo as origin, no network.
# Every path contains a space on purpose.
set -euo pipefail

SRC=$(cd "$(dirname "${0}")/.." && pwd -P)
T=$(mktemp -d)
T=$(cd "${T}" && pwd -P)
trap 'rm -rf "${T}"' EXIT
export HOME="${T}/ho me"
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@t GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@t
export APEX_REC="${T}/rec" APEX_STDIN="${T}/stdin"
mkdir -p "${HOME}" "${T}/stubs" "${T}/nogit"

# jq is only checked for presence, so a stub keeps the test independent of the machine.
printf '#!/bin/sh\nexit 0\n' >"${T}/stubs/jq"
chmod +x "${T}/stubs/jq"
ln -s "${T}/stubs/jq" "${T}/nogit/jq"
BASH_BIN=$(command -v bash)
GIT_BIN=$(command -v git)
ln -s "${BASH_BIN}" "${T}/nogit/bash"
GOOD_PATH="${T}/stubs:/usr/bin:/bin"

UP="${T}/up stream.git" # the "GitHub" repo
W="${T}/work tree"
git init -q --bare -b main "${UP}"
git init -q -b main "${W}"
git -C "${W}" remote add origin "file://${UP}"
cat >"${W}/install.sh" <<'STUB'
#!/usr/bin/env bash
printf '%s\n' "$*" >"${APEX_REC}"
if read -r -t 1 _; then echo data; else echo none; fi >"${APEX_STDIN}"
STUB
echo base >"${W}/NOTES" # never changes upstream
publish() { # new upstream commit with the given version
  echo "${1}" >"${W}/VERSION"
  git -C "${W}" add -A
  git -C "${W}" commit -qm "${1}"
  git -C "${W}" push -q origin main
}
publish v1
V1=$(git -C "${W}" rev-parse HEAD)

N=0
new_dir() { N=$((N + 1)); DIR="${HOME}/apex dir ${N}"; }
RC=0
snap() { # H: HEAD of DIR, R: what the stub installer recorded (empty when missing)
  H=$(git -C "${DIR}" rev-parse HEAD 2>/dev/null) || H=""
  R=$(cat "${APEX_REC}" 2>/dev/null) || R=""
}
boot() { # args to bootstrap.sh; env: DIR, REPO, BPATH
  rm -f "${APEX_REC}"
  RC=0
  env "APEX_REPO=${REPO}" "APEX_HOME=${DIR}" "PATH=${BPATH}" /bin/bash "${SRC}/bootstrap.sh" "$@" >"${T}/out" 2>&1 || RC=$?
  snap
}
REPO="file://${UP}"
BPATH=${GOOD_PATH}

FAILS=0
check() { # description cmd...
  local d=${1}
  shift
  if "$@"; then echo "PASS  ${d}"; else echo "FAIL  ${d}"; sed 's/^/      /' "${T}/out"; FAILS=$((FAILS + 1)); fi
}
lacks() { ! grep -qF -- "${2}" "${1}"; }
eq() { [[ "${1}" == "${2}" ]]; }
has() { grep -qF -- "${2}" "${1}"; }
ok() { [[ "${RC}" == 0 ]]; }
failed() { [[ "${RC}" != 0 ]]; }

# fresh install
new_dir
boot --solo
check "fresh: exits 0" ok
check "fresh: clones the repo" eq "${H}" "${V1}"
check "fresh: passes args through" eq "${R}" "--solo"

# upstream moves on; dry-run with a checkout must not fetch
publish v2
V2=$(git -C "${W}" rev-parse HEAD)
boot --solo --dry-run
check "dry-run with checkout: exits 0" ok
check "dry-run with checkout: passes flags to install.sh" eq "${R}" "--solo --dry-run"
check "dry-run with checkout: does not fetch" eq "${H}" "${V1}"

# update, with the origin recorded without .git
ln -s "${UP}" "${T}/up stream"
git -C "${DIR}" remote set-url origin "file://${T}/up stream"
boot --solo
check "update: exits 0" ok
check "update: origin without .git is accepted and fast-forwarded" eq "${H}" "${V2}"
check "update: passes args through" eq "${R}" "--solo"
check "update: installer stdin is empty, not the script" has "${APEX_STDIN}" none

# --uninstall and --restore never fetch: they work with the upstream gone
publish v3
mv "${UP}" "${UP}.away"
boot --uninstall
check "offline --uninstall: exits 0" ok
check "offline --uninstall: no fetch" eq "${H}" "${V2}"
check "offline --uninstall: runs the installer" eq "${R}" "--uninstall"
boot --restore
check "offline --restore: exits 0" ok
check "offline --restore: no fetch" eq "${H}" "${V2}"
mv "${UP}.away" "${UP}"

# local uncommitted change to a file upstream does not touch (a fast-forward alone would not stop it)
echo mine >"${DIR}/NOTES"
boot
check "dirty: dies" failed
check "dirty: says why" has "${T}/out" "local changes"
check "dirty: keeps the change" has "${DIR}/NOTES" mine
check "dirty: does not run the installer" test ! -e "${APEX_REC}"
git -C "${DIR}" checkout -q -- NOTES

# local commit makes it diverge
echo local >"${DIR}/extra"
git -C "${DIR}" add extra
git -C "${DIR}" commit -qm local
LOCAL=$(git -C "${DIR}" rev-parse HEAD)
boot
check "diverged: dies" failed
check "diverged: says why" has "${T}/out" "diverged"
check "diverged: keeps the local commit" eq "${H}" "${LOCAL}"

# a plain directory
new_dir
mkdir -p "${DIR}/sub"
echo keep >"${DIR}/sub/file"
snapdir() { (cd "${DIR}" && find . -print | sort) >"${1}"; }
snapdir "${T}/before"
boot
check "unrelated dir: dies" failed
check "unrelated dir: says so" has "${T}/out" "not an Apex checkout"
snapdir "${T}/after"
check "unrelated dir: unchanged" cmp -s "${T}/before" "${T}/after"

# a checkout of another repo
new_dir
git init -q -b main "${DIR}"
git -C "${DIR}" remote add origin "https://example.invalid/other.git"
boot
check "different origin: dies" failed
check "different origin: says so" has "${T}/out" "not a checkout of"
check "different origin: runs nothing" test ! -e "${APEX_REC}"

# a checkout of the right repo, but only as a subfolder of another checkout
git clone -q "${REPO}" "${HOME}/outer"
DIR="${HOME}/outer/sub dir"
mkdir -p "${DIR}"
cp "${W}/install.sh" "${DIR}/install.sh"
boot
check "subfolder of another checkout: dies" failed
check "subfolder of another checkout: says so" has "${T}/out" "not a checkout of"
check "subfolder of another checkout: runs nothing" test ! -e "${APEX_REC}"

# same repo in another form or case: refuse, name both urls, never switch the remote
for o in "git@github.com:vskrch/apex.git" "ssh://git@github.com/vskrch/apex.git" "https://github.com/VSKRCH/Apex"; do
  new_dir
  git init -q -b main "${DIR}"
  git -C "${DIR}" remote add origin "${o}"
  REPO="https://github.com/vskrch/apex.git"
  boot
  REPO="file://${UP}"
  NOW=$(git -C "${DIR}" remote get-url origin)
  check "origin ${o}: dies" failed
  check "origin ${o}: names both urls" has "${T}/out" "${o}"
  check "origin ${o}: tells how to fix it" has "${T}/out" "set APEX_REPO=${o}"
  check "origin ${o}: remote not switched" eq "${NOW}" "${o}"
  # following the hint gets past the origin check (--dry-run: no fetch, so no network)
  cp "${W}/install.sh" "${DIR}/install.sh"
  REPO=${o}
  boot --dry-run
  REPO="file://${UP}"
  check "origin ${o}: the hinted APEX_REPO is accepted" ok
  check "origin ${o}: the hinted APEX_REPO reaches the installer" eq "${R}" "--dry-run"
done

# credentials in urls never reach the output, in errors, the hint or the dry-run
new_dir
git init -q -b main "${DIR}"
git -C "${DIR}" remote add origin "https://user:s3cr3t@github.com/VSKRCH/apex.git"
REPO="https://github.com/vskrch/apex.git"
boot
check "token in origin (same repo): dies" failed
check "token in origin (same repo): hint is printed" has "${T}/out" "set APEX_REPO=https://github.com/VSKRCH/apex.git"
check "token in origin (same repo): no secret in output" lacks "${T}/out" "s3cr3t"
git -C "${DIR}" remote set-url origin "https://tok3n@github.com/VSKRCH/apex.git"
boot
check "token-only origin: hint is printed" has "${T}/out" "set APEX_REPO=https://github.com/VSKRCH/apex.git"
check "token-only origin: no secret in output" lacks "${T}/out" "tok3n"
git -C "${DIR}" remote set-url origin "https://user:s3cr3t@example.invalid/other.git"
boot
check "token in origin (other repo): dies" failed
check "token in origin (other repo): no secret in output" lacks "${T}/out" "s3cr3t"
new_dir
REPO="https://user:s3cr3t@github.com/vskrch/apex.git"
boot --dry-run
check "token in APEX_REPO (dry-run): exits 0" ok
check "token in APEX_REPO (dry-run): names the clone" has "${T}/out" "https://github.com/vskrch/apex.git"
check "token in APEX_REPO (dry-run): no secret in output" lacks "${T}/out" "s3cr3t"
mkdir -p "${DIR}/x"
boot
check "token in APEX_REPO (plain dir): no secret in output" lacks "${T}/out" "s3cr3t"
REPO="file://${UP}"

# bad flags are refused before anything is cloned
new_dir
boot --bogus
check "unknown flag: exit 2" eq "${RC}" 2
check "two modes: no clone yet" test ! -e "${DIR}"
boot --solo --uninstall
check "two modes: exit 2" eq "${RC}" 2
check "two modes: no clone" test ! -e "${DIR}"

# dry-run with nothing cloned yet
new_dir
boot --dry-run
check "dry-run without checkout: exits 0" ok
check "dry-run without checkout: says what it would clone" has "${T}/out" "git clone --depth 1 --branch main ${REPO} ${DIR}"
check "dry-run without checkout: clones nothing" test ! -e "${DIR}"
check "dry-run without checkout: runs no installer" test ! -e "${APEX_REC}"

# --uninstall and --restore with no checkout must not clone: the real install lives elsewhere
A="${T}/checkout a"
mkdir -p "${A}/skills/apex"
cat >"${A}/install.sh" <<'STUB'
#!/usr/bin/env bash
mkdir -p "${HOME}/.agents/skills"
ln -s "$(cd "$(dirname "$0")" && pwd -P)/skills/apex" "${HOME}/.agents/skills/apex"
STUB
bash "${A}/install.sh"
LINK="${HOME}/.agents/skills/apex"
for m in --uninstall --restore; do
  new_dir
  boot "${m}"
  check "${m} without a checkout: exits 1" eq "${RC}" 1
  check "${m} without a checkout: says what to do" has "${T}/out" "no checkout at ${DIR}; run install.sh --uninstall (or --restore) from the checkout you installed from, or set APEX_HOME to it"
  check "${m} without a checkout: clones nothing" test ! -e "${DIR}"
  check "${m} without a checkout: runs no installer" test ! -e "${APEX_REC}"
  check "${m} without a checkout: the installed link survives" test "${LINK}" -ef "${A}/skills/apex"
done

# missing tools
new_dir
BPATH="${T}/nogit"
boot --dry-run
check "no git: dies" failed
check "no git: says so" has "${T}/out" "git is required"
check "no git: changes nothing" test ! -e "${DIR}"
mkdir -p "${T}/nojq"
ln -s "${GIT_BIN}" "${T}/nojq/git"
ln -s "${BASH_BIN}" "${T}/nojq/bash"
BPATH="${T}/nojq"
boot --solo
check "no jq with --solo: dies" failed
check "no jq with --solo: says so" has "${T}/out" "jq is required"
check "no jq with --solo: changes nothing" test ! -e "${DIR}"
BPATH=${GOOD_PATH}

# piped from curl: script on a real pipe, with bytes left behind it that a child could swallow
new_dir
rm -f "${APEX_REC}"
RC=0
(cat "${SRC}/bootstrap.sh"; echo leftover) | env "APEX_REPO=${REPO}" "APEX_HOME=${DIR}" "PATH=${BPATH}" bash -s -- --solo >"${T}/out" 2>&1 || RC=$?
snap
UPH=$(git -C "${W}" rev-parse HEAD)
check "piped: exits 0" ok
check "piped: clones" eq "${H}" "${UPH}"
check "piped: passes args through" eq "${R}" "--solo"
check "piped: installer does not see the rest of the pipe" has "${APEX_STDIN}" none

# a download cut anywhere runs nothing: no clone, no installer
new_dir
WHOLE=$(cat "${SRC}/bootstrap.sh")
LEN=$(wc -c <"${SRC}/bootstrap.sh")
BAD_CUTS=""
for ((n = 1; n < LEN; n++)); do
  CUT=$(head -c "${n}" "${SRC}/bootstrap.sh")
  # a cut that only loses trailing newlines is the whole script
  if [[ "${CUT}" == "${WHOLE}" ]]; then continue; fi
  rm -f "${APEX_REC}"
  head -c "${n}" "${SRC}/bootstrap.sh" | env "APEX_REPO=${REPO}" "APEX_HOME=${DIR}" "PATH=${BPATH}" /bin/bash >/dev/null 2>&1 || true
  if [[ -e "${APEX_REC}" || -e "${DIR}" ]]; then BAD_CUTS="${BAD_CUTS} ${n}"; rm -rf "${DIR}"; fi
done
echo "${BAD_CUTS}" >"${T}/out"
check "truncated downloads run nothing (bad cuts: ${BAD_CUTS:-none})" eq "${BAD_CUTS}" ""


if [[ "${FAILS}" == 0 ]]; then echo "ALL PASS"; else echo "${FAILS} FAILED"; exit 1; fi
