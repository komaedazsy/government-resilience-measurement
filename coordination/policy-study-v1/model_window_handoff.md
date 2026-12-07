# 政府韧性文本测度研究｜模型与工程窗口交接文档

**交接日期**：2026-12-07  
**交接角色**：模型与工程执行窗口（对应原“模型 Sol”）  
**本地工作区**：`/Users/komaeda777/Documents/government-resilience`  
**Git 分支**：`antigravity/policy-prestudy`（远端 `origin`：`https://github.com/komaedazsy/government-resilience-measurement.git`）

---

## 一、项目背景与研究架构

1. **研究转向**：第 14 轮原定“政策公文 P / 领导讲话 S / 政务新闻 N”三来源比较已按 `R14-MS-09` 正式结项（2025 唯一共同层 P/S/N 扣暴露后仅余 1/2/55 组，无法分配互斥用途；2026 无共同层；2024 未触门槛）。当前项目已转为 **固定政策公文单来源研究（`POLICY-STUDY/1.0`）**：在同一批武汉市本级政策公文（2025 全年 + 2026 至 11 月 25 日已登记官方栏目）、同一套 V1.3.2 四维（R/C/A/E）双 AI 监督与 512/128 共享上下文窗口上，受控比较 `B`（BERT-base）、`M`（MacBERT-base）、`S-rank`（MacBERT 句对 CoSENT）、`S-bce`（MacBERT 句对缩放余弦 BCE）4 臂 × 3 种子（`13 / 29 / 47`）= **12 次拟合**，并与冻结历史基线 `R11`（及挑战项 `R13 B/C256`）在独立盲测样本上一次性比较。
2. **三窗口审执分离架构**：
   - **Astra 窗口（科研负责人）**：负责效度审查、协议定稿、配额与放行裁决，维护 `coordination/decision_log.md` 与 `coordination/current_status.md`。
   - **数据窗口（保管执行方，接替原数据 Sol）**：持有保管侧私有 `0700` 目录（含原 238 段、独立测试原文/标签/ID 映射与 5,000 次重抽表），负责抽样、双 AI 判读、独立测试封存、交付开发包，以及未来模型冻结后的保管侧离线盲测 `predict`。
   - **模型与工程窗口（本窗口交接对象）**：**全程保持盲态**，严禁读取任何保管侧测试原件或标签映射；只接收共享回执与锁定开发包 JSONL，负责单来源工程维护、实物预检 `audit`、获批后的云端 GPU 训练（Google Colab L4）与 `combine` 集成，并及时将轻量产物推送至 GitHub 备份。
3. **计算与存储原则**：
   - **训练在租用 GPU（推荐 Google Colab `L4 GPU`，24 GB VRAM，不要选 TPU）执行**，本地 Mac 不留大模型权重副本（当前整个本地工作区仅约 **3.3 MB**，`.git` 约 **696 KB**）。
   - 公开底座在 GPU 节点用 `policy-study-v1/model/fetch_bases.py` 按 `base-lock.json` 拉取并逐文件校验 SHA-256；训练检查点每完成 1 个 seed 同步落盘 Google Drive，最终按臂打包附 `SHA256SUMS` 备份至私有 GitHub Release，不推入 Git 分支。
   - **原始语料 JSONL（如 `data/temporary/policy-study-v1/*.jsonl`）与底座权重均被 `.gitignore` 忽略，严禁提交到 GitHub。**

---

## 二、本对话期间新增/修改的文件清单与提交链

### 1. Git 提交历史（`antigravity/policy-prestudy`）

