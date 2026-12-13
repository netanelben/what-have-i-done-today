# what-have-i-done-today

A Claude Code skill that turns your day's sessions into a changelog. Ask
**"what have I done today?"** (or run `/what-have-i-done-today`) and Claude
reads your local session history and writes one section per project:
what was added, changed, fixed or investigated, which commits landed, what
is still in progress, and how many tokens each session used.


## Today — Wednesday, December 9

### ineedsite.com (12:36–16:18, `feature/domains-for-sale`)
- Upgraded Next.js to 16.5.1 for security fixes (merged as #8).
- Changed "Our products" to "Domains for sale". In progress: preview not checked.
Commits: `aa1eff0` Replace ipsignal.dev card with domains-for-sale section

### Tokens

| Session | Requests | Input | Output | Cache write | Cache read |
| :--- | ---: | ---: | ---: | ---: | ---: |
| ineedsite.com | 16 | 32 | 8.2k | 101k | 1.4M |
| **Total (all sessions)** | **97** | **208** | **83k** | **743k** | **14.1M** |

**Highlights:** Fixed Next.js security issues on 3 sites.


Works for other days too: "what did I do yesterday?", "standup notes for 2026-12-08".

## Install

```bash
claude plugin marketplace add netanelben/what-have-i-done-today
claude plugin install what-have-i-done-today@what-have-i-done-today
```

Restart Claude Code (or start a new session) and ask away.

## How it works

`skills/what-have-i-done-today/collect.py` scans `~/.claude/projects/*/*.jsonl`
(the transcripts Claude Code keeps on your machine) for messages from the
requested day. Per session it collects the title, folder, git branch, time
span, your prompts, files Claude edited, commits, `git log` for that day, and
Claude's last reply, plus token usage per request (subagents included, each
request counted once). Claude then summarizes that into the changelog.

- Needs Python 3 (standard library only) and, optionally, `git`.
- Works with the Claude Code CLI and the Claude desktop app's Code tab.

## Privacy

Everything stays on your machine: the script only reads local files and makes
no network calls. Common secret formats (GitHub/OpenAI/Anthropic/AWS/Slack/Google
keys, private keys, `password=…`, long opaque tokens) are redacted before
Claude sees them. The summary is still sent to the model like any other
message, so don't run it if your sessions hold things you don't want summarized.

## License

MIT
