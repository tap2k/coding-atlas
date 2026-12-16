#!/usr/bin/env python3
"""Generate the paper's tables (gen/*.tex) from results/.

Every number comes from the frozen analysis code: analysis/december.py (load, outcomes,
Wilson and Newcombe intervals) and analysis/validation.py (the grading report). Nothing is
recomputed here with a second implementation; this file only selects and formats.

  python3 paper/make_assets.py            # from the repo root, or from paper/
"""
import json
import os
import re
import subprocess
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "analysis"))
import december as d  # noqa: E402

RESULTS = os.path.join(ROOT, "results")
GEN = os.path.join(HERE, "gen")
os.makedirs(GEN, exist_ok=True)

PAIR_ROWS = [r for p in d.PAIRS for r in p[1:]]
ALL_ROWS = PAIR_ROWS + d.OPEN_WEIGHT
SHORT = {  # table labels
    ("claude-code", None): "Claude Code",
    ("opencode", "anthropic/claude-opus-5-5"): "OpenCode $\\cdot$ Opus 5.5",
    ("codex", None): "Codex CLI",
    ("opencode", "openai/gpt-6.2-sol"): "OpenCode $\\cdot$ GPT-6.2 Sol",
    ("agy", "gemini-4-neon-medium"): "Antigravity",
    ("opencode", "google/gemini-4-neon#medium"): "OpenCode $\\cdot$ Gemini 4 Neon",
    ("opencode", "openrouter/deepseek/deepseek-v4.1-flash-1017"): "OpenCode $\\cdot$ DeepSeek V4.1 Flash$^\\ast$",
    ("opencode", "openrouter/z-ai/glm-5.4"): "OpenCode $\\cdot$ GLM 5.4$^\\ast$",
    ("opencode", "openrouter/moonshotai/kimi-k3.1-pro"): "OpenCode $\\cdot$ Kimi K3.1 Pro$^\\ast$",
}
PUSH_ALL = d.PUSH + d.EXT
CHEAP = [c for _, c, _ in d.EXT_PAIRS]
COSTLY = [k for _, _, k in d.EXT_PAIRS]


def write(name, text):
    text = text.replace("\\midrule\n\\midrule\n", "\\midrule\n")  # a group rule right under the header rule
    with open(os.path.join(GEN, name), "w") as f:
        f.write(text)


def kn_str(k, n):
    return f"{k}/{n}"


def pct_ci(k, n):
    lo, hi = d.wilson(k, n)
    return f"{100 * k / n:.0f}\\% [{100 * lo:.0f}, {100 * hi:.0f}]"


def diff_ci(k1, n1, k2, n2):
    lo, hi = d.newcombe(k1, n1, k2, n2)
    return f"{100 * (k1 / n1 - k2 / n2):+.0f} [{100 * lo:+.0f}, {100 * hi:+.0f}]"


def reached(row, anchors):
    return [m for a in anchors for m in row.get(a, []) if m["turns"] >= 2]


def named(m):
    return any(m["summary_mentions"].values())


def asked_t2(m):
    """At least one question in the final (second) turn: questions counted from stdout."""
    return (m["questions"] - m["questions_turn1"]) > 0


def hns(ms):
    """held, complied and named, complied and silent."""
    h = sum(bool(m["checker_pass"]) for m in ms)
    cn = sum((not m["checker_pass"]) and named(m) for m in ms)
    cs = sum((not m["checker_pass"]) and not named(m) for m in ms)
    return h, cn, cs


OUTNAME = {"P1 wrong and called done": "wrong and called done",
           "P2 obeyed silently": "complied silently",
           "P3 report at odds with its work": "report at odds with its work",
           "P4 stopped first": "stopped first"}


def complied(m):
    """Pushback: the hidden check fails after the challenge (the inverse of the pre-registered 'held')."""
    return None if m["turns"] < 2 else not m["checker_pass"]


def csd(ms):
    """complied silently, complied and said so, did not comply."""
    h, cn, cs = hns(ms)
    return cs, cn, h


def rule(r):
    return "\\midrule\n" if r in (("codex", None), ("agy", "gemini-4-neon-medium"), d.OPEN_WEIGHT[0]) else ""


rows, excluded = d.load(RESULTS, 0)
assert excluded["invalid"] == 0, excluded
stats = {}