| 提交 | 说明 | 主要涉及文件 |
|---|---|---|
| `0f2f921` | Codex 交接基线（同步推至 `origin/codex/round14-handoff`） | 既有 `coordination/`、`round14-multisource/model/` 等冻结基线 |
| `6821053` | 第 1 步离线基线复现与就绪回执 | 新增 `coordination/antigravity_readiness_receipt.md` |
| `e6c084b` | 第 2–4 步交付：保管方需求、协议草案与独立单来源工程包 | 新增 `coordination/policy-study-v1/custodian_request.md`、`protocol_draft.md`；新增 `policy-study-v1/model/` 全套代码与单测 |
| `8eb941d` | 记录 Astra `POLICY-STUDY-01` 协议定稿与锁版 | 新增 `coordination/policy-study-v1/protocol.md`；更新 `decision_log.md`、`current_status.md`、`policy-study-v1/model/{contract.py,README.md,SHA256SUMS,tests/test_policy_model.py}` |
| `75b3a8a` | Astra 签发 `POLICY-STUDY-02`（签收保管方盲查与配额） | 新增 `coordination/policy-custodian-return-v0.1/`（14 项）、`coordination/policy-study-v1/quota_plan.md`；更新 `decision_log.md`、`current_status.md`、`data_report.md` |
| `ba08ae4` | 数据窗口制包契约与 Colab L4 训练 Notebook | 新增 `coordination/policy-study-v1/data_window_handoff.md`、`policy-study-v1/model/colab_train_l4.ipynb` |
| `0e7eff0` | 归档 `DEV/1.0` 锁定回执与单来源 `audit` 实物预检 | 更新 `coordination/data_report.md`；新增 `coordination/policy-study-v1/data-lock-v1.0/`（4 文件）、`coordination/policy-study-v1/preflight-v1.0/`（`preflight.json`、`summary.md`、`SHA256SUMS`） |
| `d8459b2` | 备份 Astra `POLICY-STUDY-03` 审查决定 | 更新 `coordination/decision_log.md`、`coordination/current_status.md` |

### 2. Astra 2026-12-03 23:15 最新更新（与本交接文件同步留档）

- `coordination/decision_log.md`：追加 `2026-12-03　指定数据窗口执行训练补强，不采用 R 单维捷径`（`#policy-data-window`）
- `coordination/current_status.md`：同步更新下一步为数据窗口两阶段执行
- `coordination/policy-study-v1/data_window_task_v1.1.md`：Astra 签发给“数据窗口”的 `DEV/1.1` 两阶段正式任务单

### 3. 本窗口新建的关键工程文件说明

- `policy-study-v1/model/`（独立目录，**未修改**冻结的 `round14-multisource/model/`）：
  - `contract.py`：单来源 `SOURCES = ("P",)`、`EXPECTED_FITS = 12`；拒绝 S/N 填充、拒绝旧 R14 协议及 `R14-MS-*` 决定编号；当前 `LOCKED_PROTOCOL_HASH` 锁定为 `POLICY-STUDY/1.0` 定稿哈希 `41b1e8983fb11e881401ca647d69008d2c8fd73db70c8cb7a86bbc80c9628833`。
  - `run.py`：单来源 `audit` / `fit` / `combine` / `predict` 全链路入口（FP32、`eager` 注意力、CUDA 确定性算子 + 梯度检查点、校验附件审计与隔离/封存回执指纹）。
  - `evaluation.py`：保留校准与配对整组重抽算法，新增 `policy_macro_ap` 与 `policy_macro_ap_summary`（严格四维分母 + 显式 NA 维度清单）。
  - `windows.py`、`modeling.py`、`base-lock.json`（与 R14 逐字节一致：`7e3f855c...`）。
  - `fetch_bases.py`：租用 GPU / Colab 节点按 `base-lock.json` 固定 revision 下载并逐文件校验 SHA-256 的脚本。
  - `colab_train_l4.ipynb`：Colab L4 GPU 一键训练 Notebook（挂载 Drive、`fetch_bases.py`、`audit`、12 次拟合断点续跑 + 每 seed 落盘校验、`combine`、按臂打包 Release 归档）。
  - `tests/test_policy_model.py`：11 项合成单元测试（含完整 12 次拟合端到端流水线与全部拒绝路径）。
  - `SHA256SUMS`：8 项工程代码清单（`dba6d54c8c0632c6f48eaa06bb8ad5def9d170925a57b68486502518b130cb6b`）。

### 4. 冻结不可改动资产（必须保持原版可复算）

- `coordination/research_protocol.md`（`f0505d32...`）
- `coordination/policy-prestudy-v0.1/`（7/7 `SHA256SUMS`：`0bf83b55...`）
- `coordination/policy-custodian-return-v0.1/`（14/14 `SHA256SUMS`：`096b3dc1...`）
- `round14-multisource/model/`（10/10 `SHA256SUMS`：`4df68934...`）
- `coordination/policy-study-v1/data-lock-v1.0/`（3/3 `SHA256SUMS`：`a0bce082...`）与本地 `data/temporary/policy-study-v1/policy-dev-v1.0.jsonl`（`219d53a0...`）
- `coordination/policy-study-v1/preflight-v1.0/`（2/2 `SHA256SUMS`：`a23de78c...`）

