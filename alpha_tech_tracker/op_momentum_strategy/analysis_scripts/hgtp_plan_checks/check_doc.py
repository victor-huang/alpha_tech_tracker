"""Doc checks: tables even, code examples parse, files and line references exist, step references known, line width."""
import ast
import json
import re
import sys
from pathlib import Path

ROOT = Path("/Users/victorhuang/work/alpha_tech_tracker")
OP = ROOT / "alpha_tech_tracker/op_momentum_strategy"
text = Path(sys.argv[1]).read_text()
lines = text.splitlines()
bad = 0
# tables: same number of cells in every row
block, start = [], 0
for i, line in enumerate(lines + [""], 1):
    if line.startswith("|"):
        block.append((i, len(re.split(r"(?<!\\)\|", line)) - 2))
    elif block:
        if len({n for _, n in block}) != 1:
            bad += 1
            print("uneven table at", block[0][0], [n for _, n in block])
        block = []
# code blocks
for lang, body in re.findall(r"```(\w*)\n(.*?)```", text, re.S):
    try:
        if lang == "json":
            json.loads(body)
        elif lang == "python":
            ast.parse(body)
        print("ok", lang or "plain", body.splitlines()[0][:60])
    except Exception as exc:
        bad += 1
        print("BAD", lang, exc)
# files
names = set(re.findall(r"`([\w./-]+\.(?:py|md|json|sh))(?::\d+)?`", text))
new = {"strategies/runner.py", "strategies/base.py", "cli/strategies.py", "cli/hgtp.py", "accounts.json", "hgtp_report.py", "hgtp_evaluate.py",
       "hgtp_replay.py", "analysis_scripts/hgtp_replay.py", "analysis_scripts/hgtp_evaluate.py", "strategies/daily_context.py", "rules.py", "trades.py", "book.py",
       "ranks.py", "config.py", "slots.py", "exits.py", "checks.py", "runner.py", "base.py", "sim_broker.py", "daily_context.py", "strategy.py",
       "guides/HGTP_ENGINE_GUIDE.md", "logs/hgtp_engine_state.json", "logs/hgtp_engine_config.json"}
for n in sorted(names):
    hits = [p for p in (OP / n, ROOT / "alpha_tech_tracker" / n, ROOT / n, ROOT / "logs/stock_pattern_20261212" / n) if p.exists()] or list(OP.rglob(Path(n).name))
    if not hits and n not in new:
        bad += 1
        print("missing file:", n)
# line references resolve
for f, n in re.findall(r"`([\w/]+\.py):(\d+)`", text):
    p = next((q for q in (OP / f, OP / "wave_strategy" / f, ROOT / "alpha_tech_tracker" / f) if q.exists()), None)
    if p is None or int(n) > len(p.read_text().splitlines()):
        bad += 1
        print("bad line reference", f, n)
# steps
steps = set(re.findall(r"^\| ([HR]\d+[ab]?)\b", text, re.M)) | {"R1", "R3"}
used = set(re.findall(r"\b([HR]\d{1,2}[ab]?)\b", text))
print("steps defined:", sorted(steps, key=lambda s: (s[0], int(re.search(r"\d+", s).group()), s)))
print("used but not defined:", sorted(used - steps))
# section names quoted in the text
heads = {re.sub(r" \(.*", "", h.strip("# ")).strip() for h in lines if h.startswith("#")}
for q in sorted(set(re.findall(r'\("([A-Z][^"]+)"\)', text)) | set(re.findall(r'"([A-Z][^"]{3,60})"', text))):
    if not any(h.startswith(q) or q.startswith(h) for h in heads):
        print("quoted, no such heading:", q)
print("lines", len(lines), "| longest prose line", max(len(l) for l in lines if not l.startswith("|") and "http" not in l), "| problems", bad)
