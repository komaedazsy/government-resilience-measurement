# POLICY-STUDY/1.1 模型冻结与提名审定摘要

**提交日期**：2026-12-14 · **执行方**：Antigravity（模型与工程窗口） · **对应放行决定**：`POLICY-STUDY-05` · **当前状态**：已完成 12 次正式拟合与 `combine` 集成，**待 Astra 审定并签发 `POLICY-STUDY-06` 模型冻结决定**（全程保持盲态，未接触保管侧独立测试材料）。

---

## 1. 冻结候选清单与指纹绑定（供 `POLICY-STUDY-06` 绑定）

| 核验对象 | 完整 64 位 SHA-256 / 核验状态 |
|---|---|
| **`candidate-manifest.json`**（[combined/candidate-manifest.json](combined/candidate-manifest.json)） | **`094902a59d099973658c70c16611ccf7752375bd3841f2fd96afc8cc56be2f19`** |
| 定稿协议 `POLICY-STUDY/1.1`（[protocol_v1.1.md](../protocol_v1.1.md)） | `7cd75523a89352f8af1ffe57728fd07ec131c38061770d78fb6831b7e5376412`（一致） |
| 锁定开发包 `POLICY-STUDY-DEV/1.1` | `e706c4f120c77cac6c27e4c3a8a2380a52ed56c97acdb60d931a43cc305c1459`（一致） |
| 数据审计回执 `policy-dev-v1.1-audit.json` | `4032179e71194a8ad8ddfb4ae55ed2f16da05c0b445c9eed923036578b865795`（一致） |
| 锁定模型代码清单 [policy-study-v1/model/SHA256SUMS](../../../policy-study-v1/model/SHA256SUMS) | `171e171c97d1fbf3f16236b646c887759562f028a995cf0a3d97c800403c3d60`（6 项代码哈希与 `manifest["code"]` 逐项一致） |
| 轻量报告归档包 `policy-study-v1-reports.tar.gz` | `0795e431294b522c4a291bde47ab11785b7c662a2570c49953045cae21a8e4f9`（已校验） |
| 四臂权重归档包（[RELEASE-SHA256SUMS](RELEASE-SHA256SUMS)） | `B`：`af361d5026dc441381bdde2fd384d775b1bb60b2dbd08ce5b67cf4de92272441`<br>`M`：`5b3c1d6472c14eeb031cffd2af0f328781fbce5adbdebe536b8c062b304f5cc9`<br>`S-rank`：`b9c0b9fcd650cc64aaa850a16d7a679546378e94eca470a529007b2ce8360e4e`<br>`S-bce`：`b832295b21f2f4b69d5ec8994e636c80972c1e60412da2c2f7e534a00843e722` |

**运行环境与确定性**：Google Colab `Tesla T4`、`Linux-6.6.159+-x86_64`、`Python 3.13.18`、`PyTorch 2.14.1+cu130`、`CUDA 13.0`、`Transformers 5.24.1`、`Tokenizers 0.23.3`、`precision = fp32`、`deterministic_algorithms = True`、`attention = eager`、`gradient_checkpointing = True`。

### 12 个拟合检查点与 `run.json` 指纹

