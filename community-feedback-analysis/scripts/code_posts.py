#!/usr/bin/env python3
"""Code every post in dataset.json with an LLM: type, topic, sentiment, language,
noise flag, comment summary, notes, and a full Chinese translation.

Requires OPENAI_API_KEY / OPENAI_API_BASE (most managed environments preset them; set CODING_MODEL to a model your environment provides).

Usage:
  python3 code_posts.py --data ./work --taxonomy ./taxonomy.json --workers 3
  python3 code_posts.py --data ./work --limit 5 --order oldest --skip-translation   # smoke test

Behaviour:
  - appends to coded.jsonl and resumes after an interruption (dedupes by post id)
  - retries each post up to 4 times with backoff; failures are written as {"id":..,"error":..}
    and can be re-run later because resume skips only successful rows
  - long bodies are split into ~1600-char chunks and translated chunk by chunk
  - concurrency above 4 tends to trigger provider errors; 3 is the safe default
"""

import argparse
import json
import os
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from openai import OpenAI

DEFAULT_MODEL = os.environ.get("CODING_MODEL", "gpt-4o-mini")
MAX_BODY = 3500      # chars sent to the classifier
COMMENT_LIMIT = 30   # top comments by score included in the prompt
CHUNK = 1600         # chars per translation chunk


def chat_json(client, model, system, user, schema, max_tokens=1600, effort="low"):
    resp = client.chat.completions.create(
        model=model,
        messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        response_format={"type": "json_schema", "json_schema": {"name": "out", "strict": True, "schema": schema}},
        max_completion_tokens=max_tokens,
        extra_body={"reasoning": {"effort": effort}},
    )
    return json.loads(resp.choices[0].message.content)


def chat_text(client, model, system, user, max_tokens=2500, effort="none"):
    resp = client.chat.completions.create(
        model=model,
        messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        max_completion_tokens=max_tokens,
        extra_body={"reasoning": {"effort": effort}},
    )
    return (resp.choices[0].message.content or "").strip()


def chunks(text, size=CHUNK):
    paras, out, cur = re.split(r"\n\s*\n", text), [], ""
    for p in paras:
        if len(cur) + len(p) + 2 > size and cur:
            out.append(cur)
            cur = p
        else:
            cur = (cur + "\n\n" + p).strip() if cur else p
    if cur:
        out.append(cur)
    final = []
    for c in out:
        while len(c) > size * 2:
            final.append(c[: size * 2])
            c = c[size * 2:]
        final.append(c)
    return final


def translate(client, model, cfg, title, body):
    t_sys = cfg["translate_system"]
    t_title = chat_text(client, model, t_sys, f"把下面的帖子标题译成简体中文，只输出译文：\n{title}", max_tokens=300)
    if not body.strip():
        return f"【标题】{t_title}\n（该帖为链接/图片帖，无正文）"
    parts = chunks(body)
    outs = []
    for i, c in enumerate(parts):
        pre = f"（这是帖子的第 {i + 1}/{len(parts)} 部分，请只翻译本部分内容）\n" if len(parts) > 1 else ""
        outs.append(chat_text(client, model, t_sys, pre + "把下面的帖子内容完整译成简体中文：\n" + c))
    return f"【标题】{t_title}\n\n" + "\n\n".join(outs)


def digest(comments, limit=9000):
    if not comments:
        return "（无评论）"
    lines = []
    for c in comments[:COMMENT_LIMIT]:
        body = c["body"].replace("\n", " ")
        if len(body) > 500:
            body = body[:500] + "…"
        mark = "（楼主）" if c.get("is_submitter") else ""
        lines.append(f"[{c.get('score', 0)}赞]{mark}{c.get('author')}: {body}")
    return "\n".join(lines)[:limit]


