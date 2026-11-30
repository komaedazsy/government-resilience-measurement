# 第 14 轮三来源模型工程

依据 [R14-MS/1.0](../../coordination/research_protocol.md) 和[模型任务单](../../coordination/task_training.md)。实测状态见[训练报告](../../coordination/training_report.md)。本地公开底座位于 Git 忽略的 `bases/`。

| 入口 | 用途 | 输入与输出 |
|---|---|---|
| `audit` | 训练前复验开发侧实物 | 复核开发包和底座指纹，汇总组与段、已知标签、逻辑批、排序对和分窗 |
| `fit` | 运行一个训练来源、一个模型方案、一个种子 | 校验对应开发包的放行记录，保存末轮权重、运行配置、训练轨迹、批计划、开发集与校准集逐段分数 |
| `combine` | 集成 36 个拟合结果并生成候选冻结清单 | 各条件固定三个种子，同源校准，输出开发指标、阈值、删一组稳定性及权重指纹 |
| `predict` | 保管侧的一批离线预测 | 校验冻结决定、入口版本和全部检查点，仅收盲 ID 与文本。输出白名单预测及单独保管的原始分数和阈值判决侧表 |

在项目根目录用现有 Mac 环境运行合成检查。

```sh
cd round14-multisource/model
R14_VERIFY_BASES=1 PYTHONPATH=. PYTHONDONTWRITEBYTECODE=1 ../../round14-20261125/cpu-env/bin/python -m unittest discover -s tests -v
../../round14-20261125/cpu-env/bin/python run.py --help
```

省略 `R14_VERIFY_BASES=1` 可只运行不依赖正式底座的合成测试。公开底座复验读取 `bases/<上游仓库名>/<完整 revision>/` 的实物，加载并预测虚构样例。

## 交接接口

- `--data` 接受单份开发侧 JSONL，字段沿用[数据契约](../../coordination/round14/data_initialization.json)的 `development_export`。三份用途文件可以在核验原包后合成该导出，向本入口交实际执行文件的指纹；校准原判以及独立批实物由数据保管方管理。
- `--audit` 引用上述开发包的审计摘要。当前适配字段为 `protocol_sha256`、`package_sha256`、`package_version`、`train_group_cap` 以及 `verified_group_isolation`、`verified_ai_consensus`、`verified_matching`。训练逐行版本必须与回执相同，实际执行文件字节必须匹配回执 SHA-256。预检会输出包版本、包与回执哈希、各来源各维段数及组数。
- `--assets` 使用 [base-lock.json](base-lock.json)，B、M 分别列上游 revision 和每个加载文件的 SHA-256。权重以原始格式保存。MacBERT 的官方 `pytorch_model.bin` 使用 PyTorch 的 weights-only 路径加载。运行离线，同一来源四臂共用批指纹。
- `--decision-id` 对应 Astra 的真实日志决定。训练决定章节须包含明确的“训练放行”记载，并在同一行正文或表格中列出开发包版本和完整 SHA-256。模型冻结决定须绑定候选清单 SHA-256。GPUShare 可随审核后的训练包接收这项日志、协议和运行资产，通过本地 SSH 执行。
- `predict` 仅接收 `opaque_eval_id`、题名、章节、目标段、前后同章段。每段返回各模型条件下三个种子及集成的 R/C/A/E 分数和状态。保管方在固定预测指纹后联结参照。
- `evaluation.py` 提供单维评价、两级权重、严格宏 AP、同 ID 校验与给定整组重抽权重的 AP 配对差。正式 5,000 次重抽的组乘数由数据保管方按冻版分层设计生成，全矩阵使用同一份组乘数。

## 实现细节

每次逻辑更新按 16 个目标段排批，每个目标每轮出现一次。批内同维同时存在 0 和 1 才参与四臂损失，缺双类维度和空批记录在审计摘要。配额须支持完整批次。用字符边界给两个分词器共享输入，重叠由两者中 token 数较大的词表控制。先保目标，再按章节、题名、前段、后段填入共用字符预算。前文保留靠近目标的尾部。整个目标段聚合各窗口的最高原始分，随后才计算损失或工作分。

训练入口采用 FP32、确定性算子和 eager 注意力，CUDA 上对四臂统一开启梯度检查点。预热步数按计划中含监督的更新数乘 0.1 向上取整。这些工程设置及实际批次／窗口暴露会在正式训练前随预检交 Astra。
