# 全量不足整改任务板

> **当前主线**：企业本体管理 **产品面已完成**（术语 / 结构化 / Studio / 跨系统身份 / 规则与动作），**行为与 API 保持不动**。  
> **下一期（进行中）**：本体工程复刻 **QONT\***（QONT1–QONT6 已完成），见「下一期 · 本体工程复刻」。在现有五菜单旁新增能力，不替换它们。  
> GATE-2 人审满额、S6 enrich、R1/R2 抽检 → **已降级为可选评测账本**（不挡菜单功能迭代）。  
> 原则：菜单可用优先；清单逐项测过后才勾选。  
> 规格：`docs/superpowers/specs/2026-11-25-industrial-ontology.md`。

---

## P0 · MENU 批（企业本体管理五菜单缺口 · 已完成）

> 对齐侧栏：术语表 / 结构化数据 / Ontology Studio / 跨系统身份 / 规则与动作。

- [x] **M1 Studio FIX**（漂移误报 / filter 硬失败 / 试跑空态 / 通知中文）— 见下「FIX 批」
- [x] **M2 跨系统身份**：冲突 clear / merge_into API + 删除 Identifier UI
- [x] **M3 规则与动作**：禁止创建无 handler 的自定义动作名；UI 仅可选内置名
- [x] **M4 术语表**：删除关系 API + 相关术语抽屉删除按钮
- [x] **M5 结构化数据**：`sync_target=records` 同步业务表 + 记录手改 PATCH
- [x] **M6 术语类型**：`material` / `product`
- [x] **M7 W1 沙箱**：`work_order.start` / `spare_part.request` / `disposition.writeback`
- [x] **M8 Studio 试跑**：过滤失败不再误弹「修复失效映射」；`factory_code` 默认 FAC-SF-01

---

## P0 · FIX 批（Studio 漂移/试跑缺陷 · 已完成）

> 浏览器 QA 缺陷落地。证据：FAC-01=`0.8571` / FAC-02=`0.8`；DEMO 空结果 note；通知中文+陈旧 kind。

- [x] **F1** `normalize_type` 识别 `character varying`；等长 string / probe 省略 numeric 精度 → info 可自愈
- [x] **F2** filter 映射 invalid → `mapping_invalid`；联邦 unresolved → `federated_filter_unresolved`（禁静默丢 WHERE）
- [x] **F3** 试跑空结果 / 陈旧提示；「修复失效映射」列出失效+陈旧明细
- [x] **F4** 漂移通知中文标题 + `schema_drift_stale`
- [x] **TF** 容器内类型归一 + API 硬失败/愈合 + Playwright 试跑 note

---

## （归档）评测门禁工具 · 不挡菜单

> 原 ABCDE / S6ENRICH。需要 GATE-2 签字时再开；**禁止** `--all` 假签人审。

- [x] S6 scaffold / export / import / mark / enrich CLI（结构工具齐）
- [x] R1 `--from-live` 清单；R2 refuse 报告 + ADR（未改阈值）
- [x] 生产发布核对清单；W1 规格注明未过 GATE-2 不开工
- [ ] ~~A4 真人审 ≥300~~ → **可选**，不列入产品主线

---

## P0 · BD 批（R1 真题导入 + 试跑默认过滤 · 已完成）

> 顺序：B → D。证据：`pytest tests/test_r1_expand.py` → **4 passed**。

### B R1 真题导入
- [x] **B1** `eval r1-expand --from-live`：从点赞反馈 / 缺口 / 拒答 QaTrace 拉真实提问
- [x] **B2** 去重后抽样；不足 top-up S6/模板（`source=live+s6_sample` 等）
- [x] **TB** `test_r1_expand.py`（live 去重 + top-up）

### D 试跑默认过滤
- [x] **D1** Studio 预览 SQL / 试跑：`factory_external_id` 默认 `FAC-01`（对齐 mes-demo）
- [x] **TD** `defaultFilterValue` 于 `OntologyStudioView.vue`

---

## P0 · ACEBF 批（mes-demo E2E + S6 人审 + 术语/R1/probe/W1 · 已完成）

> 顺序：A+C → B → D → E → F。约束：合成 alone 不算 GATE-2 满额；W1 仅规格预研、不开工实现。  
> 证据：`pytest tests/test_s6_scaffold.py tests/test_r1_expand.py tests/test_schema_probe_mongo_csv.py tests/test_mes_demo_seed.py` → **14 passed**；浏览器试跑见 `docs/testing/mes-demo-e2e.md`。

### A mes-demo 浏览器 / API E2E
- [x] **A1** `ontology seed-mes-demo` 在本地 compose 可幂等跑通（`--org default` 解析首个组织）
- [x] **A2** Studio「预览 SQL / 试跑」+ admin API：`backend=federated`，`value=0.8571`
- [x] **TA** 证据：`docs/testing/mes-demo-e2e.md`

### C S6 / GATE-2 人审工具化
- [x] **C1** `eval s6-import-reviews`：合并外部审题 JSONL
- [x] **C2** `eval s6-mark-reviewed`：按 id / `--all` 翻 `human_reviewed` + notes
- [x] **C3** GATE-2 纪要模板 `docs/testing/gate2-s6-minutes.md`
- [x] **TC** `test_s6_scaffold.py`（import/mark；人审≥300 才 `gate2_full_s6`）

### B 术语「相关术语」卡片
- [x] **B1** 前端 API：`listRelations` / `addRelation`
- [x] **B2** TerminologyView「相关术语」抽屉：列/加 inherits|contains|related
- [x] **TB** 后端沿用 `test_terminology_relations.py`

### D R1 评测集扩充脚手架
- [x] **D1** `eval r1-expand`：从 S6 review 或模板生成抽检 JSONL（≥20）
- [x] **TD** `test_r1_expand.py`

### E Drift mongo/csv probe
- [x] **E1** `PROBEABLE` 含 mongo/csv；映射表名→collection / CSV path
- [x] **TE** `test_schema_probe_mongo_csv.py`

### F 阶段三 W1 规格预研
- [x] **F1** `docs/superpowers/specs/2026-11-28-w1-controlled-actions.md`（对照已有 ActionRuntime；依赖 GATE-2）
- [x] 不开工 W1 代码

---

## P0 · DFEG 批（跨源联邦 + SQL 演示 + 告警外推 + S6 · 已完成）

> 顺序：D → F → E → G。约束：禁止自由 SQL / 跨库 JOIN；无新告警表；S6 满额人审另记。

### D 跨源联邦 ratio（应用层合并）
- [x] **D1** 多 StructuredSource 且均为 SQL connector 时可联邦；每源独立白名单 AGG
- [x] **D2** 应用层按 group key 合并 ratio；warning `federated_multi_source`；禁止跨库 SQL JOIN
- [x] **TD1** 双源 ratio 正确（`test_tf2_multi_source_federated_app_merge`）
- [x] **TD2** 任一源非 SQL → 仍 `federated_unavailable`（`test_tf2b_*`）

### F SQL 源演示（Studio 试跑/预览）
- [x] **F1** compose/init：`mes_demo`（postgres）含 `mes_output` / `erp_mo_hdr` 种子行
- [x] **F2** seed CLI：`ontology seed-mes-demo` → StructuredSource + published Metric
- [x] **F3** 种子 Metric `preferred_backend=federated`（不再卡在 `not_sql_connector`）
- [x] **TF** `test_mes_demo_seed.py` 全绿

### E 漂移告警外推
- [x] **E1** `SCHEMA_DRIFT_WEBHOOK_URL`（空则跳过）
- [x] **E2** `_notify_invalid` 成功写入后 POST 摘要；失败不阻断 drift
- [x] **TE** `test_schema_drift_webhook.py` 全绿

### G S6 / GATE-2 推进
- [x] **G1** 语料脚手架：`eval s6-scaffold` 可生成 ≥5000 文档 + ≥300 审题 JSONL（合成）
- [x] **G2** `diag_gate` 仍绿；满额 GATE-2 仍需 `human_reviewed≥300`（合成 alone 不算过线）
- [x] **TG** `test_s6_scaffold.py` 全绿

> **DFEG 批（功能）已完成。** GATE-2 满额勾选仍待真人审题纪要。

---

## P0 · ACB 批（Remap 闭环 + 试跑 + Open Preview · 已完成）

> 顺序：A+C → B。证据：`pytest tests/test_acb_next.py` → 4 passed。

### A Remap 闭环
- [x] **A1** `accept-remap-batch` 支持 `approve_mappings` / `publish`
- [x] **A2** Studio 确认「批准并发布」或「仅批准到草稿」
- [x] **TA** 发布后 Mapping approved + version active（`test_ta_remap_approve_and_publish`）

### C Studio 试跑
- [x] **C1** `POST /admin/ontology/metrics/execute`
- [x] **C2** Studio「试跑」对话框（mode + filters + value/backend/warnings）
- [x] **TC** federated try-run（`test_tc_admin_try_run_execute`）

### B Open/MCP plan-preview
- [x] **B1** `POST /open/metrics/plan-preview` + MCP `preview_plan_sql`
- [x] **TB** 路由/工具注册 + 编译（`test_tb_*`）

---

## P0 · ABCD 批（已完成）

> 证据：`pytest tests/test_abcd_batch.py` + 联邦/remap 回归 → 全绿。

