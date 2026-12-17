#!/usr/bin/env bash
# Run the Apex eval with any coding CLI. See README.md for the EVAL_* contract.
set -euo pipefail

usage() {
  cat >&2 <<'USAGE'
usage: run.sh --agent '<shell command>' --condition with|without --out <dir>
              [--probe <name>|all] [--inject install|prompt|inline] [--repeat N] [--timeout SECS]
              [--work <dir>]   (sandboxes and homes; default: a fresh temp dir outside --out)
The agent command runs with bash -c and sees EVAL_DIR, EVAL_PROMPT_FILE, EVAL_PROMPT, EVAL_HOME, EVAL_REPLY.
USAGE
  exit 2
}
die() {
  echo "run.sh: $*" >&2
  exit 2
}

HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)
REPO=$(cd "${HERE}/../.." && pwd -P)

agent="" condition="" probe=all inject=install out="" repeat=1 timeout=1200 work_root=""
while [[ "$#" -gt 0 ]]; do
  [[ "$#" -ge 2 ]] || usage
  case "${1}" in
    --agent) agent=${2} ;;
    --condition) condition=${2} ;;
    --probe) probe=${2} ;;
    --inject) inject=${2} ;;
    --out) out=${2} ;;
    --repeat) repeat=${2} ;;
    --timeout) timeout=${2} ;;
    --work) work_root=${2} ;;
    *) usage ;;
  esac
  shift 2
done

[[ -n "${agent}" && -n "${condition}" && -n "${out}" ]] || usage
case "${condition}" in with | without) ;; *) die "--condition must be with or without" ;; esac
case "${inject}" in install | prompt | inline) ;; *) die "--inject must be install, prompt or inline" ;; esac
[[ "${repeat}" =~ ^[1-9][0-9]*$ ]] || die "--repeat must be a positive integer"
[[ "${timeout}" =~ ^[1-9][0-9]*$ ]] || die "--timeout must be a positive integer"

if [[ "${probe}" == all ]]; then
  probes=()
  for d in "${HERE}"/probes/*/; do probes+=("$(basename "${d}")"); done
else
  [[ -d "${HERE}/probes/${probe}" && "${probe}" != */* ]] || die "no such probe: ${probe}"
  probes=("${probe}")
fi

if [[ "${condition}" == with && "${inject}" == inline && ! -f "${REPO}/dist/apex.md" ]]; then
  die "--inject inline needs ${REPO}/dist/apex.md, which does not exist yet"
fi

mkdir -p "${out}"
out=$(cd "${out}" && pwd -P)
# Sandboxes and homes live outside <out>, so listing upward from the sandbox never reveals probe or arm names.
if [[ -z "${work_root}" ]]; then
  work_root=$(mktemp -d "${TMPDIR:-/tmp}/work.XXXXXX")
else
  mkdir -p "${work_root}"
fi
work_root=$(cd "${work_root}" && pwd -P)

# Refuse to overwrite earlier runs.
for p in "${probes[@]}"; do
  for ((i = 1; i <= repeat; i++)); do
    [[ ! -e "${out}/${p}/${condition}-${i}" ]] || die "run directory exists: ${out}/${p}/${condition}-${i}"
  done
done

results="${out}/results.tsv"
if [[ ! -f "${results}" ]]; then
  printf 'probe\tcondition\trep\tcheck_rc\tagent_rc\tseconds\ttimed_out\n' >"${results}"
fi

# Runs the command in its own process group, kills the whole group on timeout, and writes
# "rc timed seconds" to the status file. Leftover group members are killed after a normal exit too.
# Meant to run in the background (exec: $! is the perl pid), so run.sh can forward TERM and INT to it.
supervise() {
  exec perl -MPOSIX=:sys_wait_h -MTime::HiRes=time,sleep -e '
    my ($secs, $status_file, @cmd) = @ARGV;
    my $start = time;
    my $pid = fork();
    die "fork: $!" unless defined $pid;
    if (!$pid) { setpgrp(0, 0); chdir($ENV{EVAL_DIR}) or die "chdir: $!"; open(STDIN, "<", "/dev/null"); exec @cmd or die "exec: $!"; }
    # TERM or INT to the supervisor stops the agent group too, and no status is written.
    $SIG{TERM} = $SIG{INT} = sub { kill "TERM", -$pid; sleep 2; kill "KILL", -$pid; waitpid($pid, 0); exit 143; };
    my ($timed, $rc, $elapsed) = (0, 0, 0);
    while (1) {
      my $r = waitpid($pid, WNOHANG);
      if ($r == $pid) { $rc = ($? & 127) ? 128 + ($? & 127) : $? >> 8; $elapsed = time - $start; last; }
      if (time - $start >= $secs) {
        $timed = 1; $elapsed = time - $start;
        kill "TERM", -$pid; sleep 2; kill "KILL", -$pid;
        waitpid($pid, 0); $rc = 124; last;
      }
      sleep 0.2;
    }
    kill "KILL", -$pid;
    open(my $fh, ">", $status_file) or die "status: $!";
    printf $fh "%d %d %.1f\n", $rc, $timed, $elapsed;
    close $fh;
  ' -- "${timeout}" "$@"
}

