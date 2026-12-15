# 政府韧性文本测度（第二阶段 STAGE2）｜科研决策日志

本日志自第二阶段（`STAGE2`）立项起从 `STAGE2-01` 独立续编，由科研负责人（`二期-astra`）维护。一期 `R14-MS-01..09` 与 `POLICY-STUDY-01..07` 全部历史决定保持原版只读封存于 [../coordination/decision_log.md](../coordination/decision_log.md)（SHA-256 `fe9046361d2b1ec237c9af275d03acde37d6733ebdedd149465c96c0fab64280`），二期全流程严禁覆盖或修改一期任何归档文件。

---

<a id="stage2-01"></a>

## 2026-12-14　STAGE2-01　第二阶段（STAGE2）立项决议、`Exp-1` 基准对决协议锁定与双窗首轮开工授权

### 一、一期归档资产只读核验与密码学基线锚定

`二期-astra` 在全新空白上下文对本地仓库一期结项档案完成只读核查，全程严守物理盲态红线，零接触任何封存测试集（547 段代表性测试、64 段困难边界队列及原 238 段）的逐条真值标签、测试原文或错例底层文件。以下一期基线资产及其 SHA-256 指纹经实测核验无误，正式锁定为 `STAGE2` 只读前置锚点：

| 资产角色 | 仓库实际路径 | 实测／锁定 SHA-256 指纹 | 核心基线指标与约束摘要 |
|---|---|---|---|
| 一期总报告 | `coordination/policy-study-v1/final_report.md` | `18df0a1c370367e85d1075b3bda3347ed769247fa1bdde3d3a78420518a1207e` | 4 臂 × 3 种子 T4 确定性训练结项；公文 `C/A/E` 极度稀疏（代表性盲测 `3 / 2 / 0` 正段） |
| 一期决策日志 | `coordination/decision_log.md`（软链 `./decision_log.md`） | `fe9046361d2b1ec237c9af275d03acde37d6733ebdedd149465c96c0fab64280` | `POLICY-STUDY-01` 至 `07` 完整闭环；核准 `P/S-rank` 与 `P/B` 用于公文 `R` 维无阈值排序 |
| 一期定稿协议 | `coordination/policy-study-v1/protocol_v1.1.md` | `7cd75523a89352f8af1ffe57728fd07ec131c38061770d78fb6831b7e5376412` | V1.3.2 四维概念锚句；双 AI 主监督 + `gpt-6-luna` 跨家族复核；校准集四维阈值 `null` |
| 冻结候选清单 | `coordination/policy-study-v1/freeze-v1.1/combined/candidate-manifest.json` | `094902a59d099973658c70c16611ccf7752375bd3841f2fd96afc8cc56be2f19` | `POLICY-STUDY-06` 锁定的 `P/B`、`P/M`、`P/S-rank`、`P/S-bce` 12 个检查点与 6 项代码哈希 |
| 终审聚合评估 | `coordination/policy-study-v1/evaluation-v1.1/evaluation_report.json` | `a4ff3eeb1b890e9bb826e39ed4a8359091e52f414c64ff28182818d76b952254` | 代表性盲测 `R` 加权／未加权 AP：**`P/S-rank` `0.972816`／`0.863838`**，`P/B` `0.950096`／`0.768623`，**`R11` `0.293230`／`0.199485`**；`gpt-6-luna` 单独参照 `P/S-rank` `0.880884` vs `R11` `0.378296`；64 段困难队列 `R11` `A/E` 误报 `9 / 1` 次（`R13 B/C256` `A` 误报 `41 / 42` 次） |
| 一期开发包 1.1 | `data/temporary/policy-study-v1/policy-dev-v1.1.jsonl` | `e706c4f120c77cac6c27e4c3a8a2380a52ed56c97acdb60d931a43cc305c1459` | 共 2,208 段，其中固定开发子集 **`P/dev`（`split == "dev"`）为 11 组 / 150 段** |
| 测试封存回执 | `coordination/policy-study-v1/data-lock-v1.1/independent_test_seal_receipt.json` | `687d5d0d1548c905a90eee889166fd1e1836eeafc1c92a229b3cd0f0ce44b746` | 代表性盲测去标签输入 `input_sha256`：`4f3a9dbd07b9bb529ea26e947f0644360386aa40f0499868b12ecce0cf3dd14c`（547 段）；困难队列去标签输入 `input_sha256`：`48e808305522f919a032a581d7ba593e7cd10ece95008321a5e66ecfc1994c35`（64 段） |

### 二、立项裁决与 `STAGE2-EXP1/1.0` 协议绑定

