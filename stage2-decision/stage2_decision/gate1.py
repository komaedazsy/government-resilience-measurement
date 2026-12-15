"""Gate 1 high-recall noise filtering: deterministic rules + BAAI/bge-reranker-v2-m3."""

import math
import re
from typing import Any, Dict, List, Optional, Tuple

from .config import DIMENSIONS

# 风险/应急高优先级保护词：命中则绝不被硬规则误杀
RESILIENCE_PROTECT_PATTERN = re.compile(
    r"(应急|防汛|抗旱|抢险|救灾|救援|避险|疏散|预警|隐患|灾害|疫情|防控|停水|停电|断网|"
    r"保障|恢复|修复|重建|纾困|安置|物资|预案|演练|值班值守|风险|突发|事故|安全|韧性)"
)

# 典型纯程序/落款/目录/人事任免噪声模式
PERSONNEL_PATTERN = re.compile(r"^(?:决定|经研究决定)?(?:任命|免去|聘任|解聘).{2,30}(?:同志|为|职务)")
BOILERPLATE_PATTERN = re.compile(
    r"^(?:特此通知|特此公告|特此函告|附件[:：]?|抄送[:：]?|主送[:：]?|印发日期|"
    r"会议议程|日程安排|参会人员名单|签到表|联系方式[:：]?)"
)


def _effective_alnum_len(text: str) -> int:
    return len(re.findall(r"[\u4e00-\u9fffA-Za-z0-9]", text))


def check_gate1_rules(row: Dict[str, Any]) -> Tuple[bool, str]:
    """Return (rule_pass, reason). True means keep for Gate 2; False means clear noise."""
    target = (row.get("target_text") or "").strip()
    if not target:
        return False, "empty_target"

    # 命中核心风险/韧性保护词直接放行
    if RESILIENCE_PROTECT_PATTERN.search(target):
        return True, "protected_keyword"

    eff_len = _effective_alnum_len(target)
    if eff_len < 8:
        return False, "too_short_fragment"

    # 纯落款/附件目录/抄送行（通常较短且不含实质措施）
    if eff_len <= 40 and BOILERPLATE_PATTERN.search(target):
        return False, "boilerplate_metadata"

    # 纯人事任免条款（短且无风险语境）
    if eff_len <= 80 and PERSONNEL_PATTERN.search(target):
        return False, "pure_personnel_notice"

    return True, "rule_pass"


def _sigmoid(x: float) -> float:
    if x >= 0:
        z = math.exp(-x)
        return 1.0 / (1.0 + z)
    z = math.exp(x)
    return z / (1.0 + z)


def format_reranker_passage(row: Dict[str, Any], max_target_chars: int = 1200, max_ctx_chars: int = 300) -> str:
    """Safely format passage prioritizing target_text before surrounding context."""
    title = (row.get("title") or "").strip()[:120]
    section = (row.get("section") or "").strip()[:80]
    prev_ctx = (row.get("previous_same_section") or "").strip()
    if len(prev_ctx) > max_ctx_chars:
        prev_ctx = prev_ctx[-max_ctx_chars:]
    target = (row.get("target_text") or "").strip()[:max_target_chars]
    next_ctx = (row.get("next_same_section") or "").strip()[:max_ctx_chars]

    parts = []
    if title:
        parts.append(f"标题：{title}")
    if section:
        parts.append(f"章节：{section}")
    if prev_ctx:
        parts.append(f"前文：{prev_ctx}")
    parts.append(f"目标段：{target}")
    if next_ctx:
        parts.append(f"后文：{next_ctx}")
    return "\n".join(parts)


class BgeRerankerRunner:
    """Wrapper around BAAI/bge-reranker-v2-m3 for Gate 1 scoring and Arm-1 4-dim matching."""

    def __init__(self, model: Any, tokenizer: Any, device: str = "cpu", max_length: int = 512):
        self.model = model
        self.tokenizer = tokenizer
        self.device = device
        self.max_length = max_length

    @classmethod
    def from_pretrained(
        cls,
        model_id: str = "BAAI/bge-reranker-v2-m3",
        revision: str = "main",
        device: Optional[str] = None,
        dtype: Optional[Any] = None,
    ) -> Tuple["BgeRerankerRunner", str]:
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        if device is None:
            device = "cuda" if torch.cuda.is_available() else "cpu"
        if dtype is None:
            dtype = torch.float16 if device == "cuda" else torch.float32

        tokenizer = AutoTokenizer.from_pretrained(model_id, revision=revision)
        model = AutoModelForSequenceClassification.from_pretrained(
            model_id, revision=revision, torch_dtype=dtype
        )
        model.to(device)
        model.eval()
        resolved_rev = getattr(model.config, "_commit_hash", None) or revision
        return cls(model=model, tokenizer=tokenizer, device=device), str(resolved_rev)

    def score_pairs(self, pairs: List[Tuple[str, str]]) -> List[float]:
        import torch

        inputs = self.tokenizer(
            pairs,
            padding=True,
            truncation="only_second",
            max_length=self.max_length,
            return_tensors="pt",
        )
        inputs = {k: v.to(self.device) for k, v in inputs.items()}
        with torch.no_grad():
            outputs = self.model(**inputs, return_dict=True)
            logits = outputs.logits.view(-1).float().cpu().tolist()
        return [_sigmoid(float(x)) for x in logits]

    def score_gate1(self, row: Dict[str, Any], gate1_query: str) -> float:
        passage = format_reranker_passage(row)
        return self.score_pairs([(gate1_query, passage)])[0]

    def score_arm1(self, row: Dict[str, Any], prompt_cfg: Dict[str, Any]) -> Dict[str, Any]:
        passage = format_reranker_passage(row)
        anchors = prompt_cfg["v1_3_2_anchors"]
        gate1_query = prompt_cfg["gate1_reranker_query"]
        pairs = [(gate1_query, passage)] + [(anchors[dim], passage) for dim in DIMENSIONS]
        scores = self.score_pairs(pairs)
        gate1_score = scores[0]
        probs = {dim: scores[idx + 1] for idx, dim in enumerate(DIMENSIONS)}
        confidences = {dim: abs(2.0 * probs[dim] - 1.0) for dim in DIMENSIONS}
        decisions_050 = {dim: int(probs[dim] >= 0.5) for dim in DIMENSIONS}
        rule_pass, rule_reason = check_gate1_rules(row)
        return {
            "probs": probs,
            "confidences": confidences,
            "valid_mass": None,
            "decisions_050": decisions_050,
            "action_specificity": None,
            "gate1": {
                "rule_pass": rule_pass,
                "rule_reason": rule_reason,
                "reranker_score": gate1_score,
                "pass_locked": bool(rule_pass),
            },
        }