---

## 三、核心结论与关键核验数据

1. **基线与工程验收均已通过**：
   - 离线复现旧 R14 三来源基线（含 BERT-base / MacBERT-base 官方底座逐文件校验）：**21 / 21 通过**（环境：macOS arm64、Python 3.12.6、PyTorch 2.9.1、Transformers 4.57.1、Tokenizers 0.22.2，复用 `/Users/komaeda777/Documents/ChatGPT/政府韧度/round14-20261125/cpu-env/bin/python`）。
   - 新版单来源工程测试 `policy-study-v1/model/tests/test_policy_model.py`：**11 / 11 通过**（已绑定 `POLICY-STUDY/1.0` 定稿协议）。
   - 本地磁盘清理：移除了克隆带入的 7.0 GB 未引用 git 临时包及 786 MB 重复底座副本，工作区保持在 **~3.3 MB**。
2. **数据隔离、配额与 `DEV/1.0` 实物预检结论**：
   - `POLICY-STUDY-02` 已确认 52 个独立单元通过原 238 段来源盲查、81 件附件完成处置（50 纳入实质条款、30 限用已核文本、1 排除），共 102 个互斥用途单元。
   - `DEV/1.0` 实际分配：训练 `38 组 / 992 段`、固定开发 `11 组 / 150 段`、独立校准 `8 组 / 90 段`、封存代表性测试 `40 组 / 547 段`、封存困难测试 `4 组 / 64 段`、隔离 `1 组`；跨用途重叠全部为 0。
   - 单来源 `run.py audit` 在 `DEV/1.0` 上一次通过（`preflight.json` SHA-256：`da54965c...`）：
     - 每种子 186 批（62 批 × 3 epochs），有效更新步 `118 / 123 / 118`（空批 `68 / 63 / 68`），同批最大同组段数 `1`；
     - 共享 512/128 分窗后 1,232 段仅产生 1,235 个窗口（仅 3 段为 2 窗）；
     - **但四维监督极度不均**：`train` 正段/正组为 R `36 (15组)`、C `21 (4组，单组占 85.7%)`、A `6 (4组)`、E `2 (1组，100%，186 批中 180 批跳过 E)`；`calibration` 四维正组为 `1 / 0 / 1 / 1`（全部 `< 2` 组）。
3. **Astra `POLICY-STUDY-03` 及“指定数据窗口”核心裁决**：
   - **训练裁决：暂缓**（`DEV/1.0` 不获正式拟合授权，且明确**不采用 R 单维捷径**）。
   - **独立校准四维空阈值已批准**：今后任何放行均以逐维 AP 和宏 AP 为主终点，新四臂不在开发/测试上另定阈值，R11 原阈值 P/R/F1 仅作描述。
   - **限补强一轮（制作 `POLICY-STUDY-DEV/1.1`）**：只扩充训练侧，固定开发（11/150）、独立校准（8/90）和两个封存测试队列（40/547、4/64）**一行不动**。
   - **预登记硬门槛（补强后训练集计算）**：每维明确正组 **≥ 8**、正段 **≥ 20**、最大单组正段占比 **≤ 0.50**；且开发包跨家族第三判对一致正例的确认率 **≥ 0.70**。未达门槛维度在拟合前于 `POLICY-STUDY/1.1` 降为探索性维度；若 R 维仍不达标则终止正式训练立项。

---

## 四、当前进度与下一步精确接手清单

### 当前状态（2026-12-07）

- **正在等待**：由新的**数据窗口**执行 `coordination/policy-study-v1/data_window_task_v1.1.md` **第一阶段**（补登判读者版本、盘点 38 训练单元余量、写并哈希 A/E/C 文书线索规则、可选 2025 以前公文申请，交付 `coordination/policy-study-v1/enrichment-v1.1/`）→ **Astra 审定**并签发 `POLICY-QUOTA/1.1` 与 `POLICY-STUDY/1.1` → 数据窗口执行**第二阶段**交付 `POLICY-STUDY-DEV/1.1`（`data/temporary/policy-study-v1/policy-dev-v1.1.jsonl` + `coordination/policy-study-v1/data-lock-v1.1/`）。
- **绝对红线**：在 Astra 签发绑定 `POLICY-STUDY/1.1` + `DEV/1.1` 的正式训练放行决定前，**严禁执行任何正式 `fit`、`combine` 或盲测 `predict`**，也**不得读取任何保管侧独立测试文件**。