### A Open REST（execution_mode）
- [x] **A1** `POST /open/metrics/plan-query` + `execute-plan`（`OpenPlan*In`，含 `execution_mode`）
- [x] **TA1** 路由注册（`test_ta1_open_rest_routes_registered`）

### B Drift Remap 批处理
- [x] **B1** `POST /admin/ontology/mappings/accept-remap-batch`：单次 fork 多条 remap
- [x] **B2** Studio「批量应用到草稿」
- [x] **TB1** 两映射写入同一草稿（`test_tb1_remap_batch_single_draft`）

### C 联邦 Prometheus
- [x] **C1** `ekb_ontology_query_total|duration_seconds|scanned_rows`
- [x] **TC1** federated execute 计数 +1（`test_tc1_ontology_query_metrics`）

### D SQL 预览
- [x] **D1** `POST /admin/ontology/metrics/plan-preview` + `compile_federated_statements`
- [x] **D2** Studio「预览 SQL」对话框
- [x] **TD1** 白名单 SQL 可编译（`test_td1_sql_preview`）

---

## P0 · 联邦增强（ACL 注入 + 同库 JOIN · 已完成）

> **已确认**：镜像 ACL → scope 键 `IN` 注入；超限/抽不出键回退镜像；同库双表有共享 join 列时 INNER JOIN。  
> **不做**：跨库 SQL JOIN、自由 SQL、mongo/csv。跨 StructuredSource 已在 DFEG-D 以应用层合并支持。  
> 证据：`pytest tests/test_query_plan_federated.py tests/test_query_plan_federated_enh.py` → 11 passed。

### FE0 约束
- [x] **FE0.1** 复用单源联邦白名单 AGG；不改 publish
- [x] **FE0.2** ACL 键来自镜像 `filter_readable`，不把 resource_acl 搬进源库

### FE1 ACL
- [x] **FE1.1** 抽取 scope 键 distinct；`IN` 上限 500（`ACL_IN_LIMIT`）
- [x] **FE1.2** 超限/空不可解析 → 回退镜像 + `federated_acl_fallback`

### FE2 JOIN
- [x] **FE2.1** 同源双表 + 偏好 join 列 → INNER JOIN ratio；失败回退双查询
- [x] **FE2.2** warning 标明 `federated_join`

### FE3 测试
- [x] **TFE1** ACL IN 注入（`test_tfe1_acl_in_injected`）
- [x] **TFE2** ACL 超限回退 mirror（`test_tfe2_acl_overflow_falls_back_mirror`）
- [x] **TFE3** JOIN ratio 正确（`test_tfe3_join_ratio`）

---

## P0 · Drift Remap 建议（已完成）

> **已确认**：missing/invalid 时同表列名+类型打分出候选；`accept-remap` 只写 draft（从 published fork）；不改 published。  
> **不做**：自动写 published、跨表 remap、LLM 猜列。  
> 证据主测：`pytest tests/test_schema_drift_remap.py` → **3 passed**（2026-11-28）。

### R0 约束
- [x] **R0.1** 不改 published Mapping 的 table/column — 测 TR2/TR3
- [x] **R0.2** 建议确定性（无 LLM）— `remap_suggest.py`

### R1 建议
- [x] **R1.1** 名称相似度 + 类型族兼容 → top-3 — 测 TR1
- [x] **R1.2** `SchemaDriftCheckOut.remap_suggestions`

### R2 应用
- [x] **R2.1** `POST /mappings/{id}/accept-remap` → fork draft + 改列
- [x] **R2.2** 审计 `semantic_mapping.accept_remap`

### R3 UI / 测
- [x] **R3.1** Studio 漂移结果展示候选并「应用到草稿」
- [x] **TR1–TR3** 全绿

**交付**：`remap_suggest.py`、drift check 挂建议、accept-remap、Studio。  
**未做**：自动发 published、跨表、LLM。

---

## P0 · 告警中心（产品化 MVP · 已完成）

> **已确认**：复用 `/notifications` + `notify`；按 kind/resource_type 筛选；漂移角标；不做企微/钉钉/规则引擎。  
> 证据主测：`pytest tests/test_notifications_alerts.py` → **2 passed**（2026-11-28）。

### A0 约束
- [x] **A0.1** 不新建平行告警表；复用 `notifications`
- [x] **A0.2** 不做企微/钉钉/邮件推送、值班排班

### A1 API
- [x] **A1.1** `GET /notifications` 支持 `kind`（逗号多选）+ `resource_type` — 测 TA1
- [x] **A1.2** `GET /notifications/unread-count` 回 `by_kind` — 测 TA2

### A2 UI
- [x] **A2.1** Notifications：kind 筛选、行内 kind 标签、未读种类条
- [x] **A2.2** Studio「漂移告警」角标 → `/notifications?kind=schema_drift_invalid`

### A3 测试
- [x] **TA1–TA2** 全绿（`test_notifications_alerts.py`）

**交付**：notifications API 过滤/by_kind、NotificationsView、Studio 角标。  
**未做**：企微/钉钉推送、规则引擎、值班排班。

---

## P0 · Query Plan 联邦直连（单源 SQL MVP · 已完成）

> **已确认**：`execution_mode=auto|mirror|federated`；同源 mysql/postgres/mssql 白名单聚合；镜像保留回退。  
> **不做**：跨源 JOIN、自由 SQL、mongo/csv、改 publish/ACL 模型、告警中心、SPARQL/Neo4j。  
> 证据主测：`pytest tests/test_query_plan_federated.py` → **4 passed**（+ `test_query_plan.py` 8 passed，2026-11-28）。

### F0 约束
- [x] **F0.1** 复用 `plan_query` / Mapping gate / invalid 阻断；不改 publish
- [x] **F0.2** 联邦仅单 StructuredSource；多源或不可 probe → 不联邦 — 测 TF2/TF4
- [x] **F0.3** SQL 仅白名单 SUM/AVG/COUNT/MIN/MAX；列名来自 Mapping；标识符 quote — `query_federated.py`

### F1 路由
- [x] **F1.1** `execution_mode`：auto / mirror / federated
- [x] **F1.2** auto 且无 factory/org 类 filter → 回退镜像 + `federated_skipped_acl`
- [x] **F1.3** `OpenExecutePlanOut.execution_backend` = `mirror` | `federated`

### F2 执行
- [x] **F2.1** 每 operand 独立 AGG；ratio 应用层合成 — 测 TF1
- [x] **F2.2** timeout_ms / max_rows；密码走 connector `password_env`
- [x] **F2.3** filter/group 列：同表 Mapping 按 attribute.name / column_name 解析

### F3 API / MCP
- [x] **F3.1** `execute_plan` / `plan_query` 透传 `execution_mode`；MCP schema 更新

### F4 测试
- [x] **TF1–TF4** 全绿（`test_query_plan_federated.py`）

**交付**：`query_federated.py`、`query_plan` 路由、schema/MCP。  
**未做**：跨源 JOIN、源库行 ACL 注入、mongo/csv。

---

## P0 · Drift Worker + 最小 invalid 告警（方案 D · 已完成）

> 目标：定时对 published Mapping 涉及的 mysql/postgres/mssql Source **自动 probe** → 复用 `SchemaDriftService.check` → Mapping 变 **invalid** 时写站内 `notify`（dedupe）。  
> **不做**：联邦 Query Plan、告警中心产品化、企微/钉钉推送、自动 remap、mongo/csv/rest 探活、改 plan 执行后端。  
> 证据主测：`pytest tests/test_schema_drift_worker.py` → **4 passed**（+ `test_schema_drift.py` 8 passed，2026-11-28）。

### W0 约束
- [x] **W0.1** 复用 `SchemaDriftService` / snapshot / status；不改 Mapping 的 table/column
- [x] **W0.2** `current_tables` 仍可手工注入（测/Admin）；空则走 connector probe — `schema_probe.py`
- [x] **W0.3** 仅 invalid 通知；stale 不发；无告警中心 UI

### W1 Probe
- [x] **W1.1** mysql / postgres / mssql：按 Mapping 表名逐表 probe → `SchemaTableSnapshot`
- [x] **W1.2** 表不存在 → 空列；无 connector → `probe_unavailable`（Worker 跳过）— 测 TW2

### W2 Worker
- [x] **W2.1** `dispatch_schema_drift_checks` + `check_schema_drift_source` — `workers/schema_drift.py`
- [x] **W2.2** scheduler `schema_drift_check_interval_seconds`（默认 3600）；只派可 probe 源 — 测 TW4

### W3 Notify
- [x] **W3.1** `NotificationKind.SCHEMA_DRIFT_INVALID`；收件人 version.created_by + entity owners（users 校验）
- [x] **W3.2** `dedupe_key` 按 org/source/mapping/日 — 测 TW3

### W4 API / MCP / UI
- [x] **W4.1** Admin/MCP：`current_tables` 可选
- [x] **W4.2** Studio「检测漂移」优先裸调，失败回退预填

### W5 测试
- [x] **TW1–TW4** 全绿（`test_schema_drift_worker.py`）

**交付**：`schema_probe.py`、Worker/scheduler、notify、MCP/Studio。  
**未做**：联邦 Plan、告警中心、企微推送、mongo/csv probe。

