# ADR：拒答阈值重标定（R2 草案）

- **状态**：草案（观测工具已上；阈值未改）
- **日期**：2026-11-28

## 背景

问答证据门使用（以**运行环境**为准；代码库 pydantic 默认可能不同）：

- `chat_evidence_min_score`：低于则拒答、不调 LLM  
- `chat_evidence_confident_score`：中间带作答但需标注不确定  

### 本地 compose 观测（2026-11-28，近 500 条 QaTrace）

| 项 | 值 |
| --- | --- |
| 运行阈值 | min=**0.45** / confident=**0.7** |
| grounding | grounded 194 / uncertain 110 / no_evidence 124 / out_of_scope 6 / … |
| top_score p50 / p90 | **0.45** / 0.91 |
| below_min / band / confident | 207 / 128 / 134 |

p50 贴着 min → 「0.45 余量」问题属实：大量轨迹落在拒答边界；**仍默认不改**，先做人审/金标对照再动。

## 决策（待数据签字）

1. 先跑 `python -m app.cli eval refuse-threshold-report --org default` 看 grounding 分布与 top_score 分位。  
2. **默认不改阈值**，除非同时满足：  
   - 金标 / R1 抽检显示系统性过拒或过答；  
   - 调整步长 ≤ 0.05，且复跑 `diag_gate` + 抽样人审对照。  
3. 变更写入本 ADR「采纳」节，并同步 `.env` / 模型管理说明。

## 后果

- 正：拒答率可运营、可审计  
- 负：乱调阈值会放大幻觉或空答；禁止无评测对照的线上热改  

## 工具

```bash
python -m app.cli eval refuse-threshold-report --org default --limit 2000
```
