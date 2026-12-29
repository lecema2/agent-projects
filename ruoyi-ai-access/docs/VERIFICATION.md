# 本次工程验收 · 2026-12-29

独立后端在 Linux / Java 21 / Maven 3.9.9 中实际构建。使用真实 MySQL 8.4.7、Redis 7.4.7 原生进程，不使用模拟数据库或模拟 Redis。Spring Boot 3.5.16 实际启动，Flyway 迁移成功，应用 HTTP 健康检查 UP。

| 测试 | 结果 |
|---|---:|
| 原 KnowledgeReadGuard 回归 | 13/13 |
| 原 LibraryAccessCache 回归 | 6/6 |
| 新增 KnowledgeCoreTest 单元测试 | 11/11 |
| 新增 KnowledgeServiceIT HTTP + MySQL + Redis 集成测试 | 10/10 |
| 可执行 JAR HTTP 冒烟与暂停/恢复 Redis 故障演练 | 11/11 |
| Maven 编译、测试、打包 | 成功 |
| Docker Compose v2.39.4 配置解析 | 成功 |

[实际验收输出](verification.txt) 仅保留测试结果行，删除了环境路径、详细启动日志和临时凭据。各组存在覆盖交集，不把项目测试项总数理解成互不重叠的业务需求数。

## 新增集成测试的具体覆盖

1. 未登录、错误 token 返回 401；
2. 私有库访问和不存在库返回一致 404；
3. 首次共享检索及 Redis 命中，撤权后旧 Redis key 仍存在但 Bob 无法读取；
4. 文档写入 revision 增加，新版本不命中旧缓存；
5. 所有者写权限及 stale revision 冲突；
6. SQL LIKE 通配符按字面搜索，注入样式字符串不扩大结果；
7. 两路并发相同 revision 的文档写操作，一次 201、一次 409；
8. 审计仅所有者可见，重复设置同一分享状态不重复写审计；
9. 在独立测试 DB 注入审计唯一约束冲突，确认文档与 revision 一起回滚，此后可重试；
10. 非法请求字段、空 query、超限页大小返回 400。

## 故障演练

当 Redis 实际进程暂停（SIGSTOP），已授权检索成功回源 MySQL；同时所有者可以提交撤权，非所有者访问立即被拒。恢复 Redis（SIGCONT）后非所有者仍被拒，所有者可读取已提交的新 revision 并重新填充缓存。脚本 `scripts/smoke.py` 分 setup、fallback、recover 三阶段。请仅对自己独立的测试进程做暂停/恢复。

## 可复现与边界

- Maven 构建中工作环境 Java 21 运行时缺失 JDK ct.sym；实际验收命令在 Maven 中附加 `-Dmaven.compiler.release= -Dmaven.compiler.source=21 -Dmaven.compiler.target=21`。完整 JDK 21 环境直接运行 README 中的命令。
- 已使用真实 Compose CLI 校验 YAML 与配置插值；当前工作环境无法连接 Docker daemon，因此 **Docker 容器实际运行未验证**。提供隔离验收脚本和 CI 工作流配置。真实进程验收与容器验收不是同一件事。
- 原内存 metadata loader 基准复验：100 个库、100 万次读取，1,000,000 次降至 100 次。它不是实际 MySQL 查询吞吐或生产延迟。独立服务安全设计仍对每次请求查询 MySQL ACL 和版本。
- Flyway 在 MySQL 8.4 上可能提示数据库版本较新，本次实际迁移成功。
- 测试使用合成文档和隔离数据库，不包含任何实习企业资料。独立服务当前无需外部向量库或模型，未宣称生产部署。