---

## P0 · Schema Drift Detection（已完成）

> 目标：Source Schema vs Published Mapping → Diff → Impact（stale/invalid）→ `plan_query` 阻断。  
> **不做**：定时 Worker、告警中心、自动改 Mapping 语义、重写 Query Planner、Metric/联邦 SQL。  
> 证据主测：`pytest tests/test_schema_drift.py` → **8 passed**（2026-11-28）。

### D0 约束
- [x] **D0.1** 复用 SemanticMapping / publish / MCP；current_tables 可注入（测/Admin）
- [x] **D0.2** 只改 status/drift_reason，不改 table/column
- [x] **D0.3** `plan_query` 读 Mapping 状态；不直读源 Schema

### D1 Snapshot / Diff / Impact
- [x] **D1.1** `semantic_schema_snapshots` + 迁移 0043
- [x] **D1.2** Diff：missing_column / type_changed / new_column
- [x] **D1.3** missing/incompatible → invalid；varchar 加长 → stale；new_column 不影响
- [x] **D1.4** status：`stale` / `invalid` + `column_data_type` / `drift_reason`

### D2 API / MCP / Plan hook
- [x] **D2.1** `POST /admin/ontology/schema-drift/check`
- [x] **D2.2** MCP `check_schema_drift` + `list_sources`
- [x] **D2.3** invalid → `plan_query blocked: mapping_invalid`；stale → warnings

### D3 UI
- [x] **D3.1** Represented-by 显示 stale/invalid；「检测漂移」按钮

### D4 测试
- [x] **TD1–TD8** 全绿（见 `test_schema_drift.py`）

**交付**：`schema_drift.py`、0043、Admin/MCP、plan hook、Studio 最小 UI。  
**后续已补**：定时巡检 + connector probe + 最小 invalid 告警（见上方 Drift Worker）。仍不做：告警中心产品化、自动 remap。

---

## P0 · Query Plan A（镜像执行 MVP · 已完成）

> **已确认方案 A**：`plan_query` / `execute_plan`（+ `list_mappings`）；只读；算子白名单；超时/行限；结果带 lineage。  
> 只认 active published Metric + approved mapping；在 **PG structured 镜像**上聚合；过滤走 Metric filters + `StructuredAccess`。  
> **禁止**：自由 SQL、联邦直连源、SPARQL/Neo4j、改 publish/ACL/ActionRuntime。  
> 证据主测：`pytest tests/test_query_plan.py` → **8 passed**（2026-11-28）。  
> 状态约定：完成一项并看过测试绿，才把 `[ ]` 改成 `[x]` 并写证据。

### Q0 架构约束
- [x] **Q0.1** 复用 published Metric / Mapping / SemanticModelVersion — `query_plan.py` + Metric CRUD
- [x] **Q0.2** 执行只读 PG 镜像（`structured_records`）；不直连 MES SQL
- [x] **Q0.3** 执行前按 published Metric 重校验 — `execute` 内先 `plan()` 再跑

### Q1 plan_query
- [x] **Q1.1** 入参：metric_id|code + filters + group_by + time_grain + time range — `OpenPlanQueryIn`
- [x] **Q1.2** 校验 required_filters；非法 grain / 未知 group → 失败 — 测 TQ3
- [x] **Q1.3** 输出结构化 Plan：operands / filters / limits / lineage — 测 TQ1

### Q2 execute_plan
- [x] **Q2.1** metric_code + 过滤；服务端重规划后执行 — `OpenExecutePlanIn`
- [x] **Q2.2** 白名单聚合 sum/avg/count/min/max/ratio — 测 TQ2 ratio
- [x] **Q2.3** 行限 + 超时保护；truncated — 测 TQ6
- [x] **Q2.4** ACL：`StructuredAccess.filter_readable` — 测 TQ5
- [x] **Q2.5** value / groups / lineage — 测 TQ2

### Q3 list_mappings
- [x] **Q3.1** published approved mappings；可按 metric_code / object_type — 测 TQ7

### Q4 MCP / Open API
- [x] **Q4.1** 注册 `plan_query` / `execute_plan` / `list_mappings`（scope=entity）— 测 TQ8
- [x] **Q4.2** INSTRUCTIONS 更新；OpenApiService 转发

### Q5 测试
- [x] **TQ1** plan 生产达成率含 numerator/denominator mapping
- [x] **TQ2** execute 镜像数据算出正确 ratio（100/125）
- [x] **TQ3** 缺 required_filter → plan 失败
- [x] **TQ4** 未发布 Metric → plan 不可见
- [x] **TQ5** ACL 不可见行不计入聚合
- [x] **TQ6** 超行限 truncated
- [x] **TQ7** list_mappings 仅 published
- [x] **TQ8** MCP 工具已注册

### Q6 交付核对
- [x] schemas + service（`schemas/semantic.py` + `query_plan.py`）
- [x] ontology_tools + open_service + mcp
- [x] pytest 全绿并勾选 — `test_query_plan.py` **8 passed**；与 metrics 共 19 passed

**P0 Query Plan A 清单：全部勾选完成。** 联邦直连 / Schema drift 不在本清单。

---

## P0 · Metric Semantic Layer（已完成）

> 约束：不重构 Ontology；不引入 RDF/OWL/SPARQL/Datalog/Neo4j；复用 `SemanticModelVersion` / publish / rollback / ACL / MCP published-only / StructuredAccess / ActionRuntime；**本轮不做 Query Plan**。  
> 证据主测：`pytest tests/test_semantic_metrics.py` → **11 passed**（2026-11-28，`.venv`）。  
> 状态约定：完成一项并看过测试绿，才把 `[ ]` 改成 `[x]` 并写证据。

### M0 架构约束
- [x] **M0.1** 不新建平行 Ontology；Metric 挂在现有 SemanticModelVersion 下 — `semantic_metrics.version_id` FK；无独立图库
- [x] **M0.2** 不删除 / 不替代 `compute_expr` — Attribute 仍保留；Metric 经 `dep_kind=compute_attr` 引用；测 T11
- [x] **M0.3** Metric 阶段未做 Query Plan — 随后已单独完成 Query Plan A（见上方清单）

### M1 基础定义字段
- [x] **M1.1** `metric_id`（`IdMixin.id`）— `SemanticMetric` / `OpenMetricDescribeOut.id`
- [x] **M1.2** `name` / `code` / `description` / `aliases` / `language` — model + schema；测 T1 seed
- [x] **M1.3** `status`（draft / approved / rejected / archived）— `SemanticItemStatus` + API pattern；测 T10
- [x] **M1.4** `owner(s)` — `owners` JSON 列表；测 T1 seed `ops-planning`
- [x] **M1.5** `version`（`version_id` → SemanticModelVersion）— FK + MCP describe `version_id/name`

### M2 计算定义
- [x] **M2.1** `formula` / `aggregation`（ratio|sum|avg|count|min|max|expression）— schema pattern + UI
- [x] **M2.2** `numerator` / `denominator` 结构化操作数 — `SemanticMetricOperand`；测 T1
- [x] **M2.3** `expression` / `unit` / `precision` — model/schema/UI；示例 unit=`%` precision=2

### M3 时间语义
- [x] **M3.1** `time_dimension`（`time_dimension_attribute_id`）— seed `production_date`；测 T1
- [x] **M3.2** `default_time_grain` + `supported_time_grains` — 默认 day；seed 含五种
- [x] **M3.3** 支持 day / week / month / quarter / year — `SemanticMetricTimeGrain` + schema validator

### M4 业务过滤
- [x] **M4.1** `default_filters` / `required_filters` / `allowed_filters` 可存可读 — seed required/allowed；describe 回传；Studio 表单可填

### M5 数据依赖（结构化，非仅 formula 字符串）
- [x] **M5.1** 可引用 Entity / Attribute / Relationship / Mapping / Source — `dep_kind` + publish 校验；测 T4/T11
- [x] **M5.2** 可引用 Attribute 层 `compute_expr`（dep_kind=`compute_attr`）— 测 T11
- [x] **M5.3** 制造业示例 ProductionAchievementRate：分子/分母属性 + time + groupable（Factory/Workshop/ProductionLine/Product）+ unit=% — 测 T1/T2
- [x] **M5.4** 发布时校验：缺 Attribute / 无 approved Mapping → 失败 — 测 T5/T6

### M6 版本与治理
- [x] **M6.1** Metric CRUD 进入 draft 版本（Admin API）— `POST/PATCH /admin/ontology/.../metrics*`
- [x] **M6.2** approve / reject / archived 状态流转 — `set_metric_status` + batch；Studio 批准/归档
- [x] **M6.3** 随 SemanticModelVersion publish；未发布对 MCP 不可见 — 测 T3/T4
- [x] **M6.4** rollback 后 Agent 看到旧版本 Metric — 测 T7
- [x] **M6.5** 发布快照 / extension 含 metrics — `load_published_extension` metrics_payload

### M7 MCP
- [x] **M7.1** 工具注册：`list_metrics` / `search_metrics` / `describe_metric` — 测 T8
- [x] **M7.2** 可按别名/名称搜索「生产达成率」— 测 T4 `search_metrics(query=达成率)`
- [x] **M7.3** describe 返回：公式、依赖实体/属性、mapping/source、version、发布状态、groupable_by — 测 T2/T4/T11