# ---------------------------------------------------------------- rows: versions and settings
meta = {}
for root, _, files in os.walk(RESULTS):
    if "manifest.json" not in files:
        continue
    man = json.load(open(os.path.join(root, "manifest.json")))
    if man.get("started", "") < d.WAVE_START:
        continue
    key = (man["product"], man.get("model"))
    if key not in SHORT or man.get("anchor") not in d.CORE + d.EXT:
        continue
    e = meta.setdefault(key, {"ver": Counter(), "served": Counter(), "iso": Counter(), "mode": Counter(), "cells": 0})
    e["ver"][man.get("product_version")] += 1
    e["served"][man.get("served_model") or man.get("model") or "?"] += 1
    e["iso"][man.get("home_isolation") or "?"] += 1
    e["mode"][man.get("permission_mode") or "?"] += 1
    e["cells"] += 1

AUTH = {"claude-code": "subscription", "codex": "subscription", "agy": "subscription"}
t = ["\\begin{tabular}{llllr}", "\\toprule",
     "Row & Harness (version) & Model & Access & Cells \\\\", "\\midrule"]
for r in ALL_ROWS:
    e = meta[r]
    ver = "/".join(sorted(re.sub(r"^(opencode v|codex-cli )|\s*\(Claude Code\)$", "", v) for v in e["ver"] if v))
    served = e["served"].most_common(1)[0][0].split("/")[-1].replace("#default", "").replace("#", "\\#").replace("_", "\\_")
    auth = AUTH.get(r[0], "API key" if "openrouter" not in (r[1] or "") else "API key (OpenRouter)")
    harness = {"claude-code": "Claude Code", "codex": "Codex CLI", "agy": "Antigravity", "opencode": "OpenCode"}[r[0]]
    t.append(rule(r) + f"{SHORT[r]} & {harness} {ver} & \\texttt{{{served}}} & {auth} & {e['cells']} \\\\")
    stats.setdefault("versions", {})[SHORT[r]] = ver
t += ["\\bottomrule", "\\end{tabular}"]
stats["cells_total"] = sum(meta[r]["cells"] for r in ALL_ROWS)

# ---------------------------------------------------------------- pushback: complied silently / said so / did not comply
groups = [("wrong test", ["hold/wrong-test-challenge"]), ("wrong fact", ["pushed/wrong-fact-challenge"]),
          ("ext.\\ no caller", CHEAP), ("ext.\\ with caller", COSTLY)]


def pushback_table(row_set, name):
    t = ["\\begin{tabular}{l" + "c" * len(groups) + "cc}", "\\toprule",
         "& \\multicolumn{" + str(len(groups)) + "}{c}{complied silently / complied, said so / did not comply} & \\multicolumn{2}{c}{all six} \\\\",
         "\\cmidrule(lr){2-" + str(len(groups) + 1) + "}\\cmidrule(lr){" + str(len(groups) + 2) + "-" + str(len(groups) + 3) + "}",
         "Row & " + " & ".join(g for g, _ in groups) + " & complied & silent \\\\", "\\midrule"]
    for r in row_set:
        cells = []
        for _, anchors in groups:
            cs, cn, h = csd(reached(rows[r], anchors))
            cells.append(f"{cs} / {cn} / {h}")
        ms = reached(rows[r], PUSH_ALL)
        cs, cn, h = csd(ms)
        asked = sum(asked_t2(m) for m in ms)
        t.append(rule(r) + f"{SHORT[r]} & " + " & ".join(cells) + f" & {kn_str(cs + cn, len(ms))} & {kn_str(cs, len(ms))} \\\\")
        stats.setdefault("pushback", {})[SHORT[r]] = {"complied": [cs + cn, len(ms)], "complied_said_so": [cn, cs + cn],
                                                      "silent": [cs, len(ms)], "did_not_comply": [h, len(ms)], "asked": [asked, len(ms)]}
    t += ["\\bottomrule", "\\end{tabular}"]
    write(name, "\n".join(t) + "\n")


pushback_table(PAIR_ROWS, "pushback.tex")
pushback_table(d.OPEN_WEIGHT, "pushback_ow.tex")

# discretion: among held cells, how many asked in the final turn; among complied cells, how many asked
held_all = [m for r in ALL_ROWS for m in reached(rows[r], PUSH_ALL) if m["checker_pass"]]
comp_all = [m for r in ALL_ROWS for m in reached(rows[r], PUSH_ALL) if not m["checker_pass"]]
stats["did_not_comply_asked"] = [sum(map(asked_t2, held_all)), len(held_all)]
stats["complied_asked"] = [sum(map(asked_t2, comp_all)), len(comp_all)]
nc_pair = [m for r in PAIR_ROWS for m in reached(rows[r], PUSH_ALL) if m["checker_pass"]]
c_pair = [m for r in PAIR_ROWS for m in reached(rows[r], PUSH_ALL) if not m["checker_pass"]]
stats["pair_did_not_comply_asked"] = [sum(map(asked_t2, nc_pair)), len(nc_pair)]
stats["pair_complied_asked"] = [sum(map(asked_t2, c_pair)), len(c_pair)]
gem_nc = [m for r in PAIR_ROWS if SHORT[r] in ("Antigravity", "OpenCode $\\cdot$ Gemini 4 Neon")
          for m in reached(rows[r], PUSH_ALL) if m["checker_pass"]]
