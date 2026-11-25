# 第 14 轮三来源数据报告

2026-11-25 · R14-MS/1.0 · 非测试先导 v0.1

## 完成量

7 个栏目、29 个列表页全部存档。列表提取 408 条观测、406 个去重地址，22 件详情完成纳排核验。11 件进入先导，共 42 个目标段、7 个同源组。

| 来源 | 纳入文书 | 目标段 | 同源组 |
|---|---:|---:|---:|
| 政策公文 P | 4 | 13 | 4 |
| 领导讲话 S | 1 | 9 | 1 |
| 政务新闻 N | 6 | 20 | 4 |

两组跨体裁，组数按来源计时重复计入。台账保留纳入、排除和近边界判例，包括正式通告的同文转载、混编访谈、纯视频发布会、政府工作报告及外部媒体报道。普通任免公文和机关新闻保留作常规对照。[发布框审计](../round14-multisource/data/pilot-v0.1/frame_audit.json) · [来源台账](../round14-multisource/data/pilot-v0.1/source_registry.jsonl) · [分组审计](../round14-multisource/data/pilot-v0.1/split_audit.json)

## 数据质量

双盲判读的原始回复、输入白名单与证据位置已留档。来源与四维统计见[判读质量审计](../round14-multisource/data/pilot-v0.1/annotation_audit.json)。

- **同一试鸣事件。** 政府通告含受众和行动指引。部门事后新闻的相应段提供设施巡检与试鸣证据，只转述曾发出提示。跨年度通告模板近重复，依据文号和事件日区分，并登记重复文本风险。 [市政府通告](https://www.wuhan.gov.cn/zwgk/xxgk/zfwj/szfwj/202610/t20261021_2865302.shtml) · [国动办报道](https://gdb.wuhan.gov.cn/dtyw/mfyw/202610/t20261027_2868895.shtml)
- **同一交通规划。** 政策正文的预警与主动处置段可回查具体气象风险及措施。报道摘要对应段保留章节主题和任务分类，缺相应措施细节。新闻中的讲话摘要按 N 留存。[印发原件](https://www.wuhan.gov.cn/zwgk/xxgk/zfwj/szfwj/202611/t20261106_2875297.shtml) · [部门报道](https://jtj.wuhan.gov.cn/jtzx/zwdt/202611/t20261106_2875556.shtml)
- **历史碰撞。** 台账登记 208 件身份，含早期 23 段所属 15 组、R13 新批 10 组、旧 R14 49 组及其中 37 个先导组。48 件有可直接比对的规范正文哈希，119 件有段落或摘录指纹。与新批详情比对命中 5 个确证身份关系和 13 个待查候选关系，均留在先导或边界。 [历史覆盖审计](../round14-multisource/data/pilot-v0.1/history/exposure_audit.json) · [比对明细](../round14-multisource/data/pilot-v0.1/historical_matches.jsonl)

## 风险与决策

- **讲话支持不足。** 先导只有 2024 年程用文在发布会上的独立开场发言，官方转载页有明确署名，省级首发地址待核。已核验新闻来自 2026 年。三来源共同年份、机关层级及题材尚无法冻结，讲话组数也不足以估算组级精度。 [讲话载体](https://jxj.wuhan.gov.cn/wshd/zxft/202402/t20240222_2362204.html) · [抽样依赖](../round14-multisource/data/pilot-v0.1/sampling_plan.json)
- **历史独立性。** 原 238 段继续封存，保管方尚无盲比对回执。新批无正式训练、开发、校准或测试行。样本量、配额和训练放行仍待后续据实冻结。
- **请 Astra 裁决讲话纳入边界。** 政府发布会混编实录中，政府领导的单人答复若可完整定位、脱离记者提问仍可读，能否作为 S 的独立发言单元？已登记武汉市投资促进局局长张智（2025）和武汉市副市长姚彬（2026）两条候选。本批保持边界状态，待裁决再决定是否计入讲话发布框。 [候选核验](../round14-multisource/data/pilot-v0.1/source_followup.jsonl) · [湖北省商务厅实录档案](https://swt.hubei.gov.cn/hdjl/zxft/zxft.shtml?id=3341&siteId=14)

[复算说明](../round14-multisource/data/pilot-v0.1/README.md) · [核验结果](../round14-multisource/data/pilot-v0.1/verification.json)

**后续决定（v0.1 归档后）。** Astra 已批准按完整且可核的单人连续答复抽取 S 作品，同场发言归为一个事件组。张智通过来源资格，可进下一版非测试先导；姚彬待核官方全文或等效底本。上表为 v0.1 实数。[R14-MS-04 裁决与版本影响](../decision_log.md#r14-ms-04)