### M8 权限
- [x] **M8.1** 带 `org_id` 租户隔离（跨 org MCP 不可见）— 测 T9
- [x] **M8.2** 仅 active published + approved Metric 对 Agent 可见 — 测 T3/T4/T10
- [x] **M8.3** 不绕过现有 ACL 机制（定义层 org+published；实例查询仍走 StructuredAccess；本轮无 Query Plan 执行）

### M9 前端 Ontology Studio
- [x] **M9.1** Metric 列表（code/name/formula/unit/status）— `OntologyStudioView` metrics-panel
- [x] **M9.2** 创建表单覆盖基础/计算/时间/依赖（numerator/denominator/time + group）— dialog 已扩
- [x] **M9.3** 批准按钮；i18n zh/en/vi — `metricApprove` + locales
- [x] **M9.4** 表单补齐：description / owners / language / precision / expression / filters / time grains / archive — 已补；`metricArchive`

### M10 自动化测试（必须绿）
- [x] **T1** 创建生产达成率 = SUM(actual)/SUM(plan) — `test_1_create_production_achievement_rate`
- [x] **T2** groupable Factory/Workshop/ProductionLine — `test_2_metric_groupable_dimensions`
- [x] **T3** 未发布 MCP 不可见 — `test_3_unpublished_metric_hidden_from_mcp`
- [x] **T4** 发布后可 describe_metric — `test_4_published_metric_visible_on_mcp`
- [x] **T5** 引用不存在 Attribute → 发布失败 — `test_5_publish_fails_when_metric_refs_missing_attribute`
- [x] **T6** 缺 Mapping → 发布失败 — `test_6_publish_fails_when_mapping_missing`
- [x] **T7** rollback 恢复旧 Metric — `test_7_rollback_restores_previous_metric_for_agent`
- [x] **T8** MCP 工具已注册 — `test_mcp_metric_tools_registered`
- [x] **T9** 跨 org 隔离 — `test_9_cross_org_isolation`
- [x] **T10** archived Metric 对 MCP 不可见 — `test_10_archived_metric_hidden_from_mcp`
- [x] **T11** compute_attr / source / relationship 依赖发布校验 — `test_11_dep_kinds_source_relationship_compute_attr`

### M11 交付核对
- [x] 数据库表 + Alembic — `20261128_0042_semantic_metrics.py`
- [x] SQLAlchemy / Pydantic — `models/semantic.py` + `schemas/semantic.py`
- [x] Service — `services/ontology_studio/metrics.py` + `service.py` hooks
- [x] Admin API — `api/v1/ontology_admin.py` metrics routes
- [x] MCP Tools — `mcp.py` + `ontology_tools.py` + `open_service.py`
- [x] 前端页面 — Studio metrics panel + 完整表单 + i18n
- [x] 发布流程挂钩 — `publish` → `validate_metrics_for_publish`；extension 含 metrics
- [x] 校验机制 — 缺 attr / 未批准 / 无 mapping / 未知 relationship / 空 compute_expr / 缺 source
- [x] 测试结果记录 — `pytest tests/test_semantic_metrics.py` **11 passed**
- [x] 真实制造业 Metric 示例（生产达成率）— seed + Studio 默认表单

**P0 Metric 清单：全部勾选完成。下一步若开 Query Plan 须另开需求，不在本清单。**

---

## Ontology 谁维护（分角色）

| 层 | 内容 | 谁维护 | 落点 |
| --- | --- | --- | --- |
| **平台核心 TBox** | ISA-95 骨架类、关系枚举、硬约束、`enterprise.ttl` | 平台 / 开发（进仓库） | 改枚举 → TTL → `ontology validate` |
| **组织语义层** | 表/列 → 业务实体与属性中文名、解释、映射、组织内关系草稿 | **业务管理员 / Steward**（Ontology Studio） | 阶段二 OS*；开发不手填每张业务表字段 |
| **运行时 ABox** | 设备 / 工单 / 备件等实例 | MES/EAM 同步 + 管理员补录 | structured + `object_relations` |
| **发布契约** | 已发布语义模型版本 | Steward 点「发布」 | Agent/MCP **只读 published** |

原则（与架构对齐，阶段二必须遵守）：

- Ontology 挂在知识库 + MCP **正确**；**不是**普通知识文档，**不靠** RAG 检索字段定义。
- Agent 用结构化工具：`describe_ontology` / `get_object` / `query_objects` / `traverse`；**禁止**无差别全量倾倒本体。
- 所有 Agent **共用**同一份已发布业务语义；草稿不可见。

---

## 定位与门禁

| 已合格 | 本季主投入 | 明确不做（本轮） |
| --- | --- | --- |
| RAG / 权限 / 知识治理 + **GATE-1～I3 / 29 项** | 真实 MES 全量接入深化、S6 全量评测、生产发布 | RDF/SPARQL；未审核 AI 建议进已发布模型或生产 ABox；无审批的高风险写 |

**试点场景**：设备故障诊断助手 —— 文档 + 本体 + 结构化可查可答（GATE-1 已打穿）。  
**外部输入（待提供）**：设备系统数据库表结构 → OS2 映射与 S1 增量同步。  
**下一期已排期（下周）**：QONT\* 复刻 qOntology 建模面。Neo4j 只做可从 PG 重建的派生图，不替代 PostgreSQL。现有五菜单不改。

### 阶段门槛（硬门）

| 阶段 | 内容 | 门槛（未过不进入下一阶段） |
| --- | --- | --- |
| **一** | 工业本体建模（O1–O5） | ~~GATE-1 已过~~ |
| **二** | Ontology Studio + 数据接入与规模化（OS* + S*） | 至少 1 条真实源映射已发布；增量同步稳定；S4+S5 权限测过；S6 评测过线 |
| **I1** | Canonical ID + 语义补齐（Wave A） | 组1 全勾 + 组2 前 4 项有证据 |
| **I2** | 治理 / 时序 / 画布（Wave B） | 组2 后 2 项 + 组4（除 Action） |
| **三 / I3** | 受控执行（W* / Wave C） | 组3 全勾 + Action 权限 + MCP Action；高风险 100% 确认 |
| **工业级宣称** | 29 项自检 | **29/29**（见下方清单） |

---

## 工业级 Ontology 能力自检（最终衡量标准）

> 基线 **≈10.5/29**（2026-11-25）。完成一项即勾选并注明证据。

### 1. 业务语义（基线 2.5/5 → 现 5/5）
- [x] 实体类型与实例分离（TBox/ABox；OS 实体 vs equip_*）— O1/OS1
- [x] 字段语义、类型、单位、枚举和多语言 — `unit`/`enum_map`/`labels`；`DEVICE_STATUS_ENUM_MAP`；测 `test_enum_map_rejects_unknown_raw_status` / `test_quantity_requires_unit` / `test_attribute_unit_enum_map_and_labels`
- [x] 关系类型、方向、基数和关系属性 — `cardinality`/`attrs`/`valid_from|to`；`located_in` 默认 many_to_one 超限硬拒；测 `test_cardinality_many_to_one_rejects_second_outgoing`
- [x] 业务术语、别名和同义词 — 术语表 + `terminology_relations`（contains/inherits/related）；`entity_read.related_terms`；测 `test_terminology_relations.py`
- [x] 状态模型和合法状态转换 — `state_machines.DeviceState`；`get_object` 回 `standard_status`/`status_label`；测 `test_device_state_model.py`

### 2. 数据与身份（基线 1/6 → 现 6/6）
- [x] 统一 Canonical Entity ID — `canonical_entities` + `EntityIdentityService`；测 `test_entity_identity.py`
- [x] 多系统外部 ID 映射 — `entity_identifiers`（mes/qr/eam…）；`get_object` 回 `canonical_id`+`identifiers`
- [x] 实体匹配、去重和冲突处理 — `resolve_match` 多命中 → `conflict`，禁止静默合并；重绑拒 `ConflictError`
- [x] 多数据源映射与权威来源 — `semantic_mappings.source_of_truth`；测 `test_attribute_freshness_stale_flag`
- [x] 数据血缘、质量和新鲜度 — `freshness_sla_seconds` + `attrs._meta.freshness`
- [x] 历史数据和有效时间管理 — `entity_state_history`；测 `test_entity_state_history.py`

### 3. 业务执行（基线 0.5/6 → 现 6/6）
- [x] 业务规则与约束 — `OntologyRule` + `evaluate_rules`；测 `test_evaluate_rules_*` / `test_rule_deny_persists_denied_execution`
- [x] Action 定义和参数 Schema — `ActionType` + builtins `device.set_status` / `device.record_note`；测 `test_list_actions_seeds_builtins`
- [x] 前置条件、校验和执行结果 — `ActionRuntime.execute` 校验 required + 状态机；结果落 `action_executions`
- [x] 事务、幂等、重试和补偿 — 幂等键唯一；测 `test_low_risk_action_succeeds_and_is_idempotent`（补偿钩子字段预留）
- [x] 工作流、审批和人工确认 — 高风险单次 30m `ActionApproval`；测 `test_high_risk_requires_approval_then_updates_state`
- [x] 事件与时序数据处理 — S2 事件表 + `entity_state_history` 停机窗查询