**立项生效。** 正式启动政府韧性文本测度第二阶段（`STAGE2`），目标由单一城市政策公文拓展为**“政策公文（`P`）+ 地级市综合信息网政务新闻（`N`）”双轨并行**（多城试点如武汉、台州、襄阳，终极产出“地级市 × 月度”政府韧性面板）。批准采用“先复用一期封存盲测集开展 `Exp-1` 实证对决拍板双轨路由，再启动多城政务新闻采集”的分步推进路线。

- **定稿协议哈希锁定**：正式审定并绑定 [protocol_exp1_v2.0.md](protocol_exp1_v2.0.md)（版本标识 `STAGE2-EXP1/1.0`，理论口径 `V2.0-Decision`），协议文件实际字节 SHA-256 锁定为：
  `b48d00b74c613e72bb2650fa5a468997b5406f7440c6e1838469ebf16c91066e`
  （经 `contract.load_anchors` 程序校验，协议内四条 V1.3.2 定义锚句与一期 `protocol_v1.1.md` 逐字一致，概念定义零漂移）。

**`STAGE2-01` 核心锁定条款摘要**：
1. **纯开源类 JEV 单次前向 `logits` 引擎**：全程禁用闭源 API 与长 JSON 自回归生成，部署于 Google Colab（优先 L4 24GB，兼容 T4 16GB）。**Gate 1** 采用“确定性硬规则 + `BAAI/bge-reranker-v2-m3`”高召回过滤噪声；**Gate 2** 严禁四维互斥四选一分类空间，强制对 `R / C / A / E` 执行 **4 个独立二元单 Token（`"Y"`/`"N"`）末位 `logits` 前向提取**还原概率 $p_d = P_d(\text{Yes})$ 与置信度 $c_d = |2p_d - 1|$，并并行输出 **措施具体程度 `action_specificity`（`"0"`/`"1"`/`"2"`）** 有序概率与强度分 $s_{\text{act}} \in [0, 2]$，彻底解耦模型认知不确定性与治理措施颗粒度。
2. **`Exp-1` 四臂同口径对决规格**：在一期封存的 547 段代表性公文盲测集与 64 段困难边界队列上（开源各臂全量输出无截断 Gate 2 预测以保持 534/531 明确段 100% 配对分母，同时记录 Gate 1 准入分供离线级联评估），锁定四臂对照：
   - **`Arm-0`（冻结标杆）**：一期 `P/S-rank` 三种子集成（直接复用已锁定预测 `2cedd03c...` / `f2ec687a...`，不重训不重跑；并列历史参照 `R11`）；
   - **`Arm-1`（轻量重排／Gate 1 基座）**：`BAAI/bge-reranker-v2-m3`（FP16 确定性前向，V1.3.2 判据 Query-Passage `sigmoid` 概率 + Gate 1 准入分）；
   - **`Arm-2`（8B 非思考决策）**：`Qwen/Qwen3-8B`（**强制关闭思考模式 `enable_thinking=False`**，Gate 2 独立二元 `logits` + `action_specificity`）；
   - **`Arm-3`（14B 量化决策）**：`Qwen/Qwen2.5-14B-Instruct`（`bitsandbytes` **4-bit NF4** 双重量化，同构 Gate 2 独立二元 `logits` + `action_specificity`）。
3. **主／次评估指标锁定**：
   - **主终点**：547 段代表性队列 `R` 维两级抽样概率加权 AP（及未加权 AP）、复用一期 5,000 次 Rao-Wu 乘数表的配对 AP 差值 $\Delta$ 与 95% CI、40 组去一组翻转检验；
   - **跨家族稳健性**：复用保管侧已锁定的 OpenAI `gpt-6-luna` 盲评标签，并列报告三方一致参照与 `gpt-6-luna` 单独替代参照下的 `R` 维 AP 及配对差值；
   - **困难边界假阳性抑制**：64 段困难队列在默认中点阈值 $\tau = 0.50$（及预锁工作阈值）下的 **`A` 维假阳性绝对计数 $\text{FP}_A$** 与 **`E` 维假阳性绝对计数 $\text{FP}_E$**（对标 `R11` 的 `9 / 1` 与 `R13` 的 `41..42`）、负例 $P_{95}$ 概率与唯一 `R` 正例排序位次；
   - **概率校准误差**：10-bin 等宽分箱下的**两级抽样加权与未加权期望校准误差 $\text{ECE}_R$** 及 Brier Score（同口径对比 `P/S-rank` 工作分）；
   - **工程算力画像**：Colab L4 24GB / T4 16GB 显存峰值（GB）、单段延迟（ms/段）、Gate 1 `R` 正例召回保留率及万段面板预计 GPU 工时。
