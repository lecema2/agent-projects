# company-research-replay

基于 [guy-hartstein/company-research-agent](https://github.com/guy-hartstein/company-research-agent)（Apache-2.0，固定提交 `23fe92d48ea05750e6fd7cffdb78799cea5278d8`）的进度事件层二次开发。

## 文件

| 文件 | 作用 |
|---|---|
| `backend/services/event_journal.py` | SQLite 事件日志：`jobs` / `events` 两表、`job_id + seq` 主键、事务内分配任务内递增序号、快照与终态原子写入、单任务 2048 条保留窗口、游标读取（含无效 / 超前 / 过期语义）、`append_many` 单事务批量写 |
| `backend/services/event_stream.py` | SSE 事件流：每个订阅者独立游标，读取不消费他人事件；心跳与终态收尾 |
| `backend/services/job_registry.py` | `EventQueue` / `JobState` / `JobRegistry` 兼容适配 |
| `backend/services/citation_gate.py` | 最终报告来源链接登记校验（只校验链接是否已登记，不证明事实正确） |

## 集成方式

- 把 `backend/services/*.py` 放回上游 `backend/services/`；
- 上游节点仍通过 `job_status[job_id]["events"].append(event)` 追加进度事件，读取按游标进行；
- SSE 路由解析 `Last-Event-ID` 后调用 `stream_events`，未知任务 / 过期游标有明确响应；
- 批量写接口 `append_many` 适用于集中补写/回放；实时 SSE 仍走逐条追加。

## 验证

```powershell
python -m unittest discover -s tests -p "test_*.py"
python tests/bench_journal.py
```

- 29 项回归：24 项事件/流/来源校验 + 5 项批量写（顺序与序号、保留窗口、终态拒绝、空批、批内非法载荷原子回滚）；
- 基准（本地 SQLite，WAL，2000 条事件）：逐条 9.20 s → 批量 21 ms；重放 7.2 ms；单事件约 199 B。

**边界**：单机 SQLite；没有调用真实模型或搜索 API；未接入真实 FastAPI / LangGraph 端到端链路。