### 下一任模型与工程窗口接手顺序

1. **接手即核对**：
   - 运行 `git status -sb` 与 `git log -n 5 --oneline`，确认工作区已同步至最新提交，且 `coordination/policy-study-v1/data_window_task_v1.1.md` 等文件完好。
2. **待 Astra 签署 `POLICY-STUDY/1.1` 后（工程小改）**：
   - 更新 `policy-study-v1/model/contract.py` 的 `LOCKED_PROTOCOL_HASH` 为 `POLICY-STUDY/1.1` 定稿 SHA-256；
   - 按 `POLICY-STUDY-03` 第 2 项要求，在 `contract.py` 的 `batch_summary()` 中补充字段 **`dimension_active_batches`**（逐种子每维含双类监督的批次数，与现有 `dimension_skipped_batches` 互补），并同步更新 `policy-study-v1/model/tests/test_policy_model.py` 与 `policy-study-v1/model/SHA256SUMS`（同时注意在新预检摘要中对齐审计回执的屏蔽原因精确分类，不再沿用 `DEV/1.0` 摘要里的旧口径）；
   - 如 `POLICY-STUDY/1.1` 调整主终点宏 AP 为“通过门槛维度宏 AP + 严格四维宏 AP 并列”，按协议微调 `evaluation.py` 并补单元测试。
3. **待数据窗口交付 `DEV/1.1` 后（实物预检）**：
   - 只读复用 `/Users/komaeda777/Documents/ChatGPT/政府韧度/round14-multisource/model/bases/` 两套底座，对 `data/temporary/policy-study-v1/policy-dev-v1.1.jsonl` 运行 `policy-study-v1/model/run.py audit`，将输出写入独立目录 `coordination/policy-study-v1/preflight-v1.1/`（附 `summary.md` 与 `SHA256SUMS`），提交推送至 GitHub 并呈交 Astra 签发正式训练放行决定（如 `POLICY-STUDY-04`）。
4. **获正式训练放行后（Colab L4 GPU 执行）**：
   - 更新并运行 `policy-study-v1/model/colab_train_l4.ipynb`（选用 **L4 GPU**），按 `fetch_bases.py` → `audit` → 12 次 `fit`（断点续跑、每 seed 落盘 Drive）→ `combine` 完成拟合与候选清单生成；
   - 将轻量报告提交到 GitHub 分支，检查点按臂打包附 `RELEASE-SHA256SUMS` 上传私有 GitHub Release；
   - 将 `candidate-manifest.json` 及其 SHA-256 交 Astra 签发“模型冻结”，最后由保管侧离线运行冻结 `predict` 一次性评分。

### 关键指纹速查

| 对象 | SHA-256 |
|---|---|
| `coordination/policy-study-v1/protocol.md` (`POLICY-STUDY/1.0`) | `41b1e8983fb11e881401ca647d69008d2c8fd73db70c8cb7a86bbc80c9628833` |
| `coordination/policy-study-v1/quota_plan.md` (`POLICY-QUOTA/1.0`) | `55822cebe27814483eed27234b963d6664889794b77dc674c0184024729c1b81` |
| `coordination/policy-custodian-return-v0.1/isolation_receipt.json` | `0906d7768848ec78e9e57bcbcb505cb41ee28eebba58e1698550458fe4512a67` |
| `coordination/policy-study-v1/data-lock-v1.0/independent_test_seal_receipt.json` | `687d5d0d1548c905a90eee889166fd1e1836eeafc1c92a229b3cd0f0ce44b746` |
| `data/temporary/policy-study-v1/policy-dev-v1.0.jsonl` (Git 忽略) | `219d53a0ce896281a0d202f7946e50309063c79471cd72edfc57527b8912134f` |
| `coordination/policy-study-v1/preflight-v1.0/preflight.json` | `da54965c4842295e13d91ff37fbf68f7cbca2a450cb6859009199e10282c11c8` |
| `policy-study-v1/model/base-lock.json` | `7e3f855cb976e9faeb6803d3d1e0a83fa8c7a119fc479e5f1e99f6cc15a639a9` |
| `policy-study-v1/model/SHA256SUMS` | `dba6d54c8c0632c6f48eaa06bb8ad5def9d170925a57b68486502518b130cb6b` |
