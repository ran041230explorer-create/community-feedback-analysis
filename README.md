# 社区反馈分析工作流 · Community Feedback Analysis Workflow

把一个社区里零散的发帖、评论和抱怨，整理成一份有数据支撑、能直接开会用的洞察报告。

Turn scattered posts, comments and complaints into an evidence-backed report you can take straight into a meeting.

> **已经完整跑过一次。** [examples/ai-agent-community-2026q3](examples/ai-agent-community-2026q3) 是一份真实案例：某 AI 智能体产品的 Reddit 社区，2026 年 9–11 月，839 条帖子、5,677 条评论、251 位作者。台账、10 页报告、三张图都在，产品名与个人信息已脱敏。你可以先看结果，再决定要不要用。


---

## 中文

### 这个工作流是什么

社区每天产生几百条声音，人工读完不现实，读完也很难说清"到底什么最重要、先处理哪一件"。这个工作流把这件事拆成四步：

1. **收集**——把指定时间段内的公开帖子和评论抓取下来，去掉官方公告、广告和被删除的内容。
2. **逐条打标签**——每条帖子标上问题类型（问题报告 / 产品建议 / 学习需求 / 使用障碍 / 应用案例 / 情绪与沟通）、主题、情绪、语言，并附上完整中文翻译和评论区摘要。
3. **用数字看清全貌**——讨论量怎么变化、哪些议题最热、负面占多少、官方回应覆盖了多少、谁在集中发声。
4. **写成报告**——先给框架，确认后写正文：几条带数字的核心判断、四到六个发现、优先级排序、下一步动作，以及一篇可以直接发布的社区回应草稿。

整个过程由 Manus 自动完成，人负责判断：定分类、看框架、改结论。

### 跑出来是什么样

案例里有三个结论，能说明这套方法在解决什么：

- **功能恢复之后，抱怨反而更多。** 聊天模式相关帖 351 条，其中 272 条（77%）发生在功能恢复之后，92% 是负面。用户不满的对象，从"你把功能拿走了"变成了"为什么用一次这么贵"。
- **声量最大的议题，不一定覆盖最多的人。** 聊天模式有 351 帖，只来自 45 位作者，前 4 位就发了 135 帖；计费与额度只有 113 帖，却来自 67 位作者。按帖子数排优先级，会被少数高频用户牵着走。
- **回复率断崖，但断得不均匀。** 官方回复率从 9 月的 56.3% 掉到 11 月的 2.6%，可故障和退款帖约一半有人回复，政策类只有 3.4%。团队不是不回，是遇到需要统一口径的问题时没法回。

完整报告见 [examples/ai-agent-community-2026q3/report.pdf](examples/ai-agent-community-2026q3/report.pdf)。


### 能用在什么地方

- **定期复盘**：季度或月度的社区健康度回顾。
- **变更之后**：产品改版、功能下线、定价调整后，看用户真实反应和情绪走向。
- **上线之前**：新功能发布前，摸清用户最常问什么、最容易卡在哪。
- **竞品讨论**：用户在拿你和谁比、犹豫什么、准备换去哪里。
- **用户故事**：谁真的用出了成果，有具体场景和数字，值不值得联系。
- **多语言社区**：哪个语种的用户在说话，却被官方忽略了。

### 你会拿到什么

| 产出 | 内容 |
|---|---|
| 反馈台账 | 每条帖子一行：原文、中文翻译、类型、情绪、评论摘要、原帖链接。可按主题、情绪、日期筛选 |
| 分析报告 | 8–10 页：开头几条带数字的判断，中间四到六个发现，后面是优先级、下一步和回应草稿 |
| 三张图 | 讨论量随时间的变化、各议题的声量与参与人数、官方回应的覆盖情况 |
| 社区回应草稿 | 针对最紧迫的那个议题，一篇可以直接发布的说明（含中英对照） |

### 怎么用（不需要写代码）

1. **说清楚需求**：告诉 Manus 要分析哪个社区、哪段时间、哪些账号算官方账号。例如"分析 r/example 从 9 月到 11 月的用户反馈，官方账号是 xxx"。
2. **先看框架**：它会先给一版报告框架——每章写什么、用什么数据。这一步最值得花时间，改框架比改正文便宜得多。
3. **再看初稿**：重点看三件事——数字对不对、结论是不是你想说的、建议的语气是否合适。
4. **定稿导出**：报告导成 PDF，台账导成 CSV，方便发给不用 Notion 的同事。

### 怎么判断一份报告好不好

- 每个结论都能点回原帖，而不是"很多用户表示"。
- 说"多少人"而不是"多少帖"——一个人发五十条，不等于五十个人的意见。
- 除了负面情绪，也说清楚哪批人还没失望，那是最值得争取的人。
- 建议落到具体角色、时间和完成标志，而不是"加强沟通"。
- 拿不准的地方标成"用户说法"，不写成事实。

### 给技术同事

五条命令跑完全流程，详细说明见 `community-feedback-analysis/SKILL.md`：

