# 可复算交付

`census.json` 给出年 × 发文机关 × 文种的作品、事件和隔离计数。多数公文附件只有来源指针，复算使用已归档的详情正文与已校验附件。`development_metrics.json` 仅含开发侧双判汇总。原研究决定见 [后续研究预审](../decision_log.md#policy-prestudy)。

在本目录、保管侧原始输入可用时，使用已经归档的两份 AI 判读复算。

```sh
export PYTHONDONTWRITEBYTECODE=1
umask 077
python3 frame_audit.py
python3 development.py select
python3 development.py audit
python3 verify.py
shasum -a 256 -c SHA256SUMS
```

保管侧目录由程序验证为共享项目之外的私有目录。可以指定 `--custody`。共享包内只含程序、汇总和复算指纹。正文标准化采用 Unicode NFKC、大小写折叠及字母数字保留。近重复正文使用至少 100 个不同的规范字符五元组，满足 Jaccard ≥ 0.55 或短文覆盖率 ≥ 0.82 触发比对。同文号、日期、发布机关与正文证据用于区分复制、同一事件和年度复用文本。年度复用文本共享一项用途。

新判读抽样在两年与两个有已暴露公文的发文机关内按冻结种子取样，结合既有题材覆盖。每个新入样事件在合格正文位置的前、中、后三等份各选一段。开发样本用于了解正负支持和集中度。原 238 段只使用三个既有历史审计对整批清单指纹的登记。新一轮保管方回执须绑定旧清单、新候选清单、比较规则版本、比较覆盖与冲突结果。封存正文与标签由原保管方处理。
