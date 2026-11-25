# 第 14 轮三来源数据报告

2026-11-25 · R14-MS/1.0 + S1 · 非测试先导 v0.2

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
