#!/usr/bin/env python3
"""Collect today's Claude Code activity per session from ~/.claude/projects transcripts.

Usage: collect.py [YYYY-MM-DD]   (default: today, local time)
Prints JSON: one entry per session that had activity on that day, each with
its token usage (subagents included), plus `tokens_all_sessions` for the day.
"""
import json, os, re, subprocess, sys, glob
from datetime import datetime, date, timezone

day = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else date.today()
root = os.path.expanduser("~/.claude/projects")
start_of_day = datetime.combine(day, datetime.min.time()).timestamp()

TAG_RE = re.compile(
    r"<(system-reminder|command-[a-z-]+|local-command-[a-z-]+|pasted_content[^>]*|task-notification"
    r"|bash-stdout|bash-stderr)>.*?</\1[^>]*>", re.S)
BASH_INPUT_RE = re.compile(r"<bash-input>(.*?)</bash-input>", re.S)
EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}

# Never let credentials pasted into a session end up in the summary.
SECRET_RES = [
    re.compile(r"\b(github_pat_|gh[pousr]_)[A-Za-z0-9_]{20,}"),
    re.compile(r"\bsk-(ant-)?[A-Za-z0-9_\-]{20,}"),
    re.compile(r"\b(AKIA|ASIA)[A-Z0-9]{16}\b"),
    re.compile(r"\bxox[abposr]-[A-Za-z0-9\-]{10,}"),
    re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----", re.S),
    re.compile(r"(?i)\b(password|passwd|secret|token|api[_-]?key)\b(\s*[:=]\s*|\s+)\S{8,}"),
    re.compile(r"\b[A-Za-z0-9_\-]{40,}\b"),  # long opaque strings
]


def redact(text):
    for r in SECRET_RES:
        text = r.sub("[REDACTED]", text)
    return text


def local_day(ts):
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone().date()
    except Exception:
        return None


def clean(text):
    text = BASH_INPUT_RE.sub(lambda m: "$ " + m.group(1), TAG_RE.sub("", text)).strip()
    return redact(re.sub(r"\s+", " ", text))[:300]


USAGE_KEYS = {"input": "input_tokens", "output": "output_tokens",
              "cache_write": "cache_creation_input_tokens", "cache_read": "cache_read_input_tokens"}


def new_usage():
    acc = {k: 0 for k in USAGE_KEYS}
    acc.update(requests=0, by_model={})
    return acc


def add_usage(path, acc, seen):
    """Add token usage of the day's API requests in one transcript file to acc.

    A single response is written to the transcript several times (once per
    content block), so each request is counted once by its request/message id.
    """
    for line in open(path, encoding="utf-8", errors="ignore"):
        if '"usage"' not in line:
            continue
        try:
            d = json.loads(line)
        except Exception:
            continue
        msg = d.get("message") or {}
        u = msg.get("usage")
        if d.get("type") != "assistant" or not u or local_day(d.get("timestamp", "")) != day:
            continue
        key = (d.get("requestId"), msg.get("id"))
        if key in seen:
            continue
        seen.add(key)
        model = msg.get("model") or "unknown"
        if model == "<synthetic>":
            continue
        m = acc["by_model"].setdefault(model, {k: 0 for k in USAGE_KEYS})
        for k, src in USAGE_KEYS.items():
            n = u.get(src) or 0
            acc[k] += n
            m[k] += n
        acc["requests"] += 1


def merge_usage(into, u):
    for k in USAGE_KEYS:
        into[k] += u[k]
    into["requests"] += u["requests"]
    for model, mu in u["by_model"].items():
        m = into["by_model"].setdefault(model, {k: 0 for k in USAGE_KEYS})
        for k in USAGE_KEYS:
            m[k] += mu[k]


day_usage = new_usage()
sessions = []
for path in glob.glob(os.path.join(root, "*", "*.jsonl")):
    if os.path.getmtime(path) < start_of_day:
        continue
    # Tokens: the session itself plus any subagents it ran
    usage, seen = new_usage(), set()
    add_usage(path, usage, seen)
    for sub in glob.glob(os.path.join(path[:-6], "subagents", "*.jsonl")):
        if os.path.getmtime(sub) >= start_of_day:
            add_usage(sub, usage, seen)
    merge_usage(day_usage, usage)  # counted even for sessions skipped below
    s = {"session_id": os.path.basename(path)[:-6], "title": None, "cwd": None,
         "branch": None, "first": None, "last": None, "prompts": [],
         "files_edited": set(), "commits": [], "final_reply": None}
    for line in open(path, encoding="utf-8", errors="ignore"):
        try:
            d = json.loads(line)
        except Exception:
            continue
        t = d.get("type")
        if t == "custom-title":
            s["title"] = d.get("customTitle") or s["title"]
        elif t == "agent-name" and not s["title"]:
            s["title"] = d.get("agentName")
        if t not in ("user", "assistant") or d.get("isSidechain"):
            continue
        ts = d.get("timestamp", "")
        if local_day(ts) != day:
            continue
        s["cwd"] = d.get("cwd") or s["cwd"]
        s["branch"] = d.get("gitBranch") or s["branch"]
        s["first"] = s["first"] or ts
        s["last"] = ts
        content = (d.get("message") or {}).get("content")
        if isinstance(content, str):
            content = [{"type": "text", "text": content}]
        for c in content or []:
            if not isinstance(c, dict):
                continue
            if t == "user" and c.get("type") == "text" and not d.get("isMeta"):
                txt = clean(c.get("text", ""))
                if txt and not txt.startswith("[Request interrupted"):
                    s["prompts"].append(txt)
            elif t == "assistant" and c.get("type") == "tool_use":
                inp = c.get("input") or {}
                if c.get("name") in EDIT_TOOLS:
                    fp = inp.get("file_path") or inp.get("notebook_path")
                    if fp:
                        s["files_edited"].add(fp)
                elif c.get("name") == "Bash":
                    cmd = inp.get("command", "")
                    m = re.search(r"git commit[^\n]*?-m\s+[\"']([^\"'\n]+)", cmd)
                    if m:
                        s["commits"].append(redact(m.group(1))[:150])
            elif t == "assistant" and c.get("type") == "text" and c.get("text", "").strip():
                s["final_reply"] = clean(c["text"])
    if not s["first"] or not s["prompts"]:
        continue
    # Real commits made today in that repo (covers commits not made via Claude too)
    if s["cwd"] and os.path.isdir(s["cwd"]):
        try:
            out = subprocess.run(
                ["git", "-C", s["cwd"], "log", "--since", day.isoformat() + " 00:00",
                 "--until", day.isoformat() + " 23:59:59", "--pretty=%h %s", "--all"],
                capture_output=True, text=True, timeout=10).stdout.strip()
            s["git_log_today"] = [redact(l) for l in out.splitlines()[:20]] if out else []
        except Exception:
            pass
    s["files_edited"] = sorted(s["files_edited"])
    s["project"] = ("(no folder)" if s["cwd"] and "scratch-workspaces" in s["cwd"]
                    else os.path.basename(s["cwd"] or "") or "?")
    s["prompts"] = s["prompts"][:15]
    s["tokens"] = usage
    sessions.append(s)

sessions.sort(key=lambda x: x["first"])
print(json.dumps({"date": day.isoformat(), "tokens_all_sessions": day_usage,
                  "sessions": sessions}, indent=1, ensure_ascii=False))
