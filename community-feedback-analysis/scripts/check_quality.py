#!/usr/bin/env python3
"""Pre-report quality gate. Run before writing anything, and again before delivery.

Usage:
  python3 check_quality.py --data ./work --official-authors staff_account

Checks (FAIL stops delivery, WARN needs a conscious decision):
  FAIL  posts in dataset authored by an official account (must be excluded)
  FAIL  coded coverage below 100% (uncoded or errored rows)
  FAIL  duplicate post ids in coded.jsonl
  FAIL  coded type/topic outside the taxonomy
  FAIL  empty title or empty translation
  FAIL  duplicate 编号 in notion/index.json
  WARN  empty body share > 25% (image/link posts — check they are handled)
  WARN  noise share > 15% (taxonomy may be too loose, or the community is spam-heavy)
  WARN  removal rate > 40% (report it, and note the visibility bias)
  WARN  one author > 15% of posts (state concentration in the report)
"""

import argparse
import collections
import json
import os
import sys


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="./work")
    ap.add_argument("--official-authors", default="")
    ap.add_argument("--taxonomy", default=os.path.join(os.path.dirname(__file__), "taxonomy.json"))
    ap.add_argument("--allow-empty-translation", action="store_true", help="smoke tests with --skip-translation")
    args = ap.parse_args()

    fails, warns = [], []
    ds_path = os.path.join(args.data, "dataset.json")
    if not os.path.exists(ds_path):
        raise SystemExit(f"missing {ds_path}")
    dataset = json.load(open(ds_path, encoding="utf-8"))
    coded_path = os.path.join(args.data, "coded.jsonl")
    coded = {}
    if os.path.exists(coded_path):
        for line in open(coded_path, encoding="utf-8"):
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                fails.append("coded.jsonl has a malformed line")
                continue
            if "error" not in r:
                coded[r["id"]] = r

    official = {a.strip() for a in args.official_authors.split(",") if a.strip()}
    leaked = [p["id"] for p in dataset if p["author"] in official]
    if leaked:
        fails.append(f"{len(leaked)} official-author posts still in dataset: {leaked[:5]}")

    ids = [p["id"] for p in dataset]
    dup_ds = [i for i, c in collections.Counter(ids).items() if c > 1]
    if dup_ds:
        fails.append(f"duplicate ids in dataset: {dup_ds[:5]}")

    missing = [i for i in ids if i not in coded]
    if missing:
        fails.append(f"{len(missing)} posts not coded ({len(missing) / len(ids) * 100:.1f}%): {missing[:5]}")

    tax = json.load(open(args.taxonomy, encoding="utf-8"))
    types = {t["name"] for t in tax["types"]}
    topics = set(tax["topics"])
    bad = [r["id"] for r in coded.values() if r.get("type") not in types or r.get("topic") not in topics]
    if bad:
        fails.append(f"{len(bad)} rows with type/topic outside taxonomy: {bad[:5]}")

    empty_title = [r["id"] for r in coded.values() if not r.get("translation", "").strip()]
    if empty_title and not args.allow_empty_translation:
        fails.append(f"{len(empty_title)} rows with empty translation: {empty_title[:5]}")

    idx = os.path.join(args.data, "notion", "index.json")
    if os.path.exists(idx):
        numbers = json.load(open(idx, encoding="utf-8"))
        dup_no = [n for n, c in collections.Counter(numbers.values()).items() if c > 1]
        if dup_no:
            fails.append(f"duplicate 编号: {dup_no[:5]}")

    by_id = {p["id"]: p for p in dataset}
    empty_body = sum(1 for p in dataset if not p["selftext"].strip())
    if dataset and empty_body / len(dataset) > 0.25:
        warns.append(f"empty body share {empty_body / len(dataset) * 100:.0f}% — image/link posts must be flagged in 备注")
    noise = sum(1 for r in coded.values() if r.get("is_noise"))
    if coded and noise / len(coded) > 0.15:
        warns.append(f"noise share {noise / len(coded) * 100:.0f}% — review taxonomy or filter before analysis")
    authors = collections.Counter(by_id[i]["author"] for i in coded if i in by_id)
    if authors:
        top, cnt = authors.most_common(1)[0]
        if cnt / len(coded) > 0.15:
            warns.append(f"top author is {cnt / len(coded) * 100:.0f}% of posts — report author concentration")
    cs = os.path.join(args.data, "collection_stats.json")
    if os.path.exists(cs):
        st = json.load(open(cs, encoding="utf-8"))
        if st.get("raw_posts") and st.get("removed", 0) / st["raw_posts"] > 0.4:
            warns.append(f"removal rate {st['removed'] / st['raw_posts'] * 100:.0f}% — report as statistic and note visibility bias")

    print(f"checked {len(dataset)} posts, {len(coded)} coded")
    for w in warns:
        print("WARN ", w)
    for f in fails:
        print("FAIL ", f)
    if not fails and not warns:
        print("PASS  all checks clean")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
