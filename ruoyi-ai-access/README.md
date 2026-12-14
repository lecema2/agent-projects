# ruoyi-ai-access

基于 [ageerle/ruoyi-ai](https://github.com/ageerle/ruoyi-ai)（MIT，固定提交 `c61adb74631a028e0d6356dfc208f822b821410a`）的检索链路二次开发。

## 文件

| 文件 | 作用 |
|---|---|
| `KnowledgeReadGuard.java` | 统一检索入口的读鉴权：服务端身份 + 知识库元数据（所有者 / 共享标记），先鉴权再读缓存与召回；撤权后的请求即使命中旧缓存也会被拒绝 |
| `RetrievalCacheKey.java` | 强类型 `record` 缓存键，显式纳入模型、向量模型、服务地址、重排参数等维度，避免字符串分隔符碰撞与跨提供商误复用 |
| `LibraryAccessCache.java` | 知识库元数据短缓存：30s TTL、按知识库版本号失效、LRU 容量上限；`invalidate(knowledgeId)` 自增版本，立即失效 |

## 集成方式

1. 将三个类复制到上游 `ruoyi-modules/ruoyi-chat/src/main/java/org/ruoyi/chat/service/retrieval/access/`；
2. 在统一检索服务中，用 `KnowledgeReadGuard` 包住「读缓存 + 召回」动作，元数据查询可传入 `cache::get`；
3. 在知识库 owner / share 更新处调用 `cache.invalidate(knowledgeId)`；多实例部署时版本号需有共享来源（如 Redis / DB 版本列）；
4. 注意：Controller 上的权限注解不能替代内部检索入口的数据访问校验。

## 验证

```powershell
powershell -ExecutionPolicy Bypass -File verification/run.ps1
```

- `KnowledgeAccessRegression`：13 项（授权、撤权、并发身份、异常、键标识）；
- `LibraryCacheRegression`：6 项（命中不查库、撤权失效、TTL、容量上限、撤权重读、Guard + 缓存撤权链路）；
- `GuardBenchmark`：100 个知识库、100 万次鉴权读，元数据查询由 1,000,000 次降为 100 次。

**边界**：组件级验证，不包含 Spring 容器启动、数据库与向量库联调；基准为内存 map 的量级参考，不代表真实 DB 延迟。
