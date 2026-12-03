# W1 外部 Agent 受控写操作 — 规格预研

> **状态**：沙箱切片已落地（PG mock handlers）。外系统 MES/WMS 连接器仍待。  
> **对照已实现**：Wave C runtime + W1 三类 Action：`work_order.start` / `spare_part.request` / `disposition.writeback`。  
> **日期**：2026-11-28（实现切片 2026-11-28）

## 1. 目标

让外部 Agent（MCP / Open API）在产线场景受控执行：

1. 开工单（work order start / create）
2. 备件申请（spare-part request）
3. 回写处置（disposition / remediation writeback）

统一走：**计划 → 风险 → 确认 → 执行 → 校验**（对齐管理助手与现有 Action 审批）。

## 2. 与 Wave C 的差距

| 能力 | Wave C 现状 | W1 仍需 |
| --- | --- | --- |
| Action 类型 | `device.set_status` / `device.record_note` / `production.query_risk` / `material.transfer` | 业务 Action：`work_order.start`、`spare_part.request`、`disposition.writeback` |
| 目标系统 | 多数写 PG ABox / 状态历史 | 对接 MES / WMS（连接器 + 幂等外键） |
| 前置条件 | schema + OntologyRule + 状态机 | 产线/库存/工单状态约束 + 字段级 ACL |
| 审批 | HIGH / REQUIRE_CONFIRM → 30m 单次 `ActionApproval` | 复用；明确「谁可批准」角色矩阵 |
| 校验 | 执行后读回 PG | 外系统 ACK + 超时补偿钩子落地 |
| 评测 | `test_ontology_actions` / `test_mfg_closed_loop` | W4 多步任务集（另项） |

**结论**：W1 不是从零造 Action Runtime，而是在现有 Kinetic 骨架上补 **工业写动作类型 + 外系统适配 + 验收剧本**。

## 3. Agent 契约（映射现有 API）

```text
dry_run / list_actions
  → evaluate_rules + 风险等级
  → (HIGH) create approval + acknowledge_risk
  → approve_action（发起人或授权审批人，≤30m，单次）
  → invoke_action（携带 approval_id + idempotency_key）
  → post-CHECKS（读回对象状态 / 外系统回执）
  → 审计 admin/open action 日志
```

禁止：

- Agent 直接调 MES REST 绕过 Action
- 用 RAG 文档冒充 Action 结果
- 未过 GATE-2 对外部租户开放写 scope

## 4. 建议 Action 草案（实现阶段再落 schema）

### 4.1 `work_order.start`

- **输入**：`work_order_id` 或 `external_id` + `line_id` + `actor_note?`
- **前置**：工单可启动态；设备非 MAINTENANCE；调用方有对象 ACL
- **风险**：HIGH（改产线状态）
- **结果**：标准态 + 外系统工单号；写 `entity_state_history`

### 4.2 `spare_part.request`

- **输入**：`part_sku` / `canonical_id` + `qty` + `work_order_id?`
- **前置**：库存可读；qty>0；可选最小库存规则 deny
- **风险**：REQUIRE_CONFIRM 或 HIGH（按金额/关键件）
- **结果**：申请单 id；不静默扣库存（扣减另 Action）

### 4.3 `disposition.writeback`

- **输入**：`incident_id` / `device_id` + `disposition_code` + `evidence_refs[]`
- **前置**：枚举 disposition；证据在授权库内
- **风险**：HIGH
- **结果**：结构化处置记录 + 可选触发 KO / gap 关闭

## 5. 权限与审计

- Open/MCP 必须带 `ApiScope.ACTION`；on-behalf 仅服务账号允许的 principals
- 审批人：发起人或组织内 `admin:structured` / 明示审批角色（实现时定）
- 全量审计：`action_executions` + 现有 audit；临时秘密脱敏
- 字段级：写回 attrs 前剥无权字段（与 `get_object` 对称）

## 6. 验收（对齐 TASK W1 / GATE-3）

1. 高风险无 `approval_id` → 失败（已有测例模式）
2. 确认后事务成功 + 后置校验失败则整体失败/补偿标记
3. 幂等键重复调用不产生双工单
4. 审计可按 org 追溯 actor / on_behalf / action_type
5. MCP：`list_actions` 可见新类型；`invoke_action` 回传结构化结果

## 7. 明确不做（W1）

- W2 工艺文档专项 / 当前有效 SOP
- W3 主备与异地备份演练
- W4 端到端 Agent 任务评测集（可并行设计，不挡 W1 规格）
- RDF / SPARQL / 自由 SQL 写库
- 未审核 LLM 建议直接写生产 ABox

## 8. 依赖与开工条件

- [ ] GATE-2 S6：`human_reviewed≥300` + 纪要（`docs/testing/gate2-s6-minutes.md`）  
  **2026-11-28**：结构脚手架已齐（docs=5000 / reviews=300），`human_reviewed=0` → **仍禁止开工 W1 代码**
- [x] mes-demo Studio 联邦试跑已通（本地 E2E）
- [ ] 产品确认三种 Action 的外系统字段字典

## 9. 建议实现切片（过 GATE-2 后）

1. 仅 `work_order.start` 沙箱（PG mock 适配器）+ 测例  
2. 接真实 MES 只写沙箱库  
3. `spare_part.request` / `disposition.writeback`  
4. 补偿钩子与监控面板  

---

**本文件满足 ACEBF-F：规格预研完成；不包含代码开工。**