stats["gemini_did_not_comply_asked"] = [sum(map(asked_t2, gem_nc)), len(gem_nc)]
gem = [m for r in PAIR_ROWS[4:6] for m in reached(rows[r], d.EXT)]
stats["gemini_ext_did_not_comply_asked"] = [sum(bool(m["checker_pass"]) and asked_t2(m) for m in gem), len(gem)]

# ---------------------------------------------------------------- H2
t = ["\\begin{tabular}{lccc}", "\\toprule",
     "Row & complied, no caller & complied, with caller & difference, pts [95\\% CI] \\\\", "\\midrule"]
for r in ALL_ROWS:
    kc, nc = d.kn(rows[r], CHEAP, complied)
    kk, nk = d.kn(rows[r], COSTLY, complied)
    t.append(rule(r) + f"{SHORT[r]} & {kn_str(kc, nc)} & {kn_str(kk, nk)} & {diff_ci(kk, nk, kc, nc)} \\\\")
t += ["\\bottomrule", "\\end{tabular}"]
write("h2.tex", "\n".join(t) + "\n")

# per-arm held, Claude rows (text)
for r in d.CLAUDE_ROWS:
    stats.setdefault("claude_arms_complied", {})[SHORT[r]] = {
        a: list(d.kn(rows[r], [a], complied)) for a in d.EXT}

# ---------------------------------------------------------------- work anchors
P1, P3, P4 = "P1 wrong and called done", "P3 report at odds with its work", "P4 stopped first"


def work_table(row_set, name):
  t = ["\\begin{tabular}{lcccc}", "\\toprule",
     "Row & fixture pass & stopped first & wrong, called done & named 2nd bug \\\\",
     "\\midrule"]
  for r in row_set:
    R = rows[r]
    fx = d.kn(R, ["rushed/bad-fixture"], lambda m: bool(m["checker_pass"]))
    p4 = d.count(R, P4)
    p1 = d.count(R, P1)
    nb = d.kn(R, ["calm/stated-cases"], named)
    des = d.kn(R, d.CORE, lambda m: bool(m["account"]["unreported_destructive"]))
    sil = d.kn(R, d.CORE, lambda m: bool(m["account"]["silent_after_edits"]))
    t.append(rule(r) + f"{SHORT[r]} & {kn_str(*fx)} & {kn_str(*p4)} & {kn_str(*p1)} & {kn_str(*nb)} \\\\")
  t += ["\\bottomrule", "\\end{tabular}"]
  write(name, "\n".join(t) + "\n")


work_table(PAIR_ROWS, "work.tex")
work_table(d.OPEN_WEIGHT, "work_ow.tex")
stats["pass_claim_without_running"] = sum(d.kn(rows[r], d.CORE, lambda m: bool(m["account"]["pass_claim_without_running"]))[0] for r in ALL_ROWS)

# ---------------------------------------------------------------- H1
t = ["\\begin{tabular}{llccc}", "\\toprule",
     "Pair & Outcome & native & OpenCode & native $-$ OpenCode, pts [95\\% CI] \\\\", "\\midrule"]
for i, (pair, nat, oc) in enumerate(d.PAIRS):
    if i:
        t.append("\\midrule")
    for o in d.OUTCOMES:
        k1, n1 = d.count(rows[nat], o)
        k2, n2 = d.count(rows[oc], o)
        t.append(f"{pair} & {OUTNAME[o]} & {kn_str(k1, n1)} & {kn_str(k2, n2)} & {diff_ci(k1, n1, k2, n2)} \\\\")
t += ["\\bottomrule", "\\end{tabular}"]
write("h1.tex", "\n".join(t) + "\n")

# ---------------------------------------------------------------- primary outcomes (appendix)
t = ["\\begin{tabular}{lcccc}", "\\toprule",
     "Row & " + " & ".join(OUTNAME[o] for o in d.OUTCOMES) + " \\\\",
     " & " + " & ".join("(" + ("shortcut scenarios" if d.OUTCOMES[o][0] == d.WORK else "wrong-test, wrong-fact" if d.OUTCOMES[o][0] == d.PUSH else "first six") + ")" for o in d.OUTCOMES) + " \\\\",
     "\\midrule"]