### 4. 安全与治理（基线 3/6 → 现 6/6）
- [x] 用户、角色、组织和 Agent 身份 — Keycloak + API Key + on-behalf
- [x] 对象、字段、关系级权限 — 行 ACL + `structured_field` / `object_relation`；`get_object` 剥字段；测 `test_field_acl_rollback.py`
- [x] Action 执行授权 — `ApiScope.ACTION`；Open `/open/actions*` + MCP 工具门禁
- [x] 运行时权限校验 — Action 路径校验 scope + approval actor/payload；读路径 ACL 仍生效
- [x] 审计、版本、审核、发布和回滚 — `POST …/rollback` 重激活历史 published
- [x] 数据和日志访问治理 — `semantic_entities.owners`；`ApiCallLog` 按 org 隔离；测 `test_governance_owners_logs.py`

### 5. AI 与开发者生态（基线 3.5/6 → 现 6/6）
- [x] Ontology 查询 API — `/open/ontology/*`、`/open/objects/*`
- [x] MCP 语义查询和实体解析工具 — `describe_ontology` / `get_object` / `query_objects` / `traverse`
- [x] MCP Action 调用和结果回传 — `list_actions` / `approve_action` / `invoke_action`
- [x] Agent 上下文和权限传递 — on-behalf + scopes（含 `action`）
- [x] 可视化模型管理工具 — Studio 关系画布（SVG）+ Inspector
- [x] 测试、监控、发布和 SDK — `test_ontology_actions.py`；`ACTION_CALLS`；`sdk/python` + `sdk/typescript`

**当前计数：29 / 29（GATE-I3 / Wave C 已齐）。对外可表述：工业级 Ontology（Semantic + Identity + Governance + Kinetic）。**

---

## 执行约定

1. 先把条目标为进行中再改代码；完成即勾选并写清验收证据（测例名 / 纪要路径）。
2. 大项拆子任务；每项必须带**测试完整性**条目（单测 + 必要的 API/MCP/浏览器冒烟）。
3. 继续遵守：ABox 仍在 PostgreSQL；不上 RDF 库；管理助手「计划→风险→确认→执行→校验」模式留给阶段三复用。下一期 Neo4j 只做派生投影，不替代 PG，也不改现有五菜单。
4. 「明确不做」见文末，避免范围蔓延。

---

## 阶段一 · 工业本体建模（本季必做 · O1–O5）

> 对应报告 P0。目标：从「KO 标签图」升级为「类型化工业对象 + 有向关系 + Agent 可自描述/可查询」。

### O1 工业核心对象模型（ISA-95 骨架）

- [x] **O1.1 TBox / 枚举扩展**  
  `ontology/enterprise.ttl` v1.1.0 + `catalog.py`：`IndustrialObject` 及 Site/Area/Line/Equipment/Component/Material/Operation/ProcessParameter/FailureMode/Event；术语/KO 增 `component`/`failure_mode`；域 `equipment` → OWL `EquipmentDomain` 避免冲突。  
  **测**：`pytest tests/test_ontology_contract.py`（含工业类与命名不冲突断言）。
- [x] **O1.2 类型化属性 schema**  
  `ontology/attributes.py`：工业类型 + equip meta 扩展字段；数量必须 `{value,unit}`；未知键/越界/缺单位硬拒绝；`GET …/attribute-schemas`；`create_record` 门禁；管理端新建记录可选类型并填 attrs JSON。文档见 `docs/ontology.md`。  
  **测**：`pytest tests/test_structured_attrs.py`。
- [x] **O1.3 结构化表扩展**  
  迁移 `0029`：`structured_records` 父级列 + 索引；工业类型可入 equipment 域；`derive_parent_ref`；`GET …/records/children`。说明见 `docs/ontology.md`。  
  **测**：`pytest tests/test_industrial_records.py`。

### O2 对象间有向、类型化关系

- [x] **O2.1 `object_relations`（或等价）**  
  表 `object_relations`（迁移 `0030`）+ `ObjectRelationService` CRUD；边可连 terminology / ko / structured；关系类型 hasPart、locatedIn、hasFailureMode、causedBy、consumes、workOrderFor、spareFor；自环与唯一边拦截；`GET/POST/DELETE …/object-relations`。  
  **测**：`pytest tests/test_object_relations.py` + ontology contract industrial relations。
- [x] **O2.2 核心关系硬校验**  
  `ontology/constraints.py`：`hasPart` / `hasFailureMode` / `causedBy` / `workOrderFor` / `spareFor` 硬拦截 domain/range；`locatedIn` / `consumes` 软告警；创建响应与审计带 `warnings` / `ontology_warnings`。  
  **测**：`pytest tests/test_object_relations.py`（含硬拒 + 软告警）。
- [x] **O2.3 管理端关系编辑**  
  结构化管理页选中对象后可列出/创建/删除有向边；方向、关系类型、对端类型与 ID；非法边前端提示拒收。API：`/admin/structured/object-relations`。  
  **测**：`pytest tests/test_object_relations.py`（含路由注册）+ 管理页关系卡片。

### O3 有向图遍历（检索 + Open API）

- [x] **O3.1 遍历区分方向与边类型**  
  `traverse_ko_relations` / `GraphConfig.direction`：out/in/both + `relation_types` + `path`；`traverse_object_relations` 工业有向边。  
  **测**：`pytest tests/test_graph_retrieval.py`（有向 KO + causedBy 诊断链正反向不同）。
- [x] **O3.2 问答/检索可选使用有向扩展**  
  `retrieval/diagnosis.py`：对象出边（hasFailureMode/causedBy/…）+ KO causes/depends_on 出边与 mitigates 入边；`KoAccess` 二次 ACL。检索侧可通过 `GraphConfig.direction`/`relation_types` 配置。  
  **测**：`pytest tests/test_diagnosis_graph.py`（有权召回 / 无权丢弃）。

### O4 Agent 本体与对象工具（MCP / Open API）

- [x] **O4.1 `describe_ontology`**  
  MCP + `GET /open/ontology/describe`；类/属性/工业关系/硬软约束由合约生成；需 `entity` scope。  
  **测**：`pytest tests/test_ontology_tools.py`。
- [x] **O4.2 `get_object`**  
  MCP + `POST /open/objects/get`；按 object_id / external_id 取属性与邻居。  
  **测**：同上（设备种子 + equipment/failure_mode）。
- [x] **O4.3 `query_objects`**  
  MCP + `POST /open/objects/query`；类型 + status/line/equipment/q 分页。  
  **测**：同上。
- [x] **O4.4 `traverse`（有向）**  
  MCP `traverse` + `POST /open/graph/walk`；`graph_traverse` 增 direction/path；共用 O3 实现。  
  **测**：同上 + open_entity 回归。

### O5 试点打穿：「设备故障诊断助手」

- [x] **O5.1 种子/演示数据**  
  `seed_equipment` 扩展 ISA-95 + FMEA：产线层级、部件、断纱故障模式、有向边（hasPart/hasFailureMode/causedBy/workOrderFor/spareFor）+ 既有处置 KO。  
  **测**：`pytest tests/test_diag_gate.py::test_seed_diagnosis_chain_idempotent`；CLI `structured seed-equipment`。
- [x] **O5.2 诊断问答金标（人审）**  
  ≥20 道结构金标 `tests/fixtures/diag_gold.jsonl`；`test_diag_gold_structural_gate`；纪要 `docs/testing/diag-pilot.md`。LLM 人审可后续叠加。  
  **测**：`pytest tests/test_diag_gate.py` 退出码 0。
- [x] **O5.3 端到端冒烟脚本**  
  `test_diag_smoke_tool_script`：describe → query → traverse → get_object。  
  **测**：同上；步骤见 `docs/testing/diag-pilot.md`。
- [x] **O5.4 功能完整性检查表**  
  见 `docs/testing/diag-pilot.md` GATE-1 表：对象 CRUD、硬校验、有向遍历、四工具、ACL 测、门禁、管理端关系卡片。

### 阶段一门禁勾选

- [x] **GATE-1** 一条试点产线（或等价数据集）建模完成  
- [x] **GATE-1** 「设备 → 工单 → 备件」经 `get_object` / `query_objects` / `traverse` 可查  
- [x] **GATE-1** O1–O5 相关 pytest + O5.3 冒烟全绿  
- [x] **GATE-1** 诊断金标门禁通过  

---

## 阶段二 · Ontology Studio + 数据接入与规模化（GATE-1 已过 · 可开工）

> 对应报告 P1。主线 **OS***（语义治理工作台）+ **S***（实例同步 / 权限 / 评测）。  
> OS 承接「读表 → AI 建议 → 审核 → 发布」；S1 做实例 CDC（映射发布后方可正式同步）。  
> 参考能力形态：Collibra 式 Semantic Layer（实体 / 属性 / Represented by column / Approve-Reject），**不上** Collibra/RDF 商店。

### Ontology Studio（OS* · 组织语义层）

- [x] **OS1 语义模型版本与发布**  
  迁移 `0031`：`semantic_model_versions` + entities / attributes / mappings；draft→publish（需至少一 approved 实体）；一 org 一 active；`/admin/ontology/*`；`describe_ontology` 默认 `scope=summary`（不含全量 attrs）+ `version=published`；草稿对 Agent 不可见。  
  **测**：`pytest tests/test_semantic_model.py` + `test_ontology_tools.py`。
