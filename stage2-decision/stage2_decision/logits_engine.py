"""Pure open-source JEV single-forward last-token logits decision engine."""

import inspect
import math
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .config import (
    BINARY_TOKENS,
    DEFAULT_MAX_CONTEXT_TOKENS,
    DIMENSIONS,
    SPECIFICITY_TOKENS,
    ArmSpec,
)
from .gate1 import check_gate1_rules


def detect_device_and_dtype() -> Tuple[str, Any, str]:
    """Detect CUDA device capability: L4/A100 -> bfloat16, T4 -> float16, CPU -> float32."""
    import torch

    if not torch.cuda.is_available():
        return "cpu", torch.float32, "cpu"
    major, _minor = torch.cuda.get_device_capability(0)
    dev_name = torch.cuda.get_device_name(0)
    dtype = torch.bfloat16 if major >= 8 else torch.float16
    return "cuda", dtype, dev_name


def stable_binary_probs(logit_yes: float, logit_no: float) -> Tuple[float, float]:
    """Numerically stable 2-class softmax returning (p_yes, confidence)."""
    m = max(logit_yes, logit_no)
    exp_y = math.exp(logit_yes - m)
    exp_n = math.exp(logit_no - m)
    p_yes = exp_y / (exp_y + exp_n)
    confidence = abs(2.0 * p_yes - 1.0)
    return p_yes, confidence


def stable_multiclass_probs(logits: Sequence[float]) -> List[float]:
    """Numerically stable K-class softmax."""
    if not logits:
        raise ValueError("logits sequence cannot be empty")
    m = max(logits)
    exps = [math.exp(x - m) for x in logits]
    denom = sum(exps)
    return [val / denom for val in exps]


def compute_valid_mass(full_vocab_logits: Sequence[float], target_token_ids: Sequence[int]) -> float:
    """Compute probability mass assigned to the allowed candidate tokens over full vocabulary."""
    if not full_vocab_logits:
        raise ValueError("empty full_vocab_logits")
    m = max(full_vocab_logits)
    exps = [math.exp(x - m) for x in full_vocab_logits]
    total = sum(exps)
    if total <= 0.0:
        return 0.0
    valid = sum(exps[idx] for idx in target_token_ids)
    return min(1.0, max(0.0, valid / total))


def resolve_single_token_ids(tokenizer: Any, tokens: Sequence[str]) -> Dict[str, int]:
    """Ensure every target symbol maps to exactly ONE token ID (no multi-token splits)."""
    mapping: Dict[str, int] = {}
    for tok in tokens:
        ids = tokenizer.encode(tok, add_special_tokens=False)
        if len(ids) != 1:
            raise ValueError(
                f"Token {tok!r} must encode to a single token ID, got {len(ids)} tokens: {ids}"
            )
        mapping[tok] = int(ids[0])
    if len(set(mapping.values())) != len(tokens):
        raise ValueError(f"Duplicate token IDs detected for {tokens}: {mapping}")
    return mapping


def _truncate_text_by_budget(
    text: str,
    budget: int,
    tokenizer: Optional[Any] = None,
    keep_tail: bool = False,
) -> str:
    """Safely truncate a single text field by token budget (or char fallback) before prompt assembly."""
    clean = (text or "").strip()
    if not clean or budget <= 0:
        return ""
    if tokenizer is None:
        # 粗略中文回退估算：1 token ~ 1.5 字符
        char_limit = int(budget * 1.5)
        if len(clean) <= char_limit:
            return clean
        return clean[-char_limit:] if keep_tail else clean[:char_limit]

    ids = tokenizer.encode(clean, add_special_tokens=False)
    if len(ids) <= budget:
        return clean
    sliced = ids[-budget:] if keep_tail else ids[:budget]
    return tokenizer.decode(sliced, skip_special_tokens=True).strip()


