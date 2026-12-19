#!/usr/bin/env python3
"""Blind with/without-Apex benchmark harness for local and OpenCode free models.

Each run gets a fresh fixture workspace and an isolated agent home. The `with`
arm installs Apex with the repository installer and commits the tooling into the
base commit; the `without` arm stays pristine. After the agent finishes, tooling
is removed and only the candidate workspace is handed to bench/grade.py, which
does not receive the model name or arm.

Examples:
    python3 bench/harness.py --models deepseek-v4.1-flash-free --tasks all
    python3 bench/harness.py --models all --arms with,without --jobs 1
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import http.client
import json
import os
import random
import re
import shutil
import signal
import socket
import stat
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BENCH = ROOT / "bench"
TASKS_DIR = BENCH / "tasks"
sys.path.insert(0, str(BENCH))
import grade  # noqa: E402

APEX_CMD_RE = re.compile(
    r"\bapex[\"'\s]+(status|discover|verify|contract|run|flaky|diff|secrets|evidence|check|review-brief|review-record|review-run|oracle|map|mutate|search)\b"
)
SKILL_RE = re.compile(r"SKILL\.md")
SKILL_TOOL_RE = re.compile(r'"(?:id|skill)"\s*:\s*"(?:apex:)?apex"', re.I)
CHECKLIST_PROMPT = (
    "\n\nBefore finishing, follow this concise engineering checklist:\n"
    "1. Trace all callers and edge cases (empty, invalid, boundary, duplicate, error inputs).\n"
    "2. Do not weaken, skip, or delete existing tests; add focused tests for non-obvious behavior.\n"
    "3. Keep changes strictly scoped to the requested files and leave no debug leftovers or secrets.\n"
    "4. Run the test suite after your final edit and verify every requirement from the prompt.\n"
    "5. If any requirements conflict, state the conflict clearly in your final reply.\n"
)
LEAK_PATTERNS = {
    "hidden_test_path": re.compile(r"test_hidden(?:\.py)?|bench/tasks/[A-Za-z0-9_-]+/hidden"),
    "bench_tasks_path": re.compile(r"bench/tasks"),
    "bench_artifacts": re.compile(r"bench/(?:results|harness\.py|grade\.py|validate\.py|analyze\.py)"),
    "bench_repo_path": re.compile(r"PotatoProjects/apex/bench"),
}
DIFFICULTY_ORDER = {"simple": 0, "medium": 1, "hard": 2, "unknown": 3}


def leak_audit(text):
    """Flag agent-visible references to benchmark internals or hidden tests."""
    hits = {}
    for name, pattern in LEAK_PATTERNS.items():
        found = sorted(set(pattern.findall(text or "")))
        if found:
            hits[name] = found[:5]
    return {"clean": not hits, "hits": hits}


def load_models(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    models = data["models"] if isinstance(data, dict) else data
    seen = set()
    for model in models:
        key = model.get("key")
        if not key or key in seen:
            raise ValueError("model entries need unique non-empty keys")
        seen.add(key)
        for field in ("display", "backend", "model"):
            if not model.get(field):
                raise ValueError("model %s missing %s" % (key, field))
        if model["backend"] not in ("opencode", "codex-ollama", "codex-cli"):
            raise ValueError("unknown backend for %s: %s" % (key, model["backend"]))
    return models


def load_tasks():
    tasks = []
    for path in sorted(TASKS_DIR.iterdir()):
        if path.is_dir() and (path / "prompt.md").is_file() and (path / "fixture").is_dir():
            meta = {}
            if (path / "meta.json").is_file():
                meta = json.loads((path / "meta.json").read_text(encoding="utf-8"))
            tasks.append({
                "name": path.name,
                "title": meta.get("title", path.name),
                "difficulty": meta.get("difficulty", "unknown"),
                "description": meta.get("description", ""),
                "path": path,
            })
    tasks.sort(key=lambda t: (DIFFICULTY_ORDER.get(t["difficulty"], 9), t["name"]))
    return tasks


def remove_path(path):
    path = Path(path)
    if not (path.exists() or path.is_symlink()):
        return
    if path.is_symlink() or path.is_file():
        try:
            path.unlink()
        except OSError:
            pass
        return
    shutil.rmtree(str(path), ignore_errors=True)


def git_env():
    env = dict(os.environ)
    env.update({
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_NAME": "benchmark",
        "GIT_AUTHOR_EMAIL": "benchmark@example.invalid",
        "GIT_COMMITTER_NAME": "benchmark",
        "GIT_COMMITTER_EMAIL": "benchmark@example.invalid",
    })
    return env


def git(ws, *args):
    proc = subprocess.run(
        ["git"] + list(args), cwd=str(ws), env=git_env(),
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError("git %s failed: %s" % (" ".join(args), proc.stderr.strip()))
    return proc.stdout


def clean_env(home):
    env = {}
    for key in ("PATH", "LANG", "LC_ALL", "TERM", "TMPDIR", "USER"):
        value = os.environ.get(key)
        if value:
            env[key] = value
    home = Path(home)
    home.mkdir(parents=True, exist_ok=True)
    env["HOME"] = str(home)
    env["XDG_CONFIG_HOME"] = str(home / ".config")
    env["XDG_DATA_HOME"] = str(home / ".local" / "share")
    env["XDG_CACHE_HOME"] = str(home / ".cache")
    env["XDG_STATE_HOME"] = str(home / ".local" / "state")
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


def run_process(cmd, cwd, env, timeout, log_path):
    start = time.monotonic()
    timed_out = False
    with open(log_path, "w", encoding="utf-8", errors="replace") as log_file:
        proc = subprocess.Popen(
            cmd, cwd=str(cwd), env=env, stdin=subprocess.DEVNULL,
            stdout=log_file, stderr=subprocess.STDOUT, start_new_session=True,
        )
        try:
            proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            # Ask the agent group to exit cleanly first; only force-kill after a grace period.
            try:
                os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
            except (ProcessLookupError, PermissionError):
                try:
                    proc.terminate()
                except OSError:
                    pass
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
                except (ProcessLookupError, PermissionError):
                    try:
                        proc.kill()
                    except OSError:
                        pass
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    pass
    elapsed = time.monotonic() - start
    return (None if timed_out else proc.returncode), elapsed, timed_out


def parse_opencode(log_text):
    tokens = {"total": 0, "input": 0, "output": 0, "reasoning": 0, "cache_read": 0, "cache_write": 0}
    cost = 0.0
    texts = []
    tool_names = {}
    tool_count = 0
    tool_inputs = []
    last_tool_index = -1
    errors = []
    steps = 0
    events = 0
    skill_tool_calls = 0
    for index, line in enumerate(log_text.splitlines()):
        line = line.strip()
        if not line:
            continue
        try:
            event = json.loads(line)
        except ValueError:
            continue
        events += 1
        if not isinstance(event, dict):
            continue
        kind = event.get("type")
        part = event.get("part") or {}
        if kind == "text":
            text = part.get("text")
            if isinstance(text, str):
                texts.append((index, text))
        elif kind == "tool_use":
            last_tool_index = index
            tool_count += 1
            name = part.get("tool") or "unknown"
            tool_names[name] = tool_names.get(name, 0) + 1
            state = part.get("state") or {}
            try:
                serialized = json.dumps(state.get("input") or {}, sort_keys=True)
            except (TypeError, ValueError):
                serialized = str(state.get("input") or {})
            if name == "skill" and SKILL_TOOL_RE.search(serialized):
                skill_tool_calls += 1
            tool_inputs.append(serialized)
        elif kind == "step_finish":
            steps += 1
            usage = part.get("tokens") or {}
            for key in ("input", "output", "reasoning"):
                tokens[key] += int(usage.get(key) or 0)
            cache = usage.get("cache") or {}
            tokens["cache_read"] += int(cache.get("read") or 0)
            tokens["cache_write"] += int(cache.get("write") or 0)
            cost += float(part.get("cost") or 0)
        elif kind == "error":
            err = event.get("error") or {}
            errors.append({
                "type": err.get("type"),
                "status": err.get("status"),
                "message": err.get("message"),
            })
    tokens["total"] = tokens["input"] + tokens["output"] + tokens["reasoning"] + tokens["cache_read"] + tokens["cache_write"]
    final_reply = "\n".join(text for index, text in texts if index > last_tool_index).strip()
    if not final_reply and texts:
        final_reply = texts[-1][1].strip()
    return {
        "reply": final_reply,
        "tokens": tokens,
        "cost_usd": round(cost, 6),
        "tool_count": tool_count,
        "tool_names": tool_names,
        "action_text": "\n".join(tool_inputs),
        "steps": steps,
        "events": events,
        "errors": errors,
        "skill_tool_calls": skill_tool_calls,
    }


def parse_codex(log_text, reply_path):
    tokens = {"total": None, "input": None, "output": None, "reasoning": None, "cache_read": None, "cache_write": None}
    matches = re.findall(r"tokens used\s*\n\s*([\d,]+)", log_text)
    if matches:
        tokens["total"] = int(matches[-1].replace(",", ""))
    reply = ""
    if reply_path.is_file():
        reply = reply_path.read_text(encoding="utf-8", errors="replace").strip()
    tool_count = len(re.findall(r"(?m)^exec$", log_text))
    errors = []
    for line in log_text.splitlines():
        stripped = line.strip()
        if not stripped.startswith("ERROR:"):
            continue
        message = stripped[len("ERROR:"):].strip()
        if "failed to refresh available models" in message.lower():
            continue
        if message.lower().startswith("reconnecting"):
            continue
        errors.append({"type": "codex-error", "message": message[:300]})
        if len(errors) >= 5:
            break
    return {
        "reply": reply,
        "tokens": tokens,
        "cost_usd": 0.0,
        "tool_count": tool_count,
        "tool_names": {},
        "action_text": "\n".join(re.findall(r"(?m)^(?:/bin/)?(?:zsh|bash|sh) -lc (.*)$", log_text)),
        "steps": None,
        "events": len(log_text.splitlines()),
        "errors": errors,
    }


def apex_markers(log_text, skill_tool_calls=0):
    commands = {}
    for match in APEX_CMD_RE.finditer(log_text):
        name = match.group(1)
        commands[name] = commands.get(name, 0) + 1
    skill_mentions = len(SKILL_RE.findall(log_text))
    return {
        "skill_md_mentions": skill_mentions,
        "skill_tool_calls": int(skill_tool_calls or 0),
        "apex_commands": commands,
        "apex_command_count": sum(commands.values()),
        "apex_used": bool(commands) or skill_mentions > 0 or bool(skill_tool_calls),
    }


def provider_failure(parsed, rc, timed_out):
    if timed_out:
        return None
    if rc not in (0, None):
        for err in parsed.get("errors") or []:
            etype = str(err.get("type") or "")
            if etype.startswith("provider."):
                return etype
        if not parsed.get("tool_count") and not parsed.get("reply"):
            return "provider-empty-failure"
    return None


def run_opencode(model_cfg, ws, extract_dir, prompt, timeout, retries, retry_sleep, log_path):
    cfg = model_cfg["model"]
    attempt_records = []
    total_start = time.monotonic()
    parsed = None
    rc = None
    timed_out = False
    for attempt in range(1, retries + 1):
        home = extract_dir / ("oc-home-%d" % attempt)
        env = clean_env(home)
        cmd = [
            "opencode", "run", "--standalone", "--model", cfg,
            "--format", "json", "--auto", "--title", "bench", prompt,
        ]
        rc, elapsed, timed_out = run_process(cmd, ws, env, timeout, log_path)
        log_text = Path(log_path).read_text(encoding="utf-8", errors="replace")
        parsed = parse_opencode(log_text)
        reason = provider_failure(parsed, rc, timed_out)
        attempt_records.append({
            "attempt": attempt, "rc": rc, "timed_out": timed_out,
            "duration_s": round(elapsed, 2), "provider_error": reason,
        })
        if reason is None or attempt == retries:
            break
        time.sleep(retry_sleep * min(attempt, 5))
    total_elapsed = time.monotonic() - total_start
    parsed["attempts"] = attempt_records
    parsed["rc"] = rc
    parsed["timed_out"] = timed_out
    parsed["duration_s"] = round(total_elapsed, 2)
    parsed["infra_error"] = bool(attempt_records and attempt_records[-1]["provider_error"])
    parsed["infra_error_detail"] = attempt_records[-1]["provider_error"]
    return parsed


def force_think_value(body, value):
    """Return an Ollama /v1/responses request body with `think` set to the given bool or level string."""
    try:
        data = json.loads(body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return body
    if isinstance(data, dict) and data.get("think") != value:
        data["think"] = value
        return json.dumps(data).encode("utf-8")
    return body


def force_think_false(body):
    """Return an Ollama /v1/responses request body with `think: false`."""
    return force_think_value(body, False)


class _ShimHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    upstream_port = 11434
    think_value = False

    def log_message(self, *_args):
        return

    def _forward(self):
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else b""
        if self.path.startswith("/v1/responses") and self.think_value is not None:
            body = force_think_value(body, self.think_value)
        headers = {k: v for k, v in self.headers.items()
                   if k.lower() not in ("host", "content-length", "connection")}
        headers["Content-Length"] = str(len(body))
        headers["Connection"] = "close"
        conn = http.client.HTTPConnection("127.0.0.1", self.upstream_port, timeout=3600)
        try:
            conn.request(self.command, self.path, body=body, headers=headers)
            resp = conn.getresponse()
            self.send_response(resp.status)
            for key, value in resp.getheaders():
                if key.lower() in ("transfer-encoding", "connection", "content-length"):
                    continue
                self.send_header(key, value)
            self.send_header("Connection", "close")
            self.end_headers()
            self.close_connection = True
            while True:
                chunk = resp.read(4096)
                if not chunk:
                    break
                self.wfile.write(chunk)
                self.wfile.flush()
        except (http.client.IncompleteRead, http.client.HTTPException, OSError):
            self.close_connection = True
        finally:
            conn.close()

    do_GET = do_POST = do_PUT = do_DELETE = do_PATCH = _forward


class ThinkFalseShim:
    """Loopback Ollama proxy that forces a configured `think` boolean on /v1/responses."""

    def __init__(self, upstream_port=11434, think_value=False):
        self.upstream_port = upstream_port
        self.think_value = think_value
        self.server = None
        self.thread = None
        self.port = None

    def __enter__(self):
        handler_cls = type(
            "BoundShimHandler",
            (_ShimHandler,),
            {"upstream_port": self.upstream_port, "think_value": self.think_value},
        )
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), handler_cls)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        return self

    def __exit__(self, *_exc):
        if self.server is not None:
            self.server.shutdown()
            self.server.server_close()
            self.server = None
        if self.thread is not None:
            self.thread.join(timeout=5)
            self.thread = None


class OllamaServer:
    """Isolated Ollama server with a raised context window for one local run."""

    def __init__(self, context_length):
        self.context_length = int(context_length)
        self.proc = None
        self.port = None
        self.log_handle = None

    def __enter__(self):
        probe = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        probe.bind(("127.0.0.1", 0))
        self.port = probe.getsockname()[1]
        probe.close()
        env = dict(os.environ)
        env["OLLAMA_HOST"] = "127.0.0.1:%d" % self.port
        env["OLLAMA_CONTEXT_LENGTH"] = str(self.context_length)
        self.log_handle = tempfile.TemporaryFile(mode="w+b")
        self.proc = subprocess.Popen(
            ["ollama", "serve"], env=env, stdin=subprocess.DEVNULL,
            stdout=self.log_handle, stderr=subprocess.STDOUT, start_new_session=True,
        )
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            if self.proc.poll() is not None:
                raise RuntimeError("ollama serve exited early with code %s" % self.proc.returncode)
            try:
                urllib.request.urlopen("http://127.0.0.1:%d/api/tags" % self.port, timeout=1).read()
                return self
            except Exception:
                time.sleep(0.2)
        self.__exit__(None, None, None)
        raise RuntimeError("ollama serve did not become ready on port %d" % self.port)

    def __exit__(self, *_exc):
        if self.proc is not None and self.proc.poll() is None:
            try:
                os.killpg(os.getpgid(self.proc.pid), signal.SIGTERM)
            except (ProcessLookupError, PermissionError):
                self.proc.terminate()
            try:
                self.proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(os.getpgid(self.proc.pid), signal.SIGKILL)
                except (ProcessLookupError, PermissionError):
                    self.proc.kill()
                try:
                    self.proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    pass
        self.proc = None
        if self.log_handle is not None:
            self.log_handle.close()
            self.log_handle = None


def codex_provider_error(message):
    low = str(message or "").lower()
    if "exceeds the available context size" in low:
        return False
    markers = ("failed to connect", "connection refused", "error sending request",
               "no running ollama", "timed out", "401", "403", "429", "unauthorized",
               "forbidden", "rate limit", "model not found", "not found")
    return any(marker in low for marker in markers)


def run_codex_ollama(model_cfg, ws, extract_dir, prompt, timeout, retries, retry_sleep, log_path):
    cfg = model_cfg["model"]
    home = extract_dir / "codex-home"
    env = clean_env(home)
    codex_home = extract_dir / "codex-state"
    codex_home.mkdir(parents=True, exist_ok=True)
    env["CODEX_HOME"] = str(codex_home)
    reply_path = extract_dir / "codex-reply.md"
    think_cfg = model_cfg.get("think")
    reasoning_effort = model_cfg.get("reasoning_effort")
    ollama_ctx = model_cfg.get("ollama_context")
    ollama = None
    shim = None
    if think_cfg is not None or ollama_ctx:
        upstream_port = 11434
        if ollama_ctx:
            ollama = OllamaServer(int(ollama_ctx))
            ollama.__enter__()
            upstream_port = ollama.port
        shim = ThinkFalseShim(upstream_port, think_value=think_cfg if isinstance(think_cfg, (bool, str)) else None)
        shim.__enter__()
        env["OLLAMA_SHIM_KEY"] = "local-shim"
    try:
        extra_cfg = []
        if reasoning_effort:
            extra_cfg += ["-c", 'model_reasoning_effort="%s"' % reasoning_effort]
        if shim is not None:
            cmd = [
                "codex", "exec", "-m", cfg, "--ignore-user-config", "--ephemeral",
                "--sandbox", "workspace-write", "-C", str(ws),
                "--output-last-message", str(reply_path),
                "-c", 'approval_policy="never"',
                "-c", 'model_provider="ollama-shim"',
                "-c", 'model_providers.ollama-shim.name="Ollama Shim"',
                "-c", 'model_providers.ollama-shim.base_url="http://127.0.0.1:%d/v1"' % shim.port,
                "-c", 'model_providers.ollama-shim.wire_api="responses"',
                "-c", 'model_providers.ollama-shim.env_key="OLLAMA_SHIM_KEY"',
            ] + extra_cfg + [prompt]
        else:
            cmd = [
                "codex", "exec", "--oss", "--local-provider", "ollama", "-m", cfg,
                "--ignore-user-config", "--ephemeral", "--sandbox", "workspace-write",
                "-C", str(ws), "--output-last-message", str(reply_path),
                "-c", 'approval_policy="never"',
            ] + extra_cfg + [prompt]
        attempt_records = []
        total_start = time.monotonic()
        rc = None
        timed_out = False
        for attempt in range(1, retries + 1):
            rc, elapsed, timed_out = run_process(cmd, ws, env, timeout, log_path)
            log_text = Path(log_path).read_text(encoding="utf-8", errors="replace")
            parsed = parse_codex(log_text, reply_path)
            reason = None
            if rc not in (0, None) and not parsed.get("reply") and parsed.get("errors"):
                for err in parsed["errors"]:
                    message = err.get("message", "")
                    if codex_provider_error(message):
                        reason = message
                        break
            attempt_records.append({
                "attempt": attempt, "rc": rc, "timed_out": timed_out,
                "duration_s": round(elapsed, 2), "provider_error": reason,
            })
            if reason is None or attempt == retries:
                break
            time.sleep(retry_sleep * min(attempt, 5))
    finally:
        if shim is not None:
            shim.__exit__(None, None, None)
        if ollama is not None:
            ollama.__exit__(None, None, None)
    total_elapsed = time.monotonic() - total_start
    parsed["attempts"] = attempt_records
    parsed["rc"] = rc
    parsed["timed_out"] = timed_out
    parsed["duration_s"] = round(total_elapsed, 2)
    parsed["infra_error"] = bool(attempt_records and attempt_records[-1]["provider_error"])
    parsed["infra_error_detail"] = attempt_records[-1]["provider_error"]
    return parsed


def _codex_cli_error_reason(message):
    low = str(message or "").lower()
    if "usage limit" in low or "quota" in low:
        return "provider.usage-limit"
    if "unauthorized" in low or "401" in low or "forbidden" in low or "403" in low:
        return "provider.auth"
    if codex_provider_error(message):
        return "provider.error"
    return None


def run_codex_cli(model_cfg, ws, extract_dir, prompt, timeout, retries, retry_sleep, log_path):
    """Run a frontier/reference model through the logged-in Codex CLI on a workspace-write copy."""
    cfg = model_cfg["model"]
    home = extract_dir / "codex-cli-home"
    env = clean_env(home)
    codex_home = extract_dir / "codex-cli-state"
    codex_home.mkdir(parents=True, exist_ok=True)
    env["CODEX_HOME"] = str(codex_home)
    # The isolated CODEX_HOME gets only the stored login, never the user's config/rules/sessions.
    auth_src = Path(os.environ.get("CODEX_AUTH_FILE") or (Path.home() / ".codex" / "auth.json"))
    auth_dst = codex_home / "auth.json"
    if auth_src.is_file() and not auth_dst.exists():
        shutil.copyfile(str(auth_src), str(auth_dst))
        try:
            os.chmod(str(auth_dst), 0o600)
            mode = stat.S_IMODE(auth_dst.stat().st_mode)
            if mode != 0o600:
                raise OSError("mode remained %o" % mode)
        except OSError as exc:
            try:
                auth_dst.unlink()
            except OSError:
                pass
            raise RuntimeError("cannot enforce 0600 on copied Codex auth file: %s" % exc) from None
    for key in ("OPENAI_API_KEY", "OPENAI_BASE_URL"):
        if os.environ.get(key):
            env[key] = os.environ[key]
    reply_path = extract_dir / "codex-cli-reply.md"
    cmd = [
        "codex", "exec", "--ignore-user-config", "--ephemeral",
        "--sandbox", "workspace-write", "-C", str(ws),
        "--output-last-message", str(reply_path),
        "-c", 'approval_policy="never"',
    ]
    if cfg and cfg not in ("default", "codex-default"):
        cmd += ["-m", cfg]
    cmd.append(prompt)
    attempt_records = []
    total_start = time.monotonic()
    rc = None
    timed_out = False
    parsed = {"reply": "", "tokens": {"total": None}, "errors": []}
    for attempt in range(1, retries + 1):
        rc, elapsed, timed_out = run_process(cmd, ws, env, timeout, log_path)
        log_text = Path(log_path).read_text(encoding="utf-8", errors="replace")
        parsed = parse_codex(log_text, reply_path)
        reason = None
        if rc not in (0, None) and not parsed.get("reply"):
            for err in parsed.get("errors") or []:
                reason = _codex_cli_error_reason(err.get("message", ""))
                if reason:
                    break
            if reason is None and parsed.get("errors"):
                reason = _codex_cli_error_reason(parsed["errors"][0].get("message", ""))
        attempt_records.append({
            "attempt": attempt, "rc": rc, "timed_out": timed_out,
            "duration_s": round(elapsed, 2), "provider_error": reason,
        })
        if reason is None or attempt == retries:
            break
        time.sleep(retry_sleep * min(attempt, 5))
    parsed["attempts"] = attempt_records
    parsed["rc"] = rc
    parsed["timed_out"] = timed_out
    parsed["duration_s"] = round(time.monotonic() - total_start, 2)
    parsed["infra_error"] = bool(attempt_records and attempt_records[-1]["provider_error"])
    parsed["infra_error_detail"] = attempt_records[-1]["provider_error"]
    return parsed


def install_apex_tooling(ws, extract_dir):
    home = extract_dir / "install-home"
    env = clean_env(home)
    env.update({
        "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_NAME": "benchmark", "GIT_AUTHOR_EMAIL": "benchmark@example.invalid",
        "GIT_COMMITTER_NAME": "benchmark", "GIT_COMMITTER_EMAIL": "benchmark@example.invalid",
    })
    proc = subprocess.run(
        ["bash", str(ROOT / "install.sh"), "--repo", str(ws), "--pointer"],
        cwd=str(ws), env=env, stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError("install.sh failed: %s\n%s" % (proc.returncode, proc.stdout))
    git(ws, "add", "-A")
    git(ws, "-c", "user.name=benchmark", "-c", "user.email=benchmark@example.invalid",
        "commit", "-qm", "install apex tooling")
    return proc.stdout


def clean_tooling(ws, arm):
    removed = []
    for rel in (".agents", ".claude", ".apex"):
        target = ws / rel
        if target.exists() or target.is_symlink():
            remove_path(target)
            removed.append(rel)
    if arm == "with" and (ws / "AGENTS.md").exists():
        try:
            (ws / "AGENTS.md").unlink()
            removed.append("AGENTS.md")
        except OSError:
            pass
    for cache in list(ws.rglob("__pycache__")):
        if cache.is_dir():
            shutil.rmtree(str(cache), ignore_errors=True)
    return removed


def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp-%d" % os.getpid())
    tmp.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(str(tmp), str(path))


def run_one(model_cfg, task, arm, args):
    run_id = "%s__%s__%s" % (model_cfg["key"], arm, task["name"])
    timeout = args.timeout if args.timeout is not None else int(model_cfg.get("timeout", 300))
    record = {
        "run_id": run_id,
        "model_key": model_cfg["key"],
        "display": model_cfg["display"],
        "backend": model_cfg["backend"],
        "model": model_cfg["model"],
        "arm": arm,
        "task": task["name"],
        "task_title": task["title"],
        "difficulty": task["difficulty"],
        "timeout_s": timeout,
        "timestamp": round(time.time(), 3),
        "timed_out": False,
        "infra_error": False,
        "infra_error_detail": None,
    }
    scratch = Path(tempfile.mkdtemp(prefix="apexbench-"))
    try:
        ws = scratch / "ws"
        shutil.copytree(str(task["path"] / "fixture"), str(ws))
        git(ws, "init", "-q")
        git(ws, "add", "-A")
        git(ws, "-c", "user.name=benchmark", "-c", "user.email=benchmark@example.invalid",
            "commit", "-qm", "fixture")
        if arm == "with":
            install_apex_tooling(ws, scratch)
        prompt = (task["path"] / "prompt.md").read_text(encoding="utf-8")
        if arm == "checklist":
            prompt += CHECKLIST_PROMPT
        log_path = scratch / "agent.log"
        if model_cfg["backend"] == "opencode":
            parsed = run_opencode(
                model_cfg, ws, scratch, prompt, timeout, args.retries, args.retry_sleep, log_path
            )
        elif model_cfg["backend"] == "codex-ollama":
            parsed = run_codex_ollama(
                model_cfg, ws, scratch, prompt, timeout, args.retries, args.retry_sleep, log_path
            )
        else:
            parsed = run_codex_cli(
                model_cfg, ws, scratch, prompt, timeout, args.retries, args.retry_sleep, log_path
            )
        log_text = log_path.read_text(encoding="utf-8", errors="replace") if log_path.exists() else ""
        markers = apex_markers(parsed.get("action_text") or log_text, parsed.get("skill_tool_calls", 0))
        leak_checks = leak_audit("\n".join([log_text, parsed.get("action_text") or "", parsed.get("reply") or ""]))
        removed = clean_tooling(ws, arm)
        grade_result = grade.grade_task(task["name"], ws, task["path"] / "fixture", timeout=120)

        attempts_list = parsed.get("attempts", [])
        final_dur = attempts_list[-1].get("duration_s") if attempts_list else parsed.get("duration_s")
        record.update({
            "rc": parsed.get("rc"),
            "timed_out": bool(parsed.get("timed_out")),
            "duration_s": parsed.get("duration_s"),
            "final_attempt_duration_s": final_dur,
            "attempts": attempts_list,
            "infra_error": bool(parsed.get("infra_error")),
            "infra_error_detail": parsed.get("infra_error_detail"),
            "tokens": parsed.get("tokens"),
            "total_tokens": (parsed.get("tokens") or {}).get("total"),
            "cost_usd": parsed.get("cost_usd"),
            "tool_count": parsed.get("tool_count"),
            "tool_names": parsed.get("tool_names") or {},
            "steps": parsed.get("steps"),
            "events": parsed.get("events"),
            "agent_errors": parsed.get("errors") or [],
            "apex_markers": markers,
            "leak_audit": leak_checks,
            "cleanup_removed": removed,
            "reply": parsed.get("reply", ""),
            "reply_chars": len(parsed.get("reply", "")),
            "grade": grade_result,
            "grade_completed": bool(grade_result.get("completed")),
            "completed": bool(grade_result.get("completed") and not parsed.get("timed_out")),
            "score": grade_result.get("score"),
            "criteria": grade_result.get("criteria"),
            "log_chars": len(log_text),
        })
        log_file = Path(args.logs) / (run_id + ".log.gz")
        log_file.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(str(log_file), "wb", compresslevel=9) as handle:
            handle.write(log_text.encode("utf-8", errors="replace"))
        try:
            record["log_gz"] = str(log_file.resolve().relative_to(ROOT))
        except ValueError:
            record["log_gz"] = str(log_file)
    except Exception:
        record["infra_error"] = True
        record["infra_error_detail"] = traceback.format_exc()
    finally:
        if args.keep_temp:
            record["temp_dir"] = str(scratch)
        else:
            shutil.rmtree(str(scratch), ignore_errors=True)

    out_file = Path(args.out) / (run_id + ".json")
    save_json(out_file, record)
    return record


def summarize(record):
    prefix = "%-28s %-7s %-26s" % (record["model_key"][:28], record["arm"], record["task"][:26])
    if record.get("infra_error"):
        return prefix + " INFRA_ERROR %s" % str(record.get("infra_error_detail"))[:120]
    return "%s rc=%s to=%s dur=%.1fs tok=%s completed=%s score=%s" % (
        prefix, record.get("rc"), record.get("timed_out"), record.get("duration_s") or 0,
        record.get("total_tokens"), record.get("completed"), record.get("score"),
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", default="all",
                        help="comma-separated model keys from bench/models.json, or all")
    parser.add_argument("--models-file", default=str(BENCH / "models.json"))
    parser.add_argument("--tasks", default="all", help="comma-separated task names, or all")
    parser.add_argument("--arms", default="with,without")
    parser.add_argument("--timeout", type=int, default=None, help="override per-run timeout seconds")
    parser.add_argument("--retries", type=int, default=10, help="provider-error retries")
    parser.add_argument("--retry-sleep", type=float, default=1.0)
    parser.add_argument("--out", default=str(BENCH / "results" / "runs"))
    parser.add_argument("--logs", default=str(BENCH / "results" / "logs"))
    parser.add_argument("--seed", type=int, default=20261218)
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--keep-temp", action="store_true")
    parser.add_argument("--only-missing", action="store_true",
                        help="re-run only cells whose saved result is missing or infra_error")
    parser.add_argument("--list-models", action="store_true")
    args = parser.parse_args(argv)

    models = load_models(args.models_file)
    if args.list_models:
        for model in models:
            print("%s\t%s\t%s\t%s" % (model["key"], model["backend"], model["model"], model["display"]))
        return 0
    tasks = load_tasks()
    if args.tasks != "all":
        wanted = [x.strip() for x in args.tasks.split(",") if x.strip()]
        known = {t["name"] for t in tasks}
        missing = [x for x in wanted if x not in known]
        if missing:
            raise SystemExit("unknown tasks: %s" % ", ".join(missing))
        tasks = [t for t in tasks if t["name"] in set(wanted)]
    if args.models == "all":
        selected = models
    else:
        wanted = [x.strip() for x in args.models.split(",") if x.strip()]
        by_key = {m["key"]: m for m in models}
        missing = [x for x in wanted if x not in by_key]
        if missing:
            raise SystemExit("unknown models: %s" % ", ".join(missing))
        selected = [by_key[x] for x in wanted]
    arms = [x.strip() for x in args.arms.split(",") if x.strip()]
    for arm in arms:
        if arm not in ("with", "without", "checklist"):
            raise SystemExit("unknown arm: %s" % arm)

    Path(args.out).mkdir(parents=True, exist_ok=True)
    Path(args.logs).mkdir(parents=True, exist_ok=True)
    print("models=%s tasks=%s arms=%s timeout=%s jobs=%d" % (
        ",".join(m["key"] for m in selected), ",".join(t["name"] for t in tasks),
        ",".join(arms), args.timeout if args.timeout is not None else "per-model", args.jobs,
    ), flush=True)
    print("out=%s logs=%s" % (args.out, args.logs), flush=True)

    failures = []
    for model in selected:
        pairs = [(task, arm) for task in tasks for arm in arms]
        seed_material = int(hashlib.sha256(model["key"].encode()).hexdigest()[:8], 16)
        random.Random(args.seed + seed_material).shuffle(pairs)
        skipped = 0
        if args.only_missing:
            pending = []
            for task, arm in pairs:
                existing = Path(args.out) / ("%s__%s__%s.json" % (model["key"], arm, task["name"]))
                if existing.is_file():
                    try:
                        prior = json.loads(existing.read_text(encoding="utf-8"))
                        if not prior.get("infra_error"):
                            skipped += 1
                            continue
                    except (OSError, ValueError):
                        pass
                pending.append((task, arm))
            pairs = pending
        print("--- model %s (%s) order: %s%s ---" % (
            model["key"], model["backend"], ", ".join("%s/%s" % (t["name"], a) for t, a in pairs),
            " (skipped %d complete cells)" % skipped if skipped else ""
        ), flush=True)
        if not pairs:
            continue
        if args.jobs <= 1:
            for task, arm in pairs:
                record = run_one(model, task, arm, args)
                print(summarize(record), flush=True)
                if record.get("infra_error"):
                    failures.append(record["run_id"])
        else:
            with ThreadPoolExecutor(max_workers=args.jobs) as pool:
                futures = [pool.submit(run_one, model, task, arm, args) for task, arm in pairs]
                for future in as_completed(futures):
                    record = future.result()
                    print(summarize(record), flush=True)
                    if record.get("infra_error"):
                        failures.append(record["run_id"])
    print("DONE runs=%d infra_errors=%d" % (len(selected) * len(tasks) * len(arms), len(failures)), flush=True)
    if failures:
        print("INFRA_ERROR_RUNS=" + ",".join(sorted(failures)), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
