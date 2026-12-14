# POLICY-STUDY/1.1 单来源实物预检报告（`POLICY-STUDY-DEV/1.1`）

**核验日期**：2026-12-14 · **执行方**：Antigravity（模型与工程窗口） · **对应授权**：`POLICY-STUDY-04`（仅工程同步与实物预检，**正式拟合待 `POLICY-STUDY-05` 放行**）

---

## 1. 实物与指纹核验结果

| 核验项 | SHA-256 / 核验状态 |
|---|---|
| 定稿协议 1.1 [protocol_v1.1.md](../protocol_v1.1.md) | `7cd75523a89352f8af1ffe57728fd07ec131c38061770d78fb6831b7e5376412`（一致，已绑定至 `contract.py` 与默认 `--protocol`） |
| 锁定开发包 `data/temporary/policy-study-v1/policy-dev-v1.1.jsonl` | `e706c4f120c77cac6c27e4c3a8a2380a52ed56c97acdb60d931a43cc305c1459`（Git 忽略，本地字节校验一致） |
| 数据审计回执 [policy-dev-v1.1-audit.json](../data-lock-v1.1/policy-dev-v1.1-audit.json) | `4032179e71194a8ad8ddfb4ae55ed2f16da05c0b445c9eed923036578b865795`（内部 `protocol_sha256`、`quota_plan_sha256` 与 `decision_id = POLICY-STUDY-04` 已绑定 1.1；注：`data-lock-v1.1/SHA256SUMS` 尚未随该文件更新，待数据窗口刷新清单） |
| 保管方隔离回执 [isolation_receipt.json](../../policy-custodian-return-v0.1/isolation_receipt.json) | `0906d7768848ec78e9e57bcbcb505cb41ee28eebba58e1698550458fe4512a67`（一致） |
| 独立测试封存回执 [independent_test_seal_receipt.json](../data-lock-v1.1/independent_test_seal_receipt.json) | `687d5d0d1548c905a90eee889166fd1e1836eeafc1c92a229b3cd0f0ce44b746`（一致） |
| 两套公开底座 [base-lock.json](../../../policy-study-v1/model/base-lock.json) | BERT-base（`8f23c25b...`）与 MacBERT-base（`a986e004...`）逐文件校验通过，离线分词完成 |
| 模型工程清单 [SHA256SUMS](../../../policy-study-v1/model/SHA256SUMS) | 8/8 通过（`171e171c97d1fbf3f16236b646c887759562f028a995cf0a3d97c800403c3d60`）；13 项合成单测全部通过 |
| 本次预检输出 [preflight.json](preflight.json) | `f627a6effda842e980ea92c87382d80e3a3cc915d802c89e421b39fb2f5e1661` |

---

## 2. 开发包覆盖与四维支持（`preflight.json` 独立复算）

| 用途 | 单元数 | 目标段 | 单组上限 | R 正段（正组） | C 正段（正组） | A 正段（正组） | E 正段（正组） |
|---|---:|---:|---:|---|---|---|---|
| `P/train` | 136 | 1,968 | 37（≤48） | **215（60 组）** | 92（27 组） | 58（33 组） | 12（9 组） |
| `P/dev` | 11 | 150 | 16 | 19（7 组） | 1（1 组） | 3（2 组） | 5（1 组） |
| `P/calibration` | 8 | 90 | 16 | 3（1 组） | 0（0 组） | 1（1 组） | 1（1 组） |

按 `POLICY-STUDY-04` 锁定角色：`R` 为唯一主终点维度（主宏 AP 分母 = 1），`C / A / E` 为探索性维度（训练保持四维结构不变，评估时并列报告原严格四维宏 AP）。

---

## 3. 逐种子 16 段逻辑批与排序对（共 3 epochs × 123 批 = 369 批/种子）

| 种子 | 有效更新步（空批数） | 预热步数 | 有效批次数 `dimension_active_batches` (R / C / A / E) | 跳过批次数 `dimension_skipped_batches` (R / C / A / E) | 有效排序对 R / C / A / E | 同批最大同组段数 |
|---:|---|---:|---|---|---|---:|
| `13` | 351（空批 18） | 36 | **314 / 214 / 137 / 36** | 55 / 155 / 232 / 333 | 8,302 / 3,948 / 2,455 / 532 | 3 |
| `29` | 347（空批 22） | 35 | **319 / 201 / 129 / 36** | 50 / 168 / 240 / 333 | 8,387 / 3,889 / 2,442 / 536 | 3 |
| `47` | 355（空批 14） | 36 | **316 / 210 / 142 / 36** | 53 / 159 / 227 / 333 | 8,403 / 3,919 / 2,482 / 533 | 3 |

三个种子每维 `dimension_active_batches + dimension_skipped_batches = 369`，且每维有效排序对均大于 0；主终点 `R` 在每个种子均有 314–319 个有效更新批（8,302–8,403 个排序对），满足四臂 12 次拟合的工程可执行前提。

---

## 4. 双分词器共享 512/128 分窗与语境保留率

| 用途 | 目标段 | 总窗口数（1窗 / 2窗） | `section` 保留 | `title` 保留 | `previous_same_section` 保留 | `next_same_section` 保留 |
|---|---:|---|---:|---:|---:|---:|
| `train` | 1,968 | 1,970（1,966 / 2） | 100.0% | 100.0% | 91.5% | 69.5% |
| `dev` | 150 | 151（149 / 1） | 100.0% | 100.0% | 88.2% | 53.5% |
| `calibration` | 90 | 90（90 / 0） | 100.0% | 100.0% | 96.5% | 71.2% |
