#!/usr/bin/env python3
"""Build notion-create-pages payload files (10 pages each) from coded feedback.

Usage:
  python3 build_notion_payload.py --data ./work --data-source collection://xxxx --out ./work/notion
  python3 build_notion_payload.py --data ./work --data-source ... --schema ledger_schema.json

Every page gets:
  properties  mapped from ledger_schema.json (edit it to match your database)
  content     a short Notion body: topic / sentiment / language / noise flag + source link

Numbering ("编号") is "MM/DD-序号", sequence restarts each day, computed on created_utc
order so the number is stable across reruns. index.json records id -> 编号.

Writing the payloads is a separate step (needs the Notion MCP); see references/notion-ledger.md.
"""

import argparse
import collections
import json
import os

DEFAULT_SCHEMA = {
    "data_source": "",
    "batch_size": 10,
    "properties": {
        "title": "标题",
        "author": "用户名称",
        "number": "编号",
        "date": "日期",
        "url": "链接",
        "body": "原文",
        "translation": "原文-中文翻译",
        "type": "问题类型",
        "score": "点赞量",
        "num_comments": "评论量",
        "comment_summary": "评论区总结",
        "note": "备注",
        "status": "状态",
        "status_value": "已归类",
    },
    "page_body": True,
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="./work")
    ap.add_argument("--out", default=None)
    ap.add_argument("--schema", default=None, help="JSON file overriding DEFAULT_SCHEMA")
    ap.add_argument("--data-source", default=None, help="collection://... target database")
    ap.add_argument("--batch-size", type=int, default=None)
    args = ap.parse_args()

    schema = json.loads(json.dumps(DEFAULT_SCHEMA))
    if args.schema:
        override = json.load(open(args.schema, encoding="utf-8"))
        schema.update({k: v for k, v in override.items() if k != "properties"})
        schema["properties"].update(override.get("properties", {}))
    if args.data_source:
        schema["data_source"] = args.data_source
    if args.batch_size:
        schema["batch_size"] = args.batch_size
    if not schema["data_source"]:
        raise SystemExit("pass --data-source collection://... (or set data_source in the schema file)")

    dataset = {p["id"]: p for p in json.load(open(os.path.join(args.data, "dataset.json"), encoding="utf-8"))}
    coded = {}
    for line in open(os.path.join(args.data, "coded.jsonl"), encoding="utf-8"):
        r = json.loads(line)
        if "error" not in r and r["id"] in dataset:
            coded[r["id"]] = r

    rows = sorted(((dataset[i], coded[i]) for i in coded), key=lambda x: x[0]["created_utc"])
    counters, numbers = collections.Counter(), {}
    for p, r in rows:
        d = p["date"]
        counters[d] += 1
        numbers[p["id"]] = f"{d[5:7]}/{d[8:10]}-{counters[d]:03d}"

    out_dir = args.out or os.path.join(args.data, "notion")
    os.makedirs(out_dir, exist_ok=True)
    prop = schema["properties"]
    batches, batch = [], []
    for p, r in rows:
        props = {
            prop["title"]: p["title"],
            prop["author"]: p["author"],
            prop["number"]: numbers[p["id"]],
            prop["date"]: {"start": p["created_local"], "is_datetime": 1},
            prop["url"]: p["permalink"],
            prop["body"]: p["selftext"],
            prop["translation"]: r.get("translation", ""),
            prop["type"]: r["type"],
            prop["score"]: p["score"],
            prop["num_comments"]: p["num_comments"],
            prop["comment_summary"]: r.get("comment_summary", ""),
            prop["note"]: r.get("note", ""),
            prop["status"]: schema["properties"]["status_value"],
        }
        page = {"properties": props}
        if schema.get("page_body"):
            flags = [f"主题：{r['topic']}", f"情绪：{r['sentiment']}", f"语言：{r['lang']}"]
            if r.get("is_noise"):
                flags.append("噪音：是")
            page["content"] = " ｜ ".join(flags) + f"\n\n原帖：{p['permalink']}"
        batch.append(page)
        if len(batch) >= schema["batch_size"]:
            batches.append(batch)
            batch = []
    if batch:
        batches.append(batch)

    for i, b in enumerate(batches):
        payload = {"parent": {"data_source_id": schema["data_source"], "type": "data_source_id"}, "pages": b}
        json.dump(payload, open(os.path.join(out_dir, f"payload_{i:03d}.json"), "w"), ensure_ascii=False)
    json.dump(numbers, open(os.path.join(out_dir, "index.json"), "w"), ensure_ascii=False, indent=1)
    print(f"{len(rows)} rows -> {len(batches)} payload files in {out_dir}")
    print("write them with the Notion MCP in batches of 10, then record page ids in written.json")


if __name__ == "__main__":
    main()
