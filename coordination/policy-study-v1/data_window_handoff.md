# 数据保管窗口执行交接单（POLICY-STUDY-02 分配、判读、封存与制包）

**适用决定**：`POLICY-STUDY-02`（提交 `75b3a8a`） · **协议版本**：`POLICY-STUDY/1.0` · **配额版本**：`POLICY-QUOTA/1.0`

## 一、为什么必须拆成两个独立窗口

按 [protocol.md](protocol.md) 与 [quota_plan.md](quota_plan.md) 的盲态要求：
- **窗口 A（数据保管 / 数据 Sol 窗口）**：持有 102 个互斥用途单元的原件与保管侧私有目录，负责确定性抽组/抽段、互盲双 AI 判读、**封存 40 组独立代表性测试 + 4 组独立困难测试**（含 ID 映射、原文、入样概率、5,000 次配对重抽乘数表和双 AI 原判），并在模型冻结后离线执行最终 `predict`。
- **窗口 B（当前 Antigravity 模型与工程窗口）**：**全程保持盲态**，不读任何独立测试原文、标签或 ID 映射；只接收窗口 A 交付的锁定 `train/dev/calibration` JSONL + 审计回执 + 封存回执，负责单来源 `audit` 实物预检、提交 Astra 签发 `POLICY-STUDY-03`、上 Google Colab L4 GPU 跑 12 次拟合与 `combine`、并把冻结清单交回窗口 A 盲评。

---

## 二、绑定指纹（严禁沿用旧版本）

| 绑定对象 | 必须匹配的 SHA-256 |
|---|---|
| 定稿协议 [protocol.md](protocol.md) | `41b1e8983fb11e881401ca647d69008d2c8fd73db70c8cb7a86bbc80c9628833` |
| 配额清单 [quota_plan.md](quota_plan.md) | `55822cebe27814483eed27234b963d6664889794b77dc674c0184024729c1b81` |
| 候选绑定隔离回执 [isolation_receipt.json](../policy-custodian-return-v0.1/isolation_receipt.json) | `0906d7768848ec78e9e57bcbcb505cb41ee28eebba58e1698550458fe4512a67` |
| 保管方回传清单 [SHA256SUMS](../policy-custodian-return-v0.1/SHA256SUMS) | `096b3dc15fa87c994825214faa458ac58a4cc79c30b43f4dd316d1dd4dfbaf2b` |

---

## 三、窗口 A 执行检查表（严格按 `quota_plan.md`）

1. **已核文本定版、去重与切段**：在 102 个最终用途单元（开发侧 49、独立侧 52、隔离 1）上锁定合格文本范围（含限用已核文本，排除未核图表/附件与无实质条款作品），核验每个单元均有可用目标段并锁定保管侧分组/切段清单哈希。
2. **确定性抽样（严禁看标签或得分换种子）**：
   - 固定种子：`POLICY-STUDY-02-20261130`
   - 排序键：`SHA-256(UTF-8("POLICY-STUDY-02-20261130|<步骤名>|<稳定标识>"))` 升序，同摘要按标识字典序；
   - 7 个固定步骤名：`rep-group`、`challenge-order`、`rep-target`、`cal-target`、`dev-target`、`train-target`、`train-trim`；
   - **五类配额与段数上限**：
     - 独立代表性测试：**40 单元**（8 层分层抽组，每组至多 **16 段**，保存两级入样概率与冻结的 5,000 次分层整组重抽乘数表）；
     - 独立困难测试：**4 单元**（从代表性抽完后余下 12 组中按 A 因应链 → E 受众/内部流转 → C 受损恢复 → 多边界顺序、无标签前提下选定，保留理由与边界线索）；
     - 独立校准：**8 单元**（独立池剩余全部 8 组，每组至多 **16 段**）；
     - 固定开发：**11 单元**（沿用预审 11 个现行互斥单元，每组至多 **16 段**）；
     - 训练：**38 单元**（开发池余下 38 组，每组上限 **32 段**；按 `train-target` 抽完后，为凑满 16 的整数倍逻辑批，用 `train-trim` 从当前段数最多的组逐次删去末段，至多删 15 段，且每组至少保留 1 段）；
     - 隔离：**1 单元**（全用途排除）。
3. **V1.3.2 互盲双 AI 判读**：复用文本、语境与版本完全一致的合规成对回执，补判其余抽中目标段；保存模型/会话、提示词哈希、原答、引文 Unicode 偏移校验与两份原判；仅两次合规且同为 0/1 的维度设 `label_mask = 1`，分歧/待判/失败一律置 `label = null, label_mask = 0`。
4. **先封存独立测试，再导出开发包**：
   - 将 40 组代表性测试与 4 组困难测试（ID 映射、原文、入样概率、重抽方案、双 AI 原判）留存保管侧，生成独立测试封存回执（`independent_test_seal_receipt.json`）及 SHA-256；
   - 仅导出 `train / dev / calibration`（共 38 + 11 + 8 = 57 个用途单元）到单一锁定 UTF-8 JSONL。

---

## 四、向模型窗口交付的精确文件契约（对齐 `policy-study-v1/model/run.py`）