| 条件 | 种子 | `run.json` SHA-256 | 检查点 `final.pt` SHA-256 | `thresholds.json` SHA-256 |
|---|---:|---|---|---|
| `P/B` | `13` | `d538c678158fdc038fbd4522b0d58822595b876a3bcaca998f4f83793fc53e0e` | `8f0dcfd28514f1a814a48d587d63eb949b5ff1508f3729b0769797f4d6156033` | `a4d0a7e9e7056ef9c7f80ff925c3643e214257aeb76c60536a3335edc05f8580` |
| `P/B` | `29` | `c73814ebcb03a2a2dce013df92ed9000a2c036930a261b36b73e4d73308b4564` | `9a26ef238b857c0dab7ad54fd2ac000a4c092040db11a77c5c3ae4672a62aae2` | `a4d0a7e9e7056ef9c7f80ff925c3643e214257aeb76c60536a3335edc05f8580` |
| `P/B` | `47` | `d9edb3f5e1d44d63fccb59cfb242399123fc9f1918d9a48a2af6ee2baff9291e` | `0f3f2ccf0fbd8cc4e83f00858fac883c738472cdb9690f46a925f49ca3c7d33d` | `a4d0a7e9e7056ef9c7f80ff925c3643e214257aeb76c60536a3335edc05f8580` |
| `P/M` | `13` | `9979d1d1baceb9c6a4d800fe5c9334381a2ae5c3d86d651c262234fb626d2990` | `9d24340def37448b54d3eff2caa5b3586cbc898bf2eb5e213ff8195727c5e07f` | `a4d0a7e9e7056ef9c7f80ff925c3643e214257aeb76c60536a3335edc05f8580` |
| `P/M` | `29` | `cfd9a357d08e83334e39032df29bafc8fab2b03730aefe2b79ed55b498b2dd25` | `10e263f00d54a782ec50bb28aaf64c4aeae34773cc675e332f0c74d87a4251d8` | `a4d0a7e9e7056ef9c7f80ff925c3643e214257aeb76c60536a3335edc05f8580` |
| `P/M` | `47` | `228a180136e9cfe6eab0472f90362b32f68e05b2dcda373c3f16801f9093645c` | `708ce5e689071f79cb3d371d5040b1f7761dd7ba2a08b78477e41df55d826a8f` | `a4d0a7e9e7056ef9c7f80ff925c3643e214257aeb76c60536a3335edc05f8580` |
| `P/S-rank` | `13` | `ab133ab9a27432f2ba001bc4cf454a805f12163d13d50a6f937c473bf359d209` | `10b569f5066bbb10bcf7cf0def1fe5243717f7c6084c938d80e8f84c11622778` | `a4d0a7e9e7056ef9c7f80ff925c3643e214257aeb76c60536a3335edc05f8580` |
| `P/S-rank` | `29` | `9593ac3ea1d3d0f714cb2089770b6d5924402e4440dea56fea3081888a968a7b` | `fb4298de38943ca9ae82e927a85657311806015f5490c31802c535e55f813c87` | `a4d0a7e9e7056ef9c7f80ff925c3643e214257aeb76c60536a3335edc05f8580` |
| `P/S-rank` | `47` | `9f942a0e7a38998dd7ba0175fad4514802ac33991a41f197f5bd2ca7f6681765` | `f1060bfced5cc1dfdac4d4d67ecf79f44df90c065729b4c9797a7739f04b74cd` | `a4d0a7e9e7056ef9c7f80ff925c3643e214257aeb76c60536a3335edc05f8580` |
| `P/S-bce` | `13` | `ba6ac93514734aa64d6adb08455fa0559991b3ea00be8ac473582f5823a8ebad` | `b4348b3f5d9e7da5ccb76b953862d28b38776f11da2ac007800a957feb461077` | `a4d0a7e9e7056ef9c7f80ff925c3643e214257aeb76c60536a3335edc05f8580` |
| `P/S-bce` | `29` | `dc7f50217166f2c03bf71d2697fe2fdf63343f98e5c67064afccc58fa9185467` | `2fcb8b75197760f86b44d3204f5870bf1b9fc2b63420199ec52e2d956e26fb7a` | `a4d0a7e9e7056ef9c7f80ff925c3643e214257aeb76c60536a3335edc05f8580` |
| `P/S-bce` | `47` | `35cff80c099d6e1ba64aabe2925b787509522320a825a1b9aea541d3536e5888` | `7dc5472b8bfdf686b47ee89ac00a5db94099c77011d63e03a1bff6f03bf94ca6` | `a4d0a7e9e7056ef9c7f80ff925c3643e214257aeb76c60536a3335edc05f8580` |

---

## 2. 独立校准与固定开发集（`P/dev`，11 组 / 150 段）表现

- **独立校准集（`P/calibration`，8 组 / 90 段）**：R/C/A/E 明确正组分别为 `1 / 0 / 1 / 1`（均 `< 2`），**4 臂全部 4 个维度的校准阈值均为 `null`**（`thresholds.json` SHA-256 一致为 `a4d0a7e9...`），严格按 `POLICY-STUDY/1.1` 不作开发/测试调阈值。
- **固定开发集（`P/dev`，11 组 / 150 段）AP 表现**：
  - 唯一主终点 `R`（7 正组 / 11 负组，19 正段 / 126 负段 / 5 待判）及探索性 `A`（2 正组 / 11 负组，3 正段 / 146 负段 / 1 待判）可估计 AP；
  - 探索性 `C`（1 正组 / 11 负组）与 `E`（1 正组 / 10 负组）因明确正组 `< 2`，AP 与原严格四维宏 AP（`strict_4dim_macro_ap`）按协议均记为 `NA`。

