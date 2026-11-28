# Coding guide

## Contents

1. Deriving the taxonomy
2. The six problem types
3. Noise rules
4. Field definitions
5. Prompt and model settings
6. Quality sampling
7. Failure patterns

## 1. Deriving the taxonomy

Read 50–100 posts before writing any prompt. Sort them into topics as a human would, then check that each topic has at least 20 posts; merge the tail into "其他". A workable taxonomy has 8–12 topics: fewer and everything collapses into "complaints", more and the table becomes unreadable.

Typical topics for an AI product community (adjust per product):

| Topic | Covers |
|---|---|
| 计费与额度 | credits, pricing, plan limits, unexpected consumption |
| 核心功能变更 | removal, restriction or redesign of a headline feature |
| 邀请与拉新 | invite codes, referral links, free-credit campaigns |
| 稳定性与故障 | outages, errors, degraded output, data loss |
| 功能缺失与体验 | missing features, UX friction |
| 账号与退款 | suspension, login, cancellation, refunds |
| 社区治理与信任 | moderation, censorship claims, trust in the company |
| 应用与工作流分享 | showcases, workflows, templates |
| 选型与对比 | comparisons with competitors, "should I switch" |
| 其他 | everything that does not fit |

Topics must describe **what the post is about**, not how it feels. "Angry post about credits" and "polite post about credits" share one topic and differ in sentiment.

## 2. The six problem types

Pick one primary type per post, in this priority order when several apply:

**应用案例 > 问题报告 > 使用障碍 > 产品建议 > 学习需求 > 情绪与沟通**

| Type | Definition | Edge cases |
|---|---|---|
| 问题报告 | reports a fault: task interrupted, page broken, credits deducted unexpectedly, account suspended, output clearly wrong | if the user cannot tell whether it is a bug or a policy, still 问题报告 when they describe abnormal behaviour |
| 使用障碍 | wants to use the product but is blocked: cannot find entry, paywall, out of credits, invite code fails, refund/support loop | invite-code begging and referral spam go here, flagged as noise |
| 产品建议 | proposes a feature, pricing change, policy change or UX improvement | includes "bring back X" campaigns when they argue for a change |
| 学习需求 | asks how to do something, best practice, tutorial, or which plan/tool fits | comparisons count here unless the post is mainly a complaint |
| 应用案例 | shares a finished work, workflow or result | only when the author describes what they built and what happened |
| 情绪与沟通 | venting, mobilising, judging the company's communication, with no concrete actionable ask | hashtag campaigns with no specific demand land here; campaigns with a demand are 产品建议 |

The distinction that matters most in reporting: **问题报告 and 使用障碍 are support work; 产品建议 and 情绪与沟通 are policy work.** They need different owners and different response times.

## 3. Noise rules

Mark `is_noise: true` for: invite-code drops with no content, referral links, repeated slogans, empty posts with no discussion value, pure spam. Keep them in the ledger (they are evidence of channel disorder) but exclude them from topic rankings and from "community demand" counts.

Two traps:

- Invite spam inflates whichever topic it lands in. Force these to 使用障碍 and note 【噪音】.
- Mobilisation posts repeat the same demand dozens of times. They are not noise — they are a campaign. Count them, but always report author concentration alongside.

## 4. Field definitions

| Field | Rule |
|---|---|
| lang | primary language code (`en`, `pt`, `es`, `zh`, `ja`, `ko`, `other`) |
| type | one of the six |
| type_reason | ≤40 Chinese characters, the deciding signal |
| sentiment | 负面 / 中性 / 正面 / 混合 — the author's attitude to the product, not the community's |
| topic | one of the taxonomy topics |
| is_noise | boolean, see above |
| comment_summary | 150–300 Chinese characters: focus, mood, demands, whether staff replied; "无评论" when empty |
| note | ≤120 characters of what the other fields miss: amounts, plan names, whether the user pays, image content, follow-up leads |
| translation | complete Chinese translation, title plus body, never a summary; chunk long posts and translate chunk by chunk |

## 5. Prompt and model settings

Use a strict JSON schema (`response_format: json_schema, strict: true`) so rows never need repair. Give the model the post title, flair, score, comment count, time, link, the first ~3,500 characters of body, and the top 30 comments by score — comments often contain the real complaint.

Settings that held up in practice:

- model: the current fast coding model (see the `builtin-llm-models` skill for the live catalogue)
- `reasoning.effort: "low"` for classification, `"none"` for translation
- `max_completion_tokens` around 1,600 for classification, 2,500 per translation chunk
- concurrency 3; above 4 the provider starts returning scattered failures
- chunk long bodies at ~1,600 characters on paragraph boundaries

Ask the model to say "未说明" rather than infer. An invented plan name or amount will end up in the report.

## 6. Quality sampling

After batch coding, pull 30 random rows and compare with the source. Record:

- type agreement (target ≥85%)
- topic agreement (target ≥80%)
- sentiment agreement (target ≥85%)

Put the numbers in the methods section. Disagreements cluster on two boundaries — 使用障碍 vs 问题报告, and 产品建议 vs 情绪与沟通 — so check those deliberately.

## 7. Failure patterns

| Symptom | Cause | Fix |
|---|---|---|
| scattered `NoneType` errors, ~10% of rows | concurrency too high or provider hiccup | rerun the same command; resume skips successes |
| empty or truncated translation | body longer than the chunk limit | lower `CHUNK`, or increase `max_completion_tokens` |
| everything coded 情绪与沟通 | type priority missing from the prompt | include the priority line verbatim |
| official posts in the dataset | filtered by flair only | pass `--official-authors` and re-collect |
| topic drift between batches | taxonomy edited mid-run | freeze the taxonomy before coding; recode all rows if it changes |
