# GATE-2 / S6 人审纪要

> 合成 `eval s6-scaffold` alone **不算**过线。填写本纪要 + `human_reviewed≥300` 后才可勾选 TASK GATE-2 S6。

## 元信息

- 日期：2026-11-28（结构脚手架已生成；人审未完成）
- 组织 / 环境：本地 compose / org `973c4ed04fcc45ac882713ad04523c39`
- 审题人：（待填）
- 语料根目录：`backend/tests/fixtures/s6_scaffold`
- 题干：工业接地 scaffold + `eval s6-enrich-reviews` 已用 live=38 条真题覆盖部分 pending（**未**标记 human_reviewed）
- 待审清单：`docs/testing/s6-review-batch.md`
- `eval s6-scaffold --status-only` 输出：

```json
{
  "docs": 5000,
  "docs_target": 5000,
  "docs_ok": true,
  "review_items": 300,
  "review_target": 300,
  "review_ok": true,
  "human_reviewed": 0,
  "gate2_full_s6": false,
  "note": "满额 GATE-2 需 human_reviewed≥300；合成脚手架 alone 不算过线"
}
```

## 覆盖结构

| kind | 题量 | 人审通过 | 备注 |
| --- | --- | --- | --- |
| param | 75 | 0 | 合成均匀分布 |
| near_model | 75 | 0 |  |
| multi_hop | 75 | 0 |  |
| refuse | 75 | 0 |  |
| **合计** | 300 | 0 | 待真人审 |

## 工具命令

```bash
# 生成/查看状态
python -m app.cli eval s6-scaffold --out backend/tests/fixtures/s6_scaffold
python -m app.cli eval s6-scaffold --status-only --out backend/tests/fixtures/s6_scaffold

# 导出待审清单（Markdown）
python -m app.cli eval s6-export-reviews \
  --out-root backend/tests/fixtures/s6_scaffold \
  --to docs/testing/s6-review-batch.md --format md

# 导入真人审题（按 id 合并）
python -m app.cli eval s6-import-reviews --from path/to/human.jsonl

# 标记已审
python -m app.cli eval s6-mark-reviewed --ids s6-rev-0001,s6-rev-0002 --notes 'reviewed by …'
# 或批量（仅在确认真人审完后）
python -m app.cli eval s6-mark-reviewed --all --notes 'batch sign-off YYYY-MM-DD'
```

## 结论

- [x] docs≥5000（结构）
- [x] review_items≥300（结构）
- [ ] human_reviewed≥300
- [x] `diag_gate` 仍绿（见本轮 pytest）
- [ ] 可勾选 TASK「GATE-2 S6 指标达标并留纪要」← **未勾，等人审**

## 遗留 / 风险

- 当前 `review.jsonl` 仍为合成题；不得用 `--all` 假签名过线  
- `backend/tests/fixtures/s6_scaffold/docs` 体量大，勿强行整目录提交 git（见 `.gitignore`）