| 模型方案 | 主终点 `R` 集成 AP（`primary_macro_ap`, 分母=1） | `R` 三种子均值 ± 标准差（13 / 29 / 47） | 探索性 `A` 集成 AP | `A` 三种子均值 ± 标准差（13 / 29 / 47） | 探索性 `C / E` AP & 严格四维宏 AP |
|---|---|---|---|---|---|
| **`P/B`** | **`0.933520`** | `0.922425 ± 0.024767`（`0.9465` / `0.8970` / `0.9237`） | `0.209028` | `0.187552 ± 0.108550`（`0.3123` / `0.1361` / `0.1143`） | `NA` |
| `P/M` | `0.901904` | `0.902382 ± 0.007669`（`0.9112` / `0.8982` / `0.8977`） | `0.104060` | `0.108800 ± 0.033783`（`0.1437` / `0.1064` / `0.0763`） | `NA` |
| `P/S-rank` | `0.873446` | `0.875115 ± 0.028810`（`0.8966` / `0.8864` / `0.8424`） | `0.322222` | `0.309828 ± 0.202451`（`0.5333` / `0.2574` / `0.1387`） | `NA` |
| `P/S-bce` | `0.873699` | `0.880574 ± 0.006551`（`0.8766` / `0.8881` / `0.8769`） | `0.097347` | `0.103456 ± 0.011028`（`0.1138` / `0.1047` / `0.0919`） | `NA` |

---

## 3. 主终点 `R` 维提名方案、预期改善项与误差容忍度（`protocol_v1.1.md` 第 5.1 & 第 6 节）

1. **提名候选**：按 `P/dev` 主终点 `R` 维集成 AP 排名，将 **`P/B` 三种子集成模型（`bert-base-chinese` CLS + masked BCE，`R` 维开发集成 AP = `0.933520`）** 提名为 **`R` 维主候选**；同时冻结全部 4 臂（`P/B`、`P/M`、`P/S-rank`、`P/S-bce`，共 12 个检查点）交保管侧同批盲评，以一次性独立代表性测试上的 `R` 维加权 AP 及对照差值（`M − B`、`S-rank − M`、`S-rank − S-bce`）作最终方法结论。
2. **预期改善项**：
   - 在独立代表性测试（40 组 / 547 段）的唯一主终点 **`R` 维两级入样概率倒数加权排序指标 AP** 上，候选 `P/B` 预期取得与/优于历史冻结主参照 `R11`（`R` 维原组件）的排序区分能力；
   - 同步核查 `R` 维未加权 AP、困难队列（4 组 / 64 段）边界命中与误报控制，以及 `M − B`、`S-rank − M`、`S-rank − S-bce` 在 `R` 维上的稳定配对差。
3. **误差容忍度与停用边界**：
   - **主终点容忍度**：在 5,000 次 Rao-Wu 分层整组配对重抽中，提名候选 `P/B` 相对 `R11` 的 `R` 维加权 AP 配对差值点估计须 `≥ 0`（或 95% 置信区间下界不低于 `-0.03`），且去一组（leave-one-group-out）后不出现单组逆转结论；
   - **多参照稳健性容忍度**：在先锁预测哈希后执行的**测试端跨家族第三判（`gpt-6-luna`）三方一致参照及替代参照**下，以及在 `gemini-flash` / `gemini-pro` 单原判复算下，候选相对 `R11` 的 `R` 维排序方向不发生系统性反转；
   - **无阈值与探索性约束**：因校准阈值为 `null`，新四臂**不作二值 P/R/F1 生产替换提名**；`C / A / E` 三维仅作探索性报告，不作为任何生产或方法优劣判定依据。若上述任一 `R` 维容忍度未满足，则维持 `R11` 为在用基线并暂缓升级。
