# `Exp-1` 交接输入包 Schema 说明与脱敏就绪回执

- **协议绑定**：`STAGE2-EXP1/1.0`（`stage2/protocol_exp1_v2.0.md`，SHA-256 `b48d00b74c613e72bb2650fa5a468997b5406f7440c6e1838469ebf16c91066e`）与 `STAGE2-01` 决议。
- **门禁状态**：`STAGE2-01` 已放行开发集 `p_dev_150.jsonl` 交付；两份盲测输入包（`p_rep_547_unlabeled.jsonl`、`p_challenge_64_unlabeled.jsonl`）已完成脱敏与 SHA-256 核验并暂存于保管侧私有 `0700` 目录，**待 `二期-astra` 签发 `STAGE2-02` 冻结放行令后释放至本目录供模型窗口一次性推理**。

## 1. 当前已交付文件（开发阶段）

1. `p_dev_150.jsonl`（SHA-256 `dd295ee4dbae80ee61a6d9d71f70e8f5ea8cadf5ed73d2822adda476010a4be7`）
   - 来源：`data/temporary/policy-study-v1/policy-dev-v1.1.jsonl`（SHA-256 `e706c4f120c77cac6c27e4c3a8a2380a52ed56c97acdb60d931a43cc305c1459`）中 `split == "dev"` 子集；
   - 样本量：**11 组 / 150 段**；
   - 12 字段 Schema：`group_id`, `label_mask`, `labels`, `next_same_section`, `package_version`, `previous_same_section`, `section`, `source_type`, `split`, `target_id`, `target_text`, `title`。
2. `verify_sanitization.py`
   - 自动化脱敏与哈希核验脚本，用于验证 `p_dev_150.jsonl` 及后续释放的两份盲测输入包零敏感字段残留。

## 2. 保管侧暂存盲测输入包规格（待 `STAGE2-02` 释放）

两份盲测输入包均严格遵守 **6 字段白名单零标签契约**（`opaque_eval_id`, `title`, `section`, `previous_same_section`, `target_text`, `next_same_section`），严禁含 `labels`、`label_mask`、`group_id`、`stratum`、抽样权重或原始文件来源：

- `p_rep_547_unlabeled.jsonl`（代表性盲测队列）：**547 段**，实测 SHA-256 `4f3a9dbd07b9bb529ea26e947f0644360386aa40f0499868b12ecce0cf3dd14c`（与一期封存回执 `687d5d0d...` 逐字节一致）；
- `p_challenge_64_unlabeled.jsonl`（困难边界队列）：**64 段**，实测 SHA-256 `48e808305522f919a032a581d7ba593e7cd10ece95008321a5e66ecfc1994c35`（与一期封存回执 `687d5d0d...` 逐字节一致）。

## 3. 自动化脱敏校验输出（`verify_sanitization.py`）

```json
{
  "dev": {
    "file": "p_dev_150.jsonl",
    "rows": 150,
    "groups": 11,
    "sha256": "dd295ee4dbae80ee61a6d9d71f70e8f5ea8cadf5ed73d2822adda476010a4be7",
    "status": "PASS"
  },
  "policy_representative": {
    "queue": "policy_representative",
    "rows": 547,
    "unique_opaque_ids": 547,
    "whitelist_keys": [
      "next_same_section",
      "opaque_eval_id",
      "previous_same_section",
      "section",
      "target_text",
      "title"
    ],
    "forbidden_keys_found": 0,
    "sha256": "4f3a9dbd07b9bb529ea26e947f0644360386aa40f0499868b12ecce0cf3dd14c",
    "status": "PASS"
  },
  "policy_challenge": {
    "queue": "policy_challenge",
    "rows": 64,
    "unique_opaque_ids": 64,
    "whitelist_keys": [
      "next_same_section",
      "opaque_eval_id",
      "previous_same_section",
      "section",
      "target_text",
      "title"
    ],
    "forbidden_keys_found": 0,
    "sha256": "48e808305522f919a032a581d7ba593e7cd10ece95008321a5e66ecfc1994c35",
    "status": "PASS"
  }
}
```
