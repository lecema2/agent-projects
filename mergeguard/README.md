# MergeGuard 2.0 · 科研数据合并审查台

**让科研数据的重复判断有条件、可解释、可审核、可撤回。**  
面向文献整理、课程数据分析、数学建模等需要将两份公开数据合并的用户。V2 在 V1 的可逆合并基础上重构为完整工作台：数据质量检查 → 条件配置 → 风险分级 → 人工审核 → 可追溯导出与恢复。

## 立即试用（无需 Token）
下载/解压后，双击 `index.html`（Chrome/Edge 即可）；默认打开真实公开 DBLP–ACM 样本。点击「设置匹配条件」可编辑全部规则；「执行匹配」进入审核台。也可在导入页切换 DBLP–Scholar 困难样本或上传自己的两份 UTF-8 CSV。

### 90 秒误合并与撤回
1. DBLP × ACM 样本包含 52 + 53 = 105 条记录。
2. 进入风险审核 → 定位误合并案例。对应同标题、同作者、2001 与 2003 两个出版年份的真实基准负例。
3. 风险级别为高风险；普通一键合并不允许。点击「高风险例外合并」，填写“演示错误人工复核，随后从日志撤回”再明确确认，输出 105 → 104。
4. 点击「撤回此操作」，输出恢复 105；审计页保留原决定、例外理由、撤回关系。
5. 点击保存项目，导出的 JSON 包含两份原始数据及操作历史；重新打开可以恢复审核状态。也可导出统一表、原始并列表和审计 JSON。

## 为什么不是普通去重脚本？
| 用户需要 | V2 设计 |
|---|---|
| 确定两张表哪些字段可比 | 自动字段名建议、每表缺失与重复值画像、自定义字段映射 |
| 不是同名就可以合并 | 规则比较方式：文本相似、规范化精确、作者姓氏、数值容差、标识符精确 |
| 知道系统为何推荐 | 权重、证据覆盖、竞争候选、原始值、冲突与保留字段逐项可见 |
| 避免危险误操作 | 低风险 / 需核实 / 高风险 / 硬阻断；高风险例外必须有原因；硬阻断无法跳过 |
| 审核几十条数据不繁琐 | 搜索、筛选、分页、低风险批次预览及确认、定向或批次撤回 |
| 切换规则后不误用旧结论 | 决定随规则版本归档，新规则重新审核；原数据与历史保留 |
| 输出真正可用 | 映射字段的统一结果、逐字段 A/B 选择、完整原始并列与来源行号 |
| 恢复跨会话工作 | 显式项目快照与事件重放；不默认将科研数据存入浏览器存储 |

