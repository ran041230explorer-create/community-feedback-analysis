#!/usr/bin/env python3
"""Turn dataset.json + coded.jsonl into report-ready statistics and three charts.

Usage:
  python3 analyze.py --data ./work --official-authors staff_account --tz-offset 8

Outputs (in --data):
  stats.json        every number quoted in the report, with the口径 used
  summary.md        a plain-text digest to paste into your notes
  chart_weekly.png  weekly posts vs negative posts, with event annotations
  chart_breadth.png topic volume vs author breadth (bubble = comments)
  chart_response.png share of posts with a visible official reply, by month

The event annotations are read from events.json (optional):
  [{"week": "2026-10-19", "label": "10/21–24 功能下线→恢复"}, ...]
"""

import argparse
import collections
import datetime as dt
import json
import os
import re
import statistics

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

INVITE = re.compile(r"invite|invitation|邀请|c[oó]digo|code|referral|credits|拉新|注册", re.I)
CHURN = re.compile(r"cancel|unsubscrib|退订|取消订阅|cancelar|switch(ing)? to|instead of|alternativ|替代|migrat", re.I)
CJK = ("Noto Sans CJK SC", "WenQuanYi Zen Hei", "Source Han Sans SC", "PingFang SC", "Microsoft YaHei", "DejaVu Sans")


def setup_fonts():
    for f in font_manager.findSystemFonts():
        if any(k in f for k in ("NotoSansCJK", "WenQuanYi", "SourceHan")):
            font_manager.fontManager.addfont(f)
    plt.rcParams["font.sans-serif"] = list(CJK)
    plt.rcParams["axes.unicode_minus"] = False


def week_key(date_str):
    y, w, _ = dt.date.fromisoformat(date_str).isocalendar()
    return f"{y}-W{w:02d}"


