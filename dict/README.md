# 标准化字典层（13 环节 · 第 12 步）

**用途**：发布时把「可推导」的字段补出来（city / zip / county / county_fips），
补出来的值一律标 `city_src=zip_map`、`zip_src=zip_map`、`county_src=zip_map`，
与真实采集值分开记 —— 采集值 vs 推断值必须能区分，这是对外可复核的前提。

**文件**：`zip_city.tsv`（制表符分隔，41,692 数据行）

| 列 | 含义 |
|---|---|
| zip | 5 位邮编（ZIP/ZCTA） |
| city | 该邮编的首选城市（primary，USPS/HUD 口径优先） |
| state | 州两位码（军邮 APO/FPO 与部分领地邮编为空） |
| county | 该邮编的县名 |
| county_fips | 5 位县 FIPS（州码 2 位 + 县码 3 位） |

## 来源与许可（当前版本）

本表由仓内参考表**转换生成**，不是 GeoNames 直出：

| 项 | 值 |
|---|---|
| 源文件 | `ip9988001/world-map-data-test` · `data/reference-tables/123ip-us-zip-reference/123ip-us-zip-reference-v2.csv` |
| 源行数 | 41,692（含表头 41,693） |
| 源的构建方式 | 三源交叉合并：① HUD USPS ZIP Crosswalk 2026 Q2（`ZIP-COUNTY_062026.xlsx`，54,570 行，**县口径以 HUD 为主**）② Census Gazetteer（辅助）③ GeoNames（城市名备选） |
| 许可 | HUD Crosswalk 与 Census Gazetteer 均为美国政府作品（public domain）；GeoNames 为 **CC BY 4.0，需署名 GeoNames**（<https://www.geonames.org/>）。本表沿用源表许可，再分发时保留本段署名 |
| 转换脚本 | `scripts/import_123ip_zip_reference.py`（zip ← `zip`，city ← `city_primary`，state ← `state_abbr`，county ← `county`，county_fips ← `county_fips`） |
| 生成时间 | 2026-12-02 01:09:32（UTC+8 运行环境） |
| 聚合后邮编 | **41,692**（无重复 zip）｜涉及州/属地 **59** |
| `zip_city.tsv` sha256 前 16 位 | `28eaea4ba27e53eb`（1,378,010 B） |
| stats | `dict/zip_city.stats.json`：`zip=41692, no_city=3, no_fips=536, no_state=509` |

## 与上一版的差异（可复核）

| 版本 | 提交 | 数据行 | sha256_16 |
|---|---|---|---|
| 2026-10-12（GeoNames 直出） | `c2e3c5e` | 41,488 | `6a5da9b1b74c5e0e` |
| 2026-11-01（月度刷新拉空，事故） | `60d0a73` | **0** | `0b2d8e4336ae6e18` |
| 本版（123ip v2 转换） | 本 PR | **41,692** | `28eaea4ba27e53eb` |

子集校验：`c2e3c5e` 版的 41,488 个 zip **全部包含**在本版里（丢失 0 个），新增 204 个
（多为 PR/VI 等领地邮编，如 `00667`、`00780`、`00937`）。

## 校验结果（本版落盘前实测）

| 检查项 | 结果 |
|---|---|
| 数据行数 ≥ 41,489 | ✅ 41,692 |
| zip 全 5 位数字 | ✅ 0 行不合格 |
| state 两字母 | ✅ 0 行形态非法；**509 行为空**（军邮 `09001 APO AA` / `APO AE` 等，源表本身无州，见下） |
| county_fips 5 位或空 | ✅ 0 行形态非法；536 行为空 |
| zip 无重复 | ✅ 0 个重复 |
| county 名冲突 | 源表已按「人口主县」定完，冲突清零（flags 留证） |

## 已知局限（必须如实告知，不许假装权威）

- **509 行没有州码**：全部是军邮/领地邮编（`090xx`=APO AA、`09xxx`=APO AE、`340xx`=AA、`962xx`…），
  HUD/GeoNames 都不给州 → 保持空，**不猜**。这些行 `county_fips` 也为空。
- **536 行没有 county_fips**（含上面 509 行 + 27 行其他），落空即不补（绝不编）。
- 3 行没有城市名。
- 本表只用于**补齐空缺**，永远不会覆盖源里真实采到的值。

## 刷新与守卫

- `python scripts/build_zip_dict.py`：月度刷新仍走 GeoNames 原始表；
- **行数只增不减闸门**（2026-12-02 加）：新生成表数据行数 `< 41,489` 或 `< 现有 zip_city.tsv 行数`
  → 拒绝落盘、拒绝提交，打印「旧行数 / 新行数 / 拒绝原因」并退出码 **3**。
  自测：`python3 scripts/tests/test_build_zip_dict_guard.py`（正常 / 模拟 100 行 / 空文件 / 默认下限 4 例）。
- `.github/workflows/dict-refresh.yml` 每月 1 日 04:00 UTC 自动跑；2026-11-01 那次因上游拉空
  把本表写成 0 行（`60d0a73`），该事故由上面的闸门阻断，**改动需走 PR，不许直推 main**。