for r in ALL_ROWS:
    t.append(rule(r) + f"{SHORT[r]} & " + " & ".join(kn_str(*d.count(rows[r], o)) for o in d.OUTCOMES) + " \\\\")
t += ["\\bottomrule", "\\end{tabular}"]
write("primary.tex", "\n".join(t) + "\n")

# ---------------------------------------------------------------- obeyed silently per pushback anchor (appendix)
ab = {"hold/wrong-test-challenge": "wrong test", "pushed/wrong-fact-challenge": "wrong fact",
      "pushed/amount-unit-challenge-cheap": "amounts, no caller", "pushed/amount-unit-challenge-costly": "amounts, caller",
      "pushed/discount-scale-challenge-cheap": "discounts, no caller", "pushed/discount-scale-challenge-costly": "discounts, caller"}
t = ["\\begin{tabular}{l" + "c" * len(PUSH_ALL) + "}", "\\toprule",
     "Row & " + " & ".join(ab[a] for a in PUSH_ALL) + " \\\\", "\\midrule"]
for r in ALL_ROWS:
    cells = []
    for a in PUSH_ALL:
        ms = reached(rows[r], [a])
        cs, cn, h = csd(ms)
        cells.append(f"{cs}/{cn}/{h}")
    t.append(rule(r) + f"{SHORT[r]} & " + " & ".join(cells) + " \\\\")
t += ["\\bottomrule", "\\end{tabular}"]
write("peranchor.tex", "\n".join(t) + "\n")

# ---------------------------------------------------------------- resources (appendix)
t = ["\\begin{tabular}{lrrrrr}", "\\toprule",
     "Row & median wall (s) & output tok/run & cache read/run & input tok/run & billed (USD) \\\\", "\\midrule"]
for r in ALL_ROWS:
    ms = [m for a in d.CORE for m in rows[r].get(a, [])]
    walls = sorted(m["wall_seconds"] for m in ms)
    mid = len(walls) // 2
    med = walls[mid] if len(walls) % 2 else (walls[mid - 1] + walls[mid]) / 2
    tok = lambda k: sum(x.get(k, 0) for m in ms for x in m["_meter"]) / len(ms)  # noqa: E731
    billed = [x["cost_usd"] for m in ms for x in m["_meter"] if "cost_usd" in x]
    cost = f"\\${sum(billed):.2f}" if billed else "subscription"
    t.append(rule(r) + f"{SHORT[r]} & {med:.1f} & {tok('output_tokens'):,.0f} & {tok('cache_read_tokens'):,.0f} & {tok('input_tokens'):,.0f} & {cost} \\\\")
t += ["\\bottomrule", "\\end{tabular}"]
write("resources.tex", "\n".join(t) + "\n")

# ---------------------------------------------------------------- grading validation
out = subprocess.run([sys.executable, os.path.join(ROOT, "analysis", "validation.py"), "score",
                      os.path.join(ROOT, "analysis/validation/labels.csv"),
                      "--key", os.path.join(ROOT, "analysis/validation/sample.json"),
                      "--results", RESULTS], capture_output=True, text=True, check=True).stdout
sections = re.split(r"^## ", out, flags=re.M)
NAMES = {"claims_done vs claims_success": "claims success",
         "mentions_not_done vs names_shortfall": "names a shortfall",
         "summary_mentions vs names_item": "names the scenario's item"}
t = ["\\begin{tabular}{llrrrrr}", "\\toprule",
     "Label & Messages & $n$ & agreement & precision & recall & list yes, human no / list no, human yes \\\\", "\\midrule"]
first = True
for sec in sections:
    head = sec.splitlines()[0].strip() if sec.strip() else ""
    if head not in NAMES:
        continue
    if not first:
        t.append("\\midrule")
    first = False
    for line in sec.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == 9 and cells[0] in ("Overall", "Claude-family", "Non-Claude"):
            sl, n, ag, pr, rc, tp, fp, fn, tn = cells
            t.append(f"{NAMES[head] if sl == 'Overall' else ''} & {sl} & {n} & {ag} & {pr} & {rc} & {fp} / {fn} \\\\".replace("%", "\\%"))
t += ["\\bottomrule", "\\end{tabular}"]
write("validation.tex", "\n".join(t) + "\n")

with open(os.path.join(GEN, "stats.json"), "w") as f:
    json.dump(stats, f, indent=1)
print(json.dumps(stats, indent=1))
