# 模型训练与冻结候选报告

## POLICY-STUDY/1.1 单来源公文正式拟合与冻结候选（2026-12-14）

**当前状态**：依据 Astra 签发的 [POLICY-STUDY-05](decision_log.md#policy-study-05) 正式训练放行决定，已在 Google Colab `Tesla T4`（`CUDA 13.0`、`PyTorch 2.14.1+cu130`、`FP32`、`eager` 注意力、`deterministic_algorithms=True`、`gradient_checkpointing=True`）上完成单来源政策公文（`P`）4 臂 × 3 种子（`13 / 29 / 47`）共 **12 次正式拟合**及 `combine` 集成，全程严守盲态，未接触任何保管侧独立测试材料。

- **锁定绑定核验**：`study = POLICY-STUDY/1.1`、协议 SHA-256 `7cd75523a89352f8af1ffe57728fd07ec131c38061770d78fb6831b7e5376412`、开发包 `POLICY-STUDY-DEV/1.1`（`e706c4f120c77cac6c27e4c3a8a2380a52ed56c97acdb60d931a43cc305c1459`）、审计回执（`4032179e71194a8ad8ddfb4ae55ed2f16da05c0b445c9eed923036578b865795`）及锁定代码清单 [policy-study-v1/model/SHA256SUMS](../policy-study-v1/model/SHA256SUMS)（`171e171c97d1fbf3f16236b646c887759562f028a995cf0a3d97c800403c3d60`）全部逐项匹配。
- **候选清单与阈值状态**：[candidate-manifest.json](policy-study-v1/freeze-v1.1/combined/candidate-manifest.json) SHA-256 为 **`094902a59d099973658c70c16611ccf7752375bd3841f2fd96afc8cc56be2f19`**。独立校准集（8 组 / 90 段）四维正组数为 `1 / 0 / 1 / 1`，四臂四维校准阈值全部锁定为 `null`。
- **固定开发集（`P/dev`，11 组 / 150 段）结果与主终点 `R` 维提名**：
  - 唯一主终点 `R` 维集成 AP（三种子均值 ± 标准差）：`P/B = 0.933520`（`0.922425 ± 0.024767`）、`P/M = 0.901904`（`0.902382 ± 0.007669`）、`P/S-rank = 0.873446`（`0.875115 ± 0.028810`）、`P/S-bce = 0.873699`（`0.880574 ± 0.006551`）；
  - 探索性 `A` 维集成 AP 分别为 `0.209028` / `0.104060` / `0.322222` / `0.097347`，`C` / `E` 因 `P/dev` 正组不足 2 均记 `NA`；
  - 暂以 **`P/B` 三种子集成**作为主终点 `R` 维领先候选提名，四臂 12 检查点一并提交冻结审定。详情与 12 个检查点指纹见 [冻结审定摘要](policy-study-v1/freeze-v1.1/summary.md) 与 [RELEASE-SHA256SUMS](policy-study-v1/freeze-v1.1/RELEASE-SHA256SUMS)。权重检查点按臂归档（不入 Git 分支）。

---

# 第 14 轮三来源模型训练报告（历史归档）

2026-11-25 · Sol 模型工程 · R14-MS/1.0 + S1 · V1.3.2

**当前状态**　BERT、MacBERT 的公开底座已锁定并完成离线加载，四臂、数据审计入口和正式训练的拒绝路径已复验。正式训练待正式开发包通过审计和 Astra 对同一包版本、SHA-256 的放行。已读取交接的两份任务单。初次核对 HEAD 为 `4d6e27b8e9c6c5e75091862a0a9cdc720b022c0e`，复核分支为 `codex/round14-handoff`、HEAD 为 `ab887bd0777bf06d77af0e90897eedf758d4a08f`，模型任务单字节一致。[模型任务单](task_training.md) · [当前状态](current_status.md) · [决策日志](decision_log.md#r14-ms-05)

## 底座实物锁定

| 方案 | 上游仓库和完整 revision | 权重 SHA-256 |
|---|---|---|
| B | google-bert/bert-base-chinese · `8f23c25b06e129b6c986331a13d8d025a92cf0ea` | `3404a1ffd8da507042e8161013ba2a4fc49858b4e3f8fbf5ce5724f94883aec3` |
| M、S-rank、S-bce | hfl/chinese-macbert-base · `a986e004d2a7f2a1c2f5a3edef4e20604a974ed1` | `db0506d985574b80c33eec1cf13bd4c130585568753175871095ca13dbad9e23` |

B 从归档恢复的五个文件逐一匹配官方固定 revision。MacBERT 的七个文件从同一固定 revision 获取。权重对照上游 LFS SHA-256，配置与分词器按上游 Git blob 指纹复验，再统一登记 SHA-256。词表 SHA-256 相同，两个 tokenizer.json 各有独立指纹。两套实物存于工程的 `bases/`，Git 忽略权重。底座清单自身 SHA-256 为 `7e3f855cb976e9faeb6803d3d1e0a83fa8c7a119fc479e5f1e99f6cc15a639a9`。[底座清单](../round14-multisource/model/base-lock.json) · [BERT 上游快照](https://huggingface.co/google-bert/bert-base-chinese/tree/8f23c25b06e129b6c986331a13d8d025a92cf0ea) · [MacBERT 上游快照](https://huggingface.co/hfl/chinese-macbert-base/tree/a986e004d2a7f2a1c2f5a3edef4e20604a974ed1)

## 对照与交付

| 方案 | 底座与损失 | 对照解释 | 当前核验 |
|---|---|---|---|
| B | 中文 BERT-base，CLS 四维线性头，masked BCE | R14 同条件基线 | 官方底座实物离线加载成功，101,680,132 参数。虚构段四维输出有限值 |
| M | 中文 MacBERT-base，同 B 的头和损失 | M−B 比较预训练底座替换 | 官方底座实物离线加载成功，101,680,132 参数。虚构段四维输出有限值 |
| S-rank | 与 M 同起点，共享编码器，定义锚句余弦，同维 CoSENT | 相对 M 比较整套句对方案 | 101,677,056 参数。排序方向、段级聚合、更新与重载通过合成验收 |
| S-bce | 与 S-rank 同批、同锚句、同编码和尺度，缩放余弦 BCE | S-rank−S-bce 比较训练损失替换 | 101,677,056 参数。与 S-rank 初始四维原始分及工作分逐项相同 |

静态矩阵核验为 27 个主评估格、9 个损失对照格，36 个键唯一。对应 12 个训练条件，每条件种子 13、29、47，共 36 次拟合。四臂固定 512 token、128 token 重叠、每次更新 16 个目标段、3 epochs，AdamW、学习率 2e-5、权重衰减 0.01、线性日程、0.1 预热、末轮检查点。预热步数向上取整。可比性以逻辑批、段级窗口和有效监督核验。当前方案采用 FP32 及确定性执行，CUDA 为所有臂统一配置梯度检查点，实际 GPU 环境和吞吐待放行后的运行记录。[静态矩阵](round14/model_matrix.csv) · [复现入口](../round14-multisource/model/README.md) · [代码指纹](../round14-multisource/model/SHA256SUMS)

## 历史资产与关键错因

| 历史参照 | 资产核验 | 误差与采用口径 |
|---|---|---|
| R11 | 发布文件、A 分类头、继承的 R10 发布文件及 E 分类头、底座清单通过归档 SHA-256 校验。R/C 沿用 incumbent，A 用 Qwen 配对，E 沿用 BERT 配对，原阈值 0.40／0.30／0.30／0.10 | 历史报告中的 A 误报集中在一般企业服务、技改和用地配置，暴露压力与机制调整之间的因应链识别不足。E 误报集中于资格条件和内部流转，一份社会救助公文贡献 24 次 E 误报中的 13 次。保留历史组件、阈值与弃判 |
| R13 B／C256 | 13 项原版恢复资产、4 个 256 token 检查点和 2 个长窗口检查点通过 SHA-256 校验 | B 为冻结底座头，C 为全参微调。历史验证侧 E 的 7 个正例仅来自 2 组。合并开发档的 C256 在 A 比 R11 增加 7 个命中，同时增加 23 个已知误报。512 token 提高目标覆盖，但历史窗口复测的 A/E AP 均下降。B／C256 的 A/E 保留作冻结挑战参照 |

上表依据既有报告和模型资产校验。历史误差支持后续核查 A 的因应链及 E 的对象和可执行指引。新一轮尚无可分析的真实预测。旧复算记录中 R11 的 CPU FP32 与历史 GPU BF16 路径在 23 段上无阈值翻转，A 的最大分差为 0.004810。保留精度身份。[R11 GPU 报告](../round11-gpu-20261124.nJqT6f/round11-gpu-report.md) · [R13 路线决定](../round13-20261125/reports/第13轮后续路线决策.md) · [R13 分布诊断](../round14-20261125/reports/第13轮训练失败与数据分布诊断.md) · [历史 CPU 复算](../round14-20261125/reports/冻结模型Mac复算核验.md)

R13 恢复的 BERT 底座文件仍与 R11 归档清单一致，同一底座下的历史 R11 评分方案继续保留自己的组件及工作点。[BERT 归档指纹](../round11-gpu-20261124.nJqT6f/frozen-bert-sha256.txt) · [R13 资产校验清单](../round13-20261125/BACKUP-MODEL-SHA256SUMS)

## 合成验证与待交接事项

- Mac arm64、Python 3.12.6、PyTorch 2.9.1、Transformers 4.57.1、Tokenizers 0.22.2 下 21 项测试通过。四臂小模型各完成三次更新，重载逐段分数一致。正式底座仅做合成文本前向。S1 的合成答复覆盖越界前段为空、同答复后段可保留，真实答复边界由数据侧实物审计。三来源合成开发包的预检输出包含包和回执指纹、各维正负组数与同维排序对数。
- 正式入口已验证拒绝无放行、决定版本不匹配、开发包被改、回执与逐行版本不符、AI 一致审计未通过、整组跨用途及替换底座清单。读取、哈希和解析使用同一份文件字节。预检、拟合记录和集成清单均保存包版本、开发包 SHA-256 和审计回执 SHA-256。
- 正式训练入口保存每个拟合的代码快照和哈希、配置、种子、资产指纹、批计划、训练轨迹、末轮权重及开发／校准逐段预测。集成通过后生成逐维开发指标和阈值稳定性，供 Astra 批准冻结。模型保管侧推理入口按候选清单校验全部种子，以独立回执固定预测指纹。
- 数据就绪审查需开发包、同源组隔离、双 AI 一致监督、匹配配额和封存回执。正式训练前再以实际两套分词器物化批次与分窗，检查 16 段整批、各维正负对、更新数、窗口暴露与语境保留。正式分层重抽算法、整批区间及两位原判敏感性待保管方冻版和独立评分。
- 本阶段使用核验的公开底座和虚构段做离线测试，没有连接 GPUShare 或上传资料。后续 GPUShare 路径以本地 SSH 执行，训练节点使用项目运行资产和审核后的开发侧输入。

在工程目录复验。

```sh
R14_VERIFY_BASES=1 PYTHONPATH=. PYTHONDONTWRITEBYTECODE=1 ../../round14-20261125/cpu-env/bin/python -m unittest discover -s tests -v
shasum -a 256 -c SHA256SUMS
```

本次代码与底座清单的版本清单 SHA-256 为 `4df689341cdd4aa3709ab3bba438be33cb4dc006efa5f0f8a17df40e5e89618f`。Astra 科研决策及状态文件沿用当前版本。