```bash
cd community-feedback-analysis
python3 scripts/collect_reddit.py --subreddit example_sub --start 2026-09-01 --end 2026-11-28 \
  --out ./work --official-authors staff_account
python3 scripts/code_posts.py --data ./work --workers 3
python3 scripts/analyze.py --data ./work --official-authors staff_account
python3 scripts/check_quality.py --data ./work --official-authors staff_account
```

需要 Python 3、`openai` 和 `matplotlib`；采集用公开归档，不需要密钥；打标签需要一个可用的模型接口（通过 `CODING_MODEL` 指定）。换到 Discord、论坛或应用商店评论时，只要把数据整理成同样的字段结构，后面全部复用。

### 使用前请注意

- 只处理公开内容；以官方身份发言必须由团队授权，不要用个人账号代替。
- 台账里有用户昵称，对外分享前先做匿名化处理。
- 被删除的帖子在公开数据里看不到，删帖率只能作为参考，不能当作完整事实。
- 工具产出需要人复核：分类会出错，数字要抽查，结论要自己判断。

---

## English

### What this workflow is

A community produces hundreds of posts a week. Reading all of them is unrealistic, and even after reading it is hard to say which issue matters most. This workflow splits the job into four steps:

1. **Collect** public posts and comments for a given period, excluding official announcements, ads and removed content.
2. **Code every post** with a problem type (bug report / product suggestion / learning need / usage blocker / showcase / sentiment and communication), topic, sentiment and language, plus a full Chinese translation and a comment-thread summary.
3. **Quantify the picture**: how volume moves, which topics dominate, how negative it is, how often staff reply, and who is posting most.
4. **Write the report**: a framework first, then the draft — a few numbered judgements, four to six findings, a priority ranking, next steps, and a ready-to-publish community reply.

Manus does the mechanical work. People make the judgements: defining categories, approving the framework, revising conclusions.

### Where it helps

- **Recurring reviews** — a quarterly or monthly community health check.
- **After a change** — what users actually said after a redesign, a feature removal or a pricing update.
- **Before a launch** — the questions users ask most and where they get stuck.
- **Competitive talk** — who users compare you with, what makes them hesitate, where they consider leaving.
- **User stories** — who built something real, with a concrete scenario and numbers.
- **Multilingual communities** — which language group is speaking and being overlooked.

### What you get

| Output | Contents |
|---|---|
| Feedback ledger | one row per post: original text, Chinese translation, type, sentiment, comment summary, source link; filterable by topic, sentiment and date |
| Analysis report | 8–10 pages: numbered judgements up front, four to six findings, then priorities, next steps and a reply draft |
| Three charts | volume over time, topic volume vs. number of participants, share of posts with a staff reply |
| Community reply | a publishable response on the most urgent topic, with Chinese and English versions |

### How to use it (no coding needed)

1. **State the request** — which community, which period, which accounts count as official. For example: "analyze r/example from September to November; official account is xxx".
2. **Review the framework first** — it lists each section and the evidence behind it. This is where your time is best spent; changing a framework is much cheaper than rewriting a draft.
3. **Then review the draft** — check three things: are the numbers right, are these the conclusions you want to make, is the tone appropriate.
4. **Export** — the report as PDF, the ledger as CSV, so colleagues without Notion can use it too.

### What a good report looks like

- Every claim links back to a source post, not "many users said".
- It counts people, not posts — one person posting fifty times is not fifty opinions.
- Besides the frustration, it names who has not given up yet; those are the people worth winning back.
- Recommendations name a role, a timeline and a completion signal, not "improve communication".
- Anything unverified is labelled as a user claim, never stated as fact.

### For technical colleagues

Five commands run the whole pipeline; details in `community-feedback-analysis/SKILL.md`:

```bash
cd community-feedback-analysis
python3 scripts/collect_reddit.py --subreddit example_sub --start 2026-09-01 --end 2026-11-28 \
  --out ./work --official-authors staff_account
python3 scripts/code_posts.py --data ./work --workers 3
python3 scripts/analyze.py --data ./work --official-authors staff_account
python3 scripts/check_quality.py --data ./work --official-authors staff_account
```

Requires Python 3, `openai` and `matplotlib`. Collection uses a public archive and needs no credentials; coding needs a model endpoint, set through `CODING_MODEL`. To adapt it to Discord, a forum or app-store reviews, reshape the data into the same fields and everything downstream still works.

### Before you start

- Only public content is processed. Speaking as the company requires team authorisation; never stand in with a personal account.
- The ledger contains usernames. Anonymise it before sharing outside the team.
- Removed posts are invisible in public data, so the removal rate is a reference point, not a complete fact.
- Tool output needs human review: classifications contain errors, numbers need spot checks, conclusions are yours to make.

---

## 仓库内容 / Repository layout

```
community-feedback-analysis/              仓库根目录 / repository root
├── README.md                             本文件 / this file
├── examples/                             真实案例 / a real run
│   └── ai-agent-community-2026q3/        839 条帖子、报告、台账、图表
└── community-feedback-analysis/          技能本体 / the workflow itself
    ├── SKILL.md                          给 AI 读的操作说明 / operating instructions for the agent
    ├── scripts/                          自动化脚本 / automation scripts
    ├── references/                       编码、报告、台账的规范 / coding, reporting and ledger guidelines
    └── templates/                        报告框架模板 / report framework template
```
