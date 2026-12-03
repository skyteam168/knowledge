# 生产发布核对清单（D）

> 对照 `deploy/docker-compose.prod.server.yml` + **本机私有** `.env.prod.server`（gitignored）。  
> **禁止**把密码 / Token / API Key 写入本清单或提交 git。

## 发布前

- [ ] `.env.prod.server` 存在且权限受限（仅运维可读）
- [ ] 必填键非空（只核对**键名**）：`PUBLIC_URL`、`KEYCLOAK_PUBLIC_URL`、`POSTGRES_*`、`REDIS_*`、`MINIO_*`、`QDRANT_API_KEY`、`KEYCLOAK_ADMIN*`、OIDC/JWT 相关、`METRICS_TOKEN`（若开 observability）
- [ ] `POSTGRES_DB` / Keycloak DB 已在目标 PG 创建
- [ ] TLS 证书目录 `SSL_CERT_DIR` 与 `8443/8444/9443` 映射一致
- [ ] 镜像 `REGISTRY`/`TAG` 已构建并推到目标机可拉取
- [ ] 备份：PG dump + MinIO 桶策略确认（对齐 W3，未做演练则记风险）

## 启动

```bash
cd deploy
docker compose -f docker-compose.prod.server.yml --env-file .env.prod.server up -d --build --wait
# 可选观测
# docker compose -f docker-compose.prod.server.yml --env-file .env.prod.server --profile observability up -d
```

- [ ] `backend` / `frontend` / `worker` / `scheduler` / `outbox-dispatcher` healthy  
- [ ] `/health` `/ready` 200  
- [ ] Keycloak realm 可登录；前端 OIDC 回调 URL 与 `PUBLIC_URL` 一致  
- [ ] 抽样：问答一条 + Ontology Studio 打开 + Open/MCP `describe_ontology`（若已配 Key）

## 发布后

- [ ] 审计日志可写；无密钥明文落审计  
- [ ] Drift Worker / 告警通知抽检（可空 webhook）  
- [ ] 回滚路径：保留上一 `TAG`；compose 切回并 `up -d`

## 明确不做（本清单）

- 不在仓库提交 `.env.prod.server`  
- 不在聊天/纪要粘贴密钥  
- 未过 GATE-2 不对外开高风险 Action 写（W1）
