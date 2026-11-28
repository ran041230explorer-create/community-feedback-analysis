---
name: community-feedback-analysis
description: Turn a community's public feedback into a coded ledger plus a prioritized, quotable analysis report. Use when asked to analyze a subreddit or community (Reddit, Discord exports, forums), build a structured feedback table, quantify sentiment/topics/response gaps, find recurring issues and user stories, or write an internal community insight report for product or community teams.
license: Complete terms in LICENSE.txt
---

# Community Feedback Analysis

Pipeline: collect → clean → code → ledger → statistics → framework → report → QA. Each step has a script; the judgement steps (taxonomy, priorities, tone) are yours.

## Outputs

| File | Purpose |
|---|---|
| `dataset.json` | visible user posts + comments, one record per post |
| `removed_posts.json` | removed posts, kept only for removal statistics |
| `coded.jsonl` | one JSON row per post: type, topic, sentiment, language, noise, comment summary, note, Chinese translation |
| `stats.json` / `summary.md` | every number the report quotes |
| `chart_weekly.png`, `chart_breadth.png`, `chart_response.png` | the three charts that carry most of the argument |
| Notion ledger | row-per-post table the team can filter and annotate |
| report page | 8–10 page internal report |

## Workflow

### 0. Scope before collecting

Confirm with the user: community and platform, date range, time zone, whether official/staff posts and ads are excluded, and where the ledger lives (Notion database or CSV). Default to: visible user posts only, staff announcements and ads excluded, removed posts counted separately.

### 1. Collect

```bash
python3 scripts/collect_reddit.py --subreddit example_sub --start 2026-09-01 --end 2026-11-28 \
  --out ./work --official-authors staff_account
```

Arctic Shift archive, no credentials needed. `--max-pages 1` for a smoke test. Archived scores can be stale: if live scores matter for the report, refresh them once through a live Reddit data source you have access to and overwrite `score` in `dataset.json`. For other platforms, export messages to the same `dataset.json` shape (`id, title, author, created_utc, date, score, num_comments, selftext, permalink, comments[]`) and skip this script.

### 2. Read before coding

Read 50–100 posts by hand first: the top 20 by comments, 20 by score, and a random 30. Write down the topics users actually argue about. Then copy `scripts/taxonomy.json` into the work folder and rewrite `topics` for this community. Keep the six `types` unless the community clearly needs others. Guidance: `references/coding-guide.md`.

### 3. Code

```bash
python3 scripts/code_posts.py --data ./work --taxonomy ./work/taxonomy.json --workers 3
```

Resumable; rerun the same command after an interruption. Then spot-check 30 rows against the source posts and record the agreement rate — the report must state it.

### 4. Ledger

```bash
python3 scripts/build_notion_payload.py --data ./work --data-source collection://... --schema ./work/ledger_schema.json
```

Writes `payload_*.json` (10 pages each). Send them through the Notion MCP, then record `id → page_id`. Details and property mapping: `references/notion-ledger.md`. Export a CSV copy for the user.

### 5. Statistics and charts

```bash
python3 scripts/analyze.py --data ./work --official-authors staff_account --events ./work/events.json
```

`events.json` maps a week to an event label so the weekly chart explains its own peaks:
`[{"week": "2026-10-19", "label": "10/21–24 功能下线→恢复"}]`.

### 6. Framework, then draft

Never write the report straight from the numbers. Send a framework first — one table of sections plus, per section, what it argues and which statistic backs it — and get it approved. Skeleton and section-by-section requirements: `references/report-guide.md` and `templates/report-skeleton.md`.

### 7. Write

Default to a concise internal report: 8–10 pages, four or five core judgements in the summary, no repeated tables, details in the appendix. Every claim carries a post number, a date and a link; usernames stay out. Label each statement 【数据】/【用户说法】/【推断】 so readers can tell measurement from anecdote.

### 8. QA before delivery

```bash
python3 scripts/check_quality.py --data ./work --official-authors staff_account
```

Fix every FAIL. Every WARN must become a sentence in the report (concentration, noise, removal bias) or a deliberate omission you can defend.

## Judgement rules that matter most

**Separate volume from breadth.** Post counts reward whoever posts most. Always compute unique authors per topic; a topic with 40% of posts but 45 authors is a campaign, not a consensus. Say so in the report, without dismissing it.

**Split "official silence" by topic.** Aggregate reply rates hide the real pattern. Compute reply coverage per topic: in practice support-type topics get answered and policy-type topics do not. Report the split, not the average.

**Weight money and accounts above volume.** A single unresolved refund narrated over eight posts damages trust more than fifty complaint posts. Give individual cases their own escalation track regardless of topic score.

**Never assert what the data cannot show.** Removal reasons, internal decisions, whether a refund was actually processed — all invisible. Write 【用户说法】 and name the gap.

**Match the author's authority.** If the author is outside the company, recommendations are proposals: name a role, a suggested timeline and a completion signal, and say the team decides. No demands, no invented internal facts.

## Pitfalls seen in practice

- Official/staff accounts hide inside "user" posts. Filter by a known author list, not only by flair; re-check before delivery.
- Arctic Shift rejects float timestamps with HTTP 400 — cast to `int`.
- Concurrency above ~4 on the coding model produces scattered `NoneType` failures; 3 is stable, and the script resumes.
- Links containing non-ASCII characters (Portuguese titles) need URL-encoding before they render.
- Removed posts must not enter the ledger, but their rate belongs in the report; use raw post count as the denominator.
- Notion SQL query tools have quotas; compute statistics locally from `coded.jsonl`, not by querying the database.
- Invite-code spam inflates "community demand". Count it, mark it as noise, and exclude it from topic rankings.

## Adapting to another community

The scripts are Reddit-specific only in step 1. Steps 2–8 apply unchanged to Discord exports, forums, or app-store reviews: keep the six types, re-derive topics, keep the same quality gate. When the community speaks several languages, report the language split and the share of the largest non-English group — it usually predicts where official communication fails.
