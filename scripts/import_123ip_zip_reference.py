#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 123ip-us-zip-reference-v2.csv 转成 dict/zip_city.tsv（zip / city / state / county / county_fips）。

为什么有这个脚本：
  `scripts/build_zip_dict.py` 走 GeoNames（CC BY 4.0，非 USPS preferred city）。
  2026-11-01 那次月度刷新把 dict/zip_city.tsv 写成 0 行（提交 60d0a73），
  本脚本用**已经在仓里的 123ip 参考表**重建，并把行数守卫（build_zip_dict.py 里的
  `--min-rows` / 默认 41489）作为落盘前的硬闸门。

来源：ip9988001/world-map-data-test · data/reference-tables/123ip-us-zip-reference/
     123ip-us-zip-reference-v2.csv（41,692 行；列 zip,city_primary,city_confirmed,
     state_abbr,state_name,county,county_fips,county_confirmed,in_zcta,sources,flags）

用法：
  python3 scripts/import_123ip_zip_reference.py --src /tmp/123ip-us-zip-reference-v2.csv
  # 校验不通过 -> 退出码 2，不落盘
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
from collections import Counter

OUT_TSV = "dict/zip_city.tsv"
OUT_STATS = "dict/zip_city.stats.json"
OUT_README = "dict/README.md"

RX_ZIP = re.compile(r"^\d{5}$")
RX_ST = re.compile(r"^[A-Z]{2}$")
RX_FIPS = re.compile(r"^\d{5}$")
MIN_ROWS = 41489  # 口径：不得低于 2026-10-12 版本（c2e3c5e）的 41,488 数据行 + 1


def load(src: str):
    import csv

    rows = []
    with open(src, encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh):
            rows.append({
                "zip": (r.get("zip") or "").strip(),
                "city": (r.get("city_primary") or "").strip(),
                "state": (r.get("state_abbr") or "").strip().upper(),
                "county": (r.get("county") or "").strip(),
                "county_fips": (r.get("county_fips") or "").strip(),
                "city_confirmed": (r.get("city_confirmed") or "").strip(),
                "county_confirmed": (r.get("county_confirmed") or "").strip(),
                "flags": (r.get("flags") or "").strip(),
            })
    return rows


def validate(rows):
    bad = {"zip_shape": [], "state_shape": [], "fips_shape": []}
    seen = Counter()
    for r in rows:
        if not RX_ZIP.match(r["zip"]):
            bad["zip_shape"].append(r)
        if r["state"] and not RX_ST.match(r["state"]):
            bad["state_shape"].append(r)
        if r["county_fips"] and not RX_FIPS.match(r["county_fips"]):
            bad["fips_shape"].append(r)
        seen[r["zip"]] += 1
    dups = {k: v for k, v in seen.items() if v > 1}
    no_state = [r for r in rows if not r["state"]]
    return bad, dups, no_state


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", default=OUT_TSV)
    ap.add_argument("--min-rows", type=int, default=MIN_ROWS)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)

    rows = load(a.src)
    bad, dups, no_state = validate(rows)
    n = len(rows)
    print(f"[src] {a.src}  行数={n:,}")
    print(f"[check] zip 形态非法 {len(bad['zip_shape'])}｜state 形态非法 {len(bad['state_shape'])}｜"
          f"county_fips 形态非法 {len(bad['fips_shape'])}｜zip 重复 {len(dups)}｜state 为空 {len(no_state)}")
    if bad["zip_shape"]:
        print("  样例(zip):", [(r["zip"], r["city"]) for r in bad["zip_shape"][:5]])
    if no_state:
        print("  样例(state 空):", [(r["zip"], r["city"], r["flags"]) for r in no_state[:5]])

    # ---- 行数守卫（与 scripts/build_zip_dict.py 同一判据）----
    old = 0
    try:
        with open(a.out, encoding="utf-8") as fh:
            old = max(sum(1 for _ in fh) - 1, 0)
    except FileNotFoundError:
        old = 0
    if n < a.min_rows or n < old:
        print(f"[guard] 拒绝落盘：旧行数={old:,} 新行数={n:,} 下限={a.min_rows:,}"
              f" 原因={'低于下限' if n < a.min_rows else '少于现有表'}", file=sys.stderr)
        return 2

    lines = ["zip\tcity\tstate\tcounty\tcounty_fips"]
    for r in rows:
        lines.append("\t".join([r["zip"], r["city"], r["state"], r["county"], r["county_fips"]]))
    blob = ("\n".join(lines) + "\n").encode("utf-8")
    h16 = hashlib.sha256(blob).hexdigest()[:16]
    if a.dry_run:
        print(f"[dry-run] 将写入 {n:,} 行 sha256_16={h16}")
        return 0

    with open(a.out, "wb") as fh:
        fh.write(blob)
    no_city = sum(1 for r in rows if not r["city"])
    no_fips = sum(1 for r in rows if not r["county_fips"])
    stats = {"zip": n, "sha256_16": h16, "generated": time.strftime("%Y-%m-%d %H:%M:%S"),
             "multi_county": 0, "no_city": no_city, "no_fips": no_fips,
             "source": "123ip-us-zip-reference-v2.csv", "no_state": len(no_state)}
    json.dump(stats, open(OUT_STATS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"[write] {a.out} 行数={n:,} bytes={len(blob):,} sha256_16={h16}")
    print(f"[write] {OUT_STATS} {json.dumps(stats, ensure_ascii=False)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