请确保以下两份文件的字段名与类型**逐项精确匹配**，可直接通过 `policy-study-v1/model/run.py audit` 实物预检：

### 1. 单一锁定开发包 JSONL（例：`policy-dev-v1.0.jsonl`）

每行**必须且仅能包含以下 12 个白名单字段**（多一字段或少一字段均会被拒绝）：
- `package_version`（非空字符串，全文件统一，例如 `"POLICY-STUDY-DEV/1.0"`）
- `target_id`（全文件唯一非空字符串）
- `group_id`（最终互斥用途单元 ID；**严禁跨 `split` 出现**）
- `source_type`（全文件严格为 `"P"`）
- `split`（仅限 `"train"`、`"dev"`、`"calibration"`；其中 `"train"` 行数须为 **16 的正整数倍**）
- `title`、`section`、`previous_same_section`、`next_same_section`（字符串或 `null`）
- `target_text`（非空字符串）
- `labels`（长度 4 的列表，按 `[R, C, A, E]` 顺序，元素为整数 `0` / `1` 或 `null`）
- `label_mask`（长度 4 的列表，元素为整数 `0` / `1`，严格满足 `label_mask[i] == int(labels[i] is not None)`）

### 2. 数据审计回执 JSON（例：`policy-dev-v1.0-audit.json`）

必须包含 `run.py` 强制校验的 **10 个必选字段**（以及 `quota_plan.md` 要求的附加审计字段）：

```json
{
  "protocol_sha256": "41b1e8983fb11e881401ca647d69008d2c8fd73db70c8cb7a86bbc80c9628833",
  "quota_plan_sha256": "55822cebe27814483eed27234b963d6664889794b77dc674c0184024729c1b81",
  "package_version": "POLICY-STUDY-DEV/1.0",
  "package_sha256": "<实际开发包JSONL的64位小写SHA-256>",
  "train_group_cap": 32,
  "verified_group_isolation": true,
  "verified_ai_consensus": true,
  "verified_attachment_audit": true,
  "verified_single_source_policy": true,
  "custodian_isolation_receipt_sha256": "0906d7768848ec78e9e57bcbcb505cb41ee28eebba58e1698550458fe4512a67",
  "independent_test_seal_receipt_sha256": "<独立测试封存回执JSON的64位小写SHA-256>",
  "final_grouping_manifest_sha256": "<最终分组与切段清单的SHA-256>",
  "actual_purpose_counts": {
    "train": 38,
    "fixed_development": 11,
    "independent_calibration": 8,
    "independent_representative_test": 40,
    "independent_challenge_test": 4,
    "isolated": 1
  },
  "cross_split_overlap_groups": 0,
  "development_dimension_support": {}
}
```

---

## 五、可直接复制给“数据保管窗口”的启动指令

```text
请以“数据保管方 / 数据 Sol”角色承接 POLICY-STUDY-02，执行固定政策公文研究的分配、互盲双 AI 判读、独立测试封存与开发包交付（仅在数据保管侧执行，不接触模型训练与测试揭盲）。

请先读取以下文件并核对指纹：
1. coordination/decision_log.md（最新决定 POLICY-STUDY-02）
2. coordination/policy-study-v1/protocol.md（SHA-256: 41b1e8983fb11e881401ca647d69008d2c8fd73db70c8cb7a86bbc80c9628833）
3. coordination/policy-study-v1/quota_plan.md（SHA-256: 55822cebe27814483eed27234b963d6664889794b77dc674c0184024729c1b81）
4. coordination/policy-custodian-return-v0.1/review.md 与 isolation_receipt.json（0906d7768848ec78e9e57bcbcb505cb41ee28eebba58e1698550458fe4512a67）
5. coordination/policy-study-v1/data_window_handoff.md（与模型侧 run.py 对齐的精确字段契约）

请严格按 quota_plan.md 的确定性 SHA-256 抽样顺序（种子 POLICY-STUDY-02-20261130）完成：
1. 102 个最终用途单元的已核文本定版、去重切段与保管侧分组清单锁定；
2. 独立侧 52 单元按代表性 40（8 层分层，每组≤16段，保存两级概率与 5000 次配对重抽方案）、困难 4（无标签线索挑选）、校准 8（每组≤16段）分配；开发侧 49 单元按固定开发 11（每组≤16段）与训练 38（每组≤32段并用 train-trim 裁成 16 的倍数）分配；未决 1 单元继续隔离；
3. 按 V1.3.2 复用完全一致的既有合规双判并补做其余抽中段的互盲双 AI 判读（含 Unicode 偏移校验与分歧屏蔽）；
4. 在保管侧封存 40 组代表性测试与 4 组困难测试（严禁将测试原文、标签或 ID 映射交给模型侧或提交到 GitHub）；
5. 向模型侧交付单一锁定 train/dev/calibration JSONL、完整对齐 data_window_handoff.md 契约的审计回执 JSON、独立测试封存回执 JSON 及文件 SHA-256 与可读路径，并更新 coordination/data_report.md 汇总（仅含聚合统计，不含任何测试明细）。
```
