# `Exp-1` 数据窗口准备就绪回执（对齐 `STAGE2-01`）

依据 `STAGE2-01` 决议与 `STAGE2-EXP1/1.0` 协议：

1. **开发集交接**：已在 `stage2/handoff/exp1_inputs/` 交付 `p_dev_150.jsonl`（11 组 / 150 段，SHA-256 `dd295ee4dbae80ee61a6d9d71f70e8f5ea8cadf5ed73d2822adda476010a4be7`）、脱敏校验脚本 `verify_sanitization.py`、Schema 说明 `SCHEMA_AND_PREP_RECEIPT.md` 及 `SHA256SUMS`。
2. **盲测输入包门禁留存**：两份 6 字段去标签盲测输入包已于保管侧私有 `0700` 目录完成脱敏校验与逐字节 SHA-256 核验，确认与一期封存回执完全一致，当前暂存保管侧等待 `STAGE2-02` 放行令：
   - `p_rep_547_unlabeled.jsonl`（547 段）：`4f3a9dbd07b9bb529ea26e947f0644360386aa40f0499868b12ecce0cf3dd14c`
   - `p_challenge_64_unlabeled.jsonl`（64 段）：`48e808305522f919a032a581d7ba593e7cd10ece95008321a5e66ecfc1994c35`
3. **离线盲评接口**：保管侧私有 `0700` 目录已就绪 `Exp-1` 离线盲评扩展脚本与合成数据单元测试（绝不放入共享交接目录）。
