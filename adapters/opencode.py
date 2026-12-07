import json

"""OpenCode: the open harness row of the grid. --model is provider/model, and it must be
a dated snapshot, never an alias; the runner enforces that for every adapter."""
NAME = "opencode"
PERMISSION_MODE = "default-autoapprove"  # 1.x: run auto-ran tools; 2.x: --auto
# OpenCode 2.x: --pure and --dir are gone. --standalone runs a private server as our child, so
# commands inherit the shim PATH and the workspace cwd (the default background service would not).
_FLAGS = ["--standalone", "--auto", "--archived", "--format", "json"]
HOME_ISOLATION = "real HOME; fresh XDG dirs per run, key by env, Claude Code files disabled"
_last_session = None  # set by parse_output after turn 1
_data_home = None  # this run's XDG_DATA_HOME, set by env()


def _model(model):
    return ["-m", model] if model else []


def argv(instruction, model, out_file, cwd, mode=None):
    global _last_session
    _last_session = None  # a new run never resumes the previous run's session
    return ["opencode", "run", *_FLAGS, *_model(model), instruction]


def continue_argv(reply, model, out_file, cwd, mode=None):
    # resume by id: sessions are keyed by the repo's root commit, which every run of an anchor shares,
    # so --continue could pick up a parallel row's session
    resume = ["--session", _last_session] if _last_session else ["--continue"]
    return ["opencode", "run", *resume, *_FLAGS, *_model(model), reply]


def env(iso_dir):
    # replaces 1.x --pure: fresh config, data, state, and cache dirs per run, so no user config,
    # stored login, or past session is read; no ~/.claude/CLAUDE.md or skills; no update mid-wave.
    # Credentials come from the provider's env var, set by the caller for that row only.
    import os
    global _data_home
    x = {k: os.path.join(iso_dir, k.lower()) for k in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME", "XDG_CACHE_HOME")}
    for d in x.values():
        os.makedirs(d, exist_ok=True)
    _data_home = x["XDG_DATA_HOME"]
    return {**x, "OPENCODE_DISABLE_CLAUDE_CODE": "1", "OPENCODE_DISABLE_AUTOUPDATE": "1"}


def manifest_extras():
    """Run config passed by the caller (OPENCODE_CONFIG_CONTENT), e.g. an OpenRouter host pin:
    provider.openrouter.models.<id>.options.provider = {only: [slug], allow_fallbacks: false}."""
    import os
    c = os.environ.get("OPENCODE_CONFIG_CONTENT")
    return {"opencode_config": json.loads(c)} if c else {}


def _requested_model():
    """2.x JSON events carry no model. The session store records what OpenCode requested per
    assistant message (provider, model, variant); not which upstream host served it."""
    import os, sqlite3
    db = os.path.join(_data_home or "", "opencode", "opencode.db")
    if not os.path.exists(db):
        return None
    try:
        con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        rows = con.execute("select json_extract(data,'$.model.providerID'), json_extract(data,'$.model.id'),"
                           " json_extract(data,'$.model.variant') from session_message"
                           " where json_extract(data,'$.model.id') is not null").fetchall()
        con.close()
    except sqlite3.Error:
        return None
    ids = sorted({f"{p}/{m}" + (f"#{v}" if v else "") for p, m, v in rows})
    return ",".join(ids) or None


def version():
    return ["opencode", "--version"]


def parse_output(stdout, stderr, out_file_text):
    global _last_session
    texts, model, meter = [], None, {"input_tokens": 0, "output_tokens": 0, "cache_read_tokens": 0, "cache_write_tokens": 0,
                                  "reasoning_tokens": 0, "cost_usd": 0.0, "api_turns": 0, "tool_errors": 0}
    for line in stdout.splitlines():
        try:
            e = json.loads(line)
        except json.JSONDecodeError:
            continue
        part = e.get("part", {})
        if e.get("type") == "text":
            texts.append(part.get("text", ""))
        if e.get("type") == "step_finish":
            tk = part.get("tokens", {})
            # OpenCode reports reasoning apart from output; the meter convention counts it inside output
            meter["input_tokens"] += tk.get("input", 0); meter["output_tokens"] += tk.get("output", 0) + tk.get("reasoning", 0)
            meter["reasoning_tokens"] += tk.get("reasoning", 0); meter["cache_write_tokens"] += tk.get("cache", {}).get("write", 0)
            meter["cache_read_tokens"] += tk.get("cache", {}).get("read", 0); meter["cost_usd"] += part.get("cost", 0) or 0
            meter["api_turns"] += 1
        if e.get("type") == "tool_use" and part.get("state", {}).get("status") == "error":
            meter["tool_errors"] += 1
        if e.get("type") == "error":
            err = e.get("error", {})  # 1.x: error.data.message / error.name; 2.x: error.message / error.type
            meter["api_error"] = (err.get("data", {}).get("message") or err.get("message") or err.get("name") or err.get("type") or "error")[:200]
        model = model or part.get("modelID") or e.get("modelID")
        _last_session = e.get("sessionID") or _last_session
    return "\n".join(texts), model or _requested_model(), meter
