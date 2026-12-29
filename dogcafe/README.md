# Dog Café · 狗咖

多 Agent 协作与任务执行平台，面向订单审阅与跨文件复核。

解压后 Windows 双击 start.bat 或在项目根目录执行 python app.py。Python 3.11+，基础功能仅用标准库。访问 http://127.0.0.1:8721/ 。以下演示均可离线运行；切换入口前关闭原服务。

## 验证快照

| 本地回归 | 随机订单对账 | 路由回放 | MCP 联调 |
|---:|---:|---:|---:|
| 80/80 | 500/500 | 12/12 | Node.js + Python SDK |

上述结果使用合成数据及模拟模型，MCP 服务和本地进程实际运行。真实模型、Docker 容器运行仍待验证。

![Agent 协作与执行拓扑](docs/orders.png)

![跨文件证据定位](docs/evidence.png)

## 三分钟演示
1. 发「@边牧 @比格 @金毛 核对净销售额和重复订单」。两位并行，再汇总。第 5 行与第 3 行重复。净额 780 元，3 位买家。
2. 在数据与模型里启用离线故障演练。失败后点击从断点重试。展开拓扑检查边牧仅启动一次。
3. 关闭普通服务，启动 demo_route.bat。该入口使用模拟供应商，真实 MCP 子进程和受限算术。发送「@边牧 每位买家平均销售额」。模型超时切换、预算追加与执行记录见 V9.md。
4. 直接展示 python native_check.py。它启动两个独立服务进程，使用相同的临时 SQLite 文件依次核验健康、订单、计算、确认、重启、状态保留和文件审阅，退出后删除临时数据。不会访问个人订单库。

## 验证结果与边界
| 路径 | 验证方式 |
|---|---|
| Windows 本机 | python -m unittest -q、python quality.py、python native_check.py |
| 跨语言 MCP | Node.js 24 执行 node mcp_check.mjs。使用 9 条请求验证握手、两个工具、异常参数和恢复 |
| Python MCP SDK | 单独环境安装 mcp==2.4.1 后执行 python sdk_check.py。验证 initialize、tools/list 和 channels |
| Docker Compose | docker compose --profile tools config --quiet 检查配置。当前机器引擎未就绪，尚未完成构建和运行验收 |
| 外部 LLM | 未实测。live_probe.py 需要密钥与显式付费确认，见 V9.md |
| CI | .github/workflows/checks.yml 包含本机回归、跨客户端和容器任务，本地验收时未远程执行；GitHub 上的实际状态请查看仓库 Actions |

MCP 客户端验证的是狗咖自带的 stdio 服务，协议子集为 2025-03-26，不支持任意第三方服务注册。节点级任务恢复、预算限制及记忆适用订单工作区。文件工作区使用同步审阅。限单用户本机。

## Docker 运行说明
以下命令在 Linux 容器引擎运行时使用，需能够拉取 python:3.12-slim。确保 8721 端口空闲。
~~~sh
docker compose up --build -d --wait web
docker compose ps
docker compose down
~~~
默认映射只绑定主机 127.0.0.1。Web 容器使用非 root 用户、只读根目录、命名数据卷和健康检查。默认不传密钥。不要在本机手动设置 CAFE_CONTAINER=1，该变量仅供容器内部监听。正常 down 保留 jobs 卷。
- 独立验收用 python container_check.py。在随机项目名称下构建两种镜像，调用隔离公式工具，运行 HTTP 验收并重启容器，最后清理该测试项目的容器和卷。使用本地固定镜像标签 dogcafe-app:v10 和 dogcafe-formula:v10。
- 单独的按次公式容器由宿主机调用。先 docker compose --profile tools build formula，再在 PowerShell 设置 $env:CAFE_FORMULA_DOCKER='1' 后运行 python app.py。仅支持白名单指标与四则运算，不运行任意 Python。限制网络、权限、进程数和内存，镜像缺失时不会回退到本机计算。
- 默认 Web 容器使用内部受限子进程，不挂载 Docker socket。单独公式容器与默认 Web 部署是两种模式。

## 项目导航
工程验证见 [ENGINEERING.md](ENGINEERING.md)，架构限制见 ARCHITECTURE.md，文件审阅和模型配置见 V8.md。早期版本的测试数字对应当时的快照。原仓库 Clowder AI 前端缓存模块和 MIT 声明见 V2.md、LICENSE。项目说明保留实际验证范围和上游来源。

