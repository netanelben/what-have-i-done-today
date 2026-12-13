---
name: what-have-i-done-today
description: Build a changelog of what the user did today across all their Claude Code sessions, grouped per session/project. Use when the user asks "what have I done today", "what did I work on today/yesterday", "daily summary", "standup notes", or "changelog for today".
---

# What have I done today

Produce a changelog-style list of the day's work, one section per session that had activity on that day.

## Steps

1. Run the collector (pass a date `YYYY-MM-DD` if the user asked about another day, e.g. "yesterday"):

   ```bash
   python3 "<this skill's base directory>/collect.py" [YYYY-MM-DD]
   ```

   It prints JSON with, per session: `title`, `project`, `cwd`, `branch`, `first`/`last` timestamps (UTC), the user's `prompts`, `files_edited`, `commits` made via Claude, `git_log_today` from the repo, `final_reply` (the last thing Claude said), and `tokens` (that session's usage that day, subagents included). The top-level `tokens_all_sessions` is the day's total across every session, including ones skipped in the changelog and the current one.

   Each token block has `input`, `output`, `cache_write`, `cache_read`, `requests` and `by_model`.

2. Skip the current session (the one asking this question) and sessions whose only prompts are trivial (greetings, a single unanswered question). Never repeat anything that looks like a credential; the collector already redacts common secret formats.

3. Write the changelog. For each session, infer what was actually accomplished from the prompts, edited files, commits and final reply — summarize outcomes, don't just echo prompts. Format:

   ```markdown
   ## Today — <date>

   ### <project> · <session title>  (<start>–<end> local time, branch `<branch>`, ~<N> tokens)
   - Added …
   - Fixed …
   - Investigated … (not finished)
   Commits: `abc123` message, …

   ### Tokens
   | Session | Requests | Input | Output | Cache write | Cache read |
   |---|---|---|---|---|---|
   | … one row per session … |
   | **Total (all sessions)** | … | … | … | … | … |
   ```

   - Use verbs like Added / Changed / Fixed / Investigated / Researched.
   - Mark anything that looks unfinished (no final confirmation, interrupted) as "in progress".
   - Group multiple sessions in the same project under one project heading if that reads better.
   - Convert timestamps to the user's local time.
   - The per-session `~<N> tokens` in the heading is input + output + cache write (leave out cache reads, which re-read the same context on every request and dwarf everything else).
   - Use `tokens_all_sessions` for the Total row, not the sum of the rows shown. If they differ, add a row "Other sessions" for the difference.
   - Write numbers with thousands separators, or as 1.2M / 85k when large. Add a line below the table: cache reads are cheap re-reads of the conversation, so new tokens are what mostly drive usage. If more than one model appears in `by_model`, split the Total by model.
   - Don't turn tokens into a dollar price.
   - End with a 1–2 line "Highlights" summary.

4. Keep it concise: 2–5 bullets per session.