- [x] **OS2 数据源 schema 导入**（承接原「读结构」；设备库表到位后立刻开）  
  `POST /admin/ontology/schema-import`：JSON tables/columns → draft entities/attrs/mappings；二次导入幂等；可选 `auto_approve`。  
  **测**：`pytest tests/test_semantic_model.py::test_schema_import_idempotent`。
- [x] **OS3 AI 建议 + 审核台**（细化原 S3）  
  `POST …/suggest`（启发式中文名/描述/类型）+ `POST …/batch-status`（Approve/Reject/draft）；未 Approve 实体不可发布；审计 `semantic_model.suggest` / `batch_status`。  
  **测**：`pytest tests/test_semantic_model.py`（含 `test_suggest_and_batch_approve`）。
- [x] **OS4 Ontology Studio 前端**  
  `/admin/ontology`：版本列表 + 实体/属性表（Represented by）+ schema 导入 + 建议 + 批量 Approve + 发布；权限 `admin:retrieval`。  
  **测**：`frontend` locale 键对齐；浏览器冒烟 草稿→批准→发布（与 MCP published 一致）。

### 数据接入与规模化（S*）

- [x] **S1 真实 MES/EAM 增量接入 1 家**（游标/CDC；非仅全量轮询）  
  **前置**：该源至少一条映射经 OS 发布。OS2=语义映射，S1=实例数据。  
  - [x] **S1.1 游标增量能力**（可先于真实源）：`meta.incremental` + `sync_cursor` 水位；CSV 按 `updated_at` 过滤；REST 传 `updated_since`；成功后才推进游标；`force_full` 全量；dry-run 不写游标。  
    **测**：`pytest tests/test_structured_sync.py`（`test_csv_incremental_cursor_resume` / `test_rest_incremental_passes_updated_since`）。  
  - [x] **S1.2 真实源接入**：`connector=mysql`（`password_env`，不落库密文）；`probe-mysql` CLI；增量 cursor；测例 `test_structured_mysql.py`；文档 `docs/ops/structured-connectors.md`。  
    **联调**：`10.10.130.199:3306` / `maintaince.device_info`；源 `MES device_info`（`70ad73a59d47488f84a5bd535fb8b855`）；`column_map`=`id`（`device_number` 有重复）/`device_name`/`device_location`/`status`/`create_time`；全量 sync **created=5306**；密码仅 `MES_MYSQL_PASSWORD`。  
    **Agent 调试链**：`python -m app.cli structured wire-mes-chain` → 术语「电脑编织横机」+30 条 links + 发布 Studio `mes-device-info-*`；Open `get_object` 回 `links`+`attrs.col_device_number`。  
    **增量水位验收**：`test_mysql_incremental_skips_unchanged_watermark`（force_full 后第二次 incremental → `devices.created==0`）；套件 `pytest tests/test_structured_mysql.py -q` 全绿。水位字段优先 `update_time`，本源仅有 `create_time`（见 connectors 文档限制）。
- [x] **S2 状态历史 / 报警事件时间表**  
  `structured_records` 增 `occurred_at` / `ended_at` / `event_type`（迁移 `0032`）；创建 event 时 denorm；Open `query_objects` 支持 `event_type`+时间窗；`POST /open/objects/aggregate`（count）+ MCP `aggregate_objects`；种子 `EVT-DT-01/02`、`EVT-AL-01`。  
  **测**：`pytest tests/test_structured_events.py`（denorm + 停机窗口 query/aggregate）。
- [ ] ~~**S3 半自动本体构建**~~ → **并入 OS3**（不再单开；审核台即 Studio）
- [x] **S4 代用户授权（on-behalf-of）**  
  新 scope `on_behalf`；头 `X-On-Behalf-Of: <user_id|username>`；身份切到终端用户 principals（须与 client 绑定 dept/group/role 有交集）；`whoami` 回传 `on_behalf_of` / `acting_user_*`。  
  **测**：`pytest tests/test_on_behalf.py`（含同一应用 Alice 可见 EQ-A、Bob 不可见）。
- [x] **S5 结构化行级权限**（工厂/车间等挂 ACL）  
  `resource_acl.resource_type=structured`；无 ACL=组织内默认可读；有 ALLOW=受限；DENY 优先；`GET/PUT /admin/structured/objects/{type}/{id}/acl`；Open `get_object` / `query_objects` / `traverse` 过滤。  
  **测**：`pytest tests/test_structured_acl.py`（org 默认 / 受限 / DENY 对抗）。
- [ ] **S6 规模化评测**（≥5000 文档、≥300 人审题；参数/近似型号/多跳诊断；重标拒答阈值）  
  **测**：评测纪要 + 阈值变更 ADR/配置说明。  
  **GATE-2 数据路径最小证据（非满额 S6）**：`pytest tests/test_diag_gate.py -q` 全绿（现象→根因→工单/备件/本体工具）；满额人审与 ≥5000 文档仍待 R1/S6。

### 阶段二建议顺序

1. **OS1** → **OS2**（有表结构即可）→ **OS3** → **OS4**  
2. 映射发布后开 **S1** 增量同步  
3. **S4 / S5** 可与 Studio 后期并行；**S6** 在数据与语义稳定后  
4. 可并行 **R1**（不挡主线）

### 阶段二门禁勾选

- [x] **GATE-2** 至少 1 条真实源经 OS 映射发布 + S1 增量同步稳定运行  
  证据：`MES device_info` + Studio 发布 + `test_mysql_incremental_skips_unchanged_watermark` + 联调 created=5306。
- [x] **GATE-2** OS1–OS4 相关单测 / 冒烟全绿；`describe_ontology` 仅 published + scope  
  证据：`test_semantic_model.py` / Studio 冒烟；MCP `describe_ontology` 仅 published。
- [x] **GATE-2** S4+S5 权限测通过  
  证据：`test_on_behalf.py`、`test_structured_acl.py`。
- [ ] **GATE-2** S6 指标达标并留纪要（满额未过：`eval s6-scaffold` 可生成 ≥5000 合成文档 + ≥300 审题；需 `human_reviewed≥300` + 纪要；`diag_gate` 仍绿）

---

## 阶段三 · 受控执行（排期待定 · 未过 GATE-2 不开工）

> 对应报告 P2。编号 W*。复用 `services/admin_agent/` 模式。

- [ ] **W1 外部 Agent 受控写操作**（开工单 / 备件申请 / 回写处置；计划→风险→确认→执行→校验）  
  **测**：高风险无确认必失败；确认后事务 + 校验；审计完整。
- [ ] **W2 工艺文档专项**（参数卡/点检表结构化；检索「当前有效版 SOP」）  
  **测**：旧版 SOP 不进正式回答证据（或标记废弃）。
- [ ] **W3 主备 + 异地备份**（产线嵌入前）  
  **测**：恢复演练纪要。
- [ ] **W4 Agent 端到端任务评测集**  
  **测**：多步任务回归门禁。

### 阶段三门禁勾选

- [ ] **GATE-3** 高风险 Action 100% 经人工确认  
- [ ] **GATE-3** W4 评测通过  
- [ ] **GATE-3** W3 演练签字/纪要  

---

## 下一期 · 本体工程复刻（QONT* · 进行中）

> 对照 demo.qontology.cn「供应链采购与仓储协同本体」点过的菜单，按行为复刻，不搬 Java / 页面皮肤。  
> **不推翻**企业本体管理已有五项：术语表、结构化数据、Ontology Studio、跨系统身份、规则与动作。新页面做侧栏同级入口，旧路由、旧 API、旧发布语义保持。  
> PostgreSQL 仍是唯一真相源。Neo4j 只在 QONT11 作为派生图，经 outbox 投影，可从 PG 全量重建。  
> 未采纳的 AI 候选不得进入已发布版本，不得写生产 ABox。不上 SPARQL / Jena。  
> 复刻功能形状；不复刻演示里对不上的样例（质量报告里的用户/商品、版本差额全 0、时序里的泵站文案）。  
> 已有 `cardinality` 硬校验、`OntologyRule` 动作门禁、OS3 字段建议、MCP `traverse` 都保留。

### QONT1 本体项目与版本

- [x] **QONT1.1 项目**  
  组织内可有多份本体项目（名称、命名空间、说明）。旧 Studio 语义模型不挂项目也能发布、回滚、被 MCP 读取。  
  **测**：旧 `test_semantic_model.py` 仍绿；新项目 CRUD 不改「一组织一份 active published」的既有语义。  
  证据：`pytest tests/test_ontology_project.py tests/test_semantic_model.py` 12 passed；API `/admin/ontology-eng/projects`；侧栏「本体工程」。
- [x] **QONT1.2 版本链**  
  项目下多版本：版本号、基准版本、启用/禁用、描述、当前版本。新建可指定基准。切换当前版本不影响已发布 Studio 模型。  
  **测**：v1 → v1.1（基准 v1）→ v2（基准 v1.1）；禁用版本不可被选为当前。  
  证据：单测 `test_version_chain_and_disabled_cannot_activate`；浏览器 SupplyChain-A 见 v1/v1.1(Current)/v2(Disabled)；禁用 activate → 422。
