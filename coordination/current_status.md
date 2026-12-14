# 第 14 轮多来源研究状态

更新于 2026-12-14。**公文单来源研究已获正式训练放行（`POLICY-STUDY-05`），进入 4 臂 × 3 种子 = 12 次拟合与 `combine` 集成阶段。** Astra 已核验回填后的 `data-lock-v1.1`（清单 `5ad21d77...`，审计回执 `4032179e...`）、锁定模型工程代码（清单 `171e171c...`，13 项单测全过）与单来源实物预检 `preflight-v1.1`（`f627a6ef...`），正式绑定协议 `POLICY-STUDY/1.1`（`7cd75523...`）与开发包 `POLICY-STUDY-DEV/1.1`（`e706c4f1...`）放行训练。`R` 为唯一主终点维度（代表性测试加权 AP 为主，主宏 AP 分母 = 1），`C / A / E` 为探索性维度，校准四维阈值锁定为 `null`。两类独立测试队列继续封存，须待模型冻结决定签发后方可由数据窗口离线盲评。[最新科研决定](decision_log.md#policy-study-05) · [协议 1.1 定稿](policy-study-v1/protocol_v1.1.md) · [DEV/1.1 实物预检](policy-study-v1/preflight-v1.1/summary.md)

**下一步。** **模型与工程窗口**保持盲态，在租用 GPU（如 Google Colab L4）以 `--decision-id POLICY-STUDY-05` 执行 12 次正式 `fit` 与 `combine`，归档检查点指纹并提交 `candidate-manifest.json`（及 SHA-256）、`R` 维提名与误差容忍度供 Astra 审查签发“模型冻结”。**数据窗口**在模型冻结决定签发前保持独立测试封存不动。

第 14 轮三来源方案已结项。2025 年唯一共同层无法分配互斥实验用途，2026 年已查栏目无共同层，2024 年未触发全年扩框。原三来源实验未进入正式训练或独立评分。[两年审查结论](round14/frame_feasibility.md) · [结项决定](decision_log.md#r14-ms-09)

**保管方交付更新（2026-12-14）。** 数据窗口已完成 `POLICY-STUDY-DEV/1.1` 单轮训练补强与跨家族第三判复核：训练集扩至 136 组／1,968 段（保留原 38 组／992 段，新增既有组无标签线索补段 49 段及 2010–2024 年盲查隔离公文 98 组／927 段），固定开发 11／150、独立校准 8／90 及两类封存测试队列（40／547、4／64）逐行不变。全包 8,832 项中 8,676 项（98.23%）双判一致，156 项屏蔽；OpenAI 家族 `gpt-6-luna` 完成 703／761 目标行独立盲判复核。Astra 已独立复算全部计数与批次指纹。[数据报告](data_report.md) · [第一阶段盘点](policy-study-v1/enrichment-v1.1/SHA256SUMS) · [锁定回执 1.1](policy-study-v1/data-lock-v1.1/SHA256SUMS)

| 工作项 | 当前证据／状态 | 下一责任人及交付 |
|---|---|---|
| 理论口径与研究设计 | 已锁定 V1.3.2、武汉市本级三来源、9 个主训练条件及 3 个匹配损失对照。R11 为历史参照 | Astra 仅在来源边界、数据就绪、模型冻结、最终科研判断时审查 |
| 数据发布框与先导 | v0.2 累计 13 件、60 段、9 组，含 2 个 P/N 跨体裁组。235/240 个四维判断单元一致，5 个分歧屏蔽。[数据审计与交付](data_report.md) | 数据 Sol 已完成 2025 年有界共同覆盖，保留既有先导和暴露台账 |
| 2026 共同覆盖盘点 | v0.1、v0.2 均已签收；两层补查新增合格事件 0 | 截至 11 月 25 日已查栏目无共同层，与 2025 分年报告。[补框审查](../round14-multisource/data/frame-2026-v0.2/review.md) |
| 2025 共同覆盖盘点 | 248 件、247 组，唯一共同层扣已知暴露及未决碰撞后 P/S/N 为 1／2／55；每来源等量训练容量 0 | 已签收为有界描述性编目；2024 门槛未触发。[分层容量](../round14-multisource/data/frame-2025-v0.1/coverage_and_capacity.json) |
| S 来源边界 | 先导开场／答复共 3 组；2025 年框另核余力军、万拥华两场完整答复，张智归原开发侧组 | 归档体裁依据、轮次、暴露与关联，按各年度分母计数 |
| 模型工程 | BERT、MacBERT 底座及句对对照已锁，13 项单来源测试通过，工程清单 `171e171c...` 与 `preflight-v1.1`（`f627a6ef...`）均已核验通过。[模型交接](policy-study-v1/model_window_handoff.md) · [DEV/1.1 预检](policy-study-v1/preflight-v1.1/summary.md) | **已按 `POLICY-STUDY-05` 获正式训练放行**（`verify_release` 自动校验通过）。在 Colab L4 执行 12 次拟合与 `combine`，完成后交 `candidate-manifest.json` 待冻结审查 |
| 固定公文研究（1.1 定稿） | 2025–2026 框 102 个单元（开发 49、独立 52、隔离 1）加 2010–2024 隔离训练组件 98 个。`POLICY-STUDY/1.1`、`POLICY-QUOTA/1.1` 与 `data-lock-v1.1`（`5ad21d77...`）全部闭合。[协议 1.1](policy-study-v1/protocol_v1.1.md) | `R` 定为唯一主终点维度，`C / A / E` 定为探索性维度；数据窗口保持测试封存待模型冻结后执行离线盲评与测试端跨家族第三判 |
| 历史证据 | 208 件历史暴露身份已登记，含早期 23 段所属 15 组、R13 新批 10 组、旧 R14 49 组及其中 37 个先导组。原 238 段继续封存。[历史覆盖审计](../round14-multisource/data/pilot-v0.1/history/exposure_audit.json) | 保管方已交候选绑定的来源盲查回执。[隔离回执](policy-custodian-return-v0.1/isolation_receipt.json) |
| 原三来源独立批 | 2025 年 218 个组在可比历史范围未见碰撞，已证实独立的组为 0。正式测试 0 行 | 原 238 段继续封存；未来获盲比对回执仍不能补足单一公文组的容量 |
| 生产决定 | R11 继续作历史参照，新模型没有三来源独立比较结果 | 本轮不作生产候选提名 |

工程实物位于 `round14-multisource/`，旧 R14 归档在 `round14-20261125/`。既有任务单与矩阵用于复核原设计；科研决定以正式日志为准。[冻结协议](research_protocol.md) · [决策日志](decision_log.md)

**最近核验。** 12 月 14 日，Astra 在提交 `b61924f` 上复核回填后的 `data-lock-v1.1`（4/4 通过，审计回执 `4032179e...`）、`policy-study-v1/model/SHA256SUMS`（8/8 通过）、13 项合成单测与 `preflight-v1.1`（2/2 通过，`preflight.json` `f627a6ef...`），签发 `POLICY-STUDY-05` 正式训练放行，并实测确认 `contract.verify_release` 对 `POLICY-STUDY-05` + `POLICY-STUDY-DEV/1.1` + `POLICY-STUDY/1.1` 校验通过，而对旧决定与 `DEV/1.0` 继续阻断。12 月 3 日 `DEV/1.0` 复核见 [POLICY-STUDY-03](decision_log.md#policy-study-03)；11 月 29 日三来源编目验收见 [R14-MS-09](decision_log.md#r14-ms-09)。

**Git 交接核验（2026-11-25）。** 任务文件提交为 `4d6e27b8e9c6c5e75091862a0a9cdc720b022c0e`。Astra 在独立检出复核了正式入口、兼容日志和冻结协议指纹，重跑 14 项合成测试通过。数据 Sol 在共享工作区确认交接分支 HEAD 为 `ab887bd0777bf06d77af0e90897eedf758d4a08f`，可读取当前数据任务单。[数据包增量汇总](../round14-multisource/data/pilot-v0.2/aggregation.json)