4. **双轨路由分流裁决门槛锁定**：严格按协议第 5 节执行——在满足 100% 评分完整性、单 Token 有效词表质量中位数 `≥ 0.90`、L4 显存 `≤ 22.0 GB` 与吞吐红线前提下：
   - **路由 A（统一双轨接管）**：代表性 `R` 加权 AP `≥ 0.9400` 且相对 `P/S-rank` 差值 $\Delta \ge -0.0300$（或 95% CI 跨 `0` 且下界 `≥ -0.0500`）、困难队列 $\text{FP}_A \le 3$ 且 $\text{FP}_E \le 1$、$\text{ECE}_R \le 0.0800$ $\Rightarrow$ `Gate 1 + Gate 2` 统一承接 `P + N` 双轨；
   - **路由 B（异构专轨互补）**：未达公文 `R` 非劣线（$\Delta < -0.0300$），但 `R` 加权 AP `≥ 0.8500`（显著胜出 `R11`）、困难队列 $\text{FP}_A \le 3$ 且 $\text{FP}_E \le 1$、$\text{ECE}_R \le 0.1000$ $\Rightarrow$ `P` 轨保留 `P/S-rank` 主测 `R` + 类 JEV 测 `C/A/E` 与措施强度，`N` 轨采用类 JEV 主导并按需蒸馏；
   - **路由 C（越界拦截重整）**：困难队列 $\text{FP}_A > 5$ 或 $\text{FP}_E > 2$，或 `R` 加权 AP `< 0.8500`，或 $\text{ECE}_R > 0.1200$ $\Rightarrow$ 暂缓扩城生产推理，执行开发侧温度缩放校准修复或 QLoRA／知识蒸馏重整；
   - **底座择优**：同档位下若 `Qwen3-8B-NoThink` 与 `Qwen2.5-14B-NF4` 的 `R` AP 差距 `≤ 0.0200`、困难队列总 FP 不多超 `1` 次、$\text{ECE}_R$ 差距 `≤ 0.0200` 且提速 `≥ 25%`，优先签发 8B 非思考底座。

### 三、三窗职责隔离、Colab 首轮额度与双窗口开工许可

1. **三窗审执分离纪律**：
   - `二期-astra`（本窗口）：不编写业务代码，不触碰封存真值，不改动一期目录；
   - `二期-数据窗口`：唯一持有封存测试集真值标签与 ID 映射，严禁向模型窗口或共享仓库泄露任何标签、`group_id`、抽样权重或错例原文；
   - `二期-模型窗口`：全程物理盲态，所有新建代码置于独立目录 `stage2-decision/`，在 `STAGE2-02` 冻结审批签发前**严禁接触或推理 547 + 64 段盲测输入包**。
2. **Colab 算力额度首轮审批**：
   - 批准 `二期-模型窗口` 首轮使用 Google Colab **NVIDIA L4 (24GB)**（及可选 **Tesla T4 16GB** 兼容验证）执行开源权重加载、单 Token ID 完备性测试与 `P/dev`（150 段）开发集调优测速，首轮审批额度上限为 **`2.0 GPU 小时`**；盲测集正式推理额度待 `STAGE2-02` 审核 `exp1_freeze_manifest.json` 通过后另行放行。
3. **双窗口首轮授权范围**：
   - **授权 `二期-数据窗口`**：在新建共享子目录 `stage2/data-exp1-prep/` 下交付两份 6 字段去标签盲测输入包的哈希核验就绪回执（确认与一期 `4f3a9dbd...` 及 `48e80830...` 逐字节一致，实物暂存保管侧待 `STAGE2-02` 放行后供模型窗口一次性推理），并在保管侧完成 `Exp-1` 离线盲评脚本扩展（新增 10-bin 加权/未加权 ECE、Brier Score、困难队列 $\tau=0.50$ `A/E` FP 计数、Gate 1 级联对照及 `action_specificity` 诊断）与合成数据单元测试回执。本轮**暂不启动**多城政务新闻正式抓取（可同步在保管侧调研武汉、台州、襄阳综合信息网栏目元数据备审）。
   - **授权 `二期-模型窗口`**：在新建工程目录 `stage2-decision/` 下实现纯开源类 JEV 两级门控引擎（锁定 `BAAI/bge-reranker-v2-m3`、`Qwen/Qwen3-8B` 关闭思考模式、`Qwen/Qwen2.5-14B-Instruct` 4-bit NF4 的精确 HF revision），**仅在 `P/dev`（11 组 / 150 段）上**开展至多 3 轮提示词调优与 Gate 1 阈值标定，跑通本地合成单测与 Colab `P/dev` 显存／延迟基准测试，向 `二期-astra` 提交 `stage2-decision/exp1_freeze_manifest.json`、五套提示词定稿全文及 `stage2-decision/SHA256SUMS` 申请 `STAGE2-02` 冻结放行。