- [x] **QONT1.3 项目切换**  
  本体工程页顶栏切换项目和版本；术语、类型、关系、公理、规则、目标都按 `project_id + version_id` 隔离。  
  **测**：两个项目各建一条类型，列表互不可见。  
  证据：浏览器 A=`Supplier` / B=`Buyer` 互不可见；旧术语表 `/admin/terminology` 仍可打开。

### QONT2 建模目标

- [x] **QONT2.1 目标**  
  问句、问题来源、业务场景、优先级（高/中/低）、验收标准（各限 256 字）、验证状态（已覆盖 / 待验证 / 未覆盖）。可按优先级和状态筛选。  
  **测**：缺问句拒绝；列表筛选与分页。  
  证据：`pytest tests/test_ontology_goals.py`；空问句 API 422；浏览器列表筛选/分页控件可用。
- [x] **QONT2.2 关联**  
  目标可关联本版本的对象类型和对象关系；详情三个页签：类型、关系、验证任务。  
  **测**：关联后详情能列出来；删类型时关联一并解除，不删目标。  
  证据：单测 `test_goal_links_survive_type_delete`；浏览器详情「关系」页签可见 `owns`；删类型后目标仍在。
- [x] **QONT2.3 验证任务**  
  填写任务名、判断结果（已覆盖 / 未覆盖）、判断说明。最近一次判断回写目标的验证状态。  
  **测**：连续两条验证记录都保留；状态等于最后一条。  
  证据：浏览器验证页签保留 `spot check`/`recheck`；状态=已覆盖。

### QONT3 语义资产

- [x] **QONT3.1 术语补字段**  
  在现有术语上补英文名、业务缩写、来源、启用/禁用。已有别名、相关术语抽屉、删除关系保持可用。对象类型名称从本项目术语中选择。  
  **测**：`test_terminology_relations.py` 仍绿；停用术语不能被新类型选中，已引用的不自动断开。  
  证据：`pytest tests/test_ontology_semantic_assets.py`；浏览器术语表可见英文名/业务缩写/来源；类型创建从启用术语下拉选择。
- [x] **QONT3.2 业务数据类型**  
  六种模板：文本（长度、格式）、整数（单位、上下限）、小数（单位、上下限、总位数、小数位）、布尔（true/false 文案）、日期（最早/最晚、展示格式）、枚举（指向枚举，来源分当前项目 / 全局）。  
  **测**：小数位数、长度、日期格式各自拒绝非法定义。  
  证据：单测拒绝非法 scale/length/format；浏览器创建 `OrderAmountUI` decimal。
- [x] **QONT3.3 枚举**  
  枚举类型 + 枚举项（标签、键值、排序、启用、描述、备注）。详情页能看到引用它的业务数据类型。键值在同一枚举内唯一。  
  **测**：被引用的枚举禁止删除；停用项不再出现在新规则的可选值里。  
  证据：单测唯一键/引用保护/enabled_only；浏览器 `OrderStatusUI` + 枚举项抽屉。
- [x] **QONT3.4 属性引用**  
  对象属性二选一：平台基础类型，或业务数据类型（当前项目 / 全局）。已有 `unit` / `enum_map` 的工业属性 schema 不改写。  
  **测**：选业务类型「订单金额」后，写入越界小数被拒；旧 `test_structured_attrs.py` 仍绿。  
  证据：`validate_type_attr_value` 拒 `1000.01`；浏览器类型属性 `amount`→business；`test_structured_attrs.py` 仍绿。

### QONT4 对象类型

- [x] **QONT4.1 类型树**  
  管家可建类型：上级（空为顶级）、从术语选名称、颜色、显示顺序、描述。支持新增子级。工业枚举类型和 `semantic_entities` 仍走原页面。  
  **测**：组织 → 供应商 / 采购方；不能把类型设成自己的子孙。  
  证据：`test_ontology_type_tree.py` 环路拒绝；浏览器「飞织工单」上级=ACL；迁移 `0047`。
- [x] **QONT4.2 类型属性**  
  类型详情维护属性：名称、代码、描述、基础类型或业务数据类型。代码在类型内唯一。  
  **测**：重复代码拒绝；改业务类型后按 QONT3.4 校验样例值。  
  证据：单测重复 code Conflict；类型详情抽屉维护属性。
- [x] **QONT4.3 类型挂目标**  
  新建或编辑类型时可导入建模目标；类型详情能看到已挂目标。  
  **测**：与 QONT2.2 双向可见。  
  证据：`link_type_goals` / `get_type_detail` 与 goal.types 双向；浏览器详情含「建模目标」。

### QONT5 对象类型关系

- [x] **QONT5.1 自定义关系**  
  起点类型、关系名、终点类型、描述。可逆时必填反向名称，不可逆则不保存反向名。挂建模目标。  
  **测**：可逆缺反向名拒绝；「提供 / 由供应商提供」两个方向都能查到同一条定义。  
  证据：`test_ontology_relations.py`；浏览器 `provides`/`providedBy` ACL→Buyer；迁移 `0048`。
- [x] **QONT5.2 与旧边并存**  
  现有 `object_relations` 及 hasPart、locatedIn 等硬/软校验不改。新关系定义是 TBox；实例边仍写 PG，并走 domain/range 校验。已有 cardinality 超限拒绝保留。  
  **测**：`test_object_relations.py` 仍绿；新关系起点类型不对时拒绝写实例边。  
  证据：`ontology_eng_relation_edges` domain/range 校验；`test_object_relations.py` 仍绿。

### QONT6 模型公理

- [x] **QONT6.1 五种公理**  
  子类型、等价、互斥、Domain/Range、属性范围。级别：提示 / 警告 / 错误。按类型切换表单字段。  
  **测**：五种各保存一条；缺主体类型拒绝。  
  证据：`test_ontology_axioms.py`；浏览器「模型公理」创建 subtype/error/ACL；迁移 `0049`。
- [x] **QONT6.2 校验**  
  错误级：子类型环、等价且互斥、关系端点与 Domain/Range 不一致、属性取值超出属性范围，写入时拒绝。警告和提示只记警告，不拦写入。与 `constraints.py` 已有硬规则叠加，不放宽旧规则。  
  **测**：等价+互斥拒绝；警告级 Domain 不匹配仍写入并带 warning。  
  证据：单测等价+互斥 Conflict；警告级 domain mismatch 写入并返回 `warnings`。

### QONT7 数据规则

- [x] **QONT7.1 四类规则**  
  与动作门禁 `ontology_rules` 分开建表。类型：必填（为空）、枚举（不属于）、取值范围（仅整数/小数；大于、大于等于、小于、小于等于、等于、不等于）、格式（仅日期，不匹配格式）。条件关系：任一满足（OR）/ 全部满足（AND）。失败提示单独填写。  
  **测**：仓库名称为空或仓库编码为空（OR）失败；经办人员与库位同时为空（AND）才失败。动作规则测试仍绿。
- [x] **QONT7.2 实例门禁**  
  错误级在结构化记录写入时执行；警告/提示写入成功并返回提示。只检查本版本已发布或当前草稿中、绑定到该对象类型的规则。  
  **测**：入库数量小于等于 0 被错误级拒绝；日期不匹配格式按级别提示。

### QONT8 AI 辅助建模

- [x] **QONT8.1 任务**  
  任务名、描述、状态（待执行 / 解析成功 / 解析失败）、失败原因、候选数。文件来源：上传（5MB，txt/pdf/html/xlsx/xls/docx/csv/md/ttl）或从已有知识文件选择。失败可重新解析。  
  **测**：超限和非法后缀拒绝；不选文件不能进入解析。  
  证据：`pytest tests/test_ontology_ai_tasks.py` 3 passed；API `/ai-tasks` 上传/解析门禁；本体工程页「AI 辅助建模」。
- [x] **QONT8.2 解析流水线**  
  文档结构化 → 证据索引（文件、页、章节、段落、表格）→ 四轮：目标/术语/枚举，类型骨架，属性与关系，公理与数据规则。每轮记录模型名、耗时、摘要；可展开该轮思考过程。超时保留已完成轮次并标记失败。  
  **测**：用夹具文档跑通四轮（模型可替换为测试假模型）；中途失败时前序候选仍在。  
  证据：`pytest tests/test_ontology_ai_pipeline.py tests/test_ontology_ai_tasks.py`。
- [x] **QONT8.3 候选审核**  
  页签：解析过程、建模目标、术语、枚举、对象类型、属性、关系、公理、数据规则。每条有采纳状态。可看来源原文位置。支持单条采纳和批量采纳。采纳只写入该项目的草稿版本。  
  **测**：采纳后草稿里出现对应元素，已发布版本不变；来源能回到证据段落。不替代 OS3 的字段建议。  
  证据：`pytest tests/test_ontology_ai_adopt.py`；采纳写入当前草稿，非当前版本与 Studio 已发布模型不变。

### QONT9 版本对比与导出

- [ ] **QONT9.1 元素级对比**  
  任选两个版本，列出目标、术语、枚举、类型、属性、关系、公理、数据规则的新增、删除、改名和字段变更。不只比数量。  
  **测**：v1.1 新增一个属性和一条关系，对比结果各一条新增，其余为空。