def build_prompt(cfg, p):
    body = p["selftext"]
    excerpt = body[:MAX_BODY] + ("…（正文过长，已截断用于分类）" if len(body) > MAX_BODY else "")
    types = "\n".join(f"- {t['name']}：{t['definition']}" for t in cfg["types"])
    return f"""帖子标题：{p['title']}
标签：{p.get('flair')}｜点赞 {p.get('score')}｜评论 {p.get('num_comments')}｜发布时间 {p.get('created_local')}
链接：{p.get('permalink')}
正文：
{excerpt if excerpt.strip() else '（无正文，可能是图片/链接帖）'}
评论区（按赞数排序，最多 {COMMENT_LIMIT} 条）：
{digest(p.get('comments', []))}

问题类型定义（只能选一个主类型）：
{types}
判定优先级：{' > '.join(cfg['type_priority'])}。若帖子同时具备多种特征，选最贴近作者主要意图的那一个，并在 type_reason 说明。

主题只能从以下列表中选择：{'、'.join(cfg['topics'])}。

请输出：
1) lang：帖子主要语言代码（en/pt/es/zh/ja/ko/other）。
2) type：主类型。
3) type_reason：不超过 40 字的中文判定理由。
4) sentiment：作者对产品的整体情绪，{ '/'.join(cfg['sentiment']) } 之一。
5) topic：最贴近的主题。
6) is_noise：{cfg['noise_rule']}
7) comment_summary：用中文总结评论区（讨论焦点、情绪、对产品的诉求、是否有官方回应），150–300 字；无评论写“无评论”。
8) note：中文备注，写前面字段未覆盖但重要的信息（具体金额/套餐、影响范围、是否付费用户、图片内容、疑似刷屏、可跟进线索），不超过 120 字。"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="./work")
    ap.add_argument("--taxonomy", default=os.path.join(os.path.dirname(__file__), "taxonomy.json"))
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--order", choices=["recent", "oldest"], default="recent")
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--skip-translation", action="store_true")
    args = ap.parse_args()

    cfg = json.load(open(args.taxonomy, encoding="utf-8"))
    dataset = json.load(open(os.path.join(args.data, "dataset.json"), encoding="utf-8"))
    out_path = os.path.join(args.data, "coded.jsonl")

    done, failed = set(), set()
    if os.path.exists(out_path):
        for line in open(out_path, encoding="utf-8"):
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            (failed if "error" in r else done).add(r["id"])

    todo = [p for p in dataset if p["id"] not in done]
    todo.sort(key=lambda p: p["created_utc"], reverse=(args.order == "recent"))
    if args.limit:
        todo = todo[: args.limit]
    print(f"to code {len(todo)} (done {len(done)}, retrying {len(failed)})", flush=True)
    if not todo:
        return

    schema = {
        "type": "object",
        "properties": {
            "lang": {"type": "string"},
            "type": {"type": "string", "enum": [t["name"] for t in cfg["types"]]},
            "type_reason": {"type": "string"},
            "sentiment": {"type": "string", "enum": cfg["sentiment"]},
            "topic": {"type": "string", "enum": cfg["topics"]},
            "is_noise": {"type": "boolean"},
            "comment_summary": {"type": "string"},
            "note": {"type": "string"},
        },
        "required": ["lang", "type", "type_reason", "sentiment", "topic", "is_noise", "comment_summary", "note"],
        "additionalProperties": False,
    }

    client = OpenAI()
    lock, ok = threading.Lock(), 0

    def work(p):
        last = None
        for attempt in range(4):
            try:
                r = chat_json(client, args.model, cfg["classify_system"], build_prompt(cfg, p), schema)
                if not args.skip_translation:
                    r["translation"] = translate(client, args.model, cfg, p["title"], p["selftext"])
                r["id"] = p["id"]
                return r
            except Exception as exc:
                last = exc
                time.sleep(2 * (attempt + 1))
        return {"id": p["id"], "error": str(last)}

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(work, p): p for p in todo}
        for fut in as_completed(futures):
            r = fut.result()
            with lock:
                with open(out_path, "a", encoding="utf-8") as fh:
                    fh.write(json.dumps(r, ensure_ascii=False) + "\n")
                ok += 1
                status = "ERR" if "error" in r else f"{r.get('type')}/{r.get('topic')}"
                print(f"{ok}/{len(todo)} {r['id']} {status}", flush=True)

    errors = sum(1 for line in open(out_path, encoding="utf-8") if '"error"' in line)
    print(f"finished; rows with errors in file: {errors} — rerun the same command to retry them")


if __name__ == "__main__":
    main()
