# 第 14 轮三来源数据报告

更新于 2026-12-14

## POLICY-STUDY-06 一次性盲测评估与三项敏感性分析汇总

2026-12-14 · `POLICY-STUDY/1.1` · 依据 [POLICY-STUDY-06](decision_log.md#policy-study-06)（保管侧本地执行；测试原文、个体标签与评估 ID 映射继续留存保管侧私有 `0700` 目录，共享仓库仅含聚合报告与推理回执，临时解压的 `.pt` 权重已清理）。

- **先锁定预测、后联结参照**：在 `policy_representative`（40 组 / 547 段）与 `policy_challenge`（4 组 / 64 段）上运行 `run.py predict`（`--decision-id POLICY-STUDY-06`，`--freeze-sha256 094902a59d099973658c70c16611ccf7752375bd3841f2fd96afc8cc56be2f19`），先锁定 `predictions.jsonl`（SHA-256 分别为 `2cedd03c8f6eaf016a0447c928050f9a4cc0752f55b02f2abcb81f904e9e05b3` 与 `f2ec687a7b1ba0344a244e501b2d6b34693598456e7b60d52a6530ae8c2bf40e`）与 `receipt.json`，再联结参照并同台运行 `R11`、`R13 B/C256` 及测试端跨家族第三判 `gpt-6-luna`（覆盖 609/611 段，88 个独立只读会话）。
- **代表性队列主终点 `R` 维（两级入样概率倒数加权 AP / 未加权 AP）**：
  - `P/B`（揭盲前主提名）：`0.950096` / `0.768623`；`P/M`：`0.912351` / `0.765361`；`P/S-rank`：`0.972816` / `0.863838`；`P/S-bce`：`0.885717` / `0.643668`；冻结历史主参照 `R11`：`0.293230` / `0.199485`（3 段弃判）。
  - 探索性维度中，`C`（2 正组）加权 AP 为 `P/B 0.7449`、`P/S-rank 0.7370`、`P/M 0.5629`、`R11 0.2979`、`P/S-bce 0.0333`；`A`（2 正组）为 `R11 0.7188`、`R13 B 0.3533`、`P/M 0.1927`、`R13 C256 0.1770`、`P/S-rank 0.1040`、`P/B 0.0710`、`P/S-bce 0.0482`；`E`（0 正组）记 `NA`，严格四维宏 AP 合规记 `NA`。
- **5,000 次 Rao-Wu 配对重抽与三项敏感性（`R` 维加权 AP 配对差值）**：
  - `P/B − R11`：$\Delta = +0.662454$（95% CI `[+0.597861, +0.726654]`，去一组 0/40 逆转；`Flash +0.4908`、`Pro +0.6719`、三方一致 `+0.6641`、`gpt-6-luna` 单独 `+0.4637`）→ 满足 `POLICY-STUDY-06` **第 1 档**；
  - 四臂对照：`P/M − P/B = −0.037745`（95% CI `[−0.109417, −0.004284]`），`P/S-rank − P/M = +0.060464`（`[+0.022306, +0.136301]`），`P/S-rank − P/S-bce = +0.087099`（`[+0.044349, +0.155819]`），CoSENT 排序与句对表示在全敏感性下均保持稳健正差值。
- **交付清单**：[评估总结](policy-study-v1/evaluation-v1.1/summary.md) · [聚合评估 JSON](policy-study-v1/evaluation-v1.1/evaluation_report.json) · [代表性推理回执](policy-study-v1/evaluation-v1.1/policy_representative_receipt.json) · [困难队列推理回执](policy-study-v1/evaluation-v1.1/policy_challenge_receipt.json) · [校验清单](policy-study-v1/evaluation-v1.1/SHA256SUMS)

## POLICY-STUDY-03 训练侧补强、跨家族第三判复核与 POLICY-STUDY-DEV/1.1 交付

2026-12-14 · `POLICY-STUDY-DEV/1.1` · 依据 [POLICY-STUDY-03](decision_log.md#policy-study-03) 与 [数据窗口任务单](policy-study-v1/data_window_task_v1.1.md)（仅补强训练侧一轮；`DEV/1.0` 原版及两类独立测试队列、封存回执 `687d5d0d1548c905a90eee889166fd1e1836eeafc1c92a229b3cd0f0ce44b746` 与 5,000 次重抽表均**一行未动**）。

- **补强与盲查隔离（种子 `POLICY-STUDY-03-20261203`）**：
  - 固定开发 `dev`（11 组 / 150 段）与独立校准 `calibration`（8 组 / 90 段）除 `package_version` 升级为 `POLICY-STUDY-DEV/1.1` 外，其余字段与标签逐字节与 `DEV/1.0` 一致；
  - 训练集保留 `DEV/1.0` 全部 **38 组 / 992 段**，叠加途径 (a)+(b) 既有 38 单元无标签 A/E/C 内容线索补段 **62 段**，以及途径 (c) 本地已归档 2010–2024 年 `wuhan.gov.cn` 武汉市本级官方政策公文（排除政府工作报告；与原 238 段 13 件来源正文零碰撞、与 64 个受保护单元剔除 1 件精确碰撞后余 **98 个互斥历史组件 / 927 段**），经确定性 `train-trim` 仅从新增行裁去 13 段凑满 16 的整数倍，最终净增 **976 段**，训练集总计 **136 组 / 1,968 段**（123 个 16 段完整逻辑批，单组上限 37 ≤ 48，跨用途重叠为 0）。
- **判读者版本补登与 976 新增段双盲判读**：
  - 精确登记主双判对：`gemini-flash`（`tier=flash`）与 `gemini-pro`（`tier=pro`），Antigravity `run_workflow` 未暴露底层快照版本号（已如实登记为“不可复原”）；统一冻结 V1.3.2 提示词 SHA-256 `18805d9753e411d47f774393aeb69ddcbc648122cd48b1534199e48eec8de2e8`。
  - 独立会话数：`DEV/1.0` 开发侧 `105 / 106`、独立测试侧 `52 / 52`；`DEV/1.1` 新增 976 段 `83 / 84`（两判读者会话零重叠）。`DEV/1.1` 全部 **2,208 × 4 = 8,832** 项中，**8,676 项（98.23%）**达成合规双判一致并通过目标段 Unicode 偏移校验，**156 项**屏蔽（分歧 138、双方待判 11、判读不合规 7）。
- **第 2 项训练门槛（≥8 正组、≥20 正段、单组占比 ≤0.50）与第 3(b) 项跨家族第三判复核（`gpt-6-luna`，OpenAI 家族，覆盖 703/761 行，105 个独立会话）**：
  - **R 抵抗力**：训练 215 正段 / 60 正组 / 单组占比 0.0977（**通过**）；跨家族一致正例确认率 **0.8447**（174/206，最坏情况含 31 未覆盖行仍 ≥0.7342，**通过 0.70 门槛**），负例确认率 0.9456，正例特异一致率 0.8635 → **建议定为主终点维度（`primary`）**。
  - **C 恢复力**：训练 92 正段 / 27 正组 / 单组占比 0.2283（**通过**）；跨家族一致正例确认率 **0.5610**（46/82，即便 11 未覆盖行全确认上限仅 0.6129，**未通过 0.70 门槛**），负例确认率 0.9899，正例特异一致率 0.6866 → **按第 4 项降为探索性维度（`exploratory`）**。
  - **A 适应力**：训练 58 正段 / 33 正组 / 单组占比 0.1207（**通过**）；跨家族一致正例确认率 **0.6346**（33/52，即便 10 未覆盖行全确认上限仅 0.6935，**未通过 0.70 门槛**），负例确认率 0.8973，正例特异一致率 0.4521 → **按第 4 项降为探索性维度（`exploratory`）**。
  - **E 韧性沟通表达**：训练 12 正段 / 9 正组 / 单组占比 0.1667（**未通过 ≥20 正段门槛**）；跨家族一致正例确认率 0.7333（11/15），负例确认率 0.9153，正例特异一致率 0.2683 → **按第 4 项降为探索性维度（`exploratory`）**。
  - 三种子（13/29/47）每维含双类批次数为 R `314–319` / C `201–214` / A `129–142` / E `36`（共 369 批，空批 14–22 批）。
- **交付路径与指纹**：锁定开发包 `data/temporary/policy-study-v1/policy-dev-v1.1.jsonl`（Git 忽略，SHA-256 `e706c4f120c77cac6c27e4c3a8a2380a52ed56c97acdb60d931a43cc305c1459`），第一阶段盘点清单 `enrichment-v1.1/SHA256SUMS`（`6b7efe1bd5ae3c37d33b969654f3ed2134a00580e8dcc820ba9872521576b7c4`），最终回执清单 `data-lock-v1.1/SHA256SUMS`（`f448d0660651eb3b3e882c18270d7c8523a0e966fbfefe557b8c448c5b46f3cf`）。拟合权限仍为未放行，待 Astra 签署 `POLICY-STUDY/1.1`、`POLICY-QUOTA/1.1` 及工程侧预检后另行裁决。[第一阶段清单](policy-study-v1/enrichment-v1.1/SHA256SUMS) · [DEV/1.1 审计回执](policy-study-v1/data-lock-v1.1/policy-dev-v1.1-audit.json) · [跨家族第三判审计](policy-study-v1/data-lock-v1.1/cross_family_third_review_audit.json) · [2025 前盲查隔离回执](policy-study-v1/data-lock-v1.1/pre2025_isolation_receipt.json) · [独立测试封存回执](policy-study-v1/data-lock-v1.1/independent_test_seal_receipt.json) · [SHA-256 清单](policy-study-v1/data-lock-v1.1/SHA256SUMS)

## POLICY-STUDY-02 固定公文分配、双 AI 盲判、封存与开发包交付

2026-12-03 · `POLICY-STUDY-DEV/1.0` · `POLICY-STUDY-02`（协议 SHA-256 `41b1e8983fb11e881401ca647d69008d2c8fd73db70c8cb7a86bbc80c9628833`，配额 SHA-256 `55822cebe27814483eed27234b963d6664889794b77dc674c0184024729c1b81`，保管隔离回执 SHA-256 `0906d7768848ec78e9e57bcbcb505cb41ee28eebba58e1698550458fe4512a67`）。

- **已核文本定版、切段与确定性抽样**：基于附件处置后 102 个互斥用途单元（最终分组清单 `post_attachment_components.jsonl` SHA-256 `3a3dc96e68e7d73ad4b9f84526f174d72869eafc64b8ab68a2d0df699e52fe74`），定版去重后共得 **5,685** 个合格目标段（排除 11 条跨组精确重复规范文本）。严格按种子 `POLICY-STUDY-02-20261130` 与 7 个固定步骤名执行确定性抽样，跨用途组/作品/目标段/语境交叉重叠均为 **0**，1 个未决单元（2026 年市政府／办公厅决定）继续全用途隔离：
  - **训练（`train`）**：**38 单元 / 992 段**（每组上限 32，最小 4 段；经 `train-trim` 裁去 5 段凑满 62 个 16 段完整逻辑批）；
  - **固定开发（`dev`）**：**11 单元 / 150 段**（沿用预审 11 个现行互斥单元，每组 ≤16 段）；
  - **独立校准（`calibration`）**：**8 单元 / 90 段**（代表性与困难队列确定后余下全部 8 组，每组 ≤16 段）；
  - **独立代表性测试（`representative_test`）**：**40 单元 / 547 段**（8 层分层抽组、组内 ≤16 段，保留两级入样概率与揭盲前冻结的 5,000 次 Rao-Wu 有限总体校正配对重抽乘数表，已封存）；
  - **独立困难测试（`challenge_test`）**：**4 单元 / 64 段**（无标签前提下按 A 因应链 → E 受众/内部流转 → C 受损恢复 → 多边界线索挑选，已封存）。
- **V1.3.2 互盲双 AI 判读与偏移校验**：两位独立盲判者（`gemini-flash` 与 `gemini-pro`，同家族不同模型版本、零重叠独立会话，统一冻结 V1.3.2 提示词 SHA-256 `18805d9753e411d47f774393aeb69ddcbc648122cd48b1534199e48eec8de2e8`；此前 2 条 GPT 先导复用行已随统一双判对重新盲判以保持全量判读对同质）完成全部 **1,843/1,843** 个目标段的成对覆盖。开发包 **1,232 段 × 4 维 = 4,928** 项中，**4,876 项（98.94%）**达成合规双判一致并全部通过目标段 Unicode 码点偏移校验，其余 **52 项**（分歧 38、双方待判 8、判读不合规 6；此前初稿写作 36/8/8，已按审计回执更正）一律置 `label = null, label_mask = 0`，未补成负例。
- **开发侧四维支持与稀疏度提示（聚合统计）**：
  - `train`（38 组 / 992 段）：R 正 36 段（15 组，最大单组占比 36.1%）、C 正 21 段（4 组，85.7%）、A 正 6 段（4 组，33.3%）、E 正 2 段（1 组，100.0%）；三种子（13 / 29 / 47）每维有效排序对均 > 0（R/C/A/E 约 1,533–1,547 / 938–942 / 267–268 / 89–90），同批最大同组段数为 1；
  - `dev`（11 组 / 150 段）：R 正 19 段（7 组）、C 正 1 段（1 组）、A 正 3 段（2 组）、E 正 5 段（1 组）；
  - `calibration`（8 组 / 90 段）：R 正 3 段（1 组）、C 正 0 段（0 组）、A 正 1 段（1 组）、E 正 1 段（1 组），四维明确正组均 `< 2`（`minimum_group_support_met: false`），按协议与配额决定据实保留空阈值，不查测试标签、不改种子或换组。
- **独立测试封存与模型侧交付**：40 组代表性测试与 4 组困难测试（含不透明评估 ID 映射、原文、入样概率、5,000 次重抽表与双 AI 原判）全部封存于保管侧私有 `0700` 目录，未向模型侧或共享仓库释放任何测试明细或标签支持。向模型侧交付的单一锁定开发包位于本地 Git 忽略路径 `data/temporary/policy-study-v1/policy-dev-v1.0.jsonl`（SHA-256 `219d53a0ce896281a0d202f7946e50309063c79471cd72edfc57527b8912134f`），配套审计与封存回执清单 SHA-256 为 `a0bce0826b098ae7a090e29455d2c9665aabe5ab47c5c8b5a03d5c0c26d69de9`；当前拟合权限仍为未放行，待模型侧单来源 `audit` 实物预检与 Astra 审查后另行裁决。[数据审计回执](policy-study-v1/data-lock-v1.0/policy-dev-v1.0-audit.json) · [独立测试封存回执](policy-study-v1/data-lock-v1.0/independent_test_seal_receipt.json) · [预封存分层回执](policy-study-v1/data-lock-v1.0/pre_label_receipt.json) · [SHA-256 清单](policy-study-v1/data-lock-v1.0/SHA256SUMS)

## 固定公文研究保管方回传

2026-11-30 · POLICY-STUDY-CUSTODY/0.2。原 238 段来源盲查通过 52 个用途单元，确证覆盖全部 13 件历史来源及 238 个段落所涉来源，目标段继续封存。81 件附件核查中，50 件纳入实质条款，30 件限用已核文本，1 件排除。整框复算为 102 个互斥用途单元，开发侧 49、独立侧 52、未决 1。配额方案已备妥供 Astra 审定，实际分配为 0，锁定开发包和独立测试封存仍待审批。清单 SHA-256 为 096b3dc15fa87c994825214faa458ac58a4cc79c30b43f4dd316d1dd4dfbaf2b。[保管方回传](policy-custodian-return-v0.1/review.md) · [盲比对回执](policy-custodian-return-v0.1/isolation_receipt.json) · [校验清单](policy-custodian-return-v0.1/SHA256SUMS)

## 固定政策公文来源可行性预审

2026-11-29 · `POLICY-PRESTUDY/0.1`。现有登记框核验 105 件公文、105 个事件。两对跨年复用文本分别限制为一个用途，共 103 个互斥用途单元。训练与固定开发合计上限 50，独立校准和两类测试合计条件上限 52，另有 1 个未决隔离项。当前已证独立 0，实际分配均为 0。

开发小样来自已暴露公文，共 12 个事件、37 段，其中复用 13 段，补判 24 段。145／148 项逐维双判合规一致，3 项分歧屏蔽。恢复力最大单事件正例占比为 80.0%，沟通表达合并近重复用途单元后最大占比为 85.7%。跨年原件、文种分母、已知暴露和历史可证范围已复算。正式立项仍缺绑定候选组的原 238 段盲比对回执或等强替代证据、附件原件核对及独立样本的四维支持与精度。清单 SHA-256 为 `0bf83b5571409ad13cfc829f4bec058a5c5ad03c66e47958724a3090e3aa4490`。[预审摘要](policy-prestudy-v0.1/review.md) · [分母和容量表](policy-prestudy-v0.1/census.json) · [双判汇总](policy-prestudy-v0.1/development_metrics.json) · [SHA-256 清单](policy-prestudy-v0.1/SHA256SUMS)

## R14-MS-08 2025 全年有界编目

`R14-MS-FRAME-2025/0.1` 在登记的官方栏目确认 **248 件、247 个已去重事件组**。P 为 48 件／48 组，S 为 3 件／3 组，N 为 197 件／196 组。已知暴露 27 组，另有 2 组因事件关系未决而隔离；218 组在允许的历史身份范围内未见冲突。原 238 段保持盲态，独立资格待保管方回执。

唯一共同层是**市本级部门×经济与产业**。P/S/N 为 **1／3／57 组**，扣已知暴露与未决碰撞后为 **1／2／55**。口岸办公文原件以武口办〔2025〕4 号和连续 8 页核验。新增两件正式实录，余力军 9 段（3504／7152，原网页 p42–p50）、万拥华 6 段（3426／7062，p30–p35），各为一场。张智 9 段沿用既有开发侧组。三个市级视频可回放且具名，精确轮次和逐段对齐待核。预留四种用途后，每来源等量训练容量为 **0 组**；五类实际分配均为 0。

2024 官方目录未达到一次扩框门槛。按裁决停在登记栏目和体裁覆盖的描述性范围；如需两来源或单来源对照，另立研究问题。清单 785 项，SHA-256 为 `4dddb094bd95f86248d8a241f270dbe3abc08b5f5805615ecb5bb367f7c9420e`。[一页审查](../round14-multisource/data/frame-2025-v0.1/review.md) · [分层和容量](../round14-multisource/data/frame-2025-v0.1/coverage_and_capacity.json) · [核验回执](../round14-multisource/data/frame-2025-v0.1/release_audit.json) · [SHA-256 清单](../round14-multisource/data/frame-2025-v0.1/SHA256SUMS)

**2026-11-29 审查结果。** Astra 已签收 2025 编目，原三来源方案以抽样框可行性结论收束。[两年审查结论](round14/frame_feasibility.md) · [R14-MS-09](decision_log.md#r14-ms-09)

## R14-MS-07 限定补框

`R14-MS-FRAME-2026/0.2` 完成一次补核。市政府文旅层核了 48 个新闻详情，仍缺可核原创 N。市级部门养老层核了 4 栏、14 件当年公文候选，仍缺可归档正式 P 原件。两层各有 1 个既有、已接触的讲话事件，本轮没有新增合格作品或事件组。原 238 段盲比对待回执，正式训练、开发、校准及两套独立队列容量均为 0。

已触发停止规则。提交 Astra 审定按同口径扩至 2025 年及必要时 2024 年，或将推断限定在现有可及栏目与体裁覆盖。[一页审查摘要](../round14-multisource/data/frame-2026-v0.2/review.md) · [分母、隔离和容量](../round14-multisource/data/frame-2026-v0.2/coverage_isolation_and_capacity.json) · [版本指纹](../round14-multisource/data/frame-2026-v0.2/SHA256SUMS)

**Astra 裁决。** 2026 限定补框已签收。先扩 2025 年，2024 只在年内共同层或事件容量不足且有官方目录依据时启动。[R14-MS-08](decision_log.md#r14-ms-08)

## R14-MS-06 共同覆盖盘点

`R14-MS-FRAME-2026/0.1` 按 2026-11-25 的编目截点，在预登记可及栏目核实 **118 件、108 个已去重事件组**。P 为 57 件／57 组，S 为 2 件／2 组，N 为 59 件／51 组，另有 2 个 P/N 跨体裁组。S 新核民政部官方实录里的柳新完整答复。54 个来源分层单元中 35 个为空，尚无同年份、同机关层级、同题材的三来源共同层。

30 组因历史命中、先导或目的性核查仅列开发候选，1 组疑似冲突隔离，77 组在可比身份范围内未见冲突。原 238 段仍封存，盲比对待回执。当前每来源等量训练配额和两套独立队列均为 0。代表性先抽组再抽段，困难组另列，正式抽样尚未锁定。[一页审查摘要](../round14-multisource/data/frame-2026-v0.1/review.md) · [可复算覆盖表](../round14-multisource/data/frame-2026-v0.1/coverage.json) · [历史隔离](../round14-multisource/data/frame-2026-v0.1/isolation_audit.json) · [抽样提案](../round14-multisource/data/frame-2026-v0.1/sampling_proposal.json) · [版本指纹](../round14-multisource/data/frame-2026-v0.1/SHA256SUMS)

Astra 已签收本版为有界栏目盘点。正式配额与独立抽样待补框后再审，后续优先核查市政府文旅与市级部门养老两层。[科研审查决定 R14-MS-07](decision_log.md#r14-ms-07)

## 非测试先导 v0.2 签收记录

## 完成量

初版归档 7 个栏目、29 个列表页，提取 408 条观测、406 个去重地址，核验 22 件详情。S1 增量收录张智、姚彬的两次完整答复，各 9 个非空原段、各 1 个事件组。姚彬的答复已在国家文物局认证账号的官方原文快照定位。两场发布会及衍生作品均登记开发侧暴露。[张智官方实录](https://swt.hubei.gov.cn/hdjl/zxft/zxft.shtml?id=3341&siteId=14) · [姚彬官方实录](https://weibo.com/ttarticle/p/show?id=2309405306108046082130) · [S1 裁决](decision_log.md#r14-ms-04)

| 来源 | 作品 | 目标段 | 事件组 |
|---|---:|---:|---:|
| 政策公文 P | 4 | 13 | 4 |
| 讲话 S · 开场发言 | 1 | 9 | 1 |
| 讲话 S · 发布会答复 | 2 | 18 | 2 |
| 政务新闻 N | 6 | 20 | 4 |
| 合计 | 13 | 60 | 9 |

同一事件的公文与新闻已形成 2 个跨体裁组，表中组数分列时重复计入。[发布框审计](../round14-multisource/data/pilot-v0.1/frame_audit.json) · [S1 轮次与分组核验](../round14-multisource/data/pilot-v0.2/verification.json)

## 判读与历史隔离

- **235 / 240 个四维判断单元双判一致，5 个分歧已屏蔽。** S1 新增 72 个判断单元均达一致，均为 0。张智采用 GPT 与 DeepSeek，姚彬及 v0.1 采用两个独立 GPT 会话。v0.1 的 172 条证据引文均可按原文偏移定位，13 个公文目标段均与官方 PDF 对齐。 [质量与掩码审计](../round14-multisource/data/pilot-v0.2/development-pilot-audit.json)
- **208 件历史身份已登记。** 含早期 23 段所属 15 组、R13 新批 10 组和旧 R14 49 组。已有 48 件规范全文指纹、119 件段落或摘录指纹，v0.1 比对登记 5 个确证身份关系、13 个待查关系。S1 两组与 v0.1 的先导组 ID 无交叉，均已登记暴露。 [历史覆盖审计](../round14-multisource/data/pilot-v0.1/history/exposure_audit.json) · [历史比对关系](../round14-multisource/data/pilot-v0.1/historical_matches.jsonl) · [S1 暴露登记](../round14-multisource/data/pilot-v0.2/event_exposures.jsonl)

## 正式放行缺口

三来源已有 2026 年的先导实物。同年、同机关层级和同题材的共同覆盖尚未核齐，讲话 A 暂无双判一致的正例组。原 238 段仍封存，保管方冲突回执待补。正式训练、固定开发、独立校准、代表性测试和困难测试均为 0 行。[来源×年份×机关覆盖](../round14-multisource/data/pilot-v0.2/coverage_audit.json)

## 交付

先导核验包 `R14-MS-S1-pilot-0.2` 共 60 行。JSONL SHA-256 为 `e12dbd04961b7767a1a1cff6ff0a2c2f4e415b7c67b5372acfd7b8e6bb2fccd2`。逐行用途为 pilot，可用于模型字段接口核验。[先导数据包](../round14-multisource/data/pilot-v0.2/development-pilot-v0.2.jsonl) · [审计回执](../round14-multisource/data/pilot-v0.2/development-pilot-audit.json) · [复算说明](../round14-multisource/data/pilot-v0.2/README.md) · [文件指纹](../round14-multisource/data/pilot-v0.2/SHA256SUMS)
