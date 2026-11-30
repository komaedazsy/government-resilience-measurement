# 固定政策公文研究单来源模型工程（POLICY-STUDY/1.0）

本目录为第 4 步单来源政策公文研究的独立模型工程包，对应[方案草案](../../coordination/policy-study-v1/protocol_draft.md)与[交接文件](../../coordination/antigravity_handoff.md)。旧第 14 轮三来源工程 [round14-multisource/model](../../round14-multisource/model/README.md) 保持原样冻结可复算。

## 与旧 R14 三来源工程的核心区别

| 项目 | 旧 `round14-multisource/model` | 新 `policy-study-v1/model` |
|---|---|---|
| 来源集合 `SOURCES` | `("P", "S", "N")` | `("P",)`（拒绝 S/N 行或虚构填充） |
| 正式拟合数 | 3 × 4 × 3 = 36 | **1 × 4 × 3 = 12**（`B` / `M` / `S-rank` / `S-bce` × 种子 `13 / 29 / 47`） |
| 协议指纹锁 | 旧 R14 协议 SHA-256 | `LOCKED_PROTOCOL_HASH = None`（显式拒绝旧 R14 协议及旧 `R14-MS-*` 放行号；须待 Astra 签发定稿 `protocol.md` 后填入定稿 SHA-256） |
| 审计回执要求 | 含跨源 `verified_matching` | 改为 `verified_single_source_policy`、`verified_attachment_audit`，并绑定 `custodian_isolation_receipt_sha256` 与 `independent_test_seal_receipt_sha256` |
| 宏 AP 口径 | 3 来源 × 4 维（12 格） | `policy_macro_ap` 严格 4 维 `{R, C, A, E}` 分母 + `policy_macro_ap_summary` 显式列出 NA 维度 |

## Astra 签发定稿协议后的解锁步骤（仅改 1 行）

1. 将 Astra 审定定稿写入 `coordination/policy-study-v1/protocol.md` 并计算其 SHA-256；
2. 将该 64 位 SHA-256 填入 [contract.py](contract.py) 的 `LOCKED_PROTOCOL_HASH`；
3. 生成本目录 `SHA256SUMS` 并提交 GitHub 备份；
4. Astra 在 [decision_log.md](../../coordination/decision_log.md) 以新决定编号（非 `R14-MS-*`）同时绑定定稿协议哈希、开发包版本与完整开发包 SHA-256 签发“正式训练放行”。

---

## 租用 GPU（Google Colab L4 / GPUShare）执行手册

> **注意**：正式训练前必须已取得 Astra 正式放行决定与锁定开发包；**切勿将原 238 段或盲测集原件上传到 Colab / 云端节点**。

### 1. 环境准备与公开底座拉取（按 `base-lock.json` 逐文件校验）

```sh
git clone https://github.com/komaedazsy/government-resilience-measurement.git
cd government-resilience-measurement
git checkout antigravity/policy-prestudy

cd policy-study-v1/model
python fetch_bases.py
```

`fetch_bases.py` 仅从上游锁定 revision 下载 [base-lock.json](base-lock.json) 列出的文件，并逐一校验 SHA-256（任何字节不符即中止）。之后所有训练步骤均在 `HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1` 下离线执行。

### 2. 训练前实物预检（`audit`）

```sh
BERT_DIR=bases/bert-base-chinese/8f23c25b06e129b6c986331a13d8d025a92cf0ea
MACBERT_DIR=bases/chinese-macbert-base/a986e004d2a7f2a1c2f5a3edef4e20604a974ed1

HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 python run.py audit \
  --protocol ../../coordination/policy-study-v1/protocol.md \
  --bert "$BERT_DIR" \
  --macbert "$MACBERT_DIR" \
  --assets base-lock.json \
  --data /path/to/locked-policy-dev.jsonl \
  --audit /path/to/locked-policy-audit.json \
  --out /path/to/preflight.json
```

### 3. 四臂 × 三种子正式训练（12 次拟合，Colab 建议每跑完 1 个 seed 立刻备份到 Drive）

```sh
for ARM in B M S-rank S-bce; do
  for SEED in 13 29 47; do
    HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 python run.py fit \
      --protocol ../../coordination/policy-study-v1/protocol.md \
      --bert "$BERT_DIR" \
      --macbert "$MACBERT_DIR" \
      --assets base-lock.json \
      --data /path/to/locked-policy-dev.jsonl \
      --audit /path/to/locked-policy-audit.json \
      --decision-log ../../coordination/decision_log.md \
      --decision-id POLICY-STUDY-RELEASE-ID \
      --source P --arm "$ARM" --seed "$SEED" \
      --device cuda \
      --out /content/drive/MyDrive/policy-study-runs
  done
done
```

### 4. 集成与公文独立校准（`combine`）

```sh
python run.py combine \
  --data /path/to/locked-policy-dev.jsonl \
  --audit /path/to/locked-policy-audit.json \
  --runs /content/drive/MyDrive/policy-study-runs \
  --out /content/drive/MyDrive/policy-study-combined
```

将 `candidate-manifest.json` 及其 SHA-256、开发指标与阈值稳定性交 Astra 审定并签发“模型冻结”决定；训练检查点打包附 `SHA256SUMS` 备份至私有 GitHub Release，不占用本地磁盘。

### 5. 保管侧离线冻结推理（`predict`）

```sh
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 python run.py predict \
  --protocol ../../coordination/policy-study-v1/protocol.md \
  --bert "$BERT_DIR" \
  --macbert "$MACBERT_DIR" \
  --assets base-lock.json \
  --runs /path/to/verified-runs \
  --freeze /path/to/policy-study-combined/candidate-manifest.json \
  --freeze-sha256 <MANIFEST_SHA256> \
  --decision-log ../../coordination/decision_log.md \
  --decision-id POLICY-STUDY-FREEZE-ID \
  --input /path/to/blind-representative.jsonl \
  --queue-name policy_representative \
  --device cuda \
  --out /path/to/blind-predictions-rep
```