def week_monday(date_str):
    d = dt.date.fromisoformat(date_str)
    return (d - dt.timedelta(days=d.weekday())).strftime("%m/%d")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="./work")
    ap.add_argument("--official-authors", default="", help="comma-separated official/staff usernames")
    ap.add_argument("--taxonomy", default=os.path.join(os.path.dirname(__file__), "taxonomy.json"))
    ap.add_argument("--events", default=None, help="optional events.json for chart annotations")
    ap.add_argument("--no-charts", action="store_true")
    args = ap.parse_args()

    dataset = {p["id"]: p for p in json.load(open(os.path.join(args.data, "dataset.json"), encoding="utf-8"))}
    coded = {}
    for line in open(os.path.join(args.data, "coded.jsonl"), encoding="utf-8"):
        r = json.loads(line)
        if "error" not in r and r["id"] in dataset:
            coded[r["id"]] = r
    official = {a.strip() for a in args.official_authors.split(",") if a.strip()}

    rows = []
    for pid, r in coded.items():
        p = dataset[pid]
        t = r["type"]
        # invite/referral noise is coded as 使用障碍 even if the model picked another type
        if r.get("is_noise") and (INVITE.search(p["title"]) or r.get("topic") == "邀请与拉新"):
            t = "使用障碍"
        rows.append((p, r, t))
    rows.sort(key=lambda x: x[0]["created_utc"])

    def has_staff(p):
        return any(c.get("author") in official for c in p.get("comments", []))

    S = {"coverage": {"dataset": len(dataset), "coded": len(coded),
                      "uncoded": len(dataset) - len(coded)}}
    S["totals"] = {"posts": len(rows), "comments": sum(p["num_comments"] for p, r, t in rows),
                   "score_sum": sum(p["score"] for p, r, t in rows),
                   "score_median": statistics.median([p["score"] for p, r, t in rows]) if rows else 0,
                   "authors": len({p["author"] for p, r, t in rows})}
    S["types"] = collections.Counter(t for p, r, t in rows).most_common()
    S["topics"] = collections.Counter(r["topic"] for p, r, t in rows).most_common()
    S["sentiment"] = collections.Counter(r["sentiment"] for p, r, t in rows).most_common()
    S["languages"] = collections.Counter(r["lang"] for p, r, t in rows).most_common()
    S["noise"] = sum(1 for p, r, t in rows if r.get("is_noise"))
    S["by_month"] = sorted(collections.Counter(p["date"][:7] for p, r, t in rows).items())

    authors = collections.Counter(p["author"] for p, r, t in rows)
    S["author_concentration"] = {"top4": sum(c for _, c in authors.most_common(4)),
                                 "top10": sum(c for _, c in authors.most_common(10)),
                                 "top4_share": round(sum(c for _, c in authors.most_common(4)) / max(len(rows), 1) * 100, 1)}

    breadth = {}
    for topic in {r["topic"] for p, r, t in rows}:
        sub = [(p, r) for p, r, t in rows if r["topic"] == topic]
        breadth[topic] = {"posts": len(sub), "authors": len({p["author"] for p, r in sub}),
                          "comments": sum(p["num_comments"] for p, r in sub),
                          "negative_pct": round(sum(1 for p, r in sub if r["sentiment"] == "负面") / len(sub) * 100)}
    S["topic_breadth"] = breadth

    for t in {t for p, r, t in rows}:
        sub = [(p, r) for p, r, t2 in rows if t2 == t]
        S.setdefault("type_stats", {})[t] = {"posts": len(sub), "authors": len({p["author"] for p, r in sub}),
                                             "comments": sum(p["num_comments"] for p, r in sub),
                                             "negative_pct": round(sum(1 for p, r in sub if r["sentiment"] == "负面") / len(sub) * 100)}

    if official:
        S["official_reply"] = {
            "all": [sum(1 for p, r, t in rows if has_staff(p)), len(rows)],
            "by_month": {m: [sum(1 for p, r, t in rows if p["date"][:7] == m and has_staff(p)),
                             sum(1 for p, r, t in rows if p["date"][:7] == m)]
                         for m in sorted({p["date"][:7] for p, r, t in rows})},
            "by_topic": {k: [sum(1 for p, r, t in rows if r["topic"] == k and has_staff(p)),
                             sum(1 for p, r, t in rows if r["topic"] == k)] for k in breadth},
        }

    weekly = collections.defaultdict(lambda: [0, 0])
    for p, r, t in rows:
        weekly[week_key(p["date"])][0] += 1
        if r["sentiment"] == "负面":
            weekly[week_key(p["date"])][1] += 1
    S["weekly"] = [{"week": w, "monday": week_monday(next(p["date"] for p, r, t in rows if week_key(p["date"]) == w)),
                    "posts": v[0], "negative": v[1]} for w, v in sorted(weekly.items())]
    S["daily_peaks"] = collections.Counter(p["date"] for p, r, t in rows).most_common(5)

    churn = [p for p, r, t in rows if CHURN.search(p["title"] + " " + p["selftext"])]
    S["churn_mentions"] = {"posts": len(churn), "authors": len({p["author"] for p in churn})}

    rp = os.path.join(args.data, "removed_posts.json")
    if os.path.exists(rp):
        removed = json.load(open(rp, encoding="utf-8"))
        # denominator = every post the collector saw (stats.json), not dataset + removed,
        # because official/announcement posts are also part of the raw pool
        sp = os.path.join(args.data, "collection_stats.json")
        prev = json.load(open(sp, encoding="utf-8")) if os.path.exists(sp) else {}
        raw = prev.get("raw_posts") or (S["coverage"]["dataset"] + len(removed))
        S["removal"] = {"raw": raw, "removed": len(removed),
                        "rate_pct": round(len(removed) / max(raw, 1) * 100, 1),
                        "by_category": dict(collections.Counter(r["category"] for r in removed)),
                        "by_month": {m: [sum(1 for r in removed if r["date"][:7] == m),
                                         sum(1 for r in removed if r["date"][:7] == m) + sum(1 for p, _, _ in rows if p["date"][:7] == m)]
                                     for m in sorted({r["date"][:7] for r in removed})}}

    json.dump(S, open(os.path.join(args.data, "stats.json"), "w"), ensure_ascii=False, indent=1, default=str)

    lines = [f"# 统计摘要（{S['totals']['posts']} 帖 / {S['totals']['comments']} 评论 / {S['totals']['authors']} 位作者）", ""]
    for key in ("types", "topics", "sentiment", "languages"):
        lines.append(f"- {key}: " + "、".join(f"{k} {v}" for k, v in S[key]))
    if "official_reply" in S:
        a, b = S["official_reply"]["all"]
        lines.append(f"- 官方可见回复覆盖: {a}/{b}（{a / b * 100:.1f}%）")
    if "removal" in S:
        lines.append(f"- 被移除帖: {S['removal']['removed']}/{S['removal']['raw']}（{S['removal']['rate_pct']}%）")
    lines.append(f"- 前 4 位作者占比: {S['author_concentration']['top4_share']}%")
    open(os.path.join(args.data, "summary.md"), "w").write("\n".join(lines))
    print("\n".join(lines))

    if args.no_charts:
        return
    setup_fonts()
    events = json.load(open(args.events, encoding="utf-8")) if args.events else []
    labels = [w["monday"] for w in S["weekly"]]
    totals = [w["posts"] for w in S["weekly"]]
    negs = [w["negative"] for w in S["weekly"]]
    fig, ax = plt.subplots(figsize=(10, 4.2), dpi=160)
    ax.bar(labels, totals, color="#C9D6E8", label="帖子数")
    ax.bar(labels, negs, color="#D9534F", width=0.45, label="其中负面")
    for i, v in enumerate(totals):
        ax.text(i, v + max(totals) * 0.015, str(v), ha="center", fontsize=8, color="#333")
    for ev in events:
        wk = ev["week"]
        if wk in [w["week"] for w in S["weekly"]]:
            idx = [w["week"] for w in S["weekly"]].index(wk)
            ax.annotate(ev["label"], (idx, totals[idx]), xytext=(max(idx - 3.2, 0), totals[idx] + max(totals) * 0.12),
                        fontsize=8.5, color="#333", arrowprops=dict(arrowstyle="->", color="#555"))
    ax.set_title("每周帖子数与负面帖数（按周一日标注）", fontsize=11)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, fontsize=9)
    ax.set_ylim(0, max(totals) * 1.3 if totals else 1)
    plt.xticks(fontsize=8)
    plt.tight_layout()
    plt.savefig(os.path.join(args.data, "chart_weekly.png"))

    fig, ax = plt.subplots(figsize=(7.5, 4.3), dpi=160)
    for k, v in breadth.items():
        color = "#D9534F" if v["negative_pct"] >= 70 else "#5B8DB8"
        ax.scatter(v["authors"], v["posts"], s=v["comments"] / 4 + 25, alpha=0.6, color=color)
        ax.annotate(f"{k}（{v['authors']}人）", (v["authors"], v["posts"]),
                    xytext=(v["authors"] + 1, v["posts"] + max(1, max(x["posts"] for x in breadth.values()) * 0.02)),
                    fontsize=8.5)
    ax.set_xlabel("独立作者数（广度）")
    ax.set_ylabel("帖子数（声量）")
    ax.set_title("议题声量 vs 广度（气泡=评论数；红色=负面≥70%）", fontsize=10.5)
    ax.spines[["top", "right"]].set_visible(False)
    plt.tight_layout()
    plt.savefig(os.path.join(args.data, "chart_breadth.png"))

    if official:
        months = list(S["official_reply"]["by_month"])
        pct = [a / b * 100 for a, b in S["official_reply"]["by_month"].values()]
        fig, ax = plt.subplots(figsize=(6.5, 3.6), dpi=160)
        ax.bar(months, pct, color="#5B8DB8", width=0.55)
        for i, (p_, (a, b)) in enumerate(zip(pct, S["official_reply"]["by_month"].values())):
            ax.text(i, p_ + 1.5, f"{p_:.1f}%\n({a}/{b})", ha="center", fontsize=9)
        ax.set_ylim(0, max(pct) * 1.25 if pct else 1)
        ax.set_title("有官方账号回复的帖子占比", fontsize=11)
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.set_yticks([])
        plt.tight_layout()
        plt.savefig(os.path.join(args.data, "chart_response.png"))
    print("charts written to", args.data)


if __name__ == "__main__":
    main()