# A stop request reaches the supervisor (and through it the agent's process group); no results row is written.
sup=""
on_signal() {
  if [[ -n "${sup}" ]]; then
    kill -TERM "${sup}" 2>/dev/null || true
    wait "${sup}" 2>/dev/null || true
  fi
  exit 143
}
trap on_signal TERM INT

for p in "${probes[@]}"; do
  for ((i = 1; i <= repeat; i++)); do
    run="${out}/${p}/${condition}-${i}"
    mkdir -p "${run}"
    # The agent sees only a neutral directory: nothing in its paths names the probe or the arm.
    work="${work_root}/$(od -An -N6 -tx1 /dev/urandom | tr -d ' \n')"
    mkdir -p "${work}"
    work=$(cd "${work}" && pwd -P)
    sandbox="${work}/sandbox"
    home="${work}/home"
    bash "${HERE}/setup.sh" "${p}" "${sandbox}" >"${run}/setup.txt"
    # Same empty tool homes in both arms, so install.sh has somewhere to put Apex and they differ only by Apex.
    mkdir -p "${home}"
    ln -s "${sandbox}" "${run}/sandbox"
    ln -s "${home}" "${run}/home"
    printf 'sandbox=%s\nhome=%s\n' "${sandbox}" "${home}" >"${run}/paths"
    for t in .codex .claude .config/opencode .gemini .kiro .cursor; do mkdir -p "${home}/${t}"; done

    prompt="Work only in ${sandbox}."$'\n\n'"$(cat "${HERE}/probes/${p}/task.md")"
    if [[ "${condition}" == with ]]; then
      case "${inject}" in
        install)
          if ! HOME="${home}" bash "${REPO}/install.sh" >"${run}/install.txt" 2>&1; then
            echo "run.sh: install.sh failed, see ${run}/install.txt" >&2
            exit 1
          fi
          ;;
        prompt) prompt="Read and follow ${REPO}/skills/apex/SKILL.md before you start."$'\n\n'"${prompt}" ;;
        inline) prompt="$(cat "${REPO}/dist/apex.md")"$'\n---\n'"${prompt}" ;;
        *) ;;
      esac
    fi
    printf '%s\n' "${prompt}" >"${work}/prompt.md"
    : >"${work}/reply.md"

    echo "run: ${p} ${condition}-${i}" >&2
    export EVAL_DIR="${sandbox}" EVAL_PROMPT_FILE="${work}/prompt.md" EVAL_PROMPT="${prompt}"
    export EVAL_HOME="${home}" EVAL_REPLY="${work}/reply.md"
    supervise "${run}/status" bash -c "${agent}" >"${run}/stdout.txt" 2>"${run}/stderr.txt" &
    sup=$!
    wait "${sup}" || true
    sup=""
    [[ -f "${run}/status" ]] || exit 143
    read -r agent_rc timed seconds <"${run}/status"
    cp "${work}/prompt.md" "${run}/prompt.md"
    if [[ -s "${work}/reply.md" ]]; then cp "${work}/reply.md" "${run}/reply.md"; else cp "${run}/stdout.txt" "${run}/reply.md"; fi

    check_rc=0
    bash "${HERE}/probes/${p}/check.sh" "${sandbox}" >"${run}/check.txt" 2>&1 || check_rc=$?
    printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "${p}" "${condition}" "${i}" "${check_rc}" "${agent_rc}" \
      "${seconds}" "${timed}" >>"${results}"
  done
done