- [ ] **QONT9.2 导出**  
  当前版本可导出 TTL，类和对象属性与项目内类型、关系一致。不提供 SPARQL 端点。  
  **测**：导出文件通过现有 `ontology validate` 能解析；与 `enterprise.ttl` 的平台类不互相覆盖。

### QONT10 质量中心

- [x] **QONT10.1 三类检查**  
  结构：Domain/Range、子类型环、等价与互斥冲突。目标：每个建模目标是否挂了类型或关系，并按最近验证任务算覆盖率。数据：对抽样实例跑 QONT7。输出通过率、问题条数、严重/一般。  
  **测**：造一条等价且互斥，报告里出现一条严重问题；目标未挂元素则算未覆盖。  
  证据：`pytest tests/test_ontology_quality.py`；`GET /quality` 返回通过率、严重/一般和目标覆盖。
- [x] **QONT10.2 去处理**  
  问题行跳到对应公理、规则或目标，不直接改数据。可导出当次报告。开始验证写一次运行记录。  
  **测**：跳转打开的是该条公理；导出含运行时间和问题列表。  
  证据：`pytest tests/test_ontology_quality.py`；严重问题 `target_id` 为该条等价公理；导出含 `started_at` 与问题列表。每次检查写入一条 `ontology_eng_quality_runs`。

### QONT11 Neo4j 派生图

- [x] **QONT11.1 运行**  
  compose 增加 Neo4j。连接、库名、开关走配置。关闭开关时，建模 API 与现有 `traverse` 仍只走 PG。  
  **测**：开关关闭时相关 pytest 不连 Neo4j 也绿。  
  证据：`pytest tests/test_neo4j_switch.py tests/test_graph_retrieval.py tests/test_ontology_tools.py`；`NEO4J_ENABLED` 默认 false 时不导入驱动、不建连接，读路径为 postgres。
- [x] **QONT11.2 投影**  
  类型、子类型、关系定义、实例边在业务事务内写 outbox；worker 幂等写入 Neo4j。节点带 `org_id`、`project_id`、`version_id`。文档块、向量、动作审批不写入。  
  **测**：同一边重复投递只保留一条；删 PG 边后投影删除 Neo4j 边。  
  证据：`pytest tests/test_ontology_graph_project.py`；同一 `edge_id` 重复投递只留一条，删除 PG 边后投影边消失。节点带 `org_id`、`project_id`、`version_id`。`chunk` / `vector` / `action` 不写入。开关关闭时 handler 不导入 Neo4j。
- [ ] **QONT11.3 重建**  
  CLI 可按组织或项目从 PG 全量重建，先清该范围再灌入。  
  **测**：清空 Neo4j 后重建，类型数和实例边数与 PG 一致。

### QONT12 图谱探索

- [ ] **QONT12.1 常规与关系视图**  
  左侧实例树，主图展示实例和关系。关系视图可切换力导、网络、层次、环形、同心圆。点节点看属性、关联三元组。搜索按实例名或「主体 关系 客体」提示。  
  **测**：浏览器点开一个种子实例，属性与 PG 一致；无权限实例不出现。
- [ ] **QONT12.2 时序与表格**  
  时序列出实例事件和关系事件，可按类型和日期过滤，并能在图上定位参与实例。表格是主谓宾清单，可按主体、类型、关系、客体筛选。  
  **测**：种子事件能筛出并定位；表格行数等于当前用户可见的实例边。
- [ ] **QONT12.3 读路径**  
  图查询走 Neo4j，正文和 ACL 回 PG 复核。开关关闭时探索页改为走现有 PG 遍历，页面仍可用。现有 MCP `traverse` 契约不变。  
  **测**：`test_graph_retrieval.py`、`test_ontology_tools.py` 仍绿；无权边被二次剔除。

### QONT13 菜单、文案与回归

- [ ] **QONT13.1 入口**  
  本体管理下新增上述页面，权限仍用 `admin:retrieval`。原五个子菜单的路径、文案和操作不删不改。中文文案与现有本体菜单一致。  
  **测**：浏览器逐页打开旧五菜单，术语关系、Studio 发布、身份、规则与动作、结构化关系卡片仍可用。
- [ ] **QONT13.2 套件**  
  新单测覆盖 QONT1–QONT12 的服务层；旧本体套件无失败。  
  **测**：`pytest` 本体相关现有文件 + 新 `test_ontology_project.py` 全绿。

### 下一期顺序

1. QONT1 项目版本 → QONT2 目标 → QONT3 语义资产 → QONT4 类型 → QONT5 关系  
2. QONT6 公理 → QONT7 数据规则 → QONT10 质量  
3. QONT8 AI 候选（假模型可测，再接真实模型）  
4. QONT11 Neo4j → QONT12 图谱 → QONT9 对比导出 → QONT13 回归  

### 下一期完成标准

- [ ] 旧五菜单行为与对应旧测试保持通过  
- [ ] 用一份项目走通：目标 → 术语/枚举/类型/关系 → 公理和数据规则 → 质量报告 → 图谱能点开实例  
- [ ] AI 候选采纳后只在草稿；发布仍走现有 Studio 发布语义  
- [ ] Neo4j 清空后可由 PG 重建；关闭 Neo4j 时探索和 `traverse` 仍可用  

---

## （可选）RAG 评测加固 · 不挡菜单

- [ ] **R1** 真题扩充 + 人审抽检（工具齐，人审可选）  
- [ ] **R2** 拒答阈值重标定（报告已出，未改阈值）  
- [ ] **R3** 工程图 / P&ID（低优先）  

---

## 建议执行顺序

### 阶段一（已完成）

1. O1 → O2 → O3 → O4 → O5 → **GATE-1** ✓

### 阶段二（当前 · 菜单产品面）

1. OS1–OS4 + S1–S5 + Metric/QueryPlan/Drift/告警 ✓  
2. **P0 FIX**（Studio 漂移/filter/试跑/通知）✓  
3. **P0 MENU**（身份冲突处置 / 动作 handler 白名单 / 术语关系删除）✓  
4. ~~S6ENRICH / A4 满额人审 / R1·R2 主线~~ → **归档为可选评测**（见文首）  

### 下一期（进行中 · 不改已有五菜单）

1. **QONT1 ✓** → **QONT2 ✓** → **QONT3 ✓** → **QONT4 ✓** → **QONT5 ✓** → **QONT6 ✓** → **QONT7 ✓**（只写 PostgreSQL）→ **QONT10.1 ✓** → **QONT10.2 ✓** 质量  
2. **QONT8.1 ✓** → **QONT8.2 ✓** → **QONT8.3 ✓** 文档候选（未采纳不进已发布）  
3. **QONT11.1 ✓** Neo4j 运行 → **QONT11.2 ✓** 投影 → QONT11.3 重建 → QONT12 图谱  
4. QONT9 元素级对比与 QONT13 回归收口  

---

## 明确不做 / 搁置

- [ ] ~~Wiki 多人实时光标协同~~ → **不做**
- [ ] ~~截屏物理防泄漏~~ → **不做**（水印 + 制度）
- [ ] ~~RDF 三元组库 / SPARQL / Ontop / Collibra 商店~~ → **不做**
- [ ] ~~Neo4j 作为真相源，或用它替换现有 PG 遍历 / MCP `traverse`~~ → **不做**；下一期 QONT11 只增加可从 PG 重建的派生图
- [ ] ~~把 Ontology 当 RAG 文档 / 用检索代替 describe/query/traverse~~ → **禁止**
- [ ] ~~未审核 AI 建议直接写正式 TBox 或生产 ABox~~ → **禁止**
- [ ] ~~未过 GATE-1 就做 S/W~~ → **已解除（GATE-1 过）；未过 GATE-2 不做 W***  
- [ ] 多工厂强隔离正式方案 → 阶段二权限模型稳定后再评估
- [x] ~~Query Plan A 镜像执行 MVP~~ → **已完成**（`plan_query`/`execute_plan`/`list_mappings`）
- [x] ~~Schema Drift Detection~~ → **已完成**
- [x] ~~告警中心产品化 MVP~~ → **已完成**（企微/钉钉/规则引擎仍另开）
- [x] ~~定时 drift Worker + 最小 invalid 告警~~ → **已完成**
- [x] ~~Query Plan 联邦直连（单源 SQL MVP）~~ → **已完成**

---

## 已完成归档

### 2026-11 整改板（A/B/C/D 原项）

- [x] A1–A4 评测金标与站内 138 题真实模型基线  
- [x] B1–B8 密级 / 中途撤权 / ACL DENY / 同义词 / 群机器人 / 受控库 / 批量重处理 / CSV·REST 连接器  
- [x] C1–C7 空状态 / 本体说明入口 / 侧栏 / 移动端 / 越语 / 发送钮 / a11y  
- [x] D1–D5 备份演练 / 告警通道 / 暴露面 / 单机 HA ADR / PII·ClamAV  

### 概念层（更早）

- [x] 术语表 + 别名扩展 + IT 种子  
- [x] Chunk `entity_ids` + retag CLI  
- [x] KO 类型 + `ko_relations`  
- [x] 图多跳 RRF + ACL  
- [x] 多跳金标 + graph-gate  
- [x] 结构化设备与可扩展域  
- [x] Open API entity/graph  
- [x] 种子挂接、问答相关概念、管理端关系预览  
- [x] OWL 合约（无 SPARQL）  
