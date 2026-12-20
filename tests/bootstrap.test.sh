#!/usr/bin/env bash
# Self-contained test of bootstrap.sh: throwaway HOME, local bare repo as origin, no network.
# Every path contains a space on purpose.
set -euo pipefail

SRC=$(cd "$(dirname "${0}")/.." && pwd -P)
T=$(mktemp -d)
T=$(cd "${T}" && pwd -P)
trap 'rm -rf "${T}"' EXIT
export HOME="${T}/ho me"
export XDG_DATA_HOME="${HOME}/.local/share"
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
unset APEX_REF
export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@t GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@t
export APEX_REC="${T}/rec" APEX_STDIN="${T}/stdin"
mkdir -p "${HOME}" "${T}/nogit"

BASH_BIN=$(command -v bash)
ln -s "${BASH_BIN}" "${T}/nogit/bash"
GOOD_PATH="/usr/bin:/bin"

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
boot --pointer --copy
check "fresh: exits 0" ok
check "fresh: clones the repo" eq "${H}" "${V1}"
check "fresh: passes args through" eq "${R}" "--pointer --copy"

# upstream moves on; dry-run with a checkout must not fetch
publish v2
V2=$(git -C "${W}" rev-parse HEAD)
boot --pointer --dry-run
check "dry-run with checkout: exits 0" ok
check "dry-run with checkout: passes flags to install.sh" eq "${R}" "--pointer --dry-run"
check "dry-run with checkout: does not fetch" eq "${H}" "${V1}"

# update, with the origin recorded without .git
ln -s "${UP}" "${T}/up stream"
git -C "${DIR}" remote set-url origin "file://${T}/up stream"
boot --pointer
check "update: exits 0" ok
check "update: origin without .git is accepted and fast-forwarded" eq "${H}" "${V2}"
check "update: passes args through" eq "${R}" "--pointer"
check "update: installer stdin is empty, not the script" has "${APEX_STDIN}" none

# --uninstall never fetches: works with the upstream gone
publish v3
mv "${UP}" "${UP}.away"
boot --uninstall --purge
check "offline --uninstall: exits 0" ok
check "offline --uninstall: no fetch" eq "${H}" "${V2}"
check "offline --uninstall: runs the installer" eq "${R}" "--uninstall --purge"
mv "${UP}.away" "${UP}"

# A fresh pin must select the exact older commit, even after main advances.
updated=${DIR}
new_dir
APEX_REF="${V1}" boot --pointer
check "pin: fresh checkout runs the requested commit" eq "${H}" "${V1}"
check "pin: installer ran" eq "${R}" "--pointer"
APEX_REF="${V2}" boot --pointer
check "pin: upgrade succeeds" ok
check "pin: upgrade runs installer" eq "${R}" "--pointer"
check "pin: fast-forward to another commit" eq "${H}" "${V2}"
APEX_REF="${V1}" boot --dry-run
check "pin: mismatched preview runs nothing" test ! -e "${APEX_REC}"
APEX_REF="${V1}" boot
check "pin: refuses a downgrade" failed
check "pin: keeps newer checkout" eq "${H}" "${V2}"
DIR=${updated}

# local uncommitted change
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
check "unknown flag: no clone yet" test ! -e "${DIR}"
boot --purge
check "--purge without --uninstall: exit 2" eq "${RC}" 2
check "--purge without --uninstall: no clone" test ! -e "${DIR}"
boot --repo
check "--repo without path: exit 2" eq "${RC}" 2
check "--repo without path: no clone" test ! -e "${DIR}"
boot --repo=
check "empty --repo: exit 2 before cloning" eq "${RC}" 2
check "empty --repo: no clone" test ! -e "${DIR}"

# --help exits 0 without cloning
new_dir
boot --help
check "--help: exits 0" ok
check "--help: no clone" test ! -e "${DIR}"

# dry-run with nothing cloned yet
new_dir
boot --dry-run
check "dry-run without checkout: exits 0" ok
check "dry-run without checkout: says what it would clone" has "${T}/out" "git clone --depth 1 --branch main ${REPO} ${DIR}"
check "dry-run without checkout: clones nothing" test ! -e "${DIR}"
check "dry-run without checkout: runs no installer" test ! -e "${APEX_REC}"

# --uninstall with no checkout must not clone
new_dir
boot --uninstall
check "--uninstall without a checkout: exits 1" eq "${RC}" 1
check "--uninstall without a checkout: says what to do" has "${T}/out" "no checkout at ${DIR}"
check "--uninstall without a checkout: clones nothing" test ! -e "${DIR}"
check "--uninstall without a checkout: runs no installer" test ! -e "${APEX_REC}"

# An index flag can hide local changes from status.
new_dir
mkdir -p "${W}/skills/apex/scripts"
echo original >"${W}/skills/apex/scripts/apex"
publish checker
git clone -q "${REPO}" "${DIR}"
git -C "${DIR}" update-index --assume-unchanged skills/apex/scripts/apex
echo edited >"${DIR}/skills/apex/scripts/apex"
APEX_REF=$(git -C "${W}" rev-parse HEAD) boot --pointer
check "pin: refuses a hidden checker change" failed
check "pin: modified package never runs" test ! -e "${APEX_REC}"

# A matching HEAD alone does not authenticate an ignored installer.
new_dir
git -C "${W}" rm -q install.sh
echo install.sh >"${W}/.gitignore"
publish no-installer
git clone -q "${REPO}" "${DIR}"
git -C "${W}" show "${V1}:install.sh" >"${DIR}/install.sh"
APEX_REF=$(git -C "${W}" rev-parse HEAD) boot --pointer
check "pin: refuses an ignored installer" failed
check "pin: ignored installer never runs" test ! -e "${APEX_REC}"

# missing git
new_dir
BPATH="${T}/nogit"
boot --dry-run
check "no git: dies" failed
check "no git: says so" has "${T}/out" "git is required"
check "no git: changes nothing" test ! -e "${DIR}"

echo "bootstrap.test.sh: ${FAILS} failure(s)"
[ "${FAILS}" -eq 0 ]