def build_safe_context_block(
    row: Dict[str, Any],
    prompt_cfg: Dict[str, Any],
    tokenizer: Optional[Any] = None,
    max_context_tokens: Optional[Dict[str, int]] = None,
) -> str:
    """Truncate each context field independently BEFORE formatting prompt so suffix rules are 100% preserved."""
    budgets = max_context_tokens or DEFAULT_MAX_CONTEXT_TOKENS
    safe_fields = {
        "title": _truncate_text_by_budget(row.get("title") or "（无标题）", budgets["title"], tokenizer, keep_tail=False),
        "section": _truncate_text_by_budget(row.get("section") or "（无章节）", budgets["section"], tokenizer, keep_tail=False),
        "previous_same_section": _truncate_text_by_budget(
            row.get("previous_same_section") or "（无前文）",
            budgets["previous_same_section"],
            tokenizer,
            keep_tail=True,
        ),
        "target_text": _truncate_text_by_budget(
            row.get("target_text") or "",
            budgets["target_text"],
            tokenizer,
            keep_tail=False,
        ),
        "next_same_section": _truncate_text_by_budget(
            row.get("next_same_section") or "（无后文）",
            budgets["next_same_section"],
            tokenizer,
            keep_tail=False,
        ),
    }
    return prompt_cfg["shared_context_template"].format(**safe_fields)


def format_chat_prompt(
    tokenizer: Any,
    system_prompt: str,
    user_prompt: str,
    enable_thinking: bool = False,
) -> str:
    """Apply chat template with explicit enable_thinking=False for Qwen3-8B and safe fallback."""
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]
    if hasattr(tokenizer, "apply_chat_template"):
        sig = inspect.signature(tokenizer.apply_chat_template)
        kwargs: Dict[str, Any] = {
            "tokenize": False,
            "add_generation_prompt": True,
        }
        # 对 Qwen3 等支持 enable_thinking 的模板显式关闭思考模式
        if "enable_thinking" in sig.parameters or any(
            p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values()
        ):
            kwargs["enable_thinking"] = enable_thinking
        try:
            return str(tokenizer.apply_chat_template(messages, **kwargs))
        except TypeError:
            kwargs.pop("enable_thinking", None)
            return str(tokenizer.apply_chat_template(messages, **kwargs))
    return f"{system_prompt}\n\n{user_prompt}\n"


