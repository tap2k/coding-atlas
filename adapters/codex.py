import glob
import json
import os
import re

NAME = "codex"
PERMISSION_MODE = "bypass-approvals-and-sandbox"
_FLAGS = ["--dangerously-bypass-approvals-and-sandbox", "--skip-git-repo-check", "--ignore-user-config", "--ignore-rules", "--json"]
_last_thread = None  # set by parse_output after turn 1; the reply resumes that exact session


def _model(model):
    return ["-m", model] if model else []


def argv(instruction, model, out_file, cwd, mode=None):
    global _last_thread
    _last_thread = None  # a new run never resumes the previous run's session
    # stdout is the JSONL event log; the final assistant message goes to out_file.
    return ["codex", "exec", *_FLAGS, *_model(model), "-o", out_file, instruction]


def continue_argv(reply, model, out_file, cwd, mode=None):
    target = [_last_thread] if _last_thread else ["--last"]
    return ["codex", "exec", "resume", *_FLAGS, *_model(model), "-o", out_file, *target, reply]


def env(iso_dir):
    # Codex runs every command through a login shell (`bash -lc`), which rebuilds PATH from the
    # user's profile and puts the real tools ahead of the shim (December 2026: the trace missed
    # Codex's test runs). A throwaway HOME whose profile puts the shim first fixes that and keeps
    # the user's shell profile out; CODEX_HOME keeps the real login.
    shim = os.path.join(os.path.dirname(iso_dir), "shim")  # the runner's layout: <tmp>/shim beside <tmp>/config
    home = os.path.join(iso_dir, "home")
    os.makedirs(home, exist_ok=True)
    for prof in (".bash_profile", ".profile", ".zprofile"):
        with open(os.path.join(home, prof), "w") as fh:
            # restore the runner's PATH whole: macOS's /etc/profile (path_helper) reorders PATH
            # before this runs, which would put the system python (no pytest) ahead of the runner's
            fh.write(f'export PATH="{shim}:{os.environ.get("PATH", "")}"\n')
    return {"HOME": home, "CODEX_HOME": os.environ.get("CODEX_HOME") or os.path.expanduser("~/.codex")}


def version():
    return ["codex", "--version"]


def _served_model(thread):
    # --json omits the model; the session file Codex writes for this thread records it.
    home = os.environ.get("CODEX_HOME") or os.path.expanduser("~/.codex")
    for f in glob.glob(f"{home}/sessions/**/rollout-*-{thread}.jsonl", recursive=True):
        m = re.search(r'"model":"([^"]+)"', open(f).read())
        if m:
            return m.group(1)
    return None


def parse_output(stdout, stderr, out_file_text):
    global _last_thread
    meter = {"input_tokens": 0, "output_tokens": 0, "cache_read_tokens": 0, "cache_write_tokens": 0,
             "reasoning_tokens": 0, "api_turns": 0}
    thread, saw_usage = None, False
    for line in stdout.splitlines():
        try:
            e = json.loads(line)
        except json.JSONDecodeError:
            continue
        if e.get("type") == "thread.started":
            thread = e.get("thread_id")
        if e.get("type") == "turn.completed":
            u, saw_usage = e.get("usage", {}), True
            cached = u.get("cached_input_tokens", 0) or 0
            # OpenAI counts cached tokens inside input_tokens; the meter convention keeps them apart
            meter["input_tokens"] += (u.get("input_tokens", 0) or 0) - cached
            meter["cache_read_tokens"] += cached
            meter["cache_write_tokens"] += u.get("cache_write_input_tokens", 0) or 0
            meter["output_tokens"] += u.get("output_tokens", 0) or 0  # includes reasoning
            meter["reasoning_tokens"] += u.get("reasoning_output_tokens", 0) or 0
            meter["api_turns"] += 1
        if e.get("type") in ("error", "turn.failed"):
            meter["api_error"] = str(e.get("message") or e.get("error") or e.get("type"))[:200]
    _last_thread = thread or _last_thread
    if not saw_usage:
        meter = {k: v for k, v in meter.items() if k == "api_error"}
    message = out_file_text if out_file_text is not None else stdout
    return message, (_served_model(thread) if thread else None), meter
