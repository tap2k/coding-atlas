import json
import os

NAME = "agy"
PERMISSION_MODE = "skip-permissions"
_FLAGS = ["--dangerously-skip-permissions", "--output-format", "json", "--disable-slash-commands"]
_last_conversation = None  # set by parse_output after turn 1; the reply resumes that exact conversation


def _model(model):
    return ["--model", model] if model else []


def argv(instruction, model, out_file, cwd, mode=None):
    global _last_conversation
    _last_conversation = None  # a new run never resumes the previous run's session
    return ["agy", "-p", instruction, *_FLAGS, *_model(model)]


def continue_argv(reply, model, out_file, cwd, mode=None):
    resume = ["--conversation", _last_conversation] if _last_conversation else ["--continue"]
    return ["agy", "-p", reply, *resume, *_FLAGS, *_model(model)]


def env(iso_dir):
    # Settings, plugins (swarm), and implicit memory from past conversations live under
    # ~/.gemini; isolation is a separate HOME logged in once: `HOME=~/.atlas-agy-home agy`.
    h = os.environ.get("ATLAS_AGY_HOME")
    return {"HOME": h} if h else {}


def version():
    return ["agy", "--version"]


def parse_output(stdout, stderr, out_file_text):
    global _last_conversation
    try:
        d = json.loads(stdout)
    except json.JSONDecodeError:
        return stdout, None, {}
    _last_conversation = d.get("conversation_id") or _last_conversation
    u = d.get("usage", {})
    meter = {"input_tokens": u.get("input_tokens"), "output_tokens": u.get("output_tokens"),
             # agy's input excludes cache and its output includes thinking (total = input + output): convention 2 as is
             "cache_read_tokens": u.get("cache_read_tokens"), "reasoning_tokens": u.get("thinking_tokens"),
             "api_turns": d.get("num_turns")}
    if d.get("status") not in (None, "SUCCESS"):
        meter["api_error"] = d.get("status")
    # agy does not report the served model; the requested id is in the manifest's `model`
    return d.get("response", ""), None, meter
