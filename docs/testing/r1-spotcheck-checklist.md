# R1 人审抽检清单（B）

## 生成

```bash
# 容器内
python -m app.cli eval r1-expand --from-live --org default \
  --out /tmp/r1_spotcheck.jsonl --count 24

# 或本机 venv（需连上 PG）
python -m app.cli eval r1-expand --from-live --org default \
  --out backend/tests/fixtures/r1_spotcheck.jsonl --count 24
```

## 抽检要求

- 题量：20～30  
- 覆盖：尽量含 param / near_model / multi_hop / refuse（live 不足时文件里会有 s6/template 补齐）  
- 人审：对每题标 `human_reviewed=true` 与简短 notes（可另存 JSONL 再合并进 S6 记账）

## 结论栏

| 项 | 结果 |
| --- | --- |
| 生成日期 | 2026-11-28 |
| wrote / source | 24 / `live`（live_pool=38，fetched=234） |
| 人审通过 | /24（待填） |
| 与裁判/线上差异备注 |  |