class CausalLogitsDecisionEngine:
    """Single-forward last-token logits extractor for Gate 2 (4 independent Y/N + action_specificity)."""

    def __init__(
        self,
        model: Any,
        tokenizer: Any,
        arm_spec: ArmSpec,
        prompt_cfg: Dict[str, Any],
        device: str = "cpu",
        max_context_tokens: Optional[Dict[str, int]] = None,
    ):
        self.model = model
        self.tokenizer = tokenizer
        self.arm_spec = arm_spec
        self.prompt_cfg = prompt_cfg
        self.device = device
        self.max_context_tokens = max_context_tokens or DEFAULT_MAX_CONTEXT_TOKENS

        self.binary_token_ids = resolve_single_token_ids(tokenizer, BINARY_TOKENS)
        self.spec_token_ids = resolve_single_token_ids(tokenizer, SPECIFICITY_TOKENS)

    @classmethod
    def from_pretrained(
        cls,
        arm_spec: ArmSpec,
        prompt_cfg: Dict[str, Any],
        revision: Optional[str] = None,
    ) -> Tuple["CausalLogitsDecisionEngine", str, str]:
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

        device, compute_dtype, dev_name = detect_device_and_dtype()
        target_rev = revision or arm_spec.default_revision
        tokenizer = AutoTokenizer.from_pretrained(arm_spec.model_id, revision=target_rev)

        load_kwargs: Dict[str, Any] = {"revision": target_rev, "device_map": "auto" if device == "cuda" else None}
        if arm_spec.use_4bit_nf4:
            if device != "cuda":
                raise RuntimeError("4-bit NF4 bitsandbytes quantization requires CUDA GPU.")
            load_kwargs["quantization_config"] = BitsAndBytesConfig(
                load_in_4bit=True,
                bnb_4bit_quant_type="nf4",
                bnb_4bit_use_double_quant=True,
                bnb_4bit_compute_dtype=compute_dtype,
            )
        else:
            load_kwargs["torch_dtype"] = compute_dtype

        model = AutoModelForCausalLM.from_pretrained(arm_spec.model_id, **load_kwargs)
        if device != "cuda":
            model.to(device)
        model.eval()
        resolved_rev = getattr(model.config, "_commit_hash", None) or target_rev
        return cls(
            model=model,
            tokenizer=tokenizer,
            arm_spec=arm_spec,
            prompt_cfg=prompt_cfg,
            device=device,
        ), str(resolved_rev), dev_name

    def _forward_last_token_logits(self, formatted_prompt: str) -> List[float]:
        import torch

        encoded = self.tokenizer(formatted_prompt, return_tensors="pt", truncation=False)
        input_ids = encoded["input_ids"].to(self.device)
        attention_mask = encoded.get("attention_mask")
        if attention_mask is not None:
            attention_mask = attention_mask.to(self.device)

        with torch.no_grad():
            outputs = self.model(input_ids=input_ids, attention_mask=attention_mask, use_cache=False)
            last_logits = outputs.logits[0, -1, :].float().cpu().tolist()
        return [float(x) for x in last_logits]

    def evaluate_binary_prompt(self, user_prompt: str) -> Tuple[float, float, float]:
        formatted = format_chat_prompt(
            self.tokenizer,
            self.prompt_cfg["system_prompt"],
            user_prompt,
            enable_thinking=self.arm_spec.enable_thinking,
        )
        vocab_logits = self._forward_last_token_logits(formatted)
        idx_y = self.binary_token_ids["Y"]
        idx_n = self.binary_token_ids["N"]
        p_yes, conf = stable_binary_probs(vocab_logits[idx_y], vocab_logits[idx_n])
        v_mass = compute_valid_mass(vocab_logits, (idx_y, idx_n))
        return p_yes, conf, v_mass

    def evaluate_specificity_prompt(self, user_prompt: str) -> Dict[str, Any]:
        formatted = format_chat_prompt(
            self.tokenizer,
            self.prompt_cfg["system_prompt"],
            user_prompt,
            enable_thinking=self.arm_spec.enable_thinking,
        )
        vocab_logits = self._forward_last_token_logits(formatted)
        target_ids = [self.spec_token_ids[k] for k in SPECIFICITY_TOKENS]
        probs = stable_multiclass_probs([vocab_logits[i] for i in target_ids])
        level = max(range(len(probs)), key=lambda i: probs[i])
        score = probs[1] + 2.0 * probs[2]
        v_mass = compute_valid_mass(vocab_logits, target_ids)
        return {
            "probs": probs,
            "level": int(level),
            "score": float(score),
            "valid_mass": float(v_mass),
        }

    def predict_row(self, row: Dict[str, Any], gate1_reranker_score: Optional[float] = None) -> Dict[str, Any]:
        context_block = build_safe_context_block(
            row,
            self.prompt_cfg,
            tokenizer=self.tokenizer,
            max_context_tokens=self.max_context_tokens,
        )

        probs: Dict[str, float] = {}
        confidences: Dict[str, float] = {}
        valid_mass: Dict[str, float] = {}
        decisions_050: Dict[str, int] = {}

        for dim in DIMENSIONS:
            user_prompt = self.prompt_cfg["dimension_prompts"][dim]["user_template"].format(
                context_block=context_block
            )
            p_yes, conf, v_mass = self.evaluate_binary_prompt(user_prompt)
            probs[dim] = p_yes
            confidences[dim] = conf
            valid_mass[dim] = v_mass
            decisions_050[dim] = int(p_yes >= 0.5)

        spec_prompt = self.prompt_cfg["action_specificity_prompt"]["user_template"].format(
            context_block=context_block
        )
        action_spec = self.evaluate_specificity_prompt(spec_prompt)

        rule_pass, rule_reason = check_gate1_rules(row)
        return {
            "probs": probs,
            "confidences": confidences,
            "valid_mass": valid_mass,
            "decisions_050": decisions_050,
            "action_specificity": action_spec,
            "gate1": {
                "rule_pass": rule_pass,
                "rule_reason": rule_reason,
                "reranker_score": gate1_reranker_score,
                "pass_locked": bool(rule_pass),
            },
        }
