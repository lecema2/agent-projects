# Knowledge Access Service · 企业知识库检索鉴权与缓存优化

基于 [ageerle/ruoyi-ai](https://github.com/ageerle/ruoyi-ai) 固定提交 `c61adb74631a028e0d6356dfc208f822b821410a` 的组件级二次开发。本仓库保留原有三个鉴权/缓存组件，并增加一个**独立可运行的 Spring Boot 服务**，用于端到端验证权限、版本和缓存一致性。它不是完整 RuoYi AI 发行版，无外部模型、向量库或企业数据依赖。

Java 21 · Spring Boot 3.5.16 · Spring Security · MySQL 8.4 · Redis 7.4 · Flyway · Maven · Docker Compose

## 核心能力

- 服务端 Bearer token 识别主体，不信任客户端传入的用户 ID；演示有 Alice（ID 1）和 Bob（ID 2）两个主体。
- 建库、添加文档、分享/撤权、关键词检索、查看审计；写操作只允许所有者。
- 原 `KnowledgeReadGuard` 接入 Service 层，每次授权检查发生在 Redis 查询与文档召回之前。
- 每次读取以 MySQL 中当前 ACL、revision 为准。读取持有库行共享锁，写入使用排他锁；写入、revision 递增、审计记录同一事务提交。
- 使用原 `RetrievalCacheKey` 的结构化身份，Redis key 按应用前缀、库 ID、revision、主体 ID 和请求 SHA-256 隔离，TTL 30–39 秒。撤权和文档变更切换版本，旧 key 即使未过期也不会被使用。
- Redis 不可用或缓存 JSON 无法解析时读取真实 MySQL；若数据库不可用则返回失败，不以旧缓存替代权限来源。
- 所有写请求提供 expectedRevision；并发使用相同 revision 时仅一个提交成功，其他返回 409。重复设置当前分享状态不重复产生审计。

```mermaid
flowchart TD
    C[HTTP Client] --> F[Spring Security Bearer Authentication]
    F --> S[KnowledgeService]
    S --> L[MySQL ACL and revision row lock]
    L --> G[KnowledgeReadGuard]
    G -->|authorized| R[Redis versioned search-result cache]
    R -->|miss or cache unavailable| D[MySQL parameterized document query]
    S -->|owner write| W[MySQL transaction: update + revision + audit]
    W --> N[New revision creates new cache namespace]
    G -->|denied| E[404 without knowledge contents]
```

**一致性取舍：** 缓存的是授权后的文档检索结果，不缓存授权决定；每次检索仍读一次 MySQL ACL。权限/文档修改必须走本服务的事务入口；直接修改数据库而不提升 revision 不在协议内。行锁确保同库读写有清晰顺序；缓存不可用时延迟增加，锁持有时间也会增加。当前使用 SQL LIKE 字面关键词检索及确定性分页上限，不声称完成向量召回、生产高可用或 QPS 压测。

## 一键运行

需要 Docker Desktop/Engine（Linux containers）及 Docker Compose v2。Windows：

```powershell
cd ruoyi-ai-access
powershell -ExecutionPolicy Bypass -File scripts/start.ps1
```

Linux/macOS/WSL：

```bash
cd ruoyi-ai-access
bash scripts/start.sh
```

脚本生成独立随机凭据到未提交的 `.env`，启动 mysql、redis、app，等待健康检查。只有 app 映射 127.0.0.1:8080；中间件不映射宿主端口。已生成的 .env 不覆盖。健康端点 `http://127.0.0.1:8080/actuator/health`。停止服务用 `docker compose down`，保留数据库卷。

### 三分钟演示

使用脚本生成的 .env（不要把它上传），在 Bash 中执行：

```bash
set -a; source .env; set +a
curl -s http://127.0.0.1:8080/actuator/health
# 创建私人库 -> 添加文档 -> 分享 -> Bob 检索两次（第二次缓存命中）
python3 scripts/smoke.py setup /tmp/knowledge-demo.json
```

使用专用演示数据，不要对生产服务运行验收脚本。返回的 libraryId 可用于后续请求。对于 Windows，可从 .env 读取对应 token 并使用 PowerShell `Invoke-RestMethod` 调用下表接口。客户端不得把 token 写入日志、URL 或仓库。默认仅本机明文 HTTP 演示；公网部署需要 TLS、企业统一身份、限流及密钥管理。

| API | JSON / query | 结果 |
|---|---|---|
| POST /api/v1/libraries | {"title":"Engineering"} | 201，libraryId, revision |
| POST /api/v1/libraries/{id}/documents | {"title":"Policy","content":"policy evidence","expectedRevision":1} | 201，documentId, revision |
| PATCH /api/v1/libraries/{id}/sharing | {"shared":true,"expectedRevision":2} | 200，更新 revision |
| GET /api/v1/libraries/{id}/search | ?q=policy&limit=10 | 200，revision, cacheHit, documents |
| GET /api/v1/libraries/{id}/audit | 无参数 | 200，仅所有者，最近 100 条 |
| GET /actuator/health | 无认证 | Spring Boot 健康状态 |

所有 /api/v1 接口均需 Authorization: Bearer TOKEN。401 未认证；404 缺失、私有或无权访问；400 请求格式无效；409 revision 冲突；503 数据库不可用/事务失败。搜索限制 1–50 条、160 字符，转义 LIKE 通配符且 SQL 参数绑定。正文限制 8000 字符。

## 测试与构建

本次实际验收：原组件 19/19、新增单元 11/11、HTTP 中间件集成 10/10、JAR 故障演练 11/11。详见 [验收报告](docs/VERIFICATION.md) 和 [实际输出](docs/verification.txt)。

原组件测试（不需要数据库）：

```bash
bash verification/run.sh
```

Windows 使用 `powershell -ExecutionPolicy Bypass -File verification/run.ps1`。

新增单元测试及 Maven 打包：

```bash
mvn -B clean verify
```

独立 Docker Compose 验收（会创建随机项目和全新数据库/缓存，结束只删除本次隔离环境）：

```bash
bash scripts/verify-compose.sh
```

也可在已准备好的**专用测试 MySQL/Redis**设置 DB_URL、DB_USER、DB_PASSWORD、REDIS_HOST、REDIS_PORT、REDIS_PASSWORD、ALICE_TOKEN、BOB_TOKEN 后运行 `mvn -B -Pintegration verify`。ALICE_TOKEN 和 BOB_TOKEN 必须不同，各 24–128 位 URL 安全字符。集成测试执行并发及审计冲突注入，不要连接业务库。使用 `java -jar target/knowledge-access-service-1.0.0.jar` 可启动实际打包产物。

### 原组件与独立服务的区别

| 原组件 | 作用 |
|---|---|
| KnowledgeReadGuard.java | 统一检索入口的读鉴权，先授权再读缓存 |
| RetrievalCacheKey.java | 强类型结构化键，区分模型、服务地址、检索参数 |
| LibraryAccessCache.java | 30s TTL、LRU 上限、按库版本失效的进程内元数据缓存 |

原 100 个知识库、100 万次鉴权读的 **内存组件基准**中，metadata loader 调用由 1,000,000 次降至 100 次。独立服务采用更严格的数据库 ACL 权威读，并用 Redis 减少重复文档检索，**这不是数据库查询降至 100 次的实测**。

在原 RuoYi AI 上游集成时，将三个组件复制到 `ruoyi-modules/ruoyi-chat/src/main/java/org/ruoyi/chat/service/retrieval/access/`，统一检索服务通过 guard 包住缓存/召回，owner/share 变更调用 `invalidate(knowledgeId)`。多实例版本需共享来源。独立服务的 demo 包不应直接覆盖上游应用。

## 目录结构

```
src/main/java/org/ruoyi/chat/service/retrieval/
  access/       原上游扩展组件（保留）
  demo/         独立 Spring Boot 后端
src/main/resources/db/migration/  Flyway MySQL 建表
src/test/       单元测试与真实中间件集成测试
verification/   原组件回归与基准
scripts/        一键启动、隔离验收及故障演练
docs/           验收证据与架构说明
```

上游 MIT 许可详见 [UPSTREAM-LICENSE](UPSTREAM-LICENSE)。新增独立服务沿用 MIT，见 [LICENSE](LICENSE)。
