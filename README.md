# agent-projects

## [Dog Café · 狗咖](dogcafe/)

多 Agent 协作与任务执行平台：订单审阅、跨文件证据定位、任务编排与断点恢复、长短期记忆、模型路由和 MCP 工具调用。提供可离线运行的完整应用与部署配置。

- [源码与快速运行](dogcafe/README.md) · [架构](dogcafe/ARCHITECTURE.md) · [验证说明](dogcafe/ENGINEERING.md)
- 本地实测：80 项回归、500 组随机订单对账、12 项路由回放；数据为合成数据，外部 LLM 与 Docker 容器运行尚待验证。

## 原有两个二次开发模块

两个开源 Agent 项目的二次开发实践，聚焦 **RAG 检索链路的权限与缓存**、**长任务进度事件的持久化与断线续读**。

| 模块 | 上游 | 语言 | 验证 |
|---|---|---|---|
| [ruoyi-ai-access](ruoyi-ai-access/) | [ageerle/ruoyi-ai](https://github.com/ageerle/ruoyi-ai) @ `c61adb7` | Java 21 | 19 项组件回归（13 鉴权 + 6 缓存） |
| [company-research-replay](company-research-replay/) | [guy-hartstein/company-research-agent](https://github.com/guy-hartstein/company-research-agent) @ `23fe92d` | Python 3 | 29 项回归（24 事件 + 5 批量写） |

> 以下两个模块只包含二次开发相关的文件、测试与基准脚本，**不是**完整的可运行项目；完整部署请按各模块 README 的说明，取上游对应提交后合入。

## 实测数据

**Java：知识库元数据查询（100 个知识库、100 万次鉴权读，30s TTL、带版本失效）**

| 场景 | 元数据查询次数 |
|---|---|
| 无缓存 | 1,000,000 |
| 带 `LibraryAccessCache` | **100** |

**Python：事件日志（单机 SQLite，WAL，2000 条事件，约 200 B/条）**

| 指标 | 数值 |
|---|---|
| 逐条 `append` 2000 条 | 9.20 s（约 217 条/s） |
| `append_many` 2000 条 | **21 ms（约 9.6 万条/s）** |
| 重放 2000 条 | **7.2 ms** |
| 冷启动重放（重开库） | 7.1 ms |
| 单事件存储占用 | **约 199 B** |

基准为本地单机数据（Windows / JDK 21 / Python 3），用于说明量级与设计取舍，不代表真实数据库或生产环境的延迟。

## 快速验证

```powershell
# Java
cd ruoyi-ai-access
powershell -ExecutionPolicy Bypass -File verification/run.ps1

# Python
cd company-research-replay
python -m unittest discover -s tests -p "test_*.py"
python tests/bench_journal.py
```

## 目录

```
dogcafe/                  # 完整 Agent 应用、MCP、评估、部署
ruoyi-ai-access/           # 检索鉴权、强类型缓存键、版本化短缓存
company-research-replay/   # 事件日志、游标重放、SSE 流、来源链接校验、批量写
docs/                      # 设计与实测说明
```

## 边界

- 两个模块均为**组件级**验证：没有启动完整 Spring 服务、没有接真实向量库、没有调用真实模型或搜索 API。
- Java 版本化缓存需要在上游的知识库更新处调用 `invalidate(knowledgeId)`；多实例部署时版本号需有共享来源。
- Python 批量写用于集中补写/回放场景，实时 SSE 仍逐条追加。

## 上游与许可

- `ruoyi-ai-access`：基于 [ageerle/ruoyi-ai](https://github.com/ageerle/ruoyi-ai)（MIT），见 [UPSTREAM-LICENSE](ruoyi-ai-access/UPSTREAM-LICENSE)。
- `company-research-replay`：基于 [guy-hartstein/company-research-agent](https://github.com/guy-hartstein/company-research-agent)（Apache-2.0），见 [UPSTREAM-LICENSE](company-research-replay/UPSTREAM-LICENSE)。
