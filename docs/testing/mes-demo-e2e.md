# mes-demo Studio E2E 证据

> ACEBF-A：验证 `ontology seed-mes-demo` 后 Studio「预览 SQL / 试跑」可走联邦，而不只是单测绿。

## 前置

- compose：`postgres`（含 `mes_demo`）、`backend`、`frontend`、`keycloak`
- 前端：`http://127.0.0.1:3300`
- 账号：`alice` / `password`

## 步骤

```bash
# 1) 确认 mes_demo 库与种子表
docker compose -f deploy/docker-compose.yml exec -T postgres \
  psql -U ekb -d mes_demo -c "SELECT COUNT(*) FROM mes_output; SELECT COUNT(*) FROM erp_mo_hdr;"

# 2) 种子 Ontology Metric（--org default 解析为首个组织）
docker compose -f deploy/docker-compose.yml exec -T backend \
  python -m app.cli ontology seed-mes-demo --org default --user alice

# 3) 浏览器：Ontology Studio → mes-demo-metric-v1 → Metrics
#    - 「预览 SQL」→ dialect=postgres backend=federated + 白名单 SQL
#    - 「试跑」filters=factory_external_id=FAC-01 → value + backend=federated
```

## 结果记录（2026-11-28）

| 项 | 结果 | 时间 |
| --- | --- | --- |
| seed-mes-demo | OK：`source=mes-demo-postgres`，`metric=production_achievement_rate`，`database=mes_demo` | 13:53 |
| 预览 SQL（浏览器） | OK：`backend=federated`；`mes_output.actual_qty` / `erp_mo_hdr.planned_qty` | 13:54 |
| 试跑（浏览器） | OK：`value=0.8571 %`，`backend=federated`，`scanned_rows=2` | 13:54 |
| API plan-preview / execute | OK：同值 `0.8571`，`execution_backend=federated` | 13:53 |

## 相关测例

- `tests/test_mes_demo_seed.py`（14 项 ACEBF 相关套件一并绿）
