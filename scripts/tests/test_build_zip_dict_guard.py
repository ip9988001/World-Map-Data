#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""`scripts/build_zip_dict.py` 行数只增不减闸门的最小自测。

三种情形（对应派单要求）：
  1. 正常       —— 新表行数 ≥ 硬下限 且 ≥ 现有表 → 落盘，退出码 0
  2. 模拟 100 行 —— 现有表 200 行，新 100 行 → 拒绝，退出码 3，现有文件一个字节都不动
  3. 空文件     —— 新 0 行（2026-11-01 事故现场）→ 拒绝，退出码 3

跑法：python3 -m pytest scripts/tests/test_build_zip_dict_guard.py -q
     python3 scripts/tests/test_build_zip_dict_guard.py      # 无 pytest 也能跑
"""
from __future__ import annotations

import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SCRIPT = os.path.join(ROOT, "scripts", "build_zip_dict.py")


def _load_module():
    spec = importlib.util.spec_from_file_location("build_zip_dict", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["build_zip_dict"] = mod
    spec.loader.exec_module(mod)
    return mod


def _us_txt(path, n_places):
    """造一个最小 GeoNames US.txt：每个邮编 n 个地名（制表符分隔，无表头）。"""
    with open(path, "w", encoding="utf-8") as fh:
        for i in range(n_places):
            zc = "%05d" % (10000 + i)
            fh.write("\t".join(["US", zc, "Place%d" % i, "New York", "NY",
                                "Albany", "001"]) + "\n")
    return path


def _rows_in(path):
    with open(path, encoding="utf-8") as fh:
        return max(sum(1 for _ in fh) - 1, 0)


def case_normal(tmp):
    mod = _load_module()
    src = _us_txt(os.path.join(tmp, "US.txt"), 5)
    out = os.path.join(tmp, "zip_city.tsv")
    readme = os.path.join(tmp, "README.md")
    rc = mod.main(["--src", src, "--out", out, "--readme", readme, "--min-rows", "3"])
    assert rc == 0, rc
    assert _rows_in(out) == 5, _rows_in(out)
    assert os.path.getsize(readme) > 200
    # 再跑一次同数据：仍是 5 行，通过（不小于现有表）
    rc = mod.main(["--src", src, "--out", out, "--readme", readme, "--min-rows", "3"])
    assert rc == 0, rc
    return "正常：5 行落盘，重跑仍通过"


def case_regress_100(tmp):
    mod = _load_module()
    out = os.path.join(tmp, "zip_city.tsv")
    readme = os.path.join(tmp, "README.md")
    # 现有表 200 行
    with open(out, "w", encoding="utf-8") as fh:
        fh.write("zip\tcity\tstate\tcounty\tcounty_fips\n")
        for i in range(200):
            fh.write("%05d\tC%d\tNY\tAlbany\t36001\n" % (20000 + i, i))
    before = open(out, "rb").read()
    # 新表只有 100 行
    src = _us_txt(os.path.join(tmp, "US100.txt"), 100)
    rc = mod.main(["--src", src, "--out", out, "--readme", readme, "--min-rows", "1"])
    assert rc == 3, rc
    assert open(out, "rb").read() == before, "被拒绝了却仍然改了文件"
    assert not os.path.exists(readme), "被拒绝了却写了 README"
    return "模拟 100 行：旧 200 → 新 100 被拒（退出码 3），文件字节未变"


def case_empty(tmp):
    mod = _load_module()
    out = os.path.join(tmp, "zip_city.tsv")
    readme = os.path.join(tmp, "README.md")
    with open(out, "w", encoding="utf-8") as fh:
        fh.write("zip\tcity\tstate\tcounty\tcounty_fips\n")
        for i in range(50):
            fh.write("%05d\tC%d\tNY\tAlbany\t36001\n" % (30000 + i, i))
    before = open(out, "rb").read()
    src = os.path.join(tmp, "US-empty.txt")
    open(src, "w").close()                      # 上游拉空的现场
    rc = mod.main(["--src", src, "--out", out, "--readme", readme, "--min-rows", "1"])
    assert rc == 3, rc
    assert open(out, "rb").read() == before
    return "空文件：新 0 行被拒（退出码 3），文件字节未变"


def case_default_floor(tmp):
    """不传 --min-rows 时默认 41,489：5 行的小表必须被拒。"""
    mod = _load_module()
    src = _us_txt(os.path.join(tmp, "US5.txt"), 5)
    out = os.path.join(tmp, "zip_city.tsv")
    rc = mod.main(["--src", src, "--out", out,
                   "--readme", os.path.join(tmp, "README.md")])
    assert rc == 3, rc
    assert not os.path.exists(out)
    return "默认硬下限 41,489：5 行小表被拒（退出码 3）"


CASES = [case_normal, case_regress_100, case_empty, case_default_floor]


def main() -> int:
    import tempfile
    bad = 0
    for c in CASES:
        with tempfile.TemporaryDirectory() as tmp:
            try:
                msg = c(tmp)
                print("PASS %-18s %s" % (c.__name__, msg))
            except AssertionError as e:
                bad += 1
                print("FAIL %-18s %s" % (c.__name__, e))
            except Exception as e:                       # noqa: BLE001
                bad += 1
                print("ERROR %-17s %r" % (c.__name__, e))
    print("%d passed, %d failed" % (len(CASES) - bad, bad))
    return 1 if bad else 0


# pytest 入口
def test_guard_normal():
    case_normal(__import__("tempfile").mkdtemp())


def test_guard_regress_100():
    case_regress_100(__import__("tempfile").mkdtemp())


def test_guard_empty():
    case_empty(__import__("tempfile").mkdtemp())


def test_guard_default_floor():
    case_default_floor(__import__("tempfile").mkdtemp())


if __name__ == "__main__":
    sys.exit(main())
