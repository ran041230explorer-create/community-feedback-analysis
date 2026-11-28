# Notion ledger

## Contents

1. Schema
2. Building the database
3. Writing rows
4. Status field
5. Pitfalls

## 1. Schema

One row per post. Property names below are the ones `build_notion_payload.py` uses by default; override them in a `ledger_schema.json`.

| Property | Type | Content | Why |
|---|---|---|---|
| 标题 | title | post title, original language | scan and search |
| 用户名称 | text | author handle | locate the user for follow-up; never quoted in the report |
| 编号 | text | `MM/DD-序号` | stable citation key used throughout the report |
| 日期 | date (datetime) | local time | sort, filter by week |
| 链接 | url | permalink | one click to source |
| 原文 | text | full original text, never truncated | evidence |
| 原文-中文翻译 | text | complete translation | reviewers who do not read the language |
| 问题类型 | select | six types | support vs policy split |
| 点赞量 / 评论量 | number | at collection time | reach |
| 评论区总结 | text | 150–300 characters | what the thread added |
| 备注 | text | amounts, plans, image links, noise flag, judgement basis | the field reviewers actually read |
| 状态 | select | 待处理 / 已归类 / 已转达 / 已解决 / 不处理 | follow-up tracking |

Put topic, sentiment, language and noise flag in the page body rather than as properties unless the team filters on them daily — five extra select properties make the table unreadable on a laptop.

## 2. Building the database

Create the database, then read its schema back (`notion-fetch` on the `collection://` URL) before writing anything. Property names must match exactly, including spaces and full-width characters. Record the `collection://` id; it is the `--data-source` argument.

## 3. Writing rows

```bash
python3 scripts/build_notion_payload.py --data ./work --data-source collection://<id> --schema ./work/ledger_schema.json
```

This produces `payload_000.json`, `payload_001.json`, … with 10 pages each. Send each file through the Notion MCP `notion-create-pages` tool with `allow_async: false` when you need page ids immediately, then append `{post_id: {page_id, url}}` to `written.json`.

Keep batches at 10. Larger batches time out and you lose the mapping between posts and pages.

Long posts: some exceed 20k characters. Send the full text — truncating breaks the evidence chain — and expect the payload file to be large; one page per call is acceptable for outliers.

## 4. Status field

Use it as the workflow, not decoration:

- 待处理 — new, not yet coded
- 已归类 — coded, waiting for the weekly digest
- 已转达 — handed to an owner; put owner and date in 备注
- 已解决 / 不处理 — must carry a conclusion and a date in 备注, and a note on whether the community was told

Never leave a row at 已转达 for more than a week without a line in 备注.

## 5. Pitfalls

- **Quotas.** SQL query tools on large databases hit limits fast. Compute all statistics locally from `coded.jsonl`; query Notion only to spot-check.
- **Numbering.** Compute `编号` once, in `created_utc` order, and store it in `notion/index.json`. Regenerating after adding posts renumbers later rows and breaks every citation in the report.
- **Official posts.** Delete them from the ledger if they slipped in, and say so in the delivery note; a silently changed row count confuses reviewers.
- **CSV export.** Always deliver a CSV copy — teams that do not use Notion still need the data, and it is the fallback if the database is restructured.
- **Edits after coding.** If the user deletes fields or renames them, re-read the schema before the next batch; property names in the payload must match or the whole batch fails.