## 公开数据和实测
来源：[Leipzig Benchmark Datasets for Entity Resolution](https://pubs.dbs.uni-leipzig.de/research/projects/benchmark-datasets-for-entity-resolution)，镜像：[rltk-experimentation](https://github.com/usc-isi-i2/rltk-experimentation/tree/master/datasets)。样本、标准配对及选取办法在 data/，标签不进入网页匹配逻辑。四份独立 CSV 可在 `data/` 下载后手动上传，验证自定义导入流程。

| 指标 | DBLP–ACM | DBLP–Scholar |
|---|---:|---:|
| 源记录 | 105 | 212 |
| 标准匹配对 | 44 | 80 |
| 候选（真阳性 / 假阳性） | 49（44 / 5） | 80（79 / 1） |
| 候选召回率 | 100% | 98.75% |
| 候选精确率 | 89.80% | 98.75% |
| 低风险批次候选（真 / 假） | 37 / 0 | 19 / 0 |
| 标准匹配中一对多左记录 | 0 | 12 |

实际评估为两个**有意选择、非随机非独立生产留出**小样本，不能泛化为生产准确率。V2 为了减少漏放扩大了入队范围，ACM 候选精确率比 V1 下降，但真匹配未丢失，低风险批次依然全部命中本次样本标签。Scholar 有真实一对多关系：当前产品采用保守的一对一约束，不宣称全部真匹配对都能合并。

`npm run evaluate` 可复现，`evaluation.json` 为实际运行记录。自动化测试 16 项，覆盖核心算法、用户交互合同、AI 模拟接口、Harness 模拟注册表。详见 [产品自评与迭代](docs/product-review.md)。

## AI 的职责边界
本地规则生成可复核证据；AI 仅为单候选辅助审阅，建议 match / nonmatch / uncertain 并给理由。可信决定仍由人作出。无 Token 也可复制结构化证据到自己的 Agent；如配置原生 DeepSeek Token，可在 Web 模式实际请求模型。

### 可选 DeepSeek Web 服务
Node.js 20+；无需安装第三方依赖。Windows PowerShell：

```powershell
$env:DEEPSEEK_API_KEY = "你的 DeepSeek API Key"
# 模型由账户支持情况决定，可选配置：$env:DEEPSEEK_MODEL = "deepseek-chat"
npm start
```

打开 `http://127.0.0.1:8787`。AI 按钮启动前只判断本地服务是否配置 Key；每次请求需要显式同意发送当前候选的映射字段和证据，不发送整表，不在前端保存 Key。服务仅监听本机、限制请求体、限频、校验 Origin/Host、固定官方 API 地址、设置超时并验证返回结构。官方 API 参考：[Chat Completions](https://api-docs.deepseek.com/api/create-chat-completion/) / [JSON Output](https://api-docs.deepseek.com/guides/json_mode/)。

**目前仅通过仿真 API 合同测试；尚未使用真实模型 Token 进行联调。** AI 输出视为不可信建议，不执行任何规则变更或合并。

## DeepSeek Harness 插件
包遵循官方 [工具开发](https://github.com/deepseek-ai/deepseek-harness/blob/master/docs/user/develop/basic/tool.zh.md) 与 [插件打包](https://github.com/deepseek-ai/deepseek-harness/blob/master/docs/user/develop/basic/publish.zh.md) 的 Tool 注册/Bundle Patch 方式，适配 dsh-tools 0.4.0-alpha.1。

```sh
npm pack
dsh plugin --profile mergeguard-demo add ./dsh-mergeguard-0.2.1.tgz
dsh --profile mergeguard-demo --dump-config
dsh --profile mergeguard-demo
```

提示词：使用 mergeguard_profile 看两份 CSV 字段质量，向我确认规则后调用 mergeguard_scan；按风险列出候选和竞争关系。仅在我明确确认候选 ID 和动作后调用 mergeguard_decide，出错用 mergeguard_undo。不要自动确认、不要传输未授权数据。

工具：profile、scan、list、inspect、decide、undo、reconfigure、export；共享网页核心引擎。内存草稿不直接修改文件；真实宿主未联调，已通过模拟注册表测试。字符串确认是产品交互约定，不是独立的安全审批系统。

## 开发
```sh
npm run build
npm test
npm run evaluate
```

- ui.html：界面源代码，index.html：生成的离线独立网页。
- engine.mjs：CSV 输入、画像、规则匹配、风险、合并、回滚与项目恢复。
- server.mjs / ai.mjs：可选本地 DeepSeek 服务与模型接口。
- adapter.mjs / index.mjs：Harness 插件。
- data/：公开样本和原始标签；docs/：产品自评、演示和试用方案。

## 边界和后续
- 两表跨源一对一，当前上限 1500 行 / 50 列、8MB，非任意 Join 或表内聚类；大表需分批，缺少多对多实体聚类。
- 规则可能漏掉短标题、作者别名、严重拼写差异及复杂多语言字段。分数不是概率，不作为实证准确率。
- 匹配在主线程，超大候选会在 18,000 对阻止进一步入队；未完成全量性能基准与真实浏览器多端视觉验证。
- 项目 JSON 含原始数据；必须自行妥善保管。审计日志为产品事件记录而非防篡改签名。修改策略会归档历史而非自动继承决定。
- 尚未完成真实同学试用；不虚构访谈或反馈。下一步邀请有数据整理需求的同学实测任务完成率、无帮助撤回成功率和理解风险提示情况。

项目代码 MIT；第三方数据沿用原来源权利和条款。
