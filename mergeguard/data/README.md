# 公开数据来源与抽样

原始基准：[Benchmark datasets for entity resolution — Leipzig Database Group](https://pubs.dbs.uni-leipzig.de/research/projects/benchmark-datasets-for-entity-resolution)，论文：Köpcke, Thor, Rahm, Evaluation of Entity Resolution Approaches, VLDB 2010。

获取自 [rltk-experimentation](https://github.com/usc-isi-i2/rltk-experimentation/tree/master/datasets) 的公开研究数据镜像，2026-12-23。文件内 CSV 文本保留来源 ID、标题、作者、渠道、年份，映射标签独立保存，不用于候选匹配。

- `acm.json`：DBLP2.csv / ACM.csv / DBLP-ACM_perfectMapping.csv 按标准映射表每 53 对取一对，再补困难负例与其真实参考匹配，加入两源各自前 8/9 条参考未匹配记录；52/53 行，44 真匹配对。
- `scholar.json`：DBLP1.csv / Scholar.csv / DBLP-Scholar_perfectMapping.csv。读取 Scholar 前 5,000 物理行，取其中在窗口有多条匹配的最前 12 个 A ID，再对单匹配 A ID 按均匀间隔取最多 55 个；A 加入前 30 个参考未匹配 ID，B 加入每隔 97 条取样的最多 35 个参考未匹配 ID，保留关联 A 在窗口内的全部参考匹配；97/115 行，80 真匹配对。12 个左记录存在多条标准对应。
- 两套为有意构建、非随机样本；采样与评估标签公开，结果不能作为生产效果。源码许可不覆盖第三方数据原有权利。网页构建删除 truth 标签。
